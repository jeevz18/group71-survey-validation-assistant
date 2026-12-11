# Group 71: Geospatial Land-Survey Field-Record Validation Assistant

Course project for Conversational AI (S1-26_AIMLCZG521), Assignment 1, Phase I.

## 1. Purpose

Field surveyors record survey points: an ID, a project, a point type, coordinates, an elevation, a timestamp, a surveyor and an instrument. Mistakes in these records (a missing elevation, coordinates outside the site, an impossible time) are usually found late. This assistant lets a surveyor type a record in plain language and checks it at once against deterministic rules.

- **Target users:** field surveyors, reviewers (QA) and project coordinators.
- **What it does:** extracts a record from the chat, asks only for what is missing, explains why a record is flagged, saves valid records, sends unusual ones to a reviewer, and looks up earlier points.
- **What it does not do:** decide validity with the language model (the rule engine does that), read documents, convert coordinate systems or draw maps. These are listed in section 12.
- **Honest labels.** Every backend action ends in one of four labels, and the chat never says "saved" unless the database confirmed the write: `SUCCESS`, `SIMULATED` (dry run, nothing written), `PENDING APPROVAL` (waiting for a reviewer) or `FAILED`. No label means no action was taken.
- **Data:** all data is synthetic. Site names, point IDs, coordinates, elevations, surveyor codes and instrument codes are invented. No real survey, location, credential or personal data is used.
- **Functional requirements:** the rule-engine requirements FR1 to FR13 are in section 3.1 of the report (`report/REPORT.md`); the backend's 11 endpoints are in `docs/API_CONTRACT.md`.

## 2. Five use cases

| | Scenario | Example input | Expected behaviour and success criteria | Linked tests |
|---|---|---|---|---|
| UC1 | Complete valid record | "Submit topo point P-91 for PRJ-01, WGS84, lat 13.045, lon 77.596, elevation 905.2, 9:15 today, surveyor S-03." | Saved in one turn, no unnecessary questions, label `SUCCESS` | TC-01, TC-02 |
| UC2 | Missing field, multi-turn | "Submit control point P-90 ... 10:32 today, surveyor S-03, instrument GNSS-R1." then "912.4 m." | Asks only for the elevation, keeps every other field, saves after turn 2; the user never repeats details | TC-03 |
| UC3 | Flagged, then corrected | "Boundary point P-95 ... lat 13.20 ..." then "Sorry, latitude is 13.045." | Turn 1 never says "saved" and names the rule (`OUTSIDE_SITE`) and field; turn 2 is accepted without re-entering other fields | TC-09 (also TC-06, TC-08) |
| UC4 | Lookup and "why" | "Show me P71." then "Why was P-81 flagged?" | Finds P-71 despite the missing hyphen; the reason comes from the validation log, not from the LLM | `tests/backend/test_backend_lookup.py` |
| UC5 | Flagged, reviewed, decided | "Topo point P-96 ... elevation 12000 ..." then "send it to the reviewer", then the reviewer rejects it | Asks before sending; `PENDING APPROVAL`, then the status change is logged | TC-13; `tests/backend/test_backend_request_review.py`, `tests/backend/test_backend_review.py` |

*Table 1: the five use cases. Rule-engine test cases (TC-nn) are in `tests/fixtures/test_cases.json`; backend tests are in `tests/backend/`.*

An additional negative scenario is the database outage: the reply is `FAILED` and nothing is saved.

## 3. Objectives and evaluation metrics

| Metric | Why it matters | Target | How to measure | Result |
|---|---|---|---|---|
| Rule accuracy | the rules must reproduce known cases | 14 of 14 planted cases | `python -m src.rules.demo` after seeding (section 8) | 14 PASS, 0 mismatch |
| Rule coverage | every rule must be exercised | 12 of 12 rules triggered | `tests/fixtures/test_cases.json` (rule engine report) | 12 of 12 |
| False-success count | a user must never be told "saved" when it was not | 0 | forced-failure tests; deliberately removing the safeguard must break them | 0; the break makes 4 tests fail |
| Clarification | missing information is asked for, not rejected | every incomplete record gives `NEEDS_INFO` with the field names | TC-03 and the multi-turn test | met |
| Extraction accuracy (real model) | a wrong or invented field would corrupt a record | no wrong or invented field | `python -m src.evaluation.extraction_eval --provider gemini --repeats 3 --pace 5` on 34 messages (section 10) | original prompt: 94 of 102 exactly right, 3 wrong values, 4 invented fields; after a two-line prompt fix: 101 of 102 (the one miss was an HTTP 503 from the service); the same prompt on BITS Prayogshala: 102 of 102, no failed call |
| Validation time | validation must not slow the chat | under 50 ms per record | average of 10 runs over the 14 planted cases | 1.8 ms (development laptop, rule engine report) |
| Automated tests | the build must stay green | all pass | `python -m pytest -q tests --ignore=tests/test_e2e_ui_integration.py` | 231 of 231 |

