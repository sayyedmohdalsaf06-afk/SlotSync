from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from threading import Barrier
from uuid import UUID

import jsonschema
import jwt
import yaml
from conftest import PASSWORD, client, login
from sqlalchemy import text

from app.main import create_app
from app.seed import seed


def hold(session, label="B12", workshop=1):
    return session.post(f"workshops/{workshop}/holds", json={"seat_label": label})


def path(response):
    assert response.status_code == 201, response.text
    return "holds/" + response.json()["hold_id"]


def test_seed_and_auth(browser, db):
    seed(db, PASSWORD)
    with db.connect() as conn:
        assert [
            conn.scalar(text(f"select count(*) from {table}"))
            for table in ("students", "workshops", "seats")
        ] == [2, 1, 12]
    assert hold(browser).status_code == 401
    assert browser.get("auth/me").status_code == 401
    assert browser.post("auth/login", headers={"Origin": "https://example.org"}).status_code == 403
    assert (
        browser.post(
            "auth/login", json={"email": "asha@example.org", "password": "wrong"}
        ).status_code
        == 401
    )
    result = login(browser, "ASHA")
    assert set(result.json()) == {"id", "name", "email"}
    assert "HttpOnly" in result.headers["set-cookie"]
    assert browser.get("auth/me").json() == result.json()
    assert browser.post("auth/logout").status_code == 204
    assert browser.get("auth/me").status_code == 401
    assert browser.post("auth/logout").status_code == 204


def test_throttle_and_validation(browser):
    for i in range(11):
        r = browser.post("auth/login", json={"email": "asha@example.org", "password": "wrong"})
        assert r.status_code == (401 if i < 10 else 429)
    r = browser.post("auth/login", json={"password": "do-not-return"})
    assert r.status_code == 422 and "do-not-return" not in r.text


def test_refresh_and_receipt(asha, kabir, db, settings):
    assert asha.get("workshops").json()[0]["id"] == 1
    assert asha.get("workshops/1").json() == kabir.get("workshops/1").json()
    first = hold(asha)
    url = path(first)
    again = hold(asha)
    assert again.status_code == 200
    assert (
        again.json()["expires_at"]
        == first.json()["expires_at"]
        == asha.get("me/holds").json()[0]["expires_at"]
    )
    assert kabir.get("workshops/1").json()["seats"][-1] == {"label": "B12", "status": "held"}
    assert kabir.get("me/holds").json() == []
    assert kabir.post(url + "/confirm").status_code == 404
    assert kabir.delete(url).status_code == 404
    assert hold(kabir).json()["code"] == "seat_unavailable"
    with ThreadPoolExecutor(2) as pool:
        responses = list(pool.map(lambda _: asha.post(url + "/confirm"), range(2)))
    receipt = responses[0].json()
    assert UUID(receipt["booking_ref"]) and responses[1].json() == receipt
    assert asha.delete(url).status_code == 409
    assert hold(asha, "B11").json()["code"] == "already_booked"
    assert kabir.get("me/bookings").json() == []
    assert kabir.get("workshops/1").json()["seats"][-1]["status"] == "booked"
    with db.begin() as conn:
        conn.execute(
            text("""UPDATE reservations SET held_at=held_at-interval '1 day',
            confirmed_at=confirmed_at-interval '1 day',expires_at=expires_at-interval '1 day'""")
        )
    with client(create_app(settings, db)) as fresh:
        fresh.cookies.update(asha.cookies)
        recovered = fresh.post(url + "/confirm").json()
        assert recovered["booking_ref"] == receipt["booking_ref"]
        assert fresh.get("me/bookings").json() == [recovered]


def test_expiry_and_repeated_release(asha, kabir, db):
    url = path(hold(asha))
    with db.begin() as conn:
        conn.execute(
            text("UPDATE reservations SET held_at=now()-interval '5 minutes',expires_at=now()")
        )
    assert asha.post(url + "/confirm").json()["code"] == "hold_expired"
    assert asha.get("me/holds").json() == []
    assert kabir.get("workshops/1").json()["seats"][-1]["status"] == "available"
    second = path(hold(kabir))
    assert kabir.delete(second).status_code == 204
    assert kabir.post(second + "/confirm").json()["code"] == "hold_released"
    third = path(hold(asha))
    assert kabir.delete(second).status_code == 204
    assert asha.delete(url).status_code == 204
    assert asha.post(third + "/confirm").status_code == 200


def test_two_tabs_and_start_cutoff(asha, db):
    with ThreadPoolExecutor(2) as pool:
        replies = list(pool.map(lambda label: hold(asha, label), ["B11", "B12"]))
    assert sorted(r.status_code for r in replies) == [201, 409]
    assert next(r.json()["code"] for r in replies if r.status_code == 409) == "hold_exists"
    with db.begin() as conn:
        starts = conn.scalar(
            text("""INSERT INTO workshops(title,venue,starts_at)
            VALUES ('SQL','Lab',now()+interval '2 minutes') RETURNING starts_at""")
        )
        conn.execute(text("INSERT INTO seats VALUES (2,'B12')"))
    assert datetime.fromisoformat(hold(asha, workshop=2).json()["expires_at"]) == starts


