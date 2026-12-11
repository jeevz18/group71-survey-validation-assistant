<!--
HOW TO BUILD THE PDF  (output name: Group_71_A1_PhaseI_Report.pdf, saved in report/)

  Needs Python, Chrome or Edge, and an internet connection (for the Mermaid diagrams). No Node, pandoc or LaTeX.
    pip install -r report/requirements-report.txt
    python report/finalize.py --stream "<Stream URL>" --times <m1 mm:ss-mm:ss> <m2> <m3> <m4>
    python report/build_pdf.py
  finalize.py fills the Stream link and the four video timestamps here, in CONTRIBUTIONS.md and in
  STREAM_LINK.txt. build_pdf.py lists any "[TO FILL" left and shows it highlighted yellow in the PDF.
  If the automatic print fails, open report/report.html in the browser and print it to PDF.

BEFORE BUILDING, search this file for "TO FILL" and fill every one (they show in bold):
  - Stream link and video timestamps (mm:ss) for all four members (signatures done 11 Dec)
  - (done 10 Dec) tests/test_e2e_ui_integration.py re-run with Streamlit 1.54.0: all 18 pass, 247 in the whole suite
  - Everyone: read section 8.8 and the two prompt lines added in src/dialogue/extractor.py (Sai owns that file)
  - After the last merge: add the merge commit IDs, then tag the repository assignment-1
Delete this comment block before exporting if the tool prints comments.
-->

# Geospatial Land-Survey Field-Record Validation Assistant

**Technical report: Assignment 1, Phase I (System Design and Core Implementation)**

Conversational AI (S1-26_AIMLCZG521), BITS Pilani WILP

**Group 71**

| Member | Name | Registration No. | Module |
|---|---|---|---|
| 1 | Sai Kumar T S | 2025AA05572 | LLM integration and dialogue management |
| 2 (Coordinator) | Jeevitha A | 2025AA05523 | Synthetic data and rule engine |
| 3 | Dayashri D | 2025AA05351 | Backend API and action layer |
| 4 | Spoorthy N Kumar | 2025AB05027 | Chat UI, testing and evaluation |

*Table 1: the four members, their registration numbers and the module each one owns.*

- **GitHub repository:** https://github.com/jeevz18/group71-survey-validation-assistant (tag `assignment-1`)
- **Microsoft Stream video:** https://wilpbitspilaniacin0-my.sharepoint.com/:v:/g/personal/2025aa05523_wilp_bits-pilani_ac_in/IQD5oZSlCdYBSpWIdnAm4x9NAYNQSdWWf37PKoMv5wfLzxw?e=aStXQP&nav=eyJyZWZlcnJhbEluZm8iOnsicmVmZXJyYWxBcHAiOiJTdHJlYW1XZWJBcHAiLCJyZWZlcnJhbFZpZXciOiJTaGFyZURpYWxvZy1MaW5rIiwicmVmZXJyYWxBcHBQbGF0Zm9ybSI6IldlYiIsInJlZmVycmFsTW9kZSI6InZpZXcifX0%3D
- **Date:** 11 December 2026

<div style="page-break-after: always;"></div>

## 1. Abstract

Field surveyors record survey points: an ID, a project, a point type, coordinates, an elevation, a time, a surveyor and an instrument. Mistakes in these records, such as a missing elevation, a point outside the site or an impossible time, are usually found days later, when the crew may have to return to site. This project is a conversational assistant that checks a record while the surveyor is still on site.

The surveyor types a record in plain language. A language model (Google Gemini, `gemini-3.5-flash-lite`) only turns the text into fields; it never decides whether a record is valid. Twelve deterministic rules over a SQLite database make that decision, so the same record always gets the same answer and every rejection names a rule and a reason. A FastAPI backend with 11 endpoints acts on the result and labels every outcome `SUCCESS`, `SIMULATED`, `PENDING APPROVAL` or `FAILED`; it reports `SUCCESS` only after the database confirms the write. A dialogue manager and a Streamlit chat page keep the conversation state, ask only for what is missing, explain why a record was flagged, and route flagged records to a reviewer.

Phase I runs locally on synthetic data. All 14 planted test cases give the expected result, the 231 automated tests pass, and no test found a reply that said "saved" without a confirmed write. The real language model was also measured on 34 test messages: 94 of 102 answers were exactly right with the first prompt and 101 of 102 after a two-line fix that the measurement led to (the same messages were used for both, so the second figure is optimistic; section 8.8). A repeat of the fixed prompt on BITS Prayogshala got 102 of 102. The system does not convert coordinate systems, draw maps or read documents; these and the other limitations are listed in section 9.

## 2. Approved problem and five use cases

### 2.1 Problem definition

**Title:** Geospatial Land-Survey Field-Record Validation Assistant. **Domain:** land surveying, geospatial data quality.

**Real-world problem.** Surveyors record survey points on site. These records often contain errors: a missing elevation on a control point, coordinates in the wrong coordinate system, a mistyped latitude, a point outside the site, a time outside the project period, or the same point submitted twice. Office reviewers usually find these errors days later, and the crew may have to return to site. The checks are manual and not applied consistently.

**Target users.** Field surveyors, who submit records; office reviewers (QA), who approve or reject flagged records; and project coordinators.

**Expected benefits.** Errors are caught at submission time. Every record is checked by the same rules, and every rejection gives a clear reason. Reviewers only handle records that need human judgement.

**Boundaries (not in Phase I).**

- Only synthetic data: no real survey, location or personal data.
- Two coordinate systems only: WGS84 (latitude and longitude) and UTM zone 43. Other systems are rejected, not converted.
- No conversion between coordinate systems, no map display and no document retrieval. These are planned for Phase II.
- No connection to real instruments or GIS systems. Saving writes only to a local SQLite database.
- The language model only interprets the user's text. It never decides whether a record is valid.

**Data safety.** All projects, site names, point IDs, coordinates, elevations, surveyor codes (`S-01`...) and instrument codes are synthetic. They are generated by `src/data/seed.py` with a fixed random seed (42). The coordinates are arbitrary values chosen to look realistic and describe no real survey. No personal data or credentials are used, and the generated database file is not committed. The backend stores nothing of its own, and its request log holds only these synthetic records, cut to 300 characters.

### 2.2 The five use cases

| | Scenario | Example input | Expected behaviour and success criteria | Linked tests |
|---|---|---|---|---|
| UC1 | Complete valid record | "Submit topo point P-91 for PRJ-01, WGS84, lat 13.045, lon 77.596, elevation 905.2, 9:15 today, surveyor S-03." | Saved in one turn, no unnecessary questions, label `SUCCESS` | TC-01, TC-02 |
| UC2 | Missing field, multi-turn | "Submit control point P-90 ... 10:32 today, surveyor S-03, instrument GNSS-R1." then "912.4 m." | Asks only for the elevation, keeps every other field, saves after turn 2; the user never repeats details | TC-03 |
| UC3 | Flagged, then corrected | "Boundary point P-95 ... lat 13.20 ..." then "Sorry, latitude is 13.045." | Turn 1 never says "saved" and names the rule (`OUTSIDE_SITE`) and field; turn 2 is accepted without re-entering other fields | TC-09 (also TC-06, TC-08) |
| UC4 | Lookup and "why" | "Show me P71." then "Why was P-81 flagged?" | Finds P-71 despite the missing hyphen; the reason comes from the validation log, not from the LLM | `tests/backend/test_backend_lookup.py` |
| UC5 | Flagged, reviewed, decided | "Topo point P-96 ... elevation 12000 ..." then "send it to the reviewer", then the reviewer rejects it | Asks before sending; `PENDING APPROVAL`, then the status change is logged | TC-13; `tests/backend/test_backend_request_review.py`, `tests/backend/test_backend_review.py` |

*Table 2: the five use cases with example input, expected behaviour and success criteria. TC-nn are rule-engine test cases in `tests/fixtures/test_cases.json`.*

An additional negative scenario is the database outage: the reply is `FAILED` and nothing is saved (transcript in section 7). A further capability, a check-only request ("just check, do not save"), runs a dry run and is also shown in section 7.

## 3. Requirements and objectives

### 3.1 Functional requirements

The rule engine's requirements are numbered FR1 to FR13. Each module also has responsibilities set in the team plan.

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

*Table 3: functional requirements of the data and rule engine, and where each is implemented.*

Responsibilities of the other modules:

- **Backend and actions:** FastAPI endpoints that call the rule engine's `validate_record()` and `save_point()`; label every action result `SUCCESS`, `SIMULATED`, `FAILED` or `PENDING APPROVAL`; handle failures without crashing and never report false success; log every request.
- **Dialogue manager:** extract the intent and the record fields with the language model; ask clarification questions from the rule engine's `missing_fields`; keep the conversation context so the user never repeats information.
- **Interface and evaluation:** a Streamlit chat page that calls the backend; the end-to-end test table; the evaluation metrics; evidence and transcripts.

