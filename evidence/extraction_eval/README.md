# Language-model extraction evaluation

Measures the one part of the system that the 229 automated tests cannot: how well the real model (Gemini `gemini-3.5-flash-lite`) turns a chat message into an intent and record fields. The rule engine, the backend and the chat page are not involved. Every number below comes from the raw logs in this folder; nothing was typed in by hand.

## What was measured

34 messages written by the team (`tests/fixtures/extraction_cases.json`), each with the expected intent and the complete set of fields the user actually stated. They cover complete records, a UTM record, messy phrasing, relative times, one-field answers, check-only requests, lookups, "why was it flagged", reviewer decisions, out-of-scope requests, a prompt-injection attempt, and messages where the model must not invent a value. The clock given to the model is fixed at 2026-12-05 12:00, so "today" and "yesterday" have one right answer. Each message is sent 3 times.

Scoring follows what the pipeline would really do with the answer: text is compared ignoring case; numbers and times are compared by value; but a changed point ID (`P91` for `P-91`) is an error, because submitting a record does not repair it. The scoring has its own tests (`tests/test_extraction_eval.py`).

## The six runs

| Run (file prefix) | What it is | Use it as |
|---|---|---|
| `offline-baseline` | The offline regex extractor used by the tests, 1 repeat | the baseline Gemini is compared with |
| `gemini-3x` | First Gemini run, 0.5 s between calls. **25 of 102 calls failed with HTTP 429 (rate limit)** | a record of what a rate limit does; not a measure of the model |
| `gemini-3x-paced` | Gemini with the original prompt, 5 s between calls, no failures | **before** the prompt fix |
| `gemini-3x-after-prompt-fix` | The same run after two lines were added to the prompt | **after** the prompt fix |
| `lab-offline` | The offline extractor again, run on BITS Prayogshala (Linux, Python 3.13.9) | the same numbers as `offline-baseline`: the offline extractor is deterministic |
| `lab-gemini-3x` | Gemini with the final prompt, 5 s between calls, run on BITS Prayogshala (Linux, Python 3.13.9) | the **after** result on the lab machine |

Each run has a `.jsonl` file (one line per call: the message, the answer, the score, the latency; the first line holds the settings, the commit and the library versions) and a `_summary.md` file. The two `lab-` runs were made on the BITS Prayogshala machine; their first line records Linux and Python 3.13.9. The raw log of `gemini-3x` does not name the HTTP code, because that was added to the harness afterwards; the 429 was printed by the client at the time.

## Results

| Metric | Offline regex extractor | Gemini, original prompt | Gemini, after the prompt fix | Gemini, same prompt, BITS Prayogshala |
|---|---|---|---|---|
| Calls | 34 | 102 | 102 | 102 |
| Calls with no usable answer | 0.0% (0/34) | 0.0% (0/102) | 1.0% (1/102) | 0.0% (0/102) |
| Intent correct | 85.3% (29/34) | 100.0% (102/102) | 99.0% (101/102) | 100.0% (102/102) |
| Whole extraction exactly right | 67.6% (23/34) | 92.2% (94/102) | 99.0% (101/102) | 100.0% (102/102) |
| Exactly right, among calls that got an answer | 67.6% (23/34) | 92.2% (94/102) | 100.0% (101/101) | 100.0% (102/102) |
| Wrong values | 1 | 3 | 0 | 0 |
| Unsupported (invented) fields | 0 | 4 | 0 | 0 |
| Stated values missed (failed calls count here) | 17 | 0 | 10 | 0 |
| Identical answer on every repeat | n/a (1 repeat) | 79.4% (27/34) | 82.4% (28/34) | 91.2% (31/34) |
| Latency median / p95 | n/a | 0.98 s / 1.56 s | 1.12 s / 7.94 s | 3.59 s / 13.84 s |

## What the evaluation found

1. **A wrong ID that the rules accept.** For "p 95 boundary, ..." Gemini returned `point_id: "95"` on all 3 repeats. The rule engine then returns `ACCEPTED` with no errors, exactly as for `P-95`, so the record would be saved under the wrong ID. This is the known gap "IDs are not format-checked" (main `README.md`), now shown with a real model answer.
2. **An invented field.** For "13.0462 N 77.5961 E" it added `coord_system: WGS84` on all 3 repeats, and once for "latitude 13.045 and longitude 77.596" with no letters at all. The prompt says never to guess.
3. **A reference without its prefix.** For "pull up p 17" it returned the lookup reference `17` once in 3 repeats. The lookup search is fuzzy, so this is the mildest of the three.
4. **Not fully repeatable at temperature 0.** The answers were identical on every repeat for 79.4% of cases before the fix, 82.4% after, and 91.2% on the BITS Prayogshala run. Most differences were an optional point reference that was present on one repeat and absent on another for a record, which the system ignores. The ones that mattered were `coord_system` (item 2) and `17` versus `p 17` (item 3).
5. **Quota and outages happen.** One quota burst (HTTP 429, 25 calls) and one 503 (1 call) failed after 3 attempts. The bot answers `FAILED` and saves nothing in that case; that behaviour is covered by the dialogue tests.

## What was changed

Two lines in the prompt of `src/dialogue/extractor.py`: the format of a point ID (`P-91`, and "p 95" or "P95" must be written `P-95`), and that `coord_system` is set only when the user names it. A deterministic ID-format rule in the rule engine would be a stronger defence than a prompt, because it does not depend on the model. It is left for Phase II, because it adds a thirteenth rule to the engine and its tests.

## Limits of this evidence

- **The same 34 messages found the problems and then confirmed the fix**, so the "after" figures are optimistic. They show that the specific defects are gone, not what a new set of messages would score. A fair estimate needs messages written after the fix.
- Small sample, one model, one afternoon, messages written by the team (not by surveyors).
- Latency is the whole call as the chat sees it, including the client's internal retries, which are not logged. The "after" run had several slow calls (7 to 10 s), which is why its 95th percentile is higher than the "before" run's; the cause (service slowness or retries) cannot be told apart from this log. Token use is not measured, because the client does not expose it.
- The laptop runs used a local commit, `205442c` (recorded in their first line), plus the then-uncommitted evaluation files. That commit was never pushed, so it is not in the repository's history; the evaluation code first appears in the repository in commit `418ecc5`. The last laptop run also included the prompt change. The two `lab-` runs used commits `418ecc5` (offline) and `b125858` (Gemini), as recorded in their first line.

## Reproduce

Needs `GEMINI_API_KEY` in `.env` and about 16 minutes per run (the pause between calls keeps it under the provider's rate limit, which the 0.5 s run exceeded; do not lower it).

```bash
python -m src.evaluation.extraction_eval --provider fake                                   # offline, a second
python -m src.evaluation.extraction_eval --provider gemini --repeats 3 --pace 5 --run-id my-run
python -m pytest -q tests/test_extraction_eval.py                                          # the scoring itself
```

Results are written to `evidence/extraction_eval/<run-id>.jsonl` and `<run-id>_summary.md`.
