# Project structure

SlotSync uses a React frontend, a FastAPI backend, and a PostgreSQL database. The backend groups account, workshop, and booking behavior into modules within one application.

```text
SlotSync/
├── README.md                  Setup, features, and project overview
├── docs/                      Product, architecture, API, and testing documentation
├── backend/
│   ├── .env.example           Development configuration template
│   ├── pyproject.toml         Dependencies and Python tool settings
│   ├── migrations/            Alembic migrations and reference SQL
│   ├── app/
│   │   ├── main.py            Application factory and middleware
│   │   ├── accounts.py        Sessions and password login
│   │   ├── email_auth.py      Email verification and password recovery
│   │   ├── google_login.py    Google identity verification
│   │   ├── mail.py            Email delivery
│   │   ├── workshops.py       Workshop and seat queries
│   │   └── bookings.py        Holds, confirmations, and cancellations
│   └── tests/                 API, account, and booking tests
├── frontend/
│   ├── public/                Static assets
│   ├── src/                   React components, API client, and styles
│   └── e2e/                   Playwright browser tests
├── scripts/                   Development and operational utilities
├── Dockerfile
└── compose.yaml               Local application and PostgreSQL services
```

## Working conventions

- Use database migrations for schema changes and keep the reference schema aligned.
- Keep credentials, signing keys, tokens, and local environment files out of version control.
- Use a separate test database and run the relevant backend or frontend checks before submitting changes.
- Update the API and design documentation when externally visible behavior changes.

See the [README](../README.md) for setup and the [test plan](TESTING.md) for verification.
