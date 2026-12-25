# TMS integration design

## Source

- Docs: `https://d2fx6o52qv8n2b.cloudfront.net/`
- Kickoff: poll even if webhooks are used; 30 rpm; retry 5xx; always send `Idempotency-Key` on writes
- Observed sandbox behaviour is recorded in `REQUIREMENT.md`

## Client rules

- Base URL from `TMS_BASE_URL`
- Key from `TMS_API_KEY`
- HTTPX async client
- Timeout on every call
- One logical rate limiter per key, budgeted below 30 rpm so shipment read-back still has room
- Retry 5xx, timeouts, and connection errors
- Honour `429` and `Retry-After`
- Do not invent undocumented endpoints

## Read path

1. `GET /v1/ndr?status=open&page={n}&per_page=50`
2. Continue while `next_page` is not null
3. `GET /v1/ndr?awb=` when a single event is needed
4. `GET /v1/shipments/{awb}` after writes and after lost responses
5. `GET /v1/pincodes/{pincode}` before an address write

## Write path

| Action | Endpoint | Body |
|---|---|---|
| Reschedule | `POST /v1/shipments/{awb}/reattempt` | `date`, `slot`, `note` |
| Address | `POST /v1/shipments/{awb}/address` | `line1`, `landmark`, `city`, `pincode` |
| Prepaid | `POST /v1/shipments/{awb}/payment-mode` | `{"mode":"prepaid"}` |
| RTO | `POST /v1/shipments/{awb}/rto` | `{"reason"}` |
| Opt-out | `POST /v1/shipments/{awb}/opt-out` | `{}` |

Every write:

1. Validate locally.
2. Insert an `actions` row with a unique idempotency key.
3. Send `Idempotency-Key`.
4. On success, store the TMS body and append a timeline event.
5. Read the shipment back, also after a good answer, and compare it with the request.
6. Tell the customer only when the shipment shows the change. Otherwise retry with the same key, and then hand the case to the desk.

## Idempotency key shape

```text
{ndr_id}:{action_type}:{epoch}:{payload_digest}
```

`epoch` counts the actions that already succeeded on the case, so a customer who later changes back to an earlier slot gets a new key. The digest matters because the TMS answers a reused key with the **old** result and status 200, even when the body is different.

## Webhooks

`POST /v1/webhooks` with `{"url"}` is documented. Incoming `ndr.created` payload is an open question. Even after registration, polling remains the source of recovery.

## Sandbox helpers

- `POST /v1/sandbox/tenants` creates a key
- `POST /v1/sandbox/ndr` creates a fresh test NDR

These are for setup and testing. They are not part of the customer rescue path.

## Observed behaviour

- A replayed write carries the header `idempotent-replay: true`.
- The same booking under a new key adds a second re-attempt, so a key is never regenerated for a retry.
- Writes after an opt-out return 409 `OPTED_OUT`.
- A re-attempt after a return was booked is accepted by the TMS. The agent does not use this and sends the case to the desk.
- The TMS reports no final delivery and no payment result.

## Budget

The 30 requests a minute are split: 18 for the worker and 12 for the API. An evaluation key has its own budget. A write is tried at most five times within 45 seconds with the same key, and is then marked `unknown`, never `succeeded`.
