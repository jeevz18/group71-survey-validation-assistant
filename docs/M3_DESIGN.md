# Module 3 design: backend API and action layer

**Owner:** Dayashri D (2025AA05351), Member 3
**Depends on:** Module 2 (data and rule engine, Jeevitha A). **Used by:** Module 1 (dialogue manager, Sai Kumar T S) and Module 4 (chat UI and tests, Spoorthy N Kumar).
**Scope:** `src/api/` and `src/tools/`. Contract with examples: `docs/API_FOR_M1.md`. All data is synthetic test data.

Diagrams are Mermaid: they render on GitHub and in VS Code's Markdown preview.

Figure and table numbers restart in this document. The coordinator renumbers them when the sections are merged into the report.

## 1. Coverage of the D2 requirement

| D2 item | Where it is covered | Other parts |
|---|---|---|
| High-level architecture diagram | Figure 1 (all four modules) | Dialogue and UI internals: Sai, Spoorthy |
| Component diagram | Figure 2, Table 2 | Module 2 components: its Table 2 |
| User-to-response pipeline | Figure 3, Table 3 | |
| Data flows | Figures 1 and 3 | Database tables: Module 2, Figure 2 |
| Action logic and status labels | Figure 4, Table 4 | Rule logic: Module 2, Figure 3 |
| Error handling | Table 5 | |
| Technology decision table (combined) | Table 6 | Rows for Modules 1 and 4 are filled in by their owners |
| Module interface description | `docs/API_FOR_M1.md` (full contract with examples) | Module 2's functions: its Table 3 |

*Table 1: D2 requirements and where each is covered.*

## 2. Purpose and responsibilities

Module 3 sits between the chatbot and the database. It turns a request into an action, runs it, and reports the outcome with one of four honest labels.

**It does:**
- Expose one HTTP endpoint per action (validate, submit, simulate, request review, approve, hold, reject, and three lookups).
- Call Module 2's `validate_record`, `save_point`, `update_status` and read functions. It never writes SQL.
- Label every outcome `SUCCESS`, `SIMULATED`, `PENDING APPROVAL` or `FAILED`, and report `SUCCESS` only when the database confirmed the write.
- Answer every request, errors included, in one reply shape (`ActionResult`).
- Log every request, and own the startup command (seed the database if missing, then serve).

**It does not:**
- Decide whether a record is valid. That is the rule engine's job (Module 2).
- Interpret the user's text or choose which endpoint to call. That is the dialogue manager's job (Module 1).
- Authenticate users. See Section 9.

## 3. Architecture

```mermaid
flowchart LR
    subgraph M4["Module 4 - chat UI"]
        UI["Streamlit chat UI"]
    end
    subgraph M1["Module 1 - dialogue"]
        DM["Dialogue manager<br/>LLM + conversation state"]
    end
    subgraph M3["Module 3 - backend, one process"]
        API["FastAPI<br/>src/api"]
        ACT["Action layer<br/>src/tools"]
        subgraph M2["Module 2 - library in the same process"]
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

    classDef m4 fill:#e3f2fd,stroke:#1565c0,color:#0d47a1
    classDef m1 fill:#ede7f6,stroke:#5e35b1,color:#311b92
    classDef m3 fill:#fff3e0,stroke:#e65100,color:#bf360c
    classDef m2 fill:#e0f2f1,stroke:#00695c,color:#004d40
    classDef ext fill:#eceff1,stroke:#455a64,color:#263238
    class UI m4
    class DM m1
    class API,ACT m3
    class RULES,DBH m2
    class LLM,DB ext
    style M4 fill:#eef6fe,stroke:#1565c0
    style M1 fill:#f4f0fb,stroke:#5e35b1
    style M3 fill:#fff8ef,stroke:#e65100
    style M2 fill:#edf7f6,stroke:#00695c 
```

*Figure 1: System architecture. The user's text goes through the Streamlit UI (Module 4) to the dialogue manager (Module 1), which uses the LLM to extract intent and fields. The manager calls the backend (Module 3) over HTTP. The backend calls Module 2 inside the same Python process, and Module 2 reads or writes the SQLite file. The reply returns along the same path. The UI and dialogue manager run in the Streamlit process; the API and data/rule modules run in the backend process.*

The Streamlit process calls `src.dialogue.manager.handle_message` once per turn. The manager extracts the intent and uses the shared `src.api.client.ApiClient` to call this backend over HTTP; the manager does not access Module 2 directly. Module 3 runs as one process started with `python -m src.api.main`. Module 2 is a library inside it, so there is no second server, no network hop to the database and no key needed for the backend.

