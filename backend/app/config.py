from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import EmailStr, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url


class DatabaseSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str

    @field_validator("database_url")
    @classmethod
    def postgres_only(cls, url: str) -> str:
        if make_url(url).drivername != "postgresql+psycopg":
            raise ValueError("Use a postgresql+psycopg URL")
        return url


class Settings(DatabaseSettings):
    jwt_secret: SecretStr = Field(min_length=32)
    app_origin: str = "http://localhost:8123"

    google_client_id: str = ""
    otp_secret: SecretStr | None = Field(default=None, min_length=32)
    mail_mode: Literal["disabled", "local", "smtp", "gmail"] = "disabled"
    local_inbox: Path = Path(".local-inbox")
    smtp_host: str = ""
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_security: Literal["starttls", "ssl"] = "starttls"
    smtp_user: str = ""
    smtp_password: SecretStr | None = None
    mail_from: EmailStr | None = None
    gmail_client_id: str = ""
    gmail_client_secret: SecretStr | None = None
    gmail_refresh_token: SecretStr | None = None

    @model_validator(mode="after")
    def check_mail(self):
        if self.mail_mode == "disabled":
            return self
        if self.otp_secret is None or self.otp_secret == self.jwt_secret:
            raise ValueError("Set OTP_SECRET to a separate random signing key")
        if self.mail_mode == "local" and urlsplit(self.app_origin).hostname not in {
            "localhost",
            "127.0.0.1",
            "::1",
        }:
            raise ValueError("Local mail capture is restricted to loopback origins")
        if self.mail_mode == "gmail" and not all(
            (
                self.mail_from,
                self.gmail_client_id,
                self.gmail_client_secret,
                self.gmail_refresh_token,
            )
        ):
            raise ValueError("Configure the Gmail sender and OAuth credentials")
        if self.mail_mode == "smtp":
            if not self.smtp_host or not self.mail_from:
                raise ValueError("Set SMTP_HOST and MAIL_FROM for SMTP delivery")
            if bool(self.smtp_user) != bool(self.smtp_password):
                raise ValueError("Provide both SMTP_USER and SMTP_PASSWORD or neither")
        return self

    @field_validator("app_origin")
    @classmethod
    def check_origin(cls, value: str) -> str:
        origin = urlsplit(value)
        if not origin.hostname or origin.username or origin.path or origin.query or origin.fragment:
            raise ValueError("Expected a single origin without a path")
        if origin.scheme != "https" and not (
            origin.scheme == "http" and origin.hostname in {"localhost", "127.0.0.1", "::1"}
        ):
            raise ValueError("Use HTTPS outside local development")
        return value
