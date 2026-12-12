# How SlotSync will handle a booking

**V1 design proposal** · 12 December 2026

Asha and Kabir can both see B12 as free. The important decision happens when they ask to hold it. PostgreSQL lets one request finish its update before the other checks the seat again.

## What runs locally

```text
React page  →  FastAPI application  →  PostgreSQL
               Accounts
               Workshops
               Bookings
```

We'll keep these three parts in one Python application. Accounts identifies the student, Workshops lists events and seats, and Bookings owns every change to a seat. This keeps a booking inside one database transaction. If a step fails, PostgreSQL can undo the whole change.

| Choice | Job in SlotSync |
| --- | --- |
| React, TypeScript and Vite | Show the workshop list, seat picker, countdown and saved bookings. Use plain CSS for the first demo. |
| Python, FastAPI and Pydantic | Handle requests, check inputs and generate an interactive API reference. |
| PostgreSQL | Store seats, deadlines and bookings. Protect competing updates with row locks and unique constraints. |
| SQLAlchemy and Alembic | Group database changes into transactions and keep a versioned record of table changes. |
| Google Identity Services and email delivery | Verify Google identity on the server. Send short-lived codes for signup and password recovery. |
| PyJWT and Argon2id | Verify short-lived sign-in tokens and hash passwords. Derive the student ID from the verified token. |
| pytest and HTTPX | Exercise the API against a separate PostgreSQL test database, including simultaneous requests. |

These tools can run locally without paid services. We can add live updates later. A refresh is enough for the first demo because the server checks every claim.

## What happens when Asha selects B12?

1. The page sends the workshop and seat IDs. The server identifies Asha from her sign-in token.
2. The server starts a transaction. It locks Asha's account row first, then the requested seat row. A lock makes another writer wait its turn.
3. Once it holds both locks, the server reads the current database clock. It checks whether Asha already has a place in this workshop and whether B12 is still available.
4. If both checks pass, it saves a new hold ID and a deadline five minutes away. It commits the transaction before returning the deadline. The locks last only for the database work.
5. Kabir's waiting request now sees the active hold. His page tells him the seat is taken and lets him refresh.

Locking the account also handles two tabs requesting different seats for one student. It briefly queues that student's requests across workshops, an acceptable cost for the first release. This assumes [one seat per student per workshop](PRD.md#scope-to-review).

## When the timer runs out

The countdown is a reminder. The database clock decides whether a hold is valid. Use the actual time after waiting for locks, since the transaction may have started before the deadline.

| Situation | Server decision |
| --- | --- |
| Asha confirms at 10:04:59 with a 10:05 deadline | Save the booking if she still owns that hold. |
| Asha first confirms at 10:05:00 | Reject the expired hold. Kabir can claim the seat immediately. |
| Asha releases an old hold after Kabir claims B12 | Leave Kabir's hold untouched. The IDs differ. |
| Asha booked successfully, lost the response and retries at 10:06 | Look up her saved booking by hold ID before checking expiry. Return the original reference. |

All changes follow the same lock order. Store a unique booking per workshop and seat, per workshop and student, and per hold ID. These checks protect confirmed bookings even if application code makes a mistake.

## First test to build

Start 50 signed-in students together against one free seat. Use independent database connections and verify one successful hold, 49 conflicts and one active hold in PostgreSQL. Then have the winner confirm twice and check that both responses contain the same booking reference.

See the [seven release checks](PRD.md#seven-checks-before-release) for the remaining cases. See the [database design](DATABASE_DESIGN.md) for the tables and constraints.
