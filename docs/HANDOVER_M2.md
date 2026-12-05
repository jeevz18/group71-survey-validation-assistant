# Handover: data and rule engine, and what each member does next

**From:** Jeevitha A (2025AA05523), Member 2, owner of the data and rule engine and of the GitHub repository
**Team coordinator:** Sai Kumar T S (2025AA05572), Member 1
**To:** Sai Kumar T S (coordinator and dialogue manager), Dayashri D (backend and actions), Spoorthy N Kumar (chat UI and testing)
**Repository:** https://github.com/jeevz18/group71-survey-validation-assistant (public, created on Jeevitha's account)

| # | Member | Reg. no. | Responsibility |
|---|---|---|---|
| 1 | Sai Kumar T S (Coordinator) | 2025AA05572 | LLM integration and dialogue management |
| 2 | Jeevitha A | 2025AA05523 | Synthetic data management and business rule engine |
| 3 | Dayashri D | 2025AA05351 | Backend API and action layer |
| 4 | Spoorthy N Kumar | 2025AB05027 | Chat interface, testing and evaluation |

The data and rule engine is finished and tested: 12 validation rules, a synthetic SQLite database, 14 planted test cases and 30 unit tests, all passing. This document says what each of you does next. Function details are in `docs/interfaces.md`; the design is in `docs/M2_DESIGN.md` (PDF: `docs/M2_DESIGN.pdf`).

---

## Everyone: first steps (about 10 minutes)

1. **Send Jeevitha your GitHub username** so that she can invite you (the repository is on her account, so only she can send invitations). Then **accept the invitation** in the email from GitHub. Use **your own** GitHub account; your commits are your individual-marks evidence.
2. Tell Git who you are, using the email of your GitHub account:
   ```bash
   git config --global user.name  "Your Name"
   git config --global user.email "your-github-email"
   ```
3. Clone the repository and create **your own branch**:
   ```bash
   git clone https://github.com/jeevz18/group71-survey-validation-assistant.git
   cd group71-survey-validation-assistant
   git checkout -b <your-name>-<module>        # e.g. dayashri-backend
   ```
4. Install, and check that the data and rule engine works on your machine **and on BITS Prayogshala**:
   ```bash
   pip install -r requirements.txt
   python -m src.data.seed          # creates data/survey.db (synthetic data)
   python -m src.rules.demo         # 14 planted cases, all [PASS]
   pytest -v tests/test_m2_rules.py # 30 passed
   ```
5. When you create your folder (`src/dialogue/`, `src/api/`, `src/tools/`, `src/ui/`), add an **empty `__init__.py`** inside it, so that imports like `from src.dialogue import ...` work.
6. Put your code only in your own folder (table below). Commit **in small steps** from **your own account**, push your branch (`git push -u origin <branch>`), and open a **pull request** into `main` on GitHub. Sai (coordinator) reviews and merges it; pull requests that touch `src/data/` or `src/rules/` are also checked by Jeevitha.

| Folder / file | Owner |
|---|---|
| `src/data/`, `src/rules/`, `tests/test_m2_rules.py`, `tests/fixtures/` | Jeevitha. **Please don't edit; tell her instead.** |
| `src/dialogue/` | Sai Kumar T S |
| `src/api/`, `src/tools/` | Dayashri D |
| `src/ui/`, end-to-end tests in `tests/` | Spoorthy N Kumar |
| `report/`, `README.md`, `.env.example`, `CONTRIBUTIONS.md`, `STREAM_LINK.txt` | Sai Kumar T S (coordinator) |
| `requirements.txt` (add your libraries with versions) | Dayashri D merges; everyone adds their own lines |
| `evidence/` | Spoorthy N Kumar (everyone adds their own screenshots) |

**Rules:**
- Never commit `.env` or API keys; `.gitignore` already excludes `.env`.
- Never commit `data/survey.db`; everyone generates it with the seed command.
- Never push someone else's code for them.
- Pull the latest `main` before starting work each day: `git checkout main`, then `git pull`, then `git checkout <your-branch>`, then `git merge main`.

---

## How to use the data and rule engine (summary)

```python
from src.rules.validator import validate_record, explain
from src.data import db

result = validate_record(record)   # never crashes
explain(result)                    # one plain-English sentence for the user
db.save_point(record, status, result["errors"])    # True = really saved, False = not saved
db.update_status(point_id, "ACCEPTED", note="...")  # approve / hold / reject
db.find_points("P71")              # clarification: similar point IDs
db.list_points(project_id="PRJ-01", status="FLAGGED")
db.get_validation_log("P-81")      # "why was P-81 flagged?"
```

`result["status"]` is one of:

