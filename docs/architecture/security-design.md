# Security and privacy design

## Secrets

| Secret | Where it may live | Browser |
|---|---|---|
| `DATABASE_URL` | Backend environment | Never |
| `SUPABASE_SERVICE_ROLE_KEY` | Backend only, if a later feature needs it | Never |
| `SUPABASE_ANON_KEY` | Only if a browser Supabase feature is added | Not used by the foundation |
| `TMS_API_KEY` | Backend environment | Never |
| `LLM_API_KEY` | Backend environment | Never |

`.env` is gitignored. `.env.example` contains placeholders only.

## PII

Legal constraint: no customer phone numbers or addresses in third-party AI logs.

Controls:

- Mask phone and address before LLM prompts
- Keep raw values in operational tables for desk use
- Structured logs use case IDs and AWB, not raw phone or full address
- Evaluation traces follow the same masking rule

## Action safety

- LLM output is schema-validated
- Rules engine enforces date, Sunday, slot, pincode, serviceability, confirmation, and opt-out
- TMS writes happen only in the action service
- Success is reported only after TMS confirmation

## Opt-out

STOP and equivalent requests call the TMS opt-out endpoint, persist the opt-out, and block later outreach.

## Commercial promises

The agent and the desk UI must not offer refunds, discounts, or free delivery.

## Transport

- Supabase connections use SSL
- Production deployment should terminate HTTPS at the edge
- CORS is limited to the configured frontend origin

## Evaluation keys

The TMS key sent with an evaluation request is kept only in the memory of the API process. It is not stored in the database or written to logs.

## Access

- The console API needs `X-Ops-Token`. This is one shared token, not per-user accounts. The name entered at takeover is recorded but not verified.
- The browser keeps the token in session storage, so it is gone when the tab closes.
- A customer chat link is protected only by its random conversation id.

## Voice calls

- The call rings in the customer's web chat. No phone number is dialled and no audio reaches our servers.
- The customer's browser turns speech into text. Chrome may do this online, so the page asks customers not to say an address or phone number. On-device recognition is used when the browser offers it.
- While the agent needs an address, the microphone stays off and the customer types. Addresses and links are never read aloud.
- Spoken turns go through the same consent, validation and STOP rules as typed ones.

## Known limits

- Redaction uses rules. An address written in an unusual way could pass through, which would then reach Gemini. The stored name, phone and address of the customer are also removed by exact match. Gemini receives the redacted message, recent redacted turns and basic order facts.
- There is no rate limit on the public chat and evaluation endpoints.
- Gemini's free tier may use submitted text to improve Google's products. Use a paid key in production.
