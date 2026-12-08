# Report sections: Jeevitha A (2025AA05523), Member 2, data and rule engine

Copy these sections into the shared report. Replace each **[square bracket]** with your screenshot or value.

---

## 1. Approved problem (Jeevitha's part; Sai Kumar T S adds the 5 conversational use cases)

**Title:** Geospatial Land-Survey Field-Record Validation Assistant
**Domain:** Land surveying, geospatial data quality

**Real-world problem.** Surveyors record survey points on site: point ID, project, point type, coordinate system, coordinates, elevation, time, surveyor and instrument. These records often contain errors, such as a missing elevation on a control point, coordinates in the wrong coordinate system, a mistyped latitude, a point outside the site, a time outside the project period, or the same point submitted twice. Office reviewers usually find these errors days later, and the crew may have to return to site. The checks are manual and not applied consistently.

**Target users.** Field surveyors, who submit records, and office reviewers, who approve or reject flagged records.

**Expected benefits.** Errors are caught at submission time, while the surveyor is still on site. Every record is checked by the same rules, and every rejection gives a clear reason. Reviewers only handle records that need human judgement.

**Boundaries (not in Phase I).**
- Only synthetic data: no real survey, location or personal data.
- Two coordinate systems only: WGS84 (latitude/longitude) and UTM zone 43. Other systems are rejected, not converted.
- No conversion between coordinate systems, no map display and no document retrieval. These are planned for Phase II.
- No connection to real instruments or GIS systems. Saving writes only to a local SQLite database.
- The language model only interprets the user's text. It never decides whether a record is valid.

## 2. Requirements and measurable objectives

### Functional requirements (Module 2)

| ID | Requirement | Where implemented |
|---|---|---|
| FR1 | Store projects, required fields per point type, survey points and a validation log | `src/data/schema.sql` |
| FR2 | Generate reproducible synthetic data (fixed random seed) | `src/data/seed.py` |
| FR3 | Report which required fields are missing so that the chatbot can ask for them (NEEDS_INFO) | `check_required_fields`, `missing_fields` |
| FR4 | Check that the project exists and the point type is known | `check_project_exists`, `check_point_type` |
| FR5 | Check the coordinate system and UTM zone against the project | `check_coord_system` |
| FR6 | Check that coordinates are numeric, in a valid range, and inside the project site | `check_coordinates`, `check_inside_site` |
| FR7 | Check the timestamp: valid, not in the future, within project dates | `check_timestamp` |
| FR8 | Check that the elevation is plausible | `check_elevation` |
| FR9 | Reject duplicate point IDs, but allow a corrected resubmission of a flagged record | `check_duplicate`, `save_point` |
| FR10 | Accept small spelling variants from the chat (`wgs84`, `Control`, `p-17`, timezones) | `normalise_record` |
| FR11 | Find points with similar IDs for clarification ("P17" gives P-17; P-17/P-71 digit swaps) | `find_points` |
| FR12 | Save records and change status (approve / hold / reject) without ever reporting false success | `save_point`, `update_status` |
| FR13 | Report a database outage as a failure (status ERROR / `False`), never crash | `db.py`, `validate_record` |

### Measurable objectives

| ID | Objective | Target | How measured | Phase I result |
|---|---|---|---|---|
| O1 | Planted test cases give the expected result | 14/14 | `python -m src.rules.demo` | **14/14** |
| O2 | Every rule is triggered by at least one planted case | 12/12 rules | `tests/fixtures/test_cases.json` | **12/12** |
| O3 | Module 2 unit tests pass | 100 % | `pytest -v tests/test_m2_rules.py` | **31/31** |
| O4 | No false success | 0 cases where an invalid record or a database failure is reported as saved | robustness tests | **0** |
| O5 | Validation time per record | < 50 ms | average of 10 runs over the 14 cases | **1.8 ms** (development laptop); [Prayogshala value] |
| O6 | Missing information is asked for, not rejected | every incomplete record gives NEEDS_INFO with the field names | TC-03 and unit tests | **Yes** |

## 3. Database schema and data flow (D2)

### Tables (`src/data/schema.sql`)

