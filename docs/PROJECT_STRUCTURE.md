# Where the code will live

SlotSync will have one FastAPI application, one React client and one PostgreSQL database. This is the target layout. Batch 1 keeps each backend feature in one Python module until it needs a package. The environment template lives in backend/.env.example. Create folders as their first features land.

```text
SlotSync/
├── README.md
├── docs/                     Product decisions, API and database references
├── backend/
│   ├── pyproject.toml        Dependencies and Python tool settings
│   ├── migrations/           Alembic schema changes
│   ├── app/
│   │   ├── main.py           Build the application and register routes
│   │   ├── config.py         Validate environment settings
│   │   ├── db.py             Connection pool and session factory
│   │   ├── accounts/         Signup, Google, email delivery and sessions
│   │   ├── workshops/        Workshop details and seat availability
│   │   └── bookings/         Holds, releases, confirmations and receipts
│   └── tests/                Unit, API and PostgreSQL tests
├── frontend/
│   ├── package.json
│   └── src/
│       ├── api/              HTTP client and response types
│       ├── features/         Account, workshop and booking screens
│       └── components/       Shared controls and accessible feedback
├── e2e/                      Browser journeys
├── .env.example              Setting names with safe sample values
└── .gitignore
```

## Follow one change

Suppose Asha reports that refreshing B12 restarts the timer. First check the response from `GET /me/holds`. If the deadline changed, add a regression test under backend tests and fix the booking service. If it stayed fixed, check how the React review screen calculates time left. This separates a display bug from a booking rule.

## Conventions

- **Python** · Use type hints, snake_case functions and PascalCase models. Format and lint with Ruff. Keep validation in Pydantic models, HTTP responses in routes and transaction decisions in services.
- **TypeScript** · Enable strict checking. Use PascalCase for components and camelCase for functions. Run ESLint and Prettier. Keep HTTP details in the API client. Display errors by stable code.
- **Database** · Store timezone-aware timestamps. Write a migration for each schema change and review the generated SQL. Keep the [reference schema](schema.sql) aligned. Once migrations exist, use them to create the database.
- **Configuration** · Separate application and test database URLs. Keep signing keys, code digest keys, mail credentials and local environment files out of Git. Commit lockfiles. Use a same-origin development proxy for API calls.
- **Review** · Keep commits focused, for example `fix: preserve the hold deadline after refresh`. Include the relevant test and update the contract if behavior changes. Record the exact commands in the README when the tools are installed.

[Build order](DEVELOPMENT_PLAN.md) · [Test cases](TESTING.md)
