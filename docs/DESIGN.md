# Design document: Geospatial Land-Survey Field-Record Validation Assistant

- **Project:** Group 71, Conversational AI (S1-26_AIMLCZG521), Assignment 1, Phase I
- **Version:** 1.0 (Phase I), 10 December 2026
- **Related documents:** `README.md` (setup, run commands, tests), `docs/API_CONTRACT.md` (backend contract with example replies), `docs/interfaces.md` (rule-engine function reference with examples)

| Member | Registration No. | Development |
|---|---|---|
| Sai Kumar T S | 2025AA05572 | LLM integration and dialogue management: field extraction (Gemini, or an offline fake extractor), conversation state, intent routing and reply wording |
| Jeevitha A | 2025AA05523 | Synthetic SQLite data and the deterministic rule engine: 12 validation rules, 14 planted test cases, 31 tests |
| Dayashri D | 2025AA05351 | Backend API and action layer: 11 FastAPI endpoints, four honest status labels, one reply shape, request logging, error handling, 149 tests, API contract |
| Spoorthy N Kumar | 2025AB05027 | Streamlit chat interface, shared backend HTTP client, end-to-end tests and evaluation |

All data in this project is synthetic.

## Contents

1. Overview and coverage of the design requirement
2. Data and rule engine
3. Backend API and action layer
4. Streamlit interface and conversation flow
5. Dialogue manager and LLM access

## 1. Overview and coverage of the design requirement

### 1.1 What the system does

Surveyors type a field record in plain language. The language model only turns the text into a record. Deterministic Python rules in the rule engine decide whether the record is valid, so the system cannot hallucinate an approval and every decision can be explained and repeated. The backend acts on the rule result and labels every outcome `SUCCESS`, `SIMULATED`, `PENDING APPROVAL` or `FAILED`, and reports `SUCCESS` only when the database confirmed the write. The dialogue manager and the Streamlit page (UI) run the conversation around it.

### 1.2 How this document is organised

| Part | Module | Code |
|---|---|---|
| 2 | Data and rule engine | `src/data/`, `src/rules/` |
| 3 | Backend API and action layer | `src/api/app.py`, `src/api/main.py`, `src/tools/` |
| 4 | Streamlit interface and conversation flow | `src/ui/` |
| 5 | Dialogue manager and LLM access | `src/dialogue/` |

*Table 1.1: The parts of this document and the code each covers.*

The dialogue manager and its LLM access are part 5. Its conversation state and intent routing are also described from the UI side in sections 4.5 and 4.6, and part 5 refers to them instead of repeating them.

Figures and tables are numbered by part: Figure 3.2 is the second figure of part 3. All diagrams are Mermaid and render on GitHub and in VS Code's Markdown preview.

### 1.3 Coverage of the design requirement

