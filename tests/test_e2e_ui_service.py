"""Member 4 UI service tests: these cover chat behavior without opening Streamlit."""

import os
from datetime import datetime

os.environ["LLM_PROVIDER"] = "fake"

from src.ui.api_client import format_reply
from src.ui.service import ChatService


class FakeApi:
    base_url = "http://fake"

    def __init__(self):
        self.calls = []

    def health(self):
        return {"label": None, "message": "Backend is up."}

    def submit(self, record):
        self.calls.append(("submit", dict(record)))
        if "elevation" not in record:
            return {
                "label": None,
                "message": "P-90 is missing: elevation.",
                "validation_status": "NEEDS_INFO",
                "missing_fields": ["elevation"],
                "record": dict(record),
                "errors": [{"rule": "MISSING_FIELD", "field": "elevation", "message": "Elevation is missing"}],
            }
        if float(record["elevation"]) > 9000:
            return {
                "label": None,
                "message": f"{record['point_id']} has an invalid elevation.",
                "validation_status": "FLAGGED",
                "record": dict(record),
                "errors": [{"rule": "ELEVATION_RANGE", "field": "elevation",
                            "message": "Elevation is outside the allowed range"}],
            }
        return {
            "label": "SUCCESS",
            "message": f"{record['point_id']} passed all checks and was saved.",
            "validation_status": "ACCEPTED",
            "record": dict(record),
            "errors": [],
        }

    def search(self, text):
        self.calls.append(("search", text))
        return {"label": None, "message": "Found P-71.", "data": [{"point_id": "P-71"}]}

    def point_log(self, point_id):
        self.calls.append(("point_log", point_id))
        return {"label": None, "message": "Validation log.", "data": [{"rule": "OUTSIDE_SITE"}]}

    def request_review(self, record):
        self.calls.append(("request_review", dict(record)))
        return {"label": "PENDING APPROVAL", "message": "Record sent to reviewer.",
                "validation_status": "FLAGGED"}

    def review(self, action, point_id, note=None):
        self.calls.append(("review", action, point_id, note))
        return {"label": "SUCCESS", "message": f"{point_id} status changed to REJECTED."}


NOW = datetime(2026, 12, 5, 12, 0, 0)


def make_service():
    api = FakeApi()
    service = ChatService(api, now=lambda: NOW)
    return service, api


def test_uc1_complete_record():
    service, api = make_service()
    reply = service.send("Submit topo P-91 for PRJ-01, WGS84, lat 13.045, lon 77.596, "
                         "elevation 905.2, 9:15 today, surveyor S-03.")
    assert reply.startswith("SUCCESS:")
    assert api.calls[0][0] == "submit"


def test_uc2_multi_turn_missing_elevation():
    service, api = make_service()
    first = service.send("Submit control P-90 for PRJ-01, WGS84, lat 13.045, lon 77.596, "
                         "10:32 today, surveyor S-03, instrument GNSS-R1.")
    assert "elevation" in first
    assert first.endswith("What is the elevation?")
    second = service.send("912.4 m.")
    assert second.startswith("SUCCESS:")
    assert "P-90" in second
    assert "Would you like to check another point?" in second


def test_uc3_flagged_record_never_reports_success():
    service, api = make_service()
    original = api.submit

    def flagged(record):
        if record["point_id"] == "P-95":
            return {"label": None, "message": "P-95 is outside the site.",
                    "validation_status": "FLAGGED", "record": record,
                    "errors": [{"rule": "OUTSIDE_SITE", "field": "coordinates",
                                "message": "P-95 is outside the site."}]}
        return original(record)

    api.submit = flagged
    reply = service.send("Submit boundary P-95 for PRJ-01, WGS84, lat 13.20, lon 77.596, "
                         "9:15 today, surveyor S-03, instrument GNSS-R1.")
    assert "outside the site" in reply
    assert not reply.startswith("SUCCESS:")


def test_lookup_and_why():
    service, api = make_service()
    assert "Found P-71" in service.send("Find P71")
    assert "OUTSIDE_SITE" in service.send("Why was P-81 flagged?")


def test_why_does_not_repeat_backend_reason():
    service, api = make_service()
    reason = "The point is outside the site."
    api.point_log = lambda point_id: {
        "label": None,
        "message": f"P-81 log: {reason}",
        "data": [{"message": reason}],
    }

    reply = service.send("Why was P-81 flagged?")
    assert reply.count(reason) == 1


def test_request_review_and_reject():
    service, api = make_service()
    service.send("Submit topo P-96 for PRJ-01, WGS84, lat 13.045, lon 77.596, "
                 "elevation 12000, 9:15 today, surveyor S-03.")
    confirmation = service.send("Send this record to the reviewer.")
    assert "Reply yes or no" in confirmation
    assert not any(call[0] == "request_review" for call in api.calls)
    pending = service.send("Yes, send it.")
    assert pending.startswith("PENDING APPROVAL:")
    rejected = service.send("Reject P-96, elevation typo")
    assert rejected.startswith("SUCCESS:")


def test_review_request_can_be_cancelled():
    service, api = make_service()
    service.send("Submit topo P-96 for PRJ-01, WGS84, lat 13.045, lon 77.596, "
                 "elevation 12000, 9:15 today, surveyor S-03.")
    service.send("Send this record to the reviewer.")
    cancelled = service.send("No, do not send it.")
    assert "did not send" in cancelled
    assert not any(call[0] == "request_review" for call in api.calls)


def test_success_clears_completed_record():
    service, api = make_service()
    service.send("Submit topo P-91 for PRJ-01, WGS84, lat 13.045, lon 77.596, "
                 "elevation 905.2, 9:15 today, surveyor S-03.")
    assert service.session.record == {}


def test_reset_clears_manager_state_and_rotates_session_id():
    service, api = make_service()
    service.send("Submit control P-90 for PRJ-01, WGS84, lat 13.045, lon 77.596, "
                 "10:32 today, surveyor S-03, instrument GNSS-R1.")
    previous_session_id = service.session_id
    assert service.session.record

    service.reset()

    assert service.session_id != previous_session_id
    assert service.session.record == {}


def test_review_is_only_offered_for_flagged_record():
    service, api = make_service()
    service.send("Submit control P-90 for PRJ-01, WGS84, lat 13.045, lon 77.596, "
                 "10:32 today, surveyor S-03, instrument GNSS-R1.")
    assert service.send("Send this record to the reviewer.").startswith("INFO:")
    assert not any(call[0] == "request_review" for call in api.calls)


def test_backend_failure_can_recover_without_losing_record():
    service, api = make_service()
    original_submit = api.submit
    api.submit = lambda record: {
        "label": "FAILED",
        "message": "Nothing was saved. The backend is unavailable.",
        "validation_status": None,
    }

    failed = service.send("Submit topo P-91 for PRJ-01, WGS84, lat 13.045, lon 77.596, "
                          "elevation 905.2, 9:15 today, surveyor S-03.")
    assert failed.startswith("FAILED:")
    assert service.session.record["point_id"] == "P-91"

    api.submit = original_submit
    recovered = service.send("Submit P-91 again.")
    assert recovered.startswith("SUCCESS:")
    assert service.session.record == {}


def test_format_reply_never_shows_saved_on_failed():
    reply = format_reply({"label": "FAILED", "message": "Nothing was saved."})
    assert reply == "FAILED: Nothing was saved."
