# Backend API contract (Module 3) - for the dialogue manager (Sai) and the UI (Spoorthy)

**Owner:** Dayashri D (2025AA05351). All records are synthetic test data.
Every example below is a real reply from the running server.

## Run it

```bash
python -m src.api.main --port 8000        # seeds data/survey.db first if it is missing
curl localhost:8000/health                # "is it up?"
```

Outage test: start with `SURVEY_FORCE_DB_FAILURE=1`. Every database call fails and the bot must answer FAILED, not crash. Unset it and restart to recover. `/health` still says "up" during an outage (it checks the server only, not the database).

## Endpoints

| Need | Call | Body / query |
|---|---|---|
| Is the server up | `GET /health` | - |
| Check a record, nothing written | `POST /validate` | `{"record": {...}}` |
| Save a record | `POST /submit` | `{"record": {...}}` |
| Dry run (nothing written) | `POST /simulate` | `{"record": {...}}` |
| Send a FLAGGED record to a reviewer | `POST /request-review` | `{"record": {...}}` |
| Reviewer decision | `POST /approve`, `/hold`, `/reject` | `{"point_id": "P-96", "note": "optional"}` |
| Fuzzy find ("P71") | `GET /search?text=P71` | - |
| Show one point | `GET /points/{point_id}` | - |
| Why was it flagged | `GET /points/{point_id}/log` | - |

Record fields are listed in `docs/interfaces.md`. Spelling is cleaned for you (`wgs84`, `Control`, `p-17`).
Relative times ("10:32 today") must be converted to ISO (`2026-12-05T10:32:00`) before calling.

## One reply shape (every endpoint, errors included)

```json
{"label": null, "message": "...", "point_id": null, "validation_status": null,
 "errors": [], "missing_fields": [], "record": null, "data": null}
```

| Field | Meaning |
|---|---|
| `label` | `SUCCESS`, `SIMULATED`, `PENDING APPROVAL`, `FAILED`, or `null` = nothing was done |
| `message` | Plain English, without the label word. Show it as `"<label>: <message>"` |
| `validation_status` | `ACCEPTED`, `FLAGGED`, `NEEDS_INFO`, `ERROR`, or `null` (lookups, reviewer actions) |
| `missing_fields` | What to ask for (`NEEDS_INFO`) |
| `errors` | `[{rule, field, message}]` for `FLAGGED`: say the message, ask for a corrected `field` |
| `record` | The cleaned record. **Keep it as the conversation state**: merge each answer into it and send it again |
| `data` | Lookup payload (`/search`, `/points/...`, `/points/.../log`) |

## What the bot may say

| Situation | `label` | `validation_status` | Bot does |
|---|---|---|---|
| Saved | `SUCCESS` | `ACCEPTED` | `"SUCCESS: record saved"` |
| Field missing | `null` | `NEEDS_INFO` | Ask for `missing_fields[0]` only |
| Rule broken | `null` | `FLAGGED` | Explain `errors`, ask for a correction. **Never say saved.** |
| Sent to reviewer | `PENDING APPROVAL` | `FLAGGED` | Only after the user agreed |
| Reviewer acted | `SUCCESS` | `null` | `"P-96 status changed to REJECTED"` |
| Dry run | `SIMULATED` | `ACCEPTED` | `"SIMULATED: nothing was saved"` |
| Outage, bad request, or write refused | `FAILED` | any | `"Nothing was saved"` |

**Rule:** say "saved" only when `label == "SUCCESS"`. `FAILED` always means nothing changed. A bad request returns HTTP 422, a wrong URL or method returns 404 or 405, and an unexpected error returns 500. All of them come back with `label: "FAILED"` in the same shape.
## Example: UC2 (P-90, two turns)

Turn 1: `POST /submit` without an elevation.

```json
{"label": null, "message": "P-90 is missing: elevation.", "point_id": "P-90",
 "validation_status": "NEEDS_INFO",
 "errors": [{"rule": "MISSING_FIELD", "field": "elevation", "message": "Required field 'elevation' is missing"}],
 "missing_fields": ["elevation"],
 "record": {"point_id": "P-90", "project_id": "PRJ-01", "point_type": "control", "coord_system": "WGS84",
            "lat": 13.045, "lon": 77.596, "observed_at": "2026-12-05T10:32:00",
            "surveyor": "S-03", "instrument": "GNSS-R1"},
 "data": null}
```

Turn 2: send `record` from turn 1 plus `"elevation": 912.4`.

```json
{"label": "SUCCESS", "message": "P-90 passed all checks and was saved.", "point_id": "P-90",
 "validation_status": "ACCEPTED", "errors": [], "missing_fields": [], "record": {"...": "..."}, "data": null}
```

## Example: UC5 (flagged, review, reject)

- `POST /request-review` with P-96 and elevation 12000:
  `label: "PENDING APPROVAL"`, `validation_status: "FLAGGED"`, `errors[0].rule: "ELEVATION_RANGE"`.

- `POST /reject` with `{"point_id": "P-96", "note": "elevation typo"}`:
  `label: "SUCCESS"`, `message: "P-96 status changed to REJECTED."`

- `POST /request-review` and `POST /approve` reply `FAILED` (nothing saved or changed) when a flagged record also has a required field missing, a value cannot be read as a number or timestamp, the coordinates are impossible, or the project, point type or coordinate system does not exist. The `message` names the reason, for example `"P-96 cannot be sent for review: required details are missing (project_id). Please correct it first. Nothing was saved."` Keep the record and ask the user to correct it. Plausibility flags such as elevation 12000 are not refused, and a record that is only missing a field is not refused either: it gets the normal question, with `label: null`.

- `POST /approve` without a `note` is accepted. The audit log records "no reason given" with the flags it accepted.

## Example: UC4 (lookups)

- `GET /search?text=P71` -> `message: "Found P-71."`, `data: [ {point...} ]`. If several match, ask "Did you mean ...?".
- `GET /points/P-81/log` -> `data[0].rule: "OUTSIDE_SITE"`. Use this text; do not let the LLM invent a reason.
- For a point that is now ACCEPTED (corrected and resubmitted, or approved by a reviewer), the message reads `"P-96 is ACCEPTED now. Earlier log: ..."`, so old failures are not shown as current problems. `data` still holds the full log.

## Known limits

- No login on reviewer actions (`/approve`, `/hold`, `/reject`).
- No endpoint that lists pending reviews: the reviewer names the `point_id`.
- Further limits, all planned for Phase 2, are in `README_M3.md`, section Limitations.