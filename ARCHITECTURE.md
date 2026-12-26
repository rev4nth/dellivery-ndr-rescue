# Architecture

Dellivery NDR Rescue is a modular monolith. One Next.js operations console talks to one FastAPI backend. The backend owns ingestion, conversation, rules, TMS writes, and evaluation. Supabase PostgreSQL is the only database.

The controlling rule:

**AI understands customer intent. The backend validates business rules. The TMS executes authorised actions.**

## Runtime view

```mermaid
flowchart TB
  UI[Next.js console and<br/>customer chat, Vercel] -->|REST, polled| API
  Eval[Evaluation endpoints] --> API[FastAPI modular monolith<br/>AWS EC2]
  API --> Agent[Conversation agent]
  Agent -->|masked text, when the<br/>local rules are not sure| AI
  subgraph AI[Reading a message, 9 seconds at most]
    direction LR
    G[1. Gemini<br/>main model] -->|slow, down or<br/>over its limit| Q[2. Groq<br/>fallback model]
    Q -->|also fails| L[3. Local rules<br/>carry on alone]
  end
  Agent --> Rules[Business rules engine]
  Rules -->|confirmed writes,<br/>then read back| TMS[Dellivery TMS sandbox]
  TMS -->|poll NDR feed| Worker[Background worker<br/>AWS EC2]
  API --> DB[(Supabase PostgreSQL)]
  Worker --> DB
  API <-.->|TMS limit, AI state, cache| Redis[(Redis, optional)]
  Worker <-.->|TMS limit| Redis
```

## Component responsibilities

| Component | Responsibility |
|---|---|
| Frontend | Ops console, inbox, takeover, analytics, customer web chat |
| Backend API | HTTP boundary, operator token, validation, health |
| NDR ingestion | Paginated poll, dedupe, persist, enqueue outreach |
| TMS integration | HTTPX client, rate limit, retries, idempotent writes, shipment read-back |
| Conversation service | Turns, state, language, confirmation, takeover |
| Intent extraction | Local rules plus Gemini, then Groq, on redacted text, returning one validated schema |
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

Supabase holds cases, shipments, conversations, messages, actions, timeline events, jobs, opt-outs, and takeover records. The worker and API share that database. Redis is optional and holds no facts: the shared TMS request window, the state of each AI model, sealed keys of running evaluation chats and a 15-second metrics cache. Jobs, conversation leases, idempotency keys and opt-outs stay in PostgreSQL, in the same transaction as the data they protect.

## Data model

```mermaid
erDiagram
  customers ||--o{ shipments : has
  customers ||--o{ opt_outs : "said STOP"
  shipments ||--o{ ndr_cases : "failed delivery"
  shipments ||--o| opt_outs : "stopped by"
  ndr_cases ||--o{ conversations : has
  ndr_cases ||--o{ actions : "TMS writes"
  ndr_cases ||--o{ timeline_events : records
  conversations ||--o{ messages : has
  conversations ||--o{ takeovers : "operator in control"
  conversations ||--o{ voice_calls : has
  conversations ||--o{ llm_calls : "AI usage"
```

| Table | Holds | Rule that matters |
|---|---|---|
| `customers`, `shipments` | Person, parcel, address, last known TMS state | `awb` is unique |
| `ndr_cases` | One failed delivery and its outcome | `ndr_id` is unique, so the feed can be read twice |
| `conversations` | State, language, what was collected, the lock | One current conversation per case |
| `messages` | Every message, by agent, customer or operator | |
| `actions` | Every TMS write with its request and answer | `idempotency_key` is unique and stored before sending |
| `timeline_events` | Everything that happened to a case | Only added, never changed |
| `opt_outs` | Who said STOP | One per shipment, applies to the phone number |
| `takeovers`, `voice_calls` | Operator control and simulated calls | |
| `background_jobs` | Outreach, reminder, escalation, write retry | `dedupe_key` is unique |
| `sync_checkpoints` | Where the TMS poll continues | |
| `brand_settings` | Tone, actions, languages, automatic call | One row per brand |
| `llm_calls` | Model, tokens, time, cost, error | No message text |

## Trade-offs

| Decision | Instead of | Gain | Price |
|---|---|---|---|
| One backend and one worker | Microservices | Simple to run and debug, one transaction per step | Scales as one unit |
| Local rules first, then AI | AI for every message | Fast, cheap, works without AI; STOP never depends on a model | Rules must be maintained per language |
| Code decides, AI only reads | An agent that calls the TMS itself | An injected or wrong answer cannot act | Less free conversation |
| Read back after every write | Trusting the answer | Correct even when the TMS loses a response | One more request out of 30 a minute |
| Jobs and locks in PostgreSQL | Redis or Kafka | Saved together with the data they protect | Slower than memory |
| Redis optional | Redis required | An outage costs speed, not data | Two paths to test |
| Unknown words are masked | Looking for names only | An unknown name cannot leak | The AI sometimes misses a harmless word |
| Polling, in the console and for the feed | Webhooks and WebSockets | Recovers by itself, no open connections | Up to about two minutes of delay for new cases |
| Web chat | WhatsApp or Telegram | Reviewers can try it at once, nobody real is contacted | A real channel still has to be connected |
| Simulated call in the browser | A telephony provider | No cost, no risk of calling a real person | Works only while the chat page is open |
| Hosted at an IP address | A purchased domain | Free, with a valid certificate | The address changes if the server is stopped |

## Failure recovery

- TMS 5xx: retry with backoff, same idempotency key for writes.
- Lost write response: read the shipment, then decide.
- Duplicate NDR: unique `ndr_id` / `awb`.
- Worker crash: job row remains pending or running with a lease and is retried.
- AI failure: Gemini, then Groq, then the second Gemini model, all within one time budget, then the local rules. A failing model is left alone for longer each time, and one request tests it before the others return. Ask again or escalate if the message is still unclear.
- Redis failure: noticed once, then skipped for a few seconds at a time. Each process keeps to its fixed share of the TMS limit.

## Frontend / backend communication

- REST for queries and commands.
- The console refreshes by polling.
- Browser uses `NEXT_PUBLIC_API_URL` only.
- Database URL and service-role key stay on the server.

## Deployment shape

The console and customer chat run on Vercel. The backend and the worker run with Docker Compose on AWS EC2, behind nginx. PostgreSQL is Supabase and Redis is hosted, so neither is a Compose service. A copy of the console also runs on EC2 as a fallback.

## Detailed documents

- [Discovery](docs/discovery.md)
