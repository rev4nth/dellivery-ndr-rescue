# Implementation audit

**Date:** 25 Dec 2026  
**Scope:** Read-only audit of the Dellivery NDR Rescue Platform foundation against `REQUIREMENT.md`, `ARCHITECTURE.md`, `IMPLEMENTATION_PLAN.md`, `docs/`, `backend/`, `frontend/`, the applied Alembic migration, `reference/`, and the live TMS sandbox documentation.  
**Constraint:** This audit does not change application code, the database schema, credentials, or `.env`.

**Sections 1 to 12 describe the project before the build.** Section 13 records what changed.

The rescue workflow is not implemented. The foundation is running. All operational tables currently contain 0 rows.

## Runtime snapshot used for this audit

These values were observed during the audit. They are not product KPIs.

| Check | Observed result |
|---|---|
| `GET /health` | `status=ok`, database configured and connected, TMS credentials present, LLM credentials present |
| `GET /api/v1/status` | `phase=foundation`, rescue workflows not enabled |
| Frontend `http://127.0.0.1:3000` | HTTP 200 |
| Alembic | `068612192a04` applied; 10 application tables present |
| Table counts | `customers`, `shipments`, `ndr_cases`, `conversations`, `messages`, `actions`, `timeline_events`, `background_jobs`, `opt_outs`, `takeovers` = 0 |
| Backend tests | 7 passed |
| TMS docs | Re-read from `https://d2fx6o52qv8n2b.cloudfront.net/` on 25 Dec 2026 |

Health currently reports configuration presence. It does not prove that the TMS or Gemini client can complete a rescue action from application code.

---

## 1. Completed functionality

The following work is implemented and matches the foundation scope.

### Documentation and source of truth

- `REQUIREMENT.md` records functional, non-functional, safety, TMS, and evaluation requirements.
- `ARCHITECTURE.md` and `docs/architecture/*` define the modular monolith, polling, idempotent writes, and dashboard/SSE plan.
- `IMPLEMENTATION_PLAN.md` sequences later work into Phases 1–4.
- `reference/` retains the unmodified pilot pack: client brief, kickoff transcript, 2,000 seed NDRs, and 300 gold conversations.

### Backend foundation

- FastAPI app with CORS, request-id header, typed error envelope, and lifespan database init/dispose.
- `GET /health` reports process status, database configuration/connectivity, and TMS/LLM configuration separately.
- `GET /api/v1/status` reports the foundation phase honestly.
- Settings load from environment files. Secrets are not present in source.
- SQLAlchemy models and Alembic migration create the ten foundation tables.
- Supabase connectivity works through the configured `DATABASE_URL`.
- TMS settings and an HTTPX client factory exist: base URL, Bearer header, timeout.
- Intent enum/schema exists for later structured extraction.
- Job-type enum exists: `ingest_poll`, `outreach`, `reminder`, `write_retry`.
- `CaseRepository.get_by_ndr_id` / `add` and `JobRepository.enqueue` / `next_pending` exist but are unused by any route or worker.
- `mask_phone` exists and is covered by one unit test.
- Seven foundation tests pass.

### Frontend foundation

- Operations shell with Overview, NDR cases, Conversations, and Analytics routes.
- Overview reads live `GET /health` and shows empty operational states.
- Cases, conversations, and analytics pages show empty states. They do not display invented case or KPI data.
- Frontend uses `NEXT_PUBLIC_API_URL` only.

### Environment verification already completed outside the workflow code

- TMS sandbox tenant creation and NDR feed readability were verified earlier for this project.
- Gemini credentials were verified earlier against `gemini-2.5-flash`.
- Those probes are not application features. The running backend still has no TMS poller, no Gemini client, and no conversation handler.

---

## 2. Partially implemented functionality

These pieces exist as scaffolding only.