def test_last_seat(app, db, settings):
    # Sign test sessions locally to isolate booking traffic from password hashing.
    with db.begin() as conn:
        ids = conn.scalars(
            text("""INSERT INTO students(name,email,google_sub)
            SELECT 'Test',i||'@example.org',i::text FROM generate_series(1,50) i RETURNING id""")
        ).all()
        conn.execute(text("DELETE FROM seats WHERE label <> 'B12'"))
    gate = Barrier(50, timeout=20)
    with client(app) as session:

        def race(student):
            token = jwt.encode(
                {"sub": str(student), "version": 1, "exp": int(datetime.now().timestamp()) + 120},
                settings.jwt_secret.get_secret_value(),
                algorithm="HS256",
            )
            gate.wait()
            return session.post(
                "workshops/1/holds",
                headers={"Cookie": "slotsync_session=" + token},
                json={"seat_label": "B12"},
            )

        with ThreadPoolExecutor(50) as pool:
            responses = list(pool.map(race, ids))
    assert sum(r.status_code == 201 for r in responses) == 1
    assert (
        sum(r.status_code == 409 and r.json()["code"] == "seat_unavailable" for r in responses)
        == 49
    )
    with db.connect() as conn:
        assert conn.scalar(text("SELECT count(*) FROM reservations WHERE status='held'")) == 1


def test_contract(app, asha):
    spec = yaml.safe_load(Path("../docs/openapi.yaml").read_text())
    paths = app.openapi()["paths"]
    assert len(paths) == len(spec["paths"]) == 16
    for route, methods in paths.items():
        assert methods.keys() == spec["paths"][route.removeprefix("/api/v1")].keys()

    def check(model, data):
        jsonschema.validate(
            data, {"components": spec["components"], "$ref": "#/components/schemas/" + model}
        )

    check("Account", asha.get("auth/me").json())
    check("Workshop", asha.get("workshops").json()[0])
    check("Detail", asha.get("workshops/1").json())
    check("Error", hold(asha, "missing").json())
    result = hold(asha)
    check("Hold", result.json())
    check("Booking", asha.post(path(result) + "/confirm").json())


def test_confirmation_waiting_past_deadline(asha, db):
    """A transaction start timestamp would wrongly allow this confirmation."""
    from time import monotonic, sleep

    url = path(hold(asha))
    with ThreadPoolExecutor(1) as pool:
        with db.begin() as conn:
            conn.execute(text("SELECT * FROM seats WHERE label='B12' FOR UPDATE"))
            pending = pool.submit(asha.post, url + "/confirm")
            limit = monotonic() + 5
            while not conn.scalar(
                text("""
                SELECT EXISTS(SELECT 1 FROM pg_locks
                    WHERE NOT granted AND pg_backend_pid() = ANY(pg_blocking_pids(pid)))
            """)
            ):
                assert monotonic() < limit, "confirmation never waited for the seat lock"
                sleep(0.01)
            conn.execute(
                text("""
                UPDATE reservations SET held_at=clock_timestamp()-interval '5 minutes',
                expires_at=clock_timestamp()
            """)
            )
        result = pending.result(timeout=5)
    assert result.status_code == 410 and result.json()["code"] == "hold_expired"
    assert asha.get("me/bookings").json() == []


def test_closed_workshop_and_session_revocation(asha, db):
    with db.begin() as conn:
        conn.execute(text("UPDATE workshops SET starts_at=now()"))
    assert asha.get("workshops").json() == []
    assert hold(asha).json()["code"] == "workshop_closed"
    with db.begin() as conn:
        conn.execute(text("UPDATE students SET session_version=session_version+1"))
    assert asha.get("auth/me").status_code == 401


def test_catalog_counts_available_seats(asha, db):
    seed(db, PASSWORD, full_catalog=True)
    seed(db, PASSWORD, full_catalog=True)

    def count():
        workshops = asha.get("workshops").json()
        assert len(workshops) == 6
        return workshops[0]["available_seats"]

    assert count() == 12
    first = path(hold(asha))
    assert count() == 11
    assert asha.delete(first).status_code == 204
    assert count() == 12
    second = path(hold(asha))
    assert asha.post(second + "/confirm").status_code == 200
    assert count() == 11


def test_cancel_then_rebook(asha, kabir):
    held = hold(asha).json()["hold_id"]
    assert asha.post(f"holds/{held}/confirm").status_code == 200
    assert kabir.delete(f"bookings/{held}").status_code == 404
    assert asha.delete(f"bookings/{held}").status_code == 204
    assert asha.delete(f"bookings/{held}").status_code == 204
    assert asha.get("me/bookings").json() == []
    assert hold(kabir).is_success
