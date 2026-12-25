# Local development

## Prerequisites

- Node.js 22+
- npm 10+
- Python 3.13+
- uv
- A Supabase project

Docker is optional for local development. 

## Environment

```bash
copy .env.example .env
```

If `DATABASE_URL` is empty, the backend starts and reports the database as unconfigured.

## Backend

```bash
cd backend
uv sync
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Health: `http://localhost:8000/health`

## Worker

```bash
cd backend
uv run python -m app.workers.runner
```

The worker polls the TMS and writes to the shared Supabase database. Run only one per TMS key.

## Frontend

```bash
cd frontend
npm install
npm run dev
```

Console: `http://localhost:3000`

To run a production build beside `npm run dev`, set `NEXT_DIST_DIR=.next-prod`.

## Migrations

Do not run migrations until `DATABASE_URL` points at the Supabase database.

```bash
cd backend
uv run alembic upgrade head
```

Use the direct Supabase connection string for migrations when both pooler and direct URLs are available.

## Checks

```bash
cd backend
uv run ruff check .
uv run pytest

cd ../frontend
npm run lint
npm run typecheck
```