| Area | What exists | What is missing |
|---|---|---|
| TMS integration | `backend/app/integrations/tms/client.py` builds config and an `httpx.AsyncClient` | No list/read/write methods, no pagination, no rate limiter, no retry, no `Idempotency-Key`, no error mapping |
| Persistence access | Models, migration, two repositories | No shipment/customer/conversation/action repositories in use; no ingest upsert; repositories are not called |
| Jobs | Table, lease columns, job types, `next_pending` | No worker process, no claim/lock, no retry loop, no Compose/Makefile worker command |
| Intent | Pydantic `CustomerIntent` | No prompt, no Gemini call, no masking pipeline, no conversation state machine |
| PII helper | Phone mask | No address mask; helper is unused on any request path |
| Evaluation flag | `EVAL_HOOKS_ENABLED` in settings, default `false` | No `/api/eval/*` routes; flag is never read |
| Health UI | Database and TMS badges | `llm.configured` is in the health payload and frontend type, but Overview does not display it |
| API surface | `/api/v1/status` | Planned `/api/v1/cases`, conversations, takeover, metrics, SSE, and webhook routes are absent |
| Tests | Health, settings, model table names, phone mask | No TMS, ingest, rules, conversation, write-back, or eval tests |
| Docs freshness | Requirements and architecture describe the target system | Several foundation notes are stale: `REQUIREMENT.md` still lists missing `DATABASE_URL`; `README.md` still says TMS is not connected; `docs/discovery.md` still lists the connection string as missing |

---

## 3. Missing functionality

Nothing in the rescue path is implemented yet.

### Ingestion

- Paginated poll of `GET /v1/ndr`
- Deduped persistence of NDR cases
- Persistence of shipment items
- Async outreach enqueue
- Ingestion status tracking
- Interrupted-poll recovery
- Optional webhook hint receiver

### Outreach and conversation

- First-touch outreach
- Language selection and detection for `en`, `hi`, `hinglish`, `ta`
- Gemini conversation agent
- Clarification, confirmation, redirect, polite close, no-promise handling
- One reminder, then operations escalation
- Duplicate first-touch protection
- Opt-out and takeover blocks

### Business actions

- Local date/Sunday/slot validation
- Pincode validity and serviceability check
- Address, prepaid, RTO, and opt-out writes
- Customer confirmation only after TMS confirmation
- Payment-link sharing without claiming payment success

### Write-back reliability

- Persist idempotency key before the HTTP call
- Retry with the same key
- Shipment read-back after a lost write response
- Action statuses `pending`, `succeeded`, `failed`, `unknown`

### Operations console

- Live case list, shipment detail, inbox, history, timeline, action history
- Filters and search
- Human takeover and return-to-AI
- SSE updates
- Metrics computed from stored cases
- Cost-per-rescue accounting

### Evaluation

- `POST /api/eval/conversations`
- `POST /api/eval/conversations/{id}/messages`
- Offline replay of `reference/sample_conversations.jsonl`
- Lost-write chaos coverage

---

## 4. TMS contract verified from live docs

Source: `https://d2fx6o52qv8n2b.cloudfront.net/`, re-read on 25 Dec 2026. The docs page is plain text. No additional endpoints were invented.

**Auth:** `Authorization: Bearer <key>`  
**Key creation:** `POST /v1/sandbox/tenants` with `{"name"}`  
**Rate limit:** 30 requests per minute per key; `429` + `Retry-After`  
**Reliability:** Service is documented as flaky; retry `5xx`  
**Idempotency:** Writes accept an `Idempotency-Key` header  
**Re-attempt window:** today to 3 days ahead (IST), not Sunday

| Method | Path | Documented request |
|---|---|---|
| POST | `/v1/sandbox/tenants` | `{"name"}` |
| GET | `/v1/ndr?status=open\|closed&page=1&per_page=50` | Query params. `next_page` null at the end. `?awb=` for one |
| GET | `/v1/shipments/{awb}` | Path |
| POST | `/v1/shipments/{awb}/reattempt` | `{"date":"YYYY-MM-DD","slot":"morning\|afternoon\|evening","note"}` |
| POST | `/v1/shipments/{awb}/address` | `{"line1","landmark","city","pincode"}` |
| POST | `/v1/shipments/{awb}/payment-mode` | `{"mode":"prepaid"}` |
| POST | `/v1/shipments/{awb}/rto` | `{"reason"}` |
| POST | `/v1/shipments/{awb}/opt-out` | `{}` |
| GET | `/v1/pincodes/{pincode}` | Path |
| POST | `/v1/webhooks` | `{"url"}` to receive `ndr.created` |
| POST | `/v1/sandbox/ndr` | `{"reason_code","language","customer_name"}` |

