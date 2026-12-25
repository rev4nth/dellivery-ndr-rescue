FROM python:3.13-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PATH="/app/.venv/bin:$PATH"

COPY pyproject.toml uv.lock ./
RUN pip install --no-cache-dir uv && uv sync --frozen --no-dev

COPY app ./app
COPY migrations ./migrations
COPY alembic.ini ./

RUN useradd --system --no-create-home app
USER app

EXPOSE 8000

# One process only: TMS keys of evaluation conversations are held in memory, never stored.
# No access log: chat links contain the id that opens the chat. nginx keeps the request log.
# The worker runs from this same image with `python -m app.workers.runner`.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--no-access-log"]