| Status | Meaning |
|---|---|
| `ACCEPTED` | all 12 rules passed |
| `NEEDS_INFO` | only missing fields (`result["missing_fields"]`). Ask the user; don't reject. |
| `FLAGGED` | a rule failed (`result["errors"]`, each with `rule`, `field`, `message`) |
| `ERROR` | the database is unavailable. Nothing was checked or saved. |

**Record fields (exact names):** `point_id`, `project_id`, `point_type` (control / boundary / topo), `coord_system` (WGS84 / UTM), `lat` and `lon` **or** `easting`, `northing` and `utm_zone`, `elevation`, `observed_at` (ISO, e.g. `2026-12-05T10:32:00`), `surveyor`, `instrument`.

Always required: `point_id`, `project_id`, `point_type`, `coord_system`, `observed_at`, `surveyor`, plus the coordinates. Control points also need `elevation` and `instrument`; boundary points need `instrument`; topo points need `elevation`.

---

## Sai Kumar T S: dialogue manager

You are also the **team coordinator**: see "What Sai does (coordinator)" near the end of this document.

**Build:**
1. **LLM extraction:** turn the user's text into a record dict with the exact field names above.
   - Convert relative times to ISO before calling: "10:32 today" becomes `2026-12-05T10:32:00`.
   - Spelling is cleaned automatically (`wgs84`, `Control`, `p-17`, `+05:30` all work), so no extra cleaning is needed.
2. **Clarification:** call `validate_record(record)`.
   - `NEEDS_INFO`: ask for `missing_fields[0]` (or all of them in one question).
   - `FLAGGED`: tell the user the `errors[*].message` and ask for a corrected value of `errors[*].field`.
   - For questions about saved points ("show me P71"), use `db.find_points(text)` to ask "Did you mean P-71?"
3. **Context memory:** keep `result["record"]` as the conversation state. Merge each new answer into it and call `validate_record` again, so the user never repeats information. This is the multi-turn requirement.
4. **Surveyor:** `surveyor` is required. Either ask once and remember it for the session, or set a default such as `"S-03"` at the start of the chat.
5. **API key:** keep the LLM key in `.env` (never committed). Add a placeholder for the variable name to `.env.example` (you own that file as coordinator).
6. **Reproducibility:** write down the exact model name/identifier, the settings you use (e.g. temperature, max tokens) and your library versions. They go in the report and in `requirements.txt`.

**Write for the report:**
- **D1 use cases. Sai owns these.** At least 5 *distinct* conversational scenarios, each with example user input, expected behaviour, output and success criteria. Start from the starter set below: the rule-engine side is already tested, so you only add the dialogue wording and finalise them.
- The dialogue state and context design (D2), and the LLM model choice with reasons.
- Add them to the report, which you assemble as coordinator.

**Use this example conversation in the use cases.** It is tested and works. The bot cannot know that a new point is a control point, so the user states the type:
> **User:** Submit control point P-90 for PRJ-01, WGS84, lat 13.045, lon 77.596, 10:32 today, surveyor S-03, instrument GNSS-R1.
> **Bot:** P-90 is a control point, so I also need the elevation. What was it?   *(NEEDS_INFO, missing_fields = ["elevation"])*
> **User:** 912.4 m.
> **Bot:** P-90 passed all checks. SUCCESS: record saved.   *(ACCEPTED, then `save_point` returns True)*

### Starter use cases for D1 (Sai finalises)

All five were run against the rule engine and give the results shown. Spoorthy tests the same scenarios end to end, so keep the point IDs and values if you change the wording.

**UC1: Submit a complete, valid record**
- *Input:* "Submit topo point P-91 for PRJ-01, WGS84, lat 13.045, lon 77.596, elevation 905.2, 9:15 today, surveyor S-03." (UTM variant: TC-02.)
- *Expected behaviour:* extract all fields, call `validate_record` (ACCEPTED), then `save_point(record, "ACCEPTED")` returns True.
- *Output:* "P-91 passed all checks. SUCCESS: record saved."
- *Success criteria:* saved in one turn, no unnecessary questions, label SUCCESS. Linked: TC-01, TC-02.

**UC2: Incomplete record, the bot asks for what is missing (multi-turn)**
- *Input:* the P-90 conversation above.
- *Expected behaviour:* NEEDS_INFO with `missing_fields = ["elevation"]`; the bot asks only for the elevation, keeps all other fields in context, merges the answer and re-validates (ACCEPTED).
- *Output:* a question in turn 1, then "SUCCESS: record saved".
- *Success criteria:* the user never repeats earlier details; asked only for the missing field; saved after turn 2. Linked: TC-03.

