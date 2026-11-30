"""How dates, prices and phone numbers are written in the pages."""

from datetime import date, datetime

from flask import Flask

_DAYS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
_MONTHS = (
    "janvier", "février", "mars", "avril", "mai", "juin",
    "juillet", "août", "septembre", "octobre", "novembre", "décembre",
)


def long_date(value: date | str) -> str:
    if isinstance(value, str):
        value = datetime.fromisoformat(value).date()
    number = "1er" if value.day == 1 else value.day
    return f"{_DAYS[value.weekday()]} {number} {_MONTHS[value.month - 1]}"


def short_day(value: date) -> str:
    return f"{_DAYS[value.weekday()][:3]}. {value.day}"


def hour_range(hour: int) -> str:
    return f"{hour} h à {(hour + 1) % 24} h"


def dinars(amount: int) -> str:
    # U+202F is the narrow no-break space French uses between thousands.
    return f"{amount:,}".replace(",", " ") + " DA"


def phone(number: str) -> str:
    return f"{number[:4]} {number[4:6]} {number[6:8]} {number[8:]}"


def init_app(app: Flask) -> None:
    for function in (long_date, short_day, hour_range, dinars, phone):
        app.add_template_filter(function)
