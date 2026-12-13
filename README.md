# SlotSync

**A workshop booking application that keeps seat reservations consistent when multiple people try to book at the same time.**

[Live demo](https://slotsync-8jzg.onrender.com) · [Architecture](docs/ARCHITECTURE.md) · [Database design](docs/DATABASE_DESIGN.md) · [API design](docs/API_DESIGN.md) · [Test plan](docs/TESTING.md)

![SlotSync workshop catalog](docs/screens/catalog.png)

SlotSync lets users discover workshops, select a seat, and manage their bookings. A temporary hold gives each user time to confirm a selection, while PostgreSQL protects the final reservation from concurrent requests. The application is designed as a modular monolith, with a React frontend and a FastAPI backend.

> **Demo scope:** Checkout is simulated; no real payments are processed. The hosted service uses free infrastructure and may take time to respond after inactivity. Workshop dates and availability can change.

## Features

- **Workshop discovery:** Browse and search upcoming events, view available seats, and switch between grid and list views.
- **Seat reservations:** Hold an available seat, confirm the booking before the hold expires, and view the booking in My bookings. Each account can hold or book one seat per workshop.
- **Tickets and cancellation:** View a booking reference and QR code, or cancel a reservation to release the seat.
- **Accounts:** Sign in with Google or use email registration with verification and password recovery. Google and password accounts are separate sign-in methods.
- **Availability updates:** An open workshop page refreshes seat availability every three seconds.
- **Operations:** The hosted demo uses Render and Neon. An external uptime monitor checks the website, and a manual database snapshot has been restored to a separate branch for inspection. The snapshot is point-in-time; it is not an automated backup schedule.

## How booking remains consistent

A seat map can become outdated while another user is booking. SlotSync treats PostgreSQL as the source of truth:

1. A user selects an available seat and requests a time-limited hold.
2. The backend locks the relevant student and seat rows within a database transaction, then checks existing reservations and hold expiry using the database clock.
3. Partial unique indexes enforce at most one active hold or confirmed booking per seat and at most one per user per workshop.
4. The user confirms before the deadline. Repeating a successful confirmation returns the existing booking rather than creating another one. Expired or released holds no longer block the seat.

The test suite includes a concurrent last-seat scenario. For the schema and transaction details, see [Database design](docs/DATABASE_DESIGN.md) and [Low-level design](docs/LOW_LEVEL_DESIGN.md).

## Technology

| Layer | Technologies |
| --- | --- |
| Frontend | React, TypeScript, Vite, CSS |
| Backend | Python, FastAPI, SQLAlchemy, Alembic |
| Database | PostgreSQL |
| Authentication and email | Google Sign-In, email verification, Gmail API or SMTP |
| Deployment | Docker, Render, Neon |
| Testing | pytest, Playwright, Ruff, ESLint |

## Run locally with Docker

**Requirements:** Docker with Compose, Git, and OpenSSL. The commands below are for macOS or Linux. Run them from the repository root in the same terminal:

```sh
git clone https://github.com/sayyedmohdalsaf06-afk/SlotSync.git
cd SlotSync
export POSTGRES_PASSWORD="$(openssl rand -hex 24)"
export JWT_SECRET="$(openssl rand -hex 32)"
export SEED_PASSWORD="$(openssl rand -hex 12)"
docker compose up --build -d
docker compose exec -e SEED_PASSWORD app uv run --no-dev python -m app.seed
```

Open **http://localhost:3000**. Sign in as `asha@example.org` or `kabir@example.org` using the value of `SEED_PASSWORD` from the same terminal:

```sh
printf '%s\n' "$SEED_PASSWORD"
```

The seed command creates development accounts and sample workshops; rerunning it preserves existing passwords and bookings. Keep the generated credentials private. Email and Google sign-in require additional configuration; demo accounts work without them.

Stop the containers while keeping the database volume:

```sh
docker compose stop
```

Use the same environment values when restarting the existing setup. The Docker Compose configuration binds the app to localhost and is intended for development, not as a complete public deployment.

## Run locally without Docker

**Requirements:** Node.js 22.12 or later, Python 3.12 or 3.13, [uv](https://docs.astral.sh/uv/), and PostgreSQL. Create a development and a separate test database using a local PostgreSQL role with permission to create them:

```sh
cd backend
createdb -h localhost slotsync
createdb -h localhost slotsync_test
uv sync --locked
cp .env.example .env
uv run python - <<'PY'
from pathlib import Path
from secrets import token_hex
path = Path('.env')
content = path.read_text()
content = content.replace('JWT_SECRET=\n', f'JWT_SECRET={token_hex(32)}\n')
content = content.replace('SEED_PASSWORD=\n', f'SEED_PASSWORD={token_hex(12)}\n')
path.write_text(content)
PY
uv run alembic upgrade head
uv run python -m app.seed
```

If PostgreSQL requires credentials, update `DATABASE_URL` and `TEST_DATABASE_URL` in `backend/.env` before running the migrations. Keep the file private. To see the development demo password, read `SEED_PASSWORD` from that file locally.

Start the backend in one terminal:

```sh
cd backend
APP_ORIGIN=http://localhost:5173 uv run uvicorn app.main:create_app --factory --port 8123
```

Start the frontend in a second terminal:

```sh
cd frontend
npm ci
npm run dev
```

Open **http://localhost:5173**. Vite forwards `/api` requests to the backend on port 8123. The interactive API documentation is available at **http://localhost:8123/docs**. Mutating requests require the configured `APP_ORIGIN`.

### Optional account configuration

- **Local email testing:** Set `MAIL_MODE=local` and an independent `OTP_SECRET` in `backend/.env`, then restart the backend. Verification codes are written to `backend/.local-inbox/`; use this mode only for local development.
- **SMTP:** Set `MAIL_MODE=smtp`, configure the SMTP settings and `MAIL_FROM`, and test delivery. See [backend/.env.example](backend/.env.example).
- **Gmail API:** Set `MAIL_MODE=gmail`, `MAIL_FROM`, `GMAIL_CLIENT_ID`, `GMAIL_CLIENT_SECRET`, `GMAIL_REFRESH_TOKEN`, and an independent `OTP_SECRET`. Obtain authorization for the sender account using [scripts/authorize_gmail.py](scripts/authorize_gmail.py). Keep tokens and secrets out of source control.
- **Google Sign-In:** Set `GOOGLE_CLIENT_ID` in the backend and `VITE_GOOGLE_CLIENT_ID` in `frontend/.env.local`. Add `http://localhost:5173` as an authorized JavaScript origin in the Google OAuth web client. Configure the actual HTTPS origin for a deployment. Do not put client secrets in frontend code.

## Tests and quality checks

Run backend checks from `backend/` with `TEST_DATABASE_URL` pointing to a **separate test database**. Tests create and remove isolated schemas:

```sh
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
```

Run frontend checks from `frontend/`:

```sh
npm run lint
npm run build
```

Browser tests need both local servers and a disposable development database. They modify booking data. Install Chromium and run:

```sh
npx playwright install chromium
SEED_PASSWORD="$(sed -n 's/^SEED_PASSWORD=//p' ../backend/.env)" npm run test:e2e
```

Account browser tests also require the local email inbox and a mock Google client ID. See [Test plan](docs/TESTING.md) and the Playwright tests for setup and coverage. Live Google and email provider behavior must be tested separately.

## Project structure

```text
frontend/        React application and browser tests
backend/app/     API, authentication, booking and email logic
backend/migrations/  Database migrations
backend/tests/   Backend tests
docs/            Architecture, product and testing documentation
scripts/         Operational and development utilities
```

## Current limitations

- Payments are simulated; no card details are processed and no payment provider is integrated.
- The app allows one active hold or booking per user per workshop.
- Waiting lists and booking confirmation emails are not implemented.
- A website uptime check does not verify every booking, database, or email workflow.
- The manual database snapshot represents only the moment it was created; confirm the available recovery window and backup options for your Neon plan.

## Documentation

- [Product requirements](docs/PRD.md) and [roadmap](docs/ROADMAP.md)
- [Architecture](docs/ARCHITECTURE.md), [database design](docs/DATABASE_DESIGN.md), and [low-level design](docs/LOW_LEVEL_DESIGN.md)
- [API design](docs/API_DESIGN.md) and [OpenAPI contract](docs/openapi.yaml)
- [Testing](docs/TESTING.md) and [project structure](docs/PROJECT_STRUCTURE.md)