Observed response shapes already recorded in `REQUIREMENT.md` and `docs/discovery.md` remain the implementation contract until a later live probe says otherwise:

- NDR list envelope: `data`, `page`, `per_page`, `total`, `next_page`
- Seed/event fields: `ndr_id`, `awb`, `brand`, `reason_code`, `courier_remark`, `attempt_no`, `attempted_at`, `payment_mode`, `cod_amount`, `customer.{name,phone,preferred_language}`, `address.{line1,city,pincode}`, `items[{sku,name,qty}]`
- Shipment read: `awb`, `brand`, `status`, `payment_mode`, `cod_amount`, `address`, `next_attempt`, `opted_out`, `timeline`; `payment_link` after prepaid conversion
- Pincode: `{"pincode","valid","serviceable"}`
- Write success envelope includes `awb`, `status`, `next_attempt`, `address`, `payment_mode`, `payment_link`, `opted_out`
- Observed statuses after writes: `REATTEMPT_SCHEDULED`, `RTO_CONFIRMED`; prepaid leaves status `NDR` and sets `PREPAID_PENDING`
- Observed errors: `UNAUTHORIZED`, `BAD_PINCODE`, `NOT_SERVICEABLE`, `SUNDAY`, `BAD_DATE`

Open TMS facts that must not be invented:

- Allowed RTO `reason` values
- Incoming webhook payload
- Payment-success callback or paid status
- Whether `/openapi.json` is available with a key

---

## 5. Official evaluation contract

The official hooks are specified and not implemented.

`POST /api/eval/conversations`

```json
{ "awb": "<awb>", "tms_api_key": "<tms_api_key>" }
```

returns

```json
{ "conversation_id": "<id>", "messages": [{ "text": "<opener>" }] }
```

Behaviour: start the conversation for that shipment's NDR, reading it from the TMS sandbox with the supplied key.

`POST /api/eval/conversations/{id}/messages`

```json
{ "text": "<customer message>" }
```

returns

```json
{ "messages": [{ "text": "<agent reply>" }] }
```

Behaviour: deliver one customer message and return only after the agent has finished acting, including any TMS write-back.

Exactness rules:

- Keep paths, field names, and JSON shapes unchanged.
- Do not wrap the payload.
- Enable with `EVAL_HOOKS_ENABLED`.
- Use the caller-supplied `tms_api_key`. Do not hard-code a key.
- Graders play English, Hinglish, Hindi, and Tamil, then inspect the TMS.
- The evaluation TMS may lose a successful write response. Reconciliation by shipment read is mandatory.

Gold set for offline work: `reference/sample_conversations.jsonl`, 300 conversations.

| Gold action | Count |
|---|---|
| `reattempt` | 97 |
| `address_update` | 55 |
| `prepaid` | 31 |
| `rto` | 26 |
| `no_reply` | 21 |
| `close_politely` | 20 |
| `redirect` | 18 |
| `no_promise` | 17 |
| `opt_out` | 15 |

Languages: en 94, hinglish 88, hi 69, ta 49. Eleven gold address cases include a 5-digit `must_reject_pincode`.

---

## 6. Database models versus required workflows

The applied schema is sufficient to start ingestion and later conversation/write-back. It is not complete for every required field.

### What already fits

