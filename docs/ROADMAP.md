# SlotSync · Build plan

**First demo target** · 14 December 2026

**Budget** · ₹0 in required software or hosting fees

The first demo should answer one question. Can two people try for the same seat and both trust the result?

## Work in order

| Target | Work | How we’ll know it works |
| --- | --- | --- |
| 12 Dec · Scope and design | Review the [booking rules](PRD.md#booking-rules). Choose the language and framework. Sketch the screens, database tables and requests to hold, release and confirm a seat. | Walk through the B12 example on paper, including what happens at 10:05. Identify exactly where the database prevents a second claim. |
| 13 Dec · Booking logic | Set up the app and PostgreSQL locally. Load a sample workshop and test accounts. Build the hold, release, expiry and confirmation operations. | Run two simultaneous requests against a real database. Check that one succeeds and that a repeated confirmation returns the same reference. |
| 14 Dec · Working demo | Connect sign-in, the workshop page, seat selection, countdown and confirmation. Show the saved booking. | Run the two-window demo below from a fresh setup. |
| Before calling V1 complete | Finish verified email signup, Google Sign-In, password recovery, workshop browsing and booking history. Automate all seven [release checks](PRD.md#seven-checks-before-release). Write setup and test instructions. | A new contributor can start the app, run the tests and repeat the demo without help. |

If time gets tight, keep the demo to one workshop and two test accounts. Keep the simultaneous booking test even if the interface has to stay simple.

## Two-window demo

1. Open two separate browser profiles and sign in as different students. Leave B12 as the only free seat.
2. Load the seat list in both windows. Claim B12 in the first window, then try the same seat in the second without refreshing. Only the first window should show a countdown.
3. Release B12 in the first window. Refresh the second window, claim B12 and confirm it.
4. Reload both windows. The first student should see a full workshop. The second should see one booking with the same reference.

This demo checks what a student sees when a page is out of date. The automated test sends 50 requests together to check what happens when the requests actually overlap.

## Design starting point

Keep accounts, workshops and bookings in separate parts of one application. This is a **modular monolith**. It lets us run one app locally and change the booking logic without scattering it across services.

Use PostgreSQL as the authority on who owns a seat. A page can be seconds out of date. The database must check availability and record the claim as one operation. The [database design](DATABASE_DESIGN.md) explains how both limits work.

## After V1

- **V2 · Completed for the demo.** Seat availability updates every three seconds. Students can cancel bookings, try simulated payments and open QR tickets. Docker, GitHub checks and a repeatable load test are included. The local test completed 100 reads across 10 clients, and exactly one of 50 students won the last seat in the concurrency test. Keep the current database reads and revisit caching when production traffic can be measured.
- **V3 · Handle larger events.** Explore waiting lists, cloud deployment, monitoring and recovery from failures. Consider EventRelay for booking notifications.

## Learning checkpoint

Draw the timeline for two students who both read “B12 is free” before either saves a hold. Explain why disabling the button in one browser cannot protect the seat. Then use the database test to show how the implementation handles that exact timing.
