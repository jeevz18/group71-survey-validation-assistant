# Module 4 design: Streamlit interface and conversation flow

- **Project:** Group 71, Geospatial Land-Survey Field-Record Validation Assistant
- **Module owner:** Spoorthy N Kumar, Member 4
- **Scope:** `src/ui/` and the Streamlit-to-API user workflow
- **Related documents:** [README_M4.md](../README_M4.md), [M4 report sections](member4/report_sections.md), [Module 3 design](M3_DESIGN.md)

---

## 1. Purpose and responsibilities

Module 4 provides the user-facing chat interface for surveyors, reviewers, and project coordinators. A user can describe a survey point in natural language, respond to a clarification, correct a flagged field, look up a saved point, inspect a validation log, or request and record a review decision.

The interface presents the backend's result and manages the conversation around it. It does not decide whether coordinates or other survey values are valid and does not write directly to the database. Validation and persistence remain responsibilities of the backend and its rule/data modules.

### In scope

- A Streamlit chat screen with field guidance, persona workflows, examples, API status, and a conversation transcript.
- Conversation state for an in-progress record and reviewer confirmation.
- Calls to the shared dialogue extractor and the FastAPI API using JSON over HTTP.
- Clear response labels and retry behavior that avoid claiming an unsuccessful write.
- Automated UI-service and end-to-end integration tests.

### Out of scope

- Authentication or role-based authorization; personas are guidance, not access controls.
- Map display, coordinate conversion, survey-document retrieval, or advanced statistical anomaly analysis.
- Replacing the backend's deterministic validation rules or database.

## 2. Design-requirement coverage

| Design concern | Module 4 coverage |
|---|---|
| Component architecture and user-to-response flow | Sections 3 and 7 |
| UI components and responsibilities | Section 4 |
| Conversation state and dialogue paths | Section 6 |
| API boundary and response contract | Section 8 |
| Error handling and prevention of false success | Section 9 |
| Technology choices and trade-offs | Section 10 |
| Verification approach and scenario coverage | Section 11 |
| Limitations and future work | Section 12 |

*Table 1: Module 4 design coverage.*

## 3. Architecture and data flow

The Streamlit app and conversation service run in the UI process. The service uses the shared dialogue extractor to interpret a message, then uses `ApiClient` for backend actions. The FastAPI backend returns the action result; the service turns it into a clarification, explanation, or labeled response for the chat.

```text
  Surveyor / reviewer / coordinator
                  |
                  | chat message
                  v
  +----------------------------------------+
  | Streamlit UI                 app.py    |
  | guidance, personas, examples, chat     |
  +-------------------+--------------------+
                      |
                      v
  +----------------------------------------+
  | ChatService                  service.py|
  | UI adapter; keeps manager session ID  |
  +-------------------+--------------------+
                      |
                      | handle_message(session_id, text)
                      v
  +----------------------------------------+
  | Dialogue manager           manager.py  |
  | intent routing and context state      |
  +-------------+------------------+-------+
                |                  |
      natural   |                  | HTTP + JSON
      language  v                  v
  +----------------------+  +----------------------+
  | Shared dialogue      |  | ApiClient            |
  | extractor            |  | src/api/client.py    |
  | src/dialogue         |  +----------+-----------+
  +----------+-----------+             |
             |                         | local backend URL
             | optional configured     v
             | LLM provider     +----------------------+
             v                  | FastAPI backend      |
       LLM provider              | Module 3 actions     |
                                +----------+-----------+
                                           |
                                           v
                                Module 2 rules and data
                                SQLite survey database

  Backend result -> ApiClient -> ChatService -> Streamlit transcript
  Conversation state is held in Streamlit session state, not SQLite.
```

*Figure 1: Module 4 architecture. The dialogue extractor is shared with Module 1; it is called locally by the service. Backend actions and database validation remain behind the FastAPI boundary.*

`ChatService` calls `handle_message` once per user turn. The dialogue manager uses the configured extractor (Gemini by default) and sends data actions through the shared API client; it does not call the database or rule engine directly. Automated tests select the deterministic fake provider and route API calls through FastAPI's test client. The UI's backend URL defaults to `http://127.0.0.1:8000` and can be changed in the sidebar or through `SURVEY_API_URL`.

## 4. Components