### 3.2 Measurable objectives and evaluation metrics

| Metric | Why it matters | Target | How to measure | Result |
|---|---|---|---|---|
| Rule accuracy | the rules must reproduce known cases | 14 of 14 planted cases | `python -m src.rules.demo` after seeding (section 5.4) | 14 PASS, 0 mismatch |
| Rule coverage | every rule must be exercised | 12 of 12 rules triggered | `tests/fixtures/test_cases.json` (rule engine report) | 12 of 12 |
| False-success count | a user must never be told "saved" when it was not | 0 | forced-failure tests; deliberately removing the safeguard must break them | 0; the break makes 4 tests fail |
| Clarification | missing information is asked for, not rejected | every incomplete record gives `NEEDS_INFO` with the field names | TC-03 and the multi-turn test | met |
| Extraction accuracy (real model) | a wrong or invented field would corrupt a record | no wrong or invented field | `python -m src.evaluation.extraction_eval --provider gemini --repeats 3 --pace 5` on 34 messages (section 10) | original prompt: 94 of 102 exactly right, 3 wrong values, 4 invented fields; after a two-line prompt fix: 101 of 102 (the one miss was an HTTP 503 from the service); the same prompt on BITS Prayogshala: 102 of 102, no failed call |
| Validation time | validation must not slow the chat | under 50 ms per record | average of 10 runs over the 14 planted cases | 1.8 ms (development laptop, rule engine report) |
| Automated tests | the build must stay green | all pass | `python -m pytest -q tests --ignore=tests/test_e2e_ui_integration.py` | 231 of 231 |

*Table 4: the metrics, why each was chosen, how each is measured and the result. Validation time was measured by Jeevitha on a development laptop.*

## 4. Architecture and data flow

### 4.1 System overview

The user's text goes through the Streamlit page to the dialogue manager, which uses the language model to extract the intent and the fields. The dialogue manager calls the backend over HTTP. The backend runs one action per request and calls the rule engine and the database helpers in the same Python process. The reply returns along the same path. The dialogue manager never touches the database; the backend is the only layer that saves.

```mermaid
%%{init: {"theme": "base", "themeVariables": {"primaryColor": "#e3f2fd", "primaryTextColor": "#263238", "primaryBorderColor": "#1565c0", "secondaryTextColor": "#263238", "tertiaryTextColor": "#263238", "textColor": "#263238", "titleColor": "#263238", "lineColor": "#607d8b", "edgeLabelBackground": "#ffffff", "clusterBkg": "#f3f5f6", "clusterBorder": "#607d8b"}}}%%
flowchart LR
    U["Surveyor / reviewer"] --> UI["Streamlit chat UI<br/>src/ui"]
    UI --> DM["Dialogue manager<br/>src/dialogue"]
    DM -. "extract fields" .-> LLM["Gemini, or the offline fake extractor"]
    DM -- "HTTP, JSON" --> API["FastAPI backend and actions<br/>src/api, src/tools"]
    API --> RE["Rule engine<br/>src/rules"]
    API --> DB[("SQLite survey.db<br/>src/data")]
    RE --> DB

    classDef chatC fill:#e3f2fd,stroke:#1565c0,color:#0d47a1
    classDef dialogC fill:#ede7f6,stroke:#5e35b1,color:#311b92
    classDef backC fill:#fff3e0,stroke:#e65100,color:#bf360c
    classDef rulesC fill:#e0f2f1,stroke:#00695c,color:#004d40
    classDef ext fill:#eceff1,stroke:#455a64,color:#263238
    class UI chatC
    class DM dialogC
    class API backC
    class RE rulesC
    class U,LLM,DB ext
```

*Figure 1: the four modules (blue: chat UI, purple: dialogue, orange: backend, teal: rule engine, grey: user, LLM and database). The dialogue manager never touches the database; the backend is the only layer that saves.*

| Module | Role |
|---|---|
| Dialogue | extracts a record from the user's text with the LLM, keeps the conversation state, calls the backend, words the reply |
| Data and rules | synthetic database and the deterministic validation rules (the only place that decides validity) |
| Backend and actions | 11 HTTP endpoints; one action per request (validate, submit, simulate, request review, approve, hold, reject, look up); one reply shape; the label comes from the write result |
| UI and evaluation | Streamlit chat page and the end-to-end tests |

*Table 5: module responsibilities.*

### 4.2 Data model and state persistence

The rule engine keeps four tables in one SQLite file. Conversation state is not stored in SQLite: it lives in the dialogue manager's session (section 4.8).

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

*Figure 2: The SQLite data model. A project has many survey points (1 to many). `required_fields` lists the extra fields each point type needs. `validation_log` keeps every rule failure and status change for a point. PK = primary key.*

| Table | Purpose | Key columns |
|---|---|---|
| `projects` | One row per survey site | `project_id` (PK), `site_name`, `coord_system` (WGS84/UTM), `utm_zone`, site boundary box `min_x..max_y`, `start_date`, `end_date` |
| `required_fields` | Extra fields needed per point type | (`point_type`, `field_name`) PK. For example, control needs elevation and instrument. |
| `survey_points` | Every submitted point and its status | `point_id` (PK), project, type, coordinates (lat/lon or easting/northing/zone), elevation, `observed_at`, surveyor, instrument, `status`, `created_at` |
| `validation_log` | Audit trail of every rule failure and status change | `log_id`, `point_id`, `rule`, `field`, `message`, `status`, `checked_at` |

*Table 6: the four database tables (`src/data/schema.sql`).*

Statuses: `ACCEPTED`, `FLAGGED` and `NEEDS_INFO` come from validation; `PENDING_APPROVAL`, `ON_HOLD` and `REJECTED` are set by the backend's reviewer actions. The site boundary is stored in the project's own coordinate system (degrees for WGS84, metres for UTM), so no coordinate conversion is needed in Phase I. Every failure is written to `validation_log`, so the bot can answer "why was P-81 flagged?" from the log and not from the language model.

### 4.3 Input preprocessing and the twelve rules

`validate_record` first cleans the input (case and spelling variants such as `wgs84` or `p-17`, and timestamps with a time zone), then runs the twelve rules and combines the results into one status.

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

*Figure 3: How `validate_record` processes one record. The input is cleaned first (preprocessing), then the 12 rules run (application logic), and the results are combined into one status (blue: preprocessing, teal: rules, green, yellow and red: the result, orange: what is returned).*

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

*Table 7: the twelve validation rules. All thresholds are in `src/rules/config.py`.*

### 4.4 Status lifecycle of a saved point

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

*Figure 4: The statuses a point passes through once it is saved (blue: not saved yet, green: accepted, yellow: waiting for a reviewer, orange: on hold, red: rejected). Validation alone never saves a point as `FLAGGED` or `NEEDS_INFO`: the user is asked or told why, and the record stays unsaved until it passes (`submit`) or a reviewer is asked (`request review`). A reviewer can approve, hold or reject a pending point, and approve or reject a held one. A rejected point is not final: the corrected record replaces it.*

### 4.5 Backend components and API

Eleven endpoints turn the dialogue manager's requests into actions. Every reply, errors included, has the same shape: `label`, `message`, `point_id`, `validation_status`, `errors`, `missing_fields`, `record` and `data`. Bad requests, unknown URLs and crashes also come back in this shape, as `FAILED`. The full contract with real example replies is in `docs/API_CONTRACT.md`.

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

*Figure 5: Backend components. The HTTP layer hands each request to one action. Submit, simulate and request review call validate first, so they can never disagree with it. Green actions never write to the database; orange actions can. Every action uses the shared labels, reply shape and ID cleanup, and reaches the data only through the rule engine.*

| Action | Endpoint | Can it write? |
|---|---|---|
| Check a record | `POST /validate` | no |
| Save a record | `POST /submit` | yes, only if every rule passed |
| Dry run | `POST /simulate` | no (labelled `SIMULATED`) |
| Send a flagged record to a reviewer | `POST /request-review` | yes (`PENDING APPROVAL`) |
| Reviewer decision | `POST /approve`, `/hold`, `/reject` | yes (status change) |
| Find, show and explain points | `GET /search`, `/points/{id}`, `/points/{id}/log` | no |
| Is the server up | `GET /health` | no |

*Table 8: the 11 backend endpoints.*

### 4.6 User-to-response pipeline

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

*Figure 6: One request from the user's text to the bot's reply. Steps 5 to 11 (the shaded band) are the backend. If step 5 fails the request is a 422 FAILED reply; if step 6 or 8 meets a database outage the reply is FAILED. Either way the reply has the same shape.*

