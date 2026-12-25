.PHONY: install install-backend install-frontend dev-backend dev-frontend dev-worker dev test lint migrate health evaluate

install: install-backend install-frontend

install-backend:
	cd backend && uv sync

install-frontend:
	cd frontend && npm install

dev-backend:
	cd backend && uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

dev-worker:
	cd backend && uv run python -m app.workers.runner

dev-frontend:
	cd frontend && npm run dev

dev:
	docker compose up --build

test:
	cd backend && uv run pytest
	cd frontend && npm run typecheck

lint:
	cd backend && uv run ruff check .
	cd frontend && npm run lint

migrate:
	cd backend && uv run alembic upgrade head

health:
	curl -s http://localhost:8000/health

evaluate:
	cd backend && uv run python ../evaluation/scripts/run_gold.py
