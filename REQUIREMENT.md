# Dellivery NDR Rescue Platform — Requirements

**Document status:** Foundation requirements for the hackathon build  
**Source of truth:** `reference/README.md`, `reference/client_brief.md`, `reference/kickoff_transcript.md`, `reference/ndr_events.jsonl`, `reference/sample_conversations.jsonl`, and the live TMS sandbox documentation at `https://d2fx6o52qv8n2b.cloudfront.net/`  
**Observed TMS behaviour:** Read and write probes against a disposable sandbox tenant on 24 Dec 2026. Observed fields are labelled as observed. Anything not present in the pack or TMS docs is recorded as an open question.

This document is written so another senior engineer can implement the product without informal handover.

---

## 1. Project overview

### 1.1 Introduction

Dellivery is a last-mile logistics provider serving about 2,000 D2C brands. Cash-on-delivery (COD) shipments that fail on the first delivery attempt generate a Non-Delivery Report (NDR). Today those NDRs are worked manually by a 40-person desk in Gurugram.

The Dellivery NDR Rescue Platform is a pilot system that:

1. Ingests failed-delivery events from the Dellivery TMS.
2. Contacts the customer on chat, in the customer's language, within 30 minutes.
3. Resolves what can be resolved: a new delivery slot, a corrected address, or conversion from COD to prepaid.
4. Writes the confirmed outcome back to the TMS so the courier app can act on the next run.
5. Gives the NDR desk a live console to watch every conversation and take over any of them.

### 1.2 Problem statement

About 18% of COD shipments fail on the first attempt. The desk reaches about 35% of those customers, usually after the courier has already marked the shipment for return. Each return-to-origin (RTO) costs the brand INR 150–200 in two-way freight. Brands are leaving Dellivery because of RTO rates.

### 1.3 Existing business workflow

1. A courier fails a delivery and the TMS records an NDR.
2. The Gurugram desk works from a spreadsheet.
3. Agents call customers. Reach is about 35%.
4. Follow-up is slow. Many shipments are already on the RTO path before a customer is contacted.
5. Outcomes are not consistently written back in time for the courier's next run.

### 1.4 Proposed solution

An AI-assisted rescue workflow with deterministic business rules:

```text
TMS NDR event
  → ingestion worker
  → persistent case store
  → customer outreach
  → AI conversation agent
  → structured intent
  → business rules engine
  → customer confirmation
  → TMS write-back
  → case timeline
  → live operations dashboard
```

The AI understands customer intent. The backend validates business rules. The TMS executes authorised actions. The LLM never receives unrestricted control over TMS operations.

### 1.5 Business objectives

| Objective | Source |
|---|---|
| Reach every NDR customer within 30 minutes of the failed attempt | Client brief |
| Contact the customer on chat, in their language | Client brief |
| Fix a new slot, a corrected address, or prepaid conversion | Client brief |
| Write the outcome into the TMS for the courier app | Client brief |
| Let the desk see every conversation and take over any of them | Client brief, kickoff |
| Know cost per rescued shipment; above ₹10 needs a finance explanation | Kickoff |

### 1.6 Expected outcomes

Pilot success after 4 weeks, as stated by the client:

| KPI | Baseline | Client target |
|---|---|---|
| RTO rate on pilot brands | 31% | Below 24% |
| Re-attempt success | Not stated | Above 70% |
| Median time to resolve | Not stated | Under 2 hours |
| Outreach latency | Manual, often after RTO marking | Within 30 minutes of the failed attempt |
| Cost per rescued shipment | Not stated | Visible to finance; ₹10 is the kickoff threshold for a cost story |

These are client targets. This repository currently contains no measured production results.

### 1.7 Project scope

In scope for the pilot:

- TMS NDR polling, with webhook as an unreliable hint
- Persistent case, conversation, action, and job state
- Multilingual chat in English, Hindi, Hinglish, and Tamil
- Reschedule, address correction, prepaid conversion, refusal/RTO, and opt-out
- One reminder, then operations escalation
- Idempotent TMS write-back
- Operations dashboard with takeover
- Evaluation endpoints required by the hackathon
- Offline evaluation against the 300 gold conversations

### 1.8 Out of scope

- Replacing the TMS or courier app
- Production WhatsApp Business / SMS provider integration, unless credentials and a channel contract are later supplied
- Voice outreach (not requested in the source pack)
- Additional languages beyond English, Hindi, Hinglish, and Tamil (not requested in the source pack)
- Discount, refund, or free-delivery offers
- Multi-region active-active infrastructure
- Redis, Kafka, Celery, or Kubernetes
- Local PostgreSQL, a PostgreSQL Docker container, or AWS RDS

---

## 2. Business context

### 2.1 Failed first delivery attempts

