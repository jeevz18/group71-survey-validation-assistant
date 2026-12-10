"""
Backend tests – submit action.

Run: python -m pytest -v tests/backend/test_backend_submit.py
"""

import pytest

from src.data import db
from src.tools.labels import Label
from src.tools.submit import submit


@pytest.fixture()
def run(temp_db, test_now):
    """submit() pointed at the temp database and the fixed clock."""
    return lambda record: submit(record, db_path=temp_db, now=test_now)


def test_valid_record_is_saved_with_success(run, temp_db, valid_record):
    result = run(valid_record)
    assert result.label is Label.SUCCESS and result.validation_status == "ACCEPTED"
    assert "saved" in result.message
    assert db.get_point("P-90", db_path=temp_db)["status"] == "ACCEPTED"


def test_needs_info_saves_nothing_and_asks(run, temp_db, control_point):
    result = run(control_point)
    assert result.label is None and result.missing_fields == ["elevation"]
    assert db.get_point("P-90", db_path=temp_db) is None


def test_flagged_record_is_not_saved(run, temp_db, valid_record):
    result = run({**valid_record, "elevation": 12000})
    assert result.label is None and result.validation_status == "FLAGGED"
    assert db.get_point("P-90", db_path=temp_db) is None


def test_uc2_ask_then_merge_then_save(run, temp_db, control_point):
    first = run(control_point)
    second = run({**first.record, "elevation": 912.4})
    assert second.label is Label.SUCCESS
    assert db.get_point("P-90", db_path=temp_db) is not None


def test_resubmitting_a_saved_point_is_a_duplicate_not_a_second_success(run, valid_record):
    assert run(valid_record).label is Label.SUCCESS
    again = run(valid_record)
    assert again.label is None and again.errors[0]["rule"] == "DUPLICATE_ID"


def test_failed_write_is_failed_never_success(run, monkeypatch, valid_record):
    monkeypatch.setattr(db, "save_point", lambda *args, **kwargs: False)
    result = run(valid_record)
    assert result.label is Label.FAILED
    assert "could not be saved" in result.message and "Nothing was saved" in result.message


def test_database_outage_is_failed(tmp_path, test_now, valid_record):
    result = submit(valid_record, db_path=str(tmp_path / "nope.db"), now=test_now)
    assert result.label is Label.FAILED and result.validation_status == "ERROR"
