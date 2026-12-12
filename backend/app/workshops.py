from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Path
from pydantic import BaseModel
from sqlalchemy import text

from app.db import DB
from app.errors import missing

router = APIRouter(prefix="/workshops", tags=["Workshops"])
WorkshopId = Annotated[int, Path(gt=0, le=2**63 - 1)]


class Workshop(BaseModel):
    id: int
    title: str
    venue: str
    starts_at: datetime
    hold_seconds: int


class Summary(Workshop):
    available_seats: int


class Seat(BaseModel):
    label: str
    status: Literal["available", "held", "booked"]


class Detail(Workshop):
    seats: list[Seat]


@router.get("")
def workshops(db: DB) -> list[Summary]:
    with db.connect() as conn:
        return (
            conn.execute(
                text("""
            SELECT w.*, count(s.label) FILTER (WHERE r.id IS NULL) AS available_seats
            FROM workshops w LEFT JOIN seats s ON s.workshop_id=w.id
            LEFT JOIN reservations r ON r.workshop_id=w.id AND r.seat_label=s.label
                AND (r.status='confirmed' OR (r.status='held' AND r.expires_at>statement_timestamp()))
            WHERE w.starts_at > statement_timestamp() GROUP BY w.id ORDER BY w.starts_at,w.id
        """)
            )
            .mappings()
            .all()
        )


@router.get("/{workshop_id}")
def detail(workshop_id: WorkshopId, db: DB) -> Detail:
    with db.connect() as conn:
        rows = (
            conn.execute(
                text("""
            SELECT w.*,s.label,CASE WHEN r.status='confirmed' THEN 'booked'
                WHEN r.expires_at > statement_timestamp() THEN 'held'
                ELSE 'available' END AS availability
            FROM workshops w LEFT JOIN seats s ON s.workshop_id=w.id
            LEFT JOIN reservations r ON r.workshop_id=s.workshop_id AND r.seat_label=s.label
                AND r.status IN ('held','confirmed')
            WHERE w.id=:id ORDER BY length(s.label),s.label
        """),
                {"id": workshop_id},
            )
            .mappings()
            .all()
        )
    if not rows:
        raise missing()
    return Detail(
        **rows[0],
        seats=[Seat(label=r["label"], status=r["availability"]) for r in rows if r["label"]],
    )
