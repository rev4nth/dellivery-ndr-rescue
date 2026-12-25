# System design

## High-level architecture

```mermaid
flowchart TB
  subgraph clients
    Desk[Ops desk]
    Customer[Customer chat / evaluator]
  end

  subgraph app[Modular monolith]
    FE[Next.js frontend]
    API[FastAPI API]
    ING[NDR ingestion]
    CONV[Conversation service]
    INT[Intent extraction]
    RULES[Rules engine]
    ACT[Action execution]
    TMSL[TMS client]
    WRK[Background worker]
    EVAL[Evaluation service]
    OBS[Logging and health]
  end

  DB[(Supabase PostgreSQL)]
  TMS[Dellivery TMS]
  LLM[LLM]

  Desk --> FE
  FE --> API
  Customer --> API
  API --> CONV
  API --> EVAL
  WRK --> ING
  ING --> TMSL
  CONV --> INT
  INT --> LLM
  CONV --> RULES
  RULES --> ACT
  ACT --> TMSL
  TMSL --> TMS
  API --> DB
  WRK --> DB
  API --> OBS
```

## NDR ingestion lifecycle

```mermaid
sequenceDiagram
  participant W as Worker
  participant T as TMS
  participant D as Supabase
  W->>T: GET /v1/ndr?status=open&page=N
  T-->>W: page of events or 5xx/429
  alt retryable failure
    W->>W: backoff and retry
  else page received
    W->>D: upsert by ndr_id
    W->>D: enqueue outreach job if new and eligible
  end
  W->>T: next page until next_page is null
```

Polling is mandatory. A webhook, if used, only wakes the worker to re-read the NDR.

## Customer conversation lifecycle

```mermaid
stateDiagram-v2
  [*] --> Ingested
  Ingested --> OutreachSent
  OutreachSent --> AwaitingCustomer
  AwaitingCustomer --> ReminderSent: silence
  ReminderSent --> Escalated: still silent
  AwaitingCustomer --> InConversation: customer reply
  InConversation --> AwaitingConfirmation: intent extracted
  AwaitingConfirmation --> WritePending: customer confirms
  WritePending --> Resolved: TMS confirms
  WritePending --> Escalated: TMS fails closed
  InConversation --> OptedOut: STOP
  InConversation --> ClosedPolitely: abuse
  InConversation --> HumanTakeover: desk joins
  HumanTakeover --> Resolved: desk completes
```

## AI intent extraction and validation

```mermaid
flowchart TD
  Msg[Customer message] --> Mask[Mask phone and address]
  Mask --> Intent[Extract structured intent]
  Intent --> Schema{Schema valid?}
  Schema -->|no| Clarify[Ask clarification or escalate]
  Schema -->|yes| Rules[Business rules engine]
  Rules -->|blocked| Explain[Explain rule and ask again]
  Rules -->|needs confirm| Confirm[Ask explicit confirmation]
  Rules -->|confirmed and valid| Act[Action execution service]
  Act --> TMS[TMS write]
```

The LLM may classify and phrase. It may not choose an unvalidated TMS call.

## TMS write-back lifecycle

```mermaid
sequenceDiagram
  participant C as Conversation
  participant R as Rules
  participant A as Action service
  participant D as Supabase
  participant T as TMS
  C->>R: confirmed intent
  R-->>A: authorised action
  A->>D: persist action + idempotency key
  A->>T: POST write with Idempotency-Key
  alt success body
    T-->>A: confirmed shipment state
    A->>D: mark succeeded + timeline
  else lost response or 5xx
    A->>T: GET /v1/shipments/{awb}
    A->>D: succeed only if TMS state matches
    A->>T: retry same key if still unknown
  end
```

## Failure recovery and retries

```mermaid
flowchart TD
  Call[TMS call] --> Result{Outcome}
  Result -->|2xx| Done[Record confirmed state]
  Result -->|429| Wait[Wait Retry-After]
  Result -->|5xx or timeout| Retry[Backoff retry]
  Result -->|write response lost| Read[GET shipment]
  Result -->|4xx validation| Stop[Do not retry as success]
  Wait --> Call
  Retry --> Call
  Read -->|state matches| Done
  Read -->|state unchanged| Retry
  Read -->|still unknown| Unknown[Mark unknown and escalate]
```

## Frontend / backend interaction

```mermaid
sequenceDiagram
  participant UI as Ops console
  participant API as FastAPI
  participant DB as Supabase
  UI->>API: GET cases / conversations
  API->>DB: read
  API-->>UI: JSON
  UI->>API: GET again every few seconds
  API-->>UI: current state
  UI->>API: POST takeover
  API->>DB: record takeover
  API-->>UI: updated case
```

## Lifecycles in prose

**Ingestion.** The worker polls open NDRs, stores new events, and queues outreach. Duplicate pages are harmless because `ndr_id` is unique.

**Conversation.** Outreach opens a conversation. The agent keeps context, asks for missing fields, and waits for confirmation. Silence gets one reminder, then ops.

**Action.** Confirmed intent becomes a durable action row. The TMS is called with that row's idempotency key. The customer hears success only after confirmation.

**Dashboard.** The desk sees cases, messages, and timeline events. Takeover freezes automated replies.

## Status

All of the above is implemented except the TMS webhook, which is optional.
