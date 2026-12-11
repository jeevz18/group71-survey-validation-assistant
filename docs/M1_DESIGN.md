# Module 1 design: dialogue manager (language understanding, context, clarification)

- **Project:** Group 71, Geospatial Land-Survey Field-Record Validation Assistant
- **Module owner:** Sai Kumar T S (2025AA05572), Member 1
- **Scope:** `src/dialogue/` (`llm.py`, `extractor.py`, `state.py`, `manager.py`, `replies.py`)
- **Depends on:** Module 3 (backend API, through `src/api/client.py`). **Used by:** Module 4 (`src/ui/service.py` calls `handle_message`).
- All data is synthetic.

## 1. Coverage of the D2 requirement

| D2 item | Where it is covered | Other parts |
|---|---|---|
| Dialogue state and context design | Section 5, Table 3 | UI transcript: Module 4 |
| Intent handling and input understanding | Sections 4 and 6 | Rule logic: Module 2 |
| LLM selection and justification | Section 7, Table 5 | Combined table: Module 3, Table 6 |
| User-to-response pipeline | Section 3 | Full path: Module 3, Figure 3 |
| Clarification and correction logic | Section 5 | Missing-field list: Module 2 |
| Response generation and status labels | Section 8 | Backend labels: Module 3, Table 4 |
| Error handling | Section 9 | Backend errors: Module 3, Table 5 |

*Table 1: D2 requirements and where each is covered.*

## 2. Purpose and responsibilities

The dialogue manager turns a surveyor's sentence into a survey point record, keeps the record across turns, asks only for what is missing, and words the backend's answer. It calls `handle_message(session_id, text)` once per turn and returns `reply`, `status_label` and `record`.

**Key principle:** the language model only reads text. The rule engine decides whether a record is valid, and the backend decides whether it was saved. The reply says "saved" only when the backend label is SUCCESS.

It does not validate records, write to the database or authenticate users.

## 3. Per-turn pipeline

```
user text
   |
   v
manager.handle_message(session_id, text)
   |-- pending yes/no for review?  -> handle that answer first
   |
   |-- extractor.extract(text, now)   -> llm.complete_json -> Gemini
   |        returns {intent, point_ref, note, fields}
   |
   |-- state.merge(fields)            (empty values never overwrite)
   |
   |-- route by intent -> ApiClient -> FastAPI backend (Module 3) -> rules + database
   |
   v
backend result {label, message, errors, missing_fields, record}
   |
   v
replies.* wording + status_label, record kept as session state
```

*Figure 1: One turn through the dialogue manager.*

## 4. Components

| File | Responsibility |
|---|---|
| `llm.py` | Calls Gemini over HTTPS (standard library only), reads `.env`, retries transient errors three times (1.5 s apart), raises `LLMError` when the model is unavailable |
| `extractor.py` | Prompts the model for JSON: an intent plus only the fields the user stated; resolves "today" and times with the current date; offline regex stand-in for tests (`LLM_PROVIDER=fake`) |
| `state.py` | `SessionState` per session ID: surveyor, record, errors, validation status, pending review confirmation; `merge`, `clear_record`, `get_session`, `clear_session` |
| `manager.py` | Intent routing, multi-turn logic, review confirmation, calls to the backend |
| `replies.py` | Status labels and reply wording: missing-field question, flag explanation, saved, not saved, outage, model unavailable, help text |

*Table 2: Module 1 components.*

## 5. Dialogue state and transitions

State is kept in process memory, keyed by session ID. Different sessions never share state.

| Event | State behaviour | Reply |
|---|---|---|
| New record fields | Merged into the current record; surveyor remembered for the session | Submitted to the backend |
| Different point ID | Fresh record, surveyor kept | New submission |
| Backend says NEEDS_INFO | Record and missing fields kept | Asks for the first missing field only |
| Backend says FLAGGED | Record and errors kept | Explains the flagged fields, invites a correction |
| Correction message ("latitude is 13.045") | Merged into the same record | Re-submitted without re-entering other fields |
| Backend SUCCESS | Record cleared | "saved", offers to check another point |
| User asks to send a flagged record for review | Confirmation marked pending | Asks "yes or no" before sending |
| Yes / no | Yes calls `/request-review`; no clears the flag | PENDING APPROVAL, or no request made |
| Backend or model failure | Record kept so the user can retry | FAILED, "Nothing was saved" |

