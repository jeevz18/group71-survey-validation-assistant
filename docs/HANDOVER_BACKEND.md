# Handover: backend API and action layer, and what Sai and Spoorthy do next

**From:** Dayashri D (2025AA05351), Member 3, owner of the backend API and action layer
**To:** Sai Kumar T S (coordinator and dialogue manager), Spoorthy N Kumar (chat UI and testing)
**Reads on top of:** `docs/HANDOVER_DATA_RULES.md` (data and rule engine). The first steps there (accounts, branches, pull requests) apply to everyone.

The backend is finished and tested: **11 endpoints, 149 backend tests, 229 in the whole repository (without the Streamlit UI tests), all passing.** It sits between the dialogue manager and the data and rule engine. This document says how to call it, what to expect back, and what each of you does next. The full contract with real example replies is `docs/API_CONTRACT.md`; the design is part 3 of `docs/DESIGN.md`; how to run it is `README.md`, section 8.

| What is ready | Where | 
| ----- | ----- | 
| 11 endpoints, one reply shape, four honest labels | `src/api/` `src/tools/` | 
| API contract with real replies for UC2, UC4 and UC5 | `docs/API_CONTRACT.md` | 
| 149 tests, including forced failures and contract tests | `tests/backend/` | 
| Startup that seeds the database if it is missing | `python -m src.api.main` | 
| Outage switch for the failure-recovery test | `SURVEY_FORCE_DB_FAILURE=1` | 

## Everyone: first steps (about 5 minutes)

1. Pull the latest `main`, then install and start the backend:

```
pip install -r requirements.txt
python -m src.api.main --port 8000     # seeds data/survey.db first if it is missing

```

2. In a second terminal, check that it is up and run the tests:

```
curl localhost:8000/health              # {"label": null, "message": "Backend is up.", ...}
pytest -q tests                        # all pass

```

3. Open `http://localhost:8000/docs` while the server runs: FastAPI lists every endpoint and lets you try it.

**Good to know**

- `requirements.txt` has `httpx2`, not `httpx`. Starlette's test client now asks for `httpx2`; please do not add `httpx` back.

- The server listens on `127.0.0.1:8000`. Change it with `--host` and `--port`.

- No CORS is configured. That is fine for Streamlit, which calls the backend from Python, not from the browser.

- Never commit `data/survey.db` or `.env` (`.gitignore` already excludes both).

## The contract in one minute

Every endpoint, errors included, replies in the same shape:

```
{"label": null, "message": "...", "point_id": null, "validation_status": null,
"errors": [], "missing_fields": [], "record": null, "data": null}

```

| `label` | Meaning | 
| ----- | ----- | 
| `SUCCESS` | The database confirmed the write | 
| `SIMULATED` | A dry run; nothing was written | 
| `PENDING APPROVAL` | Saved and waiting for a reviewer | 
| `FAILED` | Nothing was saved or changed (outage, refused write, bad request) | 
| `null` | No action was taken: the bot is asking a question or explaining a problem | 

**The rule for both of you: show "saved" only when `label == "SUCCESS"`.** Show the `message` as it is, with the label in front, for example `SUCCESS: P-90 passed all checks and was saved.`

| Endpoint | Use | 
| ----- | ----- | 
| `POST /validate`, `/submit`, `/simulate`, `/request-review` | body `{"record": {...}}` | 
| `POST /approve`, `/hold`, `/reject` | body `{"point_id": "P-96", "note": "optional"}` | 
| `GET /search?text=P71`, `/points/{id}`, `/points/{id}/log` | find, show, explain a point | 
| `GET /health` | is the server up (it does not check the database) | 

## Sai Kumar T S: dialogue manager (and integration)

### Your five use cases against the real API (verified)

I ran each one end to end on a fresh database. These are the real results.

