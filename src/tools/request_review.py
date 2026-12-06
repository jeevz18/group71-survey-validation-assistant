"""Module 3 - request_review action: send a flagged record to a reviewer."""

from src.data import db
from src.rules import config

from .labels import Label, label_for_write
from .validate import validate


def request_review(record, db_path=None, now=None):
    """
    Save a FLAGGED record as PENDING_APPROVAL so a reviewer can decide.

    Call this only after the user agreed to it. The label is PENDING_APPROVAL
    only if the write was confirmed. Any other validation outcome is returned
    untouched and nothing is saved: NEEDS_INFO and ERROR have nothing to
    review yet, and an ACCEPTED record should go through submit() instead.
    """
    result = validate(record, db_path=db_path, now=now)
    if result.validation_status == config.STATUS_ACCEPTED:
        result.message = f"{result.point_id} passed all checks, so it needs no review. Submit it instead."
        return result
    if result.validation_status != config.STATUS_FLAGGED:
        return result

    saved = db.save_point(result.record, config.STATUS_PENDING_APPROVAL,
                          errors=result.errors, db_path=db_path)
    result.label = label_for_write(saved, Label.PENDING_APPROVAL)
    result.message = (f"{result.point_id} was sent to a reviewer for approval." if saved
                      else f"{result.point_id} could not be sent for review. Nothing was saved.")
    return result # only FLAGGED records can go to a reviewer
