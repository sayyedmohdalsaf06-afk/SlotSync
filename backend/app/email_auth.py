"""Email ownership and password recovery. The same code cannot serve both purposes."""

import hmac
import secrets
from datetime import timedelta
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, BackgroundTasks, Request, Response
from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr, StringConstraints
from sqlalchemy import Connection, text

from app.accounts import Account, cookie, limit_ip, passwords, start_session
from app.db import DB, Config
from app.errors import Problem
from app.mail import deliver_code

router = APIRouter(prefix="/auth", tags=["Accounts"])
Purpose = Literal["signup", "reset"]
NewPassword = Annotated[SecretStr, Field(min_length=12, max_length=128)]


class ResetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr


class Registration(ResetRequest):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    password: NewPassword


class Challenge(BaseModel):
    model_config = ConfigDict(extra="forbid")
    challenge_id: UUID


class Verify(Challenge):
    code: str = Field(pattern=r"^[0-9]{6}$", repr=False)


class Reset(Verify):
    new_password: NewPassword


def secret(config: Config) -> bytes:
    if config.mail_mode == "disabled" or not config.otp_secret:
        raise Problem(
            503, "temporarily_unavailable", "Email verification is not configured on this server."
        )
    return config.otp_secret.get_secret_value().encode()


def digest(key: bytes, challenge_id: UUID, purpose: Purpose, code: str) -> bytes:
    return hmac.digest(key, f"code:{challenge_id}:{purpose}:{code}".encode(), "sha256")


def reserve_send(conn: Connection, key: bytes, email: str, purpose: Purpose) -> None:
    """Serialize the rolling send limit even before an account exists."""
    bucket = hmac.digest(key, f"send:{purpose}:{email}".encode(), "sha256")
    conn.execute(
        text("SELECT pg_advisory_xact_lock(:lock)"),
        {"lock": int.from_bytes(bucket[:8], signed=True)},
    )
    now = conn.scalar(text("SELECT clock_timestamp()"))
    cutoff = now - timedelta(hours=1)
    conn.execute(text("DELETE FROM email_send_log WHERE sent_at <= :cutoff"), {"cutoff": cutoff})
    count, last = conn.execute(
        text("""
        SELECT count(*), max(sent_at) FROM email_send_log WHERE address_key=:bucket
    """),
        {"bucket": bucket},
    ).one()
    if count >= 5:
        raise Problem(
            429, "rate_limited", "Five codes requested in an hour. Please try again later."
        )
    if last and now - last < timedelta(minutes=1):
        raise Problem(429, "rate_limited", "Wait a minute between code requests.")
    conn.execute(
        text("INSERT INTO email_send_log(address_key,sent_at) VALUES (:bucket,:now)"),
        {"bucket": bucket, "now": now},
    )


def issue(
    body: ResetRequest, request: Request, tasks: BackgroundTasks, db: DB, config: Config
) -> Challenge:
    key = secret(config)
    limit_ip(db, config, request, "send")
    email = body.email.lower()
    purpose: Purpose = "signup" if isinstance(body, Registration) else "reset"
    challenge_id = uuid4()
    code = f"{secrets.randbelow(1_000_000):06d}"
    with db.begin() as conn:
        reserve_send(conn, key, email, purpose)
        conn.execute(text("DELETE FROM email_challenges WHERE expires_at <= statement_timestamp()"))
        account = conn.execute(
            text("""
            SELECT id,password_hash IS NOT NULL AS local FROM students WHERE lower(email)=:email
        """),
            {"email": email},
        ).first()
        if purpose == "reset" and (not account or not account.local):
            # Same API shape and quotas for unknown addresses and Google accounts.
            return Challenge(challenge_id=challenge_id)
        if purpose == "signup" and account:
            raise Problem(409, "email_in_use", "An account already exists. Sign in instead.")
        name = hashed = None
        if isinstance(body, Registration):
            name = body.name
            hashed = passwords.hash(body.password.get_secret_value())
        conn.execute(
            text("""
            DELETE FROM email_challenges WHERE lower(email)=:email AND purpose=:purpose
        """),
            {"email": email, "purpose": purpose},
        )
        issued = conn.scalar(text("SELECT clock_timestamp()"))
        conn.execute(
            text("""
            INSERT INTO email_challenges
              (id,email,purpose,student_id,pending_name,pending_password_hash,code_digest,issued_at,expires_at)
            VALUES (:id,:email,:purpose,:student,:name,:hash,:digest,:issued,:expiry)
        """),
            {
                "id": challenge_id,
                "email": email,
                "purpose": purpose,
                "student": account.id if account else None,
                "name": name,
                "hash": hashed,
                "digest": digest(key, challenge_id, purpose, code),
                "issued": issued,
                "expiry": issued + timedelta(minutes=5),
            },
        )
    tasks.add_task(deliver_code, config, challenge_id, email, purpose, code)
    return Challenge(challenge_id=challenge_id)