*Table 3: Dialogue state transitions.*

## 6. Intents and backend calls

| Intent | Meaning | Backend call |
|---|---|---|
| record | submit or correct a record | `POST /submit` |
| lookup | find a saved point | `GET /search` |
| why_flagged | explain a flag from the log | `GET /points/{id}/log` |
| send_for_review | ask a reviewer to decide | `POST /request-review` (after yes) |
| review_approve / reject / hold | reviewer decision | `POST /approve`, `/reject`, `/hold` |
| out_of_scope | anything else | none; polite INFO reply with what the bot can do |

*Table 4: Intents and the backend action each one triggers.*

A message that is only a number with an optional unit (for example "912.4 m") is treated as a record intent that sets elevation, so a one-word answer to a clarification question is merged into the open record.

## 7. Model choice and reproducibility

| Item | Value |
|---|---|
| Provider and model | Google Gemini, `gemini-3.5-flash-lite` (configurable with `GEMINI_MODEL`) |
| Temperature | 0.0 |
| Max output tokens | 512 |
| Output format | JSON (`responseMimeType: application/json`) |
| Call method | HTTPS with the Python standard library; three attempts per call |
| Key | `GEMINI_API_KEY` in `.env`, never committed; placeholder in `.env.example` |
| Offline mode | `LLM_PROVIDER=fake` selects a deterministic regex extractor for tests |
| Tested on | Python 3.14 (Codespaces) and Python 3.12 (BITS Prayogshala) |

*Table 5: Language-model settings.*

Gemini was chosen because it is hosted (no GPU needed), supports JSON output and has a free tier suitable for a demo. Temperature 0 keeps extraction repeatable. The model name is configurable because a first choice (`gemini-2.5-flash`) was retired for new users.

## 8. Response labels

The backend returns SUCCESS, PENDING APPROVAL or FAILED (and SIMULATED, not used by the dialogue). The dialogue manager adds NEEDS INFO, FLAGGED and INFO for turns where nothing is saved. The bot never shows SUCCESS or "saved" unless the backend label is SUCCESS.

## 9. Error handling

| Situation | Behaviour |
|---|---|
| Model unavailable, bad key, or timeout (after three tries) | FAILED, "the language model is unavailable", nothing sent to the backend or saved |
| Backend unreachable | FAILED, "The backend is unavailable. Nothing was saved."; record kept for retry |
| Database outage (`SURVEY_FORCE_DB_FAILURE=1`) | FAILED from the backend; shown as is |
| Unrelated message | INFO reply listing what the bot can do |
| Unusual phrasing misread by the model | The rule engine still checks every record, so a misread cannot cause a false save |

*Table 6: Failure behaviour.*

## 10. Verification

- `tests/test_m1_dialogue.py` runs offline with the fake provider and the API test client.
- Full suite at the time of this note: 188 tests passed with `TZ=Asia/Kolkata`, on Python 3.14 (Codespaces) and Python 3.12 (BITS Prayogshala). The current suite is 231 tests (249 with the Streamlit UI tests); see `README.md`.
- Live checks with the real model on Prayogshala: UC1 to UC5, a backend outage and recovery; screenshots in `evidence/sai/`.

## 11. Limitations and future work

- Session state is in memory and is lost on restart.
- Extraction depends on the model and can misread unusual phrasing (retries and the rule engine limit the damage).
- "Today" times depend on the server clock; the project runs with `TZ=Asia/Kolkata`.
- Reviewer actions are not access-controlled in Phase I.
- Phase II: persistent sessions, a stronger extraction evaluation set, and role-based review.
