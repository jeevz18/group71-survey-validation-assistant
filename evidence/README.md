# Evidence

Screenshots, logs and notebooks that show the assistant running. This folder is flat; the file-name prefix says what each file belongs to:

| Prefix | Belongs to |
|---|---|
| `app_` | the whole application, end to end, through the chat page |
| `backend_` | the backend (API and action layer) |

Files are numbered in the order they are meant to be read. Evidence for other modules uses the same pattern (`dialogue_`, `rules_`, `ui_`) when it exists.

## Application (`app_`)

All seven files were captured by **Sai Kumar T S** in one session on BITS Prayogshala. He first added them to the group repository as `evidence/sai/...`; here they are renamed with an `app_` prefix and a number so that they read in order (the images are unchanged, byte for byte). They show the chat page (Streamlit, port 8501) talking to the backend on `127.0.0.1:8000`, in a JupyterLab terminal on Linux with the time zone set to `Asia/Kolkata`. Sample data is synthetic.

| File | Shows | Use case or check | Original name in the group repository |
|---|---|---|---|
| `app_01_uc1_uc2_save_and_missing_field.png` | P-91 saved with `SUCCESS`. P-90 sent without an elevation: the bot asks only for the elevation, the user answers "912.4 m.", and P-90 is saved | UC1, UC2 | `evidence/sai/uc1_uc2_save_and_missing_field.png` |
| `app_02_uc3_uc4_boundary_fix_and_lookup.png` | P-97 flagged as outside the site boundary, then saved after the latitude is corrected to 13.045. "Show me P71" finds P-71 and shows its details | UC3, UC4 (lookup) | `evidence/sai/uc3_uc4_boundary_fix_and_lookup.png` |
| `app_03_uc4_why_flagged_and_uc5_start.png` | "Why was P-81 flagged?" answered from the validation log. Then P-96 (elevation 12000) is flagged and the bot asks before sending it to a reviewer | UC4 (why), start of UC5 | `evidence/sai/uc4_why_flagged.png` |
| `app_04_uc5_review_flow.png` | P-96 flagged, the bot asks, the user says yes, `PENDING APPROVAL`, then the reviewer rejects it and the status becomes `REJECTED` | UC5, labels | `evidence/sai/uc5_review_flow.png` |
| `app_05_backend_down_nothing_saved.png` | With the backend stopped, the page shows "API not reachable" and a submission gets "FAILED: The backend is unavailable. Nothing was saved." | failure case | `evidence/sai/outage_nothing_saved.png` |
| `app_06_backend_api_log.png` | The backend's request log for the same session: one line per request with the endpoint, status and label (`label=None` when no action was taken) | logs | `evidence/sai/backend_api_log.png` |
| `app_07_tests_188_passed_earlier_run.png` | `python -m pytest -q -W ignore` with `188 passed in 11.33s`, from an earlier version of the code | tests (earlier run) | `evidence/sai/tests_188_passed.png` |

Notes:

- File 05 is the chat client reporting that it cannot reach the backend (message from `src/api/client.py`). A database outage inside the backend (`SURVEY_FORCE_DB_FAILURE=1`) is a different case and is covered by the backend notebook below.
- File 02 uses P-97 for the boundary example; the use-case table in the main `README.md` and the backend notebook use P-95. The behaviour is the same.
- File 07 predates the current suite of 229 tests (see the main `README.md`, section 10).
- Log lines in file 06 match the chat screenshots in the same session, in order: P-91, P-90 (twice), P-97 (twice), the P71 search, the P-81 log, P-96, then `request-review`.

## Backend (`backend_`)

| File | What it is |
|---|---|
| `backend_demo_notebook.ipynb` | A notebook that runs the whole backend demonstration, section by section, with no manual commands |

The notebook covers:

- environment and commit check, then the full test suite
- starting the backend, the 11 endpoints and the four labels
- the five use cases through the API: complete record (UC1), missing field in two steps (UC2), a flagged record and its correction (UC3), lookup and "why was it flagged" (UC4), and a flagged record sent to a reviewer (UC5)
- the dry run (`SIMULATED`: nothing is written)
- reviewer approve, hold and reject, and the three refusals
- a decision cannot be made twice: the race tests, and a deliberate break of the compare-and-swap that makes the race test fail
- the survey clock (times judged in one time zone, a future time flagged)
- the extraction evaluation: an offline run, and the saved Gemini results (an optional live run is off by default)
- a database outage (`FAILED`, nothing saved) and the recovery after a restart
- the technical challenge: the rule that decides the label, the forced-failure tests, a deliberate break and the restore

To reproduce:

1. Open the notebook in JupyterLab on BITS Prayogshala (Linux, Python 3.11 or newer).
2. The backend compares times in India time (`Asia/Kolkata`) whatever the machine's own time zone is, so nothing needs setting. To use another zone, set `SURVEY_TIMEZONE` before starting.
3. Run the cells from the top to the bottom. Section 1 clones the group repository (the `assignment-1` tag if it exists, else `main`) into your home folder, and section 2 installs the pinned libraries (fastapi, uvicorn, httpx2, pytest).
4. The notebook writes everything it prints to `~/backend_evidence_transcript.txt`. In Google Colab only, the last cell (section 29) also copies that transcript, the server log and the offline evaluation output into `My Drive/survey_validation_evidence/<date_time>/` after a Google login popup. On the lab machine it prints "skipped" and does nothing.
5. To run the same things by hand, use the commands in the main `README.md`: `python -m src.api.main --port 8000` for the backend and `python -m pytest -q tests/backend` for the 149 backend tests.

