"""
Backend tests – HTTP endpoints. Needs: fastapi, httpx2.

Run:    python -m pytest -v tests/backend/test_backend_api.py
"""

import logging

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.data import db


@pytest.fixture()
def post(temp_db):
    """POST helper bound to an app that uses the temp database."""
    client = TestClient(create_app(db_path=temp_db), raise_server_exceptions=False)
    return lambda path, **body: client.post(path, json=body)


def test_validate_replies_in_the_action_result_shape(post, control_point):
    response = post("/validate", record=control_point)
    body = response.json()
    assert response.status_code == 200
    assert body["label"] is None and body["validation_status"] == "NEEDS_INFO"
    assert body["missing_fields"] == ["elevation"] and body["record"]["point_id"] == "P-90"


def test_uc2_over_http_ask_then_merge_then_save(post, control_point, temp_db):
    first = post("/submit", record=control_point).json()
    assert first["label"] is None and first["missing_fields"] == ["elevation"]
    second = post("/submit", record={**first["record"], "elevation": 912.4}).json()
    assert second["label"] == "SUCCESS"
    assert db.get_point("P-90", db_path=temp_db)["status"] == "ACCEPTED"


def test_simulate_is_labelled_and_saves_nothing(post, valid_record, temp_db):
    assert post("/simulate", record=valid_record).json()["label"] == "SIMULATED"
    assert db.get_point("P-90", db_path=temp_db) is None


def test_uc5_over_http_review_then_reject(post, flagged_record, temp_db):
    sent = post("/request-review", record=flagged_record).json()
    assert sent["label"] == "PENDING APPROVAL"
    rejected = post("/reject", point_id="P-96", note="elevation typo").json()
    assert rejected["label"] == "SUCCESS" and "REJECTED" in rejected["message"]
    assert db.get_point("P-96", db_path=temp_db)["status"] == "REJECTED"


@pytest.mark.parametrize("path, status", [("/approve", "ACCEPTED"), ("/hold", "ON_HOLD")])
def test_reviewer_endpoints_change_the_status(post, pending_point, temp_db, path, status):
    assert post(path, point_id=pending_point).json()["label"] == "SUCCESS"
    assert db.get_point("P-96", db_path=temp_db)["status"] == status


@pytest.mark.parametrize("path, body", [
    ("/validate", {}), ("/submit", {"record": "not a dict"}),
    ("/approve", {"point_id": ""}), ("/hold", {}),
])
def test_bad_payload_is_a_failed_result_not_a_crash(post, path, body):
    response = post(path, **body)
    assert response.status_code == 422
    assert response.json()["label"] == "FAILED" and "Nothing was changed" in response.json()["message"]


