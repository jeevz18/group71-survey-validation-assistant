# Report sections: Dayashri D (2025AA05351), Member 3, backend API and action layer

Figures 1 to 4 and Tables 1 to 6 are in `docs/M3_DESIGN.md`.

---

## 1. Architecture diagrams and data flow (D2, Module 3's part)

Module 3 sits between the chatbot and the database. The user's text goes through the chat UI (Module 4) to the dialogue manager (Module 1), which extracts a record with the LLM. The dialogue manager calls the backend over HTTP. The backend runs one action per request, calls Module 2 (rule engine and database helpers) inside the same Python process, and answers with one reply shape. The reply returns along the same path.

| Figure (in `docs/M3_DESIGN.md`) | Shows | Used as |
|---|---|---|
| Figure 1 | System architecture: all four modules, the LLM API and the SQLite file | architecture diagram |
| Figure 2 | Module 3 components: the HTTP layer, the actions that can write and the ones that never write, the shared files, Module 2 | component diagram |
| Figure 3 | User-to-response pipeline in 14 numbered steps (steps 5 to 11 are Module 3) | pipeline |
| Figure 4 | How the rule engine's result becomes a label: SUCCESS, SIMULATED, PENDING APPROVAL or FAILED | data flow |

The Streamlit `ChatService` calls Module 1's `handle_message` once per turn. The dialogue manager calls the shared API client for Module 3 actions; only the backend reaches Module 2 for validation and persistence.

## 2. Design choices and technology decision table

| Need | Choice | Why | Alternative considered |
|---|---|---|---|
| Web framework | FastAPI | in the suggested stack; typed request models; automatic `/docs`; in-process test client | Flask: no built-in request validation. Django: too heavy |
| Server | uvicorn | the standard server for FastAPI; one command | gunicorn: more setup, no benefit here |
| Request checking | Pydantic models | a malformed body is rejected before any action runs | manual `if` checks in every route: repeated and easy to miss |
| Reply shape | One dataclass, `ActionResult` | the dialogue manager and UI need no special cases, even for errors | different shapes per endpoint, or HTTP errors for failures: callers would handle two formats |
| API style | One endpoint per action | each action is tested, logged and explained on its own; the LLM only chooses which to call | a single `/chat` endpoint: hides the logic, hard to test |
| Dry run | Separate `/simulate` endpoint | the caller says per request that nothing is saved | a server-wide dry-run switch: could leave the server silently not saving real data |
| Labels | `Label` enum plus `label_for_write` | one place guarantees SUCCESS follows a confirmed write | label strings in each action: easy to mark a failed save as success |
| Reviewer scope | A named list of blocking rules (`BLOCKING_RULES`); plausibility flags stay reviewable | a reviewer can judge an unusual value, but not data that is missing, unreadable or names something that does not exist | letting a reviewer approve anything: such data would end up ACCEPTED |
| Failure demo | `SURVEY_FORCE_DB_FAILURE=1` (from Module 2) | the outage can be shown live and recovered by restarting | only mocking in tests: nothing to show in the video |
| Logging | Python `logging`, one line per request | no extra library; enough to trace a request | a structured logging stack: too heavy for Phase I |
| Testing | pytest with FastAPI's test client | endpoints tested in-process, with a temporary database per test | live `curl` only: not repeatable |
| Startup | Seed the database if missing | one command works on a fresh clone | a manual seed step: easy to forget |

**Main design choice: success is only reported if the database confirms the write.** In `submit`, the label comes from `label_for_write(saved)`. If `save_point` returns False, the label is FAILED, whatever else happened, so the bot can never say "saved" when it was not.

## 3. Results

