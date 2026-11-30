"""Réservation de terrains de football à 5."""

import os
import secrets
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from flask import Flask, render_template

from . import cli, db, formats, manager, public, security

VENUE_TIMEZONE = ZoneInfo("Africa/Algiers")


def venue_now() -> datetime:
    """Wall-clock time at the venue, which is how slots are stored."""
    return datetime.now(VENUE_TIMEZONE).replace(tzinfo=None)


def create_app(config: dict | None = None) -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    instance = Path(app.instance_path)
    instance.mkdir(parents=True, exist_ok=True)

    app.config.from_mapping(
        DATABASE=os.environ.get("DATABASE", str(instance / "creneau.sqlite3")),
        CLOCK=venue_now,
        SESSION_COOKIE_SAMESITE="Lax",
        # Set to 1 as soon as the site is served over HTTPS.
        SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE") == "1",
        MAX_CONTENT_LENGTH=16 * 1024,
    )
    app.config.update(config or {})
    if not app.config["SECRET_KEY"]:
        app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY") or _stored_secret(instance)

    db.init_app(app)
    security.init_app(app)
    formats.init_app(app)
    cli.init_app(app)
    app.register_blueprint(public.bp)
    app.register_blueprint(manager.bp)

    @app.errorhandler(400)
    @app.errorhandler(404)
    def show_error(error):
        return render_template("error.html", code=error.code), error.code

    return app


def _stored_secret(instance: Path) -> str:
    """Creates a signing key on first run so sessions survive restarts."""
    path = instance / "secret_key"
    try:
        with path.open("x") as file:
            file.write(secrets.token_hex(32))
        path.chmod(0o600)
    except FileExistsError:
        pass
    return path.read_text()
