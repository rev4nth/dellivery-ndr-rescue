# Architecture decisions

## ADR-001 — Modular monolith

**Decision:** One FastAPI backend and one Next.js frontend.  
**Why:** The pilot volume is thousands of NDRs, the team has 2.5 days, and the failure modes are integration failures, not service-boundary failures.  
**Rejected:** Microservices, Kafka, Kubernetes.

## ADR-002 — Supabase PostgreSQL only

**Decision:** Use the managed Supabase database.  
**Why:** The current brief requires Supabase and forbids local PostgreSQL, a PostgreSQL container, and RDS.  
**Consequence:** Docker Compose runs application services only. Database verification waits for `DATABASE_URL`.

## ADR-003 — Durable jobs in PostgreSQL

**Decision:** Background work is stored in `background_jobs`.  
**Why:** Ingestion, reminders, and write retries must survive process restarts.  
**Rejected:** Redis, Celery, Kafka. No requirement currently needs them.

## ADR-004 — Rules before side effects

**Decision:** The LLM extracts intent. The backend validates. The TMS executes.  
**Why:** Double-booking, Sunday slots, unserviceable pincodes, and unconfirmed writes are operational failures.  
**Rejected:** Letting the model call TMS tools directly.

## ADR-005 — Poll as the recovery path

**Decision:** Paginated polling is the primary ingestion path. Webhooks are hints.  
**Why:** Kickoff states that webhooks drop events.

## ADR-006 — Persistent idempotency

**Decision:** Store the idempotency key before the TMS write and reuse it on retry.  
**Why:** A lost response plus a new write can put the same shipment on a courier run twice.

## ADR-007 — Polling for dashboard updates

**Decision:** The console asks the API again every few seconds. This replaces the original plan for Server-Sent Events.  
**Why:** The worker and the API are separate processes, so an event stream would need a channel between them. Polling needs none and recovers from a dropped connection by itself.  
**Consequence:** Updates arrive a few seconds late, and each open console adds a small, steady load.

## ADR-008 — Keep the official evaluation contract exact

**Decision:** Implement `POST /api/eval/conversations` and `POST /api/eval/conversations/{id}/messages` with the official request and response shapes, gated by `EVAL_HOOKS_ENABLED`.  
**Why:** The graders call those hooks directly and then inspect the TMS.

## ADR-009 — Honest health

**Decision:** `GET /health` reports database configuration and connectivity separately from process liveness.  
**Why:** Missing Supabase credentials must not be presented as a successful database connection.

## ADR-010 — Local rules together with the model

**Decision:** Every message is read by local rules. Gemini reads the redacted text as well when it is needed. Both produce the same schema.  
**Why:** The Gemini key was throttled in testing, and grading must not depend on it. The model cannot undo an opt-out that the rules detected. Dates found by the rules win, because the model misread "parso". Addresses are only parsed locally, because they may not leave the system.  
**Consequence:** New phrasings that the rules do not know depend on the model being available.

## ADR-011 — Evaluation TMS keys stay in memory

**Decision:** The key supplied to an evaluation conversation is not persisted.  
**Why:** It belongs to someone else.  
**Consequence:** The API runs as one process, and a restart ends evaluation conversations in progress.

## ADR-012 — What counts as rescued

**Decision:** A case is rescued when the TMS confirms a new slot, a corrected address or a switch to prepaid.  
**Why:** The TMS does not report the final delivery.  
**Consequence:** Re-attempt success is shown as not measurable instead of being estimated.

## ADR-013 — Brand settings cannot switch off safety

**Decision:** A brand can set tone, allowed actions, reply languages and the voice call. STOP, the ban on promises, consent and date and pincode checks are not settings.  
**Why:** They protect the customer and Dellivery, not one brand.  
**Consequence:** Settings are checked again just before each TMS write, so a change made during a conversation takes effect at once. A blocked action goes to the desk.

## ADR-014 — Voice calls in the web chat

**Decision:** The voice call uses the browser's microphone and speech features and the existing conversation engine.  
**Why:** It needs no telephony account, and the numbers in the pilot pack may belong to real people, so they must not be dialled.  
**Consequence:** It reaches only customers who have the chat open. A telephony provider could later use the same engine. The automatic call is off by default, because the client asked for one reminder and no spam.

## ADR-015 — Unknown words never reach the model

**Decision:** In Latin script only words from a fixed vocabulary are sent to Gemini. Close typos are replaced by the listed word.  
**Why:** The earlier filter looked for signs of an address and missed some. An allow list fails on the safe side.  
**Consequence:** Gemini sometimes sees `[X]` where a harmless word was. The second holdout, with this filter on, still reached 29 of 30.

## ADR-016 — Read back after every write

**Decision:** A TMS write counts as done only after the shipment has been read again.  
**Why:** The customer and the courier act on what we confirm.  
**Consequence:** One more TMS request per write.

## ADR-017 — Reads and single statements without a transaction

**Decision:** `read_db` runs them in autocommit mode, and idle connections are pinged only after a pause.  
**Why:** The database is 132 ms away, and a transaction adds two round trips.  
**Consequence:** Several reads in one request may see slightly different moments, which is fine for the console.
