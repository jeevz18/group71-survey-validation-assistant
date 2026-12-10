"""
Backend tests – ActionResult.

Run:    python -m pytest -v tests/backend/test_backend_result.py
"""

import json
from dataclasses import asdict

from src.tools.labels import Label
from src.tools.result import ActionResult


def test_only_label_and_message_are_required():
    result = ActionResult(Label.SUCCESS, "P-90 saved.")
    assert result.point_id is None and result.record is None and result.data is None
    assert result.errors == [] and result.missing_fields == []


def test_no_label_means_no_action_was_taken():
    assert ActionResult(None, "P-90 is missing: elevation.").label is None


def test_instances_do_not_share_their_lists():
    first, second = ActionResult(None, "a"), ActionResult(None, "b")
    first.errors.append({"rule": "X"})
    assert second.errors == []


def test_result_converts_to_json_with_plain_label_text():
    result = ActionResult(Label.PENDING_APPROVAL, "sent", point_id="P-96")
    body = json.loads(json.dumps(asdict(result)))
    assert body["label"] == "PENDING APPROVAL" and body["point_id"] == "P-96"
