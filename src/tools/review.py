"""Backend - reviewer actions: approve, hold or reject a point sent for review."""

from src.data import db
from src.rules import config

from .ids import clean_point_id
from .labels import Label, label_for_write
from .result import ActionResult
from .reviewable import blocking_reason
from .validate import validate

REVIEWABLE = (config.STATUS_PENDING_APPROVAL, config.STATUS_ON_HOLD)   # still open to a decision


def _failed(point_id, message):
    """One FAILED reply for every way a reviewer action can go wrong. Nothing was changed."""
    return ActionResult(Label.FAILED, f"{message} Nothing was changed.", point_id=point_id)

def _unapprovable_reason(point, db_path):
    """Re-read the stored point: it may predate request_review's check. None means fine."""
    result = validate({col: point.get(col) for col in db.POINT_COLUMNS}, db_path=db_path)
    if result.validation_status == config.STATUS_ERROR:
        return "the survey database could not be read"
    return blocking_reason(result)  # DUPLICATE_ID is ignored: the point is its own twin

def _accepted_flags(point_id, db_path):
    """Rules logged when the point was sent for review: what an approval accepts."""
    try:
        log = db.get_validation_log(point_id, db_path=db_path)
    except db.DatabaseUnavailable:
        return []  # update_status reports the outage
    return sorted({row["rule"] for row in log if row["status"] == config.STATUS_PENDING_APPROVAL})

def _not_waiting(point_id, status):
    """One wording for a point that is no longer open to a decision."""
    return f"{point_id} is not waiting for review (status {status})."


def _why_not_updated(point_id, db_path):
    """The update did not apply: say so if another reviewer decided first, else the generic reason."""
    try:
        point = db.get_point(point_id, db_path=db_path)
    except db.DatabaseUnavailable:
        point = None
    if point and point["status"] not in REVIEWABLE:
        return _not_waiting(point_id, point["status"])
    return f"The status of {point_id} could not be updated."

def _decide(point_id, new_status, note, db_path):
    """Move a reviewable point to new_status. SUCCESS only if the update is confirmed."""
    point_id = clean_point_id(point_id)
    # Read first: an outage is reported as FAILED, not raised (reads do raise DatabaseUnavailable).
    try:
        point = db.get_point(point_id, db_path=db_path)
    except db.DatabaseUnavailable:
        return _failed(point_id, "The survey database is unavailable.")

    if point is None:
        return _failed(point_id, f"{point_id} was not found.")

    # Guard: a decision only makes sense on a point still waiting for one.
    if point["status"] not in REVIEWABLE:
        return _failed(point_id, _not_waiting(point_id, point["status"]))
    
    # Only approving makes data official: never accept what is missing or unreadable.
    if new_status == config.STATUS_ACCEPTED:
        reason = _unapprovable_reason(point, db_path)
        if reason:
            return _failed(point_id, f"{point_id} cannot be approved: {reason}.")
        if not (note or "").strip():  # no reason given: the audit log still says what was accepted
                flags = ", ".join(_accepted_flags(point_id, db_path))
                note = "no reason given" + (f"; accepted flags: {flags}" if flags else "")

    # update_status never raises; it returns False on failure, or if another reviewer decided first
    changed = db.update_status(point_id, new_status, note=note, db_path=db_path,
                               expected_statuses=REVIEWABLE)
    if not changed:
        return _failed(point_id, _why_not_updated(point_id, db_path))

    return ActionResult(
        label_for_write(changed),
        f"{point_id} status changed to {new_status}.",
        point_id=point_id,
    )


def approve(point_id, note=None, db_path=None):
    """Reviewer accepts the point."""
    return _decide(point_id, config.STATUS_ACCEPTED, note, db_path)


def hold(point_id, note=None, db_path=None):
    """Reviewer parks the point for later. It stays reviewable."""
    return _decide(point_id, config.STATUS_ON_HOLD, note, db_path)


def reject(point_id, note=None, db_path=None):
    """Reviewer rejects the point. A corrected record can be submitted again."""
    return _decide(point_id, config.STATUS_REJECTED, note, db_path)