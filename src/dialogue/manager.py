"""Dialogue manager: one function, handle_message(session_id, text).

Flow per turn: extract -> merge into saved record -> validate_record -> respond.
The LLM only extracts; the rule engine decides validity; the reply never says
"saved" unless db.save_point() returned True.
"""

import os
from datetime import datetime

from src.data import db
from src.dialogue import extractor, llm, replies
from src.dialogue.state import get_session
from src.rules.validator import explain, validate_record

DEFAULT_SURVEYOR = None   # set e.g. "S-03" to skip asking; None = the user must state it


def _now() -> datetime:
    """Current time; set DIALOGUE_NOW=2026-12-05T12:00:00 for repeatable tests."""
    fixed = os.environ.get("DIALOGUE_NOW")
    return datetime.fromisoformat(fixed) if fixed else datetime.now()


def _out(reply: str, label: str, record: dict) -> dict:
    return {"reply": reply, "status_label": label, "record": record}


def handle_message(session_id: str, text: str, now: datetime | None = None) -> dict:
    """Process one user message. Returns {"reply", "status_label", "record"}."""
    state = get_session(session_id)
    if DEFAULT_SURVEYOR and not state.surveyor:
        state.surveyor = DEFAULT_SURVEYOR
    try:
        ex = extractor.extract(text, now or _now())
    except llm.LLMError:
        return _out(replies.llm_down(), replies.FAILED, dict(state.record))

    try:
        return _dispatch(state, ex, text)
    except db.DatabaseUnavailable:
        # read helpers raise this when the database is down; never show it as "not found"
        return _out(replies.outage(), replies.FAILED, dict(state.record))


def _dispatch(state, ex: dict, text: str) -> dict:
    intent = ex["intent"]
    if intent == "record":
        return _record_turn(state, ex["fields"])
    if intent == "lookup":
        return _lookup(state, ex["point_ref"] or text)
    if intent == "why_flagged":
        return _why(state, ex["point_ref"])
    if intent == "send_for_review":
        return _send_for_review(state)
    if intent in ("review_approve", "review_reject", "review_hold"):
        return _review(state, intent, ex["point_ref"], ex["note"])
    return _out(replies.HELP, replies.INFO, dict(state.record))


def _record_turn(state, fields: dict) -> dict:
    merged = state.merge(fields)
    if not merged:
        return _out(replies.HELP, replies.INFO, {})
    result = validate_record(merged)
    status = result["status"]
    record = result.get("record") or merged
    state.record = dict(record)          # the validated record is the conversation state
    state.errors = result.get("errors", [])
    pid = record.get("point_id", "this point")

    if status == "ERROR":
        return _out(replies.outage(), replies.FAILED, dict(state.record))
    if status == "NEEDS_INFO":
        return _out(replies.ask_missing(pid, record.get("point_type"), result["missing_fields"]),
                    replies.NEEDS_INFO, dict(state.record))
    if status == "FLAGGED":
        return _out(replies.flagged(explain(result), [e.get("field") for e in state.errors]),
                    replies.FLAGGED, dict(state.record))
    # ACCEPTED: say SUCCESS only if the save really happened
    if db.save_point(record, "ACCEPTED", []):
        done = dict(state.record)
        state.clear_record()
        return _out(replies.saved(pid), replies.SUCCESS, done)
    return _out(replies.not_saved(pid), replies.FAILED, dict(state.record))


def _lookup(state, query: str) -> dict:
    matches = db.find_points(query)
    if not matches:
        return _out(f"I could not find a saved point matching '{query}'.", replies.INFO, dict(state.record))
    rows = [_as_dict(m) for m in matches]
    if len(rows) > 1:
        ids = ", ".join(str(r.get("point_id")) for r in rows)
        return _out(f"Did you mean one of these: {ids}?", replies.INFO, dict(state.record))
    r = rows[0]
    keys = ["point_id", "project_id", "point_type", "coord_system", "elevation",
            "observed_at", "status"]
    detail = ", ".join(f"{k}: {r[k]}" for k in keys if r.get(k) not in (None, ""))
    return _out(f"{detail}", replies.INFO, dict(state.record))


def _why(state, ref: str | None) -> dict:
    matches = db.find_points(ref or "")
    if not matches:
        return _out("Which point do you mean? I could not find it.", replies.INFO, dict(state.record))
    pid = _as_dict(matches[0]).get("point_id")
    log = db.get_validation_log(pid)
    if not log:
        return _out(f"There is no validation problem recorded for {pid}.", replies.INFO, dict(state.record))
    reasons = "; ".join(str(_as_dict(e).get("message") or _as_dict(e).get("rule")) for e in log)
    return _out(f"{pid} was flagged because: {reasons}", replies.INFO, dict(state.record))


def _send_for_review(state) -> dict:
    if not state.record or not state.errors:
        return _out("There is no flagged record to send for review.", replies.INFO, dict(state.record))
    pid = state.record.get("point_id", "this point")
    if db.save_point(state.record, "PENDING_APPROVAL", state.errors):
        done = dict(state.record)
        state.clear_record()
        return _out(f"{replies.PENDING}: {pid} sent to reviewer.", replies.PENDING, done)
    return _out(f"{replies.FAILED}: {pid} could not be sent for review. Nothing was saved.",
                replies.FAILED, dict(state.record))


_REVIEW_STATUS = {"review_approve": "ACCEPTED", "review_reject": "REJECTED", "review_hold": "ON_HOLD"}


def _review(state, intent: str, ref: str | None, note: str | None) -> dict:
    matches = db.find_points(ref or "")
    if not matches:
        return _out("Which point is this decision for? I could not find it.", replies.INFO, dict(state.record))
    pid = _as_dict(matches[0]).get("point_id")
    new_status = _REVIEW_STATUS[intent]
    if db.update_status(pid, new_status, note=note or ""):
        return _out(f"{replies.SUCCESS}: {pid} status changed to {new_status}.",
                    replies.SUCCESS, dict(state.record))
    return _out(f"{replies.FAILED}: could not change the status of {pid}.", replies.FAILED, dict(state.record))


def _as_dict(row) -> dict:
    if isinstance(row, dict):
        return row
    if isinstance(row, str):
        return {"point_id": row}
    try:
        return dict(row)           # sqlite3.Row
    except (TypeError, ValueError):
        return {"point_id": str(row)}