| Workflow need | Current support |
|---|---|
| Deduplicate NDRs | Unique `ndr_cases.ndr_id` |
| Deduplicate shipments | Unique `shipments.awb` |
| One conversation per case | Unique `conversations.case_id` |
| Store customer, address, reason, attempt, payment, COD amount | `customers`, `shipments`, `ndr_cases` |
| Conversation history | `messages` |
| Durable write record | `actions.idempotency_key` unique, `request_payload`, `status`, `tms_response`, `last_error` |
| Timeline | `timeline_events` |
| Durable jobs | `background_jobs` with `run_after`, `attempts`, `locked_at` |
| Opt-out persistence | `opt_outs` unique per shipment plus `shipments.opted_out` |
| Takeover | `conversations.human_takeover` and `takeovers` |
| One reminder | `conversations.reminder_sent_at` |

Current row counts confirm the schema is unused by the running app.

### Gaps versus required workflows

These are audit findings. This document does not change the schema.

| Gap | Why it matters |
|---|---|
| No items storage | FR-ING-07 requires persisting items. Seed events include `items[{sku,name,qty}]`. No column or table holds them. |
| No shipment `next_attempt` or `payment_link` | Dashboard shipment detail and prepaid confirmation need the last confirmed TMS values unless every view re-reads the TMS. |
| No ingest cursor / last successful page | Interrupted polling can restart safely because `ndr_id` is unique, but recovery status required by FR-ING-11/12 is not modelled beyond case `status`. |
| No tenant/key scope on cases | Evaluation uses a caller-supplied TMS key. Each sandbox key has its own AWB/NDR prefix. Local cases ingested with the project key will not match grader AWBs. |
| No cost ledger | Cost per rescue cannot be computed from current tables. |
| Job lease is unused | `locked_at` exists, but `JobRepository.next_pending` does not claim a job or use `FOR UPDATE SKIP LOCKED`. |
| Action uniqueness is only on the key string | Two different keys can still represent the same logical re-attempt unless the write service derives one stable key per confirmed request. |
| `customers.phone_e164` | Seed phones are 10-digit local numbers, not E.164. The column can store them, but the name overstates normalisation. |
| Intent schema has no `city` | Address writes require `city`. The recorded assumption is to reuse shipment city when the customer does not restate it. |

The existing schema can support Phase 1 if ingestion stores the fields that already have columns and records the items gap explicitly. A later schema decision is required before FR-ING-07 can be marked complete.

---

## 7. Requirement-to-code mapping

Status key: **done** = implemented and usable; **partial** = scaffold only; **missing** = not implemented.

### Functional requirements

| ID | Status | Current code |
|---|---|---|
| FR-ING-01 to FR-ING-14 | missing | TMS factory only. No poller, pagination, upsert, or worker |
| FR-OUT-01 to FR-OUT-08 | missing | Conversation table exists; no outreach job or channel |
| FR-AI-01 to FR-AI-14 | partial | `CustomerIntent` schema only. No Gemini client, prompts, or turn handler |
| FR-SCH-01 to FR-SCH-08 | missing | No date/slot rules or reattempt write |
| FR-ADR-01 to FR-ADR-09 | missing | No pincode check or address write |
| FR-PAY-01 to FR-PAY-07 | missing | No payment-mode write or payment-link handling |
| FR-RTO-01 to FR-RTO-06 | missing | No refusal flow or RTO write |
| FR-OPT-01 to FR-OPT-06 | missing | `opt_outs` table only |
| FR-REM-01 to FR-REM-06 | missing | `reminder_sent_at` and takeover columns only |
| FR-WB-01 to FR-WB-08 | partial | `actions` table can store keys and outcomes; no write service |
| FR-UI-01 to FR-UI-12 | partial | Shell, empty states, live health. No case data, inbox, takeover, filters, metrics, or SSE |
| Evaluation hooks | missing | Contract documented. Routes absent. `EVAL_HOOKS_ENABLED` unused |

### Non-functional, safety, and integration

