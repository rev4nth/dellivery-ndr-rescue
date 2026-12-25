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
| 10 | Deployment | Frontend on Vercel, backend on EC2 over HTTPS |

## Evidence

| Check | Result |
|---|---|
| Backend tests | 675 passed |
| Gold replay, rules only, in-sample | 300 of 300 |
| Live scenarios through the evaluation hooks | 29 of 29 on the third run (26 and 27 before fixes) |
| Ingestion | 2,000 NDRs in about 2 min 20 s; a repeat poll added none; a worker killed mid-poll resumed without duplicates |
| First contact | 2,000 of 2,000 within 30 minutes of ingestion. None within 30 minutes of the failed attempt, because the seed attempts are days old |
| Console | Production build passes; checked in Chrome at 1440 and 390 px; takeover and operator sign-in exercised |

## Final review

The technical audit, redesign, independent evaluation and hardening are finished on the branch `final-polish` and **not yet deployed**. See `docs/DEPLOYMENT_READINESS.md`.

## Remaining work

1. Use a paid Gemini key. The current one is throttled.
2. Have native speakers review the Hindi and Tamil texts.
3. Confirm the assumptions below with the client.

## Assumptions to confirm

- The reminder goes out after 4 hours of silence, and the case goes to the desk 4 hours after that.
- Same-day slots close at 12:00, 16:00 and 20:00 IST.
- The city of a corrected address is taken from the pincode when the customer does not give it.

## Good to have and bonus

| Item | Status |
|---|---|
| Gold evaluation and cost per rescue | Done |
| Settings per brand | Done |
| Pincode check, replies in Hindi and Tamil script | Done |
| Voice call | Done in the web chat. Real phone calls need a telephony provider |