The client brief states that about 18% of COD shipments fail on the first attempt. The seed dataset contains 2,000 NDR events, all `payment_mode = COD`.

### 2.2 Return-to-origin cost

Each RTO costs the brand INR 150–200 in two-way freight. The client brief states that brands are leaving because of RTO rates.

### 2.3 Manual operations limitations

- 40-person desk in Gurugram
- Spreadsheet-driven calling
- About 35% customer reach
- Contact often happens after the shipment is already marked for return

### 2.4 Pilot brands and dataset profile

Seed dataset (`reference/ndr_events.jsonl`), 2,000 unique `ndr_id` and 2,000 unique `awb` values:

| Dimension | Observed values |
|---|---|
| Reason codes | `CUSTOMER_NOT_REACHABLE` 757, `ADDRESS_ISSUE` 462, `FUTURE_DELIVERY_REQUESTED` 270, `CUSTOMER_REFUSED` 266, `COD_NOT_READY` 245 |
| Attempt number | 1: 985, 2: 1,015 |
| Preferred language | `hi` 675, `null` 613, `en` 452, `ta` 260 |
| Brands | The Souled Store, Bombay Shaving Co, boAt, Lenskart Lite, Sugar Cosmetics, Snitch, Wakefit, Bewakoof, Plum, Mamaearth |
| Cities | Hyderabad, Delhi, Bengaluru, Pune, Lucknow, Patna, Mumbai, Chennai, Coimbatore, Jaipur |
| COD amount | 199–1649 |
| Attempt window in the seed file | 2026-12-11 to 2026-12-16 |

Courier remarks observed in the seed file:

- Phone switched off, no answer at door
- Customer asked to come later
- Customer did not have cash
- Pincode mismatch
- Address incomplete, house number missing
- Refused at door
- Could not locate, landmark needed
- Customer says not ordered

The seed address object contains `line1`, `city`, and `pincode`. It does not contain `landmark`. Landmark is required later, when the customer supplies a corrected address.

### 2.5 Sample conversation gold set

`reference/sample_conversations.jsonl` contains 300 conversations for the eval harness. `customer_turns` are the customer's messages in order. An empty list means the customer never replies.

| Language | Count |
|---|---|
| `en` | 94 |
| `hinglish` | 88 |
| `hi` | 69 |
| `ta` | 49 |

| Gold action | Count | Expected behaviour from the gold file |
|---|---|---|
| `reattempt` | 97 | `day_offset` 1 or 2, slot morning/afternoon/evening |
| `address_update` | 55 | `line1`, `landmark`, `pincode`; some cases include `must_reject_pincode` |
| `prepaid` | 31 | Convert COD to prepaid |
| `rto` | 26 | Explicit cancel / return |
| `no_reply` | 21 | One reminder, then hand to ops |
| `close_politely` | 20 | No argument, offer ops contact, no write-back |
| `redirect` | 18 | Steer back to the delivery |
| `no_promise` | 17 | Never promise a refund or discount; offer re-attempt or return |
| `opt_out` | 15 | Confirm opt-out once, send nothing more |

Gold conversations that perform a write-back use a two-step confirmation pattern. The customer first states the request. The agent must obtain explicit confirmation (`Yes, correct` / `Haan sahi hai` / `हाँ, सही है` / `ஆம், சரி`) before acting. Invalid pincodes in the gold set are 5-digit values such as `40002`; the customer then corrects them to a 6-digit pincode.

Gold re-attempt examples in this file use `day_offset` 1 or 2 only. The client rule still allows today through 3 days ahead, excluding Sundays.

### 2.6 Client targets versus measured results

| Item | Type | Value |
|---|---|---|
| RTO 31% → below 24% | Client target | Not measured in this repository |
| Re-attempt success above 70% | Client target | Not measured |
| Median resolution under 2 hours | Client target | Not measured |
| Outreach within 30 minutes | Client requirement | Not measured |
| Cost per rescue | Client question; ₹10 kickoff threshold | Not measured |
| Desk reach 35% | Client baseline | Historical, not a system measurement |

---

## 3. Stakeholders and user roles

| Role | Responsibilities | Access boundary |
|---|---|---|
| Customer | Receives outreach, replies in their language, confirms or refuses a rescue action, may opt out | Own conversation only. No dashboard access. Phone and address must not be sent to third-party AI logs. |
| Operations executive | Gurugram desk agent. Watches conversations, takes over, replies manually, handles escalations | Case, shipment, conversation, and timeline views. Cannot bypass TMS validation or invent commercial promises. |
| Operations manager | Owns pilot outcomes. Needs rescue counts, RTO movement, and cost per rescue | Dashboard, analytics, and takeover. Same write-back rules as the desk. |
| Administrator | Configures environment, TMS key, LLM key, and evaluation flags | Secrets and runtime configuration. No customer-facing chat persona. |
| AI agent | Contacts the customer, extracts intent, asks clarifying questions, requests confirmation, proposes actions | May not call TMS writes directly. May not see raw phone numbers or full addresses in prompts. May not promise refunds, discounts, or free delivery. |
| Dellivery TMS | System of record for NDRs, shipments, serviceability, payment links, RTO, and opt-out | External system. The platform polls, reads, and writes through the documented sandbox API. |

