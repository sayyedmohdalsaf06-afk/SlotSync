import json
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import MagicMock

import pytest
from conftest import client
from sqlalchemy import text

from app.mail import send_smtp

email = {"email": "sam@example.org"}
signup = dict(email, name="Sam", password="a long password")


@pytest.fixture
def inbox(settings, tmp_path, monkeypatch):
    settings.mail_mode = "local"
    settings.local_inbox = tmp_path
    monkeypatch.setattr("app.email_auth.secrets.randbelow", lambda n: 42)
    return tmp_path


def request_code(browser, inbox, reset=False):
    response = browser.post(
        "auth/password/forgot" if reset else "auth/register", json=email if reset else signup
    )
    assert response.status_code == 202, response.text
    challenge = response.json()
    assert list(challenge) == ["challenge_id"]
    message = json.loads((inbox / (challenge["challenge_id"] + ".json")).read_text())
    assert message["code"] == "000042"
    return dict(challenge, code=message["code"])


def test_reset_revokes_session(browser, app, inbox):
    assert (
        browser.post("auth/password/forgot", json={"email": "unknown@example.org"}).status_code
        == 202
    )
    assert not list(inbox.iterdir())
    code = request_code(browser, inbox)
    assert browser.get("auth/me").status_code == 401
    password = "a newer password"
    with client(app) as other:

        def reset(data):
            return other.post(
                "auth/password/reset", json=dict(data, new_password=password)
            ).status_code

        assert reset(code) == 422
        assert browser.post("auth/verify", json=code).status_code == 201
        assert browser.get("auth/me").status_code == 200
        recovery = request_code(other, inbox, True)
        assert reset(recovery) == 204
        assert reset(recovery) == 422
        assert browser.get("auth/me").status_code == 401
        assert (
            browser.post("auth/login", json=dict(email, password=signup["password"])).status_code
            == 401
        )
        assert browser.post("auth/login", json=dict(email, password=password)).status_code == 200


def test_code_limits(browser, db, inbox):
    old = request_code(browser, inbox)
    assert browser.post("auth/register", json=signup).status_code == 429
    with db.begin() as conn:
        conn.execute(text("UPDATE email_send_log SET sent_at=sent_at-interval '61 seconds'"))
    new = request_code(browser, inbox)
    for code in [old] + [dict(new, code="123456")] * 5 + [new]:
        assert browser.post("auth/verify", json=code).status_code == 422


def test_expiry(browser, db, inbox):
    code = request_code(browser, inbox)
    with db.begin() as conn:
        conn.execute(
            text(
                "UPDATE email_challenges SET issued_at=issued_at-interval '6 minutes', expires_at=expires_at-interval '6 minutes'"
            )
        )
    assert browser.post("auth/verify", json=code).status_code == 422


def test_verify_once(browser, app, inbox):
    code = request_code(browser, inbox)

    def verify(_):
        with client(app) as session:
            return session.post("auth/verify", json=code).status_code

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(verify, range(2))) == [201, 422]


def test_smtp_tls(settings, monkeypatch):
    transport = MagicMock()
    monkeypatch.setattr("app.mail.smtplib.SMTP", transport)
    settings.mail_from = "sender@example.org"
    send_smtp(settings, email["email"], "signup", "000042")
    smtp = transport.return_value.__enter__.return_value
    assert [call[0] for call in smtp.method_calls] == ["starttls", "send_message"]
    assert "000042" in smtp.send_message.call_args.args[0].get_content()


def test_gmail_sends_code(settings, monkeypatch):
    import base64
    from email import message_from_bytes
    from unittest.mock import Mock

    from pydantic import SecretStr

    from app.mail import send_gmail

    settings.mail_from = "sender@example.org"
    settings.gmail_client_id = "client"
    settings.gmail_client_secret = SecretStr("secret")
    settings.gmail_refresh_token = SecretStr("refresh")
    token = Mock()
    token.json.return_value = {"access_token": "access"}
    delivery = Mock()
    post = Mock(side_effect=[token, delivery])
    monkeypatch.setattr("app.mail.requests.post", post)
    send_gmail(settings, "student@example.org", "signup", "001234")
    assert post.call_args_list[0].kwargs["data"]["grant_type"] == "refresh_token"
    assert post.call_args_list[1].kwargs["headers"]["Authorization"] == "Bearer access"
    message = message_from_bytes(
        base64.urlsafe_b64decode(post.call_args_list[1].kwargs["json"]["raw"])
    )
    assert message["To"] == "student@example.org"
    assert "001234" in message.get_payload(decode=True).decode()
    delivery.raise_for_status.assert_called_once()
