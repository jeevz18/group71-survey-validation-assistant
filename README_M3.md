# Module 3: Backend API and Action Layer (Dayashri D)

FastAPI backend that turns the chatbot's requests into actions (validate, save, review, look up) and reports every outcome with an honest label: `SUCCESS`, `SIMULATED`, `PENDING APPROVAL` or `FAILED`.

## Run it

```bash
pip install -r requirements.txt
python -m src.api.main --port 8000     # seeds data/survey.db first if it is missing, then serves
curl localhost:8000/health             # is it up?
pytest -v tests/m3                     # run Module 3 tests (146 tests)
```

Tested on Python 3.14. Interactive API docs are served at `http://localhost:8000/docs` while the server runs.

## Try it (the P-90 example)

A control point needs an elevation. Without it, the backend asks for it and saves nothing:

```bash
curl -s -X POST localhost:8000/submit \
  -H 'Content-Type: application/json' \
  -d '{"record":{"point_id":"P-90","project_id":"PRJ-01","point_type":"control","coord_system":"WGS84","lat":13.045,"lon":77.596,"observed_at":"2026-12-05T10:32:00","surveyor":"S-03","instrument":"GNSS-R1"}}'
```

The reply has `"label": null`, `"validation_status": "NEEDS_INFO"` and `"missing_fields": ["elevation"]`. Send the same record again with `"elevation":912.4` added and the reply is `"label": "SUCCESS"`: the record was saved.

**Failure recovery.** Restart with `SURVEY_FORCE_DB_FAILURE=1 python -m src.api.main` and send any record: the reply is `FAILED` and nothing is saved. Restart without the variable and a new record (for example `P-91`) is saved again. To keep your real `data/survey.db` untouched during a demo, add `SURVEY_DB_PATH=/tmp/demo.db`.

## What it exposes

| Action | Endpoint | Can it write? |
|---|---|---|
| Check a record | `POST /validate` | no |
| Save a record | `POST /submit` | yes, only if every rule passed |
| Dry run | `POST /simulate` | no (labelled `SIMULATED`) |
| Send a flagged record to a reviewer | `POST /request-review` | yes (`PENDING APPROVAL`) |
| Reviewer decision | `POST /approve`, `/hold`, `/reject` | yes (status change) |
| Find, show and explain points | `GET /search`, `/points/{id}`, `/points/{id}/log` | no |
| Is the server up | `GET /health` | no |

Every reply, errors included, has the same shape (`label`, `message`, `point_id`, `validation_status`, `errors`, `missing_fields`, `record`, `data`). Full contract with real example replies: `docs/API_FOR_M1.md`.

## Folder layout

```text
src/
  api/
    app.py          routes, request models, request logging, error handlers
    main.py         startup: seed the database if missing, then serve
  tools/
    validate.py     check a record, write nothing
    submit.py       validate, then save only if it passed
    simulate.py     dry run of submit
    request_review.py save a flagged record as PENDING_APPROVAL
    review.py       approve, hold, reject
    lookup.py       find, show and explain points
    labels.py       the four labels and the no-false-success rule
    result.py       the one reply shape (ActionResult)
    ids.py          point ID cleanup
    reviewable.py   what a reviewer can take on
tests/
  m3/               146 Module 3 tests
docs/
  API_FOR_M1.md     API contract for the dialogue manager and the UI
  M3_DESIGN.md      architecture, components, pipeline, error handling, technology table
```

## Design choices

- **Success only after a confirmed write:** the label comes from whether `save_point` returned True, never from validation alone, so the bot cannot say "saved" when nothing was saved.
- **One reply shape for everything:** the dialogue manager and the UI need no special cases, even for bad requests, unknown URLs and crashes (those come back as `FAILED`).
- **One endpoint per action:** each action is tested, logged and explained on its own; the LLM only chooses which one to call.
- **Dry run is its own endpoint (`/simulate`):** a hidden server-wide switch could leave the server silently not saving real data.
- **The backend never judges validity:** the rule engine (Module 2) decides, the actions only act on its result.
- **A reviewer only judges readable values:** a flagged record that also has missing or unreadable data, or an unknown project, point type or coordinate system, is refused with `FAILED` before it can be sent for review or approved. Plausibility flags (for example an elevation of 12000 m) stay reviewable.
- **Every request is logged:** one line with the endpoint, input (cut to 300 characters), status and label. Failures are logged as warnings.

## Limitations

All of these are planned for Phase 2.

- **Simultaneous reviewer decisions.** Two reviewers deciding one point at the same moment can both get `SUCCESS`, and the later decision overwrites the earlier. *Phase 2:* check the status in the same write.
- **Server clock.** Times are compared with the machine's own clock, so the backend must run on a machine set to India time. *Phase 2:* one configured time zone.
- **Input checks.** IDs are not format-checked (`p90` is stored apart from `P-90`), and some rejections use loose wording (`UTM 44N` is flagged as an unsupported system, `lat = "abc"` as out of range). *Phase 2:* enforce the ID pattern and add clearer messages.
- **Check-only requests from the chat.** `/simulate` works over the API, but the chat saves "just check, do not save" as a normal record. *Phase 2:* a check-only intent that calls `/simulate`.

All data is synthetic. Point IDs, coordinates, elevations, surveyor codes and instrument codes are invented. No real survey, location or personal data is used.