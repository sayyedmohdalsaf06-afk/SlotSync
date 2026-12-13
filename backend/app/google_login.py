"""Google Identity Services exchanges an ID token for a SlotSync session."""

from functools import partial
from time import time
from typing import Literal

import jwt
import requests
from fastapi import APIRouter, Request, Response
from google.auth import exceptions
from google.auth.transport.requests import Request as GoogleRequest
from google.oauth2 import id_token
from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr, StrictBool, StrictInt
from sqlalchemy import text

from app.accounts import Account, limit_ip, start_session
from app.db import DB, Config
from app.errors import Problem

router = APIRouter(prefix="/auth", tags=["Accounts"])


class GoogleSignIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    credential: SecretStr = Field(min_length=1, max_length=8192)


class GoogleIdentity(BaseModel):
    iss: Literal["https://accounts.google.com", "accounts.google.com"]
    aud: str
    exp: StrictInt
    sub: str = Field(pattern=r"^[!-~]{1,255}$")
    email: EmailStr
    email_verified: StrictBool
    name: str | None = None


def verify_google(credential: str, client_id: str) -> GoogleIdentity:
    unavailable = Problem(503, "temporarily_unavailable", "Google sign-in is unavailable.")
    denied = Problem(401, "invalid_credentials", "Could not verify your Google account.")
    if not client_id:
        raise unavailable
    try:
        with requests.Session() as session:
            transport = partial(GoogleRequest(session=session), timeout=5)
            claims = id_token.verify_oauth2_token(credential, transport, audience=client_id)
        identity = GoogleIdentity.model_validate(claims)
    except exceptions.TransportError:
        raise unavailable from None
    except (exceptions.GoogleAuthError, jwt.PyJWTError, ValueError, TypeError):
        raise denied from None
    if identity.aud != client_id or identity.exp <= time() or not identity.email_verified:
        raise denied
    return identity


@router.post("/google")
def google_login(
    body: GoogleSignIn, request: Request, response: Response, db: DB, config: Config
) -> Account:
    limit_ip(db, config, request, "google")
    identity = verify_google(body.credential.get_secret_value(), config.google_client_id)
    email = identity.email.lower()
    name = (identity.name or "").strip() or email.split("@", 1)[0]

    # A Google subject is stable even when its email changes. Never link accounts by email.
    with db.begin() as conn:
        conn.execute(
            text("""
                INSERT INTO students (google_sub, email, name)
                SELECT :sub, :email, :name
                WHERE NOT EXISTS (SELECT 1 FROM students WHERE google_sub = :sub)
                ON CONFLICT DO NOTHING
            """),
            {"sub": identity.sub, "email": email, "name": name},
        )
        # A separate statement sees the winner of a concurrent first sign-in.
        row = (
            conn.execute(
                text("""
                SELECT id, name, email, session_version FROM students WHERE google_sub = :sub
            """),
                {"sub": identity.sub},
            )
            .mappings()
            .first()
        )
        if row is None:
            raise Problem(
                409,
                "use_original_sign_in",
                "This email already has an account. Use your original sign-in method.",
            )
    return start_session(row, response, config)
