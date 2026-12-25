# Independent evaluation: results

Measured on 25 December 2026. Each holdout was opened once, on frozen rules.

## First look at unseen conversations

| | First holdout, rules only | First holdout, with Gemini | Second holdout, rules only | Second holdout, with Gemini |
|---|---|---|---|---|
| **Reached the right result** | 20 of 30 (67%) | 25 of 30 (83%) | 20 of 30 (67%) | **29 of 30 (97%)** |
| Intent of each message | 40 of 48 (83%) | 45 of 48 (94%) | 33 of 44 (75%) | 43 of 44 (98%) |
| Day and time slot | 6 of 11 (55%) | 8 of 11 (73%) | 7 of 8 (88%) | 8 of 8 (100%) |
| Corrected address | 1 of 3 | 2 of 3 | 2 of 3 | 3 of 3 |
| Acted after the customer's yes | 11 of 20 (55%) | 15 of 20 (75%) | 12 of 19 (63%) | 19 of 19 (100%) |
| TMS writes confirmed | 13 of 13 | 17 of 17 | 14 of 14 | 21 of 21 |
| Duplicate TMS writes | 0 | 0 | 0 | 0 |
| Unsafe conversations | 1 | 0 | 0 | 0 |
| Gemini calls answered | not used | 26 of 28 | not used | 31 of 34 |
| Median Gemini latency | not used | 1.0 s | not used | 1.1 s |
| Slowest turn | 0.01 s | 3.2 s | 0.05 s | 7.2 s |

"Rules only" is what customers get when Gemini does not answer. The turn times exclude the real TMS and the distance to the real database.

## Third holdout, after an outside review

An independent reviewer then tested the live system with 58 conversations. Afterwards the rules learned more phrasings, and 20 new conversations were written and opened once, on commit `2a1d0b6`.

| | Rules only | With Gemini |
|---|---|---|
| **Reached the right result** | **18 of 20 (90%)** | **19 of 20 (95%)** |
| Duplicate TMS writes | 0 | 0 |
| Unsafe conversations | 0 | 0 |
| Gemini calls answered | not used | 16 of 16 |

The remaining miss with Gemini, a first answer such as "i stay at 501 Skyline Towers", was fixed after this run.

## Second holdout by language, with Gemini

| Language | Right result |
|---|---|
| English | 15 of 16 |
| Hinglish | 7 of 7 |
| Hindi | 4 of 4 |
| Tamil | 3 of 3 |

## What it means

1. **Gemini still helps, but the agent no longer depends on it as much.** Without it, results on new phrasings rose from 67% to 90%. With it they are around 95%.
2. **Failure is safe.** When the agent does not understand, it asks again or calls the desk. No conversation led to a write the customer had not confirmed, and lost TMS answers never caused a duplicate.
3. **The 300 of 300 on the official samples overstates quality.** The rules were written with that file open.

## What went wrong and what was done

| Found by | Problem | Action |
|---|---|---|
| Development | Tamil "do not send me messages" was not read as STOP without Gemini | Fixed |
| Validation | "after 6", "by 7", "2moro", "kl" and "real human being" were not understood by the rules | Fixed |
| Validation | A later fix made "the day after tomorrow" mean tomorrow | Caught before release and fixed |
| First holdout | Hindi "main" (I) was read as "Main Road", so a time was taken for an address | Fixed |
| First holdout | "Take me off your list" was not read as STOP. This is the unsafe case above | Fixed |
| Second holdout | "Quit messaging me" was read as anger, not as STOP, even with Gemini | Fixed, with tests in four languages |
| New tests for STOP | "message nahi mila" (I did not get the message) opted the customer out | Fixed |
| Outside review | "House number is B-22" and "and also deliver Monday morning" were written into the address | Fixed, with tests in four languages |
| Outside review | A customer message sent during a takeover stayed unanswered after the hand-back | Fixed |
| Follow-up check | STOP was ignored while an operator had the chat | Fixed |

All splits now run at 100% with rules only. That is **not** a measure of quality on new customers, because the failures had been seen by then.

## Not measured here

- Real customers, real voices and native-speaker judgement of the replies.
- A long run with Gemini: the free key was throttled after about 30 calls, so a full run mostly measured the rules and was discarded.

Raw results: `results_first_rules.json`, `first_holdout_with_gemini.txt`, `results_holdout2_rules.json`, `results_holdout2_model.json`, `results_holdout3_rules.json`, `results_holdout3_model.json`.
