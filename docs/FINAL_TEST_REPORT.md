# Final test report

**Date:** 25 December 2026. **Code:** branch `final-polish`. Everything here ran on the project PC, on isolated data. The server and the live database were not used for tests.

## Results

| Suite | Before | After |
|---|---|---|
| Backend tests | 610 passed | **675 passed** |
| Frontend unit and component tests | None | **21 passed** |
| Browser tests, real user journeys | None | **31 passed** |
| Official sample conversations, rules only (in-sample) | 300 of 300 | 300 of 300 |
| Second independent holdout, with Gemini | Not measured | **29 of 30** |
| Second independent holdout, rules only | Not measured | **20 of 30** |
| Type check, lint | Clean | Clean |
| Known vulnerable packages | 0 | 0 |

The holdout figures are from its first and only run on frozen rules. See the [evaluation report](../evaluation/independent/report.md).

## What the browser tests do

- **Operator:** wrong and expired token, sign-out, figures against the API, search, filters, paging, side panel, takeover with a second operator, notes, handing back, analytics periods, brand settings and their effect, API failure and recovery.
- **Customer:** booking only after Yes, No changes nothing, address in pieces after a bad pincode, payment link, Hindi and Tamil pages, STOP, lost connection, wrong link.
- **Simulated call:** booking by voice with a stand-in for the browser's speech features, blocked microphone, no address by voice.
- **Layout:** seven widths, accessibility, phone navigation, touch size, keyboard use.

Each test also fails on any unexpected page error, console error or server error.

## Failure tests for the TMS

Lost answers, timeouts, HTTP 500 and 429, a good answer that was not kept, failing read-back, repeated and changed requests, opt-out during a chat, and a killed worker. In every case there was one booking or an honest "not confirmed".

## Speed

| Measure | Before | After |
|---|---|---|
| Database round trips, customer gives a slot | about 26 | about 17 |
| Database round trips, customer says yes | about 47 | about 31 |
| Analytics query, from the project PC | 1.88 s through the live API | 0.57 s directly on the database |
| Case list, from the project PC | 0.97 s through the live API | 0.41 s directly on the database |
| All JavaScript and CSS, compressed | 254 KB | 281 KB |

The before and after query times were measured on different paths, so they show the direction, not the exact gain. Measure again after deployment.

On a simulated mid-range phone (4x slower processor, 9 Mbit/s):

| Page | Main content before | Main content after | Data before | Data after |
|---|---|---|---|---|
| Overview | 1.82 s | 2.00 s | 294 KB | 326 KB |
| Cases | 2.44 s | 1.79 s | 310 KB | 317 KB |
| Conversation | 2.03 s | 1.79 s | 301 KB | 285 KB |
| Customer chat | 1.48 s | 1.58 s | 229 KB | 259 KB |

## Not tested

- The new code on the live server, and the new write queries on the real PostgreSQL. Their read parts ran there in a read-only transaction.
- A real microphone, real speakers and real phones.
- Safari and Firefox. The browser tests use Chrome.
- Many customers at once.
- The Hindi and Tamil wording by native speakers.

## Run it yourself

```bash
cd backend && uv run pytest
cd frontend && npm test
cd frontend && npm run build:e2e && npm run test:e2e
```
