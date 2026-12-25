# Discovery notes

**Date:** 24 Dec 2026  
**Workspace:** `d:\ACCIOJOBHACKATHON`  
**Pack:** Dellivery NDR rescue pilot pack v1.1

## What was inspected

The workspace was empty except for this discovery work. The official pack was loaded into `reference/` without modification:

| File | Role |
|---|---|
| `reference/README.md` | Pack index and TMS sandbox pointer |
| `reference/client_brief.md` | Client problem, pilot goals, constraints, 4-week targets |
| `reference/kickoff_transcript.md` | TMS behaviour, language mix, desk rules, cost question |
| `reference/ndr_events.jsonl` | 2,000 seed NDR events |
| `reference/sample_conversations.jsonl` | 300 gold conversations |

TMS documentation was read from `https://d2fx6o52qv8n2b.cloudfront.net/`. The page is plain text. `/openapi.json` returned 401 without a key.

A disposable sandbox tenant was created only to observe real response shapes. The key is not stored in this repository.

## Business facts extracted

- About 18% of COD first attempts fail.
- Desk size: 40 people in Gurugram.
- Manual reach: about 35%.
- RTO cost: INR 150–200 per shipment.
- Pilot targets: RTO 31% → below 24%, re-attempt success above 70%, median resolve under 2 hours.
- Outreach: every NDR customer within 30 minutes, on chat, in their language.
- Rescue actions: new slot, corrected address, COD to prepaid.
- Desk must see every conversation and take over any of them.
- Cost per rescue must be visible. Above ₹10 needs a finance story.

## Dataset facts

Seed NDRs: 2,000 unique events, all COD.

| Reason | Count |
|---|---|
| CUSTOMER_NOT_REACHABLE | 757 |
| ADDRESS_ISSUE | 462 |
| FUTURE_DELIVERY_REQUESTED | 270 |
| CUSTOMER_REFUSED | 266 |
| COD_NOT_READY | 245 |

Preferred language is missing on 613 events. Address objects have `line1`, `city`, `pincode` and no landmark.

Gold conversations: 300. Languages: en 94, hinglish 88, hi 69, ta 49. Write-back gold paths use a confirmation turn. Empty `customer_turns` means no reply: one reminder, then ops.

## TMS facts

Documented:

- Bearer auth
- Key via `POST /v1/sandbox/tenants`
- 30 rpm, 429 + Retry-After
- Flaky, retry 5xx
- Paginated NDR feed, 50 per page
- Webhook exists but drops events, so poll anyway
- Writes accept `Idempotency-Key`
- Re-attempt window: today to 3 days ahead IST, not Sunday

Observed, not published as OpenAPI:

- List envelope: `data`, `page`, `per_page`, `total`, `next_page`
- Pincode: `pincode`, `valid`, `serviceable`
- Payment-mode success: `PREPAID_PENDING` plus `payment_link`
- Errors: `UNAUTHORIZED`, `BAD_PINCODE`, `NOT_SERVICEABLE`, `SUNDAY`, `BAD_DATE`
- Shipment statuses seen: `NDR`, `REATTEMPT_SCHEDULED`, `RTO_CONFIRMED`

## Requirement dependencies

```text
TMS key
  → NDR ingestion
    → case persistence
      → outreach
        → conversation + language
          → structured intent
            → business rules
              → customer confirmation
                → idempotent TMS write
                  → timeline
                    → dashboard + KPIs
```

Evaluation endpoints depend on the conversation engine and live TMS reads. Dashboard metrics depend on persisted outcomes. Cost per rescue depends on recorded model and message cost.

## Evaluation contract

The official automated tests require these exact hooks, enabled by an env flag:

- `POST /api/eval/conversations` with `{"awb", "tms_api_key"}` returns `{"conversation_id", "messages": [{"text"}]}`
- `POST /api/eval/conversations/{id}/messages` with `{"text"}` returns `{"messages": [{"text"}]}` after the agent finishes acting, including TMS write-back

Graders play customers in English, Hinglish, Hindi, and Tamil, then check the TMS. The test TMS sometimes loses the response to a write that succeeded.

## What is missing

- Named customer messaging channel
- Reminder delay
- Incoming webhook payload
- RTO reason enum
- Payment-success confirmation
- Supabase Postgres connection string (`DATABASE_URL`)

These gaps are listed in `REQUIREMENT.md`. They are not filled with invented contracts.

## Status

These notes describe what was known before the build. Later findings about the TMS and Gemini are in section 13 of `docs/IMPLEMENTATION_AUDIT.md`.