| Use case | Calls | Result | 
| ----- | ----- | ----- | 
| **UC1** complete valid record (P-91) | `POST /submit` | `SUCCESS`, `"P-91 passed all checks and was saved."` | 
| **UC2** missing elevation (P-90) | `POST /submit` (turn 1), then `POST /submit` with `record` plus `elevation: 912.4` | turn 1: label `null`, `NEEDS_INFO`, `missing_fields: ["elevation"]`. Turn 2: `SUCCESS` | 
| **UC3** flagged, then corrected (P-95) | `POST /submit` with lat 13.20, then again with lat 13.045 | turn 1: label `null`, `FLAGGED`, rule `OUTSIDE_SITE`, field `coordinates`. Turn 2: `SUCCESS` | 
| **UC4** lookup and "why" | `GET /search?text=P71`, `GET /points/P-81/log` | `"Found P-71."` and log rule `OUTSIDE_SITE` | 
| **UC5** flagged, review, reject (P-96, elevation 12000) | `POST /submit`, `POST /request-review`, `POST /reject` | `FLAGGED` (label `null`), then `PENDING APPROVAL`, then `SUCCESS`, `"P-96 status changed to REJECTED."` | 

### How to build the dialogue manager on top of it

1. **Extract the record with the LLM**, using the exact field names (`point_id`, `project_id`, `point_type`, `coord_system`, `lat`, `lon`, `elevation`, `observed_at`, `surveyor`, `instrument`; see `docs/interfaces.md`). Convert relative times such as "10:32 today" to ISO before calling: `2026-12-05T10:32:00`. Spelling is cleaned for you (`wgs84`, `Control`, `p-17`).

2. **Keep `result["record"]` as the conversation state.** After each reply, merge the user's next answer into it and send it again, so the user never repeats anything. The reply always returns the cleaned record.

3. **Decide what to say from `label` and `validation_status`:**

| Reply | Bot does | 
| ----- | ----- | 
| `NEEDS_INFO` | ask for `missing_fields[0]` only (or all of them in one question) | 
| `FLAGGED` | say the `errors[*].message` and ask for a corrected `errors[*].field`. **Never say saved.** | 
| `SUCCESS` | `"SUCCESS: record saved"` | 
| `FAILED` | `"Nothing was saved"` plus the `message` | 

4. **Ask before sending a flagged record to a reviewer.** Call `/request-review` only after the user agrees (UC5). If the record is flagged and a required field is also missing, a value is unreadable, or the project, type or coordinate system does not exist, it replies `FAILED` and saves nothing: keep the record and ask the user to correct it.

5. **Take reasons from the backend, not the LLM.** Use `errors[*].message` and `GET /points/{id}/log`. The reason is stored fact. For a point that is ACCEPTED now, the log answer starts "is ACCEPTED now. Earlier log:", so old failures read as history.

6. **Surveyor is required.** Ask once and remember it for the session, or set a default such as `S-03`.

7. **Ambiguous IDs:** call `/search` and ask "Did you mean P-17 or P-71?" when the reply is a question. It says "Found P-71." only for an exact match.

8. **The LLM only chooses which endpoint to call.** It never decides validity.

### Integration (D3): what you take over

As planned, you integrate the modules and merge `requirements.txt`. What you need:

- **`requirements.txt` today** (my lines): `fastapi==0.165.1`, `httpx2==2.18.0`, `pytest==9.2.0`, `uvicorn==0.55.0`. Add your LLM library with its version, plus Spoorthy's Streamlit and whatever HTTP client she uses.

- **Backend start command:** `python -m src.api.main --port 8000`. It seeds the database if it is missing, so a fresh clone works with one command. Keep it as the backend's start command; if you add a single command that also starts the UI, build it on top of this one.

- **Environment variables** (read by `src/rules/config.py`): `SURVEY_DB_PATH` (use another database file) and `SURVEY_FORCE_DB_FAILURE=1` (simulate an outage). Your LLM key goes in `.env`, never committed, with a placeholder in `.env.example`.

- **Reproducibility for the report:** the exact model name, settings (temperature, max tokens) and library versions go in the report and in `requirements.txt`.

