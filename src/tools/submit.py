"""Module 3 - submit action: validate a record, then save it only if it passed."""

from src.data import db
from src.rules import config

from .labels import label_for_write
from .validate import validate


def submit(record, db_path=None, now=None):
    """
    Save a record if, and only if, every rule passed.

    Anything short of ACCEPTED comes back as the plain validate() result,
    so the dialogue manager can ask or explain. SUCCESS is only claimed
    when save_point really returned True.
    """
    result = validate(record, db_path=db_path, now=now)
    if result.validation_status != config.STATUS_ACCEPTED:
        return result  # nothing is saved for NEEDS_INFO, FLAGGED or ERROR

    saved = db.save_point(result.record, config.STATUS_ACCEPTED, db_path=db_path)
    result.label = label_for_write(saved) # label follows the write, not the validation
    result.message = (f"{result.point_id} passed all checks and was saved." if saved else f"{result.point_id} passed all checks but could not be saved. Nothing was saved.")
    return result
