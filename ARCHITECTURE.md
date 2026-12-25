# Architecture

Dellivery NDR Rescue is a modular monolith. One Next.js operations console talks to one FastAPI backend. The backend owns ingestion, conversation, rules, TMS writes, and evaluation. Supabase PostgreSQL is the only database.

The controlling rule:

**AI understands customer intent. The backend validates business rules. The TMS executes authorised actions.**

## Runtime view

```mermaid
flowchart LR
  TMS[Dellivery TMS sandbox]
  Worker[Background worker]
  API[FastAPI modular monolith]
  DB[(Supabase PostgreSQL)]
  Agent[Conversation agent]
  Rules[Business rules engine]
  UI[Next.js ops console]
  Eval[Evaluation endpoints]
  LLM[LLM provider]

  TMS -->|poll NDR feed| Worker
  Worker --> DB
  API --> DB
  Eval --> API
  UI -->|REST, polled| API
  API --> Agent
  Agent -->|masked text| LLM
  Agent --> Rules
  Rules -->|confirmed writes| TMS
  API --> TMS
```

## Component responsibilities

| Component | Responsibility |
|---|---|
| Frontend | Ops console, inbox, takeover, analytics, customer web chat |
| Backend API | HTTP boundary, operator token, validation, health |
| NDR ingestion | Paginated poll, dedupe, persist, enqueue outreach |
| TMS integration | HTTPX client, rate limit, retries, idempotent writes, shipment read-back |
| Conversation service | Turns, state, language, confirmation, takeover |
| Intent extraction | Local rules plus Gemini on redacted text, returning one validated schema |
| Business rules engine | Date, Sunday, slot, pincode, opt-out, promise, confirmation |
| Action execution | Persist key, call TMS, record outcome, never fake success |
| Background worker | Durable jobs for ingest, outreach, reminder, retry |
| Repositories | Persistence only |
| Evaluation service | The two grader endpoints, using the TMS key supplied per conversation |
| Observability | Structured logs, health, action audit |

## End-to-end flow

```text
TMS NDR Event
→ Ingestion Worker
→ Supabase
→ Customer Outreach
→ AI Conversation Agent
→ Structured Intent
→ Business Rules Engine
→ Customer Confirmation
→ TMS Write-back
→ Supabase Timeline
→ Live Operations Dashboard
```

## Request lifecycle

1. The console or evaluator calls FastAPI.
2. The route validates the payload and opens a database session.
3. A service applies business rules.
4. Repositories persist state.
5. TMS calls happen only from the integration layer.
6. The response reports confirmed state, not intended state.

## Data stores

Supabase holds cases, shipments, conversations, messages, actions, timeline events, jobs, opt-outs, and takeover records. The worker and API share that database. No Redis or Kafka is introduced.

## Failure recovery

- TMS 5xx: retry with backoff, same idempotency key for writes.
- Lost write response: read the shipment, then decide.
- Duplicate NDR: unique `ndr_id` / `awb`.
- Worker crash: job row remains pending or running with a lease and is retried.
- LLM failure: try the fallback models, then use the local rules. Ask again or escalate if the message is still unclear.

## Frontend / backend communication

- REST for queries and commands.
- The console refreshes by polling. See ADR-007.
- Browser uses `NEXT_PUBLIC_API_URL` only.
- Database URL and service-role key stay on the server.

## Deployment shape

Docker Compose runs the frontend, the backend and the worker. PostgreSQL is not a Compose service. Production target is AWS EC2 using the same containers and Supabase.

## Detailed documents

- [System design](docs/architecture/system-design.md)
- [Database design](docs/architecture/database-design.md)
- [API design](docs/architecture/api-design.md)
- [Integration design](docs/architecture/integration-design.md)
- [Security design](docs/architecture/security-design.md)
- [Architecture decisions](docs/decisions/architecture-decisions.md)
- [Discovery](docs/discovery.md)
