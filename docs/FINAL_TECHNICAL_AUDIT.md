# Final technical audit

**Date:** 25 December 2026  
**Scope:** every backend module, every console and customer page, the database schema, Docker, nginx, EC2, Vercel and Supabase.  
**Method:** code reading, the test suite, small experiments on an isolated copy, and read-only measurements of production. Nothing in production was changed.

**Confirmed** means the problem was reproduced or follows directly from the code. **Risk** means it could happen under conditions we have not seen.

## Baseline before any change

| Check | Result |
|---|---|
| Backend tests | 610 passed |
| Official sample conversations, rules only | 300 of 300 (in-sample) |
| Frontend types and lint | Clean |
| Known vulnerable packages | None in npm (production) or Python |
| Frontend tests | None existed |
| Frontend JavaScript and CSS | 793 KB, 254 KB compressed |
| Server memory in use | About 200 MB of 8 GB across three containers |

Typical response time in production, measured from the project PC:

| Request | Median |
|---|---|
| `/api/v1/status` (no database) | 0.13 s |
| `/health` | 0.66 s |
| `/api/v1/cases` | 0.97 s |
| `/api/v1/metrics` | 1.88 s |

## Findings

| ID | Severity | Type | Finding | Status |
|---|---|---|---|---|
| PRI-1 | High | Confirmed | Unusual addresses and names reached Gemini | Fixed |
| PRI-2 | High | Confirmed | Database errors could write phone numbers and addresses to the log | Fixed |
| LEG-1 | High | Confirmed | STOP covered one parcel, not the person | Fixed |
| LEG-2 | High | Confirmed | Some ways of saying STOP were missed, and one complaint was taken for STOP | Fixed |
| AI-1 | High | Confirmed | Quality falls sharply when Gemini does not answer | **Open: needs a paid key** |
| PERF-1 | High | Confirmed | The database is in Tokyo, the server in Mumbai: 132 ms per round trip | Reduced to about 31. **Open: region** |
| PRI-3 | Medium | Confirmed | Pincodes were logged when the pincode service failed | Fixed |
| AI-2 | Medium | Confirmed | One unusable Gemini answer benched the model for 30 seconds; waits did not grow | Fixed |
| AI-3 | Medium | Confirmed | Hindi "main" (I) was read as "Main Road" | Fixed |
| TMS-1 | Medium | Confirmed | Success was reported from the TMS answer without reading the shipment back | Fixed |
| REL-1 | Medium | Confirmed | One customer without a name stopped reminders for everyone in the batch | Fixed |
| REL-2 | Medium | Confirmed | One malformed event stopped the whole NDR feed | Fixed |
| OPS-1 | Medium | Confirmed | Two operators could both believe they had taken over | Fixed |
| SEC-1 | Medium | Confirmed | No limit on requests to the public API | Ready, not deployed |
| SEC-2 | Medium | Confirmed | No content security policy | Ready, not deployed |
| SEC-3 | Medium | Confirmed | One shared operator token; names are not verified | **Open: accepted for the pilot** |
| MON-1 | Medium | Confirmed | Monitoring saw only whether the worker's container was running | Ready, not deployed |
| UI-1 | Medium | Confirmed | Not usable enough on phones; no sign-in page, confirmations or notices | Ready, not deployed |
| TEST-1 | Medium | Confirmed | No frontend tests at all | Fixed |
| REL-3 | Low | Risk | Two evaluation starts for the same AWB at the same moment could fail | Fixed |
| SEC-4 | Low | Confirmed | Chat links appear in the API's access log | Ready, not deployed |
| UI-2 | Low | Confirmed | The brand filter was a fixed list in the code | Ready, not deployed |
| DATA-1 | Low | Risk | AWBs of different sandbox accounts share a short prefix and could collide | Accepted |
| DATA-2 | Low | Confirmed | A restart ends evaluation conversations in progress | Accepted |
| SCALE-1 | Low | Risk | Analytics loads every case of the period | Accepted |

"Fixed" means fixed and tested in the code of the `final-polish` branch. **Nothing in this table is live in production yet.** No critical issue was found.

## Details

### PRI-1: Unusual addresses and names reached Gemini

- **Where:** `agent/nlu/redact.py`
- **Cause:** The filter looked for address words. "B-404 Prestige Towers Whitefield" has none it knew.
- **Impact:** A customer's address could be stored by a third party, which legal forbids.
- **Fix:** Send only words from a fixed vocabulary and mask everything else.
- **Checked by:** `test_privacy.py`, including all 2,000 official addresses.

