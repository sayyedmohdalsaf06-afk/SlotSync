# SlotSync database design

A seat belongs to a workshop. A reservation connects a student to that seat. When the student confirms, the same row gets a booking reference. Keeping the original reservation ID lets us find the receipt if the response gets lost.

[PostgreSQL schema](schema.sql) · [Booking rules](PRD.md#booking-rules) · [Application design](ARCHITECTURE.md)

## Entity relationship diagram

Read the lines from left to right. For example, a seat can have many reservations over time. Each reservation belongs to exactly one seat.

```mermaid
erDiagram
    workshops ||--o{ seats : offers
    seats ||--o{ reservations : "has over time"
    students ||--o{ reservations : makes
    students |o--o{ email_challenges : "resets password through"

    email_challenges {
        uuid id PK
        text email
        text purpose
        bigint student_id FK
        text pending_name
        text pending_password_hash
        bytea code_digest
        integer attempts
        timestamptz issued_at
        timestamptz expires_at
        timestamptz consumed_at
    }

    workshops {
        bigint id PK
        text title
        text venue
        timestamptz starts_at
        integer hold_seconds
    }
    seats {
        bigint workshop_id PK, FK
        text label PK
    }
    students {
        bigint id PK
        text email
        text name
        text password_hash
        text google_sub UK
        integer session_version
        timestamptz created_at
    }
    reservations {
        uuid id PK
        bigint student_id FK
        bigint workshop_id FK
        text seat_label FK
        timestamptz held_at
        timestamptz expires_at
        text status
        timestamptz confirmed_at
        uuid booking_ref UK
    }
```

**PK** identifies a row. **FK** links it to a row in another table. **UK** marks a unique value. The two fields in the seat key work together, so two different workshops can both offer B12. Email addresses are unique regardless of case.

## Before a student can book

A signup challenge holds a name and password hash until the student verifies their email. A reset challenge points to an existing student. Replacing a code retires the previous row, even when it has already expired. Purge expired and consumed challenges promptly.

A verified student has exactly one sign-in method, either an Argon2id hash or Google's unique subject ID. A password reset increments the session version to invalidate existing tokens. See [account rules](LOW_LEVEL_DESIGN.md#account-rules) for checks the service must perform.

The separate `login_limits` table counts attempts in one-minute windows shared across workers. Its keys are keyed digests of the address or client IP. Expired buckets are removed on login. Demo limits are 10 attempts per address and 100 per IP per minute.

## Who gets B12?

| Time | Reservation | What the next student sees |
| --- | --- | --- |
| 10:00 | Asha holds B12 until 10:05. | Temporarily held |
| 10:05 | Asha's deadline passes. | Available immediately |
| 10:06 | Kabir claims B12. His transaction marks Asha's hold expired and inserts his own. | Temporarily held |
| 10:07 | Kabir confirms. His row gets a permanent booking reference. | Booked |

There is no separate availability flag to keep in sync. A seat is occupied if a reservation is confirmed or if it is held with a deadline strictly later than the database time. A hold can still say `held` on disk after its deadline. Every availability check must use both status and time.

## How writes work

Use a short transaction at PostgreSQL's default Read Committed isolation level. Lock the signed-in student's row first, then the target seat with `SELECT ... FOR UPDATE`. Read the reservation again in a new statement after acquiring the locks. Take one `clock_timestamp()` reading for the decision. A request may have waited in line past its deadline.

- **Hold.** Within this workshop, find elapsed holds for either this seat or this student. Lock those rows in ID order and mark them expired. Reject any remaining conflict. Insert a new hold using the workshop duration and commit before returning the deadline.
- **Confirm.** Look up the exact reservation by ID and owner. If already confirmed, return its saved reference. Otherwise require a live hold. Set status, confirmation time and a new reference together. At the exact deadline the hold is already too late.
- **Release.** Only the owner can release a live hold by its ID. Repeating an old release cannot change a later reservation. A confirmed booking is cancelled through the separate booking cancellation endpoint; the seat is then released.

Two unique indexes cover held and confirmed rows. One protects each seat, the other limits each student to one place per workshop. If a competing insert hits either limit, roll back and report a conflict. The application enforces ownership, valid transitions and expiry. The schema alone cannot enforce those steps.

## Database checks

Run the [reference SQL](schema.sql) in a disposable, empty PostgreSQL database. The following checks can be used to verify the booking rules.

1. Race 50 students for B12. Check for exactly one saved hold.
2. Have the winner try B13 in the same workshop. Expect a conflict. B12 in another workshop should still work.
3. Try confirming exactly at expiry. Expect rejection. Retire that hold and let another student claim B12.
4. Confirm the new hold twice. Look up the original reference and check that only one booking exists.

The full [release checklist](PRD.md#seven-checks-before-release) also covers browser behavior, account access and recovery after a restart.
