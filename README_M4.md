# Module 4: Streamlit UI and Evaluation (Spoorthy N Kumar)

Streamlit chat interface for entering synthetic survey records and checking them with the FastAPI backend. The UI keeps conversation context between turns, displays backend status labels, and never claims a record was saved unless the backend replies `SUCCESS`.

## Run locally

From the repository root, install the project dependencies:

```powershell
python -m pip install -r requirements.txt
```

The dialogue extractor uses Gemini by default. Copy `.env.example` to `.env` and set your own key:

```powershell
Copy-Item .env.example .env
```

Edit `GEMINI_API_KEY` in `.env`; do not commit `.env`. For a local demo without an LLM key, set the offline extractor in the terminal used to start Streamlit:

```powershell
$env:LLM_PROVIDER = "fake"
```

Start the backend in one terminal:

```powershell
python -m src.api.main --port 8000
```

Start the UI from the repository root in another terminal:

```powershell
python -m streamlit run src/ui/app.py
```

Open the local Streamlit URL printed in the terminal (normally `http://localhost:8501`). Set `SURVEY_API_URL` before starting Streamlit to use a different backend URL; the sidebar also displays the backend connection status.

## UI behavior

- Sends record turns to `POST /submit` and preserves the returned record when clarification is needed.
- Routes each chat turn through `src.dialogue.manager.handle_message`; the manager uses the shared API client, and the backend is the only layer that saves records.
- Supports searching points, viewing flagged-point logs, requesting review for a flagged record, and reviewer approve/hold/reject actions.
- Asks for explicit yes/no confirmation before sending a flagged record for reviewer approval.
- Displays `"<label>: <message>"` when the backend supplies a label, otherwise displays its message.
- Keeps the record after backend failures so the user can retry; clears it after a confirmed save or review request.
- Starts a fresh chat with **Start new conversation**.
- Introduces field-surveyor, reviewer/QA, and project-coordinator personas. These are examples only; the prototype has no authentication or role enforcement.
- Uses the survey-themed light palette configured in `.streamlit/config.toml` and provides complete and multi-turn synthetic examples in the sidebar.

The example record and coordinates are synthetic test data only.

## Tests

Run the Member 4 tests:

```powershell
python -m pytest -q tests/test_e2e_ui_service.py tests/test_e2e_ui_integration.py
```

Run all repository tests:

```powershell
python -m pytest -q
```

The service tests use a fake API client to cover individual chat behaviors. The integration tests drive the Streamlit chat widget with `AppTest`, call the real FastAPI routes through `TestClient`, and use a temporary SQLite database. They cover WGS84 and UTM submissions, clarification, flagged-record correction, review confirmation, invalid projects and UTM zones, lookups, and database failure recovery. The deterministic fake extractor is used so the scenarios run without a Gemini key.

The M4 evaluation tables, transcripts, metric definitions, limitations, and technical challenge are prepared in [`docs/member4/report_sections.md`](docs/member4/report_sections.md). Capture the required BITS Prayogshala screenshots separately; the automated tests do not create or claim those screenshots.

The UI architecture, conversation-state transitions, API boundary, technology decisions, error handling, and verification design are documented in [Markdown](docs/M4_DESIGN.md) and [PDF](docs/M4_DESIGN.pdf).

## Limitations

- The interface depends on the dialogue extractor for free-text parsing. The offline fake extractor recognizes only a limited set of phrases and formats.
- The UI is not an authentication boundary. Backend reviewer endpoints have no login or role checks.
- `AppTest` verifies Streamlit chat interactions in-process; it does not replace a live BITS Prayogshala demonstration or its screenshots.