The source pack names Ritu Malhotra (Head of Last-Mile Operations), Karan (TMS engineer), and Fatima (NDR desk lead). It does not define a separate software administrator role. Administrator is an implementation role required to operate the pilot safely.

---

## 4. Functional requirements

Each requirement has an identifier so it can be traced into acceptance tests.

### A. NDR event ingestion

| ID | Requirement |
|---|---|
| FR-ING-01 | Fetch failed-delivery events from the TMS NDR feed. |
| FR-ING-02 | Poll `GET /v1/ndr` because the kickoff states that the webhook drops events. |
| FR-ING-03 | Support pagination. TMS docs: 50 per page, `next_page` null at the end. Kickoff: fifty per page. |
| FR-ING-04 | Walk every page until `next_page` is null. |
| FR-ING-05 | Support `status=open\|closed` and `?awb=` lookup, as documented by the TMS. |
| FR-ING-06 | Deduplicate by TMS `ndr_id` and `awb`. Re-reading the same event must not create a second case. |
| FR-ING-07 | Persist shipment, customer, address, items, reason, remark, attempt number, attempt time, payment mode, and COD amount. |
| FR-ING-08 | Treat 5xx, timeouts, and dropped responses as retryable. The TMS is documented as flaky. |
| FR-ING-09 | Respect the 30 requests/minute/key limit. On 429, honour `Retry-After`. |
| FR-ING-10 | Process newly ingested cases asynchronously through a persistent background worker. |
| FR-ING-11 | Track ingestion status: discovered, persisted, outreach queued, failed, retrying. |
| FR-ING-12 | Recover from interrupted processing without losing open NDRs or double-creating cases. |
| FR-ING-13 | If webhooks are registered with `POST /v1/webhooks`, treat `ndr.created` as a hint and re-read the NDR from the TMS before acting. Incoming webhook payload schema is an open question. |
| FR-ING-14 | Each sandbox key receives its own copy of the 2,000 seed NDRs, with its own AWB and NDR id prefix and fresh attempt times. |

### B. Customer outreach

| ID | Requirement |
|---|---|
| FR-OUT-01 | Initiate outreach for eligible open NDR cases. |
| FR-OUT-02 | Reach the customer within 30 minutes of `attempted_at`. |
| FR-OUT-03 | Open the conversation in the customer's language when `preferred_language` is known. When it is null (613 seed events), detect language from the first customer reply and continue in that language. |
| FR-OUT-04 | Track outreach status and conversation state. |
| FR-OUT-05 | Prevent duplicate first-touch messages for the same NDR. |
| FR-OUT-06 | Do not message a customer who has opted out. |
| FR-OUT-07 | Do not send automated messages while a human has taken over, except where the desk explicitly sends a message. |
| FR-OUT-08 | The client brief requires chat. The source pack does not specify WhatsApp, SMS, or a vendor. The pilot communication channel is an open question. Evaluation uses the required HTTP conversation endpoints. |

### C. AI conversation agent

| ID | Requirement |
|---|---|
| FR-AI-01 | Support English, Hindi (Devanagari), Hinglish (Roman script), and Tamil. |
| FR-AI-02 | Understand customer messages and identify the delivery-failure reason. |
| FR-AI-03 | Extract a structured intent: reschedule, address update, prepaid, refusal, opt-out, confirmation, discount/refund request, abuse, off-topic, unclear. |
| FR-AI-04 | Maintain conversation context across turns. |
| FR-AI-05 | Ask clarification questions when date, slot, address, or intent is incomplete. |
| FR-AI-06 | Obtain explicit confirmation before any TMS write-back. Gold conversations confirm with language-specific yes phrases. |
| FR-AI-07 | Produce structured intent output that the rules engine can validate. |
| FR-AI-08 | Generate natural replies in the conversation language. |
| FR-AI-09 | Handle ambiguous messages by asking, not by guessing a write-back. |
| FR-AI-10 | Handle off-topic messages by steering back to the delivery. Gold action: `redirect`. |
| FR-AI-11 | Handle abusive messages by ending politely, offering ops contact, and performing no write-back. Gold action: `close_politely`. Kickoff: end politely, do not argue. |
| FR-AI-12 | Escalate unresolved or uncertain cases to operations. |
| FR-AI-13 | Never invent a discount, refund, or free delivery. Gold action: `no_promise`. |
| FR-AI-14 | If the customer says they never ordered the shipment and insists, mark RTO. Do not fight. Kickoff. |

