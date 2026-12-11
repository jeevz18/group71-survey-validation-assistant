# Contributions

Group 71, Survey Validation Assistant. BITS Pilani WILP, Conversational AI (S1-26_AIMLCZG521), Assignment 1, Phase I.

This file repeats section 10 of the report, `Group_71_A1_PhaseI_Report.pdf`. Each member's own write-up is in section 6 of the report; the design document is `docs/DESIGN.md`. AI assistance is disclosed in section 12 of the report.

## Contribution matrix

Commit evidence is from the group repository's `main` branch. The time of each member's part in the video is in the fourth column.

| Member | Registration No. | Technical contribution | Video timestamp | Demonstrated component | Repository evidence |
|---|---|---|---|---|---|
| 1: Sai Kumar T S | 2025AA05572 | LLM integration and dialogue management: intent and field extraction with Gemini and an offline extractor, conversation state with context merging, clarification, confirmation before review, dialogue tests, the Prayogshala run and its seven screenshots | **[TO FILL: mm:ss–mm:ss]** | A clarification question and context memory in one conversation | `src/dialogue/*`, `tests/test_dialogue.py`, `.env.example`, the seven Prayogshala screenshots of section 6.5 (`evidence/app_01` to `app_07`, first added as `evidence/sai/*`); commits `c548c28`, `b182ebe`, `ac301be`, `2c49457`, `1b2dfe6`, `94d9ce6` (GitHub account saikumarbecse-max, author name SaiKumarBits); https://github.com/jeevz18/group71-survey-validation-assistant/commits?author=saikumarbecse-max |
| 2: Jeevitha A | 2025AA05523 | Data and rule engine: SQLite schema, synthetic data generator, 12 validation rules, database helpers, 31 unit tests, 14 planted test cases, interface document | **[TO FILL: mm:ss–mm:ss]** | Seeding the database, the rules demo on the 14 planted cases, the 31 tests passing | `src/data/*`, `src/rules/*`, `tests/test_rules.py`, `tests/fixtures/*`, `docs/interfaces.md`; commits `9cfaad3`, `908d5f6`, `d7c9b01`, `6e4f429`, `867042e`, `512f795`, `3ea4cd3`, `e1d1df8`, `10ec9e2` (GitHub user jeevz18); https://github.com/jeevz18/group71-survey-validation-assistant/commits?author=jeevz18 |
| 3: Dayashri D | 2025AA05351 | Backend API and action layer: 11 FastAPI endpoints, 4 status labels, one reply shape, request logging, error handling, reviewer checks, startup that seeds the database, 149 tests, API contract; the survey time zone (`src/clock.py`); cross-module fixes found in end-to-end testing (section 8.7); the extraction evaluation of the real model (section 8.8) | **[TO FILL: mm:ss–mm:ss]** | API calls with status labels, the P-90 two-step, a database outage handled without a crash, tests passing | `src/api/app.py`, `src/api/main.py`, `src/tools/*`, `tests/backend/*`, `src/clock.py`, `tests/test_clock.py`, `src/evaluation/*`, `tests/test_extraction_eval.py`, `evidence/extraction_eval/*`, `docs/API_CONTRACT.md`; commits `0f20441`, `42eafd6`, `ce8bdcb`, `a210d27`; https://github.com/jeevz18/group71-survey-validation-assistant/commits?author=2025aa05351-source |
| 4: Spoorthy N Kumar | 2025AB05027 | Chat UI, testing and evaluation: Streamlit chat page, UI service, shared API client, end-to-end tests, evaluation metrics, transcripts | **[TO FILL: mm:ss–mm:ss]** | An end-to-end run of the five use cases and the test results | `src/ui/*`, `src/api/client.py`, `tests/test_e2e_*.py`, `.streamlit/config.toml`; commit `55add1e`; https://github.com/jeevz18/group71-survey-validation-assistant/commits?author=kumspo |

**GitHub accounts.** Each member committed from their own GitHub account. The account names are personal, so this list ties each one to the member's BITS registration number:

- Sai Kumar T S (2025AA05572): GitHub account `saikumarbecse-max`; his commits show the author name `SaiKumarBits`. Commits: https://github.com/jeevz18/group71-survey-validation-assistant/commits?author=saikumarbecse-max
- Jeevitha A (2025AA05523): GitHub account `jeevz18` (repository owner). Commits: https://github.com/jeevz18/group71-survey-validation-assistant/commits?author=jeevz18
- Dayashri D (2025AA05351): GitHub account `2025aa05351-source`; her commits show the author name `Dayashri` and her BITS email. Commits: https://github.com/jeevz18/group71-survey-validation-assistant/commits?author=2025aa05351-source
- Spoorthy N Kumar (2025AB05027): GitHub account `kumspo`; her commit shows the author name `Spoorthy N Kumar`. Commits: https://github.com/jeevz18/group71-survey-validation-assistant/commits?author=kumspo

## Individual contribution declaration

We declare that the identified contributions are accurate, code and evaluation evidence are authentic, AI assistance is disclosed, and every member can explain and reproduce their own work.

| Member | Registration No. | Owned source files / tasks | Commit IDs / evidence | Signature / date |
|---|---|---|---|---|
| 1 | 2025AA05572 | `src/dialogue/`, `tests/test_dialogue.py`, `.env.example`, Prayogshala screenshots (`evidence/app_01` to `app_07`) | see the matrix above | Sai Kumar T S, 11 Dec 2026 |
| 2 | 2025AA05523 | `src/data/`, `src/rules/`, `tests/test_rules.py`, `tests/fixtures/`; coordinator: repository, final report and submission | see the matrix above | Jeevitha A, 11 Dec 2026 |
| 3 | 2025AA05351 | `src/api/app.py`, `src/api/main.py`, `src/tools/`, `tests/backend/`, `src/clock.py`, `tests/test_clock.py`, `src/evaluation/`, `tests/test_extraction_eval.py` | see the matrix above | Dayashri D, 10 Dec 2026 |
| 4 | 2025AB05027 | `src/ui/`, `src/api/client.py`, `tests/test_e2e_*.py` | see the matrix above | Spoorthy N Kumar, 11 Dec 2026 |
