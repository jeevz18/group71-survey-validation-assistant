# Module 2 interface: Data and Rule Engine

**Owner:** Jeevitha A (2025AA05523)
**Files:** `src/data/schema.sql`, `src/data/db.py`, `src/data/seed.py`, `src/rules/config.py`, `src/rules/validator.py`

Other modules should call only the functions below. Please don't write raw SQL, so the database design stays inside Module 2.

## 1. Validate a record

```python
from src.rules.validator import validate_record, explain

result = validate_record(record)          # record = dict, see fields below
sentence = explain(result)                # one plain-English sentence
```

**Input record fields**

| Field | Example | Required |
|---|---|---|
| point_id | "P-90" | always |
| project_id | "PRJ-01" | always |
| point_type | "control" / "boundary" / "topo" | always |
| coord_system | "WGS84" / "UTM" | always |
| lat, lon | 13.0452, 77.5964 | WGS84 records |
| easting, northing, utm_zone | 368450.25, 2056120.8, 43 | UTM records |
| elevation | 912.4 (metres) | control and topo points |
| instrument | "GNSS-R1" | control and boundary points |
| observed_at | "2026-12-05T10:32:00" (ISO) | always |
| surveyor | "S-03" | always |

Numbers may arrive as text ("13.0452"); the validator converts them.

**Output**

```python
{
  "point_id": "P-90",
  "status": "ACCEPTED" | "FLAGGED" | "NEEDS_INFO" | "ERROR",
  "errors": [{"rule": "FUTURE_TIMESTAMP", "field": "observed_at",
              "message": "Observation time ... is in the future"}],
  "missing_fields": ["elevation"],
  "record": {...}        # the cleaned record (see below); keep it as conversation state
}
```

`validate_record` **never crashes**. Small spelling differences are cleaned automatically: `p-17` becomes `P-17`, `prj-01` becomes `PRJ-01`, `Control` becomes `control`, `wgs84` or `EPSG:4326` becomes `WGS84`, and `UTM 43N` becomes `UTM`. Times with a timezone (`+05:30`, `Z`) are accepted. Anything that is not a dict is treated as an empty record.

| Status | Meaning | What the bot should do (dialogue manager, Sai Kumar T S) |
|---|---|---|
| ACCEPTED | All checks passed | Offer to save |
| NEEDS_INFO | Only problem is missing fields | Ask for the fields in `missing_fields` |
| FLAGGED | At least one rule failed | Explain the errors, don't save as accepted |
| ERROR | The database could not be read | Tell the user it FAILED; nothing was checked or saved |

**Rules**

| Rule | Meaning |
|---|---|
| MISSING_FIELD | A required field is empty |
| UNKNOWN_POINT_TYPE | Point type not control/boundary/topo |
| UNKNOWN_PROJECT | Project ID doesn't exist |
| DUPLICATE_ID | Point ID already saved as ACCEPTED, PENDING_APPROVAL or ON_HOLD. A point saved as FLAGGED, NEEDS_INFO or REJECTED **can be resubmitted** with corrections. |
| DATABASE_UNAVAILABLE | Only with status ERROR: the database is missing or broken |
| UNSUPPORTED_COORD_SYSTEM | Not WGS84 or UTM |
| COORD_SYSTEM_MISMATCH | Different coordinate system or UTM zone from the project's |
| INVALID_COORDINATES | Not a number, or outside valid range |
| OUTSIDE_SITE | Outside the project's boundary box |
| INVALID_TIMESTAMP | Not a valid ISO timestamp |
| FUTURE_TIMESTAMP | Observation time is in the future |
| OUTSIDE_PROJECT_DATES | Before project start or after project end |
| ELEVATION_RANGE | Elevation outside −100 to 9,000 m |

## 2. Database helpers (`src/data/db.py`)

| Function | Returns | Used for |
|---|---|---|
| `get_project(project_id)` | dict or None | Project details |
| `list_projects()` | list of dicts | "Which projects are there?" |
| `get_point(point_id)` | dict or None | "Show me P-17" |
| `find_points(text, limit=5)` | list of dicts | Clarification: "P17" → P-17 |
| `list_points(project_id=None, status=None)` | list of dicts | "Show flagged points in PRJ-01" |
| `get_validation_log(point_id)` | list of dicts | "Why was P-81 flagged?" |
| `save_point(record, status, errors)` | True / False | Saving. **False = not saved** (duplicate, invalid status or database down); the backend (Dayashri D) must report FAILED. A corrected resubmission of a FLAGGED / NEEDS_INFO / REJECTED point replaces the old row. |
| `update_status(point_id, new_status, note=None)` | True / False | Approve / hold / reject actions (backend, Dayashri D), e.g. `PENDING_APPROVAL` to `ACCEPTED`. Logged in `validation_log` as `STATUS_CHANGE`. |

**Statuses a saved point can have:** `ACCEPTED`, `FLAGGED`, `NEEDS_INFO` (from validation), plus `PENDING_APPROVAL`, `ON_HOLD` and `REJECTED`, which the action layer sets.

**Errors:** the read functions above raise `db.DatabaseUnavailable` if the database is missing or not seeded, so an outage never looks like "no such point". `save_point` and `update_status` never raise. Setting the environment variable `SURVEY_FORCE_DB_FAILURE=1` makes every database call fail; use it for the failure-recovery test.

## 3. Synthetic data

- `python -m src.data.seed` builds `data/survey.db`: 2 projects, 31 clean points, 3 flagged examples (P-81, P-82 flagged; P-83 needs info).
- PRJ-01 = Synthetic Site A (WGS84), PRJ-02 = Synthetic Site B (UTM zone 43). Both run 2026-11-01/11-10 to **2027-06-30**. All names and coordinates are invented.
- `python -m src.data.export_csv` writes all tables and the planted cases as CSV files to `data/source_data/`.
- Both **P-17** and **P-71** exist, for clarification demos.
- **For testing (Spoorthy N Kumar):** `tests/fixtures/test_cases.json` and `tests/fixtures/planted_errors.csv` hold 14 planted cases with expected status and rule. Use the `test_now` value as the current time so results are repeatable.
