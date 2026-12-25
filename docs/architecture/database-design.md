# Database design

**Engine:** Supabase PostgreSQL  
**Access:** SQLAlchemy 2.x through `DATABASE_URL`  
**Migrations:** Alembic  
**Applied migrations:** `068612192a04` (foundation), `2a7c51e0b9d4` (rescue workflow), `5d1f8a37c2be` (brand settings and voice calls)

Sensitive customer fields stay in operational tables because the desk and TMS workflow need them. They are masked before LLM calls and omitted from routine logs.

## Entity relationship diagram

```mermaid
erDiagram
  CUSTOMERS ||--o{ SHIPMENTS : places
  SHIPMENTS ||--o{ NDR_CASES : generates
  NDR_CASES ||--o{ CONVERSATIONS : opens
  CONVERSATIONS ||--o{ MESSAGES : contains
  NDR_CASES ||--o{ ACTIONS : records
  NDR_CASES ||--o{ TIMELINE_EVENTS : audits
  NDR_CASES ||--o{ BACKGROUND_JOBS : schedules
  CUSTOMERS ||--o{ OPT_OUTS : requests
  CONVERSATIONS ||--o{ TAKEOVERS : handed_over
  SHIPMENTS ||--o{ OPT_OUTS : blocked

  CUSTOMERS {
    uuid id PK
    string display_name
    string phone_e164
    string preferred_language
    timestamptz created_at
  }
  SHIPMENTS {
    uuid id PK
    string awb UK
    string brand
    string payment_mode
    int cod_amount
    string city
    string pincode
    string address_line1
    string tms_status
  }
  NDR_CASES {
    uuid id PK
    string ndr_id UK
    uuid shipment_id FK
    string reason_code
    string status
    timestamptz attempted_at
  }
  CONVERSATIONS {
    uuid id PK
    uuid case_id FK
    string language
    string state
    bool human_takeover
  }
  MESSAGES {
    uuid id PK
    uuid conversation_id FK
    string direction
    string body
  }
  ACTIONS {
    uuid id PK
    uuid case_id FK
    string action_type
    string idempotency_key UK
    string status
  }
  TIMELINE_EVENTS {
    uuid id PK
    uuid case_id FK
    string event_type
  }
  BACKGROUND_JOBS {
    uuid id PK
    string job_type
    string status
    timestamptz run_after
  }
  OPT_OUTS {
    uuid id PK
    uuid customer_id FK
    uuid shipment_id FK
    string source
  }
  TAKEOVERS {
    uuid id PK
    uuid conversation_id FK
    string actor
    string status
  }
```

## Tables

### `customers`

Purpose: desk identity and language preference. Phone is stored for operations, not for LLM prompts.

| Field | Type | Notes |
|---|---|---|
| id | UUID PK | |
| display_name | varchar(200) | |
| phone_e164 | varchar(20) | Indexed. Not unique across brands in the seed data assumption; uniqueness is not claimed by the pack |
| preferred_language | varchar(16) null | `en`, `hi`, `ta`, or null |
| created_at / updated_at | timestamptz | |

### `shipments`

Purpose: TMS shipment snapshot.

| Field | Type | Notes |
|---|---|---|
| id | UUID PK | |
| awb | varchar(32) | Unique |
| customer_id | UUID FK | |
| brand | varchar(120) | |
| payment_mode | varchar(32) | COD, PREPAID_PENDING, etc. |
| cod_amount | integer | |
| address_line1 | text | |
| landmark | text null | Present after correction |
| city | varchar(80) | |
| pincode | varchar(12) | |
| tms_status | varchar(40) | Last confirmed TMS status |
| opted_out | boolean | |
| created_at / updated_at | timestamptz | |

Indexes: unique `awb`, index `pincode`, index `brand`.

### `ndr_cases`

Purpose: one rescue case per TMS NDR.

| Field | Type | Notes |
|---|---|---|
| id | UUID PK | |
| ndr_id | varchar(40) | Unique. Duplicate-event protection |
| shipment_id | UUID FK | |
| reason_code | varchar(40) | |
| courier_remark | text | |
| attempt_no | integer | |
| attempted_at | timestamptz | Outreach SLA starts here |
| status | varchar(40) | ingested, outreach_queued, in_progress, waiting_customer, escalated, resolved, opted_out, rto |
| resolution | varchar(40) null | reattempt, address_update, prepaid, rto, no_reply, opt_out |
| created_at / updated_at | timestamptz | |

