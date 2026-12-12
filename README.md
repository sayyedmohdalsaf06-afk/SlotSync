# SlotSync

SlotSync is a seat reservation app for college workshops. Students will be able to pick a seat, hold it for five minutes and confirm their booking.

**Status** · Planning · 12 December 2026

## The last seat

Two students open the same workshop page. Both see that B12 is free. They click at almost the same time. Who gets the seat, and what should the other student see?

SlotSync should give one student a countdown and tell the other that B12 is taken. If the first student walks away, the seat should become available again without anyone having to reset it.

That’s the first scenario we’ll build and test.

## Project notes

- [Product requirements](docs/PRD.md) · What students can do, how the timer works and seven checks for a reliable booking.
- [Build plan](docs/ROADMAP.md) · What to tackle first, how to demo it and what can wait.
- [V1 design](docs/ARCHITECTURE.md) · Follow a seat request from the browser to PostgreSQL.
- [Database design and ER diagram](docs/DATABASE_DESIGN.md) · How a seat hold becomes a confirmed booking.
- [API design](docs/API_DESIGN.md) · Follow a complete request and response, or inspect the [OpenAPI contract](docs/openapi.yaml).
- [Screen wireframes](docs/UI_UX.md) · From browsing workshops to a saved receipt.
- [Low-level design](docs/LOW_LEVEL_DESIGN.md) · See how two simultaneous requests for B12 are resolved.

## Start building

1. [Development plan](docs/DEVELOPMENT_PLAN.md) · Three batches from a clean database to a tested release.
2. [Project structure](docs/PROJECT_STRUCTURE.md) · Where each feature belongs and how to review changes.
3. [Test plan](docs/TESTING.md) · Account checks, booking races and the two-browser demo.

V1 plans email verification, password recovery and Google Sign-In. The repository currently contains design documents and a reference schema. The application has yet to be built.