### 4.7 Actions and the four labels

An action never decides the label from validation alone. It validates, writes, and then labels from the result of the write. A failed write can therefore never be labelled `SUCCESS`.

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

*Figure 7: How an action turns the rule engine's result into a label. A label is only ever SUCCESS or PENDING APPROVAL after `save_point` returned True.*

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

*Table 9: actions, labels and what is saved.*

### 4.8 Dialogue state and context design

The dialogue manager keeps one session state per chat: the record being built, the last rule errors, the validation status, the surveyor (remembered for the whole session) and whether a yes or no answer is pending. Each turn, newly extracted values are merged into the record, so the user never repeats earlier answers; a different point ID starts a new record. The Streamlit page keeps the session ID in `st.session_state`, so the state survives page reruns.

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

*Table 10: conversation state transitions.*

### 4.9 Interface architecture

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

*Figure 8: UI architecture (blue: Streamlit page and service, purple: dialogue manager and extractor, orange: backend, teal: rules and data, grey: user, shared API client and LLM). The dialogue extractor is shared with the dialogue manager; it is called locally by the service. Backend actions and database validation remain behind the FastAPI boundary.*

## 5. Design choices

### 5.1 Technology decisions and trade-offs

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

*Table 11: combined technology decision table for all four modules, with the alternatives considered.*

### 5.2 Design choices by module

Rule engine and data:

- **Rules in plain Python, thresholds in `config.py`:** every decision can be explained and tested; the LLM never decides validity.
- **`NEEDS_INFO` versus `FLAGGED`:** missing information is a question for the user, not an error, so the chatbot can ask instead of rejecting.
- **Boundary check only after coordinates are valid:** avoids reporting one bad value twice.
- **`save_point()` returns `False` instead of crashing on duplicates:** the backend can then honestly report `FAILED`.
- **Fixed random seed and fixed test time:** the same data and the same test results on every machine.
- **Never crash, never fake success:** a missing or broken database gives status `ERROR` (or `False` from `save_point`), never a crash, and no empty database is silently created.
- **Corrections allowed:** a point that was `FLAGGED` or `NEEDS_INFO` can be resubmitted; only `ACCEPTED`, `PENDING_APPROVAL` or `ON_HOLD` points count as duplicates.
- **Input cleaning:** case and spelling variants from the chat (`wgs84`, `Control`, `p-17`) and timezones in timestamps are normalised before the rules run.

Backend:

- **Success only after a confirmed write:** the label comes from whether `save_point` returned `True`, never from validation alone, so the bot cannot say "saved" when nothing was saved.
- **One reply shape for everything:** the dialogue manager and the UI need no special cases, even for bad requests, unknown URLs and crashes (those come back as `FAILED`).
- **One endpoint per action:** each action is tested, logged and explained on its own; the LLM only chooses which one to call.
- **Dry run is its own endpoint (`/simulate`):** a hidden server-wide switch could leave the server silently not saving real data.
- **The backend never judges validity:** the rule engine decides; the actions only act on its result.
- **A reviewer only judges readable values:** a flagged record that also has missing or unreadable data, or an unknown project, point type or coordinate system, is refused with `FAILED` before it can be sent for review or approved. Plausibility flags (for example an elevation of 12000 m) stay reviewable.
- **Every request is logged:** one line with the endpoint, the input (cut to 300 characters), the status and the label. Failures are logged as warnings.

Dialogue and interface:

- **The language model only extracts:** it returns one JSON object (intent, point reference, reviewer note and the fields the user actually stated). It is told never to guess a value. Validity stays with the rules.
- **Temperature 0.0 and a retry:** extraction is as repeatable as the model allows, and a transient model error is retried up to three times before the bot replies `FAILED` and saves nothing.
- **An offline extractor for tests:** `LLM_PROVIDER=fake` selects a regex extractor, so the whole system can be tested without a key or network. It covers a limited set of phrases.
- **Ask for one missing field at a time:** a record with missing fields gets a question for the first one, and the answer is merged into the same record.
- **Confirm before sending to a reviewer:** the bot asks for an explicit yes or no first.
- **Check-only requests are dry runs:** "just check, do not save" is sent to `/simulate`, the reply is `SIMULATED`, and the record stays in progress so "save it" submits it without repeating anything.
- **One configured time zone:** "now" and timestamps with an offset are read in India time (`Asia/Kolkata`, overridable with `SURVEY_TIMEZONE`), not in the zone of the machine running the app (`src/clock.py`).
- **The record survives a failure:** after a backend failure the record is kept so the user can retry.

### 5.3 Deployment, security and privacy

- **Deployment:** Phase I runs locally as two processes: the backend (uvicorn, port 8000) and the Streamlit page (port 8501), with one SQLite file built by the seed step. It was run on macOS and on Linux (BITS Prayogshala). This needs nothing to host and anyone can reproduce it with the commands in section 5.4. The trade-offs are that there is no authentication or TLS, SQLite allows one writer at a time, and it is not meant for many simultaneous users. There are no containers, CI/CD or hosted deployment in Phase I.
- **Secrets:** the Gemini key is read from `.env`, which git ignores; `.env.example` holds only a placeholder. The user's typed text goes to Gemini over HTTPS for field extraction and nothing else. With `LLM_PROVIDER=fake` nothing leaves the machine.
- **Access control:** none in Phase I. The personas in the interface are guidance, and the reviewer endpoints have no login or role checks. The backend listens on `127.0.0.1` by default.
- **Input safety:** FastAPI checks the shape of every request, and user-supplied values reach SQL only as query parameters.
- **Data:** all data is synthetic (section 2.1).

### 5.4 Reproducibility and how to run it

| Item | Value |
|---|---|
| Language model | `gemini-3.5-flash-lite`, hosted (no local model, so no quantization or local inference framework) |
| Model access | Gemini REST API (`generateContent`) called with Python's `urllib`; temperature 0.0, maximum output tokens 512, timeout 20 s, up to 3 attempts with a 1.5 s wait, only on transient errors |
| Batch size | 1: one extraction request per chat message |
| Libraries | fastapi 0.165.1, uvicorn 0.55.0, httpx2 2.18.0, pytest 9.2.0, streamlit 1.54.0 (`requirements.txt`); SQLite from the Python standard library |
| Python | 3.14.6 on macOS; 3.12.3 and 3.13.9 on Linux (BITS Prayogshala) |
| Data | synthetic, generated with a fixed random seed by `python -m src.data.seed`: 2 projects, 31 valid points, 3 example problem points, 14 planted test cases |
| Test workload | the 231 automated tests, the 14 planted cases in `tests/fixtures/test_cases.json`, the five use cases, and 34 extraction messages in `tests/fixtures/extraction_cases.json` (3 repeats each) |
| Model measurement | `python -m src.evaluation.extraction_eval`: intent, field recall and precision, invented fields, repeatability and latency per call; raw logs in `evidence/extraction_eval/`. Token use is not measured. |
| Measurement | tests with `pytest`; rule accuracy with `python -m src.rules.demo`; validation time as the average of 10 runs over the 14 planted cases |

*Table 12: what is needed to repeat the results.*

Python 3.11 or newer is required. Rule-engine timings were measured by Jeevitha on Python 3.13.9. Setup and run (macOS or Linux; Windows PowerShell commands are in `README.md`, section 7):

```bash
python3 -m venv .venv && source .venv/bin/activate
python -m pip install -r requirements.txt
python -m src.api.main --port 8000                 # terminal 1: the backend (seeds the database if missing)
LLM_PROVIDER=fake python -m streamlit run src/ui/app.py   # terminal 2: the chat page, offline extractor
python -m pytest -q tests --ignore=tests/test_e2e_ui_integration.py   # 231 passed
```

Set `GEMINI_API_KEY` in `.env` and omit `LLM_PROVIDER=fake` to use Gemini. Every environment variable is listed in `README.md`, section 8.

## 6. Source-code implementation and screenshots

Each member explains their own module. Repository evidence for each member is in section 10.

### 6.1 Dialogue manager and LLM integration (Sai Kumar T S, 2025AA05572)

*Draft assembled from the code and the commit history; Sai Kumar T S should review and correct it.*

**Files:** `src/dialogue/manager.py`, `extractor.py`, `llm.py`, `state.py`, `replies.py`, `tests/test_dialogue.py`, `.env.example`.

**What it does.** `handle_message(session_id, text)` turns one chat message into a reply, a status label and the current record. It asks the extractor for the intent and the fields, routes the intent, and calls the backend only through the shared API client.

