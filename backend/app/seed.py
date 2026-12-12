"""Local demo data. Existing passwords, seats and reservations are preserved."""

from argon2 import PasswordHasher
from pydantic import Field, SecretStr
from sqlalchemy import Engine, create_engine, text

from app.config import DatabaseSettings


class SeedSettings(DatabaseSettings):
    seed_password: SecretStr = Field(min_length=12, max_length=128)


# Title, venue, days from setup, UTC start hour and number of seats.
CATALOG = [
    ("Git for Beginners", "Lab 2", 7, 10, 12),
    ("UI Design in Figma", "Design Studio", 8, 14, 8),
    ("SQL Fundamentals", "Lab 1", 10, 11, 16),
    ("Python Essentials", "Lab 3", 12, 9, 10),
    ("Intro to Machine Learning", "Seminar Hall", 13, 13, 20),
    ("Web Design Basics", "Design Studio", 15, 10, 6),
]


def seed(engine: Engine, password: str, *, full_catalog: bool = False) -> None:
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
        for title, venue, days, hour, capacity in CATALOG if full_catalog else CATALOG[:1]:
            params = {"title": title, "venue": venue, "days": days, "hour": hour}
            workshop = conn.scalar(
                text("""
                SELECT id FROM workshops WHERE title=:title AND venue=:venue
                AND starts_at > now() ORDER BY starts_at LIMIT 1
            """),
                params,
            )
            if workshop is None:
                workshop = conn.scalar(
                    text("""
                    INSERT INTO workshops(title,venue,starts_at)
                    VALUES (:title,:venue,date_trunc('day', now(), 'UTC')
                        + make_interval(days => :days, hours => :hour)) RETURNING id
                """),
                    params,
                )
            conn.execute(
                text("""
                INSERT INTO seats(workshop_id,label) VALUES (:id,:label) ON CONFLICT DO NOTHING
            """),
                [{"id": workshop, "label": f"B{n}"} for n in range(1, capacity + 1)],
            )


if __name__ == "__main__":
    settings = SeedSettings()
    seed(
        create_engine(settings.database_url),
        settings.seed_password.get_secret_value(),
        full_catalog=True,
    )
    print("Demo ready: asha@example.org and kabir@example.org")