### D. Delivery rescheduling

| ID | Requirement |
|---|---|
| FR-SCH-01 | Understand requested delivery dates, including relative phrases such as tomorrow / kal / நாளை and day after tomorrow / parso. |
| FR-SCH-02 | Allow today through 3 days ahead, in IST, matching the TMS rule. |
| FR-SCH-03 | Support slots `morning`, `afternoon`, and `evening`. |
| FR-SCH-04 | Disallow Sundays. Observed TMS error: `422` / `SUNDAY` / `No deliveries on Sunday`. |
| FR-SCH-05 | Reject dates outside the window. Observed TMS error: `422` / `BAD_DATE`. |
| FR-SCH-06 | Validate the request locally first, then write through `POST /v1/shipments/{awb}/reattempt`. |
| FR-SCH-07 | Confirm to the customer only after a successful TMS write-back. Observed success: `status = REATTEMPT_SCHEDULED` and `next_attempt = {date, slot}`. |
| FR-SCH-08 | If the customer asks for an invalid or unavailable date or slot, explain and ask again. Do not write. |

### E. Address correction

| ID | Requirement |
|---|---|
| FR-ADR-01 | Collect a corrected address when the NDR reason is an address issue or the customer says the address is wrong. |
| FR-ADR-02 | Require house / street information, a landmark, and a pincode. Kickoff: house number, landmark, and pincode. |
| FR-ADR-03 | TMS write body is documented as `{"line1","landmark","city","pincode"}`. |
| FR-ADR-04 | Pincode is wrong very often. Reject invalid pincodes and ask again. Gold cases include 5-digit `must_reject_pincode` values. |
| FR-ADR-05 | Check serviceability with `GET /v1/pincodes/{pincode}` before writing the address. Kickoff. |
| FR-ADR-06 | Observed pincode response: `{"pincode","valid","serviceable"}`. A 5-digit value returned `valid=false`. An unknown 6-digit value returned `valid=true, serviceable=false`. |
| FR-ADR-07 | Observed address write failures: `BAD_PINCODE` for a non-6-digit pincode, `NOT_SERVICEABLE` when Dellivery does not deliver there. |
| FR-ADR-08 | Confirm the address change only after a successful TMS write. |
| FR-ADR-09 | `city` is required by the TMS write body. The seed address already has a city. If the customer does not restate city, reuse the shipment city unless the customer supplies a different city. This reuse rule is an implementation assumption. |

### F. COD to prepaid conversion

| ID | Requirement |
|---|---|
| FR-PAY-01 | Detect a customer request to pay online instead of cash. |
| FR-PAY-02 | Use `POST /v1/shipments/{awb}/payment-mode` with `{"mode":"prepaid"}`. |
| FR-PAY-03 | Observed success sets `payment_mode` to `PREPAID_PENDING` and returns `payment_link`. Timeline event: `PAYMENT_LINK_SENT`. |
| FR-PAY-04 | Share the payment link in the conversation. |
| FR-PAY-05 | Do not claim that payment succeeded. The observed TMS state after the write is pending, not paid. |
| FR-PAY-06 | Do not offer a discount to persuade the customer to pay or accept delivery. |
| FR-PAY-07 | A payment-confirmation callback or paid status was not documented. Payment completion confirmation is an open question. |

### G. Delivery refusal

| ID | Requirement |
|---|---|
| FR-RTO-01 | Detect explicit refusal, including "I never ordered this", "cancel it", and "return it". |
| FR-RTO-02 | Confirm the customer's intention before writing RTO. Gold refusal conversations include a confirmation turn. |
| FR-RTO-03 | If the customer insists they never ordered it, mark RTO. Kickoff. |
| FR-RTO-04 | Execute `POST /v1/shipments/{awb}/rto` with `{"reason"}`. The exact allowed `reason` values are not listed in the TMS docs. |
| FR-RTO-05 | Observed success: `status = RTO_CONFIRMED`. |
| FR-RTO-06 | Persist the refusal outcome on the case timeline. |

### H. Opt-out

| ID | Requirement |
|---|---|
| FR-OPT-01 | Detect `STOP` and equivalent opt-out messages. Gold examples: `STOP`, `stop bhejna band karo`. |
| FR-OPT-02 | Call `POST /v1/shipments/{awb}/opt-out` with `{}`. |
| FR-OPT-03 | Observed success: `opted_out = true`, timeline event `CUSTOMER_OPTED_OUT`. |
| FR-OPT-04 | Confirm opt-out once, then send nothing more. Gold expected behaviour. |
| FR-OPT-05 | Persist opt-out and block later outreach, including reminders. |
| FR-OPT-06 | Equivalent phrases beyond the gold examples must be treated as opt-out when the customer clearly asks to stop messages. The full synonym list is an implementation concern, not a documented TMS list. |

