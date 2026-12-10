"""
Backend tests – reviewer actions.

Run:   python -m pytest -v tests/backend/test_backend_review.py
"""

import sqlite3

import pytest

from src.data import db
from src.tools.labels import Label
from src.tools.review import approve, hold, reject
from src.tools.submit import submit


class OtherWriterFirst:
    """A connection that lets another writer decide P-96 just before the status
    UPDATE runs."""

    def __init__(self, conn, db_path):
        self._conn, self._path = conn, db_path

    def execute(self, sql, params=()):
        if sql.lstrip().startswith("UPDATE survey_points SET status"):
            with sqlite3.connect(self._path) as other:
                other.execute("UPDATE survey_points SET status = 'ACCEPTED' WHERE point_id = 'P-96'")
        return self._conn.execute(sql, params)

    def __enter__(self):
        self._conn.__enter__()
        return self

    def __exit__(self, *exc):
        return self._conn.__exit__(*exc)

    def __getattr__(self, name):
        return getattr(self._conn, name)
    
@pytest.fixture()
def status_of(temp_db):
    return lambda point_id: db.get_point(point_id, db_path=temp_db)["status"]


def test_approve_moves_pending_to_accepted(pending_point, temp_db, status_of):
    result = approve(pending_point, db_path=temp_db)
    assert result.label is Label.SUCCESS and result.point_id == "P-96"
    assert result.message == "P-96 status changed to ACCEPTED."
    assert status_of("P-96") == "ACCEPTED"


def test_the_decision_and_note_are_in_the_audit_log(pending_point, temp_db):
    approve(pending_point, note="reading confirmed on site", db_path=temp_db)
    log = db.get_validation_log("P-96", db_path=temp_db)
    changes = [row for row in log if row["rule"] == "STATUS_CHANGE"]
    assert len(changes) == 1 and "reading confirmed on site" in changes[0]["message"]


def test_point_id_is_cleaned_up(pending_point, temp_db, status_of):
    assert approve(" p-96 ", db_path=temp_db).label is Label.SUCCESS
    assert status_of("P-96") == "ACCEPTED"


def test_unknown_point_fails(temp_db):
    result = approve("P-404", db_path=temp_db)
    assert result.label is Label.FAILED and "not found" in result.message


def test_point_not_waiting_for_review_is_left_alone(temp_db, status_of):
    existing = db.list_points(status="ACCEPTED", db_path=temp_db)[0]["point_id"]
    result = approve(existing, db_path=temp_db)
    assert result.label is Label.FAILED and "not waiting for review" in result.message
    assert status_of(existing) == "ACCEPTED"


def test_a_second_decision_on_the_same_point_fails(pending_point, temp_db):
    assert approve(pending_point, db_path=temp_db).label is Label.SUCCESS
    assert approve(pending_point, db_path=temp_db).label is Label.FAILED


def test_a_reviewer_who_loses_a_simultaneous_decision_gets_failed(pending_point, temp_db, status_of, monkeypatch):
    stale = db.get_point(pending_point, db_path=temp_db)          # reviewer B read this while it was pending
    assert approve(pending_point, db_path=temp_db).label is Label.SUCCESS  # reviewer A decided first
    reads, real_get_point = iter([stale]), db.get_point
    with monkeypatch.context() as stale_read:  # B's first read is stale; later reads see the truth
        stale_read.setattr(db, "get_point", lambda *a, **kw: next(reads, None) or real_get_point(*a, **kw))
        result = reject(pending_point, db_path=temp_db)
        assert result.label is Label.FAILED and "not waiting for review" in result.message
        assert status_of("P-96") == "ACCEPTED"                        # A's decision stands
        changes = [row for row in db.get_validation_log("P-96", db_path=temp_db) if row["rule"] == "STATUS_CHANGE"]
        assert len(changes) == 1                                      # B left no audit entry


def test_update_status_only_applies_to_the_expected_statuses(pending_point, temp_db, status_of):
    assert db.update_status("P-96", "REJECTED", expected_statuses=["ACCEPTED"], db_path=temp_db) is False
    assert status_of("P-96") == "PENDING_APPROVAL"
    assert db.update_status("P-96", "REJECTED", expected_statuses=["PENDING_APPROVAL"], db_path=temp_db) is True
    assert status_of("P-96") == "REJECTED"


def test_a_write_that_loses_the_race_inside_update_status_changes_nothing(pending_point, temp_db, status_of, monkeypatch):
    real_get_connection = db.get_connection
    monkeypatch.setattr(db, "get_connection",
                        lambda path=None, create=False: OtherWriterFirst(real_get_connection(path, create=create), temp_db))
    assert db.update_status("P-96", "REJECTED", expected_statuses=["PENDING_APPROVAL"], db_path=temp_db) is False
    assert status_of("P-96") == "ACCEPTED"                            # the other writer's decision stands
    changes = [row for row in db.get_validation_log("P-96", db_path=temp_db) if row["rule"] == "STATUS_CHANGE"]
    assert changes == []                                              # the loser left no audit entry
    
def test_failed_update_is_failed_never_success(pending_point, temp_db, status_of, monkeypatch):
    monkeypatch.setattr(db, "update_status", lambda *args, **kwargs: False)
    result = approve(pending_point, db_path=temp_db)
    assert result.label is Label.FAILED and "could not be updated" in result.message
    assert status_of("P-96") == "PENDING_APPROVAL"


def test_database_outage_is_failed(tmp_path):
    result = approve("P-96", db_path=str(tmp_path / "nope.db"))
    assert result.label is Label.FAILED and "unavailable" in result.message


