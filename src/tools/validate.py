"""Module 3 - validate action: check a record with the rule engine, write
nothing."""

from src.rules import config
from src.rules.validator import explain, validate_record

from .labels import Label
from .result import ActionResult


def validate(record, db_path=None, now=None):
    """
    Check one record and return an ActionResult.

    No label means nothing was done: the dialogue manager decides what
    comes next. Only a database outage gets FAILED. Nothing is ever saved here.
    """
    # Member 2's engine does the checking; this layer only translates its dict.
    outcome = validate_record(record, db_path=db_path, now=now)
    failed = outcome["status"] == config.STATUS_ERROR  # the only outcome that is FAILED
    return ActionResult(
        label=Label.FAILED if failed else None, # None: validating is not an action taken
        message=explain(outcome), # the engine's own plain-English wording
        point_id=outcome["point_id"],
        validation_status=outcome["status"],
        errors=outcome["errors"],
        missing_fields=outcome["missing_fields"],
        record=outcome["record"], # cleaned copy: the caller merges the next answer into it
    )
