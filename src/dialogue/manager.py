"""Dialogue manager: extract user intent, call the backend, and maintain context."""

import os
import re
from datetime import datetime

from src import clock
from src.api.client import ApiClient, format_reply
from src.dialogue import extractor, llm, replies
from src.dialogue.state import get_session

DEFAULT_SURVEYOR = None   # set e.g. "S-03" to skip asking; None = the user must state it
DEFAULT_API_URL = "http://127.0.0.1:8000"


def _now() -> datetime:
    """Current time; set DIALOGUE_NOW=2026-12-05T12:00:00 for repeatable tests."""
    fixed = os.environ.get("DIALOGUE_NOW")
    return datetime.fromisoformat(fixed) if fixed else clock.now()


def _out(reply: str, label: str, record: dict) -> dict:
    return {"reply": reply, "status_label": label, "record": record}


def handle_message(
    session_id: str,
    text: str,
    now: datetime | None = None,
    api: ApiClient | None = None,
) -> dict:
    """Process one user message and return its reply, label, and current record."""
    state = get_session(session_id)
    if api is None:
        api = ApiClient(os.getenv("SURVEY_API_URL", DEFAULT_API_URL))
    if DEFAULT_SURVEYOR and not state.surveyor:
        state.surveyor = DEFAULT_SURVEYOR

    if state.awaiting_review_confirmation:
        return _confirm_review(state, text, api)

    try:
        extracted = extractor.extract(text, now or _now())
    except llm.LLMError:
        return _out(replies.llm_down(), replies.FAILED, dict(state.record))

    return _dispatch(state, extracted, text, api)


def _dispatch(state, extracted: dict, text: str, api: ApiClient) -> dict:
    intent = extracted["intent"]
    if intent == "record":
        return _record_turn(state, extracted["fields"], api)
    if intent == "check_only":
        return _record_turn(state, extracted["fields"], api, dry_run=True)  
    if intent == "lookup":
        return _lookup(state, extracted["point_ref"] or text, api)
    if intent == "why_flagged":
        return _why(state, extracted["point_ref"], api)
    if intent == "send_for_review":
        return _send_for_review(state)
    if intent in ("review_approve", "review_reject", "review_hold"):
        return _review(state, intent, extracted["point_ref"], extracted["note"], api)
    return _out(f"{replies.INFO}: {replies.HELP}", replies.INFO, dict(state.record))


def _record_turn(state, fields: dict, api: ApiClient, dry_run: bool = False) -> dict:
    merged = state.merge(fields)
    if not merged:
        return _out(replies.HELP, replies.INFO, {})

    result = api.simulate(merged) if dry_run else api.submit(merged)
    status = result.get("validation_status")
    record = result.get("record") or merged
    state.record = dict(record)
    state.errors = list(result.get("errors") or [])
    state.validation_status = status

    if status == "ACCEPTED" and result.get("label") == replies.SUCCESS:
        completed_record = dict(state.record)
        state.clear_record()
        return _out(
            f"{format_reply(result)} Would you like to check another point?",
            replies.SUCCESS,
            completed_record,
        )

    if status == "NEEDS_INFO":
        missing_fields = result.get("missing_fields") or []
        if missing_fields:
            field_name = str(missing_fields[0]).replace("_", " ")
            return _out(
                f"{format_reply(result)} What is the {field_name}?",
                replies.NEEDS_INFO,
                dict(state.record),
            )
        return _out(format_reply(result), replies.NEEDS_INFO, dict(state.record))

    if status == "FLAGGED":
        field_labels = {"utm_zone": "UTM zone"}
        fields_to_correct = [
            field_labels.get(
                str(error.get("field")),
                str(error.get("field", "")).replace("_", " "),
            )
            for error in state.errors
            if isinstance(error, dict) and error.get("field")
        ]
        if fields_to_correct:
            field_name = ", ".join(dict.fromkeys(fields_to_correct))
            return _out(
                f"{format_reply(result)} Please review and correct the flagged details: "
                f"{field_name}.",
                replies.FLAGGED,
                dict(state.record),
            )
        return _out(format_reply(result), replies.FLAGGED, dict(state.record))

    label = result.get("label")
    reply = format_reply(result)
    if label == replies.SIMULATED:  # a dry run: keep the record so "save it" needs no repeating
        reply = f"{reply} {replies.NOT_SAVED_HINT}"
    return _out(reply, label or replies.INFO, dict(state.record))


