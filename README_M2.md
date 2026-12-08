# Module 2: Data and Rule Engine (Jeevitha A)

Synthetic survey database plus a deterministic rule engine that validates survey field records.

## Run it

```bash
pip install -r requirements.txt
python -m src.data.seed          # build data/survey.db and the test fixtures
python -m src.data.export_csv    # optional: write the source data as CSV to data/source_data/
python -m src.rules.demo         # show every planted case being validated
pytest -v tests/test_m2_rules.py # run Module 2 tests (31 tests)
```

## Folder layout

```
src/
  data/
    schema.sql     database tables
    db.py          helper functions other modules call
    seed.py        synthetic data generator (fixed seed = reproducible)
    export_csv.py  exports the synthetic data as CSV files
  rules/
    config.py      every threshold in one place
    validator.py   the rules + validate_record()
    demo.py        demo for the video
tests/
  test_m2_rules.py
  fixtures/        planted test cases for Module 4
docs/
  interfaces.md    how other modules use Module 2 (function reference)
  M2_DESIGN.md     Module 2 design: data model, flow, rules, decisions
  HANDOVER_M2.md   what Members 1, 3 and 4 do next
  member2/         report sections, video script, Git steps (Jeevitha A)
data/
  survey.db        generated, not committed
  source_data/     CSV export of the synthetic data
```

## Design choices

- **SQLite:** lightweight, a single file, no server, so it's easy to reproduce.
- **Rules in plain Python, thresholds in `config.py`:** every decision can be explained and tested; the LLM never decides validity.
- **NEEDS_INFO vs FLAGGED:** missing information is a question for the user, not an error, so the chatbot can ask instead of rejecting.
- **Boundary check only after coordinates are valid:** avoids reporting one bad value twice.
- **`save_point()` returns False instead of crashing on duplicates:** the backend can then honestly report FAILED.
- **Fixed random seed and fixed test time:** the same data and the same test results on every machine.
- **Never crash, never fake success:** a missing or broken database gives status `ERROR` (or `False` from `save_point`), never a crash, and no empty database is silently created.
- **Corrections allowed:** a point that was FLAGGED or NEEDS_INFO can be resubmitted; only ACCEPTED, PENDING_APPROVAL or ON_HOLD points count as duplicates.
- **Input cleaning:** case and spelling variants from the chat (`wgs84`, `Control`, `p-17`) and timezones in timestamps are normalised before the rules run.

All data is synthetic. Site names, point IDs, coordinates, elevations, surveyor codes and instrument codes are invented. No real survey, location or personal data is used.
