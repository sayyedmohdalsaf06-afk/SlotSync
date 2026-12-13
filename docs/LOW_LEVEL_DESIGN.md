# Inside a seat request

[API contract](API_DESIGN.md) · [Screen flow](UI_UX.md) · [Database rules](DATABASE_DESIGN.md)

## Who does what?

| Part | Responsibility |
| --- | --- |
| React seat picker | Keep a selection local until the student presses Hold. Display the deadline or receipt returned by the API. |
| FastAPI route | Validate the path and request body with Pydantic. Check the request origin on writes. For private routes, resolve the signed-in student. |
| Account service | Normalize email, hash passwords with Argon2id and issue short-lived JWT cookies. Verify the signature, expected algorithm, expiry and account on each protected request. |
| Workshop queries | Read workshop details and derive public seat states in one database snapshot. Exclude personal details. |
| Booking service | Decide whether to hold, confirm, release or cancel. Own the transaction and translate known conflicts into the [documented errors](API_DESIGN.md#what-to-do-when-a-request-fails). |
| Database access | Run SQLAlchemy queries using the service's session. Keep commits at the service boundary so a failed operation rolls back together. |

## When two students choose B12

```mermaid
sequenceDiagram
    participant A as Asha
    participant K as Kabir
    participant API as Booking service
    participant DB as PostgreSQL
    A->>API: Hold B12
    API->>DB: Lock Asha, then workshop 7 seat B12
    K->>API: Hold B12
    API->>DB: Lock Kabir, then wait for B12
    DB-->>API: Asha owns the seat lock
    API->>DB: Insert Asha's hold and commit
    API-->>A: 201 with deadline
    DB-->>API: Kabir now owns the seat lock
    API->>DB: Read current hold and end transaction
    API-->>K: 409 seat_unavailable
```

The lock lasts only while the database makes the decision. Asha's five minutes come from the saved deadline. Kabir gets an answer as soon as the first transaction finishes.

## One order for all changes

Use PostgreSQL Read Committed. For confirmation and release, first find the seat using both the hold ID and signed-in student ID. If that lookup fails, return 404.

1. Begin the write transaction. Lock the student row, then the seat row using the full workshop and label key. Two tabs for one student queue at the first lock. Two students choosing B12 queue at the second.
2. Read the relevant reservation rows again after waiting. Lock rows needed for updates in ascending reservation ID order. Use a fresh statement so another transaction's commit is visible.
3. Read `clock_timestamp()` once after locking and use that instant for all deadline comparisons in this decision.
4. Apply the operation below. Commit before returning success. On a failed write, roll back before any further query. Never hold locks while waiting for a browser action.

### Hold

- Reject a missing workshop or seat with 404. At or after the workshop start, return `workshop_closed`.
- Mark elapsed held rows expired for the target seat **or** the student within this workshop. This frees both [unique indexes](schema.sql) without a background task.
- A confirmed seat for this student means `already_booked`. This student’s active hold on the requested seat returns 200 with its original deadline. A different active hold for the same student means `hold_exists`.
- If someone else occupies the seat, return `seat_unavailable`. Otherwise insert a new UUID and set the deadline to the earlier of the workshop start and the decision time plus `hold_seconds`. Return 201.
- If a unique index catches a conflict, roll back and reread the student's place and the seat to classify it. On an uncertain network result, check active holds and bookings before offering a new request. A new request after expiry can create a new hold.

### Confirm or release

Recheck ownership and match the exact reservation ID. Never update all reservations for a seat. Asha's old release must leave Kabir's new hold intact.

| State at decision time | Confirm | Release |
| --- | --- | --- |
| Confirmed | Return the saved receipt, even after the old deadline | 409 already_booked |
| Released | 410 hold_released | 204 |
| Expired, including a held row at or past its deadline | 410 hold_expired | 204 |
| Live hold | Set confirmed status, decision time and a new booking reference in one update. Return 200 | Mark released and return 204 |

If a confirm and release arrive together, the second request reads the first committed outcome. A confirmation retry uses the same hold ID. Only a transition from a live hold generates a reference. A separate cancellation operation releases a confirmed booking and clears its booking reference.

## Restore the screen

On entering a workshop, fetch its public details. For a signed-in student, also load their holds and bookings. Match by workshop ID and prefer a confirmed receipt over an older hold. If responses disagree, fetch again before enabling a new selection. Discard responses for a previous account or workshop.

For a live hold, subtract server time from the deadline and count down using elapsed time in the browser. Recheck on tab return and at zero. If a write times out, show a pending state until a retry or a fresh read establishes the result.

## Checks against the requirements

| [Release check](PRD.md#seven-checks-before-release) | Where the decision happens |
| --- | --- |
| 1 · Refresh during review | Active holds return the stored deadline. |
| 2 · Last-seat race | Seat lock and unique seat index. |
| 3 · Confirm at expiry | The post-lock clock reading must be strictly earlier than expiry. |
| 4 · Repeat an old release | Owner and exact hold ID constrain the update. |
| 5 · Another student's data | Session identity scopes every private read and change. |
| 6 · Lost confirmation | Confirmed row lookup precedes the deadline check. |
| 7 · Two tabs | Student lock and unique student index within the workshop. |

## Account rules

**Email signup.** Trim names and email addresses, reject blank names and apply case-insensitive email lookup. Hash the password with Argon2id. Create a pending signup challenge. Only a successful verification can create a student and start a session. Regular password login requires no code.

**Code delivery.** Generate six digits with a cryptographically secure random generator. Store a keyed digest over the ID, purpose and code using a separate server secret. Send the code by email after committing the challenge. Keep secrets, credentials, tokens and codes out of logs. Use a local test inbox during development. If delivery fails, let the student request a replacement.

**Limits.** Allow one send per address and purpose per minute, at most five per hour, and throttle by IP across addresses. Apply limits before account lookup, including unknown addresses. Rate-limit login attempts too. Use shared counters across workers. Retire the previous challenge in the same transaction that issues the next one. Serialize concurrent sends for the same address and purpose.

**Verification.** Lock the challenge row. Check purpose, unused state, fewer than five failed attempts and database time strictly before expiry. Compare digests in constant time. Commit a failed attempt before returning a generic error. On success, consume the challenge and create or update the account atomically. Never return a session on registration alone.

**Password recovery.** Give the same response for password, Google and unknown addresses. Send mail only for password accounts. On reset, match the challenge to its student and email. Replace the hash and increment the session version in one transaction. Check that version against the signed JWT on every private request.

**Google.** Use the Google Identity Services button with a JavaScript callback. The page posts the credential to SlotSync with the same origin checks as password login. Use Google's server library to verify signature, issuer, client ID and expiry. Require a verified email and a stable subject ID. Look up the account by subject. Never attach a new Google identity by email alone. On first use, reject an email collision and otherwise create a student using the verified email and profile name. Use the email prefix if the display name is missing. Issue the same SlotSync session cookie as password login.
