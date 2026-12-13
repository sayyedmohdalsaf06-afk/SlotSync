"""Exercise Google's real verifier with a local RSA key and no network traffic."""

import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from time import time

import jwt
import pytest
import requests
from conftest import client, login
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from sqlalchemy import text


@pytest.fixture
def credential(settings, monkeypatch):
    settings.google_client_id = "workshop-client.apps.googleusercontent.com"
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public = key.public_key().public_bytes(Encoding.PEM, PublicFormat.SubjectPublicKeyInfo)

    def certificates(self, request, **kwargs):
        assert request.method == "GET"
        assert request.url == "https://www.googleapis.com/oauth2/v1/certs"
        assert kwargs["timeout"] == 5
        response = requests.Response()
        response.status_code = 200
        response._content = json.dumps({"test": public.decode()}).encode()
        return response

    monkeypatch.setattr(requests.Session, "send", certificates)

    def sign(**overrides):
        now = int(time())
        claims = {
            "iss": "https://accounts.google.com",
            "aud": settings.google_client_id,
            "iat": now - 30,
            "exp": now + 300,
            "sub": "123456",
            "name": "Maya",
            "email": "Maya@example.org",
            "email_verified": True,
            **overrides,
        }
        return {"credential": jwt.encode(claims, key, algorithm="RS256", headers={"kid": "test"})}

    return sign


def test_google_session_follows_subject(browser, credential, db):
    response = browser.post("auth/google", json=credential())
    assert response.status_code == 200
    account = response.json()
    assert account == {"id": account["id"], "name": "Maya", "email": "maya@example.org"}
    assert "HttpOnly" in response.headers["set-cookie"]
    assert browser.get("auth/me").json() == account
    browser.post("auth/logout")
    # A changed email cannot switch the account associated with this subject.
    again = browser.post("auth/google", json=credential(email="new@example.org"))
    assert again.json() == account
    with db.connect() as conn:
        assert conn.execute(
            text("SELECT google_sub, password_hash FROM students WHERE google_sub IS NOT NULL")
        ).all() == [("123456", None)]


def test_google_email_conflict_preserves_original_account(browser, credential):
    result = browser.post("auth/google", json=credential(email="ASHA@example.org"))
    assert result.status_code == 409
    assert result.json()["code"] == "use_original_sign_in"
    assert browser.get("auth/me").status_code == 401
    login(browser, "asha")


def test_invalid_google_credentials(browser, credential, db):
    signed = credential()["credential"]
    header, payload, signature = signed.split(".")
    changed = ("A" if signature[0] != "A" else "B") + signature[1:]
    for body in [
        {"credential": "invalid"},
        {"credential": f"{header}.{payload}.{changed}"},
        credential(iss="https://example.org"),
        credential(aud="different-client"),
        credential(exp=int(time()) - 1),
        credential(email_verified=False),
        credential(email_verified="false"),
        credential(sub=""),
        credential(email="invalid"),
    ]:
        result = browser.post("auth/google", json=body)
        assert result.status_code == 401
        assert result.json()["code"] == "invalid_credentials"
        assert "set-cookie" not in result.headers
        assert body["credential"] not in result.text or body["credential"] == "invalid"
    with db.connect() as conn:
        assert conn.scalar(text("SELECT count(*) FROM students WHERE google_sub IS NOT NULL")) == 0


def test_concurrent_google_registration(app, credential):
    body = credential(name=None)
    gate = Barrier(2, timeout=10)

    def register():
        with client(app) as browser:
            gate.wait()
            response = browser.post("auth/google", json=body)
            assert response.status_code == 200
            return response.json()

    with ThreadPoolExecutor(2) as pool:
        first, second = list(pool.map(lambda _: register(), range(2)))
    assert first == second
    assert first["name"] == "maya"


def test_google_disabled_or_certificates_unavailable(browser, settings, monkeypatch):
    def offline(*args, **kwargs):
        raise requests.Timeout()

    monkeypatch.setattr(requests.Session, "send", offline)
    for client_id in ("", "demo-client"):
        settings.google_client_id = client_id
        response = browser.post("auth/google", json={"credential": "example"})
        assert response.status_code == 503
        assert response.json()["code"] == "temporarily_unavailable"
        assert "set-cookie" not in response.headers
