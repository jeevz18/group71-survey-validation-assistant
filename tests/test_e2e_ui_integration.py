"""Chat-service integration tests against the real API and a temporary SQLite database."""

from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

from src.api.app import create_app
from src import clock
from src.data import db, seed
from src.ui import api_client as ui_api_client
from src.ui.service import ChatService

NOW = datetime(2026, 12, 5, 12, 0, 0)


class FastApiTestClientAdapter:
    """Expose the UI API-client interface while routing through FastAPI's real app."""

    base_url = "http://127.0.0.1:8000"

    def __init__(self, client: TestClient):
        self.client = client

    def health(self):
        return self.client.get("/health").json()

    def submit(self, record):
        return self.client.post("/submit", json={"record": record}).json()

    def search(self, text):
        return self.client.get("/search", params={"text": text}).json()

    def point_log(self, point_id):
        return self.client.get(f"/points/{point_id}/log").json()

    def request_review(self, record):
        return self.client.post("/request-review", json={"record": record}).json()

    def review(self, action, point_id, note=None):
        return self.client.post(f"/{action}", json={"point_id": point_id, "note": note}).json()


@pytest.fixture
def integrated_chat(tmp_path, monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "fake")
    monkeypatch.delenv("SURVEY_FORCE_DB_FAILURE", raising=False)
    db_path = str(tmp_path / "survey.db")
    seed.build_database(db_path, include_flagged_examples=True, write_fixtures=False)
    client = TestClient(create_app(db_path=db_path))
    api = FastApiTestClientAdapter(client)
    yield ChatService(api, now=lambda: NOW), api, db_path
    client.close()


@pytest.fixture
def streamlit_app(tmp_path, monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "fake")
    monkeypatch.setenv("SURVEY_API_URL", "http://127.0.0.1:8000")
    monkeypatch.delenv("SURVEY_FORCE_DB_FAILURE", raising=False)
    monkeypatch.setattr(clock, "now", lambda: NOW)  # "9:15 today" must not depend on the hour the tests run
    db_path = str(tmp_path / "streamlit_survey.db")
    seed.build_database(db_path, include_flagged_examples=True, write_fixtures=False)
    with TestClient(create_app(db_path=db_path)) as client:
        api = FastApiTestClientAdapter(client)
        monkeypatch.setattr(ui_api_client, "ApiClient", lambda _base_url: api)
        app_path = Path(__file__).parents[1] / "src" / "ui" / "app.py"
        app = AppTest.from_file(str(app_path)).run()
        yield app, db_path


def _send_from_ui(app, text):
    app.chat_input[0].set_value(text).run()
    assert not app.exception
    return "\n".join(element.value for element in app.markdown)


def test_chat_saves_complete_wgs84_record(integrated_chat):
    chat, api, db_path = integrated_chat

    reply = chat.send(
        "Submit topo point P-901 for PRJ-01, WGS84, lat 13.045, lon 77.596, "
        "elevation 905.2, 9:15 today, surveyor S-03."
    )

    assert reply.startswith("SUCCESS:")
    assert db.get_point("P-901", db_path=db_path)["status"] == "ACCEPTED"


def test_chat_saves_complete_utm_record(integrated_chat):
    chat, api, db_path = integrated_chat

    reply = chat.send(
        "Submit topo point P-902 for PRJ-02, UTM zone 43, easting 368450.25, "
        "northing 2056120.8, elevation 578.3, 10:30 today, surveyor S-02."
    )

    assert reply.startswith("SUCCESS:")
    saved = db.get_point("P-902", db_path=db_path)
    assert saved["status"] == "ACCEPTED"
    assert saved["utm_zone"] == 43


def test_chat_clarifies_missing_elevation_then_saves(integrated_chat):
    chat, api, db_path = integrated_chat

    question = chat.send(
        "Submit control point P-903 for PRJ-01, WGS84, lat 13.045, lon 77.596, "
        "10:32 today, surveyor S-03, instrument GNSS-R1."
    )
    saved_reply = chat.send("912.4 m.")

    assert "elevation" in question
    assert saved_reply.startswith("SUCCESS:")
    assert db.get_point("P-903", db_path=db_path)["elevation"] == 912.4


