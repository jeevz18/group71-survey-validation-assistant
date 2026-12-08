# Report sections: Dayashri D (2025AA05351), Member 3, backend API and action layer

Copy these sections into the shared report. Replace each **[square bracket]** with your screenshot or value. Figures 1 to 4 and Tables 2 to 7 are in `docs/M3_DESIGN.md`; export each Mermaid figure as an image (https://mermaid.live) for the PDF.

---

## 1. Architecture diagrams and data flow (D2, Module 3's part)

Module 3 sits between the chatbot and the database. The user's text goes through the chat UI (Module 4) to the dialogue manager (Module 1), which extracts a record with the LLM. The dialogue manager calls the backend over HTTP. The backend runs one action per request, calls Module 2 (rule engine and database helpers) inside the same Python process, and answers with one reply shape. The reply returns along the same path.

Insert these from `docs/M3_DESIGN.md`:

| Figure | Shows | Section of the report |
|---|---|---|
| Figure 1 | System architecture: all four modules, the LLM API and the SQLite file | architecture diagram |
| Figure 2 | Module 3 components: the HTTP layer, the actions that can write and the ones that never write, the shared files, Module 2 | component diagram |
| Figure 3 | User-to-response pipeline in 14 numbered steps (steps 5 to 11 are Module 3) | pipeline |
| Figure 4 | How the rule engine's result becomes a label: SUCCESS, SIMULATED, PENDING APPROVAL or FAILED | data flow |

The Streamlit `ChatService` calls Module 1's `handle_message` once per turn. The dialogue manager calls the shared API client for Module 3 actions; only the backend reaches Module 2 for validation and persistence.

## 2. Design choices and technology decision table (add to the combined table)

| Need | Choice | Why | Alternative considered |
|---|---|---|---|
| Web framework | FastAPI | in the suggested stack; typed request models; automatic `/docs`; in-process test client | Flask: no built-in request validation. Django: too heavy |
| Server | uvicorn | the standard server for FastAPI; one command | gunicorn: more setup, no benefit here |
| Request checking | Pydantic models | a malformed body is rejected before any action runs | manual `if` checks in every route: repeated and easy to miss |
| Reply shape | One dataclass, `ActionResult` | the dialogue manager and UI need no special cases, even for errors | different shapes per endpoint, or HTTP errors for failures: callers would handle two formats |
| API style | One endpoint per action | each action is tested, logged and explained on its own; the LLM only chooses which to call | a single `/chat` endpoint: hides the logic, hard to test |
| Dry run | Separate `/simulate` endpoint | the caller says per request that nothing is saved | a server-wide dry-run switch: could leave the server silently not saving real data |
| Labels | `Label` enum plus `label_for_write` | one place guarantees SUCCESS follows a confirmed write | label strings in each action: easy to mark a failed save as success |
| Failure demo | `SURVEY_FORCE_DB_FAILURE=1` (from Module 2) | the outage can be shown live and recovered by restarting | only mocking in tests: nothing to show in the video |
| Logging | Python `logging`, one line per request | no extra library; enough to trace a request | a structured logging stack: too heavy for Phase I |
| Testing | pytest with FastAPI's test client | endpoints tested in-process, with a temporary database per test | live `curl` only: not repeatable |
| Startup | Seed the database if missing | one command works on a fresh clone | a manual seed step: easy to forget |

**Main design choice: success is only reported if the database confirms the write.** In `submit`, the label comes from `label_for_write(saved)`. If `save_point` returns False, the label is FAILED, whatever else happened, so the bot can never say "saved" when it was not.

## 3. Results

| Check | Result | How measured |
|---|---|---|
| Module 3 tests | **117 / 117 passed** | `pytest -v tests/m3` |
| Whole repository tests | **147 / 147 passed** (Module 2 has 30) | `pytest -q tests` |
| Endpoints | **11**, all replying in one shape, errors included | `tests/m3/test_m3_contract.py` |
| False success (a failed write reported as saved) | **0 cases**; removing the safeguard on purpose makes 3 tests fail | forced-failure tests and a deliberate break |
| Failure recovery | outage gives FAILED and nothing saved; restart gives SUCCESS | `SURVEY_FORCE_DB_FAILURE=1`, tests and a live run |
| Response time | [measure on Prayogshala, or leave this row out] | |

## 4. Code implementation (Module 3)

**Owner:** Dayashri D (2025AA05351)
**Files:** `src/api/app.py`, `src/api/main.py`, `src/tools/validate.py`, `submit.py`, `simulate.py`, `request_review.py`, `review.py`, `lookup.py`, `labels.py`, `result.py`, `ids.py`, `tests/m3/`, `docs/API_FOR_M1.md`, `docs/M3_DESIGN.md`, `README_M3.md`, `requirements.txt` (backend libraries)

**What it does.** Eleven endpoints turn the chatbot's requests into actions: validate, submit, simulate, request review, approve, hold, reject, and three read-only lookups, plus a health check. Submit saves only a record that passed every rule. A flagged record can be sent to a reviewer as PENDING APPROVAL, and a reviewer can approve, hold or reject it.

**One reply shape.** Every reply, errors included, has the fields `label`, `message`, `point_id`, `validation_status`, `errors`, `missing_fields`, `record` and `data`. A bad request, an unknown URL, a database outage and an unexpected crash all come back as FAILED in this same shape. The dialogue manager keeps `record` as the conversation state.

**Logging.** Every request writes one line: endpoint, input (cut to 300 characters), validation status and label. FAILED results and rejected requests are logged as warnings, and unexpected errors as errors with a traceback.

**Screenshots (BITS Prayogshala):**
[Screenshot 1: `python -m src.api.main --port 8000` starting, and `curl localhost:8000/health`]
[Screenshot 2: P-90 without an elevation, reply `NEEDS_INFO`, asks for `elevation`]
[Screenshot 3: P-90 with elevation 912.4, reply `SUCCESS: ... was saved.`]
[Screenshot 4: restart with `SURVEY_FORCE_DB_FAILURE=1`, reply `FAILED ... Nothing was saved.`]
[Screenshot 5: `pytest -q tests`, 147 passed]
[Screenshot 6 (optional): the server log lines with a WARNING for the failure]

**Reproducibility:** Python 3.14.6, fastapi 0.165.1, uvicorn 0.55.0, httpx 2.18.0, pytest 9.2.0 (all pinned in `requirements.txt`), SQLite from the Python standard library. Commands are in `README_M3.md`. [Add the Python version used on Prayogshala.]

**Technical challenge and solution.**
*Challenge:* the bot must never say an action succeeded when it did not. A write can fail even when the record is valid: the database refuses it, is down, or the code crashes mid-action, or a reviewer update fails.
*Solution:* one function, `label_for_write(saved)`, is the only source of SUCCESS, and it checks the write result. Every action validates, writes, then labels from the write. Tests force each write to fail and check for FAILED. To confirm those tests really work, the safeguard was removed on purpose and 3 tests failed; restoring it brought all 147 back to passing. Full write-up: `docs/member3/technical_challenge.md`.

## 5. Limitations (backend and actions; Spoorthy N Kumar merges these)

- No login or roles: anyone who can reach the server can call `/approve`, `/hold` and `/reject`. The reviewer's note is kept in the audit log, but not who wrote it.
- No endpoint lists the points waiting for review; the reviewer names the point ID.
- `/health` only says the server is running; it does not check the database.
- One record per request; there is no batch upload.
- Not tested under many simultaneous requests. SQLite allows one writer at a time.
- Logs go to the console only; there is no log file or rotation.
- The rule engine (Module 2) does not check the point ID format or text length, so an odd ID is stored as given. Queries are parameterised, so the database is not affected.

## 6. Data-safety statement

Module 3 stores nothing of its own: it reads and writes only the synthetic SQLite database from Module 2. All point IDs, coordinates, elevations, surveyor codes and instrument codes in the examples, tests and logs are synthetic test data. The request log holds only these synthetic records, cut to 300 characters. Module 3 uses no keys, passwords or personal data, and the generated database file is not committed.

## 7. Your row for the contribution matrix (send it to Sai Kumar T S, who compiles the matrix as coordinator)

| Member | Reg. no. | Technical contribution | Video timestamp | Demonstrated component | Repository evidence |
|---|---|---|---|---|---|
| 3: Dayashri D | 2025AA05351 | Backend API and action layer: 11 FastAPI endpoints, 4 status labels, one reply shape, request logging, error handling, startup that seeds the database, 117 tests, API contract, design and README documents | [mm:ss–mm:ss] | API calls with status labels, the P-90 two-step, a database outage handled without a crash, tests passing | `src/api/*`, `src/tools/*`, `tests/m3/*`, `docs/API_FOR_M1.md`, `docs/M3_DESIGN.md`, `README_M3.md`; commits [IDs from the BITS repository: `git log --oneline --author="<your name>"`] |

## 8. AI-assistance disclosure (your own line; send it to Sai Kumar T S, who collects everyone's as coordinator)

[Write honestly, and change this to match what you really did. Example: "An AI coding assistant (Code Puppy) was used to help write, test and document the Module 3 code (`src/api`, `src/tools`, `tests/m3`) and its design and README documents. Dayashri D reviewed, ran and tested all of it and can explain every function."]

## 9. Your row for the individual contribution declaration (Sai Kumar T S prints it in the report; you sign it)

The declaration reads: "We declare that the identified contributions are accurate, code and evaluation evidence are authentic, AI assistance is disclosed, and every member can explain and reproduce their own work."

| Member | Registration No. | Owned source files / tasks | Commit IDs / evidence | Signature / date |
|---|---|---|---|---|
| 3 | 2025AA05351 | `src/api/`, `src/tools/`, `tests/m3/`, backend documents (see section 4) | [IDs from the BITS repository] | [sign and date yourself] |