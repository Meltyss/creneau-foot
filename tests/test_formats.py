from datetime import date

from creneau import formats


def test_first_day_of_the_month_is_ordinal():
    assert formats.long_date(date(2026, 12, 1)) == "mardi 1er décembre"
    assert formats.long_date("2026-12-02 20:00") == "mercredi 2 décembre"


def test_dinars_and_phone_numbers():
    assert formats.dinars(21600) == "21\u202f600\u00a0DA"
    assert formats.phone("0551234567") == "0551 23 45 67"