## 4. Components

```mermaid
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
    M2["Module 2<br/>validator.py (12 rules), db.py"]

    REQ --> APP
    APP --> RO
    APP --> WR
    SIM -. calls .-> VAL
    SUB -. calls .-> VAL
    RR -. calls .-> VAL
    RO --> M2
    WR -- reads and writes --> M2
    RO -.-> SHARED
    WR -.-> SHARED

    classDef http fill:#e3f2fd,stroke:#1565c0,color:#0d47a1
    classDef writes fill:#fff3e0,stroke:#e65100,color:#bf360c
    classDef readonly fill:#e8f5e9,stroke:#2e7d32,color:#1b5e20
    classDef shared fill:#eceff1,stroke:#455a64,color:#263238
    classDef m2 fill:#e0f2f1,stroke:#00695c,color:#004d40
    class REQ,APP http
    class SUB,RR,REV writes
    class VAL,SIM,LOOK readonly
    class SHARED shared
    class M2 m2
    style HTTP fill:#1565c022,stroke:#1565c0
    style TOOLS fill:#455a6418,stroke:#455a64
    style RO fill:#2e7d3222,stroke:#2e7d32
    style WR fill:#e6510022,stroke:#e65100
```

*Figure 2: Module 3 components. The HTTP layer hands each request to one action. Submit, simulate and request review call validate first, so they can never disagree with it. Green actions never write to the database; orange actions can. Every action uses the shared labels, reply shape and ID cleanup, and reaches the data only through Module 2.*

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

*Table 2: Module 3 components and their responsibilities. About 600 lines in total, in files of 11 to 138 lines.*

## 5. User-to-response pipeline

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    box rgba(21,101,192,0.18) Module 4
        participant UI as Chat UI
    end
    box rgba(94,53,177,0.18) Module 1
        participant DM as Dialogue
    end
    box rgba(230,81,0,0.18) Module 3
        participant API as Backend
    end
    box rgba(0,105,92,0.18) Module 2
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

*Figure 3: One request from the user's text to the bot's reply. Steps 5 to 11 (the shaded band) are Module 3. If step 5 fails the request is a 422 FAILED reply; if step 6 or 8 meets a database outage the reply is FAILED. Either way the reply has the same shape.*

| Step | What happens | Owner |
|---|---|---|
| 1-3 | User text reaches the dialogue manager, which extracts a record with the LLM | Modules 4, 1 |
| 4 | Dialogue manager calls the endpoint for the chosen action | Module 1 |
| 5 | Pydantic rejects a malformed body before any action runs | Module 3 |
| 6-7 | `validate()` calls the rule engine and wraps its result | Modules 3, 2 |
| 8-9 | Only an ACCEPTED record is saved; `save_point` returns True or False | Modules 3, 2 |
| 10 | Label is chosen from the write result alone, never from validation alone | Module 3 |
| 11 | One log line: endpoint, request (cut to 300 characters), status, label | Module 3 |
| 12-14 | Reply returns; the dialogue manager words it and keeps `record` as state | Modules 1, 4 |

*Table 3: Pipeline steps and who owns each.*

**Worked example (UC2, the P-90 control point).** Turn 1 sends the record without an elevation. The rules answer NEEDS_INFO with `missing_fields = ["elevation"]`, the label is empty, nothing is saved, and the bot asks only for the elevation. Turn 2 sends the returned `record` plus `elevation: 912.4`. The rules answer ACCEPTED, `save_point` returns True, and the reply is `SUCCESS: P-90 passed all checks and was saved.`

## 6. Action logic and labels

