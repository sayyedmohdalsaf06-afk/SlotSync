from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator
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