| Component | Responsibility |
|---|---|
| `src/ui/app.py` | Configures the Streamlit page; displays field guidance, personas, examples, API health, and chat messages; stores the service and transcript in Streamlit session state. |
| `src/ui/service.py` | Thin adapter that keeps a session ID for the Streamlit conversation and passes each turn to the dialogue manager. |
| `src/dialogue/manager.py` | Extracts intents, owns multi-turn state, routes actions, requests reviewer confirmation, and turns API results into dialogue responses. |
| `src/dialogue/state.py` | Holds the in-memory record, errors, validation status, and pending review confirmation for each session ID. |
| `src/api/client.py` | Sends JSON requests to FastAPI using Python's standard-library HTTP client; normalizes responses and reports connection, HTTP, timeout, and invalid-JSON failures as `FAILED`. |
| `.streamlit/config.toml` | Defines the Streamlit theme. |
| `tests/test_e2e_ui_service.py` | Tests service behavior with a controlled API client. |
| `tests/test_e2e_ui_integration.py` | Exercises chat flows against the real FastAPI application and a temporary SQLite database; uses Streamlit `AppTest` for UI-level submissions. |

*Table 2: Module 4 components.*

## 5. User experience

The page introduces the assistant's purpose and gives users practical ways to begin:

- **Field guidance** lists common record fields and coordinate-system-specific values.
- **Persona guidance** describes field-surveyor, reviewer/QA, and project-coordinator workflows. These descriptions do not grant or restrict permissions.
- **Start and follow-up guidance** shows a record submission, a missing-field reply, and point lookup examples.
- **Sidebar examples** include a complete record and a multi-turn example that intentionally omits elevation.
- **Backend status** reports whether the API is reachable.
- **Chat transcript** displays user turns and assistant responses. A new-conversation action clears the transcript and service state.

Users may provide a complete record in one message or let the assistant ask for missing details. Validation explanations identify fields to correct when the backend flags a record. The UI does not silently convert an API failure into a successful save.

## 6. Conversation state and transitions

`ChatService` is kept in `st.session_state`, so its session ID survives Streamlit reruns during a conversation. The dialogue manager uses that ID to retrieve the session state containing the current record, validation errors and status, and whether a yes/no review confirmation is pending. The visible transcript is stored separately as chat messages. Starting a new conversation or changing the backend URL removes the old manager session.

| Event | State behavior | User-facing behavior |
|---|---|---|
| Start a conversation | Empty record and no pending confirmation | User can submit a record or ask for a lookup. |
| Submit or clarify a record | Non-empty extracted values are merged into the current record. A different point ID starts a new record. | Service submits the merged record and displays the backend result. |
| Backend returns `NEEDS_INFO` | Keep the record and returned missing fields. | Ask for the first missing field; the next reply is merged into the same record. |
| Backend returns `FLAGGED` | Keep the record, validation status, and errors. | Explain the flagged details and invite correction. |
| Backend confirms `ACCEPTED` with `SUCCESS` | Clear the in-progress record. | Confirm the save and invite the user to check another point. |
| User requests review of a flagged record | Keep the record and mark confirmation as pending. | Ask explicitly for yes or no before sending it. |
| User confirms or cancels review | On yes, call the review-request endpoint; on no, clear the pending-confirmation flag without sending. | Report the backend result or confirm that no request was made. |
| API/database failure | Preserve the current record so it can be retried. | Show `FAILED`; do not claim that a save or review request succeeded. |
| Start a new conversation or change backend URL | Replace the service and clear chat messages. | Begin with a clean conversation. |

*Table 3: Conversation state transitions.*

Lookup intents do not replace the record being assembled. Reviewer approve, hold, and reject intents require a point reference and are sent to their corresponding backend actions.

## 7. Processing sequence

1. Streamlit receives a chat turn, adds it to the transcript, and calls `ChatService.send`.
2. `ChatService` calls `handle_message(session_id, text)` in the dialogue manager.
3. If a review confirmation is pending, the manager accepts a recognized yes/no response before processing another intent.
4. Otherwise, the manager calls the shared extractor with the message and current time.
5. The manager routes the extracted intent:
   - **Record:** merge fields and call `POST /submit`.
   - **Lookup:** call `GET /search`.
   - **Why flagged:** call `GET /points/{point_id}/log`.
   - **Send for review:** ask for confirmation, then call `POST /request-review` after yes.
   - **Review decision:** call `POST /approve`, `POST /hold`, or `POST /reject`.
6. `ApiClient` sends the request to FastAPI and normalizes its JSON result.
7. The manager decides whether to ask a follow-up, explain a flag, retain state for retry, or clear a completed record.
8. `ChatService` returns the manager's reply, which Streamlit renders in the transcript.

