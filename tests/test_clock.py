"""
Tests - one configured time zone instead of the machine's own clock.

Run:  python -m pytest -v tests/test_clock.py

These tests run on Windows, macOS and Linux. Instead of changing the
machine's time zone (time.tzset, Unix only), they change the survey time
zone (clock.TIMEZONE) to one that differs from the machine's, and check
that the code follows the survey time zone. Fixed UTC offsets are used, so
no time-zone database is needed.
"""

from datetime import datetime, timedelta, timezone

import pytest

from src import clock
from src.data import seed
from src.rules import validator

IST = timezone(timedelta(hours=5, minutes=30), "IST")
UTC = timezone.utc


@pytest.fixture()
def temp_db(tmp_path):
    path = str(tmp_path / "clock.db")
    seed.build_database(path, include_flagged_examples=False, write_fixtures=False)
    return path


def _record(observed_at):
    return {"point_id": "N-90", "project_id": "PRJ-01", "point_type": "topo", "coord_system": "WGS84",
            "lat": 13.045, "lon": 77.596, "elevation": 905.2, "observed_at": observed_at, "surveyor": "S-03"}


def _seconds_apart(a, b):
    return abs((a - b).total_seconds())


def test_default_survey_time_zone_is_india():
    assert clock.DEFAULT_TIMEZONE == "Asia/Kolkata"
    india_now = datetime.now(UTC).astimezone(IST).replace(tzinfo=None)
    if clock.TIMEZONE_NAME == clock.DEFAULT_TIMEZONE:   # SURVEY_TIMEZONE not overridden
        assert _seconds_apart(clock.now(), india_now) < 5


def test_now_follows_the_survey_time_zone_not_the_machine_clock(monkeypatch):
    # Pick a survey zone 12 hours away from the machine's own zone, so the two clocks must differ.
    machine_offset = datetime.now().astimezone().utcoffset()
    far_zone = timezone(machine_offset + timedelta(hours=12) if machine_offset <= timedelta(0)
                        else machine_offset - timedelta(hours=12))
    monkeypatch.setattr(clock, "TIMEZONE", far_zone)

    expected = datetime.now(UTC).astimezone(far_zone).replace(tzinfo=None)
    assert _seconds_apart(clock.now(), expected) < 5
    assert _seconds_apart(clock.now(), datetime.now()) > 11 * 3600   # not the machine clock


def test_a_timestamp_with_an_offset_is_read_in_the_survey_time_zone(temp_db, monkeypatch):
    monkeypatch.setattr(clock, "TIMEZONE", IST)
    now = datetime(2026, 12, 5, 5, 0)  # 05:00 India time
    result = validator.validate_record(_record("2026-12-05T04:32:00+00:00"), db_path=temp_db, now=now)
    assert [e["rule"] for e in result["errors"]] == ["FUTURE_TIMESTAMP"]  # 04:32 UTC is 10:02 India time


def test_the_same_timestamp_is_not_future_when_the_survey_zone_is_utc(temp_db, monkeypatch):
    monkeypatch.setattr(clock, "TIMEZONE", UTC)
    now = datetime(2026, 12, 5, 5, 0)  # 05:00 UTC
    result = validator.validate_record(_record("2026-12-05T04:32:00+00:00"), db_path=temp_db, now=now)
    assert result["status"] == "ACCEPTED"  # 04:32 UTC is before 05:00 UTC


def test_the_future_check_uses_the_survey_clock_not_the_machine_clock(temp_db, monkeypatch):
    monkeypatch.setattr(clock, "now", lambda: datetime(2026, 12, 5, 12, 0))
    earlier = validator.validate_record(_record("2026-12-05T11:00:00"), db_path=temp_db)
    later = validator.validate_record(_record("2026-12-05T13:00:00"), db_path=temp_db)
    assert earlier["status"] == "ACCEPTED"
    assert [e["rule"] for e in later["errors"]] == ["FUTURE_TIMESTAMP"]
