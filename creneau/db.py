import sqlite3
from contextlib import contextmanager
from pathlib import Path

from flask import Flask, current_app, g


def connect(path: str) -> sqlite3.Connection:
    # isolation_level=None leaves transaction control to the code below.
    connection = sqlite3.connect(path, timeout=5, isolation_level=None)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = connect(current_app.config["DATABASE"])
    return g.db


@contextmanager
def transaction(db: sqlite3.Connection):
    """Takes the write lock up front, so reads inside stay true until commit."""
    db.execute("BEGIN IMMEDIATE")
    try:
        yield db
    except BaseException:
        db.execute("ROLLBACK")
        raise
    db.execute("COMMIT")


def init_schema(db: sqlite3.Connection) -> None:
    # Readers are not blocked by a writer in WAL mode.
    db.execute("PRAGMA journal_mode = WAL")
    db.executescript((Path(__file__).parent / "schema.sql").read_text(encoding="utf-8"))


def _close(_error: BaseException | None = None) -> None:
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def init_app(app: Flask) -> None:
    app.teardown_appcontext(_close)
