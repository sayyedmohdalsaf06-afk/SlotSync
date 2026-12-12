"""Local demo data. Existing passwords, seats and reservations are preserved."""

from argon2 import PasswordHasher
from pydantic import Field, SecretStr
from sqlalchemy import Engine, create_engine, text

from app.config import DatabaseSettings


class SeedSettings(DatabaseSettings):
    seed_password: SecretStr = Field(min_length=12, max_length=128)


def seed(engine: Engine, password: str) -> None:
    hasher = PasswordHasher()
    with engine.begin() as conn:
        conn.execute(text("SELECT pg_advisory_xact_lock(728405)"))
        for name in ("Asha", "Kabir"):
            conn.execute(
                text("""
                INSERT INTO students(name, email, password_hash)
                VALUES (:name, :email, :hash) ON CONFLICT DO NOTHING
            """),
                {
                    "name": name,
                    "email": f"{name.lower()}@example.org",
                    "hash": hasher.hash(password),
                },
            )
        workshop = conn.scalar(
            text("""
            SELECT id FROM workshops WHERE title='Git for Beginners' AND venue='Lab 2'
            AND starts_at > now() ORDER BY starts_at LIMIT 1
        """)
        )
        if workshop is None:
            workshop = conn.scalar(
                text("""
                INSERT INTO workshops(title,venue,starts_at)
                VALUES ('Git for Beginners','Lab 2',now()+interval '7 days') RETURNING id
            """)
            )
        conn.execute(
            text("""
            INSERT INTO seats(workshop_id,label) VALUES (:id,:label) ON CONFLICT DO NOTHING
        """),
            [{"id": workshop, "label": f"B{n}"} for n in range(1, 13)],
        )


if __name__ == "__main__":
    settings = SeedSettings()
    seed(create_engine(settings.database_url), settings.seed_password.get_secret_value())
    print("Demo ready: asha@example.org and kabir@example.org")
