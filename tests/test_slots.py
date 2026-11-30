from datetime import timedelta

import pytest

from creneau.slots import (
    BOOKING_DAYS,
    is_open_for_booking,
    normalize_phone,
    price_at,
    slot_start,
)

from .conftest import NOW

TODAY = NOW.date()


@pytest.mark.parametrize(
    "raw",
    ["0551234567", "05 51 23 45 67", "0551-23-45-67", "+213551234567", "00213 551 23 45 67"],
)
def test_phone_numbers_are_normalized(raw):
    assert normalize_phone(raw) == "0551234567"


@pytest.mark.parametrize(
    "raw", ["", "055123456", "05512345678", "0251234567", "abcdefghij", "0551234567x", "+33612345678"]
)
def test_other_numbers_are_rejected(raw):
    assert normalize_phone(raw) is None


def test_evening_price_starts_at_18():
    assert price_at(17, 2000, 2800) == 2000
    assert price_at(18, 2000, 2800) == 2800


@pytest.mark.parametrize(
    ("start", "expected"),
    [
        (slot_start(TODAY, 15), True),
        (slot_start(TODAY, 14), False),  # started half an hour ago
        (slot_start(TODAY, 7), False),  # closed
        (slot_start(TODAY, 15) + timedelta(minutes=30), False),
        (slot_start(TODAY + timedelta(days=BOOKING_DAYS - 1), 23), True),
        (slot_start(TODAY + timedelta(days=BOOKING_DAYS), 8), False),
    ],
)
def test_booking_window(start, expected):
    assert is_open_for_booking(start, NOW) is expected