*Table 2: metrics, how each is measured, and the result.*

## 4. Architecture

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

*Table 3: module responsibilities.*

Design document: `docs/DESIGN.md`, one document for the whole system. Part 1 is the overview and the coverage of the design requirement; part 2 is the data model and rule engine; part 3 is the backend (architecture, components, pipeline, error handling, and the combined technology table); part 4 is the chat interface (conversation state and verification); part 5 is the dialogue manager and language-model access (components, model settings, labels, error handling). How other modules use the rule engine, with a function reference: `docs/interfaces.md`. Backend contract for the dialogue manager and the UI: `docs/API_CONTRACT.md`.

### Backend API

| Action | Endpoint | Can it write? |
|---|---|---|
| Check a record | `POST /validate` | no |
| Save a record | `POST /submit` | yes, only if every rule passed |
| Dry run | `POST /simulate` | no (labelled `SIMULATED`) |
| Send a flagged record to a reviewer | `POST /request-review` | yes (`PENDING APPROVAL`) |
| Reviewer decision | `POST /approve`, `/hold`, `/reject` | yes (status change) |
| Find, show and explain points | `GET /search`, `/points/{id}`, `/points/{id}/log` | no |
| Is the server up | `GET /health` | no |

*Table 4: the 11 backend endpoints.*

Every reply, errors included, has the same shape: `label`, `message`, `point_id`, `validation_status`, `errors`, `missing_fields`, `record` and `data`. Bad requests, unknown URLs and crashes also come back in this shape, as `FAILED`. The full contract with real example replies is in `docs/API_CONTRACT.md`.

### Chat interface behaviour

- Sends record turns to `POST /submit` and keeps the returned record when clarification is needed.
- A "just check, do not save" request goes to `POST /simulate` instead: the reply is `SIMULATED`, nothing is saved, and "save it" then submits the same record.
- Routes each chat turn through `src.dialogue.manager.handle_message`; the manager uses the shared API client, and the backend is the only layer that saves records.
- Supports searching points, viewing flagged-point logs, requesting review for a flagged record, and reviewer approve, hold and reject actions.
- Asks for an explicit yes or no before sending a flagged record for reviewer approval.
- Shows `"<label>: <message>"` when the backend supplies a label, otherwise just the message.
- Keeps the record after a backend failure so the user can retry; clears it after a confirmed save or review request.
- **Start new conversation** begins a fresh chat.
- Introduces field-surveyor, reviewer/QA and project-coordinator personas. They are examples only: the prototype has no authentication or role enforcement.
- Uses the survey-themed light palette configured in `.streamlit/config.toml`, and shows complete and multi-turn synthetic examples and the backend connection status in the sidebar.

The example record and coordinates are synthetic test data only.

## 5. Technology decisions and trade-offs

| Need | Choice | Why | Trade-off or alternative |
|---|---|---|---|
| Backend framework | FastAPI with uvicorn | typed request models, automatic `/docs`, in-process test client, one command to run | Flask has no built-in request validation; Django is too heavy |
| Storage | SQLite through Python's `sqlite3` | no server, one file, in the standard library, easy to reproduce | PostgreSQL or MySQL need a server; SQLite allows one writer at a time |
| Validation | deterministic rules in one module | every rejection names a rule and a reason; the same input gives the same answer | letting the LLM judge validity would not be repeatable or explainable |
| Language model | Gemini `gemini-3.5-flash-lite` over its REST API, temperature 0.0; an offline fake extractor for tests | the model only turns text into fields; validity stays with the rules | needs internet and a key; automated tests cannot cover Gemini's behaviour |
| API style | one endpoint per action, one reply shape, the label decided by `label_for_write` | each action is tested and logged alone; a failed write can never be labelled `SUCCESS` | a single `/chat` endpoint would hide the logic and be hard to test |
| User interface | Streamlit chat page | Python only, started with one command next to the backend | no login or roles in the prototype |
| Deployment | two local processes: backend on port 8000, UI on port 8501, on a developer machine or BITS Prayogshala | nothing to host; anyone can run it with the commands in section 8 | no authentication or TLS; not meant for many simultaneous users |

*Table 5: technology decisions.*

### Design choices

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

## 6. Prerequisites