### PRI-2: Database errors could write phone numbers and addresses to the log

- **Where:** `core/database.py`
- **Cause:** SQLAlchemy adds the bound values to its error text.
- **Impact:** Personal data in server logs.
- **Fix:** `hide_parameters=True`.
- **Checked by:** `test_database_errors_hide_bound_values`.

### LEG-1: STOP covered one parcel, not the person

- **Where:** `services/outreach.py`
- **Cause:** Opt-out was checked per shipment.
- **Impact:** A customer who said STOP would be messaged about their next parcel. The sample data has no repeated phone number, so it has not happened.
- **Fix:** Check the phone number before every first message, reminder and call.
- **Checked by:** `test_stop_covers_other_parcels_of_the_same_person`.

### LEG-2: Some ways of saying STOP were missed, and one complaint was taken for STOP

- **Where:** `agent/nlu/words.py`
- **Cause:** Too few phrases; "message nahi mila" matched by accident.
- **Impact:** Unwanted messages, or a customer cut off by mistake.
- **Fix:** Wider phrases in four languages, with counter-examples.
- **Checked by:** `test_every_way_of_saying_stop_…`, `test_talking_about_messages_is_not_stop`.

### AI-1: Quality falls sharply when Gemini does not answer

- **Where:** Gemini key
- **Cause:** The free key is throttled.
- **Impact:** On new phrasings 67% right instead of 97%.
- **Fix:** Use a paid key. Rules were improved as well.
- **Checked by:** `evaluation/independent/report.md`.

### PERF-1: The database is in Tokyo, the server in Mumbai: 132 ms per round trip

- **Where:** Supabase project region
- **Cause:** Region chosen when the project was created.
- **Impact:** A "yes" needed about 47 round trips, 6 seconds of waiting.
- **Fix:** Fewer trips in code. Moving the database is the real fix.
- **Checked by:** Counted on the isolated stack.

### PRI-3: Pincodes were logged when the pincode service failed

- **Where:** `integrations/tms/client.py`
- **Cause:** The log line contained the full request path.
- **Impact:** Part of an address in the log. None was found in the current production log.
- **Fix:** Log the route without the value; do not log TMS error text.
- **Checked by:** `test_pincodes_are_not_logged`.

### AI-2: One unusable Gemini answer benched the model for 30 seconds; waits did not grow

- **Where:** `agent/llm/router.py`
- **Cause:** Every error was treated the same.
- **Impact:** More messages read by rules than necessary.
- **Fix:** Growing waits, respect the delay Gemini names, one time budget per message, recover JSON from code fences.
- **Checked by:** `test_llm_router.py`.

### AI-3: Hindi "main" (I) was read as "Main Road"

- **Where:** `agent/nlu/address.py`
- **Cause:** "main" was in the list of address words.
- **Impact:** A time request was treated as an address.
- **Fix:** "main" counts only next to a number or "road".
- **Checked by:** `test_dates_from_the_independent_evaluation`.

### TMS-1: Success was reported from the TMS answer without reading the shipment back

- **Where:** `services/writeback.py`
- **Cause:** The matching answer was trusted.
- **Impact:** If the TMS answered well but did not keep the change, the customer would be told something false.
- **Fix:** Always read back. If that fails, the case goes to the desk.
- **Checked by:** `test_success_needs_a_read_back_…`.

### REL-1: One customer without a name stopped reminders for everyone in the batch

- **Where:** `services/outreach.py`
- **Cause:** `"".split()[0]` raised an error and rolled back the batch, again and again.
- **Impact:** No reminders and no escalations.
- **Fix:** Safe name handling; missing conversations are skipped.
- **Checked by:** `test_a_customer_without_a_name_…`.

### REL-2: One malformed event stopped the whole NDR feed

- **Where:** `services/ingestion.py`
- **Cause:** A missing field raised an error for the page on every poll.
- **Impact:** No new cases.
- **Fix:** Skip and log the event.
- **Checked by:** `test_one_malformed_event_…`.

### OPS-1: Two operators could both believe they had taken over

- **Where:** `services/desk.py`
- **Cause:** A second takeover was silently accepted.
- **Impact:** Two people answer one customer.
- **Fix:** Refuse with the owner's name; only the owner can write.
- **Checked by:** `test_only_one_operator_owns_a_conversation`.

### SEC-1: No limit on requests to the public API

