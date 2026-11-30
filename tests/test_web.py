from datetime import timedelta

import pytest
from werkzeug.security import generate_password_hash

from creneau.security import MAX_ATTEMPTS

BOOK_URL = "/reserver?terrain=1&date=2026-11-30&heure=20"
PLAYER = {"name": "Yacine", "phone": "0551 23 45 67"}
PASSWORD = "mot-de-passe-test"


@pytest.fixture
def manager_account(db):
    db.execute(
        "INSERT INTO manager (username, password_hash) VALUES (?, ?)",
        ("karim", generate_password_hash(PASSWORD)),
    )


def sign_in(client, submit, password=PASSWORD):
    return submit(client, "/gerant/connexion", {"username": "karim", "password": password})


def test_a_player_books_then_cancels(client, submit):
    response = submit(client, BOOK_URL, PLAYER)
    assert response.status_code == 302
    confirmation = client.get(response.location).get_data(as_text=True)
    assert "C'est réservé" in confirmation

    reference = response.location.rsplit("/", 1)[1]
    assert "Pris" in client.get("/").get_data(as_text=True)

    submit(client, "/annuler", {"reference": reference, "phone": PLAYER["phone"]})
    assert "Pris" not in client.get("/").get_data(as_text=True)


def test_confirmation_is_private(app, client, submit):
    location = submit(client, BOOK_URL, PLAYER).location
    assert app.test_client().get(location).status_code == 404


def test_public_pages_do_not_show_who_booked(app, client, submit):
    submit(client, BOOK_URL, PLAYER)
    page = app.test_client().get("/").get_data(as_text=True)
    assert "Yacine" not in page and "0551" not in page


def test_names_are_escaped(client, submit):
    response = submit(client, BOOK_URL, {**PLAYER, "name": "<script>x</script>"})
    page = client.get(response.location).get_data(as_text=True)
    assert "<script>x" not in page and "&lt;script&gt;" in page


def test_second_visitor_is_sent_back_to_the_schedule(app, client, submit):
    submit(client, BOOK_URL, PLAYER)
    other = app.test_client()
    response = submit(other, BOOK_URL, {"name": "Amine", "phone": "0661234567"})
    assert "vient d" in other.get(response.location).get_data(as_text=True)


def test_invalid_form_keeps_what_was_typed(client, submit):
    response = submit(client, BOOK_URL, {"name": "Yacine", "phone": "123"})
    assert response.status_code == 422
    assert 'value="Yacine"' in response.get_data(as_text=True)


@pytest.mark.parametrize(
    "url",
    [
        "/?date=2027-06-01",
        "/reserver",
        "/reserver?terrain=99&date=2026-11-30&heure=20",
        "/reserver?terrain=1&date=2026-11-30&heure=3",
        "/gerant/rien",
    ],
)
def test_bad_addresses_are_not_found(client, url):
    assert client.get(url).status_code == 404


def test_old_link_redirects_to_a_working_page(client):
    response = client.get("/reserver?terrain=1&date=2020-01-01&heure=20")
    assert client.get(response.location).status_code == 200


@pytest.mark.parametrize("url", [BOOK_URL, "/annuler", "/gerant/connexion"])
def test_posts_without_a_token_are_refused(client, url):
    assert client.post(url, data=PLAYER).status_code == 400


def test_manager_pages_require_signing_in(client, submit):
    assert client.get("/gerant/").location.endswith("/gerant/connexion")
    response = submit(client, "/gerant/reservations/1/annuler", {"date": "2026-11-30"})
    assert response.location.endswith("/gerant/connexion")


def test_manager_sees_the_player_and_takes_payment(app, client, submit, manager_account, db):
    submit(app.test_client(), BOOK_URL, PLAYER)
    sign_in(client, submit)
    page = client.get("/gerant/").get_data(as_text=True)
    assert "Yacine" in page and "0551 23 45 67" in page

    submit(client, "/gerant/reservations/1/payer", {"date": "2026-11-30"}, token_from="/gerant/")
    assert db.execute("SELECT paid_at FROM booking").fetchone()[0] is not None


def test_manager_blocks_a_slot(client, submit, manager_account):
    sign_in(client, submit)
    form = {"date": "2026-11-30", "hour": "20", "pitch": "1", "reason": "Entretien"}
    submit(client, "/gerant/bloquer", form, token_from="/gerant/")
    assert "Entretien" in client.get("/gerant/").get_data(as_text=True)


def test_repeated_failures_lock_the_login_for_a_while(client, submit, manager_account, clock):
    for _ in range(MAX_ATTEMPTS):
        assert sign_in(client, submit, "faux").status_code == 422
    locked = sign_in(client, submit)
    assert "Trop d" in locked.get_data(as_text=True)

    clock.now += timedelta(minutes=16)
    assert sign_in(client, submit).status_code == 302


def test_security_headers(client):
    headers = client.get("/").headers
    assert "default-src 'self'" in headers["Content-Security-Policy"]
    assert headers["Cache-Control"] == "no-store"
