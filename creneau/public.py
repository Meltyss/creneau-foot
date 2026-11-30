"""Pages used by players. No account: a name, a phone number and a code."""

from datetime import date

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

from . import bookings
from .db import get_db
from .slots import HOURS, NIGHT_FROM, bookable_days, is_open_for_booking, price_at, slot_start

bp = Blueprint("public", __name__)


@bp.get("/")
def schedule():
    now = current_app.config["CLOCK"]()
    days = bookable_days(now)
    day = request.args.get("date", type=date.fromisoformat, default=days[0])
    if day not in days:
        abort(404)

    db = get_db()
    return render_template(
        "schedule.html",
        day=day,
        days=days,
        hours=HOURS,
        night_from=NIGHT_FROM,
        pitches=bookings.pitches(db),
        taken=bookings.day_schedule(db, day),
        is_past=lambda hour: slot_start(day, hour) <= now,
        price_at=price_at,
    )


@bp.route("/reserver", methods=["GET", "POST"])
def book():
    pitch_id = request.args.get("terrain", type=int)
    day = request.args.get("date", type=date.fromisoformat)
    hour = request.args.get("heure", type=int)
    if pitch_id is None or day is None or hour not in HOURS:
        abort(404)

    db = get_db()
    pitch = next((p for p in bookings.pitches(db) if p["id"] == pitch_id), None)
    if pitch is None:
        abort(404)

    now = current_app.config["CLOCK"]()
    start = slot_start(day, hour)
    back = url_for("public.schedule", date=day.isoformat())
    error = None

    if request.method == "POST":
        try:
            reference = bookings.book(
                db,
                pitch_id=pitch_id,
                start=start,
                name=request.form.get("name", ""),
                phone=request.form.get("phone", ""),
                now=now,
            )
        except bookings.SlotTaken as taken:
            flash(str(taken))
            return redirect(back)
        except bookings.BookingError as refused:
            error = str(refused)
        else:
            # Only this browser may open the confirmation page.
            session["references"] = [*session.get("references", []), reference][-10:]
            return redirect(url_for("public.confirmation", reference=reference))
    elif not is_open_for_booking(start, now) or (pitch_id, hour) in bookings.day_schedule(db, day):
        flash("Ce créneau n'est plus disponible.")
        # A past or far-off date has no schedule page to go back to.
        return redirect(back if day in bookable_days(now) else url_for("public.schedule"))

    page = render_template(
        "book.html",
        pitch=pitch,
        day=day,
        hour=hour,
        price=price_at(hour, pitch["day_price"], pitch["night_price"]),
        error=error,
        back=back,
    )
    return page, 422 if error else 200


@bp.get("/reservation/<reference>")
def confirmation(reference: str):
    if reference not in session.get("references", []):
        abort(404)
    booking = bookings.find_by_reference(get_db(), reference)
    if booking is None:
        abort(404)
    return render_template("confirmation.html", booking=booking)


@bp.route("/annuler", methods=["GET", "POST"])
def cancel():
    error = None
    if request.method == "POST":
        try:
            bookings.cancel_by_player(
                get_db(),
                reference=request.form.get("reference", ""),
                phone=request.form.get("phone", ""),
                now=current_app.config["CLOCK"](),
            )
        except bookings.BookingError as refused:
            error = str(refused)
        else:
            flash("Réservation annulée. Le créneau est de nouveau libre.")
            return redirect(url_for("public.schedule"))
    return render_template("cancel.html", error=error), 422 if error else 200