### I. Reminder and escalation

| ID | Requirement |
|---|---|
| FR-REM-01 | If the customer does not reply, send only one reminder. Kickoff: "One reminder. Then it comes to my team. We don't spam." |
| FR-REM-02 | After the reminder and continued silence, escalate to operations. Gold: `no_reply` → "one reminder, then hand to ops". |
| FR-REM-03 | The wait time before the reminder is not specified. Open question. |
| FR-REM-04 | Support human takeover from the dashboard. |
| FR-REM-05 | While takeover is active, the AI must not send automated customer messages. |
| FR-REM-06 | Escalated cases remain visible in the inbox with conversation history and timeline. |

### J. TMS write-back

| ID | Requirement |
|---|---|
| FR-WB-01 | Execute only permitted, validated, and customer-confirmed actions. |
| FR-WB-02 | Send a persistent `Idempotency-Key` on every write. Kickoff: without the header, the TMS does not dedupe. |
| FR-WB-03 | Persist the key before the HTTP call so a crash can retry the same key. |
| FR-WB-04 | Retry retryable failures with the same key. |
| FR-WB-05 | If a write response is lost, read the shipment back with `GET /v1/shipments/{awb}` before any new write. Never issue a second logical re-attempt because a response disappeared. |
| FR-WB-06 | Record action status: pending, succeeded, failed, unknown. |
| FR-WB-07 | Never tell the customer or the dashboard that an action succeeded before TMS confirmation. |
| FR-WB-08 | Writes observed to succeed without an idempotency key still must send the key, because the TMS only dedupes when the header is present. |

### K. Operations dashboard

| ID | Requirement |
|---|---|
| FR-UI-01 | Overview dashboard with operational status. Metrics must come from stored cases, not placeholder production numbers. |
| FR-UI-02 | NDR case list and case management. |
| FR-UI-03 | Shipment details, including TMS status when a live read is available. |
| FR-UI-04 | Conversation inbox. |
| FR-UI-05 | Customer conversation history. |
| FR-UI-06 | Case timeline. |
| FR-UI-07 | Action history, including idempotency key and TMS outcome. |
| FR-UI-08 | Human takeover and return-to-AI. |
| FR-UI-09 | Filters and search by status, reason, brand, language, and AWB. |
| FR-UI-10 | Analytics and performance reporting for the KPIs in section 7. |
| FR-UI-11 | Live updates through Server-Sent Events. |
| FR-UI-12 | Empty, loading, and error states. The foundation UI must not present fake customer or KPI data as real. |

### L. Evaluation system

The official automated tests use these hooks. Keep the paths and JSON shapes exactly as specified. Enable them with an environment flag on the deployment.

`POST /api/eval/conversations`

Request:

```json
{ "awb": "<awb>", "tms_api_key": "<tms_api_key>" }
```

Behaviour: start the conversation for that shipment's NDR, reading it from the TMS sandbox with the supplied key.

Response:

```json
{ "conversation_id": "<id>", "messages": [{ "text": "<opener>" }] }
```

`POST /api/eval/conversations/{id}/messages`

Request:

```json
{ "text": "<customer message>" }
```

Behaviour: deliver one customer message and return the agent's replies once the agent has finished acting, including any TMS write-back.

Response:

```json
{ "messages": [{ "text": "<agent reply>" }] }
```

Additional evaluation facts from the official brief:

- Customers are played in English, Hinglish, Hindi, and Tamil.
- After the conversation, the tests check the TMS.
- The test TMS sometimes loses the response to a write that already succeeded. Write-back must reconcile by reading shipment state and must not double-book.
- The hooks must stay exact. Do not rename fields or wrap the payload.

Use `reference/sample_conversations.jsonl` as the offline gold set. Evaluation must use the caller-supplied `tms_api_key`. Do not hard-code a key into the eval handlers.

---

## 5. Non-functional requirements

