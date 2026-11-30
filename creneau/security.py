"""CSRF tokens, response headers, manager sessions and login throttling."""

import hmac
import secrets
from datetime import datetime, timedelta
from functools import wraps

from flask import Flask, abort, redirect, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from .db import get_db, transaction
from .slots import storage_key

MAX_ATTEMPTS = 5
ATTEMPT_WINDOW = timedelta(minutes=15)

# Checked when the username is unknown, so both cases take the same time.
_DUMMY_HASH = generate_password_hash(secrets.token_hex(16))


class TooManyAttempts(Exception):
    pass


def csrf_token() -> str:
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


def _check_csrf() -> None:
    if request.method != "POST":
        return
    expected = session.get("csrf", "")
    received = request.form.get("csrf", "")
    if not expected or not hmac.compare_digest(expected.encode(), received.encode()):
        abort(400)


def _add_headers(response):
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self' https://fonts.googleapis.com; "
        "font-src https://fonts.gstatic.com; base-uri 'none'; "
        "form-action 'self'; frame-ancestors 'none'"
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    if request.endpoint != "static":
        # Pages carry personal data and per-session tokens.
        response.headers["Cache-Control"] = "no-store"
    return response


def authenticate(username: str, password: str, address: str, now: datetime) -> int | None:
    """Returns the manager's id, or None if the credentials are wrong."""
    db = get_db()
    who = (username, address)

    # The attempt is recorded before the password is checked, so that parallel
    # guesses cannot all slip under the limit.
    with transaction(db):
        db.execute(
            "DELETE FROM login_attempt WHERE tried_at < ?",
            (storage_key(now - ATTEMPT_WINDOW),),
        )
        attempts = db.execute(
            "SELECT COUNT(*) FROM login_attempt WHERE username = ? AND address = ?", who
        ).fetchone()[0]
        if attempts >= MAX_ATTEMPTS:
            raise TooManyAttempts
        db.execute(
            "INSERT INTO login_attempt (username, address, tried_at) VALUES (?, ?, ?)",
            (*who, storage_key(now)),
        )

    # Hashing is slow on purpose: it must not happen while holding the write lock.
    row = db.execute(
        "SELECT id, password_hash FROM manager WHERE username = ?", (username,)
    ).fetchone()
    valid = check_password_hash(row["password_hash"] if row else _DUMMY_HASH, password)
    if row is None or not valid:
        return None

    db.execute("DELETE FROM login_attempt WHERE username = ? AND address = ?", who)
    return row["id"]


def manager_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        manager_id = session.get("manager_id")
        known = manager_id is not None and get_db().execute(
            "SELECT 1 FROM manager WHERE id = ?", (manager_id,)
        ).fetchone()
        if not known:
            return redirect(url_for("manager.login"))
        return view(*args, **kwargs)

    return wrapped


def init_app(app: Flask) -> None:
    app.before_request(_check_csrf)
    app.after_request(_add_headers)
    app.jinja_env.globals["csrf_token"] = csrf_token
