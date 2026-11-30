import re
from datetime import datetime

import pytest

from creneau import create_app
from creneau.cli import EXAMPLE_PITCHES
from creneau.db import connect, init_schema

# A fixed "now" keeps every test independent of the day it runs.
NOW = datetime(2026, 11, 30, 14, 30)


@pytest.fixture
def database(tmp_path):
    path = str(tmp_path / "test.sqlite3")
    db = connect(path)
    init_schema(db)
    db.executemany(
        "INSERT INTO pitch (name, surface, day_price, night_price) VALUES (?, ?, ?, ?)",
        EXAMPLE_PITCHES,
    )
    db.close()
    return path


@pytest.fixture
def db(database):
    connection = connect(database)
    yield connection
    connection.close()


@pytest.fixture
def clock():
    """Tests move time by assigning clock.now."""

    class Clock:
        now = NOW

        def __call__(self):
            return self.now

    return Clock()


@pytest.fixture
def app(database, clock):
    return create_app(
        {"TESTING": True, "SECRET_KEY": "test", "DATABASE": database, "CLOCK": clock}
    )


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def submit():
    """Posts a form the way a browser does, with the CSRF token from a page."""

    def post(client, url, data=None, *, token_from="/annuler"):
        page = client.get(token_from).get_data(as_text=True)
        token = re.search(r'name="csrf" value="([^"]+)"', page).group(1)
        return client.post(url, data={**(data or {}), "csrf": token})

    return post