def test_chat_corrects_flagged_coordinates(integrated_chat):
    chat, api, db_path = integrated_chat

    flagged = chat.send(
        "Submit boundary point P-904 for PRJ-01, WGS84, lat 13.20, lon 77.596, "
        "9:15 today, surveyor S-03, instrument GNSS-R1."
    )
    corrected = chat.send("Latitude 13.045.")

    assert "outside the site" in flagged
    assert "correct the flagged details: coordinates" in flagged
    assert corrected.startswith("SUCCESS:")
    assert db.get_point("P-904", db_path=db_path)["status"] == "ACCEPTED"


def test_chat_rejects_wrong_utm_zone(integrated_chat):
    chat, api, db_path = integrated_chat

    reply = chat.send(
        "Submit topo point P-905 for PRJ-02, UTM zone 44, easting 368450.25, "
        "northing 2056120.8, elevation 578.3, 10:30 today, surveyor S-02."
    )

    assert "zone 44" in reply
    assert db.get_point("P-905", db_path=db_path) is None


def test_chat_routes_flagged_records_for_confirmed_review(integrated_chat):
    chat, api, db_path = integrated_chat

    flagged = chat.send(
        "Submit topo point P-906 for PRJ-01, WGS84, lat 13.045, lon 77.596, "
        "elevation 12000, 9:15 today, surveyor S-03."
    )
    confirmation = chat.send("Send the flagged record to the reviewer.")
    pending = chat.send("Yes, send it.")
    rejected = chat.send("Reject P-906, elevation reading is invalid.")

    assert "flagged" in flagged
    assert "Reply yes or no" in confirmation
    assert pending.startswith("PENDING APPROVAL:")
    assert rejected.startswith("SUCCESS:")
    assert db.get_point("P-906", db_path=db_path)["status"] == "REJECTED"


def test_chat_rejects_unknown_project_without_saving(integrated_chat):
    chat, api, db_path = integrated_chat

    reply = chat.send(
        "Submit topo point P-907 for PRJ-99, WGS84, lat 13.045, lon 77.596, "
        "elevation 905.2, 9:15 today, surveyor S-03."
    )

    assert "does not exist" in reply
    assert db.get_point("P-907", db_path=db_path) is None


def test_chat_failure_recovers_and_saves_on_retry(integrated_chat, monkeypatch):
    chat, api, db_path = integrated_chat
    monkeypatch.setenv("SURVEY_FORCE_DB_FAILURE", "1")

    failed = chat.send(
        "Submit topo point P-908 for PRJ-01, WGS84, lat 13.045, lon 77.596, "
        "elevation 905.2, 9:15 today, surveyor S-03."
    )
    assert failed.startswith("FAILED:")
    assert chat.session.record["point_id"] == "P-908"

    monkeypatch.delenv("SURVEY_FORCE_DB_FAILURE")
    assert db.get_point("P-908", db_path=db_path) is None
    recovered = chat.send("Submit P-908 again.")

    assert recovered.startswith("SUCCESS:")
    assert db.get_point("P-908", db_path=db_path)["status"] == "ACCEPTED"


def test_chat_lookup_and_flagged_reason_use_real_api(integrated_chat):
    chat, api, db_path = integrated_chat

    found = chat.send("Find P71")
    reason = chat.send("Why was P-81 flagged?")

    assert "Found P-71" in found
    assert "outside the site boundary" in reason


def test_streamlit_chat_submits_to_real_api(streamlit_app):
    app, db_path = streamlit_app

    transcript = _send_from_ui(
        app,
        "Submit topo point P-910 for PRJ-01, WGS84, lat 13.045, lon 77.596, "
        "elevation 905.2, 9:15 today, surveyor S-03.",
    )

    assert "SUCCESS:" in transcript
    assert db.get_point("P-910", db_path=db_path)["status"] == "ACCEPTED"


def test_streamlit_submission_calls_the_database_save_once(streamlit_app, monkeypatch):
    app, db_path = streamlit_app
    save_point = db.save_point
    save_calls = []

    def counted_save_point(*args, **kwargs):
        save_calls.append(args[0].get("point_id"))
        return save_point(*args, **kwargs)

    monkeypatch.setattr(db, "save_point", counted_save_point)
    transcript = _send_from_ui(
        app,
        "Submit topo point P-911 for PRJ-01, WGS84, lat 13.045, lon 77.596, "
        "elevation 905.2, 9:15 today, surveyor S-03.",
    )

    assert "SUCCESS:" in transcript
    assert save_calls == ["P-911"]
    assert db.get_point("P-911", db_path=db_path)["status"] == "ACCEPTED"


