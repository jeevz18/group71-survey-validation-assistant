"""
Backend contract tests – lock what docs/API_CONTRACT.md promises to Sai and Spoorthy.

python -m pytest -v tests/backend/test_backend_contract.py
"""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.tools.labels import Label

DOC = Path(__file__).parents[2] / "docs" / "API_CONTRACT.md"
# Hard-coded on purpose: this is what the doc promises, not whatever the code happens to return.
SHAPE = {"label", "message", "point_id", "validation_status",
         "errors", "missing_fields", "record", "data"}
LABELS = {label.value for label in Label} | {None}


def every_endpoint(record):
    """(method, path, kwargs) for each endpoint in the contract."""
    return [
        ("get", "/health", {}),
        ("post", "/validate", {"json": {"record": record}}),
        ("post", "/submit", {"json": {"record": record}}),
        ("post", "/simulate", {"json": {"record": record}}),
        ("post", "/request-review", {"json": {"record": record}}),
        ("post", "/approve", {"json": {"point_id": "P-96"}}),
        ("post", "/hold", {"json": {"point_id": "P-96"}}),
        ("post", "/reject", {"json": {"point_id": "P-96"}}),
        ("get", "/search", {"params": {"text": "P71"}}),
        ("get", "/points/P-71", {}),
        ("get", "/points/P-71/log", {}),
    ]


def assert_contract(body):
    assert set(body) == SHAPE
    assert body["label"] in LABELS and isinstance(body["message"], str)


def test_every_endpoint_replies_in_the_one_shape(temp_db, valid_record):
    client = TestClient(create_app(db_path=temp_db))
    for method, path, kwargs in every_endpoint(valid_record):
        assert_contract(getattr(client, method)(path, **kwargs).json())


def test_every_endpoint_keeps_the_shape_during_an_outage(tmp_path, valid_record):
    client = TestClient(create_app(db_path=str(tmp_path / "nope.db")))
    for method, path, kwargs in every_endpoint(valid_record):
        assert_contract(getattr(client, method)(path, **kwargs).json())


def test_every_promised_field_is_named_in_the_doc():
    documented = DOC.read_text()
    assert [name for name in sorted(SHAPE) if f"`{name}`" not in documented and f'"{name}"' not in documented] == []


def test_the_documented_routes_are_exactly_the_real_routes(temp_db):
    documented = DOC.read_text()
    real = {route.path for route in create_app(db_path=temp_db).routes
            if route.path not in ("/openapi.json", "/docs", "/docs/oauth2-redirect", "/redoc")}
    assert real, "no routes found"
    assert [path for path in sorted(real) if path not in documented] == []


# The "what the bot may say" table in the doc: situation -> (label, validation_status).
@pytest.mark.parametrize("situation, expected", [
    ("saved", ("SUCCESS", "ACCEPTED")),
    ("missing", (None, "NEEDS_INFO")),
    ("flagged", (None, "FLAGGED")),
    ("dry_run", ("SIMULATED", "ACCEPTED")),
    ("review", ("PENDING APPROVAL", "FLAGGED")),
])
def test_the_documented_label_table_is_true(temp_db, valid_record, flagged_record,
                                            situation, expected):
    client = TestClient(create_app(db_path=temp_db))
    path, record = {
        "saved": ("/submit", valid_record),
        "missing": ("/submit", {k: v for k, v in valid_record.items() if k != "elevation"}),
        "flagged": ("/submit", flagged_record),
        "dry_run": ("/simulate", valid_record),
        "review": ("/request-review", flagged_record),
    }[situation]
    body = client.post(path, json={"record": record}).json()
    assert (body["label"], body["validation_status"]) == expected


def test_a_reviewer_action_is_success_with_no_validation_status(temp_db, pending_point):
    body = TestClient(create_app(db_path=temp_db)).post(
        "/reject", json={"point_id": pending_point}).json()
    assert (body["label"], body["validation_status"]) == ("SUCCESS", None)


def test_a_flagged_submit_never_says_saved(temp_db, flagged_record):
    body = TestClient(create_app(db_path=temp_db)).post(
        "/submit", json={"record": flagged_record}).json()
    assert body["label"] != "SUCCESS" and "saved" not in body["message"].lower()

@pytest.mark.parametrize("method, path, status", [
    ("get", "/no-such-route", 404),       # unknown URL
    ("get", "/submit", 405),              # right URL, wrong method
    ("post", "/health", 405),
    ("get", "/points/P%2F71", 404),       # encoded slash never reaches the lookup
])
def test_routing_errors_also_use_the_one_shape(temp_db, method, path, status):
    response = getattr(TestClient(create_app(db_path=temp_db)), method)(path)
    assert response.status_code == status
    assert_contract(response.json())
    assert response.json()["label"] == "FAILED"