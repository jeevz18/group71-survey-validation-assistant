"""Shared fixtures for Module 3 tests."""

from datetime import datetime

import pytest

from src.data import seed
from src.tools.request_review import request_review


@pytest.fixture()
def test_now():
    """Fixed 'current time' so results are repeatable."""
    return datetime.fromisoformat("2026-12-05T12:00:00")


@pytest.fixture()
def temp_db(tmp_path):
    """Fresh synthetic database with clean points only."""
    path = str(tmp_path / "test_survey.db")
    seed.build_database(path, include_flagged_examples=False, write_fixtures=False)
    return path


@pytest.fixture()
def control_point():
    """The handover's P-90 example, minus the elevation (UC2)."""
    return {
        "point_id": "P-90", "project_id": "PRJ-01", "point_type": "control",
        "coord_system": "WGS84", "lat": 13.045, "lon": 77.596,
        "observed_at": "2026-12-05T10:32:00", "surveyor": "S-03",
        "instrument": "GNSS-R1",
    }

@pytest.fixture()
def valid_record(control_point):
    """P-90 with its elevation: passes every rule (UC2, turn 2)."""
    return {**control_point, "elevation": 912.4}

@pytest.fixture()
def flagged_record(valid_record):
    """UC5: P-96 with an impossible elevation (ELEVATION_RANGE)."""
    return {**valid_record, "point_id": "P-96", "point_type": "topo", "elevation": 12000}


@pytest.fixture()
def pending_point(temp_db, test_now, flagged_record):
    """P-96 already sent to a reviewer: the starting point for reviewer actions."""
    request_review(flagged_record, db_path=temp_db, now=test_now)
    return "P-96"