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

@@TABLE@@

## Details

@@DETAILS@@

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