## 8. Backend interface

`ApiClient` uses JSON request and response bodies and a five-second default request timeout. It normalizes results to include `label`, `message`, `point_id`, `validation_status`, `errors`, `missing_fields`, `record`, and `data`. A label is displayed as a prefix (for example, `SUCCESS: ...`); responses without a label are shown as conversational text.

| User operation | Backend request |
|---|---|
| Show backend status | `GET /health` |
| Validate and save a survey record | `POST /submit` |
| Find a saved point | `GET /search?text=...` |
| Explain a point's validation history | `GET /points/{point_id}/log` |
| Request a reviewer decision | `POST /request-review` |
| Approve, hold, or reject a point | `POST /approve`, `POST /hold`, or `POST /reject` |

*Table 4: FastAPI operations used by the UI.*

The UI relies on the backend's action labels and validation result. It does not treat the presence of a locally assembled record as proof that the backend saved it.

## 9. Error handling and reliability

- An unavailable dialogue provider returns a `FAILED` response before an action is sent to the backend.
- Connection errors, timeouts, invalid JSON, and unsuccessful HTTP responses are surfaced as failures by `ApiClient`.
- A failed submission leaves the record in conversation state so a user can retry without re-entering every field.
- Successful record clearing is gated on an accepted validation status and a backend `SUCCESS` label. A review request clears the record only after the backend reports `PENDING APPROVAL` or `SUCCESS`.
- Health status is a connectivity indicator only. The UI notes that the database is checked when an action is submitted.

The backend remains authoritative for validation and persistence. A green connectivity indicator does not imply a submitted record passed validation or was saved.

## 10. Technology decisions

| Choice | Reason | Trade-off |
|---|---|---|
| Streamlit | Provides a Python-native chat UI suitable for the project's workflow and `AppTest` can exercise widgets in-process. | Not a custom production front end; reruns require conversation state to be kept in Streamlit session state. |
| Python `urllib` JSON client | Keeps the UI-to-API client small and avoids a separate HTTP dependency. | Request and response handling is implemented in the project client rather than delegated to a larger client library. |
| Dialogue manager separated from the page | Keeps intent routing and conversation transitions independently testable from Streamlit rendering; the UI adapter only connects the page to the manager. | Session state is in process memory and is not durable across a restart. |
| FastAPI backend boundary | Reuses the shared action, validation, and persistence implementation rather than duplicating business rules in the UI. | The backend must be running and reachable for actions that use saved data. |
| Deterministic fake extractor in tests | Makes integration scenarios repeatable and independent of credentials and external model availability. | Does not measure Gemini accuracy or free-text interpretation quality. |
| Streamlit `AppTest`, FastAPI `TestClient`, and temporary SQLite | Verifies the UI-to-service-to-real-route behavior without changing the project's working database. | In-process tests do not replace a live hosted demonstration or usability evaluation. |

*Table 5: Module 4 technology choices.*

## 11. Verification strategy

The service tests use a controlled API client to cover individual conversation behaviors. Integration tests use `LLM_PROVIDER=fake`, a seeded temporary SQLite database, and the real FastAPI application through `TestClient`. Streamlit `AppTest` drives the chat widget for UI-level flows.

The scenarios cover:

- Complete WGS84 and UTM record submissions.
- Missing-field clarification followed by completion.
- Correction of a flagged coordinate.
- Rejection of a UTM zone inconsistent with its project.
- Unknown-project handling without saving.
- Explicit confirmation before a flagged record is sent for review, followed by a reviewer decision.
- Search and validation-log lookup.
- Database failure, retained conversation state, and successful retry.

These tests verify deterministic behavior and backend state changes. They do not claim model-quality, performance, or real-user usability results. Test commands and current setup instructions are in [README_M4.md](../README_M4.md).

## 12. Limitations and future work

- The interface has no authentication or role enforcement; any user who can reach the backend can invoke reviewer actions.
- The offline fake extractor supports only a limited set of phrases and formats. Provider-backed extraction needs separate evaluation.
- Session conversation state is not persisted across browser sessions or process restarts.
- Coordinate transformation, map visualization, survey-document retrieval, and advanced anomaly analysis are not implemented in this module.
- `AppTest` does not replace the required live demonstration. Genuine BITS Prayogshala screenshots must be captured separately for the final report.

---

*Module 4 design document. Synthetic records are used in examples and automated tests.*