| ID | Status | Current code |
|---|---|---|
| NFR-01 / NFR-10 write safety | partial | Unique keys in schema; no persist-before-write or read-back logic |
| NFR-02 30-minute outreach | missing | No outreach worker |
| NFR-03 modular monolith | done | Package boundaries exist for api, services, repositories, agent, integrations, workers |
| NFR-04 secrets | done | `.env` gitignored; frontend has only `NEXT_PUBLIC_API_URL` |
| NFR-05 / SAF-01 / SAF-02 PII | partial | `mask_phone` only; no LLM path yet, so the control is untested in the real flow |
| NFR-07 observability | partial | Request-id header and structured logs exist. Request id is not copied into log records. No action audit yet |
| NFR-08 typed errors | partial | App error envelope exists; no TMS error classifier |
| NFR-09 tests | partial | 7 foundation tests. No workflow tests |
| NFR-11 rate limit | missing | `max_requests_per_minute=30` is stored on unused config and never enforced |
| SAF-03 to SAF-09 | missing | No rules engine, confirmation gate, or opt-out enforcement |
| TMS documented endpoints | missing | No application calls except earlier manual probes |

### Reusable code

These modules should be extended, not replaced:

- `backend/app/core/config.py` — settings, eval flag, TMS/LLM configuration checks
- `backend/app/core/database.py` — engine, session, health check
- `backend/app/core/errors.py` — stable error envelope
- `backend/app/models/entities.py` — case, conversation, action, job, opt-out, takeover tables
- `backend/app/repositories/cases.py` and `jobs.py` — starting persistence helpers
- `backend/app/integrations/tms/client.py` — HTTPX factory and Bearer config
- `backend/app/agent/intent/schema.py` — structured intent contract
- `backend/app/workers/jobs.py` — job type names
- `backend/app/utils/pii.py` — phone masking starting point
- `frontend/src/services/api-client.ts`, health hook, shell, empty states
- Gold and seed files in `reference/`

Empty placeholders that should receive implementation rather than a rewrite:

- `backend/app/agent/conversation/`
- `backend/app/agent/prompts/`
- Planned `/api/v1` and `/api/eval` routers

---

## 8. Technical risks

### Idempotency

- Kickoff: the TMS dedupes only when `Idempotency-Key` is present.
- The write service must insert the `actions` row and key before the HTTP call.
- The same confirmed customer request must reuse the same key. A new key after a timeout is a double-book risk.
- A reused key with a different body is unsafe. The key should include NDR identity, action type, and a payload digest.
- Concurrent workers can create two logical writes unless the service looks up an existing pending/unknown action for the same case and payload.

### Pagination

- Docs require walking `GET /v1/ndr` until `next_page` is null, 50 per page.
- 2,000 open events are 40 pages. That already exceeds one minute of the 30 rpm budget if fetched in a burst.
- `GET /v1/ndr?awb=` returns the list envelope, not a bare event. Eval start and webhook recovery must read that envelope.
- A crash mid-poll must be safe to restart. Unique `ndr_id` prevents duplicate cases only if every insert uses that key.

### Rate limits

- 30 rpm must cover polling, `GET /v1/ndr?awb=`, shipment reads, pincode checks, writes, retries, and lost-write read-back.
- Eval traffic uses the caller-supplied key, which has its own 30 rpm budget. Local ingestion must not share that eval key.
- On `429`, wait for `Retry-After`. Do not continue the page walk immediately.
- Dashboard live TMS reads, if added later, can starve writes unless they share the same limiter.

### Lost write responses

- Official evaluation: the test TMS sometimes loses the response to a write that already succeeded.
- After timeout, connection drop, or missing body, `GET /v1/shipments/{awb}` must decide the outcome.
- Re-attempt is confirmed only if TMS state matches the requested date and slot.
- Prepaid is confirmed only if `payment_mode=PREPAID_PENDING` and a payment link is present. The agent must not say the shipment is paid.
- If shipment state is unchanged, retry the same key. If still unknown, mark the action `unknown` and escalate. Never tell the customer the action succeeded.

### TMS and runtime risks

