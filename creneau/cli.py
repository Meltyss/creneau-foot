import sqlite3

import click
from flask import Flask
from werkzeug.security import generate_password_hash

from .db import get_db, init_schema, transaction

EXAMPLE_PITCHES = (
    ("Terrain A", "Gazon synthétique", 2000, 2800),
    ("Terrain B", "Gazon synthétique", 2000, 2800),
    ("Terrain C", "Salle couverte", 2500, 3200),
)


@click.command("init-db")
def init_db() -> None:
    """Crée les tables. Sans effet sur les données existantes."""
    init_schema(get_db())
    click.echo("Base prête.")


@click.command("add-example-pitches")
def add_example_pitches() -> None:
    """Ajoute trois terrains d'exemple."""
    db = get_db()
    with transaction(db):
        db.executemany(
            "INSERT OR IGNORE INTO pitch (name, surface, day_price, night_price)"
            " VALUES (?, ?, ?, ?)",
            EXAMPLE_PITCHES,
        )
    click.echo("Terrains ajoutés.")


@click.command("create-manager")
@click.argument("username")
@click.password_option("--password", prompt="Mot de passe")
def create_manager(username: str, password: str) -> None:
    """Crée le compte d'un gérant."""
    if len(password) < 10:
        raise click.ClickException("Le mot de passe doit faire au moins 10 caractères.")
    try:
        get_db().execute(
            "INSERT INTO manager (username, password_hash) VALUES (?, ?)",
            (username.strip(), generate_password_hash(password)),
        )
    except sqlite3.IntegrityError:
        raise click.ClickException("Cet identifiant existe déjà.") from None
    click.echo(f"Gérant « {username} » créé.")


def init_app(app: Flask) -> None:
    for command in (init_db, add_example_pitches, create_manager):
        app.cli.add_command(command)
