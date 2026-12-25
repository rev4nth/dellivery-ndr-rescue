# Deployment

Target: one AWS EC2 host running three containers with Docker Compose. The database is the existing Supabase project. Do not add a PostgreSQL container, RDS, Redis, Kafka or Kubernetes.

**Status:** running on EC2. [EC2_DEPLOYMENT.md](../EC2_DEPLOYMENT.md) describes that server and its daily operation. This page covers what any deployment needs.

| Service | Runs | Port |
|---|---|---|
| `backend` | FastAPI, one process | 8000 |
| `worker` | `python -m app.workers.runner`, same image | none |
| `frontend` | Next.js standalone server | 3000 |

## 1. Prepare the host

- Install Docker with the Compose plugin. Use at least 2 GB of memory, because the frontend build needs it.
- Open 80 and 443 to the public and 22 to your own address.
- Put nginx in front with `infra/nginx/ndr-rescue.conf`. Compose publishes ports 3000 and 8000 on loopback only. Add TLS as soon as there is a domain: the operator token and customer details must not travel over plain HTTP.

## 2. Configure `.env`

Start from `.env.example`. These values differ from local development:

| Variable | Production value |
|---|---|
| `APP_ENV` | `production` |
| `OPS_API_TOKEN` | A long random string. Without it the console API answers 503 |
| `CORS_ORIGINS` | The public console address, for example `https://ndr.example.com` |
| `NEXT_PUBLIC_API_URL` | `/` when the proxy serves the console and API on one address. It is compiled into the frontend, so rebuild after changing it |
| `EVAL_HOOKS_ENABLED` | `true` for the graded deployment |
| `LLM_MODEL` | `gemini-3.5-flash-lite`. `gemini-2.5-flash` returned 404 for the project key on 25 Dec 2026 |

Use a paid Gemini key. The free tier was throttled during testing, and its terms allow Google to use submitted content to improve its products.

Never copy `.env` into an image. The `.dockerignore` files exclude it.

## 3. Build, migrate, start

```bash
docker compose build
docker compose run --rm backend alembic upgrade head
docker compose up -d
docker compose ps
```

Migrations should use the direct Supabase connection if the pooler causes trouble. The session pooler on port 5432 worked in testing.

## 4. Verify

```bash
curl https://<host>/health
curl -o /dev/null -w "%{http_code}\n" https://<host>/api/v1/cases    # expect 401
cd backend && uv run python ../evaluation/scripts/live_eval.py --api https://<host>
```

Then open the console, sign in with the operator token, and check that the top bar says the NDR feed was updated recently.

## Rules for operating it

- **Keep one backend process.** The TMS key of each evaluation conversation is held only in memory. A second process cannot see it, and a restart ends evaluation conversations in progress. Do not restart during grading. Pilot conversations are not affected.
- **Run one worker.** Jobs are safe with more than one, but each process counts TMS requests separately, so together they could exceed the 30 a minute limit.
- **Stop any local worker** that uses the same database and TMS key before starting this one.
- Containers restart automatically. Logs are capped at five 10 MB files per service. Read them with `docker compose logs -f backend worker`.