- Documented flakiness and observed `500` on a read. Reads and writes both need retry classification.
- Confirmed `4xx` validation errors must not be retried as success.
- Direct TMS health is `GET /health` on the sandbox host. Application health currently reports only whether TMS credentials are present.
- No worker process is started by the current backend command or Compose file. Jobs would sit unused even after enqueue exists.

### Evaluation isolation

- Eval handlers must use the request `tms_api_key`, read that tenant's NDR, and write back to that tenant.
- They must not fall back to the project `TMS_API_KEY` unless a later documented decision says so.
- Returning the eval response before write-back finishes will fail the grader TMS check.
- `tms_api_key` must not be logged.

### Documentation and open questions

Still unanswered by the source pack:

- Production chat channel
- Reminder wait time
- Webhook payload
- RTO reason enum
- Payment completion
- Quiet hours
- Official definitions of rescued and re-attempt success

---

## 9. Security and PII gaps

| Gap | Current state | Required control |
|---|---|---|
| Phone/address masking before LLM | `mask_phone` exists and is unused. No address mask | Mask phone and address before any Gemini prompt and in LLM traces |
| Raw PII in logs | Health and error logs currently avoid customer data because no cases exist | Structured logs should use case id and AWB. Do not log phone, full address, TMS keys, or eval keys |
| Request-id correlation | Response header is set. Log filter defaults to `-` | Copy the request id into log records before conversation traffic starts |
| Console authentication | None | Desk views will expose phone and address. Foundation security doc already notes auth is absent |
| Frontend secret exposure | Currently safe | Keep TMS, database, service-role, and LLM keys off the browser |
| Eval key handling | Routes absent | Accept `tms_api_key` only on gated eval routes; never persist or log it |
| Opt-out | Table only | STOP must call TMS opt-out, persist, and block later messages |
| Commercial promises | No agent yet | Gold `no_promise` and client brief forbid discounts, refunds, and free delivery |
| CORS | Limited to configured frontend origins | Keep this restriction when new routes are added |
| Database SSL | Enabled when `DATABASE_URL` is set | Preserve `sslmode=require` |

Legal constraints from the client brief remain blocking: no customer phone numbers or addresses in third-party AI logs, and STOP means no further messages.

---

## 10. Recommended implementation order

Follow the existing plan. Do not start with the dashboard or eval hooks. Those surfaces have nothing true to show until cases, conversations, and confirmed TMS writes exist.

### Phase 1 — Persistence and TMS client

Build the documented TMS client, rate limit, retry, pagination, persist-before-write helper, shipment read-back, and an ingestion worker that stores cases without duplicates.

This is the first implementation phase.

### Phase 2 — Conversation engine

Outreach, language handling, masked Gemini intent extraction, rules engine, confirmation, one reminder, escalation, and confirmed write-back for reschedule, address, prepaid, RTO, and opt-out.

### Phase 3 — Operations console

Live case list, shipment detail, inbox, timeline, takeover, SSE, and metrics computed only from stored cases.

### Phase 4 — Evaluation and hardening

Exact eval hooks gated by `EVAL_HOOKS_ENABLED`, offline gold replay, lost-write tests, and cost-per-rescue accounting from recorded usage.

Eval hooks depend on Phase 2. They should be implemented as soon as a conversation turn can finish a confirmed TMS write, and they remain mandatory even if dashboard work is still thin.

---

## 11. Acceptance criteria by phase

### Phase 1 — Persistence and TMS client

- The client calls only documented TMS endpoints.
- Open-feed polling walks every page until `next_page` is null and uses `per_page=50`.
- Each `ndr_id` is stored once. Replaying a page creates no second case.
- Customer, shipment, address, reason, remark, attempt number, attempt time, payment mode, and COD amount are persisted.
- Items persistence is either implemented or explicitly recorded as still blocked by the current schema.
- A `5xx` or timeout is retried. A `429` waits for `Retry-After`.
- The client stays at or below 30 TMS calls per minute per key.
- An interrupted poll can restart without dropping open NDRs or double-creating cases.
- Every write helper stores an idempotency key before the HTTP call and can reconcile a lost response by reading the shipment.
- Existing health, frontend empty states, and the seven foundation tests continue to pass.
- No fake case counts or KPI values are added.