- **Extractor** (`extractor.py`): nine intents (`record`, `check_only`, `lookup`, `why_flagged`, `send_for_review`, `review_approve`, `review_reject`, `review_hold`, `out_of_scope`) and thirteen record fields. The prompt tells the model to include only values the user stated, to read a bare number (for example "912.4 m") as the elevation, and to convert "today" using the current date and time it is given. The reply is parsed defensively: an unknown intent becomes `out_of_scope`, unknown fields are dropped, and invalid JSON raises an error that the manager reports as `FAILED`.
- **LLM access** (`llm.py`): Gemini's REST API with Python's `urllib`, temperature 0.0, a 20 second timeout and up to three attempts. Without a key, or with `LLM_PROVIDER=fake`, a deterministic regex extractor is used.
- **State** (`state.py`): the merged record, rule errors, validation status, the surveyor for the session and a pending-confirmation flag (section 4.8).
- **Routing** (`manager.py`): a record goes to `/submit`; a check-only request to `/simulate`; lookups and "why was it flagged" to the lookup endpoints; a flagged record is sent for review only after a yes; reviewer decisions go to the review endpoints. The check-only route was added later, during end-to-end testing, by Dayashri D (section 8.7).

**Design choice.** The language model only extracts. The manager never touches the database or the rules, so the chat cannot approve a record by itself.

**Technical challenge and solution.** *Challenge:* real chat answers are short fragments such as "912.4 m.", and a hosted model call sometimes fails. *Solution:* the prompt treats a bare number as the elevation of the record in progress, so the user is not asked again; transient model errors are retried, and if the model is still unavailable the bot replies `FAILED` and saves nothing. A lookup during a database outage is reported as `FAILED`, not as "not found".

**Tests:** 14 in `tests/test_dialogue.py`, run against the real FastAPI application and a temporary database. The clarification question and the context memory (UC2: the bot asks only for the elevation and keeps the rest of the record) are shown in his own Prayogshala screenshots in section 6.5.

### 6.2 Data and rule engine (Jeevitha A, 2025AA05523)

**Files:** `src/data/schema.sql`, `db.py`, `seed.py`, `export_csv.py`, `src/rules/config.py`, `validator.py`, `demo.py`, `tests/test_rules.py`, `tests/fixtures/`, `docs/interfaces.md`.

**Main design choice: the rules decide, not the language model.** `validate_record()` applies twelve deterministic rules and returns `ACCEPTED`, `NEEDS_INFO`, `FLAGGED` or `ERROR`, with a reason for every problem. The same record always gives the same result, so the bot cannot hallucinate an approval. Missing information is treated as a question, not an error: the chatbot asks for the fields in `missing_fields` instead of rejecting the record.

**Synthetic data** (`python -m src.data.seed`): 2 projects (Synthetic Site A in WGS84 and Synthetic Site B in UTM zone 43), 31 valid points, 3 example problem points (P-81 and P-82 flagged, P-83 needs information) and 14 planted test cases. P-17 and P-71 both exist so that clarification can be demonstrated. The fixed random seed gives identical data on every machine.

**Robustness.** `validate_record`, `save_point` and `update_status` never crash. A missing or broken database gives status `ERROR` or `False`, and no empty database is silently created. `SURVEY_FORCE_DB_FAILURE=1` simulates an outage for the failure-recovery test.

**Technical challenge and solution.** *Challenge:* tested with inputs a real chatbot produces, the rule engine crashed in cases the first tests did not cover. A timestamp with a time zone (`+05:30`) caused a Python error. A missing database file was silently created empty and then failed with "no such table". A flagged record could never be corrected, because its point ID was already saved and was reported as a duplicate. *Solution:* timestamps are normalised to one time zone before comparison (made configurable later, section 8.7); the database is never auto-created outside seeding, and any database problem returns status `ERROR`; only `ACCEPTED`, `PENDING_APPROVAL` or `ON_HOLD` points count as duplicates, so flagged records can be resubmitted. Six tests were added for these cases.

**Tests:** 31 in `tests/test_rules.py`; the demo validates all 14 planted cases. The three screenshots below were captured by Jeevitha A on BITS Prayogshala (JupyterLab terminal, Python 3.12.3) on 11 December 2026.

![Figure 9: `python -m src.data.seed` on BITS Prayogshala: 2 projects, 31 clean points, the three example problem points (P-81 and P-82 flagged, P-83 needs information) and 14 planted cases written to `tests/fixtures/`.](../evidence/rules_01_seed.png)

*Figure 9: `python -m src.data.seed` on BITS Prayogshala: 2 projects, 31 clean points, the three example problem points (P-81 and P-82 flagged, P-83 needs information) and 14 planted cases written to `tests/fixtures/`.*