- **Where:** `infra/nginx/ndr-rescue.conf`
- **Cause:** Never added.
- **Impact:** A flood could use up the Gemini and TMS budgets.
- **Fix:** 30 requests a second per address, with room for bursts.
- **Checked by:** `nginx -t` on the server; not yet applied.

### SEC-2: No content security policy

- **Where:** `frontend/next.config.ts`
- **Cause:** Never added.
- **Impact:** Less protection if a script were ever injected.
- **Fix:** Strict policy: own scripts, own API, no framing.
- **Checked by:** Browser tests run with it.

### SEC-3: One shared operator token; names are not verified

- **Where:** Design
- **Cause:** Accepted for the pilot.
- **Impact:** The audit trail depends on honesty.
- **Fix:** Individual accounts before a real rollout.
- **Checked by:** None.

### MON-1: Monitoring saw only whether the worker's container was running

- **Where:** `infra/monitoring/check.sh`
- **Cause:** No check of its work.
- **Impact:** A stuck worker would go unnoticed.
- **Fix:** Check that a poll finished in the last 15 minutes.
- **Checked by:** Script syntax only; not yet run on the server.

### UI-1: Not usable enough on phones; no sign-in page, confirmations or notices

- **Where:** `frontend/src`
- **Cause:** The first version covered function only.
- **Impact:** Slow and error-prone work.
- **Fix:** Redesign, see `UI_UX_IMPROVEMENTS.md`.
- **Checked by:** 31 browser tests.

### TEST-1: No frontend tests at all

- **Where:** `frontend/tests`
- **Cause:** Never written.
- **Impact:** Regressions reach users.
- **Fix:** 21 unit tests and 31 browser tests.
- **Checked by:** `npm test`, `npm run test:e2e`.

### REL-3: Two evaluation starts for the same AWB at the same moment could fail

- **Where:** `services/evaluation.py`
- **Cause:** A unique index rejects the second insert.
- **Impact:** HTTP 500 for an evaluator.
- **Fix:** Retry once.
- **Checked by:** `test_a_lost_race_to_start_…`.

### SEC-4: Chat links appear in the API's access log

- **Where:** `backend/Dockerfile`
- **Cause:** Default logging.
- **Impact:** Anyone with server access could open a chat.
- **Fix:** Switch that log off. nginx still keeps one, readable by administrators only.
- **Checked by:** Reading the configuration.

### UI-2: The brand filter was a fixed list in the code

- **Where:** `cases-table.tsx`
- **Cause:** Written by hand.
- **Impact:** New brands could not be filtered.
- **Fix:** Load the list from the API.
- **Checked by:** Browser test of the filters.

### DATA-1: AWBs of different sandbox accounts share a short prefix and could collide

- **Where:** `services/evaluation.py`
- **Cause:** The sandbox builds AWBs from four characters.
- **Impact:** An evaluation run could reopen a pilot case. Chance per account: about 1 in 65,000 for each prefix in use.
- **Fix:** None for the pilot.
- **Checked by:** Not reproduced.

### DATA-2: A restart ends evaluation conversations in progress

- **Where:** `services/evaluation.py`
- **Cause:** The evaluator's TMS key is kept in memory on purpose.
- **Impact:** The evaluator gets HTTP 404.
- **Fix:** Do not restart during grading.
- **Checked by:** `docs/VERCEL_EC2_OPERATIONS.md`.

### SCALE-1: Analytics loads every case of the period

- **Where:** `services/metrics.py`
- **Cause:** Medians are calculated in Python.
- **Impact:** Fine for 2,000 cases, slow for hundreds of thousands.
- **Fix:** Calculate in SQL when volume grows.
- **Checked by:** 0.57 s measured for 2,000 cases.

## Checked and found sound

- **SQL injection:** every query uses bound parameters.
- **Server-side request forgery:** the TMS address is fixed in configuration, and the AWB accepted by the evaluation endpoint is restricted to letters, digits, `_` and `-`.
- **Cross-site request forgery:** no cookies are used, so another site cannot act as the operator.
- **Cross-customer access:** a chat link opens one conversation through a random id. No customer endpoint accepts an AWB or phone number.
- **Idempotency:** the key and payload are committed before a write is sent, and a retry always reuses them.
- **Evaluation contract:** paths, fields and shapes match the brief exactly.
- **Secrets:** none in tracked files, Git history, Docker images or the browser bundle.
- **Restart behaviour:** a killed worker and a rebooted server both recovered without duplicates.
- **Migrations:** the database is at the latest revision, and the last two migrations only add to the schema.