| Required item | Where it is covered |
|---|---|
| High-level architecture diagram | Figure 3.1 (all four modules, the LLM provider and the SQLite file); Figure 4.1 (the UI side); Figure 2.1 (where the rule engine sits) |
| Component diagrams | Figure 3.2 and Table 3.1 (backend); Figure 2.1 and Table 2.1 (data and rules); Figure 4.1 and Table 4.1 (UI); Figure 5.1 and Table 5.1 (dialogue manager) |
| User-to-response pipeline | Figure 3.3 and Table 3.2 (steps 5 to 11 are the backend); section 4.6 (the manager's processing sequence); Figure 5.1 (the same turn inside the manager) |
| Data flows | Figures 2.1, 2.3, 3.1, 3.3 and 4.1 |
| Model and framework selection with justification | Table 3.5 (combined, all four modules including the LLM and the UI); Table 2.4 and Table 4.4 (per module, with alternatives); Table 5.2 (the language model and its settings) |
| Dialogue state and context design | Section 4.5 and Table 4.2 (state transitions); section 5.4 (what the state relies on); the cleaned `record` and `missing_fields` that the rule engine returns for the dialogue to keep (section 2.3); the dialogue-state row of Table 3.5 |
| Input preprocessing | Section 2.5 and Figure 2.3 (`normalise_record`); text understanding by the dialogue extractor (section 4.2) |
| Intent and model handling | The dialogue extractor with the LLM (section 4.2, Table 3.2, Table 3.5); intent routing in section 4.6; the extractor, the nine intents and the model in sections 5.3 to 5.5. No retrieval in Phase I (planned in section 2.12) |
| Application logic | Sections 2.5 and 2.6 (12 rules, status lifecycle); section 3.5, Figure 3.4 and Table 3.3 (actions and labels) |
| State persistence | Section 2.4 and Figure 2.2 (SQLite data model); conversation state lives in the Streamlit session, not in SQLite (section 4.2) |
| Response generation | `explain()` in Table 2.2; labels in section 3.5; the dialogue labels in section 5.6; the chat reply in sections 4.4 and 4.6 |
| Module interface descriptions | Table 2.2 (rule-engine functions); `docs/API_CONTRACT.md` (the 11 endpoints with example replies); Table 4.3 (operations the UI uses) |
| Technology decision table | Table 3.5 (combined); Table 2.4 and Table 4.4 (per module) |
| Error handling and "never fake success" | Table 2.3, Table 3.4, section 4.8 and Table 5.3 |
| Testing and reproducibility | Sections 2.10, 4.10 and 5.8 |
| Limitations and Phase II | Sections 2.11, 2.12, 4.11 and 5.9 |
| Quality targets, security and deployment, risks, glossary | Sections 1.4 to 1.7 |

*Table 1.2: The design requirement and where each item is covered.*

### 1.4 Quality targets

| Quality | Target | How it is checked | Result |
|---|---|---|---|
| Rule correctness | 14 of 14 planted cases give the expected status and rule | `python -m src.rules.demo`, `tests/test_rules.py` | 14 of 14 |
| No false success | 0 replies say "saved" without a confirmed write | forced-failure tests in `tests/backend/`; removing the safeguard makes 4 tests fail | 0 |
| Response time | under 50 ms per validation | average of 10 runs over the 14 planted cases | 1.8 ms (development laptop) |
| Failure recovery | a database outage gives `FAILED` and saves nothing; the next request works after a restart | `SURVEY_FORCE_DB_FAILURE=1` demo and tests | met |
| Reproducibility | the same data and results on any machine | seed 42, fixed test clock, pinned libraries in `requirements.txt` | 231 of 231 tests pass (without the Streamlit integration tests) |

*Table 1.3: Quality targets and how each is measured. The full metric list is in `README.md`, section 3.*

### 1.5 Security, privacy and deployment

- **Data:** all data is synthetic. No personal data is stored or sent anywhere.
- **Secrets:** the Gemini key is read from `.env`, which git ignores; `.env.example` holds only a placeholder. The user's typed text goes to Gemini over HTTPS for field extraction and nothing else. With `LLM_PROVIDER=fake` nothing leaves the machine.
- **Access control:** none in Phase I. The personas in the UI are guidance, and the reviewer endpoints have no login or role checks (sections 3.2 and 4.11). The backend listens on `127.0.0.1` by default, so it is reachable only from the same machine.
- **Input safety:** FastAPI checks the shape of every request, and user-supplied values reach SQL only as query parameters in `src/data/db.py`. The one dynamic query, the CSV export, uses a fixed list of four table names.
- **Deployment:** Phase I runs locally as two processes, the backend (uvicorn, port 8000) and the Streamlit page (port 8501), plus one SQLite file, `data/survey.db`, built by the seed step. It was run on macOS and on Linux (BITS Prayogshala). There are no containers, CI/CD or hosted deployment in Phase I.

### 1.6 Risks and assumptions

**Assumptions:** the data is synthetic; there are two projects (one WGS84, one UTM zone 43); one user works at a time; times are in India time (a configured time zone); Gemini is reachable for a live demo.

| Risk | Effect | What reduces it now |
|---|---|---|
| The LLM misreads the text | wrong or missing fields | the rules, not the LLM, decide validity; missing or flagged fields are shown and the user corrects them |
| The LLM is unavailable or the key is missing | no field extraction | the offline extractor (`LLM_PROVIDER=fake`) keeps a demo running, with a limited set of phrases |
| The database is down | nothing can be checked or saved | `FAILED` is reported, nothing is saved, and the next request works after a restart (tested) |

*Table 1.4: Main risks and what reduces them today.*

### 1.7 Glossary

| Term | Meaning |
|---|---|
| Survey point | one recorded location: an ID, coordinates, an elevation, a time, a surveyor and an instrument |
| Control, boundary, topo point | the three point types; control and topo points need an elevation, control and boundary points need an instrument |
| WGS84 | the latitude and longitude coordinate system |
| UTM | a metric easting and northing grid; only zone 43 is supported |
| CRS | coordinate reference system, such as WGS84 or UTM zone 43 |
| `ACCEPTED`, `NEEDS_INFO`, `FLAGGED` | the three outcomes of validating a record: all rules passed, only fields are missing, or a rule failed |
| Label | the honest outcome of a backend action: `SUCCESS`, `SIMULATED`, `PENDING APPROVAL` or `FAILED` |
| Planted case | a test record with one deliberate error (or none) and a known expected result, TC-01 to TC-14 |
| Dialogue manager | the component that turns chat text into backend actions and keeps the conversation state |

*Table 1.5: Terms used in this document.*

## 2. Data and rule engine

**Owner:** Jeevitha A (2025AA05523), Member 2. **Scope:** `src/data/` and `src/rules/`. Function reference with examples: `docs/interfaces.md`.

### 2.1 Purpose and responsibilities

The rule engine decides whether a survey field record is acceptable, and stores the data. It:

1. holds the **survey data** in SQLite: projects, required fields per point type, saved points and the validation log;
2. generates **reproducible synthetic data** and planted test cases;
3. applies **12 deterministic validation rules** to a record and returns ACCEPTED, NEEDS_INFO, FLAGGED or ERROR, with reasons;
4. offers **interface functions** for the other modules: validate, explain, save, change status, find, list.

The rule engine does **not** interpret language (the dialogue manager does), expose HTTP endpoints or label actions (the backend does), or show a user interface (the chat interface does).

**Key principle:** the LLM only turns language into a record. The rule engine's Python rules make every validity decision, so the system cannot hallucinate an approval, and every decision is explainable and repeatable.

### 2.2 Position in the system and components

```mermaid
%%{init: {"theme": "base", "themeVariables": {"primaryColor": "#e3f2fd", "primaryTextColor": "#263238", "primaryBorderColor": "#1565c0", "secondaryTextColor": "#263238", "tertiaryTextColor": "#263238", "textColor": "#263238", "titleColor": "#263238", "lineColor": "#607d8b", "edgeLabelBackground": "#ffffff", "clusterBkg": "#f3f5f6", "clusterBorder": "#607d8b"}}}%%
flowchart TB
    UI["Chat UI<br/>Streamlit"]
    DM["Dialogue manager<br/>LLM"]
    BE["Backend<br/>FastAPI"]
    subgraph RE["Data and rule engine"]
        VAL["validator.py<br/>12 rules, explain"]
        DBH["db.py<br/>read / save / status"]
        CFG["config.py<br/>thresholds"]
        SEED["seed.py, export_csv.py<br/>synthetic data"]
    end
    DB[("data/survey.db<br/>SQLite, generated")]

    UI -- "text" --> DM
    DM -- "reply" --> UI
    DM -- "record" --> BE
    BE -- "result" --> DM
    BE -- "Python calls" --> RE
    RE -- "sqlite3" --> DB

    classDef chatC fill:#e3f2fd,stroke:#1565c0,color:#0d47a1
    classDef dialogC fill:#ede7f6,stroke:#5e35b1,color:#311b92
    classDef backC fill:#fff3e0,stroke:#e65100,color:#bf360c
    classDef rulesC fill:#e0f2f1,stroke:#00695c,color:#004d40
    classDef ext fill:#eceff1,stroke:#455a64,color:#263238
    class UI chatC
    class DM dialogC
    class BE backC
    class VAL,DBH,CFG,SEED rulesC
    class DB ext
    style RE fill:#edf7f6,stroke:#00695c,color:#263238
```

*Figure 2.1: The rule engine's position in the system (blue: chat UI, purple: dialogue, orange: backend, teal: rule engine, grey: database). The user's text goes through the UI to the dialogue manager, which extracts a record. The backend passes the record to the rule engine, which checks it against the rules and reads or writes the SQLite database. The result returns along the same path as the bot's reply.*

The rule engine is a Python library that the backend calls in the same process. It has no server of its own and needs no network or API key.

| File | Responsibility | Main functions |
|---|---|---|
| `src/data/schema.sql` | table definitions and constraints | — |
| `src/data/db.py` | the only code that touches the database; safe connections; read and write functions | `get_project`, `list_projects`, `get_required_fields`, `get_point`, `find_points`, `list_points`, `get_validation_log`, `save_point`, `update_status`, `open_db`, `DatabaseUnavailable` |
| `src/rules/config.py` | every threshold, list of valid values, and status name | `ELEVATION_RANGE_M`, `COORD_FIELDS`, `BLOCKING_STATUSES`, … |
| `src/rules/validator.py` | input cleaning, the 12 rules, combining results | `validate_record`, `normalise_record`, `explain`, `check_*` |
| `src/data/seed.py` | synthetic database and planted test cases (fixed seed 42) | `build_database` |
| `src/data/export_csv.py` | CSV export of the data for the report and submission | `export` |
| `src/rules/demo.py` | command-line demo of the planted cases (video) | `main` |
| `tests/test_rules.py` | 31 unit tests | — |

*Table 2.1: Rule engine components (source files) and their responsibilities.*

### 2.3 Module interface

Other modules call the rule engine only through the functions in Table 2.2; they never write SQL. Every function also accepts an optional `db_path` argument, which the tests use for a temporary database. Full examples are in `docs/interfaces.md`.

| Function | Input | Output | On failure |
|---|---|---|---|
| `validate_record` | `record` (dict, fields below); optional `now` for tests | `{point_id, status, errors, missing_fields, record}`; status is ACCEPTED, NEEDS_INFO, FLAGGED or ERROR | never raises; status ERROR if the database is unavailable |
| `explain` | `result` from `validate_record` | one plain-English sentence | — |
| `normalise_record` | `record` (any value) | cleaned record dict (case, spacing, coordinate-system aliases) | non-dict input becomes `{}` |
| `save_point` | `record`, `status`, optional `errors` | `True` if really saved, `False` if not | never raises |
| `update_status` | `point_id`, `new_status`, optional `note`, optional `expected_statuses` | `True` / `False`; change logged as STATUS_CHANGE; `False` if the status is not an expected one or another writer changed it first | never raises |
| `get_project` | `project_id` | project dict or `None` | raises error* |
| `list_projects` | — | list of project dicts | raises error* |
| `get_required_fields` | `point_type` | list of extra required fields | raises error* |
| `get_point` | `point_id` | saved point dict or `None` | raises error* |
| `find_points` | `text` the user typed (e.g. "P17"), optional `limit` (default 5) | similar saved points (exact, partial, digit swap) | raises error* |
| `list_points` | optional `project_id`, `status` | list of saved points | raises error* |
| `get_validation_log` | `point_id` | rule failures and status changes for that point | raises error* |
| `build_database` (seed) | optional path and options | summary of the generated data | — |
| `export` (export_csv) | optional output folder | folder of CSV files | raises error* |

*Table 2.2: Rule engine interface functions with their inputs, outputs and failure behaviour. "raises error\*" means the function raises `db.DatabaseUnavailable`, so the caller can report FAILED instead of treating an outage as "nothing found".*

**Record fields:** `point_id`, `project_id`, `point_type` (control / boundary / topo), `coord_system` (WGS84 / UTM), `lat` and `lon` (WGS84) or `easting`, `northing` and `utm_zone` (UTM), `elevation` (metres), `observed_at` (ISO, e.g. `2026-12-05T10:32:00`), `surveyor`, `instrument`.

`errors` is a list of `{rule, field, message}`. `missing_fields` lists the fields the dialogue manager should ask for. `record` is the cleaned record, which the dialogue manager keeps as conversation state.

### 2.4 Data model (state persistence)

```mermaid
erDiagram
    projects ||--o{ survey_points : "has many"
    survey_points ||--o{ validation_log : "is logged in"

    projects {
        string project_id PK "e.g. PRJ-01"
        string site_name
        string coord_system "WGS84 or UTM"
        int utm_zone "UTM only"
        float min_x "site box, project CRS"
        float max_x
        float min_y
        float max_y
        string start_date
        string end_date
    }
    required_fields {
        string point_type PK "control, boundary or topo"
        string field_name PK "e.g. elevation"
    }
    survey_points {
        string point_id PK "e.g. P-17"
        string project_id FK
        string point_type "control, boundary or topo"
        string coord_system "WGS84 or UTM"
        float lat "WGS84"
        float lon "WGS84"
        float easting "UTM"
        float northing "UTM"
        int utm_zone "UTM"
        float elevation "metres"
        string observed_at "ISO timestamp"
        string surveyor
        string instrument
        string status "ACCEPTED, FLAGGED, NEEDS_INFO, PENDING_APPROVAL, ON_HOLD or REJECTED"
        string created_at
    }
    validation_log {
        int log_id PK "autoincrement"
        string point_id FK
        string rule "e.g. OUTSIDE_SITE, STATUS_CHANGE"
        string field
        string message
        string status
        string checked_at
    }
```

*Figure 2.2: The SQLite data model. A project has many survey points (1 to many). `required_fields` lists the extra fields each point type needs. `validation_log` keeps every rule failure and status change for a point. PK = primary key.*

Design decisions:
- **Required fields are data, not code:** a new point type or required field is one row in `required_fields`, with no rule change.
- **The site box is stored in the project's own coordinate system** (degrees for WGS84, metres for UTM). The boundary check needs no coordinate conversion; conversion is a Phase II feature.
- **`validation_log` is an audit trail:** every rule failure and every status change is kept, so the bot can explain "why was P-81 flagged?" and reviewers can see the history.
- **The status CHECK constraint** stops invalid statuses even if calling code has a bug.

### 2.5 Processing flow of a record (preprocessing and application logic)

```mermaid
%%{init: {"theme": "base", "themeVariables": {"primaryColor": "#e3f2fd", "primaryTextColor": "#263238", "primaryBorderColor": "#1565c0", "secondaryTextColor": "#263238", "tertiaryTextColor": "#263238", "textColor": "#263238", "titleColor": "#263238", "lineColor": "#607d8b", "edgeLabelBackground": "#ffffff", "clusterBkg": "#f3f5f6", "clusterBorder": "#607d8b"}}}%%
flowchart TD
    IN(["record (dict from the dialogue manager)"])
    NORM["normalise_record<br/>trim text, empty to None, upper-case P-17 and PRJ-01,<br/>lower-case point_type, coordinate-system aliases<br/>(wgs84, EPSG:4326 to WGS84; UTM 43N to UTM), non-dict to empty"]
    PROJ["load project, if project_id is given"]

    subgraph RULES["The 12 rules (every error is collected)"]
        R1["MISSING_FIELD<br/>base + coordinate + point-type fields"]
        R2["UNKNOWN_POINT_TYPE"]
        R3["UNKNOWN_PROJECT"]
        R4["DUPLICATE_ID<br/>only if existing status is ACCEPTED,<br/>PENDING_APPROVAL or ON_HOLD"]
        R5["UNSUPPORTED_COORD_SYSTEM,<br/>COORD_SYSTEM_MISMATCH"]
        R6["INVALID_COORDINATES<br/>numeric and in range"]
        R7["OUTSIDE_SITE<br/>only if the coordinates are valid<br/>(avoids double reporting)"]
        R8["INVALID_TIMESTAMP, FUTURE_TIMESTAMP,<br/>OUTSIDE_PROJECT_DATES<br/>(timezones converted to the survey time zone first)"]
        R9["ELEVATION_RANGE<br/>-100 to 9,000 m"]
        R1 --> R2 --> R3 --> R4 --> R5 --> R6 --> R7 --> R8 --> R9
    end

    FLAG(["FLAGGED"])
    NEED(["NEEDS_INFO"])
    ACC(["ACCEPTED"])
    ERR(["ERROR<br/>DATABASE_UNAVAILABLE, never raises"])
    OUT["result: point_id, status, errors (rule, field, message),<br/>missing_fields, record"]

    IN --> NORM --> PROJ --> RULES
    RULES -- "any rule error" --> FLAG
    RULES -- "only missing fields" --> NEED
    RULES -- "nothing wrong" --> ACC
    PROJ -. "database problem" .-> ERR
    FLAG --> OUT
    NEED --> OUT
    ACC --> OUT
    ERR --> OUT

    classDef pre fill:#e3f2fd,stroke:#1565c0,color:#0d47a1
    classDef rulesC fill:#e0f2f1,stroke:#00695c,color:#004d40
    classDef good fill:#d4edda,stroke:#2e7d32,color:#1b5e20
    classDef warn fill:#fff3cd,stroke:#b8860b,color:#5f4b00
    classDef bad fill:#f8d7da,stroke:#c62828,color:#7f1d1d
    classDef out fill:#fff3e0,stroke:#e65100,color:#bf360c
    class IN,NORM,PROJ pre
    class R1,R2,R3,R4,R5,R6,R7,R8,R9 rulesC
    class ACC good
    class NEED warn
    class FLAG,ERR bad
    class OUT out
    style RULES fill:#edf7f6,stroke:#00695c,color:#263238
```

*Figure 2.3: How `validate_record` processes one record. The input is cleaned first (preprocessing), then the 12 rules run (application logic), and the results are combined into one status (blue: preprocessing, teal: rules, green, yellow and red: the result, orange: what is returned).*

**Why NEEDS_INFO is separate from FLAGGED:** a missing value is a question for the user, not a mistake. Returning the field names lets the dialogue manager ask a targeted clarification question and keep the earlier answers, which supports the brief's conversational-quality requirement.

**Why all rule errors are reported at once:** the user can fix several problems in one reply. The only suppression is OUTSIDE_SITE when the coordinates are already invalid, so one bad value is not reported twice.

### 2.6 Status lifecycle of a saved point

```mermaid
stateDiagram-v2
    direction LR
    NEW: New or corrected record, not saved yet
    [*] --> NEW

    NEW --> NEW: NEEDS_INFO or FLAGGED (nothing is saved, the bot asks or explains)
    NEW --> ACCEPTED: submit, every rule passes
    NEW --> PENDING_APPROVAL: request review, flagged but readable

    PENDING_APPROVAL --> ACCEPTED: approve
    PENDING_APPROVAL --> ON_HOLD: hold
    PENDING_APPROVAL --> REJECTED: reject
    ON_HOLD --> ACCEPTED: approve
    ON_HOLD --> REJECTED: reject

    REJECTED --> NEW: corrected record is submitted again

    classDef notSaved fill:#e3f2fd,stroke:#1565c0,color:#0d47a1
    classDef accepted fill:#d4edda,stroke:#2e7d32,color:#1b5e20
    classDef pending fill:#fff3cd,stroke:#b8860b,color:#5f4b00
    classDef onHold fill:#fff3e0,stroke:#e65100,color:#bf360c
    classDef rejected fill:#f8d7da,stroke:#c62828,color:#7f1d1d
    class NEW notSaved
    class ACCEPTED accepted
    class PENDING_APPROVAL pending
    class ON_HOLD onHold
    class REJECTED rejected
```

*Figure 2.4: The statuses a point passes through once it is saved (blue: not saved yet, green: accepted, yellow: waiting for a reviewer, orange: on hold, red: rejected). Validation alone never saves a point as `FLAGGED` or `NEEDS_INFO`: the user is asked or told why, and the record stays unsaved until it passes (`submit`) or a reviewer is asked (`request review`). A reviewer can approve, hold or reject a pending point, and approve or reject a held one. A rejected point is not final: the corrected record replaces it.*

| Status | Set by | Blocks resubmission? |
|---|---|---|
| `ACCEPTED` | `submit` (all rules pass), or a reviewer's approval | yes, counts as a duplicate |
| `PENDING_APPROVAL` | `request review` (flagged record) | yes |
| `ON_HOLD` | a reviewer's hold | yes |
| `REJECTED` | a reviewer's rejection | no, the corrected record replaces the old row |
| `FLAGGED`, `NEEDS_INFO` | only the seed data (examples P-81 to P-83), never the backend | no, the corrected record replaces the old row |

- A reviewer can only decide a point that is `PENDING_APPROVAL` or `ON_HOLD`. Two reviewers deciding at the same moment cannot both win: the write only applies if the status is still the one that was read, and the loser gets `FAILED`. Approving also re-checks the stored values: a record with missing or unreadable data is refused (`FAILED`) and stays as it was.
- Every status change adds a `STATUS_CHANGE` line to `validation_log`, and a replaced row keeps its old log lines as history.

### 2.7 Error handling and "never fake success"

| Situation | Behaviour |
|---|---|
| Database file missing | not auto-created; read functions raise `DatabaseUnavailable`; `validate_record` returns `ERROR`; `save_point` / `update_status` return `False` |
| File exists but not seeded ("no such table") | same as above |
| Simulated outage (`SURVEY_FORCE_DB_FAILURE=1`) | every connection fails as above; used for the failure-recovery test |
| Duplicate, invalid status, write error | `save_point` returns `False`; nothing written |
| Bad input (non-dict, text numbers, timezone, odd spelling) | cleaned or treated as missing; never crashes |

*Table 2.3: How the rule engine behaves when something goes wrong. In every case it either reports the failure or cleans the input; it never crashes and never reports a save that did not happen.*

Connections are opened through `open_db()`, which commits on success, rolls back on error and always closes the connection.

### 2.8 Technology decisions

| Need | Choice | Reason | Alternative and why not |
|---|---|---|---|
| Storage | **SQLite** (Python `sqlite3`) | in the suggested Group 71 stack; no server; a single file; in the standard library; easy for evaluators to reproduce | PostgreSQL/MySQL: needs a server, too heavy for synthetic Phase I data |
| Validation logic | **Plain Python rules**, thresholds in `config.py` | deterministic, explainable, unit-testable; the LLM cannot approve records | LLM judging validity: not repeatable, can hallucinate, hard to test |
| Required fields | **Database table** | change rules without code changes | hard-coded lists: every change needs a code change |
| Synthetic data | **Seeded Python generator** (seed 42) | identical data on every machine; planted cases generated alongside | hand-made CSV: hard to keep consistent with code |
| Testing | **pytest** with a temporary database per test | tests never affect the real DB; repeatable with a fixed test time | unittest: more boilerplate |

*Table 2.4: Technology decisions for the rule engine, with reasons and the alternatives considered.*

### 2.9 Synthetic data and test assets

- 2 projects: PRJ-01 Synthetic Site A (WGS84, lat 13.03–13.06, lon 77.58–77.61) and PRJ-02 Synthetic Site B (UTM zone 43, E 365000–372000, N 2052000–2060000). Both run until 2027-06-30.
- 31 valid points (P-01…P-20, P-71, U-01…U-10) and 3 example problem points (P-81, P-82 FLAGGED; P-83 NEEDS_INFO).
- 14 planted cases (TC-01…TC-14), each with one deliberate error (or none), with expected status and rule, in `tests/fixtures/`. Together they trigger all 12 rules.
- All values are invented; the coordinates are arbitrary. No real survey, location or personal data is used.

### 2.10 Testing strategy and reproducibility

| Level | What | Where | Result |
|---|---|---|---|
| Unit | 14 planted cases, missing fields, multiple errors, text numbers, non-numeric input, empty record | `tests/test_rules.py` | pass |
| Unit | database functions: save, duplicate, find, list, log | same | pass |
| Robustness | timezone, spelling variants, missing DB, simulated outage, corrected resubmission, approval workflow | same | pass |
| **Total** | | | **31/31 passed**, about 1.8 ms per validation |
| End-to-end | chat service with a fake API client; Streamlit `AppTest` against the real routes | `tests/test_e2e_ui_service.py`, `tests/test_e2e_ui_integration.py` | scenarios listed in section 4.10 |

*Table 2.5: Rule engine tests and results. The end-to-end tests are described in section 4.10.*

| Case | Description | Expected status | Expected rule |
|---|---|---|---|
| TC-01 | Valid WGS84 control point | ACCEPTED | none |
| TC-02 | Valid UTM topo point | ACCEPTED | none |
| TC-03 | Control point missing elevation | NEEDS_INFO | `MISSING_FIELD` |
| TC-04 | Unknown project ID | FLAGGED | `UNKNOWN_PROJECT` |
| TC-05 | Duplicate of saved point P-17 | FLAGGED | `DUPLICATE_ID` |
| TC-06 | UTM record submitted to a WGS84 project | FLAGGED | `COORD_SYSTEM_MISMATCH` |
| TC-07 | Unsupported coordinate system | FLAGGED | `UNSUPPORTED_COORD_SYSTEM` |
| TC-08 | Latitude out of range | FLAGGED | `INVALID_COORDINATES` |
| TC-09 | Point outside the site boundary | FLAGGED | `OUTSIDE_SITE` |
| TC-10 | Observation time in the future | FLAGGED | `FUTURE_TIMESTAMP` |
| TC-11 | Observation before project start | FLAGGED | `OUTSIDE_PROJECT_DATES` |
| TC-12 | Badly formatted timestamp | FLAGGED | `INVALID_TIMESTAMP` |
| TC-13 | Implausible elevation | FLAGGED | `ELEVATION_RANGE` |
| TC-14 | Unknown point type | FLAGGED | `UNKNOWN_POINT_TYPE` |

*Table 2.6: The 14 planted cases (`tests/fixtures/test_cases.json`) with expected status and rule. On the backend, `/validate` returns `label: null` for all of them and `/submit` saves only TC-01 and TC-02. `TC-10` uses the year 2030, so it always counts as a future time.*

**Reproducing the results:** `pip install -r requirements.txt`, then `python -m src.data.seed`, then `pytest -v tests/test_rules.py`. Environment: Python 3.14.6 (macOS) and 3.12.3 (Linux, BITS Prayogshala), pytest 9.2.0, SQLite from the Python standard library, random seed 42, test clock fixed at 2026-12-05T12:00:00. Speed was measured as the average of 10 runs over the 14 planted cases on a development laptop.

### 2.11 Limitations

- Only WGS84 and UTM zone 43, with no conversion between them.
- The site boundary is a rectangle, not a real site outline.
- Times are read and compared in one configured time zone (India time by default, `SURVEY_TIMEZONE`), not the machine's.
- There is one global elevation range, not real terrain heights.
- Duplicates are detected by point ID only.
- `find_points` matches IDs, not locations.
- SQLite allows one writer at a time.
- IDs are not format-checked: `p90` is stored apart from `P-90`.
- Some rejections use loose wording, for example `UTM 44N` is reported as an unsupported system and `lat = "abc"` as out of range.

### 2.12 Phase II extensions (planned)

- Coordinate transformation between WGS84 and UTM (and other zones), so that records in either system are accepted.
- Real site polygons instead of rectangles; a map view of points and flags (with the chat interface).
- Anomaly analysis: points far from neighbours, elevation outliers per site.
- Survey-document retrieval (RAG) to cite the survey specification behind each rule.

### 2.13 References

1. BITS Pilani WILP, *Assignment 1, Phase I: Conversational AI System Design and Core Implementation*, Conversational AI (S1-26_AIMLCZG521), 2026.
2. SQLite documentation. https://www.sqlite.org/docs.html
3. Python documentation: `sqlite3`, DB-API 2.0 interface for SQLite databases. https://docs.python.org/3/library/sqlite3.html
4. Python documentation: `datetime.fromisoformat`. https://docs.python.org/3/library/datetime.html
5. pytest documentation. https://docs.pytest.org/
6. EPSG:4326 (WGS 84) and EPSG:32643 (WGS 84 / UTM zone 43N). https://epsg.io/4326, https://epsg.io/32643

## 3. Backend API and action layer

**Owner:** Dayashri D (2025AA05351), Member 3. **Depends on:** the data and rule engine (Jeevitha A). **Used by:** the dialogue manager (Sai Kumar T S) and the chat interface (Spoorthy N Kumar).

**Scope:** `src/api/` and `src/tools/`. Contract with examples: `docs/API_CONTRACT.md`.

### 3.1 Purpose and responsibilities

The backend sits between the chatbot and the database. It turns a request into an action, runs it, and reports the outcome with one of four honest labels.

**It does:**
- Expose one HTTP endpoint per action (validate, submit, simulate, request review, approve, hold, reject, and three lookups).
- Call the rule engine's `validate_record`, `save_point`, `update_status` and read functions. It never writes SQL.
- Label every outcome `SUCCESS`, `SIMULATED`, `PENDING APPROVAL` or `FAILED`, and report `SUCCESS` only when the database confirmed the write.
- Answer every request, errors included, in one reply shape (`ActionResult`).
- Log every request, and own the startup command (seed the database if missing, then serve).

**It does not:**
- Decide whether a record is valid. That is the rule engine's job.
- Interpret the user's text or choose which endpoint to call. That is the dialogue manager's job.
- Authenticate users. See section 4.11.

### 3.2 Architecture

```mermaid
%%{init: {"theme": "base", "themeVariables": {"primaryColor": "#e3f2fd", "primaryTextColor": "#263238", "primaryBorderColor": "#1565c0", "secondaryTextColor": "#263238", "tertiaryTextColor": "#263238", "textColor": "#263238", "titleColor": "#263238", "lineColor": "#607d8b", "edgeLabelBackground": "#ffffff", "clusterBkg": "#f3f5f6", "clusterBorder": "#607d8b"}}}%%
flowchart LR
    subgraph CHATG["Chat UI"]
        UI["Streamlit chat UI"]
    end
    subgraph DIALOGG["Dialogue"]
        DM["Dialogue manager<br/>LLM + conversation state"]
    end
    subgraph BACKG["Backend, one process"]
        API["FastAPI<br/>src/api"]
        ACT["Action layer<br/>src/tools"]
        subgraph RULESG["Rules and data - library in the same process"]
            RULES["Rule engine<br/>validator.py"]
            DBH["Database helpers<br/>db.py"]
        end
    end
    LLM["LLM provider API<br/>key in .env"]
    DB[("data/survey.db<br/>SQLite, synthetic")]

    UI -->|"user text"| DM
    DM -->|"bot reply"| UI
    DM -->|"HTTPS"| LLM
    DM -->|"HTTP + JSON"| API
    API -->|"ActionResult"| DM
    API --> ACT
    ACT --> RULES
    ACT --> DBH
    RULES --> DBH
    DBH -->|"sqlite3"| DB

    classDef chatC fill:#e3f2fd,stroke:#1565c0,color:#0d47a1
    classDef dialogC fill:#ede7f6,stroke:#5e35b1,color:#311b92
    classDef backC fill:#fff3e0,stroke:#e65100,color:#bf360c
    classDef rulesC fill:#e0f2f1,stroke:#00695c,color:#004d40
    classDef ext fill:#eceff1,stroke:#455a64,color:#263238
    class UI chatC
    class DM dialogC
    class API,ACT backC
    class RULES,DBH rulesC
    class LLM,DB ext
    style CHATG fill:#eef6fe,stroke:#1565c0,color:#263238
    style DIALOGG fill:#f4f0fb,stroke:#5e35b1,color:#263238
    style BACKG fill:#fff8ef,stroke:#e65100,color:#263238
    style RULESG fill:#edf7f6,stroke:#00695c,color:#263238
```

*Figure 3.1: System architecture. The user's text goes through the Streamlit UI to the dialogue manager, which uses the LLM to extract intent and fields. The manager calls the backend over HTTP. The backend calls rule engine inside the same Python process, and the rule engine reads or writes the SQLite file. The reply returns along the same path. The UI and dialogue manager run in the Streamlit process; the API and data/rule modules run in the backend process.*

The Streamlit process calls `src.dialogue.manager.handle_message` once per turn. The manager extracts the intent and uses the shared `src.api.client.ApiClient` to call this backend over HTTP; the manager does not access rule engine directly. The backend runs as one process started with `python -m src.api.main`. The rule engine is a library inside it, so there is no second server, no network hop to the database and no key needed for the backend.

### 3.3 Components

```mermaid
%%{init: {"theme": "base", "themeVariables": {"primaryColor": "#e3f2fd", "primaryTextColor": "#263238", "primaryBorderColor": "#1565c0", "secondaryTextColor": "#263238", "tertiaryTextColor": "#263238", "textColor": "#263238", "titleColor": "#263238", "lineColor": "#607d8b", "edgeLabelBackground": "#ffffff", "clusterBkg": "#f3f5f6", "clusterBorder": "#607d8b"}}}%%
flowchart TB
    REQ(["HTTP request"])

    subgraph HTTP["src/api"]
        APP["app.py<br/>routes, request models,<br/>logging, error handlers"]
    end

    subgraph TOOLS["src/tools - one file per action"]
        subgraph RO["Never write to the database"]
            VAL["validate.py<br/>check only"]
            SIM["simulate.py<br/>dry run"]
            LOOK["lookup.py<br/>get_point, search_points,<br/>point_log"]
        end
        subgraph WR["Can write to the database"]
            SUB["submit.py<br/>validate, then save"]
            RR["request_review.py<br/>validate, then save as<br/>PENDING_APPROVAL"]
            REV["review.py<br/>approve, hold, reject"]
        end
    end

    SHARED["labels.py, result.py, ids.py<br/>shared by every action"]
    RULESM["Rules and data<br/>validator.py (12 rules), db.py"]

    REQ --> APP
    APP --> RO
    APP --> WR
    SIM -. calls .-> VAL
    SUB -. calls .-> VAL
    RR -. calls .-> VAL
    RO --> RULESM
    WR -- reads and writes --> RULESM
    RO -.-> SHARED
    WR -.-> SHARED

    classDef http fill:#e3f2fd,stroke:#1565c0,color:#0d47a1
    classDef writes fill:#fff3e0,stroke:#e65100,color:#bf360c
    classDef readonly fill:#e8f5e9,stroke:#2e7d32,color:#1b5e20
    classDef shared fill:#eceff1,stroke:#455a64,color:#263238
    classDef rulesC fill:#e0f2f1,stroke:#00695c,color:#004d40
    class REQ,APP http
    class SUB,RR,REV writes
    class VAL,SIM,LOOK readonly
    class SHARED shared
    class RULESM rulesC
    style HTTP fill:#eef6fe,stroke:#1565c0,color:#263238
    style TOOLS fill:#f3f5f6,stroke:#455a64,color:#263238
    style RO fill:#eef8ef,stroke:#2e7d32,color:#263238
    style WR fill:#fff8ef,stroke:#e65100,color:#263238
```

*Figure 3.2: Backend components. The HTTP layer hands each request to one action. Submit, simulate and request review call validate first, so they can never disagree with it. Green actions never write to the database; orange actions can. Every action uses the shared labels, reply shape and ID cleanup, and reaches the data only through the rule engine.*

| File | Responsibility | Main functions |
|---|---|---|
| `src/api/app.py` | HTTP layer: routes, request models, request logging, error handlers | `create_app` |
| `src/api/main.py` | startup: seed the database if missing, then serve | `ensure_database`, `build_app`, `main` |
| `src/api/client.py` | shared HTTP client used by dialogue and UI code | `ApiClient`, `format_reply` |
| `src/tools/validate.py` | check a record with the rule engine; writes nothing | `validate` |
| `src/tools/submit.py` | validate, then save only if every rule passed | `submit` |
| `src/tools/simulate.py` | dry run of submit; labelled `SIMULATED`; never writes | `simulate` |
| `src/tools/request_review.py` | save a FLAGGED record as PENDING_APPROVAL; refuse duplicates, missing or unreadable data, and an unknown project, type or system, with the reason | `request_review` |
| `src/tools/review.py` | reviewer decisions on points waiting for review; approving re-checks the stored point first, and with no reviewer note the audit log records "no reason given" and the flags accepted | `approve`, `hold`, `reject` |
| `src/tools/lookup.py` | read-only: find, show and explain points (an ACCEPTED point's log reads as history); outage becomes FAILED | `get_point`, `search_points`, `point_log` |
| `src/tools/labels.py` | the four labels and the no-false-success rule | `Label`, `label_for_write` |
| `src/tools/result.py` | the one reply shape | `ActionResult` |
| `src/tools/ids.py` | point ID cleanup shared by the actions | `clean_point_id` |
| `src/tools/reviewable.py` | what a reviewer can take on: missing or unreadable data, or an unknown project, type or system, must be fixed first | `blocking_reason` |

*Table 3.1: Backend components and their responsibilities. About 600 lines in total, in files of 11 to 138 lines.*

### 3.4 User-to-response pipeline

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    box rgba(21,101,192,0.18) Chat UI
        participant UI as Chat UI
    end
    box rgba(94,53,177,0.18) Dialogue
        participant DM as Dialogue
    end
    box rgba(230,81,0,0.18) Backend
        participant API as Backend
    end
    box rgba(0,105,92,0.18) Rules and data
        participant R as Rules and database
    end

    U->>UI: types text
    UI->>DM: ChatService calls handle_message(session_id, text)
    DM->>DM: LLM extracts the intent and fields
    DM->>API: POST /submit with the record
    rect rgba(230,81,0,0.12)
        API->>API: Pydantic checks the body shape
        API->>R: validate_record()
        R-->>API: status and errors
        opt status is ACCEPTED
            API->>R: save_point()
            R-->>API: True or False
        end
        API->>API: label chosen from the write result
        API->>API: log one line
    end
    API-->>DM: ActionResult as JSON
    DM->>UI: bot wording, keeps result.record as state
    UI-->>U: bot reply
```

*Figure 3.3: One request from the user's text to the bot's reply. Steps 5 to 11 (the shaded band) are the backend. If step 5 fails the request is a 422 FAILED reply; if step 6 or 8 meets a database outage the reply is FAILED. Either way the reply has the same shape.*

| Step | What happens | Owner |
|---|---|---|
| 1-3 | User text reaches the dialogue manager, which extracts a record with the LLM | The chat interface and the dialogue manager |
| 4 | Dialogue manager calls the endpoint for the chosen action | The dialogue manager |
| 5 | Pydantic rejects a malformed body before any action runs | The backend |
| 6-7 | `validate()` calls the rule engine and wraps its result | The backend and the rule engine |
| 8-9 | Only an ACCEPTED record is saved; `save_point` returns True or False | The backend and the rule engine |
| 10 | Label is chosen from the write result alone, never from validation alone | The backend |
| 11 | One log line: endpoint, request (cut to 300 characters), status, label | The backend |
| 12-14 | Reply returns; the dialogue manager words it and keeps `record` as state | The dialogue manager and the chat interface |

*Table 3.2: Pipeline steps and who owns each.*

**Worked example (UC2, the P-90 control point).** Turn 1 sends the record without an elevation. The rules answer NEEDS_INFO with `missing_fields = ["elevation"]`, the label is empty, nothing is saved, and the bot asks only for the elevation. Turn 2 sends the returned `record` plus `elevation: 912.4`. The rules answer ACCEPTED, `save_point` returns True, and the reply is `SUCCESS: P-90 passed all checks and was saved.`

### 3.5 Action logic and labels

```mermaid
flowchart TD
    subgraph ENGINE["Rule engine result"]
        NI["NEEDS_INFO"]
        FL["FLAGGED"]
        ER["ERROR"]
        AC["ACCEPTED"]
    end
    subgraph ACTIONS["Action layer"]
        NI2("label: none<br/>ask for missing_fields<br/>nothing saved")
        FL2("label: none<br/>explain errors, ask for a fix<br/>nothing saved")
        ER2("label: FAILED<br/>database outage<br/>nothing saved")
        RR["POST /request-review"]
        SP["save_point as PENDING_APPROVAL"]
        SUBM["POST /submit"]
        SV["save_point as ACCEPTED"]
        SIMU["POST /simulate<br/>no write"]
        PA["PENDING APPROVAL"]
        OK["SUCCESS"]
        SM["SIMULATED"]
        BAD1["FAILED"]
        BAD2["FAILED"]
    end

    NI --> NI2
    FL --> FL2
    ER --> ER2
    FL2 -- user agrees --> RR
    RR --> SP
    SP -- True --> PA
    SP -- False --> BAD1
    AC --> SUBM
    AC --> SIMU
    SUBM --> SV
    SV -- True --> OK
    SV -- False --> BAD2
    SIMU --> SM

    classDef good fill:#d4edda,stroke:#2e7d32,color:#1b5e20
    classDef warn fill:#fff3cd,stroke:#b8860b,color:#5f4b00
    classDef bad fill:#f8d7da,stroke:#c62828,color:#7f1d1d
    class OK,SM good
    class PA warn
    class BAD1,BAD2,ER2 bad
```

*Figure 3.4: How an action turns the rule engine's result into a label. A label is only ever SUCCESS or PENDING APPROVAL after `save_point` returned True.*

| Rule-engine result | Action | Label | Saved? |
|---|---|---|---|
| ACCEPTED, write confirmed | `/submit` | `SUCCESS` | yes |
| ACCEPTED, write refused | `/submit` | `FAILED` | no |
| ACCEPTED, dry run | `/simulate` | `SIMULATED` | no |
| NEEDS_INFO | any record action | none (bot asks) | no |
| FLAGGED | `/submit`, `/validate` | none (bot explains) | no |
| FLAGGED, user agrees, write confirmed | `/request-review` | `PENDING APPROVAL` | yes |
| FLAGGED but the point already exists | `/request-review` | `FAILED`, with the reason | no |
| FLAGGED, but a required field is missing, a value is unreadable, or the project, type or system does not exist | `/request-review` | `FAILED`, with the reason | no |
| ERROR (database unavailable) | any | `FAILED` | no |
| Reviewer decision, update confirmed | `/approve`, `/hold`, `/reject` | `SUCCESS` | status changed |
| Reviewer decision on an unknown or already-decided point | `/approve`, `/hold`, `/reject` | `FAILED` | no |
| Approving a stored point with missing or unreadable data, or an unknown project, type or system | `/approve` | `FAILED` | no |

*Table 3.3: Actions, labels and what is saved. Points move through PENDING_APPROVAL, ON_HOLD, ACCEPTED and REJECTED as in the rule engine's status lifecycle (Figure 2.4). A rejected point can be corrected and submitted again.*

### 3.6 Error handling and "never fake success"

| What goes wrong | Layer that handles it | Result |
|---|---|---|
| Body is not JSON, wrong shape, empty ID, missing query | Pydantic and a 422 handler | 422, `FAILED`, logged as a warning without echoing the input |
| Unknown URL or wrong HTTP method | routing handler | 404 or 405, `FAILED`, same shape |
| Database missing or forced down (`SURVEY_FORCE_DB_FAILURE=1`) | The rule engine returns ERROR; lookups and reviewer actions catch `DatabaseUnavailable` | `FAILED`, nothing changed |
| `save_point` or `update_status` returns False | `label_for_write` | `FAILED`, never `SUCCESS` |
| Point already exists when sending to review | `request_review` | `FAILED` with the engine's reason; no write attempted |
| Missing or unreadable data, or an unknown project, type or system, when sending to review or approving | `request_review`, `approve` | `FAILED` with the reason; nothing saved or changed |
| Anything unexpected | catch-all handler | traceback logged, 500, `FAILED` |
| Seeding fails at startup | `ensure_database` | warning logged, server keeps running, replies say `FAILED` |

*Table 3.4: How the backend behaves when something goes wrong. In every case it reports the failure in the standard shape; it never crashes and never reports a save that did not happen.*

**Logging.** Every request writes one line: endpoint, input (at most 300 characters), validation status and label. `FAILED` results and rejected requests are logged as warnings, unexpected errors as errors with a traceback. `/health` is not logged, because probes would flood the log.

### 3.7 Technology decisions

| Need | Choice | Reason | Alternative and why not | Owner |
|---|---|---|---|---|
| Web framework | **FastAPI** | in the suggested stack; typed request models; automatic `/docs`; in-process test client | Flask: no built-in request validation. Django: far too heavy for a few endpoints | Backend |
| Server | **uvicorn** | the standard server for FastAPI; one command | gunicorn: more setup, no benefit here | Backend |
| Request checking | **Pydantic models** | a malformed body is rejected before any action runs | manual `if` checks in every route: repeated and easy to miss | Backend |
| Reply shape | **One dataclass, `ActionResult`** | the dialogue manager and UI need no special cases, even for errors | different shapes per endpoint, or HTTP errors for failures: callers would handle two formats | Backend |
| API style | **One endpoint per action** | each action is tested, logged and explained on its own; the LLM only chooses which to call | a single `/chat` endpoint: hides the logic, hard to test deterministically | Backend |
| Dry run | **Separate `/simulate` endpoint** | the caller says per request that nothing is saved | a server-wide dry-run switch: could leave the server silently not saving real data | Backend |
| Labels | **`Label` enum plus `label_for_write`** | one place guarantees that SUCCESS follows a confirmed write | label strings written in each action: easy to mark a failed save as success | Backend |
| Failure demo | **`SURVEY_FORCE_DB_FAILURE=1`** (from the rule engine) | the outage can be shown live and recovered by restarting | only mocking in tests: nothing to show in the video | Backend |
| Logging | **Python `logging`**, one line per request | no extra library; enough to trace a request | structured logging stack: too heavy for Phase I | Backend |
| Testing | **pytest** with FastAPI's test client | endpoints tested in-process, with a temporary database per test | live `curl` only: not repeatable | Backend |
| Startup | **Seed the database if missing** in `main.py` | one command works on a fresh clone | a manual seed step: easy to forget | Backend |
| Storage | **SQLite** | in the suggested stack; one file; standard library | PostgreSQL or MySQL: needs a server | Rule engine |
| Validation logic | **Plain Python rules**, thresholds in `config.py` | deterministic and unit-testable; the LLM cannot approve records | LLM judging validity: not repeatable | Rule engine |
| Synthetic data | **Seeded Python generator** (seed 42) | identical data on every machine | hand-made CSV: hard to keep consistent | Rule engine |
| LLM and extraction | **Gemini JSON extraction** (`gemini-3.5-flash-lite` by default); deterministic fake provider for tests | converts user language into constrained intent/field JSON; validation remains deterministic | handwritten parser only: too limited for free-form language | Dialogue |
| Dialogue state | **In-memory session state** keyed by `session_id`; `handle_message` routes through the backend's API client | supports clarification and correction without repeating earlier fields; keeps the rule engine behind the backend | stateless turns: loses multi-turn record context | Dialogue |
| Chat UI | **Streamlit** with a thin `ChatService` adapter that calls `handle_message`; API calls use the shared client | Python-native UI, persistent Streamlit session ID, and in-process `AppTest` | UI calling database or validation functions directly: bypasses the backend action boundary | Chat UI |

*Table 3.5: Combined technology decision table. The rule engine's rows are summarised from Table 2.4; dialogue and UI rows reflect the current implementation.*

## 4. Streamlit interface and conversation flow

**Owner:** Spoorthy N Kumar (2025AB05027), Member 4. **Scope:** `src/ui/` and the Streamlit-to-API user workflow. Related: `README.md`, `report/REPORT.md` (section 6.4).

### 4.1 Purpose and responsibilities

The chat interface provides the user-facing chat page for surveyors, reviewers, and project coordinators. A user can describe a survey point in natural language, respond to a clarification, correct a flagged field, look up a saved point, inspect a validation log, or request and record a review decision.

The interface presents the backend's result and manages the conversation around it. It does not decide whether coordinates or other survey values are valid and does not write directly to the database. Validation and persistence remain responsibilities of the backend and its rule/data modules.

#### In scope

- A Streamlit chat screen with field guidance, persona workflows, examples, API status, and a conversation transcript.
- Conversation state for an in-progress record and reviewer confirmation.
- Calls to the shared dialogue extractor and the FastAPI API using JSON over HTTP.
- Clear response labels and retry behavior that avoid claiming an unsuccessful write.
- Automated UI-service and end-to-end integration tests.

#### Out of scope

- Authentication or role-based authorization; personas are guidance, not access controls.
- Map display, coordinate conversion, survey-document retrieval, or advanced statistical anomaly analysis.
- Replacing the backend's deterministic validation rules or database.

### 4.2 Architecture and data flow

The Streamlit app and conversation service run in the UI process. The service uses the shared dialogue extractor to interpret a message, then uses `ApiClient` for backend actions. The FastAPI backend returns the action result; the service turns it into a clarification, explanation, or labeled response for the chat.

```mermaid
%%{init: {"theme": "base", "themeVariables": {"primaryColor": "#e3f2fd", "primaryTextColor": "#263238", "primaryBorderColor": "#1565c0", "secondaryTextColor": "#263238", "tertiaryTextColor": "#263238", "textColor": "#263238", "titleColor": "#263238", "lineColor": "#607d8b", "edgeLabelBackground": "#ffffff", "clusterBkg": "#f3f5f6", "clusterBorder": "#607d8b"}}}%%
flowchart TB
    USER(["Surveyor / reviewer / project coordinator"])

    subgraph UIP["UI process (conversation state lives in Streamlit session state, not SQLite)"]
        APP["Streamlit UI<br/>app.py<br/>guidance, personas, examples, chat"]
        SVC["ChatService<br/>service.py<br/>UI adapter, keeps manager session ID"]
        DM["Dialogue manager<br/>manager.py<br/>intent routing and context state"]
        EXT["Shared dialogue extractor<br/>src/dialogue"]
        CLI["ApiClient<br/>src/api/client.py"]
    end

    LLM["LLM provider<br/>optional, configured"]

    subgraph BEP["FastAPI backend"]
        ACT["Backend actions"]
        RE[("Rule engine and data<br/>SQLite survey database")]
    end

    USER -- "chat message" --> APP
    APP --> SVC
    SVC -- "handle_message(session_id, text)" --> DM
    DM -- "natural language" --> EXT
    EXT -. "optional configured LLM" .-> LLM
    DM -- "HTTP + JSON" --> CLI
    CLI -- "local backend URL" --> ACT
    ACT --> RE
    ACT -. "backend result, back through ApiClient and ChatService" .-> APP

    classDef chatC fill:#e3f2fd,stroke:#1565c0,color:#0d47a1
    classDef dialogC fill:#ede7f6,stroke:#5e35b1,color:#311b92
    classDef backC fill:#fff3e0,stroke:#e65100,color:#bf360c
    classDef rulesC fill:#e0f2f1,stroke:#00695c,color:#004d40
    classDef ext fill:#eceff1,stroke:#455a64,color:#263238
    class APP,SVC chatC
    class DM,EXT dialogC
    class ACT backC
    class RE rulesC
    class USER,CLI,LLM ext
    style UIP fill:#eef6fe,stroke:#1565c0,color:#263238
    style BEP fill:#fff8ef,stroke:#e65100,color:#263238
```

*Figure 4.1: UI architecture (blue: Streamlit page and service, purple: dialogue manager and extractor, orange: backend, teal: rules and data, grey: user, shared API client and LLM). The dialogue extractor is shared with the dialogue manager; it is called locally by the service. Backend actions and database validation remain behind the FastAPI boundary.*

`ChatService` calls `handle_message` once per user turn. The dialogue manager uses the configured extractor (Gemini by default) and sends data actions through the shared API client; it does not call the database or rule engine directly. Automated tests select the deterministic fake provider and route API calls through FastAPI's test client. The UI's backend URL defaults to `http://127.0.0.1:8000` and can be changed in the sidebar or through `SURVEY_API_URL`.

### 4.3 Components

| Component | Responsibility |
|---|---|
| `src/ui/app.py` | Configures the Streamlit page; displays field guidance, personas, examples, API health, and chat messages; stores the service and transcript in Streamlit session state. |
| `src/ui/service.py` | Thin adapter that keeps a session ID for the Streamlit conversation and passes each turn to the dialogue manager. |
| `src/dialogue/manager.py` | Extracts intents, owns multi-turn state, routes actions, requests reviewer confirmation, and turns API results into dialogue responses. |
| `src/dialogue/state.py` | Holds the in-memory record, errors, validation status, and pending review confirmation for each session ID. |
| `src/api/client.py` | Sends JSON requests to FastAPI using Python's standard-library HTTP client; normalizes responses and reports connection, HTTP, timeout, and invalid-JSON failures as `FAILED`. |
| `.streamlit/config.toml` | Defines the Streamlit theme. |
| `tests/test_e2e_ui_service.py` | Tests service behavior with a controlled API client. |
| `tests/test_e2e_ui_integration.py` | Exercises chat flows against the real FastAPI application and a temporary SQLite database; uses Streamlit `AppTest` for UI-level submissions. |

*Table 4.1: UI components.*

### 4.4 User experience

The page introduces the assistant's purpose and gives users practical ways to begin:

- **Field guidance** lists common record fields and coordinate-system-specific values.
- **Persona guidance** describes field-surveyor, reviewer/QA, and project-coordinator workflows. These descriptions do not grant or restrict permissions.
- **Start and follow-up guidance** shows a record submission, a missing-field reply, and point lookup examples.
- **Sidebar examples** include a complete record and a multi-turn example that intentionally omits elevation.
- **Backend status** reports whether the API is reachable.
- **Chat transcript** displays user turns and assistant responses. A new-conversation action clears the transcript and service state.

Users may provide a complete record in one message or let the assistant ask for missing details. Validation explanations identify fields to correct when the backend flags a record. The UI does not silently convert an API failure into a successful save.

### 4.5 Conversation state and transitions

`ChatService` is kept in `st.session_state`, so its session ID survives Streamlit reruns during a conversation. The dialogue manager uses that ID to retrieve the session state containing the current record, validation errors and status, and whether a yes/no review confirmation is pending. The visible transcript is stored separately as chat messages. Starting a new conversation or changing the backend URL removes the old manager session.

| Event | State behavior | User-facing behavior |
|---|---|---|
| Start a conversation | Empty record and no pending confirmation | User can submit a record or ask for a lookup. |
| Submit or clarify a record | Non-empty extracted values are merged into the current record. A different point ID starts a new record. | Service submits the merged record and displays the backend result. |
| Check only ("just check", "do not save") | Same merge, but the record is sent to the dry-run endpoint; the record stays in progress. | Reply is `SIMULATED` and says nothing was saved; "save it" then submits the same record. |
| Backend returns `NEEDS_INFO` | Keep the record and returned missing fields. | Ask for the first missing field; the next reply is merged into the same record. |
| Backend returns `FLAGGED` | Keep the record, validation status, and errors. | Explain the flagged details and invite correction. |
| Backend confirms `ACCEPTED` with `SUCCESS` | Clear the in-progress record. | Confirm the save and invite the user to check another point. |
| User requests review of a flagged record | Keep the record and mark confirmation as pending. | Ask explicitly for yes or no before sending it. |
| User confirms or cancels review | On yes, call the review-request endpoint; on no, clear the pending-confirmation flag without sending. | Report the backend result or confirm that no request was made. |
| API/database failure | Preserve the current record so it can be retried. | Show `FAILED`; do not claim that a save or review request succeeded. |
| Start a new conversation or change backend URL | Replace the service and clear chat messages. | Begin with a clean conversation. |

*Table 4.2: Conversation state transitions.*

Lookup intents do not replace the record being assembled. Reviewer approve, hold, and reject intents require a point reference and are sent to their corresponding backend actions.

### 4.6 Processing sequence

1. Streamlit receives a chat turn, adds it to the transcript, and calls `ChatService.send`.
2. `ChatService` calls `handle_message(session_id, text)` in the dialogue manager.
3. If a review confirmation is pending, the manager accepts a recognized yes/no response before processing another intent.
4. Otherwise, the manager calls the shared extractor with the message and current time.
5. The manager routes the extracted intent:
   - **Record:** merge fields and call `POST /submit`.
   - **Check only** ("just check", "do not save"): merge fields and call `POST /simulate`. The reply is `SIMULATED` and nothing is saved; the record stays in context, so "save it" submits it.
   - **Lookup:** call `GET /search`.
   - **Why flagged:** call `GET /points/{point_id}/log`.
   - **Send for review:** ask for confirmation, then call `POST /request-review` after yes.
   - **Review decision:** call `POST /approve`, `POST /hold`, or `POST /reject`.
6. `ApiClient` sends the request to FastAPI and normalizes its JSON result.
7. The manager decides whether to ask a follow-up, explain a flag, retain state for retry, or clear a completed record.
8. `ChatService` returns the manager's reply, which Streamlit renders in the transcript.

### 4.7 Backend interface

`ApiClient` uses JSON request and response bodies and a five-second default request timeout. It normalizes results to include `label`, `message`, `point_id`, `validation_status`, `errors`, `missing_fields`, `record`, and `data`. A label is displayed as a prefix (for example, `SUCCESS: ...`); responses without a label are shown as conversational text.

| User operation | Backend request |
|---|---|
| Show backend status | `GET /health` |
| Validate and save a survey record | `POST /submit` |
| Find a saved point | `GET /search?text=...` |
| Explain a point's validation history | `GET /points/{point_id}/log` |
| Request a reviewer decision | `POST /request-review` |
| Approve, hold, or reject a point | `POST /approve`, `POST /hold`, or `POST /reject` |

*Table 4.3: FastAPI operations used by the UI.*

The UI relies on the backend's action labels and validation result. It does not treat the presence of a locally assembled record as proof that the backend saved it.

### 4.8 Error handling and reliability

- An unavailable dialogue provider returns a `FAILED` response before an action is sent to the backend.
- Connection errors, timeouts, invalid JSON, and unsuccessful HTTP responses are surfaced as failures by `ApiClient`.
- A failed submission leaves the record in conversation state so a user can retry without re-entering every field.
- Successful record clearing is gated on an accepted validation status and a backend `SUCCESS` label. A review request clears the record only after the backend reports `PENDING APPROVAL` or `SUCCESS`.
- Health status is a connectivity indicator only. The UI notes that the database is checked when an action is submitted.

The backend remains authoritative for validation and persistence. A green connectivity indicator does not imply a submitted record passed validation or was saved.

### 4.9 Technology decisions

| Choice | Reason | Trade-off |
|---|---|---|
| Streamlit | Provides a Python-native chat UI suitable for the project's workflow and `AppTest` can exercise widgets in-process. | Not a custom production front end; reruns require conversation state to be kept in Streamlit session state. |
| Python `urllib` JSON client | Keeps the UI-to-API client small and avoids a separate HTTP dependency. | Request and response handling is implemented in the project client rather than delegated to a larger client library. |
| Dialogue manager separated from the page | Keeps intent routing and conversation transitions independently testable from Streamlit rendering; the UI adapter only connects the page to the manager. | Session state is in process memory and is not durable across a restart. |
| FastAPI backend boundary | Reuses the shared action, validation, and persistence implementation rather than duplicating business rules in the UI. | The backend must be running and reachable for actions that use saved data. |
| Deterministic fake extractor in tests | Makes integration scenarios repeatable and independent of credentials and external model availability. | Does not measure Gemini accuracy or free-text interpretation quality. |
| Streamlit `AppTest`, FastAPI `TestClient`, and temporary SQLite | Verifies the UI-to-service-to-real-route behavior without changing the project's working database. | In-process tests do not replace a live hosted demonstration or usability evaluation. |

*Table 4.4: UI technology choices.*

### 4.10 Verification strategy

The service tests use a controlled API client to cover individual conversation behaviors. Integration tests use `LLM_PROVIDER=fake`, a seeded temporary SQLite database, and the real FastAPI application through `TestClient`. Streamlit `AppTest` drives the chat widget for UI-level flows.

The scenarios cover:

- Complete WGS84 and UTM record submissions.
- Missing-field clarification followed by completion.
- Correction of a flagged coordinate.
- Rejection of a UTM zone inconsistent with its project.
- Unknown-project handling without saving.
- Explicit confirmation before a flagged record is sent for review, followed by a reviewer decision.
- Search and validation-log lookup.
- Database failure, retained conversation state, and successful retry.

These tests verify deterministic behavior and backend state changes. They do not claim model-quality, performance, or real-user usability results. Test commands and current setup instructions are in [README.md](../README.md) (sections 7, 8 and 10).

### 4.11 Limitations and future work

- The interface has no authentication or role enforcement; any user who can reach the backend can invoke reviewer actions.
- The offline fake extractor supports only a limited set of phrases and formats. Provider-backed extraction needs separate evaluation.
- Session conversation state is not persisted across browser sessions or process restarts.
- Coordinate transformation, map visualization, survey-document retrieval, and advanced anomaly analysis are not implemented in this module.
- `AppTest` does not replace the required live demonstration. Genuine BITS Prayogshala screenshots must be captured separately for the final report.

## 5. Dialogue manager and LLM access

**Owner:** Sai Kumar T S (2025AA05572), Member 1 and team coordinator. **Scope:** `src/dialogue/` (`llm.py`, `extractor.py`, `state.py`, `manager.py`, `replies.py`). **Depends on:** the backend API, through `src/api/client.py` (part 3). **Used by:** the Streamlit service `src/ui/service.py`, which calls `handle_message` (part 4).

### 5.1 Purpose and responsibilities

The dialogue manager turns a surveyor's sentence into a survey point record, keeps the record across turns, asks only for what is missing, and words the backend's answer. It calls `handle_message(session_id, text)` once per turn and returns `reply`, `status_label` and `record`.

**Key principle:** the language model only reads text. The rule engine decides whether a record is valid, and the backend decides whether it was saved. The reply says "saved" only when the backend label is `SUCCESS`.

It does not validate records, write to the database or authenticate users.

### 5.2 One turn inside the manager

```mermaid
%%{init: {"theme": "base", "themeVariables": {"primaryColor": "#e3f2fd", "primaryTextColor": "#263238", "primaryBorderColor": "#1565c0", "secondaryTextColor": "#263238", "tertiaryTextColor": "#263238", "textColor": "#263238", "titleColor": "#263238", "lineColor": "#607d8b", "edgeLabelBackground": "#ffffff", "clusterBkg": "#f3f5f6", "clusterBorder": "#607d8b"}}}%%
flowchart TB
    USER(["User message"])
    LLM["Gemini<br/>JSON output"]
    CLI["ApiClient<br/>src/api/client.py"]
    BE["FastAPI backend<br/>rules and database"]
    OUT(["reply, status_label, record"])

    subgraph DLG["src/dialogue"]
        HM["handle_message(session_id, text)<br/>manager.py"]
        PEND{"Review confirmation<br/>pending?"}
        YN["Handle the yes / no answer first<br/>manager.py"]
        EXT["extract(text, now)<br/>extractor.py"]
        MRG["state.merge(fields)<br/>empty values never overwrite<br/>state.py"]
        RT{"Route by intent<br/>manager.py"}
        REP["Wording and status label<br/>replies.py"]
    end

    USER --> HM --> PEND
    PEND -- "yes or no pending" --> YN --> CLI
    PEND -- "nothing pending" --> EXT
    EXT <-. "llm.py, optional" .-> LLM
    EXT -- "intent, point_ref, note, fields" --> MRG --> RT
    RT -- "backend action" --> CLI --> BE
    RT -- "out_of_scope: no backend call" --> REP
    BE -- "label, message, errors,<br/>missing_fields, record" --> REP --> OUT

    classDef dialogC fill:#ede7f6,stroke:#5e35b1,color:#311b92
    classDef backC fill:#fff3e0,stroke:#e65100,color:#bf360c
    classDef ext fill:#eceff1,stroke:#455a64,color:#263238
    class HM,PEND,YN,EXT,MRG,RT,REP dialogC
    class BE backC
    class USER,OUT,CLI,LLM ext
    style DLG fill:#f6f2fb,stroke:#5e35b1,color:#263238
```

*Figure 5.1: One turn inside the dialogue manager (purple: `src/dialogue`, orange: backend, grey: user, shared API client and the model provider). The numbered sequence of the same turn is in section 4.6; where the manager sits in the system is Figure 3.1 and Figure 4.1.*

### 5.3 Components

| File | Responsibility |
|---|---|
| `llm.py` | Calls Gemini over HTTPS (standard library only) and reads `.env`. Each call has a 20 s timeout; transient errors (429, 503, timeout) are retried up to three tries, 1.5 s apart. Raises `LLMError` when the model is unavailable. |
| `extractor.py` | Prompts the model for JSON: one of nine intents (`record`, `check_only`, `lookup`, `why_flagged`, `send_for_review`, `review_approve`, `review_reject`, `review_hold`, `out_of_scope`) and only the fields the user stated. The prompt tells the model to leave `coord_system` empty unless the user names it, and to write "p 95" as `P-95`. "Today" and times are resolved with the current survey time (`src/clock.py`). With `LLM_PROVIDER=fake` a deterministic regex extractor replaces the model, for tests and offline demos. |
| `state.py` | `SessionState` per session ID: surveyor, record, errors, validation status, pending review confirmation. `merge`, `clear_record`, `get_session`, `clear_session`. |
| `manager.py` | Intent routing, multi-turn logic, review confirmation, a dry run for check-only turns, and the calls to the backend. |
| `replies.py` | Status labels and reply wording: the missing-field question, the flag explanation, saved, not saved, simulated, outage, model unavailable, and the help text. |

*Table 5.1: Dialogue components.*

### 5.4 State and intents

The state transitions are Table 4.2 (section 4.5), and the intents with the backend call each one triggers are in section 4.6. Part 5 does not repeat them. What they rely on:

- State is kept in process memory, keyed by session ID. Different sessions never share state.
- `merge` never lets an empty value overwrite a stored one. A message with a different point ID starts a fresh record and keeps the surveyor.
- A message that is only a number with an optional unit (for example "912.4 m") is treated as a record intent that sets the elevation, so a one-word answer to a clarification question is merged into the open record.
- An unrelated message is `out_of_scope`: no backend call, and an `INFO` reply that says what the bot can do.

### 5.5 Model choice and reproducibility

| Item | Value |
|---|---|
| Provider and model | Google Gemini, `gemini-3.5-flash-lite` (configurable with `GEMINI_MODEL`) |
| Temperature | 0.0 |
| Max output tokens | 512 |
| Output format | JSON (`responseMimeType: application/json`) |
| Call method | HTTPS with the Python standard library; 20 s timeout; three tries per call |
| Key | `GEMINI_API_KEY` in `.env`, never committed; placeholder in `.env.example` |
| Offline mode | `LLM_PROVIDER=fake` selects a deterministic regex extractor for tests |
| Tested on | Python 3.14 (Codespaces) and Python 3.12 (BITS Prayogshala) |

*Table 5.2: Language-model settings.*

Gemini was chosen because it is hosted (no GPU needed), supports JSON output and has a free tier suitable for a demo. Temperature 0 keeps extraction repeatable. The model name is configurable because a first choice (`gemini-2.5-flash`) was retired for new users.

### 5.6 Response labels

The backend returns `SUCCESS`, `SIMULATED`, `PENDING APPROVAL` or `FAILED` (section 3.5). The dialogue manager adds `NEEDS INFO`, `FLAGGED` and `INFO` for turns where nothing is saved. `SIMULATED` is used for check-only turns ("just check", "do not save"): the reply says nothing was saved and keeps the record, so "save it" submits it. The bot never shows `SUCCESS` or "saved" unless the backend label is `SUCCESS`.

### 5.7 Error handling

| Situation | Behaviour |
|---|---|
| Model unavailable, bad key, or timeout (after three tries) | `FAILED`, "the language model is unavailable"; nothing is sent to the backend or saved |
| Backend unreachable | `FAILED`, "The backend is unavailable. Nothing was saved."; the record is kept for a retry |
| Database outage (`SURVEY_FORCE_DB_FAILURE=1`) | `FAILED` from the backend, shown as is |
| Unrelated message | `INFO` reply listing what the bot can do |
| Unusual phrasing misread by the model | The rule engine still checks every record, so a misread cannot cause a false save |

*Table 5.3: Failure behaviour of the dialogue manager. The UI-side view is section 4.8.*

### 5.8 Verification

- `tests/test_dialogue.py` (14 tests) runs offline with the fake provider and the API test client.
- `tests/test_extraction_eval.py` (10 tests) and `src/evaluation/` score the extractor against 34 labelled messages. The offline extractor gets 23 of 34 exactly right and the right intent in 29 of 34. Gemini, over 102 calls, got 94 exactly right with the original prompt (3 wrong values, 4 invented fields) and 101 of 102 after a two-line prompt fix (0 wrong, 0 invented, 1 failed call from an HTTP 503). The same prompt on BITS Prayogshala (Linux, Python 3.13.9) got all 102 exactly right, with no wrong or invented field and no failed call. The runs are in `evidence/extraction_eval/`.
- The whole suite is 231 tests without the Streamlit integration tests and 249 with them (`README.md`, section 10).
- Live checks with the real model on BITS Prayogshala: use cases UC1 to UC5, a backend outage and recovery; the screenshots are `evidence/app_01_*.png` to `evidence/app_07_*.png`.

### 5.9 Limitations and future work

- Session state is in memory and is lost on restart.
- Extraction depends on the model and can misread unusual phrasing (retries and the rule engine limit the damage). The evaluation covers 34 messages; it is not a large benchmark.
- "Today" and times are read in the survey time zone (India time by default, `SURVEY_TIMEZONE`), not the zone of the machine (`src/clock.py`).
- Reviewer actions are not access-controlled in Phase I.
- Phase II: persistent sessions, a larger extraction evaluation set, and role-based review.
