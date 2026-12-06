"""Shared fixtures for Module 3 tests."""

from datetime import datetime

import pytest

from src.data import seed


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