"""Turn the user's sentence into an intent plus record fields.

The LLM only extracts. The rule engine decides whether a record is valid.
With LLM_PROVIDER=fake, a simple regex extractor is used so tests run offline.
"""

import json
import re
from datetime import datetime, timedelta

from src.dialogue import llm

INTENTS = ["record", "check_only", "lookup", "why_flagged", "send_for_review",
           "review_approve", "review_reject", "review_hold", "out_of_scope"]
FIELDS = ["point_id", "project_id", "point_type", "coord_system", "lat", "lon",
          "easting", "northing", "utm_zone", "elevation", "observed_at",
          "surveyor", "instrument"]

SYSTEM_PROMPT = """You extract data from messages to a land-survey data assistant.
Reply with ONE JSON object only, in this shape:
{"intent": "<one of: %s>",
 "point_ref": "<point ID or text the user mentions for lookup/why/review, else null>",
 "note": "<reviewer's reason text, else null>",
 "fields": {<only fields the user actually stated>}}

Field names (exact): %s.
Rules:
- Include ONLY values the user stated. Never guess or invent a value. Omit unknown fields.
- point_type is one of control, boundary, topo. coord_system is WGS84 or UTM, and is set ONLY if the user names it. Latitude and longitude, or the letters N and E, do not count as naming it.
- Point IDs look like P-91: a capital P, a hyphen, then the number. Write "p 95", "P95" or "point 95" as P-95. This applies to point_id and to point_ref.
- lat, lon, easting, northing, utm_zone, elevation are numbers (no units). A message that is only a number, optionally with a unit (for example "912.4 m"), is intent "record" with elevation set to that number.
- observed_at is ISO 8601 like 2026-12-05T10:32:00. Convert "today", "yesterday" etc. using the
  current date and time given below. If the user gives a time but no date, assume today.
- intent "record": the user submits, corrects or supplies record data, or asks to save or submit 
   the record being discussed (then fields may be empty).
  "check_only": the user wants a record checked WITHOUT saving it ("just check", "do not save", 
  "dry run"); put any record data they give in fields.
  "lookup": show/find a saved point. "why_flagged": asks why a point was flagged.
  "send_for_review": asks to send the flagged record to a reviewer for approval.
  "review_approve"/"review_reject"/"review_hold": a reviewer decision on a point.
  "out_of_scope": anything not about survey point data.
""" % (", ".join(INTENTS), ", ".join(FIELDS))


def extract(text: str, now: datetime, use_llm: bool | None = None) -> dict:
    """Return {"intent", "point_ref", "note", "fields"}. Raises llm.LLMError on LLM failure."""
    if use_llm is None:
        use_llm = llm.provider() != "fake"
    if not use_llm:
        return _fake_extract(text, now)
    prompt = SYSTEM_PROMPT + f"\nCurrent date and time: {now.strftime('%Y-%m-%dT%H:%M:%S')}"
    return _parse(llm.complete_json(prompt, text))


def _parse(raw: str) -> dict:
    try:
        data = json.loads(raw.strip().removeprefix("```json").removesuffix("```").strip())
        if not isinstance(data, dict):
            raise ValueError
    except ValueError as exc:
        raise llm.LLMError("LLM did not return valid JSON") from exc
    intent = data.get("intent") if data.get("intent") in INTENTS else "out_of_scope"
    fields = data.get("fields") if isinstance(data.get("fields"), dict) else {}
    fields = {k: v for k, v in fields.items() if k in FIELDS and v not in (None, "")}
    return {"intent": intent, "point_ref": data.get("point_ref"),
            "note": data.get("note"), "fields": fields}


# ---- offline stand-in used only for tests ----------------------------------

CHECK_ONLY = re.compile(r"\b(just check|only check|check only|do not save|don't save|dont save|"
                        r"without saving|dry run|validate only|test only)\b")
