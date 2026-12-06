"""Module 3 - simulate action: a dry run of submit that never writes."""

from src.rules import config

from .labels import Label
from .validate import validate


def simulate(record, db_path=None, now=None):
    """
    Show what submit() would do, without saving anything.

    Same replies as validate(), except a record that passes every rule is
    labelled SIMULATED so nobody mistakes it for a real save.
    """
    result = validate(record, db_path=db_path, now=now) # validate() never writes
    if result.validation_status == config.STATUS_ACCEPTED:
        # Only a pass is relabelled. Problems (NEEDS_INFO, FLAGGED) read exactly as in submit().
        result.label = Label.SIMULATED
        result.message = f"{result.point_id} passed all checks. Dry run only, so it would be saved."
    return result
