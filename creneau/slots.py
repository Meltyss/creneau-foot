"""Opening hours, prices and input rules. No database, no web."""

import re
from datetime import date, datetime, time, timedelta

HOURS = range(8, 24)  # One-hour slots, the last one ending at midnight.
NIGHT_FROM = 18  # Floodlights are on and the evening price applies.
BOOKING_DAYS = 14  # Today and the thirteen days after it.

_ALGERIAN_MOBILE = re.compile(r"0[567][0-9]{8}")


def slot_start(day: date, hour: int) -> datetime:
    return datetime.combine(day, time(hour))


def storage_key(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%d %H:%M")


def bookable_days(now: datetime) -> list[date]:
    return [now.date() + timedelta(days=offset) for offset in range(BOOKING_DAYS)]


def is_slot(start: datetime) -> bool:
    """On the hour, within opening hours."""
    return start.hour in HOURS and start == slot_start(start.date(), start.hour)


def is_open_for_booking(start: datetime, now: datetime) -> bool:
    return is_slot(start) and start > now and start.date() in bookable_days(now)


def price_at(hour: int, day_price: int, night_price: int) -> int:
    return night_price if hour >= NIGHT_FROM else day_price


def normalize_phone(raw: str) -> str | None:
    """Returns '0XXXXXXXXX' for an Algerian mobile number, otherwise None."""
    digits = re.sub(r"[\s.\-()]", "", raw)
    digits = re.sub(r"^(\+213|00213)", "0", digits)
    return digits if _ALGERIAN_MOBILE.fullmatch(digits) else None