```mermaid
flowchart TD
    subgraph ENGINE["Rule engine result - Module 2"]
        NI["NEEDS_INFO"]
        FL["FLAGGED"]
        ER["ERROR"]
        AC["ACCEPTED"]
    end
    subgraph ACTIONS["Action layer - Module 3"]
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

*Figure 4: How an action turns the rule engine's result into a label. A label is only ever SUCCESS or PENDING APPROVAL after `save_point` returned True.*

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

*Table 4: Actions, labels and what is saved. Points move through PENDING_APPROVAL, ON_HOLD, ACCEPTED and REJECTED as in Module 2's status lifecycle (its Figure 4). A rejected point can be corrected and submitted again.*

## 7. Error handling and "never fake success"

| What goes wrong | Layer that handles it | Result |
|---|---|---|
| Body is not JSON, wrong shape, empty ID, missing query | Pydantic and a 422 handler | 422, `FAILED`, logged as a warning without echoing the input |
| Unknown URL or wrong HTTP method | routing handler | 404 or 405, `FAILED`, same shape |
| Database missing or forced down (`SURVEY_FORCE_DB_FAILURE=1`) | Module 2 returns ERROR; lookups and reviewer actions catch `DatabaseUnavailable` | `FAILED`, nothing changed |
| `save_point` or `update_status` returns False | `label_for_write` | `FAILED`, never `SUCCESS` |
| Point already exists when sending to review | `request_review` | `FAILED` with the engine's reason; no write attempted |
| Missing or unreadable data, or an unknown project, type or system, when sending to review or approving | `request_review`, `approve` | `FAILED` with the reason; nothing saved or changed |
| Anything unexpected | catch-all handler | traceback logged, 500, `FAILED` |
| Seeding fails at startup | `ensure_database` | warning logged, server keeps running, replies say `FAILED` |

*Table 5: How Module 3 behaves when something goes wrong. In every case it reports the failure in the standard shape; it never crashes and never reports a save that did not happen.*

**Logging.** Every request writes one line: endpoint, input (at most 300 characters), validation status and label. `FAILED` results and rejected requests are logged as warnings, unexpected errors as errors with a traceback. `/health` is not logged, because probes would flood the log.

## 8. Technology decisions

| Need | Choice | Reason | Alternative and why not | Owner |
|---|---|---|---|---|
| Web framework | **FastAPI** | in the suggested stack; typed request models; automatic `/docs`; in-process test client | Flask: no built-in request validation. Django: far too heavy for a few endpoints | M3 |
| Server | **uvicorn** | the standard server for FastAPI; one command | gunicorn: more setup, no benefit here | M3 |
| Request checking | **Pydantic models** | a malformed body is rejected before any action runs | manual `if` checks in every route: repeated and easy to miss | M3 |
| Reply shape | **One dataclass, `ActionResult`** | the dialogue manager and UI need no special cases, even for errors | different shapes per endpoint, or HTTP errors for failures: callers would handle two formats | M3 |
| API style | **One endpoint per action** | each action is tested, logged and explained on its own; the LLM only chooses which to call | a single `/chat` endpoint: hides the logic, hard to test deterministically | M3 |
| Dry run | **Separate `/simulate` endpoint** | the caller says per request that nothing is saved | a server-wide dry-run switch: could leave the server silently not saving real data | M3 |
| Labels | **`Label` enum plus `label_for_write`** | one place guarantees that SUCCESS follows a confirmed write | label strings written in each action: easy to mark a failed save as success | M3 |
| Failure demo | **`SURVEY_FORCE_DB_FAILURE=1`** (from Module 2) | the outage can be shown live and recovered by restarting | only mocking in tests: nothing to show in the video | M3 |
| Logging | **Python `logging`**, one line per request | no extra library; enough to trace a request | structured logging stack: too heavy for Phase I | M3 |
| Testing | **pytest** with FastAPI's test client | endpoints tested in-process, with a temporary database per test | live `curl` only: not repeatable | M3 |
| Startup | **Seed the database if missing** in `main.py` | one command works on a fresh clone | a manual seed step: easy to forget | M3 |
| Storage | **SQLite** | in the suggested stack; one file; standard library | PostgreSQL or MySQL: needs a server | M2 |
| Validation logic | **Plain Python rules**, thresholds in `config.py` | deterministic and unit-testable; the LLM cannot approve records | LLM judging validity: not repeatable | M2 |
| Synthetic data | **Seeded Python generator** (seed 42) | identical data on every machine | hand-made CSV: hard to keep consistent | M2 |
| LLM and extraction | **Gemini JSON extraction** (`gemini-3.5-flash-lite` by default); deterministic fake provider for tests | converts user language into constrained intent/field JSON; validation remains deterministic | handwritten parser only: too limited for free-form language | M1 |
| Dialogue state | **In-memory session state** keyed by `session_id`; `handle_message` routes through Module 3's API client | supports clarification and correction without repeating earlier fields; keeps M2 behind M3 | stateless turns: loses multi-turn record context | M1 |
| Chat UI | **Streamlit** with a thin `ChatService` adapter that calls `handle_message`; API calls use the shared client | Python-native UI, persistent Streamlit session ID, and in-process `AppTest` | UI calling database or validation functions directly: bypasses the backend action boundary | M4 |

*Table 6: Combined technology decision table. Module 2's rows are summarised from its Table 5; Module 1 and Module 4 rows reflect the current implementation.*