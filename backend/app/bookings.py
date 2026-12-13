from datetime import datetime, timedelta
from uuid import UUID

from fastapi import APIRouter, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Connection, text
from sqlalchemy.exc import IntegrityError

from app.accounts import Student
from app.db import DB
from app.errors import Problem, missing
from app.workshops import WorkshopId

router = APIRouter(tags=["Bookings"])


class Selection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    seat_label: str = Field(min_length=1)


class Hold(BaseModel):
    hold_id: UUID
    workshop_id: int
    seat_label: str
    server_time: datetime
    expires_at: datetime


class Booking(BaseModel):
    hold_id: UUID
    booking_ref: UUID
    workshop_id: int
    seat_label: str
    title: str
    venue: str
    starts_at: datetime
    confirmed_at: datetime


def conflict(code: str) -> Problem:
    messages = {
        "already_booked": "You already booked this workshop.",
        "seat_unavailable": "Choose another seat.",
        "hold_exists": "Finish or release your existing hold.",
        "workshop_closed": "This workshop has started.",
    }
    return Problem(409, code, messages[code])


def lock_place(conn: Connection, student: int, workshop: int, label: str):
    # All three writes use this order, including requests from different tabs.
    conn.execute(text("SELECT id FROM students WHERE id=:student FOR UPDATE"), {"student": student})
    seat = conn.execute(
        text("""
        SELECT w.hold_seconds,w.starts_at FROM seats s JOIN workshops w ON w.id=s.workshop_id
        WHERE s.workshop_id=:workshop AND s.label=:label FOR UPDATE OF s
    """),
        {"workshop": workshop, "label": label},
    ).one_or_none()
    if seat is None:
        raise missing()
    return seat


def reserve(conn: Connection, student: int, workshop: int, label: str) -> tuple[Hold, bool]:
    seat = lock_place(conn, student, workshop, label)
    rows = conn.execute(
        text("""
        SELECT id,student_id,seat_label,status,expires_at FROM reservations
        WHERE workshop_id=:workshop AND (student_id=:student OR seat_label=:label)
        AND status IN ('held','confirmed') ORDER BY id FOR UPDATE
    """),
        {"workshop": workshop, "student": student, "label": label},
    ).all()
    # A blocked request may have waited past the deadline.
    now = conn.scalar(text("SELECT clock_timestamp()"))
    if now >= seat.starts_at:
        raise conflict("workshop_closed")
    occupied = False
    for row in rows:
        if row.status == "held" and row.expires_at <= now:
            conn.execute(
                text("UPDATE reservations SET status='expired' WHERE id=:id"), {"id": row.id}
            )
        elif row.student_id == student:
            if row.status == "confirmed":
                raise conflict("already_booked")
            if row.seat_label != label:
                raise conflict("hold_exists")
            return Hold(
                hold_id=row.id,
                workshop_id=workshop,
                seat_label=label,
                server_time=now,
                expires_at=row.expires_at,
            ), False
        else:
            occupied = True
    if occupied:
        raise conflict("seat_unavailable")
    deadline = min(seat.starts_at, now + timedelta(seconds=seat.hold_seconds))
    hold_id = conn.scalar(
        text("""
        INSERT INTO reservations(student_id,workshop_id,seat_label,held_at,expires_at)
        VALUES (:student,:workshop,:label,:now,:deadline) RETURNING id
    """),
        {
            "student": student,
            "workshop": workshop,
            "label": label,
            "now": now,
            "deadline": deadline,
        },
    )
    return Hold(
        hold_id=hold_id,
        workshop_id=workshop,
        seat_label=label,
        server_time=now,
        expires_at=deadline,
    ), True


@router.post("/workshops/{workshop_id}/holds", status_code=201, responses={200: {"model": Hold}})
def hold(
    workshop_id: WorkshopId, body: Selection, student: Student, db: DB, response: Response
) -> Hold:
    try:
        with db.begin() as conn:
            result, created = reserve(conn, student.id, workshop_id, body.seat_label)
    except IntegrityError as exc:
        # Re-read after rollback to classify an index conflict using current state.
        if exc.orig.diag.constraint_name not in {"one_place_per_seat", "one_place_per_student"}:
            raise
        with db.begin() as conn:
            result, created = reserve(conn, student.id, workshop_id, body.seat_label)
    if not created:
        response.status_code = 200
    return result