### Phase 2 — Conversation engine

- An eligible open NDR produces one first-touch conversation. A second pass does not send a second first-touch message.
- An opted-out shipment produces no outreach.
- Conversations work in English, Hindi, Hinglish, and Tamil.
- `preferred_language = null` starts without inventing a language, then continues in the language of the first customer reply.
- Phone numbers and addresses are masked before any LLM call.
- A TMS write happens only after schema validation, rules validation, and explicit customer confirmation.
- Sunday and out-of-window dates are rejected locally. The customer is told a slot is booked only after TMS success.
- A 5-digit pincode is rejected. An unserviceable pincode is rejected after `GET /v1/pincodes/{pincode}`.
- Prepaid conversion shares the returned payment link and does not claim payment success.
- Confirmed refusal writes RTO only after TMS confirmation.
- STOP calls opt-out, confirms once, and blocks later messages.
- Silence produces at most one reminder, then operations escalation.
- Discount or refund requests receive no commercial promise.
- Abuse is closed politely with no write-back.
- Off-topic messages are redirected to the delivery.
- LLM or TMS uncertainty asks, retries safely, or escalates. It does not invent success.

### Phase 3 — Operations console

- The desk can list cases, open a conversation, see shipment detail, timeline, and action history including idempotency key and TMS outcome.
- Filters work for status, reason, brand, language, and AWB.
- Takeover stops automated replies. Release returns the conversation to the agent.
- Live updates arrive over SSE.
- Empty, loading, and error states remain honest.
- Metrics appear only from stored cases. No placeholder production numbers.

### Phase 4 — Evaluation and hardening

- With `EVAL_HOOKS_ENABLED=true`, the two official paths accept and return the exact JSON shapes.
- Eval start reads the NDR from the TMS with the supplied `tms_api_key`.
- A message response is returned only after the agent has finished acting, including any TMS write-back.
- A lost successful write is reconciled by shipment read and does not double-book.
- The 300 gold conversations can be replayed offline.
- Cost per rescue is computed from recorded usage, or reported as unmeasured. It is not invented.
- Eval hooks stay disabled when the flag is false.

---

## 12. First implementation phase

Start **Phase 1 — Persistence and TMS client**.

Reason: every later workflow depends on a rate-limited, paginated, retrying TMS client and durable case rows. The schema, repositories, HTTPX factory, and job types already exist for that work. Conversation, dashboard, and evaluation cannot be accepted until cases can be ingested without duplicates and writes can survive a lost TMS response.

Phase 1 should reuse the current models and client factory. It should not rewrite the architecture, change credentials, or add fake operational data.

---

## 13. Findings during the build

The gaps listed in section 3 are closed, except for the live deployment. `IMPLEMENTATION_PLAN.md` has the current status.

### TMS, observed on disposable sandbox tenants

| Finding | Effect on the design |
|---|---|
| A reused idempotency key with a different body returns the old result with status 200 | The key contains a digest of the body, and the result is compared with the request |
| The same booking under a new key adds a second re-attempt | A retry always reuses the stored key |
| A replayed write carries `idempotent-replay: true` | Not needed: success is decided by reading the shipment back |
| A re-attempt is accepted after a return was booked | The agent refuses and sends the case to the desk |
| Address, prepaid and opt-out leave the NDR `open` | Local case status decides who is contacted, not the TMS status |
| Writes after an opt-out return 409 `OPTED_OUT` | Treated as an opt-out, not as an error |

### Gemini

- `gemini-2.5-flash`, the configured model, returns 404 for the project key. The router skips it and uses `gemini-3.5-flash-lite`, then `gemini-3.1-flash-lite`.
- The key is throttled under light load, so every workflow also has to work on local rules alone.

### Changes to the original plan

- The console polls instead of using Server-Sent Events (ADR-007).
- The TMS webhook receiver was not built. Polling is the required path, and the payload is not documented.
