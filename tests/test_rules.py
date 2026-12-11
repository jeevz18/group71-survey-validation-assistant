"""
Rule engine tests - rule engine and database helpers.

Run: pytest -v tests/test_rules.py

Each test builds its own temporary database, so tests never touch
data/survey.db and always give the same result.
"""

import json
from datetime import datetime
from pathlib import Path

import pytest

from src.data import db, seed
from src.rules.validator import validate_record, explain

FIXTURES = Path(__file__).parent / "fixtures" / "test_cases.json"


@pytest.fixture()
def temp_db(tmp_path):
    """Fresh synthetic database with clean points only."""
    path = str(tmp_path / "test_survey.db")
    seed.build_database(path, include_flagged_examples=False, write_fixtures=False)
    return path


def _load_cases():
    data = json.loads(FIXTURES.read_text(encoding="utf-8"))
    return datetime.fromisoformat(data["test_now"]), data["cases"]


TEST_NOW, CASES = _load_cases()


# ---------------------------------------------------------------------
# Planted test cases (the same ones the chat interface uses)
# ---------------------------------------------------------------------
@pytest.mark.parametrize("case", CASES, ids=[c["case_id"] for c in CASES])
def test_planted_case(case, temp_db):
    result = validate_record(case["record"], db_path=temp_db, now=TEST_NOW)
    assert result["status"] == case["expected_status"], explain(result)
    found_rules = {e["rule"] for e in result["errors"]}
    assert found_rules == set(case["expected_rules"]), explain(result)


# ---------------------------------------------------------------------
# Extra behaviour checks
# ---------------------------------------------------------------------
def test_missing_fields_are_listed(temp_db):
    record = {"point_id": "N-50", "project_id": "PRJ-01", "point_type": "control",
              "coord_system": "WGS84", "lat": 13.04, "lon": 77.59,
              "observed_at": "2026-12-01T10:00:00"}       # no surveyor, elevation, instrument
    result = validate_record(record, db_path=temp_db, now=TEST_NOW)
    assert result["status"] == "NEEDS_INFO"
    assert set(result["missing_fields"]) == {"surveyor", "elevation", "instrument"}


def test_several_problems_are_all_reported(temp_db):
    record = {"point_id": "N-51", "project_id": "PRJ-01", "point_type": "topo",
              "coord_system": "WGS84", "lat": 95, "lon": 77.59, "elevation": 20_000,
              "observed_at": "2026-12-01T10:00:00", "surveyor": "S-01"}
    result = validate_record(record, db_path=temp_db, now=TEST_NOW)
    rules = {e["rule"] for e in result["errors"]}
    assert result["status"] == "FLAGGED"
    assert {"INVALID_COORDINATES", "ELEVATION_RANGE"} <= rules


def test_text_numbers_are_accepted(temp_db):
    """Values typed in chat often arrive as text, e.g. '13.0452'."""
    record = {"point_id": "N-52", "project_id": "PRJ-01", "point_type": "topo",
              "coord_system": "WGS84", "lat": "13.0452", "lon": "77.5964",
              "elevation": "912.4", "observed_at": "2026-12-01T10:00:00", "surveyor": "S-01"}
    assert validate_record(record, db_path=temp_db, now=TEST_NOW)["status"] == "ACCEPTED"


def test_non_numeric_coordinate_is_flagged(temp_db):
    record = {"point_id": "N-53", "project_id": "PRJ-01", "point_type": "topo",
              "coord_system": "WGS84", "lat": "north", "lon": 77.59, "elevation": 900,
              "observed_at": "2026-12-01T10:00:00", "surveyor": "S-01"}
    result = validate_record(record, db_path=temp_db, now=TEST_NOW)
    assert result["status"] == "FLAGGED"
    assert result["errors"][0]["rule"] == "INVALID_COORDINATES"


def test_utm_zone_must_match_project(temp_db):
    record = dict(CASES[1]["record"], point_id="N-UTM-WRONG-ZONE", utm_zone=44)
    result = validate_record(record, db_path=temp_db, now=TEST_NOW)
    assert result["status"] == "FLAGGED"
    assert [(error["rule"], error["field"]) for error in result["errors"]] == [
        ("COORD_SYSTEM_MISMATCH", "utm_zone")
    ]


def test_empty_record_does_not_crash(temp_db):
    result = validate_record({}, db_path=temp_db, now=TEST_NOW)
    assert result["status"] == "NEEDS_INFO"
    assert "point_id" in result["missing_fields"]


# ---------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------
def test_save_and_get_point(temp_db):
    record = CASES[0]["record"]            # valid N-01
    result = validate_record(record, db_path=temp_db, now=TEST_NOW)
    assert db.save_point(record, result["status"], result["errors"], db_path=temp_db) is True
    saved = db.get_point("N-01", db_path=temp_db)
    assert saved["status"] == "ACCEPTED"


