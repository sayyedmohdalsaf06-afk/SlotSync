"""Code delivery runs after the challenge transaction commits."""

import base64
import json
import logging
import smtplib
import ssl
from email.message import EmailMessage
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import UUID

import requests

from app.config import Settings

logger = logging.getLogger(__name__)


def deliver_code(config: Settings, challenge_id: UUID, email: str, purpose: str, code: str) -> None:
    try:
        if config.mail_mode == "local":
            # Never mount this directory on the web server.
            folder = config.local_inbox
            folder.mkdir(mode=0o700, parents=True, exist_ok=True)
            with NamedTemporaryFile(mode="w", dir=folder, delete=False) as f:
                json.dump({"email": email, "purpose": purpose, "code": code}, f)
            # Publish the whole message at once, even when a test is polling.
            Path(f.name).replace(folder / f"{challenge_id}.json")
        elif config.mail_mode == "gmail":
            send_gmail(config, email, purpose, code)
        elif config.mail_mode == "smtp":
            send_smtp(config, email, purpose, code)
    except (OSError, smtplib.SMTPException, ValueError, requests.RequestException) as exc:
        # SMTP errors can contain addresses or message contents.
        logger.error("Code delivery failed (%s). Check the mail configuration.", type(exc).__name__)


def send_smtp(config: Settings, email: str, purpose: str, code: str) -> None:
    action = "verify your email" if purpose == "signup" else "reset your password"
    message = EmailMessage()
    message["From"] = str(config.mail_from)
    message["To"] = email
    message["Subject"] = f"SlotSync · Code to {action}"
    message.set_content(
        f"Enter {code} in SlotSync to {action}. It expires in five minutes.\n\n"
        "Do not share this code. If you didn't request it, ignore this email."
    )
    context = ssl.create_default_context()
    if config.smtp_security == "ssl":
        transport = smtplib.SMTP_SSL(
            config.smtp_host, config.smtp_port, timeout=10, context=context
        )
    else:
        transport = smtplib.SMTP(config.smtp_host, config.smtp_port, timeout=10)
    with transport as smtp:
        if config.smtp_security == "starttls":
            smtp.starttls(context=context)
        if config.smtp_user and config.smtp_password:
            smtp.login(config.smtp_user, config.smtp_password.get_secret_value())
        smtp.send_message(message)


def send_gmail(config: Settings, email: str, purpose: str, code: str) -> None:
    action = "verify your email" if purpose == "signup" else "reset your password"
    message = EmailMessage()
    message["From"] = str(config.mail_from)
    message["To"] = email
    message["Subject"] = f"SlotSync · Code to {action}"
    message.set_content(
        f"Enter {code} in SlotSync to {action}. It expires in five minutes.\n\n"
        "Do not share this code. If you didn't request it, ignore this email."
    )
    token_response = requests.post(
        "https://oauth2.googleapis.com/token",
        data={
            "client_id": config.gmail_client_id,
            "client_secret": config.gmail_client_secret.get_secret_value(),
            "refresh_token": config.gmail_refresh_token.get_secret_value(),
            "grant_type": "refresh_token",
        },
        timeout=10,
    )
    token_response.raise_for_status()
    response = requests.post(
        "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
        headers={"Authorization": "Bearer " + token_response.json()["access_token"]},
        json={"raw": base64.urlsafe_b64encode(message.as_bytes()).decode("ascii")},
        timeout=10,
    )
    response.raise_for_status()
