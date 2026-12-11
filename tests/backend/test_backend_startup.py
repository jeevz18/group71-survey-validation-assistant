"""
Backend tests – startup (seed the database if missing).

Run:  python -m pytest -v tests/backend/test_backend_startup.py
"""

from fastapi.testclient import TestClient

from src.api.main import build_app, ensure_database
from src.data import db, seed


def test_missing_database_is_seeded(tmp_path):
    path = tmp_path / "survey.db"
    assert ensure_database(str(path)) is True
    assert db.get_point("P-71", db_path=str(path)) is not None


def test_seeding_at_startup_leaves_m2s_fixture_files_alone(tmp_path, monkeypatch):
    seen = {}
    monkeypatch.setattr(seed, "build_database", lambda path, **kwargs: seen.update(kwargs))
    ensure_database(str(tmp_path / "survey.db"))
    assert seen == {"write_fixtures": False}


def test_existing_database_is_never_overwritten(temp_db):
    before = open(temp_db, "rb").read()
    assert ensure_database(temp_db) is False
    assert open(temp_db, "rb").read() == before


def test_forced_outage_with_no_database_does_not_crash_startup(tmp_path, monkeypatch):
    monkeypatch.setenv("SURVEY_FORCE_DB_FAILURE", "1")
    path = tmp_path / "survey.db"
    assert ensure_database(str(path)) is False and not path.exists()


def test_a_fresh_start_serves_requests(tmp_path):
    client = TestClient(build_app(db_path=str(tmp_path / "survey.db")))
    assert client.get("/points/P-71").json()["data"]["status"] == "ACCEPTED"