![Figure 10: `python -m src.rules.demo` on BITS Prayogshala: all 14 planted records give the expected status (14 PASS), each with the rule's reason.](../evidence/rules_02_demo_14_pass.png)

*Figure 10: `python -m src.rules.demo` on BITS Prayogshala: all 14 planted records give the expected status (14 PASS), each with the rule's reason.*

![Figure 11: `python -m pytest -v tests/test_rules.py` on BITS Prayogshala: 31 passed.](../evidence/rules_03_tests_31_passed.png)

*Figure 11: `python -m pytest -v tests/test_rules.py` on BITS Prayogshala: 31 passed.*

### 6.3 Backend API and action layer (Dayashri D, 2025AA05351)

**Files:** `src/api/app.py`, `src/api/main.py`, `src/tools/validate.py`, `submit.py`, `simulate.py`, `request_review.py`, `review.py`, `reviewable.py`, `lookup.py`, `labels.py`, `result.py`, `ids.py`, `tests/backend/`, `docs/API_CONTRACT.md`.

**What it does.** Eleven endpoints turn the chatbot's requests into actions: validate, submit, simulate, request review, approve, hold, reject, three read-only lookups and a health check. Submit saves only a record that passed every rule. A flagged record can be sent to a reviewer as `PENDING APPROVAL`, and a reviewer can approve, hold or reject it.

**Main design choice: success is only reported if the database confirms the write.** In `submit`, the label comes from `label_for_write(saved)`. If `save_point` returns `False`, the label is `FAILED`, whatever else happened.

**Reviewer checks.** A reviewer judges unusual but readable values, such as an elevation of 12000 m or a point outside the site. A flagged record that also has a required field missing, a value that cannot be read, impossible coordinates, or a project, point type or coordinate system that does not exist is refused with `FAILED`, because there is nothing a reviewer could judge. Approving re-reads the stored point and applies the same check. Two reviewers deciding one point at the same moment cannot both win: the status change only applies if the status is still the one that was read, and the loser gets `FAILED`.

**One reply shape and logging.** Every reply has the same eight fields, so the dialogue manager needs no special cases. Every request writes one log line (endpoint, input cut to 300 characters, status and label); failures are logged as warnings.

**Evidence from the running backend** (fresh database; the P-90 example from the team guide):

```
GET  /health                          -> label null,      "Backend is up."
POST /submit  P-90, no elevation      -> label null,      "P-90 is missing: elevation."   missing_fields ["elevation"]
POST /submit  P-90, elevation 912.4   -> label SUCCESS,   "P-90 passed all checks and was saved."

SURVEY_FORCE_DB_FAILURE=1 (simulated outage)
POST /submit  P-91                    -> label FAILED,    "P-91 could not be checked because the survey database is unavailable. Nothing was saved."
```

**Technical challenge and solution.** *Challenge:* the bot must never say an action succeeded when it did not. A write can fail even when the record is valid: the database refuses it or is down, the code crashes mid-action, or a reviewer update fails. *Solution:* one function, `label_for_write(saved)`, is the only source of `SUCCESS`, and it checks the write result. Tests force each write to fail and check for `FAILED`. To confirm those tests really work, the safeguard was removed on purpose and 4 tests failed (three in the backend, and a dialogue test that checks the chat end to end); restoring it brought the suite back to green. Full write-up: `docs/member3/technical_challenge.md`.

**Tests:** 149 in `tests/backend/`. The screenshots below are from Dayashri D's run of the backend demonstration notebook on BITS Prayogshala (`evidence/backend_demo_notebook.ipynb`; all screenshots are listed in `evidence/README.md`).

![Figure 12: Backend tests: `149 passed` in `tests/backend/`. The `229 passed` total on the same screen predates the two time-zone tests added on 11 December 2026; the current total is 231 (Figure 24).](../evidence/backend_02_tests_149_and_229_passed.png)

*Figure 12: Backend tests: `149 passed` in `tests/backend/`. The `229 passed` total on the same screen predates the two time-zone tests added on 11 December 2026; the current total is 231 (Figure 24).*

![Figure 13: UC2 through the API: P-90 without an elevation gets `NEEDS_INFO` with no label, and nothing is saved; with the elevation it is saved with `SUCCESS`.](../evidence/backend_04_uc2_needs_info_then_success.png)

*Figure 13: UC2 through the API: P-90 without an elevation gets `NEEDS_INFO` with no label, and nothing is saved; with the elevation it is saved with `SUCCESS`.*

![Figure 14: UC5 through the API: P-96 is `FLAGGED` and not saved, review is requested (`PENDING APPROVAL`), the reviewer rejects it (`REJECTED`), and the log records each step.](../evidence/backend_05_uc5_flagged_review_reject.png)

*Figure 14: UC5 through the API: P-96 is `FLAGGED` and not saved, review is requested (`PENDING APPROVAL`), the reviewer rejects it (`REJECTED`), and the log records each step.*

![Figure 15: Check-only (dry run): P-94 passes every rule and the reply is labelled `SIMULATED`; a lookup afterwards finds no P-94, so nothing was saved.](../evidence/backend_06_dry_run_simulated.png)

*Figure 15: Check-only (dry run): P-94 passes every rule and the reply is labelled `SIMULATED`; a lookup afterwards finds no P-94, so nothing was saved.*

![Figure 16: Database outage (`SURVEY_FORCE_DB_FAILURE=1`): the reply is `FAILED` and nothing is saved; the backend does not crash.](../evidence/backend_10_database_down_failed.png)

*Figure 16: Database outage (`SURVEY_FORCE_DB_FAILURE=1`): the reply is `FAILED` and nothing is saved; the backend does not crash.*

### 6.4 Chat interface, testing and evaluation (Spoorthy N Kumar, 2025AB05027)

**Files:** `src/ui/app.py`, `src/ui/service.py`, `src/ui/api_client.py`, `src/api/client.py` (the shared HTTP client), `.streamlit/config.toml`, `tests/test_e2e_ui_service.py`, `tests/test_e2e_ui_integration.py`.

**What it does.** The Streamlit chat page sends the user's messages to the dialogue manager and shows the reply with its status label. It shows required-field guidance, persona-specific workflows (field surveyor, reviewer/QA, project coordinator), example records, the backend connection status and the validation outcome. It supports complete submissions, missing-field clarification, flagged-record correction, point lookup, validation-log explanation, reviewer confirmation, reviewer decisions and retry after a backend failure. It reports a save as `SUCCESS` only when the backend confirms it. The personas are examples only: there is no authentication.

**Technical challenge and solution.** *Challenge:* the validator checked that a UTM zone was in the range 1 to 60 but did not compare it with the project's configured zone, so a PRJ-02 record in zone 44 was accepted although the project uses zone 43. *Solution:* the project consistency check now compares the submitted zone with the project zone and returns `COORD_SYSTEM_MISMATCH`. A regression test and a Streamlit-to-API scenario confirm that the record is flagged and not saved. The offline extractor was also extended to parse easting, northing and zone, so UTM chat tests run without an external model.

**Tests:** 12 service tests and 18 integration tests (Streamlit `AppTest`, real routes, a temporary database). The integration tests need Streamlit and are not part of the 231 count. All 18 pass; together with the rest the whole suite is 249 passed (Streamlit 1.54.0).

### 6.5 Screenshots of the running application

The screenshots below were captured by Sai Kumar T S in one session on BITS Prayogshala: the chat page (Streamlit, port 8501) talking to the backend on `127.0.0.1:8000`. The data is synthetic.

![Figure 17: UC1 and UC2. P-91 is saved with `SUCCESS`. P-90 is sent without an elevation, the bot asks only for the elevation, the user answers "912.4 m." and P-90 is saved.](../evidence/app_01_uc1_uc2_save_and_missing_field.png)

*Figure 17: UC1 and UC2. P-91 is saved with `SUCCESS`. P-90 is sent without an elevation, the bot asks only for the elevation, the user answers "912.4 m." and P-90 is saved.*

![Figure 18: UC3 and UC4. P-97 is flagged as outside the site boundary, then saved after the latitude is corrected to 13.045. "Show me P71" finds P-71 and shows its details.](../evidence/app_02_uc3_uc4_boundary_fix_and_lookup.png)

*Figure 18: UC3 and UC4. P-97 is flagged as outside the site boundary, then saved after the latitude is corrected to 13.045. "Show me P71" finds P-71 and shows its details.*

![Figure 19: UC4 and the start of UC5. "Why was P-81 flagged?" is answered from the validation log. P-96 (elevation 12000) is flagged and the bot asks before sending it to a reviewer.](../evidence/app_03_uc4_why_flagged_and_uc5_start.png)

*Figure 19: UC4 and the start of UC5. "Why was P-81 flagged?" is answered from the validation log. P-96 (elevation 12000) is flagged and the bot asks before sending it to a reviewer.*

![Figure 20: UC5. P-96 is flagged, the bot asks, the user says yes, the label is `PENDING APPROVAL`, then the reviewer rejects it and the status becomes `REJECTED`.](../evidence/app_04_uc5_review_flow.png)

*Figure 20: UC5. P-96 is flagged, the bot asks, the user says yes, the label is `PENDING APPROVAL`, then the reviewer rejects it and the status becomes `REJECTED`.*

![Figure 21: Failure case. With the backend stopped, the page shows "API not reachable" and a submission gets "FAILED: The backend is unavailable. Nothing was saved."](../evidence/app_05_backend_down_nothing_saved.png)

*Figure 21: Failure case. With the backend stopped, the page shows "API not reachable" and a submission gets "FAILED: The backend is unavailable. Nothing was saved."*

![Figure 22: The backend's request log for the same session: one line per request with the endpoint, the status and the label (`label=None` when no action was taken).](../evidence/app_06_backend_api_log.png)

*Figure 22: The backend's request log for the same session: one line per request with the endpoint, the status and the label (`label=None` when no action was taken).*

The next two screenshots were captured by Jeevitha A on BITS Prayogshala on 11 December 2026, from the final code. The check-only exchange is shown through the API in Figure 15 and as a transcript in section 7.

![Figure 23: The chat page on BITS Prayogshala (`/proxy/8501/`): the sidebar shows the backend URL, "API reachable" and the example records; the main page shows the required-field guidance, the persona section and the chat box.](../evidence/app_09_streamlit_overview.png)

*Figure 23: The chat page on BITS Prayogshala (`/proxy/8501/`): the sidebar shows the backend URL, "API reachable" and the example records; the main page shows the required-field guidance, the persona section and the chat box.*

![Figure 24: `python -m pytest -q tests --ignore=tests/test_e2e_ui_integration.py` on BITS Prayogshala: 231 passed. The one warning comes from a package preinstalled on Prayogshala (`opentelemetry`, used by FastAPI's telemetry), not from the project code.](../evidence/app_08_tests_231_passed.png)

*Figure 24: `python -m pytest -q tests --ignore=tests/test_e2e_ui_integration.py` on BITS Prayogshala: 231 passed. The one warning comes from a package preinstalled on Prayogshala (`opentelemetry`, used by FastAPI's telemetry), not from the project code.*

<div style="page-break-after: always;"></div>

## 7. Conversation transcripts

These transcripts were produced by running the real dialogue manager against the real FastAPI routes and a temporary seeded database, with the offline extractor (`LLM_PROVIDER=fake`) and the test clock fixed at 2026-12-05 12:00. They are the system's actual replies, not edited. The live chat screenshots are in section 6.5. They do not show Gemini's behaviour, which is measured separately in section 8.8.

**Transcript 1 (UC1): a complete record is saved in one turn.**

**User:** Submit topo point P-91 for PRJ-01, WGS84, lat 13.045, lon 77.596, elevation 905.2, 9:15 today, surveyor S-03.<br>
**Assistant** (label `SUCCESS`): `SUCCESS: P-91 passed all checks and was saved. Would you like to check another point?`

**Transcript 2 (UC2): a missing field, then the answer.** The bot asks only for the elevation and keeps every other field.

**User:** Submit control point P-90 for PRJ-01, WGS84, lat 13.045, lon 77.596, 10:32 today, surveyor S-03, instrument GNSS-R1.<br>
**Assistant** (label `NEEDS INFO`): `P-90 is missing: elevation. What is the elevation?`

**User:** 912.4 m.<br>
**Assistant** (label `SUCCESS`): `SUCCESS: P-90 passed all checks and was saved. Would you like to check another point?`

**Transcript 3 (UC3): a flagged record, then a correction.** The first reply never says "saved"; the second needs only the corrected latitude.

**User:** Submit boundary point P-95 for PRJ-01, WGS84, lat 13.20, lon 77.596, 9:15 today, surveyor S-03, instrument GNSS-R1.<br>
**Assistant** (label `FLAGGED`): `P-95 was flagged: Point lies outside the site boundary of PRJ-01 (Synthetic Site A - Lake Boundary Survey). Please review and correct the flagged details: coordinates.`

**User:** Sorry, latitude is 13.045.<br>
**Assistant** (label `SUCCESS`): `SUCCESS: P-95 passed all checks and was saved. Would you like to check another point?`

**Transcript 4 (UC4): lookup and "why was it flagged".** "P71" is matched to P-71 despite the missing hyphen; the reason comes from the validation log.

**User:** Show me P71.<br>
**Assistant** (label `INFO`): `Found P-71. point type: topo; coord system: WGS84; project id: PRJ-01; elevation: 918.93; observed at: 2026-12-02T11:50:00; status: ACCEPTED.`

**User:** Why was P-81 flagged?<br>
**Assistant** (label `INFO`): `P-81 log: Point lies outside the site boundary of PRJ-01 (Synthetic Site A - Lake Boundary Survey).`

**Transcript 5 (UC5): a flagged record, a review request and a reviewer decision.** The bot asks before sending, then the label is `PENDING APPROVAL`, then the decision is recorded.

**User:** Submit topo point P-96 for PRJ-01, WGS84, lat 13.045, lon 77.596, elevation 12000, 9:15 today, surveyor S-03.<br>
**Assistant** (label `FLAGGED`): `P-96 was flagged: Elevation 12000 m is outside the plausible range -100.0 to 9000.0 m. Please review and correct the flagged details: elevation.`

**User:** The reading is correct, send it to the reviewer.<br>
**Assistant** (label `INFO`): `P-96 is flagged. Would you like me to send it for reviewer approval? Reply yes or no.`

**User:** Yes, send it.<br>
**Assistant** (label `PENDING APPROVAL`): `PENDING APPROVAL: P-96 was sent to a reviewer for approval.`

**User:** Reject P-96, elevation reading is invalid.<br>
**Assistant** (label `SUCCESS`): `SUCCESS: P-96 status changed to REJECTED.`

**Transcript 6: failure and recovery.** The database is made unavailable for the first request (`SURVEY_FORCE_DB_FAILURE=1`) and restored for the second. Nothing is saved while it is down.

**User:** Submit topo point P-92 for PRJ-01, WGS84, lat 13.045, lon 77.596, elevation 905.2, 9:15 today, surveyor S-03.<br>
**Assistant** (label `FAILED`): `FAILED: P-92 could not be checked because the survey database is unavailable. Nothing was saved.`

**User:** Submit P-92 again.<br>
**Assistant** (label `SUCCESS`): `SUCCESS: P-92 passed all checks and was saved. Would you like to check another point?`

**Transcript 7: a check-only request.** The dry run is labelled `SIMULATED` and saves nothing; the follow-up saves the same record without repeating it.

**User:** Just check topo point P-93 for PRJ-01, WGS84, lat 13.045, lon 77.596, elevation 905.2, 9:15 today, surveyor S-03. Do not save it.<br>
**Assistant** (label `SIMULATED`): `SIMULATED: P-93 passed all checks. Dry run only, so it would be saved. Nothing was saved. Say "save it" to save this record.`

**User:** Save it.<br>
**Assistant** (label `SUCCESS`): `SUCCESS: P-93 passed all checks and was saved. Would you like to check another point?`

## 8. Test cases and results

### 8.1 Summary of automated tests

| Area | Command | Passed |
|---|---|---|
| Rule engine | `python -m pytest -q tests/test_rules.py` | 31 |
| Backend | `python -m pytest -q tests/backend` | 149 |
| Dialogue, UI service, clock and extraction-evaluation scoring | the remaining files in `tests/` | 51 |
| Whole suite | the command above | 231 |

*Table 13: automated tests and results. The Streamlit integration tests are counted separately (section 6.4).*

### 8.2 End-to-end scenarios through the chat page

These scenarios drive the Streamlit chat widget with `AppTest`, the real FastAPI routes with `TestClient` and a temporary seeded SQLite database.

| ID | User flow | Expected result | Actual |
|---|---|---|---|
| UI-01 | Submit a complete WGS84 topo point | `SUCCESS`; point stored as `ACCEPTED` | PASS |
| UI-02 | Submit a complete UTM point in project zone 43 | `SUCCESS`; zone and point stored | PASS |
| UI-03 | Submit a control point without elevation, then reply with elevation | Ask for elevation; save after the follow-up | PASS |
| UI-04 | Submit an out-of-bound point, then correct latitude | Flag without accepting; save corrected point | PASS |
| UI-05 | Submit UTM coordinates with zone 44 to the zone-43 project | Flag the zone mismatch; do not save | PASS |
| UI-06 | Submit a point for an unknown project | Flag the project; do not save | PASS |
| UI-07 | Request review for a flagged point | Ask for confirmation; send only after “yes” | PASS |
| UI-08 | Force a database outage, then restore and retry | Return `FAILED`, retain the record, then save on retry | PASS |
| UI-09 | Find a saved point and ask why P-81 was flagged | Return the stored point and validation-log reason | PASS |

*Table 14: end-to-end scenario tests, expected and actual results (`tests/test_e2e_ui_integration.py`, `tests/test_e2e_ui_service.py`). The integration tests use deterministic parsing; they do not measure Gemini accuracy.*

### 8.3 How the tests cover the assignment's D4 requirements

| Requirement | Evidence |
|---|---|
| At least five scenario tests | UI-01 to UI-09; the 14 planted rule cases (section 8.4); transcripts 1 to 5 |
| At least two negative or edge-input tests | UI-05 (wrong UTM zone), UI-06 (unknown project); planted cases TC-04 to TC-14 |
| A multi-turn test using earlier information | UI-03 (the elevation reply completes the stored record); UI-04 (only the latitude is re-sent); transcripts 2 and 3 |
| Graceful recovery without a crash or false claim | UI-08 (outage, then retry with the record kept); transcript 6; `test_save_failure_is_never_reported_as_success`; `test_format_reply_never_shows_saved_on_failed` |
| Clarification of missing information | transcript 2 (asks only for the elevation); an ambiguous ID such as "P71" is matched to P-71 (transcript 4) |
| Context kept, nothing asked twice | transcripts 2, 3 and 7; `test_sessions_are_separate` shows two chats do not share state |
| A request the system cannot fulfil | `test_out_of_scope_is_polite`; `test_review_is_only_offered_for_flagged_record` |
| Successful, simulated, failed and pending outcomes kept apart | `SUCCESS` (transcript 1), `SIMULATED` (transcript 7), `PENDING APPROVAL` (transcript 5), `FAILED` (transcript 6) |
| Behaviour of the real language model | the extraction evaluation (section 8.8): 34 messages, 3 repeats, before and after a prompt fix |

*Table 15: the assignment's testing requirements and the tests and transcripts that show each.*

**Conversational quality.** The brief's conversational-quality evaluation is covered by the rows above: ambiguous requests ("P71" is matched to P-71, and a vague message such as "hi" gets a short list of what the assistant can do); clarification questions (only the missing elevation is asked for); context retained across turns and nothing asked twice (transcripts 2, 3 and 7); and an appropriate reply when a request cannot be fulfilled (out-of-scope questions get a polite `INFO` reply, and a failed save is reported as `FAILED`, never as saved).

### 8.4 Rule-engine planted cases

Fourteen planted cases each carry one deliberate error (or none) and a known expected result. `python -m src.rules.demo` validated all 14 on the current code: **14 PASS, 0 mismatch**, and every one of the 12 rules is triggered by at least one case.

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

*Table 16: the 14 planted cases (`tests/fixtures/test_cases.json`) with the expected status and rule.*

### 8.5 Backend results

| Check | Result | How measured |
|---|---|---|
| Backend tests | **149 / 149 passed** | `pytest -v tests/backend` |
| Whole repository tests | **231 / 231 passed** (the rule engine has 31), excluding the Streamlit UI tests, which need Streamlit installed | `pytest -q tests --ignore=tests/test_e2e_ui_integration.py` |
| Endpoints | **11**, all replying in one shape, errors included | `tests/backend/test_backend_contract.py` |
| False success (a failed write reported as saved) | **0 cases**; removing the safeguard on purpose makes 4 tests fail | forced-failure tests and a deliberate break |
| Bad data reaching ACCEPTED through a reviewer | **0 cases**: a flagged record with no project, an unreadable number and an unknown project are refused with FAILED; a readable flagged record still goes through | `tests/backend/test_backend_request_review.py`, `tests/backend/test_backend_review.py` and a live run |
| Failure recovery | outage gives FAILED and nothing saved; restart gives SUCCESS | `SURVEY_FORCE_DB_FAILURE=1`, tests and a live run |
| Response time | `/validate` median 3.5 ms, 95th percentile 5.8 ms; `/submit` median 4.0 ms, 95th percentile 7.5 ms | 300 requests each over localhost, SQLite, macOS development machine |

*Table 17: backend test results and response times.*

### 8.6 Evaluation metrics for the end-to-end behaviour

| Metric | Why it matters | Measurement and result |
|---|---|---|
| Scenario correctness | Confirms each supported workflow produces the expected status and database change | 9/9 listed automated scenarios pass |
| False-success count | A user must never be told a record was saved if it was not | 0 in the tested failure and negative scenarios |
| Clarification completion | Missing information should be requested without losing earlier fields | 1/1 tested multi-turn submission completed after one elevation reply |
| Negative-case containment | Invalid coordinates/project data must not be accepted or saved | 2/2 negative UI scenarios flagged and not stored |
| Failure recovery | Users should be able to retry after an outage without re-entering the full record | 1/1 tested outage/retry flow recovered and saved |

*Table 18: end-to-end evaluation metrics. These are deterministic software checks, not a usability study or a production performance benchmark.*

### 8.7 Defects found and fixed

Testing found real defects. Each was fixed and has a regression test.

| Defect found | Found by | Fix | Test that now guards it |
|---|---|---|---|
| A UTM record in zone 44 was accepted by a zone-43 project | UI end-to-end test | `COORD_SYSTEM_MISMATCH` compares the zone with the project's | UI-05 |
| The rule engine crashed on a timestamp with a time zone, silently created an empty database, and refused to let a flagged record be corrected | tests with real chat inputs | normalise timestamps; never auto-create the database; only `ACCEPTED`, `PENDING_APPROVAL` and `ON_HOLD` count as duplicates | six tests added to `tests/test_rules.py` |
| A failed write could in principle be reported as `SUCCESS` | design review of the backend | `label_for_write` is the only source of `SUCCESS` | forced-failure tests; removing the safeguard makes 4 tests fail |
| A reviewer could approve data that was missing, unreadable or named a project that does not exist | backend review | blocking rules: such a record is refused with `FAILED` | `tests/backend/test_backend_request_review.py`, `test_backend_review.py` |
| A lookup during a database outage said "not found" | dialogue tests | the outage is reported as `FAILED` | `test_lookup_during_outage_is_failed_not_not_found` |
| Two reviewers deciding one point at once could both get `SUCCESS` | review of the approve flow | the status change only applies if the status is still the one that was read | `test_a_reviewer_who_loses_a_simultaneous_decision_gets_failed`, `test_update_status_only_applies_to_the_expected_statuses`; a 300-trial concurrent run gave exactly one winner every time |
| Times were compared with the machine's own clock, so a machine not on India time could flag a past time as future | end-to-end review | one configured time zone (`src/clock.py`) | `tests/test_clock.py` (3 tests) |
| "Just check, do not save" was saved as a normal record | end-to-end review | a `check_only` intent that calls `/simulate`; the label is `SIMULATED` | 4 tests in `tests/test_dialogue.py` |
| The real model returned `95` for "p 95" and the rules accepted it as a valid ID; it also added `WGS84` when the user never named a system | the extraction evaluation with Gemini (section 8.8) | the prompt now states the ID format and that `coord_system` is set only when named; a rule that checks the ID pattern is left for Phase II | `evidence/extraction_eval/`: wrong values 3 to 0 and invented fields 4 to 0 on the same 34 messages |

*Table 19: defects found during testing, how each was fixed and the test that guards it.*

The last three fixes (the reviewer race, the survey time zone and the check-only intent) were found while testing the backend end to end and were made by Dayashri D. They touch files owned by other members: `src/data/db.py` and `src/rules/validator.py` (data and rules), `src/dialogue/extractor.py`, `manager.py` and `replies.py` (dialogue) and `src/ui/service.py` (interface). The commits are in Dayashri's name.

### 8.8 Behaviour of the real language model

Everything above uses the offline extractor, so none of it shows how Gemini behaves. This section measures it. The harness (`src/evaluation/extraction_eval.py`) sends 34 messages written by the team to the extractor, 3 times each, and scores the intent and every field against the expected answer. The messages cover complete and UTM records, messy phrasing, relative times, one-field answers, check-only requests, lookups, reviewer decisions, out-of-scope requests, an injection attempt, and messages where nothing may be invented. The clock given to the model is fixed, so "yesterday" has one right answer. Text is compared ignoring case and numbers by value, but a changed point ID counts as an error, because submitting a record does not repair it. The harness and the two prompt lines described below were added by Dayashri D; the prompt belongs to the dialogue module.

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

*Table 20: extraction results from the raw logs in `evidence/extraction_eval/`: the offline extractor, Gemini before and after the prompt fix, and the fixed prompt again on BITS Prayogshala, on the same 34 messages (3 repeats for Gemini).*

What it found:

- **A wrong ID that the rules accept.** For "p 95 boundary, ..." Gemini returned the ID `95` on all 3 repeats. The rule engine returned `ACCEPTED` with no errors, exactly as for `P-95`, so the record would have been saved under the wrong ID. This is the known gap "IDs are not format-checked" (section 9), now shown with a real model answer.
- **An invented field.** For "13.0462 N 77.5961 E" it added `coord_system: WGS84` on all 3 repeats, and once for a message that had only the words "latitude" and "longitude". The prompt says never to guess.
- **A reference without its prefix.** For "pull up p 17" it returned the lookup reference `17` once in 3 repeats. Lookup search is fuzzy, so this is the mildest of the three.
- **Not fully repeatable at temperature 0.** The answers were identical on every repeat for 79.4% of cases before the fix, 82.4% after, and 91.2% on the BITS Prayogshala run. Most differences were an optional point reference that a record ignores; the ones that mattered are the two items above.
- **Quota and outages.** A first Gemini run with 0.5 s between calls hit the provider's rate limit (HTTP 429 on 25 of 102 calls). It is kept in the evidence folder and is not counted above; the runs above leave 5 s between calls. One call in the last run failed with HTTP 503 after three attempts. In the chat that is a `FAILED` reply and nothing is saved.

**The fix.** Two lines were added to the prompt: the format of a point ID (`P-91`; "p 95" must be written `P-95`), and that `coord_system` is set only when the user names it. A rule in the rule engine that checks the ID pattern would be a stronger defence, because it does not depend on the model. It is left for Phase II, because it adds a thirteenth rule and its tests.

**Limits of this evidence.** The same 34 messages found the problems and then confirmed the fix, so the "after" figures are optimistic: they show that these defects are gone, not what a new set of messages would score. The sample is small, one model, one afternoon, and the messages were written by the team, not by surveyors. Latency is the whole call as the chat sees it, including retries that the client does not log. Token use is not measured. The laptop runs used a local commit, `205442c`, plus the then-uncommitted evaluation files; that commit was never pushed, so it is not in the repository's history (the evaluation code first appears in the repository in commit `418ecc5`); the BITS Prayogshala runs (Linux, Python 3.13.9, run ids `lab-offline` and `lab-gemini-3x`) used commits `418ecc5` and `b125858`. Reproduce with `python -m src.evaluation.extraction_eval --provider gemini --repeats 3 --pace 5` (about 16 minutes; needs `GEMINI_API_KEY`).

## 9. Limitations

Planned for Phase II: coordinate transformation between WGS84 and UTM, real site polygons and a map view, anomaly analysis, and survey-document retrieval that cites the specification behind each rule.

Current limitations, by module:

- **Dialogue (LLM integration):** the dialogue extractor does the free-text parsing. The offline fake extractor recognises only a limited set of phrases and formats.
- **Data and rules:** only WGS84 and UTM zone 43; the site boundary is a rectangle; one global elevation range; duplicates are detected by point ID only; SQLite allows one writer at a time.
  - **Input checks:** IDs are not format-checked (`p90` is stored apart from `P-90`), and some rejections use loose wording (`UTM 44N` is flagged as an unsupported system, `lat = "abc"` as out of range). A real Gemini run returned `95` for "p 95" and the rules accepted it; the prompt now states the ID format, but a rule would be the proper defence. *Phase II:* enforce the ID pattern and add clearer messages.
- **Backend and actions:** the reviewer endpoints have no login or role checks; this is outside the Phase I scope.
- **UI and evaluation:**
  - The UI is not an authentication boundary: the personas are guidance, not access control.
  - `AppTest` does not replace a live BITS Prayogshala demonstration or its screenshots.
  - Gemini was measured on 34 messages written by the team, not by surveyors, and the same messages were used to tune the prompt, so the figure after the fix is optimistic. Real-user usability has not been evaluated.

## 10. Individual contribution matrix and declaration

### 10.1 Contribution matrix

Commit evidence is from the group repository's `main` branch. The time of each member's part in the video is in the fourth column.

| Member | Registration No. | Technical contribution | Video timestamp | Demonstrated component | Repository evidence |
|---|---|---|---|---|---|
| 1: Sai Kumar T S | 2025AA05572 | LLM integration and dialogue management: intent and field extraction with Gemini and an offline extractor, conversation state with context merging, clarification, confirmation before review, dialogue tests, the Prayogshala run and its seven screenshots | 05:00–10:23 | A clarification question and context memory in one conversation | `src/dialogue/*`, `tests/test_dialogue.py`, `.env.example`, the seven Prayogshala screenshots of section 6.5 (`evidence/app_01` to `app_07`, first added as `evidence/sai/*`); commits `c548c28`, `b182ebe`, `ac301be`, `2c49457`, `1b2dfe6`, `94d9ce6` (GitHub account saikumarbecse-max, author name SaiKumarBits); https://github.com/jeevz18/group71-survey-validation-assistant/commits?author=saikumarbecse-max |
| 2: Jeevitha A | 2025AA05523 | Data and rule engine: SQLite schema, synthetic data generator, 12 validation rules, database helpers, 31 unit tests, 14 planted test cases, interface document | 00:00–05:00 | Seeding the database, the rules demo on the 14 planted cases, the 31 tests passing | `src/data/*`, `src/rules/*`, `tests/test_rules.py`, `tests/fixtures/*`, `docs/interfaces.md`; commits `9cfaad3`, `908d5f6`, `d7c9b01`, `6e4f429`, `867042e`, `512f795`, `3ea4cd3`, `e1d1df8`, `10ec9e2` (GitHub user jeevz18); https://github.com/jeevz18/group71-survey-validation-assistant/commits?author=jeevz18 |
| 3: Dayashri D | 2025AA05351 | Backend API and action layer: 11 FastAPI endpoints, 4 status labels, one reply shape, request logging, error handling, reviewer checks, startup that seeds the database, 149 tests, API contract; the survey time zone (`src/clock.py`); cross-module fixes found in end-to-end testing (section 8.7); the extraction evaluation of the real model (section 8.8) | 10:23–15:24 | API calls with status labels, the P-90 two-step, a database outage handled without a crash, tests passing | `src/api/app.py`, `src/api/main.py`, `src/tools/*`, `tests/backend/*`, `src/clock.py`, `tests/test_clock.py`, `src/evaluation/*`, `tests/test_extraction_eval.py`, `evidence/extraction_eval/*`, `docs/API_CONTRACT.md`; commits `0f20441`, `42eafd6`, `ce8bdcb`, `a210d27`; https://github.com/jeevz18/group71-survey-validation-assistant/commits?author=2025aa05351-source |
| 4: Spoorthy N Kumar | 2025AB05027 | Chat UI, testing and evaluation: Streamlit chat page, UI service, shared API client, end-to-end tests, evaluation metrics, transcripts | 15:24–19:03 | An end-to-end run of the five use cases and the test results | `src/ui/*`, `src/api/client.py`, `tests/test_e2e_*.py`, `.streamlit/config.toml`; commit `55add1e`; https://github.com/jeevz18/group71-survey-validation-assistant/commits?author=kumspo |

*Table 21: the individual contribution matrix.*

**GitHub accounts.** Each member committed from their own GitHub account. The account names are personal, so this list ties each one to the member's BITS registration number:

- Sai Kumar T S (2025AA05572): GitHub account `saikumarbecse-max`; his commits show the author name `SaiKumarBits`. Commits: https://github.com/jeevz18/group71-survey-validation-assistant/commits?author=saikumarbecse-max
- Jeevitha A (2025AA05523): GitHub account `jeevz18` (repository owner). Commits: https://github.com/jeevz18/group71-survey-validation-assistant/commits?author=jeevz18
- Dayashri D (2025AA05351): GitHub account `2025aa05351-source`; her commits show the author name `Dayashri` and her BITS email. Commits: https://github.com/jeevz18/group71-survey-validation-assistant/commits?author=2025aa05351-source
- Spoorthy N Kumar (2025AB05027): GitHub account `kumspo`; her commit shows the author name `Spoorthy N Kumar`. Commits: https://github.com/jeevz18/group71-survey-validation-assistant/commits?author=kumspo

### 10.2 Individual contribution declaration

We declare that the identified contributions are accurate, code and evaluation evidence are authentic, AI assistance is disclosed, and every member can explain and reproduce their own work.

| Member | Registration No. | Owned source files / tasks | Commit IDs / evidence | Signature / date |
|---|---|---|---|---|
| 1 | 2025AA05572 | `src/dialogue/`, `tests/test_dialogue.py`, `.env.example`, Prayogshala screenshots (`evidence/app_01` to `app_07`) | see section 10.1 | Sai Kumar T S, 11 Dec 2026 |
| 2 | 2025AA05523 | `src/data/`, `src/rules/`, `tests/test_rules.py`, `tests/fixtures/`; coordinator: repository, final report and submission | see section 10.1 | Jeevitha A, 11 Dec 2026 |
| 3 | 2025AA05351 | `src/api/app.py`, `src/api/main.py`, `src/tools/`, `tests/backend/`, `src/clock.py`, `tests/test_clock.py`, `src/evaluation/`, `tests/test_extraction_eval.py` | see section 10.1 | Dayashri D, 10 Dec 2026 |
| 4 | 2025AB05027 | `src/ui/`, `src/api/client.py`, `tests/test_e2e_*.py` | see section 10.1 | Spoorthy N Kumar, 11 Dec 2026 |

*Table 22: the signed individual contribution declaration.*

## 11. GitHub and Microsoft Stream links

- **GitHub repository:** https://github.com/jeevz18/group71-survey-validation-assistant, final version tagged `assignment-1`. The README explains the purpose, architecture, prerequisites, setup, run commands, expected input and output, tests, limitations and team ownership.
- **Microsoft Stream video (12 to 20 minutes):** https://wilpbitspilaniacin0-my.sharepoint.com/:v:/g/personal/2025aa05523_wilp_bits-pilani_ac_in/IQD5oZSlCdYBSpWIdnAm4x9NAYNQSdWWf37PKoMv5wfLzxw?e=aStXQP&nav=eyJyZWZlcnJhbEluZm8iOnsicmVmZXJyYWxBcHAiOiJTdHJlYW1XZWJBcHAiLCJyZWZlcnJhbFZpZXciOiJTaGFyZURpYWxvZy1MaW5rIiwicmVmZXJyYWxBcHBQbGF0Zm9ybSI6IldlYiIsInJlZmVycmFsTW9kZSI6InZpZXcifX0%3D

## 12. AI assistance disclosure

AI coding assistants were used in this project. Each member's disclosure is below. Every member reviewed, ran and tested the code credited to them and can explain it.

- **Sai Kumar T S:** ChatGPT was used as a helper when writing the extraction prompt and some dialogue tests. The dialogue design, conversation state and integration with the backend are his, and he tested and verified all of it.
- **Jeevitha A:** Claude was used as a coding assistant for parts of the rule engine code, tests and documentation. The data model, the twelve rules and their thresholds, and the module's architecture were designed by her, and she reviewed, ran and tested all of the code.
- **Dayashri D:** an AI coding assistant was used to help write, test and document the backend (`src/api`, `src/tools`, `tests/backend`).
- **Spoorthy N Kumar:** GitHub Copilot was used as a coding assistant to help implement and test the Streamlit UI, UTM parsing and validation coverage, the integration tests and the report-section draft. She reviewed, ran and tested all of the code.
- **This report:** it was assembled with the help of an AI coding assistant from the members' section files, the design document and the README. Figures and tables are taken from those documents. The transcripts in section 7 were regenerated from the current code.
- **At run time:** Google Gemini is used only to extract record fields from the user's text. It does not decide validity.

## 13. References

1. BITS Pilani WILP, *Assignment 1, Phase I: Conversational AI System Design and Core Implementation*, Conversational AI (S1-26_AIMLCZG521), 2026.
2. FastAPI documentation. https://fastapi.tiangolo.com
3. Uvicorn documentation. https://www.uvicorn.org
4. Streamlit documentation. https://streamlit.io
5. SQLite documentation. https://www.sqlite.org/docs.html
6. Python documentation: `sqlite3`, DB-API 2.0 interface for SQLite databases. https://docs.python.org/3/library/sqlite3.html
7. Python documentation: `datetime.fromisoformat`. https://docs.python.org/3/library/datetime.html
8. Python documentation: `zoneinfo`, IANA time zone support. https://docs.python.org/3/library/zoneinfo.html
9. pytest documentation. https://docs.pytest.org/
10. Google Gemini API documentation. https://ai.google.dev/gemini-api/docs
11. EPSG:4326 (WGS 84) and EPSG:32643 (WGS 84 / UTM zone 43N). https://epsg.io/4326, https://epsg.io/32643
