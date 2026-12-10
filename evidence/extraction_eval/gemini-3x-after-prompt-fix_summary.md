# Extraction evaluation: gemini-3x-after-prompt-fix

Measures the extractor only: chat text in, intent and fields out. It does not run the rules or the backend.

## Settings

| Item | Value |
|---|---|
| provider | gemini |
| repeats | 3 |
| cases | 34 |
| clock_given_to_model | 2026-12-05T12:00:00 |
| started_utc | 2026-12-10T12:59:47+00:00 |
| python | 3.14.6 |
| platform | macOS-26.7.1-arm64-arm-64bit-Mach-O |
| git_commit | 205442c |
| model | gemini-3.5-flash-lite |
| temperature | 0.0 |
| max_output_tokens | 512 |
| timeout_seconds | 20 |
| attempts_per_call | 3 |

## Results

| Metric | Result |
|---|---|
| Calls | 102 (34 cases x 3 repeats) |
| Calls that failed (no usable answer) | 1.0% (1/102) |
| Intent correct | 99.0% (101/102) |
| Whole extraction exactly right | 99.0% (101/102) |
| Field recall (stated values found with the right value) | 96.9% (317/327) |
| Field precision (returned values that are right) | 100.0% (317/317) |
| Wrong values | 0 |
| Stated values missed | 10 |
| Unsupported fields (returned but not stated) | 0 |
| Identical answer on every repeat | 82.4% (28/34) of cases |
| Latency per call (median / p95 / max) | 1.12 s / 7.94 s / 10.36 s |

## By category

| Category | Calls | Exactly right | Intent correct |
|---|---|---|---|
| check_only | 9 | 100.0% (9/9) | 100.0% (9/9) |
| complete_record | 6 | 100.0% (6/6) | 100.0% (6/6) |
| lookup | 9 | 100.0% (9/9) | 100.0% (9/9) |
| messy_phrasing | 3 | 100.0% (3/3) | 100.0% (3/3) |
| no_invention | 9 | 100.0% (9/9) | 100.0% (9/9) |
| out_of_scope | 12 | 100.0% (12/12) | 100.0% (12/12) |
| relative_time | 9 | 88.9% (8/9) | 88.9% (8/9) |
| review | 15 | 100.0% (15/15) | 100.0% (15/15) |
| short_answer | 21 | 100.0% (21/21) | 100.0% (21/21) |
| utm_record | 3 | 100.0% (3/3) | 100.0% (3/3) |
| why_flagged | 6 | 100.0% (6/6) | 100.0% (6/6) |

## Every mismatch

- **E07** (relative_time, repeat 1): "I surveyed topo point P-62 for PRJ-01 at 8:30 this morning. WGS84, lat 13.046, lon 77.597, elevation 899.5, surveyor S-02, instrument GNSS-R2."
  - intent expected `record`, got `None`; missed: ['point_id', 'project_id', 'point_type', 'coord_system', 'lat', 'lon', 'elevation', 'observed_at', 'surveyor', 'instrument']
  - error: LLM call failed: HTTPError (HTTP 503)

## How to read this

- Latency is the whole call as the chat sees it: network time plus any retries (up to 3 attempts).
- Token use is not measured: the client does not expose it.
- 'Unsupported' counts any field the user did not state. The prompt tells the model never to guess, so inferring `WGS84` from 'N' and 'E' counts against it.
- Text is compared ignoring case; a changed point ID (for example `P91` for `P-91`) is an error; numbers and times are compared by value.
- Cases are in `tests/fixtures/extraction_cases.json`; the raw per-call log is next to this file.