- Python 3.11 or newer (the pinned libraries need it). Tested on Python 3.14.6 (macOS) and 3.12.3 (Linux, BITS Prayogshala).
- `pip` and internet access to install the libraries. No GPU.
- **LLM (optional):** the default extractor calls Google Gemini, model `gemini-3.5-flash-lite` (set with `GEMINI_MODEL`), and needs a `GEMINI_API_KEY`. Create a free key in Google AI Studio (https://aistudio.google.com/apikey) and put it in `.env` (section 7). Without a key, run with `LLM_PROVIDER=fake`, which uses a deterministic offline extractor.

## 7. Setup and installation

macOS or Linux (including a Prayogshala terminal):

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env          # only needed for Gemini; then put your own key in .env
```

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env   # only needed for Gemini
```

`.env` is ignored by git; never commit a key. The libraries are pinned in `requirements.txt` (section 11).

## 8. Run

Terminal 1, the backend (it seeds `data/survey.db` if the file is missing):

```bash
python -m src.api.main --port 8000
```

Terminal 2, the chat UI:

```bash
python -m streamlit run src/ui/app.py
```

Check that the backend is up with `curl localhost:8000/health`. Open the local URL Streamlit prints (normally `http://localhost:8501`); the sidebar shows the backend connection status, and `SURVEY_API_URL` (set before starting Streamlit) points the UI at a different backend URL. For a run without an LLM key, set `LLM_PROVIDER=fake` in the terminal that starts Streamlit (`export LLM_PROVIDER=fake`, or `$env:LLM_PROVIDER = "fake"` in PowerShell).

To rebuild the database and run the rule-engine demo on its own:

```bash
python -m src.data.seed          # builds data/survey.db and the planted test cases
python -m src.data.export_csv    # optional: writes the source data as CSV files to data/source_data/
python -m src.rules.demo         # validates the 14 planted cases and prints PASS or MISMATCH
```

| Variable | Purpose | Default |
|---|---|---|
| `GEMINI_API_KEY`, `GEMINI_MODEL` | LLM access (see `.env.example`) | none, `gemini-3.5-flash-lite` |
| `LLM_PROVIDER` | `gemini` or `fake` (offline) | `gemini` |
| `SURVEY_API_URL` | where the UI and dialogue manager find the backend | `http://127.0.0.1:8000` |
| `SURVEY_DB_PATH` | use another database file | `data/survey.db` |
| `SURVEY_TIMEZONE` | time zone for "now" and for timestamps with an offset, instead of the machine's | `Asia/Kolkata` |
| `SURVEY_FORCE_DB_FAILURE` | `1` simulates a database outage (for the failure demo) | off |

*Table 6: environment variables.*

**Failure recovery.** Restart with `SURVEY_FORCE_DB_FAILURE=1 python -m src.api.main` and send any record: the reply is `FAILED` and nothing is saved. Restart without the variable and a new record (for example `P-91`) is saved again. To keep your real `data/survey.db` untouched during a demo, add `SURVEY_DB_PATH=/tmp/demo.db`.

Interactive API documentation is served at `http://localhost:8000/docs` while the backend runs.

## 9. Expected input and output

Chat, with the offline extractor (see section 7 of the report, `report/REPORT.md`):

> **Surveyor:** Submit control point P-922 for PRJ-01, WGS84, lat 13.045, lon 77.596, 10:32 today, surveyor S-03, instrument GNSS-R1.
> **Assistant:** `P-922 is missing: elevation. What is the elevation?`
> **Surveyor:** 912.4 m.
> **Assistant:** `SUCCESS: P-922 passed all checks and was saved. Would you like to check another point?`

Backend alone (the same two steps over HTTP; `label` is `null` while nothing has been done):

```bash
curl -s -X POST localhost:8000/submit -H 'Content-Type: application/json' -d '{"record":{"point_id":"P-90","project_id":"PRJ-01","point_type":"control","coord_system":"WGS84","lat":13.045,"lon":77.596,"observed_at":"2026-12-05T10:32:00","surveyor":"S-03","instrument":"GNSS-R1"}}'
# -> "label": null, "validation_status": "NEEDS_INFO", "missing_fields": ["elevation"]
# the same record with "elevation": 912.4 added
# -> "label": "SUCCESS", "message": "P-90 passed all checks and was saved."
```

## 10. Tests

```bash
python -m pytest -q tests --ignore=tests/test_e2e_ui_integration.py     # 231 passed
```

| Area | Command | Passed |
|---|---|---|
| Rule engine | `python -m pytest -q tests/test_rules.py` | 31 |
| Backend | `python -m pytest -q tests/backend` | 149 |
| Dialogue, UI service, clock and extraction-evaluation scoring | the remaining files in `tests/` | 51 |
| Whole suite | the command above | 231 |

*Table 7: automated tests.*

The service tests (`tests/test_e2e_ui_service.py`) use a fake API client to cover individual chat behaviours. The integration tests (`tests/test_e2e_ui_integration.py`) drive the Streamlit chat widget with `AppTest`, call the real FastAPI routes through `TestClient`, and use a temporary SQLite database. They cover WGS84 and UTM submissions, clarification, flagged-record correction, review confirmation, invalid projects and UTM zones, lookups, and database failure recovery. Both use the deterministic offline extractor, so the scenarios run without a Gemini key and do not cover Gemini's behaviour. That is measured separately, below.

The UI tests need Streamlit (installed by `requirements.txt`): `python -m pytest -q tests/test_e2e_ui_service.py tests/test_e2e_ui_integration.py`. Run every test, including the UI integration tests, with `python -m pytest -q` (249 passed with Streamlit 1.54.0).

`AppTest` checks Streamlit chat interactions in-process; it does not replace a live demonstration on BITS Prayogshala or its screenshots, and the automated tests do not create or claim those screenshots. The chat interface's evaluation tables, transcripts, metric definitions, limitations and technical challenge are in section 6.4 of the report (`report/REPORT.md`).

### Measuring the language model

The 231 tests use the offline extractor, so they cannot show how the real model behaves. `src/evaluation/extraction_eval.py` sends 34 team-written messages (`tests/fixtures/extraction_cases.json`) to the extractor, 3 times each, and scores the intent and every field against the expected answer. It writes a raw per-call log and a summary to `evidence/extraction_eval/`.

```bash
python -m src.evaluation.extraction_eval --provider fake                                  # offline baseline, a second
python -m src.evaluation.extraction_eval --provider gemini --repeats 3 --pace 5 --run-id my-run   # needs GEMINI_API_KEY, about 16 minutes
```

| Run | Exactly right | Wrong values | Invented fields | Failed calls |
|---|---|---|---|---|
| Offline regex extractor (34 calls) | 23 of 34 | 1 | 0 | 0 |
| Gemini, original prompt (102 calls) | 94 of 102 | 3 | 4 | 0 |
| Gemini, after a two-line prompt fix (102 calls) | 101 of 102 | 0 | 0 | 1 (HTTP 503) |
| Gemini, same prompt, run on BITS Prayogshala (102 calls) | 102 of 102 | 0 | 0 | 0 |

*Table 7a: extraction results. The last row is the run on BITS Prayogshala (Linux, Python 3.13.9, run id and file prefix `lab-gemini-3x`; median 3.6 s per call, identical answer on all three repeats for 31 of 34 messages). The offline extractor gave the same 23 of 34 there (run id `lab-offline`). Source: `evidence/extraction_eval/`.*

It found a real defect: for "p 95 boundary, ..." Gemini returned the ID `95`, and the rule engine accepted it as valid. The prompt now states the ID format. Read the caveats in `evidence/extraction_eval/README.md` before quoting these numbers: the same 34 messages found the problems and confirmed the fix, so the second Gemini row is optimistic; and a first run at a faster pace hit the provider's rate limit (HTTP 429 on 25 of 102 calls) and is kept only as a record of that.

## 11. Reproducibility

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

*Table 8: what is needed to repeat the results.*

## 12. Limitations

Planned for Phase II: coordinate transformation between WGS84 and UTM, real site polygons and a map view, anomaly analysis, and survey-document retrieval that cites the specification behind each rule.

- **Dialogue (LLM integration):** the dialogue extractor does the free-text parsing. The offline fake extractor recognises only a limited set of phrases and formats.
- **Data and rules:** only WGS84 and UTM zone 43; the site boundary is a rectangle; one global elevation range; duplicates are detected by point ID only; SQLite allows one writer at a time.
  - **Input checks:** IDs are not format-checked (`p90` is stored apart from `P-90`), and some rejections use loose wording (`UTM 44N` is flagged as an unsupported system, `lat = "abc"` as out of range). A real Gemini run returned `95` for "p 95" and the rules accepted it; the prompt now states the ID format, but a rule would be the proper defence. *Phase II:* enforce the ID pattern and add clearer messages.
- **Backend and actions:** the reviewer endpoints have no login or role checks; this is outside the Phase I scope.
- **UI and evaluation:**
  - The UI is not an authentication boundary: the personas are guidance, not access control.
  - `AppTest` does not replace a live BITS Prayogshala demonstration or its screenshots.
  - Gemini was measured on 34 messages written by the team, not by surveyors, and the same messages were used to tune the prompt, so the figure after the fix is optimistic. Real-user usability has not been evaluated.

Details: section 9 of the report (`report/REPORT.md`).

## 13. Team and ownership

| Member | Registration No. | GitHub account | Module | Owned source |
|---|---|---|---|---|
| Sai Kumar T S | 2025AA05572 | `saikumarbecse-max` (commits as SaiKumarBits) | LLM integration and dialogue management | `src/dialogue/`, `tests/test_dialogue.py` |
| Jeevitha A | 2025AA05523 | `jeevz18` | Synthetic data and rule engine | `src/data/`, `src/rules/`, `tests/test_rules.py`, `tests/fixtures/` |
| Dayashri D | 2025AA05351 | `2025aa05351-source` | Backend API and action layer | `src/api/app.py`, `src/api/main.py`, `src/tools/`, `src/clock.py`, `src/evaluation/`, `tests/backend/`, `tests/test_clock.py`, `tests/test_extraction_eval.py` |
| Spoorthy N Kumar | 2025AB05027 | `kumspo` | Chat UI, testing and evaluation | `src/ui/`, `src/api/client.py` (shared HTTP client), `tests/test_e2e_*.py` |

*Table 9: members, their GitHub accounts and the source each one owns.*

## 14. Repository layout

```
src/
  clock.py              the survey time zone and the current time in it
  api/
    app.py              routes, request models, request logging, error handlers
    main.py             startup: seed the database if missing, then serve
    client.py           HTTP client for the backend, shared by the dialogue manager and the UI
  tools/                one file per backend action
    validate.py         check a record, write nothing
    submit.py           validate, then save only if it passed
    simulate.py         dry run of submit
    request_review.py   save a flagged record as PENDING_APPROVAL
    review.py           approve, hold, reject
    lookup.py           find, show and explain points
    labels.py           the four labels and the no-false-success rule
    result.py           the one reply shape (ActionResult)
    ids.py              point ID cleanup
    reviewable.py       what a reviewer can take on
  rules/                validation rules and thresholds
    config.py           every threshold in one place
    validator.py        the rules and validate_record()
    demo.py             validates the planted cases (used in the demo video)
  data/                 schema, seed data, database helpers
    schema.sql          database tables
    db.py               helper functions other modules call
    seed.py             synthetic data generator (fixed seed, so reproducible)
    export_csv.py       exports the synthetic data as CSV files
  dialogue/             dialogue manager, LLM access, conversation state
    manager.py          extracts the intent, calls the backend, keeps the context
    extractor.py        turns the user's sentence into an intent plus record fields
    llm.py              LLM access: Gemini (default) or the offline fake extractor
    replies.py          wording of the answers and the status labels
    state.py            conversation state for one chat session
  ui/                   Streamlit chat page
    app.py              Streamlit chat interface
    service.py          thin Streamlit adapter for the dialogue manager
    api_client.py       compatibility import for the shared API client
tests/
  test_rules.py               rule engine tests (31)
  backend/                    backend tests (149)
  test_dialogue.py            dialogue tests
  test_clock.py               survey time zone tests (3)
  test_e2e_ui_service.py      UI service tests with a fake API client
  test_e2e_ui_integration.py  UI integration tests (Streamlit AppTest, real routes, temporary SQLite database)
  fixtures/                   the 14 planted test cases (for the UI tests)
data/
  source_data/        CSV export of the synthetic data
  survey.db           generated, not committed
docs/
  API_CONTRACT.md       API contract for the dialogue manager and the UI
  DESIGN.md           the one design document: architecture, components, pipeline, data model, error handling, technology decisions
  interfaces.md       how other parts use the rule engine (function reference)
  HANDOVER_DATA_RULES.md      what Members 1, 3 and 4 do next
  HANDOVER_BACKEND.md      backend handover notes
  member2/            report sections, video script, Git steps
  member3/, member4/  report sections for the backend and the UI
evidence/             one flat folder: app_* (end-to-end chat screenshots, backend log), backend_* (backend notebook); index in evidence/README.md
.streamlit/config.toml   survey-themed light palette for the chat page
requirements.txt, .env.example
```

## 15. AI assistance and sources

AI coding assistants were used in this project. The disclosure is in section 12 of the report (`report/REPORT.md`) and is covered by the declaration in `CONTRIBUTIONS.md`. At run time the system calls the Gemini API only to extract fields from the user's text (section 11).

Sources: FastAPI (https://fastapi.tiangolo.com), Streamlit (https://streamlit.io), SQLite (https://sqlite.org), Google Gemini API (https://ai.google.dev/gemini-api/docs). All survey data in this repository is invented for the project.
