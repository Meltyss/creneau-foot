"""The manager's day view: who plays, who paid, which slots are closed."""

from datetime import date, timedelta

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from . import bookings, security
from .db import get_db
from .slots import HOURS, slot_start

bp = Blueprint("manager", __name__, url_prefix="/gerant")


@bp.route("/connexion", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        try:
            manager_id = security.authenticate(
                request.form.get("username", "").strip(),
                request.form.get("password", ""),
                request.remote_addr or "",
                current_app.config["CLOCK"](),
            )
        except security.TooManyAttempts:
            error = "Trop d'essais. Réessayez dans 15 minutes."
        else:
            if manager_id is not None:
                # A fresh session prevents reuse of one planted before login.
                session.clear()
                session["manager_id"] = manager_id
                return redirect(url_for("manager.day_view"))
            error = "Identifiant ou mot de passe incorrect."
    return render_template("manager/login.html", error=error), 422 if error else 200


@bp.post("/deconnexion")
def logout():
    session.clear()
    return redirect(url_for("public.schedule"))


@bp.get("/")
@security.manager_required
def day_view():
    now = current_app.config["CLOCK"]()
    day = request.args.get("date", type=date.fromisoformat, default=now.date())
    # Keeps the previous and next day links inside Python's date range.
    if not 2000 <= day.year <= 2999:
        abort(404)

    db = get_db()
    taken = bookings.day_schedule(db, day)
    players = [row for row in taken.values() if row["kind"] == "player"]
    return render_template(
        "manager/day.html",
        day=day,
        previous=day - timedelta(days=1),
        following=day + timedelta(days=1),
        hours=HOURS,
        pitches=bookings.pitches(db),
        taken=taken,
        is_past=lambda hour: slot_start(day, hour) <= now,
        match_count=len(players),
        expected=sum(row["price"] for row in players),
        collected=sum(row["price"] for row in players if row["paid_at"]),
    )


@bp.post("/bloquer")
@security.manager_required
def block():
    day = request.form.get("date", type=date.fromisoformat)
    hour = request.form.get("hour", type=int)
    pitch_id = request.form.get("pitch", type=int)
    if day is None or pitch_id is None or hour not in HOURS:
        abort(400)
    return _apply(
        day,
        bookings.block,
        pitch_id=pitch_id,
        start=slot_start(day, hour),
        reason=request.form.get("reason", ""),
    )


@bp.post("/reservations/<int:booking_id>/payer")
@security.manager_required
def pay(booking_id: int):
    return _apply(_posted_day(), bookings.mark_paid, booking_id=booking_id)


@bp.post("/reservations/<int:booking_id>/annuler")
@security.manager_required
def cancel(booking_id: int):
    return _apply(_posted_day(), bookings.cancel_by_manager, booking_id=booking_id)


def _posted_day() -> date:
    day = request.form.get("date", type=date.fromisoformat)
    if day is None:
        abort(400)
    return day


def _apply(day: date, action, **arguments):
    try:
        action(get_db(), now=current_app.config["CLOCK"](), **arguments)
    except bookings.BookingError as refused:
        flash(str(refused))
    return redirect(url_for("manager.day_view", date=day.isoformat()))
