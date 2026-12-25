# API design

## Conventions

- Application health: `GET /health`
- Versioned product API: `/api/v1`
- Evaluation paths: `/api/eval/...` as required by the hackathon
- JSON request and response bodies
- Errors use a stable envelope: `{"error":{"code","message"}}`

The evaluation hooks must match the official contract exactly and must be enabled with an environment flag on the deployment.

## Health

### `GET /health`

Returns application status and an honest database status.

```json
{
  "status": "ok",
  "app": "Dellivery NDR Rescue",
  "environment": "development",
  "database": {
    "configured": false,
    "connected": false,
    "detail": "DATABASE_URL is not set"
  },
  "tms": {
    "configured": false
  }
}
```

`status` is `ok` when the process is up. Database connectivity is reported separately. A missing `DATABASE_URL` is not reported as a successful database connection.

## Console endpoints

These need the `X-Ops-Token` header when `OPS_API_TOKEN` is set. In production without a token configured they answer 503.

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/v1/status` | Build phase and configuration, no token needed |
| GET | `/api/v1/cases` | List, search and filter NDR cases |
| GET | `/api/v1/cases/{id}` | Case, shipment, messages, TMS writes, timeline |
| GET | `/api/v1/metrics?source=&date_from=&date_to=` | KPIs calculated from stored records |
| GET | `/api/v1/activity` | Latest events on pilot cases |
| GET | `/api/v1/worker` | Last NDR poll, job counts and recent Gemini results |
| POST | `/api/v1/conversations/{id}/takeover` | Stop the agent and take control, with a reason. 409 if a colleague has it |
| POST | `/api/v1/conversations/{id}/notes` | Internal note, never shown to the customer |
| POST | `/api/v1/conversations/{id}/release` | Return the conversation to the agent |
| POST | `/api/v1/conversations/{id}/messages` | Desk message to the customer |
| POST | `/api/v1/conversations/{id}/call` | Have the agent call the customer in the web chat |
| GET | `/api/v1/brands` | Settings of every brand |
| POST | `/api/v1/brands` | Save the settings of one brand |

## Customer chat endpoints

The conversation id in the link is the only credential, so these return no address or phone number beyond what the chat itself contains.

| Method | Path |
|---|---|
| GET | `/api/chat/{conversation_id}` |
| POST | `/api/chat/{conversation_id}/messages`, with `voice: true` for a spoken turn |
| POST | `/api/chat/{conversation_id}/call/answer` |
| POST | `/api/chat/{conversation_id}/call/end` |

The TMS webhook receiver and an event stream were planned and are not built. Polling covers both.

## Evaluation endpoints

Keep these hooks exact. Enable them with `EVAL_HOOKS_ENABLED=true` on the deployment.

### `POST /api/eval/conversations`

```json
{ "awb": "<awb>", "tms_api_key": "<tms_api_key>" }
```

returns

```json
{ "conversation_id": "<id>", "messages": [{ "text": "<opener>" }] }
```

The handler reads the shipment NDR from the TMS sandbox with the supplied key and starts the conversation.

### `POST /api/eval/conversations/{id}/messages`

```json
{ "text": "<customer message>" }
```

returns

```json
{ "messages": [{ "text": "<agent reply>" }] }
```

Return only after the agent has finished acting on the message, including any TMS write-back. The evaluation TMS may lose a successful write response, so the handler must reconcile against shipment state before finishing.

## Frontend consumption

The console calls the API at `NEXT_PUBLIC_API_URL`.
