# How to check SlotSync

This test plan covers account, booking and browser behavior. The [backend suite](../backend/tests/test_api.py) covers seeded login, session checks, booking races, expiry and recovery. The [browser tests](../frontend/e2e/booking.spec.ts) cover the catalog, a two-session booking, a lost confirmation response and a simulated expiry. Account tests cover local code delivery, session revocation and simulated Google sign-in. The backend verifies locally signed test tokens. Live provider checks remain separate. See the [run instructions](../README.md#tests-and-quality-checks).

## Set up a repeatable workshop

Start with a disposable PostgreSQL database, apply migrations and load synthetic accounts for Asha and Kabir. Give workshop 7 seats B11 and B12. Add workshop 8 with another B12. Start each case from a known state. Use a separate test database and refuse cleanup if it matches the development database.

Use pytest for business rules, HTTPX for requests and Playwright for two independent browser profiles. Use a local inbox and a fake Google verifier for routine tests. Verify real provider configuration separately with designated test accounts before enabling public sign-in.

## Account access

| ID | Action | Expected result |
| --- | --- | --- |
| A1 | Register and try to book before verification. Enter a valid code starting with zero. | Registration returns 202 without a session. Booking returns 401. Verification creates one account and signs in. |
| A2 | Submit a code at five minutes, replay a consumed code or swap signup and reset codes. | Each attempt fails. No account or password changes. |
| A3 | Request a resend at 59 seconds and again at 60. Enter five wrong codes. | First resend is limited. Second replaces the code. The fifth failure closes that challenge. Check hourly limits across workers. |
| A4 | Submit the same valid signup code simultaneously from two clients. | Exactly one account and one successful verification. |
| A5 | Sign in by password, sign out and sign in again. | No routine OTP. Logout clears the cookie. A request without it returns 401. |
| A6 | Request recovery for password, unknown and Google addresses. Reset the password account. | Same 202 response shape for all. Only the eligible inbox receives mail. Old password and existing sessions fail. New password works. |
| A7 | Sign in with Google twice. Try a wrong audience, invalid signature, expired token and unverified email. | Valid subject maps to one account. Invalid tokens never create a session. |
| A8 | Present a new Google subject matching a password account's email. | 409. Original account and bookings stay unchanged. |
| A9 | Send a write from an unexpected origin. Inspect logs after an unsuccessful login. | 403 for the write. Logs contain no passwords, tokens or codes. |

## Booking checks

These IDs follow the [seven product checks](PRD.md#seven-checks-before-release).

| ID | Exercise | Evidence to collect |
| --- | --- | --- |
| B1 | Hold B12, refresh, confirm and open My bookings. | Original deadline and one saved receipt. |
| B2 | Send 50 different students for B12 together. | One 201, 49 seat conflicts and one active database row. |
| B3 | Confirm immediately before, exactly at and after expiry in separate runs. | Only the first succeeds. A new claimant can take the expired seat immediately. |
| B4 | Release, let Kabir claim the seat, then replay Asha's release. | 204 on replay. Kabir's hold is unchanged. |
| B5 | Try another student's hold ID and read personal lists. | Private write returns 404. Lists contain only the signed-in student's records. |
| B6 | Double-click confirm, drop the response after commit, restart the app and retry after expiry. | Same reference and exactly one confirmed row. |
| B7 | Request B11 and B12 in two tabs as Asha, then claim B12 in workshop 8. | One place in workshop 7. Workshop 8 remains independent. |

For B2, synchronize the clients before sending requests and use independent transactions. Confirm requests overlap. Fail on timeouts or server errors even if only one student wins. For B3, use controlled timestamps for exact boundary tests. Also hold a database lock until the deadline passes to verify the service reads time after waiting.

## Before release

Run the [two-window demo](#two-window-demo) on desktop and a narrow screen. Check keyboard navigation, visible focus, timer announcements, full workshops and a lost network response. Verify a late hold ends when the workshop starts. Record the commit, environment, pass counts and any skipped provider checks. A skipped check stays open.

## Two-window demo

1. Open two separate browser profiles and sign in as different students. Select the same available seat in both.
2. Hold the seat in the first window, then try to hold it in the second. The second request should not acquire the seat.
3. Release the first hold, refresh the second window, then hold and confirm the seat there.
4. Reload both windows. Confirm the second account sees its booking and the first does not.
