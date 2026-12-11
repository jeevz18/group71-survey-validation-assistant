"""Dialogue tests: dialogue manager using the real backend API and a temporary database."""

import os
from datetime import datetime

os.environ["LLM_PROVIDER"] = "fake"

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.data import db, seed
from src.dialogue import extractor, state
from src.dialogue.manager import handle_message

NOW = datetime(2026, 12, 5, 12, 0, 0)


class FastApiTestClientAdapter:
    def __init__(self, client: TestClient):
        self.client = client

    def submit(self, record):
        return self.client.post("/submit", json={"record": record}).json()

    def simulate(self, record):
        return self.client.post("/simulate", json={"record": record}).json()

    def search(self, text):
        return self.client.get("/search", params={"text": text}).json()

    def point_log(self, point_id):
        return self.client.get(f"/points/{point_id}/log").json()

    def request_review(self, record):
        return self.client.post("/request-review", json={"record": record}).json()

    def review(self, action, point_id, note=None):
        return self.client.post(f"/{action}", json={"point_id": point_id, "note": note}).json()


@pytest.fixture
def dialogue_api(tmp_path, monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "fake")
    monkeypatch.delenv("SURVEY_FORCE_DB_FAILURE", raising=False)
    state._sessions.clear()
    db_path = str(tmp_path / "dialogue.db")
    seed.build_database(db_path, include_flagged_examples=True, write_fixtures=False)
    with TestClient(create_app(db_path=db_path)) as client:
        yield FastApiTestClientAdapter(client), db_path


def say(api, session_id, text):
    return handle_message(session_id, text, now=NOW, api=api)


def test_offline_extractor_parses_utm_fields():
    extracted = extractor.extract(
        "Submit topo P-905 for PRJ-02, UTM zone 43, easting 368450.25, "
        "northing 2056120.8, elevation 578.3, 10:30 today, surveyor S-02.",
        NOW,
        use_llm=False,
    )
    assert extracted["fields"] == {
        "project_id": "PRJ-02",
        "point_type": "topo",
        "coord_system": "UTM",
        "easting": "368450.25",
        "northing": "2056120.8",
        "elevation": "578.3",
        "surveyor": "S-02",
        "utm_zone": 43,
        "observed_at": "2026-12-05T10:30:00",
        "point_id": "P-905",
    }


def test_uc1_valid_record_saved_in_one_turn(dialogue_api):
    api, db_path = dialogue_api
    result = say(
        api,
        "a",
        "Submit topo point P-91 for PRJ-01, WGS84, lat 13.045, lon 77.596, "
        "elevation 905.2, 9:15 today, surveyor S-03.",
    )
    assert set(result) == {"reply", "status_label", "record"}
    assert result["status_label"] == "SUCCESS"
    assert db.get_point("P-91", db_path=db_path)["status"] == "ACCEPTED"


def test_uc2_missing_elevation_then_saved(dialogue_api):
    api, db_path = dialogue_api
    result = say(
        api,
        "a",
        "Submit control point P-90 for PRJ-01, WGS84, lat 13.045, lon 77.596, "
        "10:32 today, surveyor S-03, instrument GNSS-R1.",
    )
    assert result["status_label"] == "NEEDS INFO"
    assert "elevation" in result["reply"]
    assert db.get_point("P-90", db_path=db_path) is None

    result = say(api, "a", "912.4 m.")
    assert result["status_label"] == "SUCCESS"
    assert db.get_point("P-90", db_path=db_path)["elevation"] == 912.4


def test_uc3_flagged_then_corrected(dialogue_api):
    api, db_path = dialogue_api
    result = say(
        api,
        "a",
        "Boundary point P-95 for PRJ-01, WGS84, lat 13.20, lon 77.596, "
        "9:15 today, surveyor S-03, instrument GNSS-R1.",
    )
    assert result["status_label"] == "FLAGGED"
    assert "saved" not in result["reply"].lower()
    assert db.get_point("P-95", db_path=db_path) is None

    result = say(api, "a", "Sorry, latitude is 13.045.")
    assert result["status_label"] == "SUCCESS"
    assert db.get_point("P-95", db_path=db_path)["status"] == "ACCEPTED"


def test_uc5_flagged_record_requires_confirmation(dialogue_api):
    api, db_path = dialogue_api
    say(
        api,
        "a",
        "Topo point P-96 for PRJ-01, WGS84, lat 13.045, lon 77.596, "
        "elevation 12000, 9:15 today, surveyor S-03.",
    )
    confirmation = say(api, "a", "The reading is correct, send it to the reviewer.")
    assert confirmation["status_label"] == "INFO"
    assert "Reply yes or no" in confirmation["reply"]
    assert db.get_point("P-96", db_path=db_path) is None

    result = say(api, "a", "Yes, send it.")
    assert result["status_label"] == "PENDING APPROVAL"
    assert db.get_point("P-96", db_path=db_path)["status"] == "PENDING_APPROVAL"


