"""The extraction evaluation's scoring must not flatter or punish the model by accident."""

import json

import pytest

from src.dialogue.extractor import FIELDS, INTENTS
from src.evaluation import extraction_eval
from src.evaluation.scoring import same_ref, same_value, score_case, signature


@pytest.mark.parametrize("field, expected, got, ok", [
    ("coord_system", "WGS84", "wgs84", True),        # the rule engine upper-cases it
    ("point_type", "topo", " Topo ", True),
    ("point_id", "P-91", "P91", False),              # a missing hyphen is NOT repaired on submit
    ("point_id", "P-91", "p-91", True),
    ("lat", 13.045, "13.045", True),                 # numbers compare by value
    ("lat", 13.045, 13.046, False),
    ("elevation", 880, 880.0, True),
    ("elevation", 880, "abc", False),
    ("observed_at", "2026-12-05T09:15:00", "2026-12-05T09:15", True),
    ("observed_at", "2026-12-05T09:15:00", "2026-12-05T09:16:00", False),
    ("observed_at", "2026-12-05T09:15:00", "2026-12-05T03:45:00+00:00", True),  # same moment in India time
])
def test_same_value(field, expected, got, ok):
    assert same_value(field, expected, got) is ok


def test_lookup_references_are_matched_leniently():
    assert same_ref("P-71", "P71") and same_ref("P-17", "p 17") and not same_ref("P-71", "P-17")


def test_a_perfect_answer_is_exact():
    case = {"intent": "record", "fields": {"lat": 13.0, "point_type": "topo"}}
    score = score_case(case, {"intent": "record", "point_ref": None, "note": None, "fields": {"lat": "13", "point_type": "TOPO"}})
    assert score["exact"] and score["right"] == ["lat", "point_type"]


def test_an_invented_field_is_counted_and_breaks_an_exact_match():
    case = {"intent": "record", "fields": {"lat": 13.0}}
    score = score_case(case, {"intent": "record", "point_ref": None, "note": None, "fields": {"lat": 13.0, "coord_system": "WGS84"}})
    assert score["unsupported"] == ["coord_system"] and not score["exact"]


def test_wrong_and_missed_fields_are_told_apart():
    case = {"intent": "record", "fields": {"lat": 13.0, "lon": 77.0, "elevation": 900}}
    score = score_case(case, {"intent": "record", "point_ref": None, "note": None, "fields": {"lat": 14.0, "lon": 77.0}})
    assert score["wrong"] == ["lat"] and score["missed"] == ["elevation"] and score["right"] == ["lon"]


def test_a_failed_call_scores_as_wrong_not_as_skipped():
    score = score_case({"intent": "lookup", "point_ref": "P-1", "fields": {}}, None)
    assert not score["intent_ok"] and not score["exact"]


def test_a_review_decision_needs_a_reason():
    case = {"intent": "review_reject", "point_ref": "P-96", "has_note": True, "fields": {}}
    no_note = {"intent": "review_reject", "point_ref": "P-96", "note": None, "fields": {}}
    assert not score_case(case, no_note)["exact"]
    assert score_case(case, {**no_note, "note": "typo"})["exact"]


def test_signature_ignores_style_so_repeats_can_agree():
    a = {"intent": "record", "point_ref": None, "fields": {"coord_system": "WGS84"}}
    b = {"intent": "record", "point_ref": None, "fields": {"coord_system": "wgs84"}}
    assert signature(a) == signature(b) and signature(None) is None


def test_every_evaluation_case_is_well_formed():
    now, cases = extraction_eval.load_cases()
    ids = [c["id"] for c in cases]
    assert len(ids) == len(set(ids)) and len(cases) >= 30
    for case in cases:
        assert case["intent"] in INTENTS, case["id"]
        assert set(case["fields"]) <= set(FIELDS), case["id"]


def test_an_offline_run_writes_a_log_and_a_summary(tmp_path):
    code = extraction_eval.main(["--provider", "fake", "--repeats", "2", "--run-id", "t", "--out", str(tmp_path)])
    assert code == 0
    lines = (tmp_path / "t.jsonl").read_text().splitlines()
    assert "header" in json.loads(lines[0]) and len(lines) > 1
    assert "Extraction evaluation: t" in (tmp_path / "t_summary.md").read_text()