def test_duplicate_save_returns_false(temp_db):
    record = db.get_point("P-17", db_path=temp_db)
    assert db.save_point(record, "ACCEPTED", db_path=temp_db) is False


def test_find_points_exact_and_typo(temp_db):
    assert [p["point_id"] for p in db.find_points("P17", db_path=temp_db)] == ["P-17"]
    # 'P-77' does not exist; nothing should be returned rather than a wrong guess
    assert db.find_points("P-77", db_path=temp_db) == []


def test_find_points_partial(temp_db):
    ids = [p["point_id"] for p in db.find_points("P-1", limit=20, db_path=temp_db)]
    assert "P-17" in ids and "P-10" in ids


def test_list_points_by_status(tmp_path):
    path = str(tmp_path / "with_flagged.db")
    seed.build_database(path, include_flagged_examples=True, write_fixtures=False)
    flagged = [p["point_id"] for p in db.list_points(status="FLAGGED", db_path=path)]
    assert flagged == ["P-81", "P-82"]
    assert db.list_points(status="NEEDS_INFO", db_path=path)[0]["point_id"] == "P-83"
    reasons = db.get_validation_log("P-81", db_path=path)
    assert reasons[0]["rule"] == "OUTSIDE_SITE"


# ---------------------------------------------------------------------
# Robustness: the chatbot must never crash or report false success
# ---------------------------------------------------------------------
def test_timestamp_with_timezone_is_accepted(temp_db):
    """LLMs often add a timezone, e.g. +05:30 or Z."""
    record = dict(CASES[0]["record"], observed_at="2026-12-04T10:32:00+05:30")
    assert validate_record(record, db_path=temp_db, now=TEST_NOW)["status"] == "ACCEPTED"


def test_spelling_variants_are_normalised(temp_db):
    record = dict(CASES[0]["record"], point_id=" n-01 ", project_id="prj-01",
                  point_type="Control", coord_system="wgs 84")
    result = validate_record(record, db_path=temp_db, now=TEST_NOW)
    assert result["status"] == "ACCEPTED", explain(result)
    assert result["record"]["point_id"] == "N-01"


def test_missing_database_is_reported_not_crashed(tmp_path):
    missing = str(tmp_path / "no_such.db")
    record = CASES[0]["record"]
    result = validate_record(record, db_path=missing, now=TEST_NOW)
    assert result["status"] == "ERROR"
    assert result["errors"][0]["rule"] == "DATABASE_UNAVAILABLE"
    assert db.save_point(record, "ACCEPTED", db_path=missing) is False
    assert not Path(missing).exists()          # no empty database was created
    with pytest.raises(db.DatabaseUnavailable):
        db.find_points("P-17", db_path=missing)
    # Not a dict at all: treated as an empty record (asks for fields), no crash
    assert validate_record(None, db_path=missing)["status"] == "NEEDS_INFO"


def test_simulated_outage_switch(temp_db, monkeypatch):
    """SURVEY_FORCE_DB_FAILURE=1 is used by the team's failure-recovery test."""
    monkeypatch.setenv("SURVEY_FORCE_DB_FAILURE", "1")
    record = CASES[0]["record"]
    assert validate_record(record, db_path=temp_db, now=TEST_NOW)["status"] == "ERROR"
    assert db.save_point(record, "ACCEPTED", db_path=temp_db) is False


def test_flagged_point_can_be_corrected_and_resubmitted(tmp_path):
    path = str(tmp_path / "with_flagged.db")
    seed.build_database(path, include_flagged_examples=True, write_fixtures=False)
    # P-81 was saved as FLAGGED (outside the site). Resubmit it with correct coordinates.
    corrected = dict(CASES[0]["record"], point_id="P-81")
    result = validate_record(corrected, db_path=path, now=TEST_NOW)
    assert result["status"] == "ACCEPTED", explain(result)
    assert db.save_point(corrected, result["status"], db_path=path) is True
    assert db.get_point("P-81", db_path=path)["status"] == "ACCEPTED"
    # Now it is accepted, so a third submission is a real duplicate.
    again = validate_record(corrected, db_path=path, now=TEST_NOW)
    assert {e["rule"] for e in again["errors"]} == {"DUPLICATE_ID"}


def test_update_status_for_approval_workflow(temp_db):
    record = dict(CASES[0]["record"])
    assert db.save_point(record, "PENDING_APPROVAL", db_path=temp_db) is True
    assert db.update_status("N-01", "ACCEPTED", note="approved by reviewer", db_path=temp_db)
    assert db.get_point("N-01", db_path=temp_db)["status"] == "ACCEPTED"
    assert db.get_validation_log("N-01", db_path=temp_db)[-1]["rule"] == "STATUS_CHANGE"
    assert db.update_status("NOPE", "ACCEPTED", db_path=temp_db) is False
    assert db.update_status("N-01", "DELETED", db_path=temp_db) is False
    assert db.save_point(dict(record, point_id="N-77"), "NOT_A_STATUS", db_path=temp_db) is False
