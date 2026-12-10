# Module 2 design: data and rule engine

**Project:** Group 71, Geospatial Land-Survey Field-Record Validation Assistant
**Course:** Conversational AI (S1-26_AIMLCZG521), Assignment 1, Phase I
**Module owner:** Jeevitha A (2025AA05523)  
**Team coordinator:** Sai Kumar T S (2025AA05572)
**Related documents:** `docs/interfaces.md` (function reference with examples), `docs/HANDOVER_M2.md` (what other members do)

---

## 1. Coverage of the D2 requirement

The brief's D2 (architecture and design) asks for diagrams, data flows, technology justification, dialogue-state design, the processing stages, module interface descriptions and a technology decision table. Table 1 shows which parts this Module 2 document covers and which are covered by other members' sections of the report.

| D2 item in the brief | Covered in this document | Covered elsewhere |
|---|---|---|
| High-level architecture diagram | Figure 1 shows Module 2's place in the system | Full system diagram: Dayashri D (backend) |
| Component diagram | Figure 1, Table 2 | — |
| User-to-response pipeline | Figure 1 (Module 2's part) | Full pipeline: Dayashri D (backend) |
| Data flows | Figures 1 and 3 | — |
| Model/framework selection and justification | Table 5 (SQLite, rule engine, pytest) | LLM choice: Sai Kumar T S (dialogue) |
| Dialogue state/context design | Module 2 returns `missing_fields` and the cleaned `record` that the dialogue keeps as state (sections 6 and 7) | Dialogue state design: Sai Kumar T S (dialogue) |
| Input preprocessing | Section 6 (`normalise_record`) | Text understanding: Sai Kumar T S (dialogue) |
| Retrieval/model/intent handling | — (not part of Module 2) | Sai Kumar T S (dialogue) |
| Application logic | Sections 6 and 7 (12 rules, status lifecycle) | Action labels: Dayashri D (backend) |
| State persistence | Section 5, Figure 2 (SQLite data model) | — |
| Response generation | `explain()` gives the rule result as one sentence (Table 3) | Final reply: Sai Kumar T S (dialogue) |
| Module interface descriptions | Section 4, Table 3 | — |
| Technology decision table | Table 5 | Combined table: Dayashri D (backend) |

*Table 1: D2 requirements and where each is covered.*

## 2. Purpose and responsibilities

Module 2 decides whether a survey field record is acceptable, and stores the data. It:

1. holds the **survey data** in SQLite: projects, required fields per point type, saved points and the validation log;
2. generates **reproducible synthetic data** and planted test cases;
3. applies **12 deterministic validation rules** to a record and returns ACCEPTED, NEEDS_INFO, FLAGGED or ERROR, with reasons;
4. offers **interface functions** for the other modules: validate, explain, save, change status, find, list.

Module 2 does **not** interpret language (Module 1), expose HTTP endpoints or label actions (Module 3), or show a user interface (Module 4).

**Key principle:** the LLM only turns language into a record. Module 2's Python rules make every validity decision, so the system cannot hallucinate an approval, and every decision is explainable and repeatable.

## 3. Position in the system and components

```
 ┌──────────────┐   text   ┌───────────────────┐  record   ┌────────────────────┐
 │  Module 4    │ ───────> │   Module 1        │ ────────> │   Module 3         │
 │  Streamlit UI│ <─────── │   Dialogue (LLM)  │ <──────── │   FastAPI backend  │
 └──────────────┘  reply   └───────────────────┘  result   └─────────┬──────────┘
                                                              Python │ calls
                                                                     v
                                         ┌─────────────────────────────────────────┐
                                         │ Module 2: data and rule engine          │
                                         │  validator.py  (12 rules, explain)      │
                                         │  db.py         (read / save / status)   │
                                         │  config.py     (thresholds)             │
                                         │  seed.py, export_csv.py (synthetic)     │
                                         └──────────────────┬──────────────────────┘
                                                            │ sqlite3
                                                            v
                                                 ┌──────────────────────┐
                                                 │ data/survey.db       │
                                                 │ (SQLite, generated)  │
                                                 └──────────────────────┘
```

*Figure 1: Module 2's position in the system. The user's text goes through the UI (Module 4) to the dialogue manager (Module 1), which extracts a record. The backend (Module 3) passes the record to Module 2, which checks it against the rules and reads or writes the SQLite database. The result returns along the same path as the bot's reply.*

Module 2 is a Python library that the backend calls in the same process. It has no server of its own and needs no network or API key.

| File | Responsibility | Main functions |
|---|---|---|
| `src/data/schema.sql` | table definitions and constraints | — |
| `src/data/db.py` | the only code that touches the database; safe connections; read and write functions | `get_project`, `list_projects`, `get_required_fields`, `get_point`, `find_points`, `list_points`, `get_validation_log`, `save_point`, `update_status`, `open_db`, `DatabaseUnavailable` |
| `src/rules/config.py` | every threshold, list of valid values, and status name | `ELEVATION_RANGE_M`, `COORD_FIELDS`, `BLOCKING_STATUSES`, … |
| `src/rules/validator.py` | input cleaning, the 12 rules, combining results | `validate_record`, `normalise_record`, `explain`, `check_*` |
| `src/data/seed.py` | synthetic database and planted test cases (fixed seed 42) | `build_database` |
| `src/data/export_csv.py` | CSV export of the data for the report and submission | `export` |
| `src/rules/demo.py` | command-line demo of the planted cases (video) | `main` |
| `tests/test_m2_rules.py` | 31 unit tests | — |

*Table 2: Module 2 components (source files) and their responsibilities.*

## 4. Module interface

Other modules call Module 2 only through the functions in Table 3; they never write SQL. Every function also accepts an optional `db_path` argument, which the tests use for a temporary database. Full examples are in `docs/interfaces.md`.

| Function | Input | Output | On failure |
|---|---|---|---|
| `validate_record` | `record` (dict, fields below); optional `now` for tests | `{point_id, status, errors, missing_fields, record}`; status is ACCEPTED, NEEDS_INFO, FLAGGED or ERROR | never raises; status ERROR if the database is unavailable |
| `explain` | `result` from `validate_record` | one plain-English sentence | — |
| `normalise_record` | `record` (any value) | cleaned record dict (case, spacing, coordinate-system aliases) | non-dict input becomes `{}` |
| `save_point` | `record`, `status`, optional `errors` | `True` if really saved, `False` if not | never raises |
| `update_status` | `point_id`, `new_status`, optional `note` | `True` / `False`; change logged as STATUS_CHANGE | never raises |
| `get_project` | `project_id` | project dict or `None` | raises error* |
| `list_projects` | — | list of project dicts | raises error* |
| `get_required_fields` | `point_type` | list of extra required fields | raises error* |
| `get_point` | `point_id` | saved point dict or `None` | raises error* |
| `find_points` | `text` the user typed (e.g. "P17"), optional `limit` (default 5) | similar saved points (exact, partial, digit swap) | raises error* |
| `list_points` | optional `project_id`, `status` | list of saved points | raises error* |
| `get_validation_log` | `point_id` | rule failures and status changes for that point | raises error* |
| `build_database` (seed) | optional path and options | summary of the generated data | — |
| `export` (export_csv) | optional output folder | folder of CSV files | raises error* |

*Table 3: Module 2 interface functions with their inputs, outputs and failure behaviour. "raises error\*" means the function raises `db.DatabaseUnavailable`, so the caller can report FAILED instead of treating an outage as "nothing found".*

**Record fields:** `point_id`, `project_id`, `point_type` (control / boundary / topo), `coord_system` (WGS84 / UTM), `lat` and `lon` (WGS84) or `easting`, `northing` and `utm_zone` (UTM), `elevation` (metres), `observed_at` (ISO, e.g. `2026-12-05T10:32:00`), `surveyor`, `instrument`.

`errors` is a list of `{rule, field, message}`. `missing_fields` lists the fields the dialogue manager should ask for. `record` is the cleaned record, which the dialogue manager keeps as conversation state.

## 5. Data model (state persistence)

```
projects                         required_fields
────────────────────────         ─────────────────────────
project_id   PK  "PRJ-01"        point_type  PK  "control"
site_name                        field_name  PK  "elevation"
coord_system     WGS84 | UTM
utm_zone         (UTM only)      control  -> elevation, instrument
min_x, max_x     site box        boundary -> instrument
min_y, max_y     (project CRS)   topo     -> elevation
start_date, end_date
        │ 1
        │
        │ *
survey_points                                 validation_log
─────────────────────────────────            ─────────────────────────────
point_id     PK  "P-17"                       log_id     PK autoincrement
project_id       -> projects                  point_id   -> survey_points
point_type       control|boundary|topo        rule       e.g. OUTSIDE_SITE,
coord_system     WGS84 | UTM                             STATUS_CHANGE
lat, lon         (WGS84)                      field, message
easting, northing, utm_zone (UTM)             status, checked_at
elevation (m), observed_at (ISO)
surveyor, instrument
status   ACCEPTED | FLAGGED | NEEDS_INFO |
         PENDING_APPROVAL | ON_HOLD | REJECTED
created_at
```

*Figure 2: The SQLite data model. A project has many survey points (1 to many). `required_fields` lists the extra fields each point type needs. `validation_log` keeps every rule failure and status change for a point. PK = primary key.*

Design decisions:
- **Required fields are data, not code:** a new point type or required field is one row in `required_fields`, with no rule change.
- **The site box is stored in the project's own coordinate system** (degrees for WGS84, metres for UTM). The boundary check needs no coordinate conversion; conversion is a Phase II feature.
- **`validation_log` is an audit trail:** every rule failure and every status change is kept, so the bot can explain "why was P-81 flagged?" and reviewers can see the history.
- **The status CHECK constraint** stops invalid statuses even if calling code has a bug.

## 6. Processing flow of a record (preprocessing and application logic)

```
record (dict from Module 1)
   │
   ├─ normalise_record:  trim text, empty -> None, P-17/PRJ-01 upper-case,
   │                     point_type lower-case, coordinate-system aliases
   │                     (wgs84, EPSG:4326 -> WGS84; UTM 43N -> UTM), non-dict -> {}
   │
   ├─ load project (if project_id given)
   │
   ├─ MISSING_FIELD           base + coordinate + point-type fields
   ├─ UNKNOWN_POINT_TYPE
   ├─ UNKNOWN_PROJECT
   ├─ DUPLICATE_ID            only if existing status is ACCEPTED / PENDING_APPROVAL / ON_HOLD
   ├─ UNSUPPORTED_COORD_SYSTEM, COORD_SYSTEM_MISMATCH
   ├─ INVALID_COORDINATES     numeric and in range
   ├─ OUTSIDE_SITE            only if the coordinates are valid (avoids double reporting)
   ├─ INVALID_TIMESTAMP, FUTURE_TIMESTAMP, OUTSIDE_PROJECT_DATES
   │                          (timezones converted to local time first)
   ├─ ELEVATION_RANGE         −100 to 9,000 m
   │
   ├─ any rule error       -> FLAGGED
   ├─ only missing fields  -> NEEDS_INFO
   ├─ nothing wrong        -> ACCEPTED
   └─ database problem     -> ERROR (DATABASE_UNAVAILABLE); never raises
   │
   v
{point_id, status, errors[{rule, field, message}], missing_fields, record}
```

*Figure 3: How `validate_record` processes one record. The input is cleaned first (preprocessing), then the 12 rules run (application logic), and the results are combined into one status.*

**Why NEEDS_INFO is separate from FLAGGED:** a missing value is a question for the user, not a mistake. Returning the field names lets the dialogue manager ask a targeted clarification question and keep the earlier answers, which supports the brief's conversational-quality requirement.

**Why all rule errors are reported at once:** the user can fix several problems in one reply. The only suppression is OUTSIDE_SITE when the coordinates are already invalid, so one bad value is not reported twice.

## 7. Status lifecycle of a saved point

```
                 validate_record
 new record ──────────────────────> ACCEPTED ──────────────┐
      │                                                    │ (blocks resubmission)
      ├──> NEEDS_INFO ─┐                                   │
      ├──> FLAGGED ────┼── corrected resubmission ──> validated again
      │                │   (row replaced; log kept)
      │                └── action layer ──> PENDING_APPROVAL ──> update_status ──> ACCEPTED
      │                                          │                           ├──> ON_HOLD
      │                                          │                           └──> REJECTED
```

*Figure 4: The statuses a saved point can move through. Validation gives ACCEPTED, NEEDS_INFO or FLAGGED. A flagged or incomplete record can be corrected and resubmitted. The action layer (Module 3) can send a record for approval, and a reviewer then accepts, holds or rejects it.*

- Blocking statuses (count as duplicates): ACCEPTED, PENDING_APPROVAL, ON_HOLD.
- Correctable statuses (can be resubmitted): FLAGGED, NEEDS_INFO, REJECTED.

## 8. Error handling and "never fake success"

| Situation | Behaviour |
|---|---|
| Database file missing | not auto-created; read functions raise `DatabaseUnavailable`; `validate_record` returns `ERROR`; `save_point` / `update_status` return `False` |
| File exists but not seeded ("no such table") | same as above |
| Simulated outage (`SURVEY_FORCE_DB_FAILURE=1`) | every connection fails as above; used for the failure-recovery test |
| Duplicate, invalid status, write error | `save_point` returns `False`; nothing written |
| Bad input (non-dict, text numbers, timezone, odd spelling) | cleaned or treated as missing; never crashes |

*Table 4: How Module 2 behaves when something goes wrong. In every case it either reports the failure or cleans the input; it never crashes and never reports a save that did not happen.*

Connections are opened through `open_db()`, which commits on success, rolls back on error and always closes the connection.

## 9. Technology decisions

| Need | Choice | Reason | Alternative and why not |
|---|---|---|---|
| Storage | **SQLite** (Python `sqlite3`) | in the suggested Group 71 stack; no server; a single file; in the standard library; easy for evaluators to reproduce | PostgreSQL/MySQL: needs a server, too heavy for synthetic Phase I data |
| Validation logic | **Plain Python rules**, thresholds in `config.py` | deterministic, explainable, unit-testable; the LLM cannot approve records | LLM judging validity: not repeatable, can hallucinate, hard to test |
| Required fields | **Database table** | change rules without code changes | hard-coded lists: every change needs a code change |
| Synthetic data | **Seeded Python generator** (seed 42) | identical data on every machine; planted cases generated alongside | hand-made CSV: hard to keep consistent with code |
| Testing | **pytest** with a temporary database per test | tests never affect the real DB; repeatable with a fixed test time | unittest: more boilerplate |

*Table 5: Technology decisions for Module 2, with reasons and the alternatives considered.*

## 10. Synthetic data and test assets

- 2 projects: PRJ-01 Synthetic Site A (WGS84, lat 13.03–13.06, lon 77.58–77.61) and PRJ-02 Synthetic Site B (UTM zone 43, E 365000–372000, N 2052000–2060000). Both run until 2027-06-30.
- 31 valid points (P-01…P-20, P-71, U-01…U-10) and 3 example problem points (P-81, P-82 FLAGGED; P-83 NEEDS_INFO).
- 14 planted cases (TC-01…TC-14), each with one deliberate error (or none), with expected status and rule, in `tests/fixtures/`. Together they trigger all 12 rules.
- All values are invented; the coordinates are arbitrary. No real survey, location or personal data is used.

## 11. Testing strategy and reproducibility

| Level | What | Where | Result |
|---|---|---|---|
| Unit | 14 planted cases, missing fields, multiple errors, text numbers, non-numeric input, empty record | `tests/test_m2_rules.py` | pass |
| Unit | database functions: save, duplicate, find, list, log | same | pass |
| Robustness | timezone, spelling variants, UTM zone matching the project (added by Spoorthy N Kumar), missing DB, simulated outage, corrected resubmission, approval workflow | same | pass |
| **Total** | | | **31/31 passed**, about 1.8 ms per validation |
| End-to-end | through the chat UI | Spoorthy N Kumar (UI and testing) | — |

*Table 6: Module 2 tests and results. The end-to-end tests are run by Spoorthy N Kumar through the chat interface.*

**Reproducing the results:** `pip install -r requirements.txt`, then `python -m src.data.seed`, then `pytest -v tests/test_m2_rules.py`. Environment: Python 3.13.9, pytest 9.2.0, SQLite from the Python standard library, random seed 42, test clock fixed at 2026-12-05T12:00:00. Speed was measured as the average of 10 runs over the 14 planted cases on a development laptop.

## 12. Limitations

- Only WGS84 and UTM zone 43, with no conversion between them.
- The site boundary is a rectangle, not a real site outline.
- Times are compared in local time.
- There is one global elevation range, not real terrain heights.
- Duplicates are detected by point ID only.
- `find_points` matches IDs, not locations.
- SQLite allows one writer at a time.

## 13. Phase II extensions (planned)

- Coordinate transformation between WGS84 and UTM (and other zones), so that records in either system are accepted.
- Real site polygons instead of rectangles; a map view of points and flags (with Module 4).
- Anomaly analysis: points far from neighbours, elevation outliers per site.
- Survey-document retrieval (RAG) to cite the survey specification behind each rule.

## 14. References and AI assistance

1. BITS Pilani WILP, *Assignment 1, Phase I: Conversational AI System Design and Core Implementation*, Conversational AI (S1-26_AIMLCZG521), 2026.
2. SQLite documentation. https://www.sqlite.org/docs.html
3. Python documentation: `sqlite3`, DB-API 2.0 interface for SQLite databases. https://docs.python.org/3/library/sqlite3.html
4. Python documentation: `datetime.fromisoformat`. https://docs.python.org/3/library/datetime.html
5. pytest documentation. https://docs.pytest.org/
6. EPSG:4326 (WGS 84) and EPSG:32643 (WGS 84 / UTM zone 43N). https://epsg.io/4326, https://epsg.io/32643

**AI assistance:** an AI coding assistant (Claude) was used to help write and debug parts of the Module 2 code, tests and this document. All code was reviewed, run and tested by the module owner, who can explain every function.
