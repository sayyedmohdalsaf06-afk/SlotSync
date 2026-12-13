# From design to a working workshop

**First demo target · 14 December 2026.** Asha and Kabir open the same workshop. Only one gets B12. That student can confirm, refresh and still see the receipt.

The demo uses seeded accounts and one workshop. Batch 3 adds self-service signup, recovery and Google sign-in. The dates below are targets. Use the exit checks to decide what is ready.

## Batch 1 · Get the booking rules running

Implemented for local testing. See the [setup and demo](../README.md#run-locally).

| Order | Work | Exit check |
| --- | --- | --- |
| 1 | Create the [backend layout](PROJECT_STRUCTURE.md), settings, dependency lockfile, PostgreSQL connection and first Alembic migration. Seed two test users and one workshop. | A fresh database migrates successfully. A second seed run creates no duplicates. |
| 2 | Add password login for seeded users, session lookup, logout, workshop list and seat details. | Two independent sessions see the same seat list. A signed-out request cannot hold a seat. |
| 3 | Add hold, release, confirmation and personal lists. Exercise competing requests before building the UI. | B2–B7 pass at the API and database layers. |

## Batch 2 · Put the demo in two browsers

Implemented. Follow the [two-window walkthrough](../README.md#try-the-last-seat-race).

| Order | Work | Exit check |
| --- | --- | --- |
| 4 | Create the React app and same-origin proxy. Connect sign-in, workshop details and available seats. | A student can choose B12 by keyboard. |
| 5 | Add countdown, refresh recovery, release, confirmation and receipts. | B1 passes. A lost confirmation response produces one receipt after retry. |
| 6 | Run the [demo](ROADMAP.md#two-window-demo) and reproduce it from a fresh checkout. | Record the test results and setup steps. Keep the concurrency check even if visual polish slips. |

## Batch 3 · Complete V1

Implemented for local testing. Before public release, verify SMTP delivery and Google sign-in with real test accounts on the deployment origin. See [account setup](../README.md#configure-account-access).

| Order | Work | Exit check |
| --- | --- | --- |
| 7 | Add registration, email delivery, verification, resend limits and password recovery. | A1–A6 pass with a local inbox. Check delivery separately before enabling real email. |
| 8 | Add Google Identity Services and server verification. Configure allowed origins for the actual deployment. | A7–A9 pass. Check a real test account and the existing-email conflict. |
| 9 | Review all 15 API operations against the contract. Run the release suite, document configuration and write a short walkthrough of the seat race. | All [acceptance checks](TESTING.md) pass. A new contributor can repeat the demo and explain the winning transaction. |

## What could delay the release?

- **Provider setup.** Development can run with a local inbox and test identities for ₹0. Real delivery may require a verified domain or a paid plan. Keep external integrations disabled until configured. Never enable test identities in production.
- **Time pressure.** Keep the first demo small. Defer payments, live updates, caching and infrastructure automation to the [later roadmap](ROADMAP.md#after-v1).
- **Disagreement between UI and database.** Treat the saved reservation as authoritative. Reproduce the issue at the API before changing the countdown.