def locked_hold(conn: Connection, student: int, hold_id: UUID):
    params = {"id": hold_id, "student": student}
    place = conn.execute(
        text("""
        SELECT workshop_id,seat_label FROM reservations WHERE id=:id AND student_id=:student
    """),
        params,
    ).one_or_none()
    if not place:
        raise missing()
    lock_place(conn, student, place.workshop_id, place.seat_label)
    return conn.execute(
        text("""
        SELECT status,expires_at FROM reservations WHERE id=:id AND student_id=:student FOR UPDATE
    """),
        params,
    ).one()


RECEIPTS = """
    SELECT r.id AS hold_id,r.booking_ref,r.workshop_id,r.seat_label,w.title,w.venue,w.starts_at,r.confirmed_at
    FROM reservations r JOIN workshops w ON w.id=r.workshop_id
    WHERE r.student_id=:student AND r.status='confirmed'
"""


@router.post("/holds/{hold_id}/confirm")
def confirm(hold_id: UUID, student: Student, db: DB) -> Booking:
    with db.begin() as conn:
        row = locked_hold(conn, student.id, hold_id)
        if row.status == "released":
            raise Problem(410, "hold_released", "This hold was released.")
        # A retry after commit must recover the receipt even after expiry.
        if row.status != "confirmed":
            now = conn.scalar(text("SELECT clock_timestamp()"))
            if row.status == "expired" or now >= row.expires_at:
                raise Problem(410, "hold_expired", "Your hold expired. Choose an available seat.")
            conn.execute(
                text("""
                UPDATE reservations SET status='confirmed',confirmed_at=:now,booking_ref=gen_random_uuid()
                WHERE id=:id
            """),
                {"now": now, "id": hold_id},
            )
        return Booking.model_validate(
            conn.execute(text(RECEIPTS + " AND r.id=:id"), {"student": student.id, "id": hold_id})
            .mappings()
            .one()
        )


@router.delete("/holds/{hold_id}", status_code=204)
def release(hold_id: UUID, student: Student, db: DB):
    with db.begin() as conn:
        row = locked_hold(conn, student.id, hold_id)
        if row.status == "confirmed":
            raise conflict("already_booked")
        if row.status == "held":
            conn.execute(
                text("""
                UPDATE reservations SET status=CASE WHEN expires_at<=clock_timestamp()
                THEN 'expired' ELSE 'released' END WHERE id=:id
            """),
                {"id": hold_id},
            )


@router.get("/me/holds")
def active_holds(student: Student, db: DB) -> list[Hold]:
    with db.connect() as conn:
        return (
            conn.execute(
                text("""
            SELECT id AS hold_id,workshop_id,seat_label,statement_timestamp() AS server_time,expires_at
            FROM reservations WHERE student_id=:student AND status='held'
            AND expires_at>statement_timestamp() ORDER BY expires_at
        """),
                {"student": student.id},
            )
            .mappings()
            .all()
        )


@router.get("/me/bookings")
def bookings(student: Student, db: DB) -> list[Booking]:
    with db.connect() as conn:
        return (
            conn.execute(text(RECEIPTS + " ORDER BY r.confirmed_at DESC"), {"student": student.id})
            .mappings()
            .all()
        )


@router.delete("/bookings/{hold_id}", status_code=204)
def cancel_booking(hold_id: UUID, student: Student, db: DB):
    with db.begin() as conn:
        row = locked_hold(conn, student.id, hold_id)
        if row.status == "released":
            return
        if row.status != "confirmed":
            raise missing()
        conn.execute(
            text("""
            UPDATE reservations SET status='released',confirmed_at=NULL,booking_ref=NULL
            WHERE id=:id
            """),
            {"id": hold_id},
        )
