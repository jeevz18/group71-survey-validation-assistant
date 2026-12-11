"""Scoring for the extraction evaluation. Pure functions, no network.

Values are compared the way the pipeline treats them, so a harmless style
difference (wgs84 vs WGS84) is not an error, but a changed ID is:
  - text fields: case and surrounding spaces ignored (the rule engine upper/lower-cases them)
  - point_id: a missing hyphen IS an error. clean_point_id() does not repair it on submit
  - numbers: compared as numbers ('13.045' equals 13.045)
  - observed_at: compared as a moment in the survey time zone
  - point_ref (lookup, review): lenient, because lookup does a fuzzy ID search
"""

import re
from datetime import datetime

from src.clock import TIMEZONE

NUMBER_FIELDS = {"lat", "lon", "easting", "northing", "utm_zone", "elevation"}
_REF = re.compile(r"P\s*-?\s*(\d+)", re.I)


def _moment(value):
    moment = datetime.fromisoformat(str(value).strip())
    if moment.tzinfo is not None:
        moment = moment.astimezone(TIMEZONE).replace(tzinfo=None)
    return moment


def same_value(field: str, expected, got) -> bool:
    try:
        if field in NUMBER_FIELDS:
            return abs(float(expected) - float(got)) < 1e-6
        if field == "observed_at":
            return _moment(expected) == _moment(got)
    except (TypeError, ValueError):
        return False
    return str(expected).strip().casefold() == str(got).strip().casefold()


def same_ref(expected, got) -> bool:
    def norm(ref):
        match = _REF.search(str(ref or ""))
        return f"P-{int(match.group(1))}" if match else str(ref or "").strip().casefold()
    return norm(expected) == norm(got)


def score_case(case: dict, result: dict | None) -> dict:
    """Score one extraction. result=None means the call failed (counts as wrong)."""
    expected = case["fields"]
    got = (result or {}).get("fields", {})
    right = [f for f in expected if f in got and same_value(f, expected[f], got[f])]
    wrong = [f for f in expected if f in got and f not in right]
    missed = [f for f in expected if f not in got]
    unsupported = [f for f in got if f not in expected]
    intent_ok = result is not None and result["intent"] == case["intent"]
    ref_ok = "point_ref" not in case or (result is not None and same_ref(case["point_ref"], result.get("point_ref")))
    note_ok = not case.get("has_note") or bool(str((result or {}).get("note") or "").strip())
    exact = intent_ok and ref_ok and note_ok and not wrong and not missed and not unsupported
    return {"intent_ok": intent_ok, "ref_ok": ref_ok, "note_ok": note_ok, "right": right,
            "wrong": wrong, "missed": missed, "unsupported": unsupported, "exact": exact,
            "n_expected": len(expected), "n_returned": len(got)}


def signature(result: dict | None):
    """A comparable form of one extraction, to check that repeats agree."""
    if result is None:
        return None
    fields = tuple(sorted((k, str(v).strip().casefold()) for k, v in result["fields"].items()))
    return (result["intent"], str(result.get("point_ref") or "").strip().casefold(), fields)