def _describe_point(row: dict) -> str:
    """One readable line of the main details of a saved point."""
    keys = ["point_type", "coord_system", "project_id", "elevation", "observed_at", "status"]
    parts = [f"{k.replace('_', ' ')}: {row[k]}" for k in keys if row.get(k) not in (None, "")]
    return "; ".join(parts)


def _lookup(state, query: str, api: ApiClient) -> dict:
    result = api.search(query)
    reply = format_reply(result)
    rows = result.get("data") if isinstance(result.get("data"), list) else []
    if len(rows) == 1 and isinstance(rows[0], dict):
        details = _describe_point(rows[0])
        if details:
            reply = f"{reply} {details}."
    return _out(reply, result.get("label") or replies.INFO, dict(state.record))


def _why(state, point_ref: str | None, api: ApiClient) -> dict:
    if not point_ref:
        return _out(f"{replies.INFO}: Which point do you want to explain?", replies.INFO,
                    dict(state.record))

    result = api.point_log(point_ref)
    reply = format_reply(result)
    rows = result.get("data") if isinstance(result.get("data"), list) else []
    reasons = []
    for row in rows:
        if isinstance(row, dict):
            reason = str(row.get("message") or row.get("rule") or "")
            if reason and reason.casefold() not in reply.casefold():
                reasons.append(reason)
    if reasons:
        reply = f"{reply} {'; '.join(reasons)}".strip()
    return _out(reply, result.get("label") or replies.INFO, dict(state.record))


def _send_for_review(state) -> dict:
    if state.validation_status != "FLAGGED":
        return _out(f"{replies.INFO}: There is no flagged record to send for review.", replies.INFO,
                    dict(state.record))
    state.awaiting_review_confirmation = True
    point_id = state.record.get("point_id", "This record")
    return _out(
        f"{point_id} is flagged. Would you like me to send it for reviewer approval? "
        "Reply yes or no.",
        replies.INFO,
        dict(state.record),
    )


def _confirm_review(state, text: str, api: ApiClient) -> dict:
    answer = re.sub(r"[^a-z0-9\s]", "", text.casefold()).strip()
    if answer in {"yes", "y", "yes please", "yes send it", "send it", "confirm"}:
        state.awaiting_review_confirmation = False
        result = api.request_review(state.record)
        label = result.get("label")
        if label in (replies.PENDING, replies.SUCCESS):
            completed_record = dict(result.get("record") or state.record)
            state.clear_record()
            return _out(format_reply(result), label, completed_record)
        return _out(format_reply(result), label or replies.FAILED, dict(state.record))

    if answer in {
        "no", "n", "no thanks", "do not send", "dont send", "no do not send it",
        "no dont send it", "cancel",
    }:
        state.awaiting_review_confirmation = False
        return _out(
            f"{replies.INFO}: I did not send the record for review. Nothing was changed.",
            replies.INFO,
            dict(state.record),
        )

    return _out(
        "Please answer yes or no. Should I send the flagged record for review?",
        replies.INFO,
        dict(state.record),
    )


def _review(state, intent: str, point_ref: str | None, note: str | None, api: ApiClient) -> dict:
    if not point_ref:
        return _out(f"{replies.FAILED}: Which point should receive the review decision?",
                    replies.FAILED,
                    dict(state.record))
    action = intent.removeprefix("review_")
    result = api.review(action, str(point_ref), note)
    return _out(format_reply(result), result.get("label") or replies.INFO, dict(state.record))