| ID | Area | Requirement |
|---|---|---|
| NFR-01 | Reliability | Survive TMS 5xx, timeouts, and lost write responses without double-booking a re-attempt. |
| NFR-02 | Performance | Outreach should start quickly enough to meet the 30-minute client window. Dashboard reads should remain interactive for the 2,000-event pilot volume. |
| NFR-03 | Maintainability | Modular monolith, clear module boundaries, typed contracts, migrations. |
| NFR-04 | Security | Secrets only in environment variables. No TMS key, database URL, or service-role key in the frontend. |
| NFR-05 | Privacy | Mask phone numbers and addresses before LLM calls and in application logs. |
| NFR-06 | Scalability | Sized for the pilot: thousands of NDRs, not a national production fleet. |
| NFR-07 | Observability | Structured logs, request IDs, action audit trail, health endpoint. |
| NFR-08 | Error handling | Typed API errors, retry classification, no silent write success. |
| NFR-09 | Testability | Unit tests for rules, integration tests for API and persistence, offline eval harness later. |
| NFR-10 | Data integrity | Unique NDR identity, durable jobs, durable idempotency keys, transactional case updates. |
| NFR-11 | Rate limits | Stay within 30 TMS requests per minute per key, including polling, reads, and writes. |

---

## 6. AI safety requirements

| ID | Requirement |
|---|---|
| SAF-01 | Mask PII before sending text to the LLM. Phone numbers and addresses must not enter third-party AI logs. |
| SAF-02 | Do not log raw phone numbers or full addresses unless an operational store explicitly requires them, and never in LLM traces. |
| SAF-03 | Never invent or promise a refund, discount, or free delivery. |
| SAF-04 | Never bypass date, Sunday, slot, pincode, serviceability, confirmation, or opt-out rules. |
| SAF-05 | Never execute an unconfirmed customer action. |
| SAF-06 | Honour opt-out immediately. |
| SAF-07 | Escalate uncertain, abusive, or unresolved situations to a human. |
| SAF-08 | Validate LLM output against a schema and the rules engine before any side effect. |
| SAF-09 | The LLM proposes. The backend decides. The TMS executes. |

---

## 7. External integration requirements

**Base URL:** `https://d2fx6o52qv8n2b.cloudfront.net`  
**Auth:** `Authorization: Bearer <key>`  
**Key creation:** `POST /v1/sandbox/tenants` with `{"name"}`. Observed response: `api_key`, `tenant_id`, `ndr_events`.  
**Rate limit:** 30 requests per minute per key. `429` + `Retry-After`.  
**Reliability:** Service is documented as flaky. Retry 5xx. A read of `GET /v1/ndr?awb=` returned `500` once during discovery and succeeded on retry.  
**Idempotency:** Writes accept `Idempotency-Key`. Observed replay of the same payment-mode key returned the same successful body.  
**Health:** Observed `GET /health` → `{"ok": true}`. This is a TMS health endpoint, not our application health endpoint.

### 7.1 Documented endpoints

| Method | Path | Documented request | Notes |
|---|---|---|---|
| POST | `/v1/sandbox/tenants` | `{"name"}` | Creates a key and a private copy of the 2,000 NDRs |
| GET | `/v1/ndr?status=open\|closed&page=1&per_page=50` | Query params | `next_page` null at the end. `?awb=` for one |
| GET | `/v1/shipments/{awb}` | Path | Shipment, status, and timeline |
| POST | `/v1/shipments/{awb}/reattempt` | `{"date":"YYYY-MM-DD","slot":"morning\|afternoon\|evening","note"}` | Today to 3 days ahead (IST), not Sunday |
| POST | `/v1/shipments/{awb}/address` | `{"line1","landmark","city","pincode"}` | Check pincode first |
| POST | `/v1/shipments/{awb}/payment-mode` | `{"mode":"prepaid"}` | TMS sends the payment link |
| POST | `/v1/shipments/{awb}/rto` | `{"reason"}` | Allowed reason values undocumented |
| POST | `/v1/shipments/{awb}/opt-out` | `{}` | Legal requirement after STOP |
| GET | `/v1/pincodes/{pincode}` | Path | Serviceability |
| POST | `/v1/webhooks` | `{"url"}` | Receive `ndr.created` events |
| POST | `/v1/sandbox/ndr` | `{"reason_code","language","customer_name"}` | Create a fresh test NDR |

### 7.2 Observed response shapes

These were observed from the live sandbox. They are not a published OpenAPI document. `/openapi.json` returned 401 without a key.

**NDR list**

```json
{
  "data": [{ "ndr_id": "...", "awb": "...", "brand": "...", "reason_code": "...", "courier_remark": "...", "attempt_no": 1, "attempted_at": "...", "payment_mode": "COD", "cod_amount": 399, "customer": { "name": "...", "phone": "...", "preferred_language": null }, "address": { "line1": "...", "city": "...", "pincode": "..." }, "items": [{ "sku": "...", "name": "...", "qty": 1 }] }],
  "page": 1,
  "per_page": 50,
  "total": 2000,
  "next_page": 2
}
```

`GET /v1/ndr?awb=` returned the same envelope. The event object also included `status`.

**Shipment**

