"""Module 3 - request_review action: send a flagged record to a reviewer."""

from src.data import db
from src.rules import config

from .labels import Label, label_for_write
from .reviewable import blocking_reason
from .validate import validate

DUPLICATE_RULE = "DUPLICATE_ID"  # rule name from Member 2's engine


def _duplicate_reason(errors):
    """The engine's own message if the point already exists, else None."""
    return next((err["message"] for err in errors if err["rule"] == DUPLICATE_RULE), None)


def request_review(record, db_path=None, now=None):
    """
    Save a FLAGGED record as PENDING_APPROVAL so a reviewer can decide.

    Call this only after the user agreed to it. The label is PENDING APPROVAL
    only if the write was confirmed. Any other validation outcome is returned
    untouched and nothing is saved: NEEDS_INFO and ERROR have nothing to
    review yet, and an ACCEPTED record should go through submit() instead.
    A point that already exists (DUPLICATE_ID) is FAILED with the engine's
    reason, and no write is attempted. So is a record with missing or
    unreadable data: a reviewer can only judge what can be read.
    """
    result = validate(record, db_path=db_path, now=now)
    if result.validation_status == config.STATUS_ACCEPTED:
        # A clean record needs no reviewer: reword the message, then fall through to the guard below.
        result.message = f"{result.point_id} passed all checks, so it needs no review. Submit it instead."
        return result
    if result.validation_status != config.STATUS_FLAGGED:
            return result  # only FLAGGED records can go to a reviewer

    # A point that already exists cannot be sent again. Say why, and skip the pointless write.
    reason = _duplicate_reason(result.errors)
    if reason:
        result.label = Label.FAILED
        result.message = f"{result.point_id} cannot be sent for review: {reason}. Nothing was saved."
        return result

    # A reviewer judges plausibility: missing or unreadable data has to be fixed first.
    reason = blocking_reason(result)
    if reason:
        result.label = Label.FAILED
        name = result.point_id or "This record"
        result.message = f"{name} cannot be sent for review: {reason}. Please correct it first. Nothing was saved."
        return result
    
    # Save as PENDING_APPROVAL together with the rule errors, so the reviewer sees why it was flagged.
    saved = db.save_point(result.record, config.STATUS_PENDING_APPROVAL,
                          errors=result.errors, db_path=db_path)
    result.label = label_for_write(saved, Label.PENDING_APPROVAL)
    result.message = (f"{result.point_id} was sent to a reviewer for approval." if saved
                      else f"{result.point_id} could not be sent for review. Nothing was saved.")
    return result