def test_hold_parks_the_point_as_on_hold(pending_point, temp_db, status_of):
    result = hold(pending_point, note="waiting for the site engineer", db_path=temp_db)
    assert result.label is Label.SUCCESS
    assert result.message == "P-96 status changed to ON_HOLD."
    assert status_of("P-96") == "ON_HOLD"


def test_a_held_point_can_still_be_decided_later(pending_point, temp_db, status_of):
    hold(pending_point, db_path=temp_db)
    assert approve(pending_point, db_path=temp_db).label is Label.SUCCESS
    assert status_of("P-96") == "ACCEPTED"


def test_holding_a_point_that_is_not_pending_fails(temp_db):
    existing = db.list_points(status="ACCEPTED", db_path=temp_db)[0]["point_id"]
    assert hold(existing, db_path=temp_db).label is Label.FAILED


def test_uc5_reject_with_a_reason(pending_point, temp_db, status_of):
    result = reject(pending_point, note="elevation typo", db_path=temp_db)
    assert result.label is Label.SUCCESS
    assert result.message == "P-96 status changed to REJECTED."
    assert status_of("P-96") == "REJECTED"
    log = db.get_validation_log("P-96", db_path=temp_db)
    assert any("elevation typo" in row["message"] for row in log)


def test_a_rejected_point_is_final_for_reviewers(pending_point, temp_db, status_of):
    reject(pending_point, db_path=temp_db)
    assert approve(pending_point, db_path=temp_db).label is Label.FAILED
    assert status_of("P-96") == "REJECTED"


def test_a_corrected_record_can_be_submitted_after_a_rejection(
        pending_point, flagged_record, temp_db, test_now, status_of):
    reject(pending_point, note="elevation typo", db_path=temp_db)
    fixed = submit({**flagged_record, "elevation": 905.2}, db_path=temp_db, now=test_now)
    assert fixed.label is Label.SUCCESS
    assert status_of("P-96") == "ACCEPTED"

# --- Approving re-reads the stored point: bad data must never become ACCEPTED. ---

@pytest.fixture()
def store_pending(temp_db, flagged_record):
    """Put a point straight into PENDING_APPROVAL, as if it predates the request_review check."""
    def _store(**changes):
        record = {**flagged_record, **changes}
        assert db.save_point(record, "PENDING_APPROVAL", errors=[], db_path=temp_db)
        return record["point_id"]
    return _store


def test_approve_refuses_a_stored_point_with_missing_data(store_pending, temp_db, status_of):
    point_id = store_pending(project_id=None)
    result = approve(point_id, db_path=temp_db)
    assert result.label is Label.FAILED and "project_id" in result.message
    assert "Nothing was changed" in result.message and status_of(point_id) == "PENDING_APPROVAL"


@pytest.mark.parametrize("field", ["lat", "elevation"])
def test_approve_refuses_a_stored_point_with_an_unreadable_value(store_pending, temp_db, status_of, field):
    point_id = store_pending(**{field: "abc"})
    result = approve(point_id, db_path=temp_db)
    assert result.label is Label.FAILED and status_of(point_id) == "PENDING_APPROVAL"


def test_a_reviewer_can_still_reject_or_hold_bad_data(store_pending, temp_db, status_of):
    point_id = store_pending(project_id=None)
    assert hold(point_id, db_path=temp_db).label is Label.SUCCESS
    assert reject(point_id, db_path=temp_db).label is Label.SUCCESS
    assert status_of(point_id) == "REJECTED"

@pytest.mark.parametrize("field, value", [
    ("project_id", "PRJ-99"),
    ("point_type", "pillar"),
    ("coord_system", "NAD83"),
])
def test_approve_refuses_a_stored_point_that_points_at_something_unknown(store_pending, temp_db, status_of, field, value):
    point_id = store_pending(**{field: value})
    result = approve(point_id, db_path=temp_db)
    assert result.label is Label.FAILED and "Nothing was changed" in result.message
    assert status_of(point_id) == "PENDING_APPROVAL"


# --- An approval with no reason still says which flags it accepted. ---

def _status_changes(temp_db):
    log = db.get_validation_log("P-96", db_path=temp_db)
    return [row["message"] for row in log if row["rule"] == "STATUS_CHANGE"]


@pytest.mark.parametrize("note", [None, "", "   "])
def test_approving_without_a_note_records_the_flags_it_accepted(pending_point, temp_db, note):
    approve(pending_point, note=note, db_path=temp_db)
    (message,) = _status_changes(temp_db)
    assert "no reason given" in message and "ELEVATION_RANGE" in message


def test_a_reviewers_own_reason_is_kept_as_written(pending_point, temp_db):
    approve(pending_point, note="reading confirmed on site", db_path=temp_db)
    (message,) = _status_changes(temp_db)
    assert message.endswith("reading confirmed on site") and "no reason given" not in message


def test_hold_and_reject_without_a_note_are_left_alone(pending_point, temp_db):
    hold(pending_point, db_path=temp_db)
    assert _status_changes(temp_db) == ["Status changed from PENDING_APPROVAL to ON_HOLD"]


def test_a_log_read_failure_does_not_stop_the_approval(pending_point, temp_db, status_of, monkeypatch):
    def outage(*args, **kwargs):
        raise db.DatabaseUnavailable()
    monkeypatch.setattr(db, "get_validation_log", outage)
    result = approve(pending_point, db_path=temp_db)
    assert result.label is Label.SUCCESS and status_of("P-96") == "ACCEPTED"   