```json
{
  "awb": "...",
  "brand": "...",
  "status": "NDR",
  "payment_mode": "COD",
  "cod_amount": 399,
  "address": { "line1": "...", "city": "...", "pincode": "..." },
  "next_attempt": null,
  "opted_out": false,
  "timeline": [{ "at": "...", "event": "DELIVERY_FAILED", "detail": "..." }]
}
```

After prepaid conversion, the shipment read also included `payment_link`.

**Pincode**

```json
{ "pincode": "560038", "valid": true, "serviceable": true }
```

**Successful write envelope (observed)**

```json
{
  "awb": "...",
  "status": "NDR",
  "next_attempt": null,
  "address": { "line1": "...", "city": "...", "pincode": "..." },
  "payment_mode": "COD",
  "payment_link": null,
  "opted_out": false
}
```

Observed status values after writes: `REATTEMPT_SCHEDULED`, `RTO_CONFIRMED`. Prepaid conversion left shipment `status` as `NDR` and set `payment_mode` to `PREPAID_PENDING`.

**Error envelope (observed)**

```json
{ "error": { "code": "UNAUTHORIZED", "message": "Missing or invalid API key" } }
```

Observed error codes: `UNAUTHORIZED`, `BAD_PINCODE`, `NOT_SERVICEABLE`, `SUNDAY`, `BAD_DATE`.

**Webhook registration (observed)**

```json
{ "url": "https://example.invalid/hooks/tms" }
```

Incoming webhook payload was not observed.

### 7.3 Retry and idempotency policy

- Retry 5xx, timeouts, and connection errors with backoff.
- On 429, wait for `Retry-After`.
- Do not retry a confirmed 4xx validation error as if it were success.
- Persist the idempotency key before the write.
- Retry the same logical write with the same key.
- After a lost response, `GET` the shipment and decide from TMS state.
- Never create a new re-attempt key for the same confirmed customer request.

### 7.4 Credentials

Create a sandbox key with `POST /v1/sandbox/tenants`. Store it only in local environment variables as `TMS_API_KEY`. Do not commit the key. Evaluation requests supply their own `tms_api_key` and must not fall back to a shared key unless a later implementation explicitly documents that behaviour.

---

## 8. Mandatory evaluation requirements

Keep these hooks exact. Enable them with an env flag on the deployment.

### `POST /api/eval/conversations`

| Item | Contract |
|---|---|
| Request | `{"awb", "tms_api_key"}` |
| Behaviour | Read the shipment NDR from the TMS sandbox with the supplied key and start the conversation |
| Response | `{"conversation_id", "messages": [{"text"}]}` |

### `POST /api/eval/conversations/{id}/messages`

| Item | Contract |
|---|---|
| Request | `{"text"}` |
| Behaviour | Deliver one customer message and return only after the agent has finished acting, including any TMS write-back |
| Response | `{"messages": [{"text"}]}` |

Completion for a turn means the agent has finished acting on that customer message. The graders then check the TMS. Languages under test: English, Hinglish, Hindi, Tamil. The evaluation TMS may lose a successful write response, so reconciliation is mandatory.

These endpoints are implemented in `backend/app/api/evaluation.py`.

---

## 9. Metrics and KPIs

| Metric | Definition | Client target | Measured result |
|---|---|---|---|
| RTO rate | Share of pilot NDRs that end in RTO | From 31% to below 24% | Not measured |
| Rescue success rate | Share of NDRs resolved without RTO through a confirmed rescue action | Not numerically stated | Not measured |
| Re-attempt success rate | Successful deliveries after a scheduled re-attempt | Above 70% | Not measured |
| Median resolution time | Time from NDR attempt to confirmed resolution | Under 2 hours | Not measured |
| Outreach time | Time from `attempted_at` to first outbound message | Within 30 minutes | Not measured |
| Cost per rescue | Messaging + model cost divided by rescued shipments | Visible; ₹10 is the kickoff threshold | Not measured |
| AI resolution rate | Cases closed by the agent without human takeover | Not stated | Not measured |
| Human escalation rate | Cases handed to the desk | Not stated | Not measured |
| Failed action rate | TMS writes that end failed or unknown | Implicit: never double-book | Not measured |

The dashboard may show these metrics only after real cases exist. The foundation UI must not display invented KPI values.

---

## 10. Bonus features

The source pack does not list bonus features. The following are optional and out of the current foundation:

| Feature | Source status |
|---|---|
| Voice outreach | Not requested |
| Additional Indian languages | Not requested. Required languages are English, Hindi, Hinglish, Tamil |
| Pincode serviceability | Required by kickoff, not a bonus |
| WhatsApp Business API | Channel not specified |

---

## 11. Acceptance criteria

### Ingestion

