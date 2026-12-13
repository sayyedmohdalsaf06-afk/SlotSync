import hashlib
import hmac
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import Engine, text

from app.config import Settings
from app.db import DB, Config
from app.errors import Problem

router = APIRouter(prefix="/auth", tags=["Accounts"])
passwords = PasswordHasher()
dummy = passwords.hash("unused placeholder for accounts without a password")
cookie = "slotsync_session"
lifetime = 1800


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class Account(BaseModel):
    id: int
    name: str
    email: str


def apply_limits(db: Engine, key: str, limits: list[tuple[str, int]]) -> None:
    # Commit attempts independently so a rejected login still counts.
    blocked = False
    with db.begin() as conn:
        conn.execute(text("DELETE FROM login_limits WHERE window_end <= now()"))
        for value, limit in limits:
            bucket = hmac.new(key.encode(), value.encode(), hashlib.sha256).hexdigest()
            count = conn.scalar(
                text("""
                INSERT INTO login_limits(bucket,window_end,attempts)
                VALUES (:key,now()+interval '1 minute',1)
                ON CONFLICT (bucket) DO UPDATE SET attempts=login_limits.attempts+1
                RETURNING attempts
            """),
                {"key": bucket},
            )
            blocked |= count > limit
    if blocked:
        raise Problem(429, "rate_limited", "Too many requests. Try again in a minute.")


def limit_ip(db: Engine, config: Settings, request: Request, action: str) -> None:
    client = request.client.host if request.client else "unknown"
    apply_limits(db, config.jwt_secret.get_secret_value(), [(f"{action}:ip:{client}", 30)])


@router.post("/login")
def login(
    body: Credentials, request: Request, response: Response, db: DB, config: Config
) -> Account:
    email = body.email.lower()
    key = config.jwt_secret.get_secret_value()
    client = request.client.host if request.client else "unknown"
    apply_limits(db, key, [(f"email:{email}", 10), (f"ip:{client}", 100)])
    with db.connect() as conn:
        row = (
            conn.execute(
                text("""
            SELECT id, email, name, password_hash, session_version FROM students
            WHERE lower(email)=:email
        """),
                {"email": email},
            )
            .mappings()
            .first()
        )
    hashed = row and row["password_hash"]
    try:
        passwords.verify(hashed or dummy, body.password)
    except VerificationError:
        hashed = None
    if not hashed:
        raise Problem(401, "invalid_credentials", "Check your email and password.")
    return start_session(row, response, config)


def start_session(row: Mapping, response: Response, config: Settings) -> Account:
    key = config.jwt_secret.get_secret_value()
    token = jwt.encode(
        {
            "sub": str(row["id"]),
            "version": row["session_version"],
            "exp": datetime.now(UTC) + timedelta(seconds=lifetime),
        },
        key,
        algorithm="HS256",
    )
    response.set_cookie(
        cookie,
        token,
        httponly=True,
        secure=config.app_origin.startswith("https://"),
        samesite="strict",
        max_age=lifetime,
    )
    return Account.model_validate(row)


def current(request: Request, db: DB, config: Config) -> Account:
    denied = Problem(401, "sign_in_required", "Sign in to continue.")
    try:
        claims = jwt.decode(
            request.cookies.get(cookie, ""),
            config.jwt_secret.get_secret_value(),
            algorithms=["HS256"],
            options={"require": ["exp", "sub", "version"]},
        )
    except jwt.InvalidTokenError:
        raise denied from None
    with db.connect() as conn:
        row = (
            conn.execute(
                text("""
            SELECT id,name,email FROM students WHERE id=:id AND session_version=:version
        """),
                {"id": int(claims["sub"]), "version": claims["version"]},
            )
            .mappings()
            .first()
        )
    if not row:
        raise denied
    return Account.model_validate(row)


Student = Annotated[Account, Depends(current)]


@router.get("/me")
def me(student: Student) -> Account:
    return student


@router.post("/logout", status_code=204)
def logout(response: Response):
    response.delete_cookie(cookie, httponly=True, samesite="strict")