Indexes: unique `ndr_id`, index `(status, attempted_at)`, index `reason_code`.

### `conversations`

| Field | Type | Notes |
|---|---|---|
| id | UUID PK | |
| case_id | UUID FK | One current conversation per case, enforced by a partial unique index |
| language | varchar(16) | |
| state | varchar(40) | |
| human_takeover | boolean | |
| reminder_sent_at | timestamptz null | At most one reminder |
| created_at / updated_at | timestamptz | |

### `messages`

| Field | Type | Notes |
|---|---|---|
| id | UUID PK | |
| conversation_id | UUID FK | |
| direction | varchar(16) | inbound, outbound, system |
| sender | varchar(16) | customer, agent, desk, system |
| body | text | |
| created_at | timestamptz | |

Index: `(conversation_id, created_at)`.

### `actions`

Purpose: durable TMS write-back record.

| Field | Type | Notes |
|---|---|---|
| id | UUID PK | |
| case_id | UUID FK | |
| action_type | varchar(32) | reattempt, address, payment_mode, rto, opt_out |
| idempotency_key | varchar(120) | Unique. Persisted before the HTTP call |
| request_payload | jsonb | Validated payload |
| status | varchar(20) | pending, succeeded, failed, unknown |
| tms_response | jsonb null | Confirmed response |
| last_error | text null | |
| created_at / updated_at | timestamptz | |

### `timeline_events`

| Field | Type | Notes |
|---|---|---|
| id | UUID PK | |
| case_id | UUID FK | |
| event_type | varchar(40) | |
| detail | jsonb | |
| created_at | timestamptz | |

Index: `(case_id, created_at)`.

### `background_jobs`

| Field | Type | Notes |
|---|---|---|
| id | UUID PK | |
| job_type | varchar(40) | ingest_poll, outreach, reminder, write_retry |
| payload | jsonb | |
| status | varchar(20) | pending, running, succeeded, failed |
| run_after | timestamptz | |
| attempts | integer | |
| locked_at | timestamptz null | Lease |
| last_error | text null | |
| created_at / updated_at | timestamptz | |

Index: `(status, run_after)`.

### `opt_outs`

| Field | Type | Notes |
|---|---|---|
| id | UUID PK | |
| customer_id | UUID FK | |
| shipment_id | UUID FK | |
| source | varchar(40) | customer_stop, tms |
| created_at | timestamptz | |

Unique: `(shipment_id)`.

### `takeovers`

| Field | Type | Notes |
|---|---|---|
| id | UUID PK | |
| conversation_id | UUID FK | |
| actor | varchar(120) | Desk user identifier |
| status | varchar(20) | active, released |
| started_at | timestamptz | |
| ended_at | timestamptz null | |

## Added by `2a7c51e0b9d4`

| Table | Added | Why |
|---|---|---|
| `shipments` | `items`, `next_attempt`, `payment_link` | Shown to the customer or the desk |
| `ndr_cases` | `source`, `first_contacted_at`, `resolved_at`, `escalated_at`, `escalation_reason` | Metrics, and keeping evaluation cases out of pilot figures |
| `conversations` | `is_current`, `context`, `last_intent`, `last_message_at`, `last_customer_message_at`, `locked_until` | Memory between turns, and one turn at a time |
| `messages` | `meta` | Who wrote it and how it was read |
| `background_jobs` | `dedupe_key` | A job cannot be queued twice |
| `sync_checkpoints` | new table | A restarted worker continues from the last page |
| `llm_calls` | new table | Token use for the cost estimate. No prompt text is stored |

## Added by `5d1f8a37c2be`

| Table | Purpose |
|---|---|
| `brand_settings` | Tone, allowed actions, reply languages and the voice call switch. A brand without a row uses the defaults |
| `voice_calls` | One row per call: ringing, answered, completed, missed or declined. No audio is stored |

## Duplicate prevention and idempotency

- `ndr_cases.ndr_id` unique
- `shipments.awb` unique
- `actions.idempotency_key` unique
- Outreach job creation checks for an existing conversation
- Reminder checks `reminder_sent_at`

## Connection notes

- Runtime API and worker: Supabase pooler URL is acceptable if prepared statements are handled correctly.
- Alembic migrations: prefer the direct database connection.
- SSL is required.
- The frontend never receives `DATABASE_URL`.