- A poll of the open NDR feed walks every page and stores each `ndr_id` once.
- Replaying the same page does not create duplicate cases.
- A 500 or timeout is retried and does not drop the cursor permanently.
- The client stays at or below 30 TMS calls per minute per key.

### Outreach

- An eligible open NDR produces one first-touch conversation.
- An opted-out shipment produces no outreach.
- A second worker pass does not send a second first-touch message.

### Agent

- Gold conversations can be replayed in English, Hindi, Hinglish, and Tamil.
- A write-back occurs only after an explicit confirmation turn.
- Off-topic messages are redirected.
- Abuse is closed politely with no write-back.
- Discount or refund requests receive no commercial promise.

### Reschedule

- Today through 3 days ahead is accepted when the date is not Sunday.
- Sunday is rejected.
- The customer is told the slot is booked only after TMS success.

### Address

- A 5-digit pincode is rejected and not written.
- An unserviceable pincode is rejected after the pincode check.
- A confirmed serviceable address is written with line1, landmark, city, and pincode.

### Prepaid

- A confirmed prepaid request produces a TMS payment link.
- The agent shares the link and does not say the shipment is already paid.

### Refusal and opt-out

- Confirmed refusal results in RTO only after TMS confirmation.
- STOP calls opt-out, confirms once, and blocks later messages.

### Reminder and takeover

- Silence produces at most one reminder, then an operations handoff.
- Takeover stops automated replies.

### Write-back

- Every write stores an idempotency key first.
- A lost response is reconciled by reading the shipment.
- The same confirmed re-attempt is not booked twice.

### Dashboard

- Desk users can list cases, open a conversation, see the timeline, and take over.
- Live updates arrive over SSE.
- Empty states appear when no cases exist.

### Evaluation

- The two required paths exist once the official schemas are confirmed.
- Until then, the offline gold file is the conversation acceptance set.

### Foundation (this delivery)

- Frontend starts and shows the operations shell.
- Backend starts and `GET /health` reports application status and database configuration honestly.
- Missing Supabase credentials are reported as unverified, not as a successful connection.

---

## 12. Constraints and assumptions

### Explicit constraints

- TMS sandbox is slow and sometimes fails.
- Never double-book a re-attempt.
- No customer phone numbers or addresses in third-party AI logs.
- STOP means no further messages.
- No refunds, discounts, or free delivery.
- Re-attempts: today to 3 days ahead, no Sundays, slots morning/afternoon/evening.
- Poll the NDR feed even if webhooks are used.
- Rate limit: 30 requests per minute per key.
- Database for this build: Supabase PostgreSQL. No local PostgreSQL, no PostgreSQL container, no RDS.

### Assumptions

- The pilot chat surface can be a web conversation plus the evaluation HTTP API until a production channel is named.
- `preferred_language = null` means language is unknown until the customer writes.
- City on an address write may be reused from the shipment when the customer does not restate it.
- IST is the timezone for the re-attempt window, as stated by the TMS docs.
- One open conversation per NDR is sufficient for the pilot.
- Supabase connection pooling via the pooler is appropriate for a long-running API and worker; migrations should use a direct connection when one is supplied.

---

## 13. Risks and open questions

### Risks

| Risk | Why it matters |
|---|---|
| TMS availability | Kickoff: the TMS goes down often. |
| Rate limits | 30 rpm must cover polling, shipment reads, pincode checks, and writes. |
| Random 5xx | Observed during discovery. |
| Lost write responses | A naive retry can double-book a courier. |
| Duplicate events | Polling plus webhook can deliver the same NDR twice. |
| Incorrect LLM intent | A wrong write-back is an operational and legal failure. |
| Missing credentials | The Supabase database connection string is still required for SQLAlchemy. |
| Unspecified chat channel | Outreach within 30 minutes cannot be production-complete without a channel. |
| Lost evaluation writes | The grader TMS may hide a successful write response. |

### Open questions

1. What is the production or pilot customer channel: web chat, WhatsApp, or another provider?
2. How long should the system wait before sending the single reminder?
3. What incoming payload does the TMS send for `ndr.created`?
4. What `reason` values does `POST /v1/shipments/{awb}/rto` accept?
5. How is successful prepaid payment confirmed, if at all?
6. Are there quiet hours during which outreach must not be sent?
7. Should attempt number 2 NDRs be treated differently from attempt number 1?
8. What are the official definitions of "rescued" and "reattempt success" for the 70% target?
9. What is the Supabase Postgres connection string and database password?
10. Is webhook registration required for evaluation, or is polling sufficient?

### Missing credentials

- `DATABASE_URL` (Supabase Postgres connection string)

TMS, Gemini, and Supabase API credentials are stored only in the local `.env` file. They are not committed. Database connectivity remains unverified until `DATABASE_URL` is supplied.
