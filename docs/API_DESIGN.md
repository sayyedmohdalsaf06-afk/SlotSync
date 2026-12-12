# SlotSync API · V1

When Asha picks B12, her browser needs two answers. Did she get the seat? If so, how long does she have to confirm? The first response gives her a **hold**. Only a successful confirmation gives her a **booking reference**.

[OpenAPI contract](openapi.yaml) · [Screens](UI_UX.md) · [How requests are handled](LOW_LEVEL_DESIGN.md)

## Routes

All paths below start with `/api/v1`. Send JSON when a request has a body. Lists are JSON arrays, including `[]` when empty. All times use ISO 8601 with a UTC offset.

| Method and path | Who | Request and result |
| --- | --- | --- |
| `POST /auth/register` | Anyone | Send email and password. Return 201 with the account and sign in. |
| `POST /auth/login` | Anyone | Send email and password. Return 200 with the account and set the session cookie. |
| `GET /auth/me` | Signed in | Return 200 with the current account after a page refresh. |
| `POST /auth/logout` | Anyone | Clear the cookie and return 204 with no body, even if already signed out. |
| `GET /workshops` | Anyone | Return 200 with upcoming workshops, earliest first. |
| `GET /workshops/{workshop_id}` | Anyone | Return 200 with workshop details and a fresh seat list. |
| `POST /workshops/{workshop_id}/holds` | Signed in | Send a seat label. Return 201 for a new hold or 200 for the same live hold. |
| `GET /me/holds` | Signed in | Return 200 with the student's live holds and their original deadlines. |
| `POST /holds/{hold_id}/confirm` | Owner | No body. Return 200 with the booking, including on a retry. |
| `DELETE /holds/{hold_id}` | Owner | Return 204 after release or if already released or expired. A confirmed booking is final. |
| `GET /me/bookings` | Signed in | Return 200 with confirmed bookings, newest confirmation first. |

## Walk through B12

**1. Read the room.** A detail request for workshop 7 returns public seat states. Nobody can discover a student's identity or hold ID from this list.

```json
{
  "id": 7, "title": "Git for Beginners", "venue": "Lab 2",
  "starts_at": "2026-12-19T11:00:00Z", "hold_seconds": 300,
  "seats": [{"label": "B11", "status": "booked"}, {"label": "B12", "status": "available"}]
}
```

**2. Ask for a hold.** Send `{"seat_label":"B12"}` to `POST /api/v1/workshops/7/holds`. Asha receives 201. Her browser uses the two timestamps to start the countdown.

```json
{
  "hold_id": "78f56aca-80c8-4f89-a5ec-7bababcee012",
  "workshop_id": 7, "seat_label": "B12",
  "server_time": "2026-12-19T10:00:00Z",
  "expires_at": "2026-12-19T10:05:00Z"
}
```

Kabir requests B12 from a stale page. He gets 409. The client uses the stable error code to decide what to do next.

```json
{"code": "seat_unavailable", "message": "B12 is no longer available. Refresh the seat list."}
```

**3. Confirm.** Asha sends `POST /api/v1/holds/78f56aca-80c8-4f89-a5ec-7bababcee012/confirm`. If the connection drops after the database commits, the same request returns the same receipt, even after 10:05.

```json
{
  "hold_id": "78f56aca-80c8-4f89-a5ec-7bababcee012",
  "booking_ref": "0c098c99-a8ad-4818-8839-12cc0ab50e24",
  "workshop_id": 7, "seat_label": "B12",
  "title": "Git for Beginners", "venue": "Lab 2",
  "starts_at": "2026-12-19T11:00:00Z", "confirmed_at": "2026-12-19T10:03:00Z"
}
```

## What to do when a request fails

| HTTP | Code | Next action |
| --- | --- | --- |
| 401 | `invalid_credentials`, `sign_in_required` | Show a generic login error or ask the student to sign in again. |
| 403 | `origin_denied` | Stop the write. Check that the page and API have the same origin. |
| 404 | `not_found` | Show the same response for a missing hold and another person's hold. |
| 409 | `email_in_use` | Offer sign-in. |
| 409 | `seat_unavailable`, `workshop_closed` | Refresh availability or return to upcoming workshops. |
| 409 | `hold_exists`, `already_booked` | Open the existing hold or My bookings. |
| 410 | `hold_expired`, `hold_released` | Close review and refresh seats. A new selection requires a new hold. |
| 422 | `invalid_input` | Show a safe correction. Never echo a password. |
| 503 | `temporarily_unavailable` | Check saved state before retrying a write. |

## Session and timing decisions

Use a short-lived signed JWT in an HttpOnly, SameSite=Strict cookie. Require Secure over HTTPS. Serve the UI and API on one origin and reject writes with a missing or unexpected Origin. Logout clears the browser cookie. A copied token remains valid until expiry in this design.

Only the verified session supplies the student ID. Reject unexpected input fields. Return `Cache-Control: no-store` on account, availability and reservation responses. A refreshed hold includes a fresh server time. Its deadline stays fixed.

**Proposed cutoff** · Stop new holds when the workshop starts. Cap each deadline at the start time so a late arrival sees the actual remaining time.
