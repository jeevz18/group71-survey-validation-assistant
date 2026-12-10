"""
Backend tests – validate action.

Run:   python -m pytest -v tests/backend/test_backend_validate.py
"""

import pytest

from src.data import db
from src.tools.labels import Label
from src.tools.validate import validate


@pytest.fixture()
def run(temp_db, test_now):
    """validate() pointed at the temp database and the fixed clock."""
    return lambda record: validate(record, db_path=temp_db, now=test_now)


def test_complete_record_is_accepted_without_a_label(run, control_point):
    result = run({**control_point, "elevation": 912.4})
    assert result.validation_status == "ACCEPTED"
    assert result.label is None        # checked only: not saved, not SUCCESS
    assert result.point_id == "P-90"


def test_missing_field_asks_for_it_and_keeps_the_record(run, control_point):
    result = run(control_point)
    assert result.validation_status == "NEEDS_INFO" and result.label is None
    assert result.missing_fields == ["elevation"]
    assert result.record["instrument"] == "GNSS-R1"   # conversation state


def test_rule_failure_is_flagged_with_rule_and_field(run, control_point):
    record = {**control_point, "point_id": "P-95", "point_type": "boundary", "lat": 13.20}
    result = run(record)
    assert result.validation_status == "FLAGGED" and result.label is None
    assert [(e["rule"], e["field"]) for e in result.errors] == [("OUTSIDE_SITE", "coordinates")]
    assert result.message.startswith("P-95 was flagged")


def test_merging_the_answer_and_resubmitting_is_accepted(run, control_point):
    first = run(control_point)
    second = run({**first.record, "elevation": 912.4})
    assert second.validation_status == "ACCEPTED"


def test_validate_never_writes_to_the_database(run, temp_db, control_point):
    run({**control_point, "elevation": 912.4})
    assert db.get_point("P-90", db_path=temp_db) is None


def test_database_outage_is_failed_never_a_pass(tmp_path, test_now, control_point):
    missing_db = str(tmp_path / "nope.db")
    result = validate({**control_point, "elevation": 912.4}, db_path=missing_db, now=test_now)
    assert result.label is Label.FAILED
    assert result.validation_status == "ERROR"
    assert result.errors[0]["rule"] == "DATABASE_UNAVAILABLE"


@pytest.mark.parametrize("junk", [None, "P-90", 42, []])
def test_junk_input_is_a_polite_needs_info_not_a_crash(run, junk):
    result = run(junk)
    assert result.validation_status == "NEEDS_INFO" and result.missing_fields