| Check | Result | How measured |
|---|---|---|
| Module 3 tests | **146 / 146 passed** | `pytest -v tests/m3` |
| Whole repository tests | **199 / 199 passed** (Module 2 has 31), excluding Module 4's Streamlit UI tests, which need Streamlit installed | `pytest -q tests --ignore=tests/test_e2e_ui_integration.py` |
| Endpoints | **11**, all replying in one shape, errors included | `tests/m3/test_m3_contract.py` |
| False success (a failed write reported as saved) | **0 cases**; removing the safeguard on purpose makes 4 tests fail | forced-failure tests and a deliberate break |
| Bad data reaching ACCEPTED through a reviewer | **0 cases**: a flagged record with no project, an unreadable number and an unknown project are refused with FAILED; a readable flagged record still goes through | `tests/m3/test_m3_request_review.py`, `tests/m3/test_m3_review.py` and a live run |
| Failure recovery | outage gives FAILED and nothing saved; restart gives SUCCESS | `SURVEY_FORCE_DB_FAILURE=1`, tests and a live run |
| Response time | `/validate` median 3.5 ms, 95th percentile 5.8 ms; `/submit` median 4.0 ms, 95th percentile 7.5 ms | 300 requests each over localhost, SQLite, macOS development machine |

## 4. Code implementation (Module 3)

**Owner:** Dayashri D (2025AA05351)
**Files:** `src/api/app.py`, `src/api/main.py`, `src/tools/validate.py`, `submit.py`, `simulate.py`, `request_review.py`, `review.py`, `reviewable.py`, `lookup.py`, `labels.py`, `result.py`, `ids.py`, `tests/m3/`, `docs/API_FOR_M1.md`, `docs/M3_DESIGN.md`, `README_M3.md`, `requirements.txt` (backend libraries)

**What it does.** Eleven endpoints turn the chatbot's requests into actions: validate, submit, simulate, request review, approve, hold, reject, three read-only lookups, and a health check. Submit saves only a record that passed every rule. A flagged record can be sent to a reviewer as PENDING APPROVAL, and a reviewer can approve, hold or reject it.

**Reviewer checks.** A reviewer judges unusual but readable values, such as an elevation of 12000 m or a point outside the site. A flagged record that also has a required field missing, a value that cannot be read as a number or timestamp, impossible coordinates, or a project, point type or coordinate system that does not exist is refused with FAILED, because there is nothing a reviewer could judge. (A record that is only missing a field is not refused: it gets the normal question, with no label.) Approving re-reads the stored point and applies the same check, so older rows are covered too. Reject and hold still work on such records. An approval with no reviewer note is logged as "no reason given" together with the flags it accepted. Once a point is ACCEPTED, the "why was it flagged?" answer presents its earlier errors as history.

**One reply shape.** Every reply, errors included, has the fields `label`, `message`, `point_id`, `validation_status`, `errors`, `missing_fields`, `record` and `data`. A bad request, an unknown URL, a database outage and an unexpected crash all come back as FAILED in this same shape. The dialogue manager keeps `record` as the conversation state.

**Logging.** Every request writes one line: endpoint, input (cut to 300 characters), validation status and label. FAILED results and rejected requests are logged as warnings, and unexpected errors as errors with a traceback.

**Evidence from the running backend** (fresh database; the P-90 example from the Team Guide):

```
GET  /health                          -> label null,      "Backend is up."
POST /submit  P-90, no elevation      -> label null,      "P-90 is missing: elevation."   missing_fields ["elevation"]
POST /submit  P-90, elevation 912.4   -> label SUCCESS,   "P-90 passed all checks and was saved."

SURVEY_FORCE_DB_FAILURE=1 (simulated outage)
POST /submit  P-91                    -> label FAILED,    "P-91 could not be checked because the survey database is unavailable. Nothing was saved."
```

Reviewer checks, (fresh database)

```
POST /request-review no project_id                   -> null              "P-601 is missing: project_id."
POST /request-review no project_id, elevation 12000  -> FAILED            "P-602 cannot be sent for review: required details are missing (project_id). Please correct it first. Nothing was saved."
POST /request-review lat "abc"                       -> FAILED            "P-603 cannot be sent for review: lat must be a number. Please correct it first. Nothing was saved."
POST /request-review project PRJ-99                  -> FAILED            "P-604 cannot be sent for review: Project 'PRJ-99' does not exist. Please correct it first. Nothing was saved."
POST /request-review elevation 12000                 -> PENDING APPROVAL  "P-605 was sent to a reviewer for approval."
POST /approve        P-605                           -> SUCCESS           "P-605 status changed to ACCEPTED."
```