Screenshots of a run are added to this folder as `backend_01_...`, `backend_02_...` and so on. The planned names and which ones to take are in "Screenshots to capture on BITS Prayogshala" below; add each file to a table when it exists.

## Language-model measurement (`extraction_eval/`)

Raw per-call logs and summaries from running the real model (Gemini) on 34 test messages, with an offline baseline and a before and after of a prompt fix. Start with `extraction_eval/README.md`: it says which of the six runs to use, what was found, and what the evidence does not show.

## Screenshots to capture on BITS Prayogshala

Take them from the **final** commit or the `assignment-1` tag, not from a branch, because the first one shows the commit. Rules for every screenshot: the lab URL or terminal prompt is visible, `.env` and the API key never appear, the whole output of the cell is in the frame (scroll so its first and last lines show), PNG, and the file name exactly as below.

### Backend notebook (Dayashri): take these during the practice run of the video

Every section here is already in the demo run order, so no extra cell has to be run.

| File | Notebook section | What must be visible | Take? |
|---|---|---|---|
| `backend_01_environment_and_commit.png` | 0 and 1 | `Linux-...` and the Python version, then the tag (`assignment-1`) or `main`, the commit ID and an empty `git status` | **Must**: proves it ran on Prayogshala from the submitted commit |
| `backend_02_tests_149_and_229_passed.png` | 3 | `149 passed`, then `229 passed` | **Must** |
| `backend_03_server_and_endpoints.png` | 5 | the start command, the health reply, the file line counts and the 11 endpoints | Nice |
| `backend_04_uc2_needs_info_then_success.png` | 7 and 8 | `NEEDS INFO` and nothing saved, then `SUCCESS` for P-90 | Nice (the chat version is `app_01`) |
| `backend_05_uc5_flagged_review_reject.png` | 14, 15 and 16 | P-96 `FLAGGED` and not saved, `PENDING APPROVAL`, then `REJECTED` and the log | **Must** |
| `backend_06_dry_run_simulated.png` | 13 | `SIMULATED` and "nothing was saved" | Nice (supports the check-only feature) |
| `backend_07_race_tests_pass_then_break.png` | 19b and 19c | `4 passed`, then after the deliberate break `1 failed, 3 passed`, then restored | **Must**: the strongest proof for the double-decision fix |
| `backend_08_survey_clock.png` | 20 | three machine zones, one survey time, and the future time flagged | Nice |
| `backend_09_extraction_eval_runs.png` | 21 | the offline run (23 of 34), then the two saved laptop Gemini runs (94 and 101 of 102) | **Must** |
| `backend_10_database_down_failed.png` | 22 | `FAILED` and "nothing was saved" with the database down | **Must** |
| `backend_11_recovery.png` | 23 | the same kind of request succeeds after the restart | Nice (or share a frame with 10) |
| `backend_12_label_break_4_failed.png` | 26 | `4 failed` after the deliberate break of the label rule | **Must** |
| `backend_13_restored_229_passed.png` | 27 | `229 passed` after the restore | **Must** |

Take the 8 **Must** files at least. Keep `RUN_LIVE = False` in section 21.

### Other members and the items the report still lists as missing

| File | Who | Command | What must be visible |
|---|---|---|---|
| `rules_01_seed_database.png` | Jeevitha | `python -m src.data.seed` | database path, 2 projects, 31 clean points, 3 flagged examples, 14 planted cases |
| `rules_02_rules_demo_14_pass.png` | Jeevitha | `python -m src.data.seed`, **then** `python -m src.rules.demo \| grep -E "^\[(PASS\|MISMATCH)\]"` | 14 lines, all `[PASS]`, none `[MISMATCH]`. Run the seed first: without a database every case shows `MISMATCH`. The grep puts all 14 in one frame (the demo has no summary line) |
| `app_08_streamlit_overview_personas.png` | Sai or Spoorthy | backend: `python -m src.api.main --port 8000`; page: `python -m streamlit run src/ui/app.py` | the top of the page: title, the persona section, the examples, the API health indicator |
| `app_09_check_only_simulated.png` | Sai or Spoorthy | in the chat: "just check P-93 ... do not save", then "save it" | the `SIMULATED` reply saying nothing was saved, then `SUCCESS` after "save it", in one frame |
| `app_10_tests_229_passed.png` | anyone | `python -m pytest -q --ignore=tests/test_e2e_ui_integration.py` | the line `229 passed`. It replaces `app_07` (188, earlier code). With Streamlit installed, the plain `python -m pytest -q` gives 247, so say which in the caption |

The seven existing `app_01` to `app_06` files cover the chat use cases, the outage and the API log, and need no retake. `app_07` stays in the folder as the earlier run.

### Language-model runs on the lab machine

No screenshot is needed for the raw runs: `lab-offline.jsonl` and `lab-gemini-3x.jsonl` record Linux and Python 3.13.9 in their first line, and their summaries are `lab-offline_summary.md` and `lab-gemini-3x_summary.md` in `extraction_eval/`.

## Reproducing the rest

The commands for the backend, the chat page and the tests are in the main `README.md` (sections 8 and 10).
