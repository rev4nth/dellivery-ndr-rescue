# Evaluation scripts

Run these from `backend/`. Reports are written to `evaluation/reports/`, which Git ignores.

## `run_gold.py`

Replays the 300 official conversations through the production engine against an in-memory TMS. It scores the final action, extracted data, language, safety, unnecessary escalations, and the rule of one reminder before the desk.

```bash
uv run python ../evaluation/scripts/run_gold.py
uv run python ../evaluation/scripts/run_gold.py --llm --sample 40
```

The first command uses local rules only. The rules were written with this dataset open, so its score is **in-sample**: it guards against regressions and does not predict accuracy on new customers. The second command measures Gemini alone on redacted text.

## `live_eval.py`

Plays 29 scenarios through the two official hooks, then checks the real TMS sandbox. The phrasings are not from the official dataset. It creates disposable sandbox tenants.

```bash
uv run python ../evaluation/scripts/live_eval.py --api http://localhost:8000
```

The API must be running with `EVAL_HOOKS_ENABLED=true`. The run takes about a minute.

These scenarios were written by the development team, and failures found in earlier runs were fixed. They are a stronger check than the gold replay, but they are not an independent test.

## Results on 25 Dec 2026

| Check | Result |
|---|---|
| Gold replay, rules only | 300 of 300 on action, data, language and safety |
| Live scenarios, first run | 26 of 29 |
| Live scenarios, second run | 27 of 29 |
| Live scenarios, third run, after fixes | 29 of 29, slowest turn 9.7 s |
| Gemini alone | 12 of 12 answered were right on intent and language; 28 of 40 requests got no answer because the key was throttled |

## Manual review

No native speaker has reviewed the Hindi and Tamil wording yet. The customer texts are in `backend/app/agent/conversation/texts.py`.