**Reproducibility:** Python 3.14.6 on macOS 26.7.1, fastapi 0.165.1, uvicorn 0.55.0, httpx2 2.18.0, pytest 9.2.0 (all pinned in `requirements.txt`), SQLite from the Python standard library. Commands are in `README_M3.md`.

**Technical challenge and solution.**
*Challenge:* the bot must never say an action succeeded when it did not. A write can fail even when the record is valid: the database refuses it, is down, or the code crashes mid-action, or a reviewer update fails.
*Solution:* one function, `label_for_write(saved)`, is the only source of SUCCESS, and it checks the write result. Every action validates, writes, then labels from the write. Tests force each write to fail and check for FAILED. To confirm those tests really work, the safeguard was removed on purpose and 4 tests failed (three in Module 3, and Module 1's dialogue test that checks the chat end to end); restoring it brought all 199 back to passing. Full write-up: `docs/member3/technical_challenge.md`.

## 5. Limitations

All of these are planned for Phase 2.

- **Simultaneous reviewer decisions.** Two reviewers deciding one point at the same moment can both get SUCCESS, and the later decision overwrites the earlier. *Phase 2:* check the status in the same write.
- **Server clock.** Times are compared with the machine's own clock, so the backend must run on a machine set to India time. *Phase 2:* one configured time zone.
- **Input checks.** IDs are not format-checked (`p90` is stored apart from `P-90`), and some rejections use loose wording (`UTM 44N` is flagged as an unsupported system, `lat = "abc"` as out of range). *Phase 2:* enforce the ID pattern and add clearer messages.
- **Check-only requests from the chat.** `/simulate` works over the API, but the chat saves "just check, do not save" as a normal record. *Phase 2:* a check-only intent that calls `/simulate`.

## 6. Data-safety statement

Module 3 stores nothing of its own: it reads and writes only the synthetic SQLite database from Module 2. All point IDs, coordinates, elevations, surveyor codes and instrument codes in the examples, tests and logs are synthetic test data. The request log holds only these synthetic records, cut to 300 characters. Module 3 uses no keys, passwords or personal data, and the generated database file is not committed.

## 7. Contribution matrix row

| Member | Reg. no. | Technical contribution | Demonstrated component | Repository evidence |
|---|---|---|---|---|
| 3: Dayashri D | 2025AA05351 | Backend API and action layer: 11 FastAPI endpoints, 4 status labels, one reply shape, request logging, error handling, reviewer checks, startup that seeds the database, 146 tests, API contract, design and README documents | API calls with status labels, the P-90 two-step, a database outage handled without a crash, tests passing | `src/api/*`, `src/tools/*`, `tests/m3/*`, `docs/API_FOR_M1.md`, `docs/M3_DESIGN.md`, `README_M3.md`; commits: https://github.com/jeevz18/group71-survey-validation-assistant/commits?author=2025aa05351-source |

## 8. AI-assistance disclosure

An AI coding assistant (Code Puppy) was used to help write, test and document the Module 3 code (`src/api`, `src/tools`, `tests/m3`), its design, README and handover documents, and the later fixes to the reviewer checks, where each failing test was written first. Dayashri D reviewed, ran and tested the changes.

## 9. Individual contribution declaration row

The declaration reads: "We declare that the identified contributions are accurate, code and evaluation evidence are authentic, AI assistance is disclosed, and every member can explain and reproduce their own work."

| Member | Registration No. | Owned source files / tasks | Commit IDs / evidence | Signature / date |
|---|---|---|---|---|
| 3 | 2025AA05351 | `src/api/`, `src/tools/`, `tests/m3/`, backend documents (see section 4) | https://github.com/jeevz18/group71-survey-validation-assistant/commits?author=2025aa05351-source | signed on the printed declaration |