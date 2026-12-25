# Dellivery NDR Rescue Platform

AI-assisted recovery of failed cash-on-delivery deliveries. The platform polls NDRs from the Dellivery TMS, messages the customer in English, Hindi, Hinglish or Tamil, agrees on a fix, writes it to the TMS, and shows the desk what happened.

**AI understands the customer. The backend decides what is allowed. The TMS performs the operation.**

![Operations console](docs/screenshots/after/desktop-2-overview.png)

## How it works

- A worker polls the NDR feed, stores each case once, and sends the first message.
- The customer replies in a web chat at `/chat/{conversation_id}`.
- Local rules and Gemini read the message. Phone numbers and addresses are removed before anything is sent to Gemini.
- The backend checks dates, slots, pincodes and consent, asks for a yes, then writes to the TMS.
- Each write stores its idempotency key first and is confirmed by reading the shipment back.
- After one unanswered reminder, the case goes to the desk. An operator can take over any conversation.
- Each brand can set its tone, allowed actions, languages and an optional voice call.

Details: `ARCHITECTURE.md`, `docs/architecture/` and `docs/decisions/architecture-decisions.md`. Requirements: `REQUIREMENT.md`.

## Stack

| Layer | Technology |
|---|---|
| Frontend | Next.js, TypeScript, Tailwind CSS, shadcn/ui |
| Backend | Python, FastAPI, Pydantic, SQLAlchemy, Alembic, HTTPX |
| Database | Supabase PostgreSQL |
| Model | Gemini, behind a provider interface |
| Live updates | Polling from the console |
| Deployment | Docker Compose, AWS EC2 |

## Prerequisites

- Node.js 22+
- npm 10+
- Python 3.13+
- uv
- Supabase, TMS sandbox and Gemini credentials

Do not install local PostgreSQL for this project. Do not add a PostgreSQL container.

## Setup

```bash
copy .env.example .env
```

Fill in `DATABASE_URL`, `TMS_API_KEY` and `LLM_API_KEY`. Without a working model key the agent still runs on its local rules.

### Backend

```bash
cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Health: [http://localhost:8000/health](http://localhost:8000/health)

### Worker

```bash
cd backend
uv run python -m app.workers.runner
```

Without the worker nothing is ingested, and no first messages or reminders are sent.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Console: [http://localhost:3000](http://localhost:3000)

## Environment

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | Backend SQLAlchemy access to Supabase |
| `SUPABASE_URL` | Supabase project URL, currently unused |
| `SUPABASE_ANON_KEY` | Currently unused |
| `SUPABASE_SERVICE_ROLE_KEY` | Server only, currently unused |
| `TMS_BASE_URL` / `TMS_API_KEY` | Dellivery TMS sandbox |
| `LLM_API_KEY` / `LLM_MODEL` / `LLM_FALLBACK_MODELS` | Model provider |
| `OPS_API_TOKEN` | Operator sign-in. Required when `APP_ENV=production` |
| `EVAL_HOOKS_ENABLED` | Turns on `/api/eval/...` |
| `NEXT_PUBLIC_API_URL` | Frontend API base URL |

The other settings are described in `.env.example`.

Never expose `DATABASE_URL` or `SUPABASE_SERVICE_ROLE_KEY` to the browser.

Runtime traffic may use the Supabase pooler. Prefer the direct connection string for Alembic migrations.

## Commands

| Task | Command |
|---|---|
| Backend tests | `cd backend && uv run pytest` |
| Backend lint | `cd backend && uv run ruff check .` |
| Frontend lint | `cd frontend && npm run lint` |
| Frontend types | `cd frontend && npm run typecheck` |
| Frontend tests | `cd frontend && npm test` |
| Browser tests | `cd frontend && npm run build:e2e && npm run test:e2e` |
| Independent evaluation | `cd backend && uv run python ../evaluation/independent/run_eval.py --split all` |
| Gold evaluation | `cd backend && uv run python ../evaluation/scripts/run_gold.py` |
| Live evaluation | `cd backend && uv run python ../evaluation/scripts/live_eval.py` |
| Migrations | `cd backend && uv run alembic upgrade head` |
| Compose | `docker compose up --build` |

`make` is available on systems that have GNU Make. On Windows, use the commands above.

Do not run migrations until `DATABASE_URL` points at Supabase.

## Deployment

The frontend runs on Vercel at <https://dellivery-ndr-rescue-pi.vercel.app> and the backend and worker on AWS EC2. Start with `docs/VERCEL_EC2_OPERATIONS.md`. See `docs/EC2_DEPLOYMENT.md` for the server and `docs/setup/deployment.md` for deployment in general.

## Quality, stated honestly

- On 30 new conversations, opened once, the agent reached the right result in 29 with Gemini and in 20 without it. No conversation led to an action the customer had not confirmed.
- All 300 official samples pass, but the rules were written with them open.
- The TMS does not report final delivery, so re-attempt success is not measured.
- The voice call runs in the browser and is not a phone call.

## Documentation

| Document | For |
|---|---|
| [Discovery note](docs/discovery.md) | The client's problem, scope and risks |
| [Demo guide](docs/HACKATHON_DEMO_GUIDE.md) | Presenting the project |
| [Technical audit](docs/FINAL_TECHNICAL_AUDIT.md) and [security audit](docs/SECURITY_AUDIT.md) | Findings and their status |
| [Independent evaluation](evaluation/independent/report.md) and [test report](docs/FINAL_TEST_REPORT.md) | Results |
| [Interface improvements](docs/UI_UX_IMPROVEMENTS.md) | Before and after |
| [Architecture](ARCHITECTURE.md) and [decisions](docs/decisions/architecture-decisions.md) | How and why it is built this way |
| [Deployment readiness](docs/DEPLOYMENT_READINESS.md) and [operations](docs/VERCEL_EC2_OPERATIONS.md) | Releasing and running it |

## Source material

The original hackathon pack is in `reference/` and must not be edited.
