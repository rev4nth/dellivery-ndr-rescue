# Implementation plan

Last updated: 25 Dec 2026. Phases follow the engineering brief.

| Phase | Scope | Status |
|---|---|---|
| 0 | Repository audit | Done |
| 1 | TMS client | Done |
| 2 | NDR ingestion and worker | Done |
| 3 | Conversation engine | Done |
| 4 | Rescue workflows | Done. Reminder and escalation were checked in tests only, not over real waiting time |
| 5 | Write-back and reconciliation | Done |
| 6 | Evaluation endpoints | Done, checked against the live sandbox |
| 7 | Operations dashboard | Done |
| 8 | Human takeover | Done |
| 9 | Testing | Done, except a native-speaker review of Hindi and Tamil |
| 10 | Deployment | **Open.** Files are ready; no container has been built and nothing is deployed |

## Evidence

| Check | Result |
|---|---|
| Backend tests | 562 passed |
| Gold replay, rules only, in-sample | 300 of 300 |
| Live scenarios through the evaluation hooks | 29 of 29 on the third run (26 and 27 before fixes) |
| Ingestion | 2,000 NDRs in about 2 min 20 s; a repeat poll added none; a worker killed mid-poll resumed without duplicates |
| First contact | 2,000 of 2,000 within 30 minutes of ingestion. None within 30 minutes of the failed attempt, because the seed attempts are days old |
| Console | Production build passes; checked in Chrome at 1440 and 390 px; takeover and operator sign-in exercised |

## Remaining work

1. Build the images and start Compose on a machine with Docker.
2. Deploy to EC2 behind TLS and run `live_eval.py` against the public address. Steps: `docs/setup/deployment.md`.
3. Set `LLM_MODEL=gemini-3.5-flash-lite` and use a paid key.
4. Have native speakers review the Hindi and Tamil texts.
5. Confirm the assumptions below with the client.

## Assumptions to confirm

- The reminder goes out after 4 hours of silence, and the case goes to the desk 4 hours after that.
- Same-day slots close at 12:00, 16:00 and 20:00 IST.
- The city of a corrected address is taken from the pincode when the customer does not give it.

## Not started

Voice outreach and brand-specific tone. Both are bonus items and wait for Phase 10.
