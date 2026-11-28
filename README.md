# SchemaGuard — Starter Project

This is an intentionally unfinished FastAPI + PostgreSQL project for a database-migration preflight exercise.

## Scenario
An inherited customer service stores legacy email addresses as entered. Some values are missing, blank, or duplicated once whitespace and letter case are normalized. A proposed migration adds a normalized email column and a uniqueness requirement, but the migration has not been designed for the existing data.

## Requirements
- Python 3.11+
- PostgreSQL 14+

## Setup
1. Create a PostgreSQL database, for example `schemaguard`.
2. Load `legacy_customers.sql` into that database (the SQL file is supplied separately as Input 2).
3. Create and activate a virtual environment.
4. Install dependencies: `pip install -r requirements.txt`
5. Copy `.env.example` to `.env` and set `DATABASE_URL`.
6. Run the API: `uvicorn app.main:app --reload`

The starter is deliberately incomplete. The Alembic migration in `alembic/versions/` attempts to enforce uniqueness before resolving existing data. Inspect the records and decide how to handle ambiguous cases before repairing it.

## Useful commands
```bash
alembic upgrade head
pytest -q
```

Do not run the pending migration against valuable data. Use a disposable development database.