@router.post("/register", status_code=202)
def register(
    body: Registration, request: Request, tasks: BackgroundTasks, db: DB, config: Config
) -> Challenge:
    return issue(body, request, tasks, db, config)


@router.post("/password/forgot", status_code=202)
def forgot(
    body: ResetRequest, request: Request, tasks: BackgroundTasks, db: DB, config: Config
) -> Challenge:
    return issue(body, request, tasks, db, config)


def invalid_code() -> Problem:
    return Problem(422, "invalid_code", "Check your code or request a new one.")


def consume(conn: Connection, body: Verify, purpose: Purpose, key: bytes):
    """Caller commits unsuccessful attempts too. Successful use deletes the pending credentials."""
    params = {"id": body.challenge_id, "purpose": purpose}
    row = (
        conn.execute(
            text("""
        SELECT * FROM email_challenges WHERE id=:id AND purpose=:purpose
        AND consumed_at IS NULL FOR UPDATE
    """),
            params,
        )
        .mappings()
        .first()
    )
    if not row:
        return None
    if row["expires_at"] <= conn.scalar(text("SELECT clock_timestamp()")) or row["attempts"] >= 5:
        conn.execute(text("DELETE FROM email_challenges WHERE id=:id"), params)
        return None
    if not hmac.compare_digest(
        row["code_digest"], digest(key, body.challenge_id, purpose, body.code)
    ):
        conn.execute(text("UPDATE email_challenges SET attempts=attempts+1 WHERE id=:id"), params)
        return None
    conn.execute(text("DELETE FROM email_challenges WHERE id=:id"), params)
    return row


@router.post("/verify", status_code=201)
def verify(body: Verify, request: Request, response: Response, db: DB, config: Config) -> Account:
    key = secret(config)
    limit_ip(db, config, request, "verify")
    account = None
    with db.begin() as conn:
        pending = consume(conn, body, "signup", key)
        if pending:
            account = (
                conn.execute(
                    text("""
                INSERT INTO students(name,email,password_hash)
                VALUES (:pending_name,:email,:pending_password_hash)
                ON CONFLICT DO NOTHING RETURNING id,email,name,session_version
            """),
                    dict(pending),
                )
                .mappings()
                .first()
            )
    if not pending:
        raise invalid_code()
    if not account:
        raise Problem(409, "email_in_use", "An account already exists. Sign in instead.")
    return start_session(account, response, config)


@router.post("/password/reset", status_code=204)
def reset(body: Reset, request: Request, response: Response, db: DB, config: Config):
    key = secret(config)
    limit_ip(db, config, request, "verify")
    updated = False
    with db.begin() as conn:
        pending = consume(conn, body, "reset", key)
        if pending:
            updated = (
                conn.execute(
                    text("""
                UPDATE students SET password_hash=:hash,session_version=session_version+1
                WHERE id=:student AND lower(email)=:email AND password_hash IS NOT NULL
            """),
                    {
                        "hash": passwords.hash(body.new_password.get_secret_value()),
                        "student": pending["student_id"],
                        "email": pending["email"],
                    },
                ).rowcount
                == 1
            )
    if not updated:
        raise invalid_code()
    response.delete_cookie(
        cookie, httponly=True, samesite="strict", secure=config.app_origin.startswith("https://")
    )
