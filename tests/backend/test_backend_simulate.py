"""
Backend tests – simulate (dry-run) action.

Run:    python -m pytest -v tests/backend/test_backend_simulate.py
"""

import pytest

from src.data import db
from src.tools.labels import Label
from src.tools.simulate import simulate
from src.tools.submit import submit


@pytest.fixture()
def run(temp_db, test_now):
    """simulate() pointed at the temp database and the fixed clock."""
    return lambda record: simulate(record, db_path=temp_db, now=test_now)


def test_valid_record_is_simulated_not_success(run, valid_record):
    result = run(valid_record)
    assert result.label is Label.SIMULATED and result.validation_status == "ACCEPTED"
    assert "Dry run" in result.message


def test_simulate_never_writes(run, temp_db, valid_record):
    run(valid_record)
    assert db.get_point("P-90", db_path=temp_db) is None


def test_simulating_twice_never_becomes_a_duplicate(run, valid_record):
    assert run(valid_record).label is Label.SIMULATED
    assert run(valid_record).label is Label.SIMULATED


def test_a_real_submit_still_works_after_a_dry_run(run, temp_db, test_now, valid_record):
    run(valid_record)
    assert submit(valid_record, db_path=temp_db, now=test_now).label is Label.SUCCESS


def test_needs_info_and_flagged_are_not_simulated(run, control_point):
    needs_info = run(control_point)
    flagged = run({**control_point, "elevation": 12000})
    assert needs_info.label is None and needs_info.missing_fields == ["elevation"]
    assert flagged.label is None and flagged.validation_status == "FLAGGED"


def test_database_outage_is_failed(tmp_path, test_now, valid_record):
    result = simulate(valid_record, db_path=str(tmp_path / "nope.db"), now=test_now)
    assert result.label is Label.FAILED
