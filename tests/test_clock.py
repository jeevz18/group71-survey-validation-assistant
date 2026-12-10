"""
Tests - one configured time zone instead of the machine's own clock.

Run:  python -m pytest -v tests/test_clock.py
"""

import os
import time
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from src import clock
from src.data import seed
from src.rules import validator

pytestmark = pytest.mark.skipif(not hasattr(time, "tzset"), reason="needs time.tzset (Unix)")


@pytest.fixture()
def machine_on_utc():
    """Pretend the machine running the app is set to UTC, as a Linux server often is."""
    old = os.environ.get("TZ")
    os.environ["TZ"] = "UTC"
    time.tzset()
    yield
    if old is None:
        os.environ.pop("TZ", None)
    else:
        os.environ["TZ"] = old
    time.tzset()


@pytest.fixture()
def temp_db(tmp_path):
    path = str(tmp_path / "clock.db")
    seed.build_database(path, include_flagged_examples=False, write_fixtures=False)
    return path


def _record(observed_at):
    return {"point_id": "N-90", "project_id": "PRJ-01", "point_type": "topo", "coord_system": "WGS84",
            "lat": 13.045, "lon": 77.596, "elevation": 905.2, "observed_at": observed_at, "surveyor": "S-03"}


def test_now_is_india_time_even_when_the_machine_is_on_utc(machine_on_utc):
    india = datetime.now(ZoneInfo("Asia/Kolkata")).replace(tzinfo=None)
    assert abs((clock.now() - india).total_seconds()) < 5
    assert abs((datetime.now() - india).total_seconds()) > 5 * 3600  # the machine clock is 5.5 h behind


def test_a_timestamp_with_an_offset_is_read_in_the_survey_time_zone(temp_db, machine_on_utc):
    now = datetime(2026, 12, 5, 5, 0)  # 05:00 India time
    result = validator.validate_record(_record("2026-12-05T04:32:00+00:00"), db_path=temp_db, now=now)
    assert [e["rule"] for e in result["errors"]] == ["FUTURE_TIMESTAMP"]  # 04:32 UTC is 10:02 India time


def test_the_future_check_uses_the_survey_clock_not_the_machine_clock(temp_db, monkeypatch):
    monkeypatch.setattr(clock, "now", lambda: datetime(2026, 12, 5, 12, 0))
    earlier = validator.validate_record(_record("2026-12-05T11:00:00"), db_path=temp_db)
    later = validator.validate_record(_record("2026-12-05T13:00:00"), db_path=temp_db)
    assert earlier["status"] == "ACCEPTED"
    assert [e["rule"] for e in later["errors"]] == ["FUTURE_TIMESTAMP"]
