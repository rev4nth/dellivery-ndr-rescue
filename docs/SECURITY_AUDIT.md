# Security audit

**Date:** 25 December 2026. **Scope:** application code, configuration, Git history, containers and the live server's settings. Active tests ran only on an isolated copy. Production was read, not tested.

## Conclusion

- **No critical weakness and no exposed secret were found.**
- Three privacy and consent problems of high severity were found and fixed in code: PRI-1, PRI-2 and LEG-1 in the [technical audit](FINAL_TECHNICAL_AUDIT.md). LEG-2 widens STOP further.
- **These fixes protect customers only after deployment.** Until then, production still runs the earlier version.
- The repository is safe to publish from a security point of view. See the notes under "Publishing the repository".

## Checks

| Area | Result | Evidence |
|---|---|---|
| Authentication bypass | None found. Every desk endpoint refuses a missing or wrong token | `test_desk_endpoints_need_a_token` |
| Production without a token | Refuses to serve (503) instead of opening up | `api/deps.py` |
| Token comparison | Constant time | `hmac.compare_digest` |
| Authorisation | One shared token, no roles. **Accepted for the pilot** (SEC-3) | Design |
| Access to another customer's shipment | Not possible through the API: a chat link opens one conversation by a random 122-bit id, and no customer endpoint takes an AWB | `api/chat.py` |
| SQL injection | None. All values are bound | Code reading |
| Cross-site scripting | None. Customer text is rendered as text, and only `http(s)` addresses become links | `components.test.tsx` |
| Content security policy | Added (SEC-2) | `next.config.ts`, browser tests |
| Cross-site request forgery | Does not apply: no cookies | Code reading |
| CORS | Only the configured console address, no credentials | `test_cors_allows_only_the_configured_console` |
| Server-side request forgery | None. The TMS address is fixed and the AWB is restricted | `api/evaluation.py` |
| Rate limiting | Missing. Added to nginx (SEC-1) | `infra/nginx/ndr-rescue.conf` |
| Request size | 1 MB at nginx, 2,000 characters per chat message | Configuration |
| Error responses | No stack traces and no internal details | `core/errors.py` |
| Secrets in responses | None | `test_eval_key_and_token_never_come_back` |
| Secrets in the browser bundle | None. The only setting is the public API address | Scan of the live site |
| Personal data in logs | None in 1,013 production log lines. Two ways it could have happened are closed (PRI-2, PRI-3) | `test_privacy.py` |
| Personal data sent to Gemini | Names, phones and addresses are removed. A gap was closed (PRI-1) | `test_privacy.py` |
| STOP | Decided without the model, applied at once, covers all parcels of the phone number, and blocks reminders, calls and desk messages | `test_desk.py`, `test_nlu.py` |
| Prompt injection | The model can only suggest a reading. It cannot confirm, write or promise. No injection in the evaluation caused an action | `evaluation/independent/report.md` |
| Known vulnerable packages | None | `npm audit`, `pip-audit` |
| Server | SSH by key only, automatic security updates on, containers run without root, API and console ports on loopback only | Read from the server |

## What Gemini receives

- The customer's current message and up to six recent turns, after masking.
- Brand, item, amount due, failure reason and what the agent is waiting for.

In English, Hinglish and romanised Tamil, any word outside a fixed list of everyday words is replaced by `[X]`. So the model never sees an unfamiliar word, even a harmless one.

**Remaining risk.** Hindi and Tamil script cannot be checked against a word list as strictly, because words change form. Addresses, numbers and place words are masked by patterns there, so an unusual place name could still pass. Customers can also describe themselves in ordinary words.

## Accepted for the pilot

| Risk | Before a real rollout |
|---|---|
| One shared operator token, names not verified | Individual accounts with roles and sign-in through Dellivery |
| A chat link works for anyone who has it | Send links only to the customer's own number, and let them expire |
| The free Gemini tier may use submitted text to improve Google's products | A paid key with the matching data terms |
| Browser speech recognition may run online | Offer the voice step only with consent, or use a provider under contract |
| Simple HTTP still answers on `/api/eval/` and `/health` | Remove it once evaluators use HTTPS |
| Customer data has no deletion schedule | Agree a retention period with legal |

## Publishing the repository

| Check | Result |
|---|---|
| Keys, passwords, tokens and private keys in all commits | None |
| Tracked `.env`, PEM, database or backup files | None. `.env.example` has no values |
| Commit authors | Only `rev4nth` |
| Customer data | The official pilot pack in `reference/` contains invented names, phones and addresses supplied by the organisers. Screenshots use the same data, with masked phones |
| Visible to everyone afterwards | The server's address and instance ID, your commit email, and the path of the PEM file on your computer (not the file) |

The last row is not a weakness by itself. The instance ID and file path can be removed from `docs/EC2_DEPLOYMENT.md` if you prefer.
