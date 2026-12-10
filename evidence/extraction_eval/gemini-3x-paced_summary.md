# Extraction evaluation: gemini-3x-paced

Measures the extractor only: chat text in, intent and fields out. It does not run the rules or the backend.

## Settings

| Item | Value |
|---|---|
| provider | gemini |
| repeats | 3 |
| cases | 34 |
| clock_given_to_model | 2026-12-05T12:00:00 |
| started_utc | 2026-12-10T12:47:54+00:00 |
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
| Calls that failed (no usable answer) | 0.0% (0/102) |
| Intent correct | 100.0% (102/102) |
| Whole extraction exactly right | 92.2% (94/102) |
| Field recall (stated values found with the right value) | 99.1% (324/327) |
| Field precision (returned values that are right) | 97.9% (324/331) |
| Wrong values | 3 |
| Stated values missed | 0 |
| Unsupported fields (returned but not stated) | 4 |
| Identical answer on every repeat | 79.4% (27/34) of cases |
| Latency per call (median / p95 / max) | 0.98 s / 1.56 s / 8.03 s |

## By category

| Category | Calls | Exactly right | Intent correct |
|---|---|---|---|
| check_only | 9 | 100.0% (9/9) | 100.0% (9/9) |
| complete_record | 6 | 100.0% (6/6) | 100.0% (6/6) |
| lookup | 9 | 88.9% (8/9) | 100.0% (9/9) |
| messy_phrasing | 3 | 0.0% (0/3) | 100.0% (3/3) |
| no_invention | 9 | 55.6% (5/9) | 100.0% (9/9) |
| out_of_scope | 12 | 100.0% (12/12) | 100.0% (12/12) |
| relative_time | 9 | 100.0% (9/9) | 100.0% (9/9) |
| review | 15 | 100.0% (15/15) | 100.0% (15/15) |
| short_answer | 21 | 100.0% (21/21) | 100.0% (21/21) |
| utm_record | 3 | 100.0% (3/3) | 100.0% (3/3) |
| why_flagged | 6 | 100.0% (6/6) | 100.0% (6/6) |

## Every mismatch

- **E04** (messy_phrasing, repeat 1): "p 95 boundary, prj-01, wgs84 lat=13.20 lon=77.596 9:15 today S-03 GNSS-R1"
  - wrong: ['point_id']
  - got: `{"intent": "record", "point_ref": null, "note": null, "fields": {"point_id": "95", "project_id": "prj-01", "point_type": "boundary", "coord_system": "WGS84", "lat": 13.2, "lon": 77.596, "observed_at": "2026-12-05T09:15:00", "surveyor": "S-03", "instrument": "GNSS-R1"}}`
- **E16** (no_invention, repeat 1): "Record a control point at latitude 13.045 and longitude 77.596"
  - unsupported: ['coord_system']
  - got: `{"intent": "record", "point_ref": null, "note": null, "fields": {"point_type": "control", "coord_system": "WGS84", "lat": 13.045, "lon": 77.596}}`
- **E17** (no_invention, repeat 1): "P-63 topo, PRJ-01, 13.0462 N 77.5961 E, elevation 903, 9:40 today, surveyor S-01, GNSS-R1"
  - unsupported: ['coord_system']
  - got: `{"intent": "record", "point_ref": null, "note": null, "fields": {"point_id": "P-63", "project_id": "PRJ-01", "point_type": "topo", "coord_system": "WGS84", "lat": 13.0462, "lon": 77.5961, "elevation": 903.0, "observed_at": "2026-12-05T09:40:00", "surveyor": "S-01", "instrument": "GNSS-R1"}}`
- **E23** (lookup, repeat 1): "Can you pull up p 17 for me?"
  - point reference differs
  - got: `{"intent": "lookup", "point_ref": "17", "note": null, "fields": {}}`

## How to read this

- Latency is the whole call as the chat sees it: network time plus any retries (up to 3 attempts).
- Token use is not measured: the client does not expose it.
- 'Unsupported' counts any field the user did not state. The prompt tells the model never to guess, so inferring `WGS84` from 'N' and 'E' counts against it.
- Text is compared ignoring case; a changed point ID (for example `P91` for `P-91`) is an error; numbers and times are compared by value.
- Cases are in `tests/fixtures/extraction_cases.json`; the raw per-call log is next to this file.