def test_streamlit_chat_submits_utm_record(streamlit_app):
    app, db_path = streamlit_app

    transcript = _send_from_ui(
        app,
        "Submit topo point P-911 for PRJ-02, UTM zone 43, easting 368450.25, "
        "northing 2056120.8, elevation 578.3, 10:30 today, surveyor S-02.",
    )

    assert "SUCCESS:" in transcript
    assert db.get_point("P-911", db_path=db_path)["utm_zone"] == 43


def test_streamlit_chat_handles_multi_turn_clarification(streamlit_app):
    app, db_path = streamlit_app

    question = _send_from_ui(
        app,
        "Submit control point P-912 for PRJ-01, WGS84, lat 13.045, lon 77.596, "
        "10:32 today, surveyor S-03, instrument GNSS-R1.",
    )
    saved = _send_from_ui(app, "912.4 m.")

    assert "What is the elevation?" in question
    assert "SUCCESS:" in saved
    assert db.get_point("P-912", db_path=db_path)["elevation"] == 912.4


def test_streamlit_chat_corrects_a_flagged_record(streamlit_app):
    app, db_path = streamlit_app

    flagged = _send_from_ui(
        app,
        "Submit boundary point P-913 for PRJ-01, WGS84, lat 13.20, lon 77.596, "
        "9:15 today, surveyor S-03, instrument GNSS-R1.",
    )
    corrected = _send_from_ui(app, "Latitude 13.045.")

    assert "outside the site" in flagged
    assert "SUCCESS:" in corrected
    assert db.get_point("P-913", db_path=db_path)["status"] == "ACCEPTED"


def test_streamlit_chat_rejects_coordinate_and_project_errors(streamlit_app):
    app, db_path = streamlit_app

    wrong_zone = _send_from_ui(
        app,
        "Submit topo point P-914 for PRJ-02, UTM zone 44, easting 368450.25, "
        "northing 2056120.8, elevation 578.3, 10:30 today, surveyor S-02.",
    )
    unknown_project = _send_from_ui(
        app,
        "Submit topo point P-915 for PRJ-99, WGS84, lat 13.045, lon 77.596, "
        "elevation 905.2, 9:15 today, surveyor S-03.",
    )

    assert "zone 44" in wrong_zone
    assert "correct the flagged details: UTM zone" in wrong_zone
    assert "does not exist" in unknown_project
    assert db.get_point("P-914", db_path=db_path) is None
    assert db.get_point("P-915", db_path=db_path) is None


def test_streamlit_chat_confirms_flagged_review(streamlit_app):
    app, db_path = streamlit_app

    flagged = _send_from_ui(
        app,
        "Submit topo point P-916 for PRJ-01, WGS84, lat 13.045, lon 77.596, "
        "elevation 12000, 9:15 today, surveyor S-03.",
    )
    confirmation = _send_from_ui(app, "Send the flagged record to the reviewer.")
    pending = _send_from_ui(app, "Yes, send it.")

    assert "flagged" in flagged
    assert "Reply yes or no" in confirmation
    assert "PENDING APPROVAL:" in pending
    assert db.get_point("P-916", db_path=db_path)["status"] == "PENDING_APPROVAL"


def test_streamlit_chat_finds_point_and_explains_flagged_log(streamlit_app):
    app, db_path = streamlit_app

    found = _send_from_ui(app, "Find P71")
    explanation = _send_from_ui(app, "Why was P-81 flagged?")

    assert "Found P-71" in found
    assert "outside the site boundary" in explanation
    assert db.get_point("P-81", db_path=db_path)["status"] == "FLAGGED"


def test_streamlit_chat_recovers_after_api_database_failure(streamlit_app, monkeypatch):
    app, db_path = streamlit_app
    monkeypatch.setenv("SURVEY_FORCE_DB_FAILURE", "1")

    failed = _send_from_ui(
        app,
        "Submit topo point P-917 for PRJ-01, WGS84, lat 13.045, lon 77.596, "
        "elevation 905.2, 9:15 today, surveyor S-03.",
    )
    assert "FAILED:" in failed
    assert app.session_state.chat_service.session.record["point_id"] == "P-917"

    monkeypatch.delenv("SURVEY_FORCE_DB_FAILURE")
    recovered = _send_from_ui(app, "Submit P-917 again.")

    assert "SUCCESS:" in recovered
    assert db.get_point("P-917", db_path=db_path)["status"] == "ACCEPTED"