**UC3: Invalid record is flagged with a reason, then corrected**
- *Input:* "Boundary point P-95 for PRJ-01, WGS84, lat 13.20, lon 77.596, 9:15 today, surveyor S-03, instrument GNSS-R1." Then: "Sorry, latitude is 13.045."
- *Expected behaviour:* turn 1 FLAGGED with OUTSIDE_SITE; the bot explains (using `explain(result)`) and asks for a corrected value. Turn 2 re-validates the merged record (ACCEPTED) and saves it.
- *Output:* "P-95 was flagged: Point lies outside the site boundary of PRJ-01 (...). Please check the latitude." then "SUCCESS: record saved."
- *Success criteria:* never says "saved" in turn 1; the reason names the rule and field; the correction is accepted without re-entering other fields. Linked: TC-09 (and TC-06, TC-08 for other flags).

**UC4: Lookup and clarification of an ambiguous point ID**
- *Input:* "Show me P71." Then: "Why was P-81 flagged?"
- *Expected behaviour:* `db.find_points("P71")` returns P-71; the bot shows it (or asks "Did you mean P-71?" if several match). `db.get_validation_log("P-81")` returns OUTSIDE_SITE.
- *Output:* P-71's details; "P-81 was flagged because it is outside the site boundary."
- *Success criteria:* the correct point is found despite the missing hyphen; the reason comes from the log, not invented by the LLM.

**UC5: Flagged record sent for reviewer approval**
- *Input:* "Topo point P-96 for PRJ-01, WGS84, lat 13.045, lon 77.596, elevation 12000, 9:15 today, surveyor S-03." Bot flags it. User: "The reading is correct, send it to the reviewer." Later, the reviewer: "Reject P-96, elevation typo."
- *Expected behaviour:* FLAGGED with ELEVATION_RANGE; on request, `save_point(record, "PENDING_APPROVAL", errors)` returns True; then the reviewer action calls `db.update_status("P-96", "REJECTED", note=...)`, which returns True.
- *Output:* "PENDING APPROVAL: sent to reviewer." then "SUCCESS: P-96 status changed to REJECTED."
- *Success criteria:* the bot asks before sending for approval; the status change is logged. Linked: TC-13.

**Optional extras** (good for D4 too): the database-outage case (FAILED, never "saved") and an out-of-scope request ("What's the weather?"), where the bot politely says what it can help with.

## Dayashri D: backend and actions

**Build FastAPI endpoints that call the data and rule engine.** Suggested mapping to the required labels:

| Rule-engine result | Backend action | Label shown to the user |
|---|---|---|
| `ACCEPTED` and `save_point(...)` returns `True` | saved | **SUCCESS** |
| `ACCEPTED`, but running in demo / dry-run mode | call `validate_record` only, do **not** save | **SIMULATED** |
| `FLAGGED`, and the user asks to send it to a reviewer | `save_point(record, "PENDING_APPROVAL", errors)` | **PENDING APPROVAL** |
| Reviewer approves / holds / rejects | `db.update_status(point_id, "ACCEPTED" / "ON_HOLD" / "REJECTED")` returns True | **SUCCESS** |
| `NEEDS_INFO` | nothing saved; return `missing_fields` to the dialogue manager | (bot asks a question) |
| `ERROR`, or `save_point` / `update_status` returns `False` | nothing saved | **FAILED** (never say saved) |

**Error handling:**
- `validate_record`, `save_point` and `update_status` never raise.
- The read functions (`get_project`, `get_point`, `find_points`, `list_points`, `get_validation_log`, `list_projects`) raise `db.DatabaseUnavailable` if the database is missing. Catch it and return FAILED with a clear message.
- **Failure-recovery test:** start the backend with environment variable `SURVEY_FORCE_DB_FAILURE=1` (PowerShell: `$env:SURVEY_FORCE_DB_FAILURE="1"`; bash: `export SURVEY_FORCE_DB_FAILURE=1`). Every database call then fails as if the database were down. The bot must answer FAILED and not crash. Unset the variable, restart, and the same request succeeds.

**Also:**
- Log every request (input record, rule-engine status, label returned).
- Merge everyone's libraries into `requirements.txt`. The data and rule engine needs only `pytest==9.2.0`.
- Own the startup command. It should run `python -m src.data.seed` first if `data/survey.db` does not exist.
- **Write for the report:** the full architecture and component diagrams, the user-to-response pipeline, and the combined technology decision table (D2). Use Figure 1 and Table 5 of `docs/M2_DESIGN.pdf` for the data and rule engine's part.

## Spoorthy N Kumar: chat UI and testing

**Test data you can use directly:**
- `tests/fixtures/test_cases.json` and `tests/fixtures/planted_errors.csv`: 14 planted cases (TC-01 … TC-14), each with the record, the expected status and the expected rule.
- `data/source_data/planted_test_cases.csv`: the same 14 cases as one table, for the report.

**Before every end-to-end run:** `python -m src.data.seed` resets the database. Otherwise records saved in an earlier run count as duplicates.
The fixture dates stay valid in real time until **2027-06-30**. TC-10 uses 2030, so it always counts as "future".

