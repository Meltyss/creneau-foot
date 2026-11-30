from datetime import timedelta

import pytest

from creneau import bookings
from creneau.slots import slot_start

from .conftest import NOW

TONIGHT = slot_start(NOW.date(), 20)
PHONE = "0551234567"


def book(db, **changes):
    request = {"pitch_id": 1, "start": TONIGHT, "name": "Yacine", "phone": PHONE, "now": NOW}
    return bookings.book(db, **{**request, **changes})


def test_booking_stores_the_price_of_that_moment(db):
    reference = book(db)
    db.execute("UPDATE pitch SET night_price = 9999")
    assert bookings.find_by_reference(db, reference)["price"] == 2800


def test_a_slot_cannot_be_booked_twice(db):
    book(db)
    with pytest.raises(bookings.SlotTaken):
        book(db, phone="0661234567")


def test_other_pitch_same_hour_is_free(db):
    book(db)
    book(db, pitch_id=2)


def test_cancelling_frees_the_slot_and_keeps_history(db):
    reference = book(db)
    bookings.cancel_by_player(db, reference=reference.lower(), phone=PHONE, now=NOW)
    book(db, phone="0661234567")
    assert db.execute("SELECT COUNT(*) FROM booking").fetchone()[0] == 2


def test_limit_per_phone_counts_every_spelling_of_the_number(db):
    book(db)
    book(db, start=slot_start(NOW.date(), 21), phone="+213 551 23 45 67")
    with pytest.raises(bookings.BookingError, match="maximum"):
        book(db, start=slot_start(NOW.date(), 22))


def test_past_matches_do_not_count_towards_the_limit(db):
    book(db)
    book(db, start=slot_start(NOW.date(), 21))
    tomorrow = NOW + timedelta(days=1)
    book(db, start=slot_start(tomorrow.date(), 20), now=tomorrow)


def test_a_refused_booking_leaves_no_open_transaction(db):
    book(db)
    with pytest.raises(bookings.SlotTaken):
        book(db, phone="0661234567")
    assert not db.in_transaction


@pytest.mark.parametrize(
    "changes",
    [
        {"name": " "},
        {"name": "x" * 61},
        {"phone": "123"},
        {"start": slot_start(NOW.date(), 9)},
        {"pitch_id": 99},
    ],
)
def test_invalid_requests_are_refused(db, changes):
    with pytest.raises(bookings.BookingError):
        book(db, **changes)


@pytest.mark.parametrize(
    ("minutes_before", "allowed"), [(181, True), (180, True), (179, False)]
)
def test_online_cancellation_closes_three_hours_before(db, minutes_before, allowed):
    reference = book(db)
    moment = TONIGHT - timedelta(minutes=minutes_before)
    if allowed:
        bookings.cancel_by_player(db, reference=reference, phone=PHONE, now=moment)
    else:
        with pytest.raises(bookings.BookingError, match="3 heures"):
            bookings.cancel_by_player(db, reference=reference, phone=PHONE, now=moment)


def test_cancelling_needs_the_matching_phone(db):
    reference = book(db)
    with pytest.raises(bookings.BookingError):
        bookings.cancel_by_player(db, reference=reference, phone="0661234567", now=NOW)


def test_paid_booking_is_cancelled_by_the_manager_only(db):
    reference = book(db)
    booking_id = bookings.find_by_reference(db, reference)["id"]
    bookings.mark_paid(db, booking_id=booking_id, now=NOW)

    with pytest.raises(bookings.BookingError, match="payée"):
        bookings.cancel_by_player(db, reference=reference, phone=PHONE, now=NOW)
    with pytest.raises(bookings.BookingError):
        bookings.mark_paid(db, booking_id=booking_id, now=NOW)

    bookings.cancel_by_manager(db, booking_id=booking_id, now=NOW)


def test_blocked_slot_cannot_be_booked_or_paid(db):
    reference = bookings.block(db, pitch_id=1, start=TONIGHT, reason="Tournoi", now=NOW)
    with pytest.raises(bookings.SlotTaken):
        book(db)
    with pytest.raises(bookings.BookingError):
        booking_id = bookings.find_by_reference(db, reference)["id"]
        bookings.mark_paid(db, booking_id=booking_id, now=NOW)


def test_blocking_respects_opening_hours(db):
    with pytest.raises(bookings.BookingError):
        bookings.block(db, pitch_id=1, start=slot_start(NOW.date(), 3), reason="", now=NOW)
