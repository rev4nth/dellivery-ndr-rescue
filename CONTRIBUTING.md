# Contributing

## Principles

- The reference pack is the source of truth. Do not edit files in `reference/`.
- Do not invent TMS endpoints, payloads, or credentials.
- Do not commit `.env` or any secret.
- Keep the modular monolith boundaries: routes, services, repositories, agent, integrations, workers.
- The LLM proposes. The backend validates. The TMS executes.

## Local workflow

1. Copy `.env.example` to `.env` and fill only the values you have.
2. Install backend and frontend dependencies.
3. Start the backend and frontend.
4. Run lint and tests before opening a change.

## Code style

- Python: type hints, Ruff, focused functions
- TypeScript: strict mode, no implicit `any`
- No fake operational metrics in the UI

## Tests

- Backend unit tests live in `backend/tests/unit`
- Integration tests live in `backend/tests/integration`
- End-to-end tests live in `backend/tests/e2e`
- Frontend tests live in `frontend/tests`

## Pull requests

Describe the requirement IDs from `REQUIREMENT.md` that the change implements. Include the commands you ran.
