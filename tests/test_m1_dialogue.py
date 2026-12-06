"""Module 1 tests: dialogue manager, run offline with LLM_PROVIDER=fake.
Uses the real rule engine; saving is replaced by an in-memory fake so the
real database is untouched. Point IDs/values match use cases UC1-UC5."""
import os
from datetime import datetime

os.environ["LLM_PROVIDER"] = "fake"
NOW = datetime(2026, 12, 5, 12, 0, 0)

import pytest
from src.data import db
from src.dialogue import manager, state
from src.dialogue.manager import handle_message


@pytest.fixture(autouse=True)
def fake_db(monkeypatch):
    saved = {}
    monkeypatch.setattr(db, "save_point",
                        lambda r, s, e=None: saved.setdefault(r["point_id"], (r, s)) and True)
    state._sessions.clear()
    monkeypatch.setitem(os.environ, "DIALOGUE_NOW", NOW.isoformat())
    return saved


def say(sid, text):
    return handle_message(sid, text, now=NOW)


def test_uc1_valid_record_saved_in_one_turn(fake_db):
    o = say("a", "Submit topo point P-91 for PRJ-01, WGS84, lat 13.045, lon 77.596, "
                 "elevation 905.2, 9:15 today, surveyor S-03.")
    assert o["status_label"] == "SUCCESS" and "P-91" in fake_db


def test_uc2_missing_elevation_then_saved(fake_db):
    o = say("a", "Submit control point P-90 for PRJ-01, WGS84, lat 13.045, lon 77.596, "
                 "10:32 today, surveyor S-03, instrument GNSS-R1.")
    assert o["status_label"] == "NEEDS INFO" and "elevation" in o["reply"] and not fake_db
    o = say("a", "912.4 m.")
    assert o["status_label"] == "SUCCESS" and "P-90" in fake_db


def test_uc3_flagged_then_corrected(fake_db):
    o = say("a", "Boundary point P-95 for PRJ-01, WGS84, lat 13.20, lon 77.596, "
                 "9:15 today, surveyor S-03, instrument GNSS-R1.")
    assert o["status_label"] == "FLAGGED" and "saved" not in o["reply"].lower() and not fake_db
    o = say("a", "Sorry, latitude is 13.045.")
    assert o["status_label"] == "SUCCESS" and "P-95" in fake_db


def test_uc5_flagged_sent_for_review(fake_db):
    say("a", "Topo point P-96 for PRJ-01, WGS84, lat 13.045, lon 77.596, "
             "elevation 12000, 9:15 today, surveyor S-03.")
    o = say("a", "The reading is correct, send it to the reviewer.")
    assert o["status_label"] == "PENDING APPROVAL" and fake_db["P-96"][1] == "PENDING_APPROVAL"


def test_save_failure_is_never_reported_as_success(monkeypatch):
    monkeypatch.setattr(db, "save_point", lambda *a, **k: False)
    o = say("a", "Submit topo point P-91 for PRJ-01, WGS84, lat 13.045, lon 77.596, "
                 "elevation 905.2, 9:15 today, surveyor S-03.")
    assert o["status_label"] == "FAILED" and "SUCCESS" not in o["reply"]


def test_out_of_scope_is_polite():
    o = say("a", "What's the weather?")
    assert o["status_label"] == "INFO" and "survey" in o["reply"]


def test_sessions_are_separate(fake_db):
    say("a", "Submit control point P-90 for PRJ-01, WGS84, lat 13.045, lon 77.596, "
             "10:32 today, surveyor S-03, instrument GNSS-R1.")
    o = say("b", "912.4 m.")
    assert o["status_label"] != "SUCCESS"


def test_database_outage_is_reported_as_failed(fake_db, monkeypatch):
    """Negative test: with the database forced down, nothing is checked or saved."""
    monkeypatch.setenv("SURVEY_FORCE_DB_FAILURE", "1")
    o = say("a", "Submit topo point P-91 for PRJ-01, WGS84, lat 13.045, lon 77.596, "
                 "elevation 905.2, 9:15 today, surveyor S-03.")
    assert o["status_label"] == "FAILED"
    assert "nothing was checked or saved" in o["reply"]
    assert "SUCCESS" not in o["reply"] and not fake_db


def test_lookup_during_outage_is_failed_not_not_found(monkeypatch):
    """Read helpers raise DatabaseUnavailable; the bot must not say the point does not exist."""
    monkeypatch.setenv("SURVEY_FORCE_DB_FAILURE", "1")
    for text in ("Show me P71.", "Why was P-81 flagged?"):
        o = say("a", text)
        assert o["status_label"] == "FAILED" and "could not find" not in o["reply"]