| Table | Purpose | Key columns |
|---|---|---|
| `projects` | One row per survey site | `project_id` (PK), `site_name`, `coord_system` (WGS84/UTM), `utm_zone`, site boundary box `min_x..max_y`, `start_date`, `end_date` |
| `required_fields` | Extra fields needed per point type | (`point_type`, `field_name`) PK. For example, control needs elevation and instrument. |
| `survey_points` | Every submitted point and its status | `point_id` (PK), project, type, coordinates (lat/lon or easting/northing/zone), elevation, `observed_at`, surveyor, instrument, `status`, `created_at` |
| `validation_log` | Audit trail of every rule failure and status change | `log_id`, `point_id`, `rule`, `field`, `message`, `status`, `checked_at` |

Statuses: `ACCEPTED`, `FLAGGED`, `NEEDS_INFO` (from validation) and `PENDING_APPROVAL`, `ON_HOLD`, `REJECTED` (set by the action layer, Dayashri D).

**Design choices**
- **SQLite:** a single file, no server and part of Python. It is easy for evaluators to reproduce and enough for synthetic data.
- **Required fields are kept in a table, not in code.** A new point type can be added without changing the rules.
- **The site boundary is stored in the project's own coordinate system** (degrees for WGS84, metres for UTM), so no coordinate conversion is needed in Phase I.
- **Every failure is logged in `validation_log`,** so the bot can answer "why was P-81 flagged?"

### Synthetic data (`python -m src.data.seed`)
2 projects (Synthetic Site A in WGS84 and Synthetic Site B in UTM zone 43), 31 valid points, and 3 example problem points (P-81, P-82 flagged; P-83 needs info). It also writes 14 planted test cases for Spoorthy N Kumar to `tests/fixtures/`. P-17 and P-71 both exist so that clarification can be demonstrated. The fixed random seed (42) gives identical data on every machine.

### Data flow
```
User message ──> Module 1 (LLM extracts fields) ──> record (dict)
                                                       │
                                     Module 3 (FastAPI) calls Module 2
                                                       │
      ┌───────────────── Module 2 ─────────────────────┴──────────┐
      │ normalise_record ─> 12 rules (read projects,              │
      │ required_fields, survey_points) ─> status + errors        │
      │ save_point / update_status ─> survey_points +             │
      │ validation_log                                            │
      └───────────────────────────────────────────────────────────┘
                                                       │
     NEEDS_INFO  ─> Module 1 asks for missing_fields (keeps the earlier answers)
     FLAGGED     ─> explain errors; find_points offers "Did you mean P-17 or P-71?"
     ACCEPTED    ─> Module 3 saves and shows SUCCESS (or PENDING APPROVAL)
     ERROR/False ─> Module 3 shows FAILED (never fake success)
                                                       │
                                    Module 4 (Streamlit) shows the reply
```

### The 12 rules

| Rule | Checks |
|---|---|
| MISSING_FIELD | base fields, coordinate fields and point-type fields are present |
| UNKNOWN_POINT_TYPE | type is control, boundary or topo |
| UNKNOWN_PROJECT | project exists |
| DUPLICATE_ID | point not already ACCEPTED / PENDING_APPROVAL / ON_HOLD |
| UNSUPPORTED_COORD_SYSTEM | WGS84 or UTM only |
| COORD_SYSTEM_MISMATCH | same coordinate system and UTM zone as the project |
| INVALID_COORDINATES | numeric and within the valid range (lat ±90, lon ±180, UTM ranges, zone 1–60) |
| OUTSIDE_SITE | inside the project's boundary box (checked only if the coordinates are valid) |
| INVALID_TIMESTAMP | ISO format |
| FUTURE_TIMESTAMP | not after the current time |
| OUTSIDE_PROJECT_DATES | within the project start and end dates |
| ELEVATION_RANGE | between −100 and 9,000 m |

All thresholds are in `src/rules/config.py`.

### Technology decisions (add to Dayashri D's combined table)

| Need | Choice | Why | Alternative considered |
|---|---|---|---|
| Storage | SQLite (Python `sqlite3`) | no server, a single file, reproducible, in the standard library | PostgreSQL: too heavy for synthetic data and a demo |
| Validation | Plain Python rules, thresholds in `config.py` | deterministic, explainable, testable; the LLM cannot approve records | LLM-based checking: not repeatable, can hallucinate |
| Tests | pytest | standard, simple fixtures, temporary DB per test | unittest: more boilerplate |

## 4. Code implementation (Module 2)

