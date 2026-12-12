# SlotSync

SlotSync is a seat reservation app for college workshops. The backend lets students sign in, hold a seat for up to five minutes and confirm it. A hold expires automatically if the student walks away.

**Batch 2 · Working React client and FastAPI backend.** Browse six sample workshops, search by title or venue, filter by topic and sort by remaining seats. Sign in with a seeded account to reserve a seat. Self-service registration, email verification, password recovery and Google Sign-In are scheduled for Batch 3.

![SlotSync workshop catalog](docs/screens/catalog.png)

[Desktop seat review](docs/screens/review.png) · [Mobile seat review](docs/screens/mobile.png)

## Run locally

Use Node.js 22.12+ (tested on 24), npm, Python 3.12 or 3.13, [uv](https://docs.astral.sh/uv/) and a running PostgreSQL server (tested on 16). These commands assume your local PostgreSQL role can create databases and connect on localhost. If your server requires credentials, adjust both URLs in `backend/.env` before migration.

From a fresh checkout on macOS or Linux, run these setup commands once.

```sh
cd backend
createdb -h localhost slotsync
createdb -h localhost slotsync_test
uv sync --locked
cp .env.example .env
uv run python - <<'PY'
from pathlib import Path
from secrets import token_hex
path = Path(".env")
template = path.read_text()
path.write_text(template.replace("JWT_SECRET=\n", f"JWT_SECRET={token_hex(32)}\n")
                .replace("SEED_PASSWORD=\n", f"SEED_PASSWORD={token_hex(12)}\n"))
PY
uv run alembic upgrade head
uv run python -m app.seed
```

Keep `.env` private. The seed command creates two local demo accounts with the generated `SEED_PASSWORD`. Running it again preserves their passwords and bookings. Use it only in development.

### Start both services

If you already ran Batch 1, keep your existing environment file. Run `uv run python -m app.seed` in `backend/` to add the new workshops.

In the first terminal, from `backend/`, start FastAPI with the browser origin allowed for sign-in and booking changes.

```sh
APP_ORIGIN=http://localhost:5173 uv run uvicorn app.main:create_app --factory --port 8123
```

In a second terminal, from the repository root, start the frontend.

```sh
cd frontend
npm ci
npm run dev
```

Go to [http://localhost:5173](http://localhost:5173). Use localhost consistently. Vite forwards API requests to port 8123. For Swagger-only testing at [the interactive API](http://localhost:8123/docs), restart FastAPI with `APP_ORIGIN=http://localhost:8123` instead.

## Try the last-seat race

1. Open the app in a normal window and a private window. Sign in as `asha@example.org` and `kabir@example.org` respectively, using the generated seed password.
2. Open **Git for Beginners** and select B12 in both windows. Press **Hold B12** in Asha's window first. Kabir will see the seat become unavailable when he tries to hold it or refreshes.
3. Reload Asha's page. Her original deadline still applies. Release the seat and refresh Kabir's view.
4. As Kabir, hold B12 and confirm. Find the receipt in **My bookings**. Asha's account should have no record of Kabir's booking.

The Git workshop has 12 seats. Pick another free label to repeat the exercise. The automated backend race uses a workshop with only one seat.

## Check the frontend

From `frontend/`, run `npm run lint` and `npm run build`. For browser tests, use a fresh disposable development database with both servers running as above. The two-student test books B12 permanently in that database. It skips when the seed password is absent. The expiry test simulates a short deadline.

```sh
npx playwright install chromium
SEED_PASSWORD="$(sed -n 's/^SEED_PASSWORD=//p' ../backend/.env)" npm run test:e2e
```

## Check the backend

From `backend/`, run the following with a separate test database. Each test migrates an isolated schema and removes that schema afterward.

```sh
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
```

The server's `/openapi.json` describes the running endpoints. The [V1 contract](docs/openapi.yaml) also includes the five future account routes.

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
