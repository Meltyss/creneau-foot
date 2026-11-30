"""Booking rules. Every change to the booking table goes through this module."""

import secrets
import sqlite3
from datetime import date, datetime, timedelta

from .db import transaction
from .slots import (
    is_open_for_booking,
    is_slot,
    normalize_phone,
    price_at,
    slot_start,
    storage_key,
)

MAX_UPCOMING = 2  # Per phone number, so one person cannot hold every evening.
CANCEL_NOTICE = timedelta(hours=3)

# No 0/O or 1/I/L: the code is read aloud over the phone.
_REFERENCE_ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"


class BookingError(Exception):
    """A refusal whose message can be shown to the user as it is."""


class SlotTaken(BookingError):
    def __init__(self) -> None:
        super().__init__("Ce créneau vient d'être réservé. Choisissez-en un autre.")


def book(
    db: sqlite3.Connection,
    *,
    pitch_id: int,
    start: datetime,
    name: str,
    phone: str,
    now: datetime,
) -> str:
    name = " ".join(name.split())
    if not 2 <= len(name) <= 60:
        raise BookingError("Indiquez un nom de 2 à 60 caractères.")
    number = normalize_phone(phone)
    if number is None:
        raise BookingError("Indiquez un numéro de mobile algérien, par exemple 0551 23 45 67.")
    if not is_open_for_booking(start, now):
        raise BookingError("Ce créneau n'est pas ouvert à la réservation.")

    # The count and the insert must see the same state, hence one transaction.
    with transaction(db):
        upcoming = db.execute(
            "SELECT COUNT(*) FROM booking"
            " WHERE phone = ? AND starts_at > ? AND cancelled_at IS NULL",
            (number, storage_key(now)),
        ).fetchone()[0]
        if upcoming >= MAX_UPCOMING:
            raise BookingError(
                f"Ce numéro a déjà {MAX_UPCOMING} réservations à venir, c'est le maximum."
            )
        return _insert(db, pitch_id, start, "player", name, number, now)


def block(
    db: sqlite3.Connection, *, pitch_id: int, start: datetime, reason: str, now: datetime
) -> str:
    """Takes a slot off sale: maintenance, tournament, regular team."""
    if start <= now or not is_slot(start):
        raise BookingError("Ce créneau ne peut pas être bloqué.")
    reason = " ".join(reason.split())[:60] or "Indisponible"
    with transaction(db):
        return _insert(db, pitch_id, start, "blocked", reason, None, now)


def _insert(
    db: sqlite3.Connection,
    pitch_id: int,
    start: datetime,
    kind: str,
    label: str,
    phone: str | None,
    now: datetime,
) -> str:
    pitch = db.execute(
        "SELECT day_price, night_price FROM pitch WHERE id = ?", (pitch_id,)
    ).fetchone()
    if pitch is None:
        raise BookingError("Ce terrain n'existe pas.")

    price = 0
    if kind == "player":
        price = price_at(start.hour, pitch["day_price"], pitch["night_price"])
    reference = "".join(secrets.choice(_REFERENCE_ALPHABET) for _ in range(6))

    try:
        db.execute(
            "INSERT INTO booking"
            " (reference, pitch_id, starts_at, kind, label, phone, price, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (reference, pitch_id, storage_key(start), kind, label, phone, price, storage_key(now)),
        )
    except sqlite3.IntegrityError as error:
        if "booking.pitch_id, booking.starts_at" in str(error):
            raise SlotTaken() from error
        raise
    return reference


def cancel_by_player(
    db: sqlite3.Connection, *, reference: str, phone: str, now: datetime
) -> None:
    with transaction(db):
        row = db.execute(
            "SELECT id, starts_at, paid_at FROM booking"
            " WHERE reference = ? AND phone = ? AND kind = 'player' AND cancelled_at IS NULL",
            (reference.strip().upper(), normalize_phone(phone)),
        ).fetchone()
        # Same answer for a wrong code and a wrong number: neither is confirmed.
        if row is None:
            raise BookingError("Aucune réservation active ne correspond à ce code et ce numéro.")
        if datetime.fromisoformat(row["starts_at"]) - now < CANCEL_NOTICE:
            raise BookingError(
                "L'annulation en ligne ferme 3 heures avant le match. Appelez le gérant."
            )
        if row["paid_at"] is not None:
            raise BookingError("Cette réservation est déjà payée. Appelez le gérant.")
        _mark_cancelled(db, row["id"], now)


def cancel_by_manager(db: sqlite3.Connection, *, booking_id: int, now: datetime) -> None:
    with transaction(db):
        if _mark_cancelled(db, booking_id, now) == 0:
            raise BookingError("Cette réservation n'est plus active.")


def mark_paid(db: sqlite3.Connection, *, booking_id: int, now: datetime) -> None:
    cursor = db.execute(
        "UPDATE booking SET paid_at = ?"
        " WHERE id = ? AND kind = 'player' AND paid_at IS NULL AND cancelled_at IS NULL",
        (storage_key(now), booking_id),
    )
    if cursor.rowcount == 0:
        raise BookingError("Cette réservation est déjà payée ou annulée.")


def _mark_cancelled(db: sqlite3.Connection, booking_id: int, now: datetime) -> int:
    # Rows are kept: the manager can answer "who cancelled that match?".
    return db.execute(
        "UPDATE booking SET cancelled_at = ? WHERE id = ? AND cancelled_at IS NULL",
        (storage_key(now), booking_id),
    ).rowcount


def pitches(db: sqlite3.Connection) -> list[sqlite3.Row]:
    return db.execute("SELECT * FROM pitch ORDER BY name").fetchall()


def day_schedule(db: sqlite3.Connection, day: date) -> dict[tuple[int, int], sqlite3.Row]:
    """Active bookings of a day, indexed by (pitch id, hour)."""
    rows = db.execute(
        "SELECT * FROM booking"
        " WHERE starts_at >= ? AND starts_at < ? AND cancelled_at IS NULL",
        (
            storage_key(slot_start(day, 0)),
            storage_key(slot_start(day, 0) + timedelta(days=1)),
        ),
    )
    return {(row["pitch_id"], int(row["starts_at"][11:13])): row for row in rows}


def find_by_reference(db: sqlite3.Connection, reference: str) -> sqlite3.Row | None:
    return db.execute(
        "SELECT booking.*, pitch.name AS pitch_name FROM booking"
        " JOIN pitch ON pitch.id = booking.pitch_id WHERE reference = ?",
        (reference,),
    ).fetchone()