SAVE_IT = re.compile(r"(?:yes[, ]+)?(?:please\s+)?(?:save|submit)(?:\s+(?:it|this|that))?\s*[.!]?\s*")

def _fake_extract(text: str, now: datetime) -> dict:
    t = text.strip()
    low = t.lower()
    f: dict = {}

    if m := re.search(r"\bP-?\s?(\d+)\b", t, re.I):
        pid = f"P-{m.group(1)}"
    else:
        pid = None
    if m := re.search(r"\bPRJ-?(\d+)\b", t, re.I):
        f["project_id"] = f"PRJ-{m.group(1)}"
    for typ in ("control", "boundary", "topo"):
        if re.search(rf"\b{typ}\b", low):
            f["point_type"] = typ
    if re.search(r"\bwgs\s?-?84\b", low):
        f["coord_system"] = "WGS84"
    elif re.search(r"\butm\b", low):
        f["coord_system"] = "UTM"
    for name, pat in [("lat", r"\blat(?:itude)?\b\s*(?:is|=|:)?\s*(-?\d+(?:\.\d+)?)"),
                      ("lon", r"\blon(?:gitude)?\b\s*(?:is|=|:)?\s*(-?\d+(?:\.\d+)?)"),
                      ("easting", r"\beasting\b\s*(?:is|=|:)?\s*(-?\d+(?:\.\d+)?)"),
                      ("northing", r"\bnorthing\b\s*(?:is|=|:)?\s*(-?\d+(?:\.\d+)?)"),
                      ("elevation", r"\belevation\b\s*(?:is|=|:)?\s*(-?\d+(?:\.\d+)?)"),
                      ("surveyor", r"\bsurveyor\b\s*(?:is|=|:)?\s*([A-Za-z]+-?\d+)"),
                      ("instrument", r"\binstrument\b\s*(?:is|=|:)?\s*([A-Za-z0-9-]+)")]:
        if m := re.search(pat, t, re.I):
            f[name] = m.group(1)
    zone_pattern = r"\b(?:utm(?:\s+zone)?|zone)\s*(?:is|=|:)?\s*(\d{1,2})(?:\s*[NS])?\b"
    if m := re.search(zone_pattern, t, re.I):
        f["utm_zone"] = int(m.group(1))
    if "elevation" not in f and (m := re.fullmatch(r"\s*(-?\d+(?:\.\d+)?)\s*m\.?\s*", t, re.I)):
        f["elevation"] = m.group(1)
    if m := re.search(r"(\d{1,2}):(\d{2})\s*(?:today|yesterday)?", t):
        day = now - timedelta(days=1) if "yesterday" in low else now
        f["observed_at"] = day.replace(hour=int(m.group(1)), minute=int(m.group(2)),
                                       second=0, microsecond=0).strftime("%Y-%m-%dT%H:%M:%S")
    if pid and re.search(r"\b(submit|record|point)\b", low) and "why" not in low \
            and "show" not in low and "reject" not in low and "approve" not in low:
        f["point_id"] = pid

    ref = pid
    if CHECK_ONLY.search(low):
        intent = "check_only"
    elif SAVE_IT.fullmatch(low):
        intent = "record"
    elif "why" in low and "flag" in low:
        intent = "why_flagged"
    elif re.search(r"\b(show|find|lookup|look up)\b", low):
        intent = "lookup"
        if m := re.search(r"\bP-?\s?\d+\b", t, re.I):
            ref = m.group(0)
    elif "reviewer" in low and "send" in low:
        intent = "send_for_review"
    elif "reject" in low:
        intent = "review_reject"
    elif "approve" in low:
        intent = "review_approve"
    elif re.search(r"\bhold\b", low):
        intent = "review_hold"
    elif f:
        intent = "record"
    else:
        intent = "out_of_scope"
    note = t.split(",", 1)[1].strip() if intent.startswith("review_") and "," in t else None
    if intent == "lookup":
        f = {}
    return {"intent": intent, "point_ref": ref, "note": note, "fields": f}
