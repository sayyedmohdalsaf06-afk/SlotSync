# SlotSync

SlotSync is a seat reservation app for college workshops. The backend lets students sign in, hold a seat for up to five minutes and confirm it. A hold expires automatically if the student walks away.

**V2 demo.** Browse six workshops, reserve a seat and find your receipt in My bookings. Use a demo account immediately, or configure email signup, password recovery and Google Sign-In below.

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

Upgrading from an earlier batch? Keep your existing `backend/.env`. In `backend/`, run `uv sync --locked`, then `uv run alembic upgrade head`. Run `uv run python -m app.seed` if you still need the sample workshops.

### Configure account access

**Local email.** In `backend/.env`, set `MAIL_MODE=local` and set `OTP_SECRET` to a new value from `openssl rand -hex 32`. Keep it separate from `JWT_SECRET`. Restart FastAPI. Create an account and open the newest JSON file in `backend/.local-inbox/`. Enter the six digits within five minutes. Keep this folder private and use it only on localhost. Regular password sign-in skips the code. Forgot password sends a fresh code and a successful reset signs out all existing sessions.

**Real email.** Keep a separate OTP secret, set `MAIL_MODE=smtp` and configure the SMTP settings and verified sender in [the environment template](backend/.env.example). Use STARTTLS on port 587 or SSL on 465 as specified by your provider. Test delivery before opening registration.

**Google.** Create a Google web client and add `http://localhost:5173` as an authorized JavaScript origin. Set its public ID in `backend/.env` as `GOOGLE_CLIENT_ID` and in `frontend/.env.local` as `VITE_GOOGLE_CLIENT_ID`. Restart both services and rebuild any production bundle. Add your actual HTTPS origin before deployment. Never put a client secret in the frontend.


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

For the two account tests, enable local email and export `SLOTSYNC_TEST_INBOX="$(cd ../backend && pwd)/.local-inbox"` from the frontend directory. Export `VITE_GOOGLE_CLIENT_ID=mock.apps.googleusercontent.com` before starting Vite and running Playwright in the same environment. The Google browser test simulates the provider. The signup test books B1 in the SQL workshop.

## Check the backend

From `backend/`, run the following with a separate test database. Each test migrates an isolated schema and removes that schema afterward.

```sh
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
```

The server's `/openapi.json` describes the running endpoints. The [V1 contract](docs/openapi.yaml) lists all 16 operations.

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

## V2 in three phases

1. **Browse and book.** The workshop catalog has an updated desktop and mobile layout. Open workshop pages check seat availability every three seconds. Cancel a confirmed booking from its receipt to make the seat available again.
2. **Checkout and tickets.** On the hold review screen, select an approved or declined demo card. A decline leaves the hold active until its original deadline. Confirmation produces a QR code containing the booking reference. This checkout simulates payment locally.
3. **Run and verify.** GitHub Actions checks the backend, frontend, and browser flows. To run the read load test against a seeded instance, use `python scripts/load_test.py http://localhost:3000 --clients 10 --requests 100`. It reports throughput and the time within which 95% of requests finished.

### Run the V2 demo with Docker

From the repository root, use the same terminal for these commands. Save the generated database and session credentials privately if you plan to reuse the database volume.

```sh
export POSTGRES_PASSWORD="$(openssl rand -hex 24)"
export JWT_SECRET="$(openssl rand -hex 32)"
export SEED_PASSWORD="$(openssl rand -hex 12)"
docker compose up --build -d
docker compose exec -e SEED_PASSWORD app uv run --no-dev python -m app.seed
```

Open http://localhost:3000 and sign in as `asha@example.org` with the seed password. Use `docker compose stop` to stop the demo and keep its database.

## Public HTTPS launch

The launch configuration runs on a Docker host with persistent storage. Point the public hostname at that server, allow inbound TCP ports 80 and 443, and register the exact HTTPS origin in the Google web client's authorized JavaScript origins.

In a private root `.env` on that server, set `PUBLIC_HOST` (hostname only), `GOOGLE_CLIENT_ID`, `MAIL_FROM`, `SMTP_HOST`, and your provider's SMTP credentials. The default is STARTTLS on port 587. Set `SMTP_SECURITY=ssl` and `SMTP_PORT=465` for implicit TLS. Generate independent values with `openssl rand -hex 32` for each of `POSTGRES_PASSWORD`, `JWT_SECRET`, and `OTP_SECRET`. Keep those values across restarts.

Use Docker Compose 2.24.4 or later. Start with a separate project name to keep the production database independent of the demo.

```sh
docker compose -p slotsync-live -f compose.yaml -f compose.launch.yaml up -d --build
```

Caddy obtains the HTTPS certificate. PostgreSQL stores bookings in a named volume. Populate the workshop and seat inventory for the launch event before testing booking. The development seed creates synthetic accounts and sample workshops.

Verify signup and password recovery with a real inbox, then sign in with a separate Google test account. Confirm a seat, sign out, sign back in, and check the same booking reference. Repeat the receipt check after restarting the app.
