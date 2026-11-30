"""Many requests at once, each on its own connection, as in production."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from creneau import bookings
from creneau.db import connect
from creneau.slots import slot_start

from .conftest import NOW

PLAYERS = 20


def race(database, requests):
    start_line = Barrier(len(requests))

    def attempt(request):
        db = connect(database)
        try:
            start_line.wait()
            bookings.book(db, now=NOW, name="Joueur", **request)
            return "booked"
        except bookings.BookingError as refused:
            return type(refused).__name__
        finally:
            db.close()

    with ThreadPoolExecutor(len(requests)) as pool:
        return Counter(pool.map(attempt, requests))


def test_one_winner_for_one_slot(database):
    tonight = slot_start(NOW.date(), 20)
    requests = [
        {"pitch_id": 1, "start": tonight, "phone": f"05512345{n:02d}"} for n in range(PLAYERS)
    ]
    assert race(database, requests) == {"booked": 1, "SlotTaken": PLAYERS - 1}


def test_one_phone_cannot_exceed_its_limit_by_sending_at_once(database):
    requests = [
        {"pitch_id": 1 + n % 3, "start": slot_start(NOW.date(), 15 + n // 3), "phone": "0551234567"}
        for n in range(PLAYERS)
    ]
    result = race(database, requests)
    assert result["booked"] == bookings.MAX_UPCOMING
    assert result["BookingError"] == PLAYERS - bookings.MAX_UPCOMING