- **Before submitting:** run the five use cases above through the UI, run `pytest -q tests`, and check that the video shows the same startup command you wrote in the README.

## Spoorthy N Kumar: chat UI and testing

### Running the backend for your tests

Use a **new database file for every run**. The backend seeds it automatically, so there is no reset step and no duplicate left over from an earlier run:

```
SURVEY_DB_PATH=/tmp/e2e_run1.db python -m src.api.main --port 8000

```

For the failure-recovery test, stop it and restart with the outage switch, send a request, then restart without it:

```
SURVEY_DB_PATH=/tmp/e2e_run1.db SURVEY_FORCE_DB_FAILURE=1 python -m src.api.main --port 8000  # replies FAILED
SURVEY_DB_PATH=/tmp/e2e_run1.db python -m src.api.main --port 8000                            # works again

```

While the outage switch is on, `/health` still says "up" (it only checks the server). Send a real request to see `FAILED`. Use a **new** point ID after recovery: the same ID may already be saved.

### Expected results for the 14 planted cases (verified)

I sent all 14 records from `tests/fixtures/test_cases.json` to `POST /validate` on a fresh database. All 14 matched their expected results.

| Case | Expected status | Rule | Label | 
| ----- | ----- | ----- | ----- | 
| TC-01 | ACCEPTED | none | `null` on `/validate`; `SUCCESS` on `/submit` | 
| TC-02 | ACCEPTED | none | same | 
| TC-03 | NEEDS_INFO | `MISSING_FIELD` | `null`; the bot asks a question | 
| TC-04 | FLAGGED | `UNKNOWN_PROJECT` | `null` | 
| TC-05 | FLAGGED | `DUPLICATE_ID` | `null` | 
| TC-06 | FLAGGED | `COORD_SYSTEM_MISMATCH` | `null` | 
| TC-07 | FLAGGED | `UNSUPPORTED_COORD_SYSTEM` | `null` | 
| TC-08 | FLAGGED | `INVALID_COORDINATES` | `null` | 
| TC-09 | FLAGGED | `OUTSIDE_SITE` | `null` | 
| TC-10 | FLAGGED | `FUTURE_TIMESTAMP` | `null` | 
| TC-11 | FLAGGED | `OUTSIDE_PROJECT_DATES` | `null` | 
| TC-12 | FLAGGED | `INVALID_TIMESTAMP` | `null` | 
| TC-13 | FLAGGED | `ELEVATION_RANGE` | `null` | 
| TC-14 | FLAGGED | `UNKNOWN_POINT_TYPE` | `null` | 

A flagged record is never saved by `/submit`. The fixture dates stay valid until 2027-06-30 (see `HANDOVER_DATA_RULES.md`).

### What the UI must do with a reply

- Show `"<label>: <message>"` when `label` is set, and just the `message` when it is `null`.

- Never show "saved" unless `label == "SUCCESS"`.

- A `FAILED` reply can also come from a bad request (HTTP 422), an unknown URL (404 or 405) or a server error (500). All use the same shape, so one display path is enough.

- Use `GET /health` to check that the backend is up before the first message.

### Tests and evidence

- Name your files `tests/test_e2e_*.py`, so `pytest` finds them and they stay separate from `tests/backend/` (my tests) and `tests/test_rules.py`.

- A fast way to get logs for `evidence/`: `mkdir -p evidence`, then `python -m src.api.main --port 8000 2>&1 | tee evidence/server.log`. The log has one line per request, and failures are WARNING lines.

- Metrics that the backend can support: rule accuracy (planted cases correct out of 14), false-success rate (must be 0), clarification rate, and turns to completion.

## What the backend will not do (so nobody expects it)

- It does not decide validity (the rule engine does) and it does not read free text (the dialogue manager does).

- Its known limits, all planned for Phase 2, are listed in `README.md`, section 12 (Limitations).

## Questions

Backend, API or tests: Dayashri D. Data and rules: Jeevitha A. Project, report, video or submission: Sai Kumar T S (coordinator).