def test_unexpected_error_is_failed_with_500(post, valid_record, monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("disk on fire")
    monkeypatch.setattr(db, "save_point", boom)
    response = post("/submit", record=valid_record)
    assert response.status_code == 500 and response.json()["label"] == "FAILED"


def test_missing_database_is_failed_on_every_endpoint(tmp_path, valid_record):
    client = TestClient(create_app(db_path=str(tmp_path / "nope.db")))
    for path in ("/submit", "/request-review", "/validate"):
        assert client.post(path, json={"record": valid_record}).json()["label"] == "FAILED"
    assert client.post("/approve", json={"point_id": "P-96"}).json()["label"] == "FAILED"


def test_failure_recovery_forced_outage_then_back_to_normal(post, valid_record, monkeypatch):
    monkeypatch.setenv("SURVEY_FORCE_DB_FAILURE", "1")
    assert post("/submit", record=valid_record).json()["label"] == "FAILED"
    monkeypatch.delenv("SURVEY_FORCE_DB_FAILURE")
    assert post("/submit", record=valid_record).json()["label"] == "SUCCESS"


def test_every_request_is_logged_with_status_and_label(post, valid_record, caplog):
    with caplog.at_level(logging.INFO, logger="survey.api"):
        post("/submit", record=valid_record)
    line = caplog.messages[-1]
    assert "endpoint=submit" in line and "P-90" in line
    assert "status=ACCEPTED" in line and "label=SUCCESS" in line

@pytest.fixture()
def get(temp_db):
    """GET helper bound to an app that uses the temp database."""
    client = TestClient(create_app(db_path=temp_db), raise_server_exceptions=False)
    return client.get


def test_uc4_lookup_with_a_missing_hyphen(get):
    body = get("/search", params={"text": "P71"}).json()
    assert body["message"] == "Found P-71." and body["data"][0]["point_id"] == "P-71"


def test_get_point_over_http(get):
    response = get("/points/P-71")
    assert response.status_code == 200 and response.json()["data"]["status"] == "ACCEPTED"
    assert get("/points/P-404").json()["message"] == "P-404 was not found."


def test_uc4_why_was_it_flagged_over_http(get, pending_point):
    body = get(f"/points/{pending_point}/log").json()
    assert "ELEVATION_RANGE" in [row["rule"] for row in body["data"]]


def test_search_without_text_is_a_failed_result(get):
    response = get("/search")
    assert response.status_code == 422 and response.json()["label"] == "FAILED"


def test_lookups_report_failed_when_the_database_is_missing(tmp_path):
    client = TestClient(create_app(db_path=str(tmp_path / "nope.db")))
    for url in ("/points/P-71", "/points/P-71/log", "/search?text=P71"):
        assert client.get(url).json()["label"] == "FAILED"


def test_lookups_are_logged(get, caplog):
    with caplog.at_level(logging.INFO, logger="survey.api"):
        get("/search", params={"text": "P71"})
    assert "endpoint=search" in caplog.messages[-1] and "P71" in caplog.messages[-1]


def test_health_says_up_in_the_action_result_shape(temp_db):
    response = TestClient(create_app(db_path=temp_db)).get("/health")
    body = response.json()
    assert response.status_code == 200
    assert body["label"] is None and body["message"] == "Backend is up."


def test_health_is_liveness_only_and_survives_a_database_outage(temp_db, monkeypatch):
    monkeypatch.setenv("SURVEY_FORCE_DB_FAILURE", "1")
    assert TestClient(create_app(db_path=temp_db)).get("/health").status_code == 200

def test_failed_results_are_logged_as_warnings(post, valid_record, monkeypatch, caplog):
    monkeypatch.setenv("SURVEY_FORCE_DB_FAILURE", "1")
    with caplog.at_level(logging.INFO, logger="survey.api"):
        post("/submit", record=valid_record)
    assert [r.levelno for r in caplog.records] == [logging.WARNING]
    assert "label=FAILED" in caplog.messages[-1]


def test_a_bad_request_is_logged_without_echoing_the_input(post, caplog):
    with caplog.at_level(logging.INFO, logger="survey.api"):
        post("/submit", record="secret-looking-text")
    assert [r.levelno for r in caplog.records] == [logging.WARNING]
    assert "/submit" in caplog.messages[-1] and "secret-looking-text" not in caplog.messages[-1]


def test_a_huge_input_is_cut_short_in_the_log(get, caplog):
    with caplog.at_level(logging.INFO, logger="survey.api"):
        get("/search", params={"text": "x" * 5000})
    assert len(caplog.messages[-1]) < 500

def test_a_record_without_a_project_cannot_be_reviewed_or_approved(post, temp_db, valid_record):
    """The reported chain: no project_id + elevation 99999 -> review -> approve -> ACCEPTED."""
    record = {key: value for key, value in valid_record.items() if key != "project_id"}
    record.update(point_id="P-310", elevation=99999)
    review = post("/request-review", record=record).json()
    assert review["label"] == "FAILED" and review["validation_status"] == "FLAGGED"
    assert db.get_point("P-310", db_path=temp_db) is None
    approval = post("/approve", point_id="P-310").json()
    assert approval["label"] == "FAILED" and db.get_point("P-310", db_path=temp_db) is None