"""
Module 3 tests - request_review action.

Run: python -m pytest -v tests/m3/test_m3_request_review.py
"""

import pytest

from src.data import db
from src.tools.labels import Label
from src.tools.request_review import request_review
from src.tools.submit import submit


@pytest.fixture()
def run(temp_db, test_now):
    """request_review() pointed at the temp database and the fixed clock."""
    return lambda record: request_review(record, db_path=temp_db, now=test_now)


def test_flagged_record_goes_to_pending_approval(run, temp_db, flagged_record):
    result = run(flagged_record)
    assert result.label is Label.PENDING_APPROVAL and result.validation_status == "FLAGGED"
    assert "reviewer" in result.message
    assert db.get_point("P-96", db_path=temp_db)["status"] == "PENDING_APPROVAL"


def test_the_reason_is_logged_for_the_reviewer(run, temp_db, flagged_record):
    run(flagged_record)
    rules = [row["rule"] for row in db.get_validation_log("P-96", db_path=temp_db)]
    assert "ELEVATION_RANGE" in rules


def test_accepted_record_is_not_sent_and_told_to_submit(run, temp_db, valid_record):
    result = run(valid_record)
    assert result.label is None and "Submit it instead" in result.message
    assert db.get_point("P-90", db_path=temp_db) is None


def test_needs_info_is_not_sent(run, temp_db, control_point):
    result = run(control_point)
    assert result.label is None and result.missing_fields == ["elevation"]
    assert db.get_point("P-90", db_path=temp_db) is None


def test_failed_write_is_failed_never_pending(run, monkeypatch, flagged_record):
    monkeypatch.setattr(db, "save_point", lambda *args, **kwargs: False)
    result = run(flagged_record)
    assert result.label is Label.FAILED and "Nothing was saved" in result.message


def test_resending_the_same_point_is_failed_not_a_second_pending(run, flagged_record):
    assert run(flagged_record).label is Label.PENDING_APPROVAL
    again = run(flagged_record)  # now a DUPLICATE_ID
    assert again.label is Label.FAILED

def test_a_duplicate_says_why_using_the_rule_engines_own_words(run, flagged_record):
    run(flagged_record)
    again = run(flagged_record)
    assert "already been recorded (PENDING_APPROVAL)" in again.message
    assert "Nothing was saved" in again.message and "could not be sent" not in again.message


def test_a_duplicate_never_attempts_a_write(run, monkeypatch, flagged_record):
    run(flagged_record)

    def must_not_be_called(*args, **kwargs):
        raise AssertionError("save_point was called for a duplicate")

    monkeypatch.setattr(db, "save_point", must_not_be_called)
    assert run(flagged_record).label is Label.FAILED


def test_a_good_point_that_already_exists_is_told_it_is_a_duplicate(run, temp_db, test_now, valid_record):
    submit(valid_record, db_path=temp_db, now=test_now)  # P-50 is now saved as ACCEPTED
    result = run(valid_record)
    assert result.label is Label.FAILED and "already been recorded (ACCEPTED)" in result.message    


def test_database_outage_is_failed(tmp_path, test_now, flagged_record):
    result = request_review(flagged_record, db_path=str(tmp_path / "nope.db"), now=test_now)
    assert result.label is Label.FAILED and result.validation_status == "ERROR"