**Owner:** Jeevitha A (2025AA05523)
**Files:** `src/data/schema.sql`, `src/data/db.py`, `src/data/seed.py`, `src/data/export_csv.py`, `src/rules/config.py`, `src/rules/validator.py`, `src/rules/demo.py`, `tests/test_m2_rules.py`, `tests/fixtures/`, `docs/interfaces.md`

**Main design choice: the rules decide, not the LLM.** Module 1's language model only converts the user's sentence into a record. `validate_record()` applies 12 deterministic rules and returns ACCEPTED, NEEDS_INFO, FLAGGED or ERROR, with a reason for every problem. The same record always gives the same result, so the bot cannot hallucinate an approval.

**NEEDS_INFO versus FLAGGED.** Missing information is treated as a question, not an error. The chatbot asks for the fields in `missing_fields` instead of rejecting the record.

**Robustness.** `validate_record`, `save_point` and `update_status` never crash. A missing or broken database gives status `ERROR` or `False`, and no empty database is silently created. Setting `SURVEY_FORCE_DB_FAILURE=1` simulates an outage for the team's failure-recovery test.

**Screenshots (BITS Prayogshala):**
[Screenshot 1: `python -m src.data.seed`]
[Screenshot 2: `python -m src.rules.demo`, 14 cases PASS]
[Screenshot 3: `pytest -v tests/test_m2_rules.py`, 31 passed]

**Reproducibility:** Python 3.13.9, pytest 9.2.0, SQLite from the Python standard library, random seed 42, test time fixed at 2026-12-05T12:00:00 (`test_now` in `tests/fixtures/test_cases.json`). Commands are in `README_M2.md`. [Add the Python version used on Prayogshala.]

**Technical challenge and solution.**
*Challenge:* when the rule engine was tested with inputs a real chatbot produces, it crashed in situations the first tests did not cover. A timestamp with a timezone (`+05:30`) caused a Python error. A missing database file was silently created empty, which then failed with "no such table". A record that had been flagged could never be corrected, because its point ID was already saved and was reported as a duplicate.
*Solution:* timestamps are normalised to local time before comparison. The database is never auto-created outside seeding, and any database problem returns status ERROR instead of crashing. Only ACCEPTED, PENDING_APPROVAL or ON_HOLD points count as duplicates, so flagged records can be resubmitted. Six tests were added for these cases (24 to 30 tests).

## 5. Limitations (data and rule engine; Spoorthy N Kumar merges these)
- Only WGS84 and UTM zone 43; there is no conversion between coordinate systems.
- The site boundary is a rectangle, not a real site outline.
- Times are compared as local time; timezone information is converted, not stored.
- The elevation check uses one global range, not real terrain heights.
- Duplicate detection uses the point ID only; the same observation under a new ID is not detected.
- `find_points` matches IDs only (exact, partial, digit swap); it does not match by location.
- SQLite allows one writer at a time, which is fine for a demo but not for many simultaneous users.

## 6. Data-safety statement
All projects, site names, point IDs, coordinates, elevations, surveyor codes (S-01…) and instrument codes are synthetic. They are generated by `src/data/seed.py` with a fixed seed. The coordinates are arbitrary values chosen only to look realistic and do not describe any real survey. No personal data or credentials are used. The database file is generated and not committed to GitHub.

## 7. Your row for the contribution matrix (send it to Sai Kumar T S, who compiles the matrix as coordinator)

| Member | Reg. no. | Technical contribution | Video timestamp | Demonstrated component | Repository evidence |
|---|---|---|---|---|---|
| 2: Jeevitha A | 2025AA05523 | Data and rule engine: SQLite schema, synthetic data generator, 12 validation rules, database helper functions, 31 unit tests, 14 planted test cases, interface document | [mm:ss–mm:ss] | Seeding the database, rules demo on 14 planted cases, 31 tests passing | `src/data/*`, `src/rules/*`, `tests/test_m2_rules.py`, `tests/fixtures/*`, `docs/interfaces.md`; commits [IDs] |

## 8. AI-assistance disclosure (your own line; send it to Sai Kumar T S, who collects everyone's as coordinator)
[Write honestly, for example: "An AI coding assistant (Claude) was used to help write and debug parts of the Module 2 code, tests and documentation. Jeevitha A reviewed, ran and tested all code and can explain every function."]