**Suggested end-to-end test table (D4), run through the chat UI:**

| Requirement | Use |
|---|---|
| ≥ 5 scenario tests | TC-01 valid WGS84, TC-02 valid UTM, TC-03 missing elevation (question), TC-09 outside site, the P-90 conversation above |
| ≥ 2 negative / edge tests | TC-04 unknown project, TC-07 unsupported system, TC-08 latitude 95, TC-12 bad timestamp, TC-13 elevation 12000, TC-14 unknown type |
| 1 multi-turn test | the P-90 conversation: in turn 2 the bot must keep project, coordinates, time, surveyor and instrument, and ask only for the elevation |
| 1 failure-recovery test | backend started with `SURVEY_FORCE_DB_FAILURE=1`: the reply must be FAILED, not saved, with no crash. Then restart normally and the same request gives SUCCESS. |
| Ambiguity / clarification | "show me P71" gives P-71; "why was P-81 flagged?" gives the outside-site reason |
| Duplicate | TC-05 (P-17 already saved) is FLAGGED with DUPLICATE_ID |
| Out of scope | "What's the weather today?": the bot says politely what it can help with and does not call the rule engine or save anything |

Name your test files `tests/test_e2e_*.py`, so they are separate from `tests/test_m2_rules.py` and `pytest` finds them automatically. Use Sai's 5 D1 use cases as the scenario tests, so the use cases and the tests match.

**Write for the report:** the 5 conversation transcripts (D3), the test table with expected versus actual results (D4), the evaluation metrics, and the limitations section. Add the data and rule engine's limitations from section 12 of `docs/M2_DESIGN.md`.
Possible metrics using rule-engine results: rule accuracy (planted cases correct / 14), false-success rate (must be 0), clarification rate (incomplete records that get a question / all incomplete records), and turns to completion.

---

## Everyone also

- **Screenshots** of your own module running on BITS Prayogshala, saved in `evidence/<your-name>/` (needed as evidence in the report).
- A short **README section** for your module (what it does, how to run it). Send it to Sai (coordinator); he merges it into `README.md`.
- **One technical challenge** you faced and how you solved it (a few lines for the report and the video).
- Be ready to **explain and run your own code live** if asked.
- Your **AI-assistance line** (which tools you used and for what), and your **signature** on the declaration.

## Video plan

One video, recorded in this order. Each person records their own part (about 3–4 minutes) and notes the **start and end times**.

| Order | Who | Part |
|---|---|---|
| 1 | Sai Kumar T S (coordinator) | Team intro and app startup (about 2 min), then dialogue manager and LLM |
| 2 | Jeevitha A | Data and rule engine |
| 3 | Dayashri D | Backend API and action layer |
| 4 | Spoorthy N Kumar | Chat UI, end-to-end tests and evaluation |

In your part: introduce yourself (name and registration number), show your own files, run your own code, explain one design choice and one challenge. Jeevitha's script is in `docs/member2/video_script.md` as an example; it also has suggested team-intro text for Sai.

## Key dates

To be confirmed in the team chat:
- Everyone's GitHub username sent to Jeevitha: ____
- Code merged into `main`: ____
- Report sections sent to Sai: ____
- Video parts recorded: ____
- Final submission on the LMS (Sai): ____

---

## What Sai does (coordinator)

- Reviews and merges pull requests (Jeevitha also checks any change to `src/data/` or `src/rules/`).
- Adds `.env.example` (LLM key placeholder only), `README.md` (purpose, setup, run commands, tests, limitations, who owns what), `CONTRIBUTIONS.md` and `STREAM_LINK.txt`.
- Assembles the report `Group_71_A1_PhaseI_Report.pdf`: cover with all 4 names and registration numbers, abstract, everyone's sections, contribution matrix, signed declaration, GitHub and Stream links, references and AI-assistance disclosure.
- Records the video intro, uploads the full video to Microsoft Stream and checks that faculty can open it.
- Tags the final version `assignment-1` and submits on the LMS before the deadline.

**What Sai needs from each of you, by the agreed date:**
- your report sections (listed above);
- your commit IDs: `git log --oneline --author="<your name>"`;
- your video part's start and end times;
- your AI-assistance line, and your signature on the declaration.

## What Jeevitha does (repository owner, data and rule engine)

- Invites everyone to the repository (only the owner account can) and manages its settings.
- Maintains `src/data/`, `src/rules/`, `tests/test_m2_rules.py` and `tests/fixtures/`, and answers questions about them.
- Sends Sai her report sections, commit IDs, video times, AI-assistance line and signature, like everyone else.

Questions about the data and rule engine: contact Jeevitha A. Questions about the project, report, video or submission: contact Sai Kumar T S (coordinator).
