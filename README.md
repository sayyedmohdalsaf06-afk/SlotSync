# SlotSync

SlotSync is a seat reservation app for college workshops. The backend lets students sign in, hold a seat for up to five minutes and confirm it. A hold expires automatically if the student walks away.

**Batch 1 · Backend ready for local testing.** Ten routes are available through FastAPI. The React screens, self-service registration, email codes, password reset and Google Sign-In are planned for later batches.

## Run locally

Use Python 3.12 or 3.13, [uv](https://docs.astral.sh/uv/) and a running PostgreSQL server (tested on 16). These commands assume your local PostgreSQL role can create databases and connect on localhost. If your server requires credentials, adjust both URLs in `backend/.env` before migration.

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

Start the API from `backend/` whenever you need it.

```sh
uv run uvicorn app.main:create_app --factory --port 8123
```

## Try the last-seat race

Open [the interactive API](http://localhost:8123/docs) in a regular window and a private window. Use the exact origin in `.env` so the browser sends the expected Origin header on writes. Expand a route and choose **Try it out**.

1. Sign in with `POST /api/v1/auth/login`. Use `asha@example.org` in one window and `kabir@example.org` in the other. Enter the generated seed password for both.
2. Look up the workshop ID with `GET /api/v1/workshops`. Open the workshop details in both windows.
3. As Asha, send `{"seat_label":"B12"}` to the workshop's holds route. Save the returned `hold_id`. Try the same seat as Kabir. Expect a 409 conflict.
4. As Asha, confirm the hold with its ID. Send the same confirmation again. Both replies should contain the same booking reference. Check `GET /api/v1/me/bookings` in both windows. Only Asha should see the receipt.

The demo workshop has 12 seats. Pick another free label to repeat the exercise. The automated race uses a workshop with only one seat.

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