def test_save_failure_is_never_reported_as_success(dialogue_api, monkeypatch):
    api, db_path = dialogue_api
    monkeypatch.setattr(db, "save_point", lambda *args, **kwargs: False)
    result = say(
        api,
        "a",
        "Submit topo point P-91 for PRJ-01, WGS84, lat 13.045, lon 77.596, "
        "elevation 905.2, 9:15 today, surveyor S-03.",
    )
    assert result["status_label"] == "FAILED"
    assert "SUCCESS" not in result["reply"]
    assert db.get_point("P-91", db_path=db_path) is None


def test_out_of_scope_is_polite(dialogue_api):
    api, _ = dialogue_api
    result = say(api, "a", "What's the weather?")
    assert result["status_label"] == "INFO"
    assert "survey" in result["reply"]


def test_sessions_are_separate(dialogue_api):
    api, db_path = dialogue_api
    say(
        api,
        "a",
        "Submit control point P-90 for PRJ-01, WGS84, lat 13.045, lon 77.596, "
        "10:32 today, surveyor S-03, instrument GNSS-R1.",
    )
    result = say(api, "b", "912.4 m.")
    assert result["status_label"] != "SUCCESS"
    assert db.get_point("P-90", db_path=db_path) is None


def test_database_outage_is_reported_as_failed(dialogue_api, monkeypatch):
    api, db_path = dialogue_api
    monkeypatch.setenv("SURVEY_FORCE_DB_FAILURE", "1")
    result = say(
        api,
        "a",
        "Submit topo point P-91 for PRJ-01, WGS84, lat 13.045, lon 77.596, "
        "elevation 905.2, 9:15 today, surveyor S-03.",
    )
    assert result["status_label"] == "FAILED"
    assert "database is unavailable" in result["reply"].lower()
    assert "SUCCESS" not in result["reply"]
    monkeypatch.delenv("SURVEY_FORCE_DB_FAILURE")
    assert db.get_point("P-91", db_path=db_path) is None


def test_lookup_during_outage_is_failed_not_not_found(dialogue_api, monkeypatch):
    api, _ = dialogue_api
    monkeypatch.setenv("SURVEY_FORCE_DB_FAILURE", "1")
    for text in ("Show me P71.", "Why was P-81 flagged?"):
        result = say(api, "a", text)
        assert result["status_label"] == "FAILED"
        assert "could not find" not in result["reply"]

CHECK_ONLY_P91 = (
    "Just check topo point P-91 for PRJ-01, WGS84, lat 13.045, lon 77.596, "
    "elevation 905.2, 9:15 today, surveyor S-03. Do not save it."
)


def test_check_only_request_is_simulated_and_nothing_is_saved(dialogue_api):
    api, db_path = dialogue_api
    result = say(api, "a", CHECK_ONLY_P91)
    assert result["status_label"] == "SIMULATED"
    assert "Nothing was saved" in result["reply"]
    assert db.get_point("P-91", db_path=db_path) is None


def test_a_checked_record_can_then_be_saved_without_repeating_it(dialogue_api):
    api, db_path = dialogue_api
    say(api, "a", CHECK_ONLY_P91)
    result = say(api, "a", "Save it.")
    assert result["status_label"] == "SUCCESS"
    assert db.get_point("P-91", db_path=db_path)["elevation"] == 905.2


def test_check_only_still_asks_for_a_missing_field_and_saves_nothing(dialogue_api):
    api, db_path = dialogue_api
    result = say(
        api,
        "a",
        "Dry run for control point P-90, PRJ-01, WGS84, lat 13.045, lon 77.596, "
        "10:32 today, surveyor S-03, instrument GNSS-R1.",
    )
    assert result["status_label"] == "NEEDS INFO" and "elevation" in result["reply"]
    assert db.get_point("P-90", db_path=db_path) is None


def test_check_only_is_recognised_by_the_offline_extractor():
    assert extractor.extract(CHECK_ONLY_P91, NOW, use_llm=False)["intent"] == "check_only"
    plain = "Submit topo point P-91 for PRJ-01, WGS84, lat 13.045, lon 77.596, elevation 905.2."
    assert extractor.extract(plain, NOW, use_llm=False)["intent"] == "record"
