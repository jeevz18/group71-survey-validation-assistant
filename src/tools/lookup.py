"""Module 3 - read-only lookups. They answer from the database, never from guesswork."""

from functools import wraps

from src.data import db
from src.rules import config

from .ids import clean_point_id
from .labels import Label
from .result import ActionResult


def _fail_on_outage(lookup):
    """
    Decorator for the read-only lookups below: an outage becomes a FAILED reply.

    The database read helpers raise DatabaseUnavailable. Catching it in one
    place keeps each lookup free of try/except (DRY) and means the API never
    sees an exception from a lookup.
    """
    """A database outage becomes a FAILED reply instead of an exception."""
    @wraps(lookup) # keep the lookup's own name and docstring
    def wrapper(key, db_path=None):
        """Run the lookup; turn DatabaseUnavailable into FAILED."""
        try:
            return lookup(key, db_path)
        except db.DatabaseUnavailable:
            return ActionResult(Label.FAILED, "The survey database is unavailable.")
    return wrapper


def _same_id(text, point_id):
    """'P71', 'p-71' and 'P-71' all name the same point."""
    def squash(value):
        """Upper-case and drop hyphens and spaces, so spelling differences vanish."""
        return value.upper().replace("-", "").replace(" ", "")
    return squash(text) == squash(point_id)


# Lookups never write, so no label: label is only set for FAILED.
@_fail_on_outage
def get_point(point_id, db_path=None):
    """Show one saved point."""
    point_id = clean_point_id(point_id)
    point = db.get_point(point_id, db_path=db_path)
    if point is None:
        return ActionResult(None, f"{point_id} was not found.", point_id=point_id)
    message = f"{point_id} is a {point['point_type']} point in {point['project_id']}, status {point['status']}."
    return ActionResult(None, message, point_id=point_id, data=point)


@_fail_on_outage
def search_points(text, db_path=None):
    """Find points for an unclear ID such as 'P71'. Ask the user when it is not certain."""
    matches = db.find_points(text, db_path=db_path)
    ids = [match["point_id"] for match in matches]
    # Three cases: nothing found, one exact match (state it), or a guess (ask the user).
    if not matches:
        return ActionResult(None, f"No point matches '{text}'.", data=[])
    if len(ids) == 1 and _same_id(text, ids[0]): # exact match is a fact, anything else a question
        return ActionResult(None, f"Found {ids[0]}.", point_id=ids[0], data=matches)
    options = " or ".join(ids)
    return ActionResult(None, f"Did you mean {options}?", data=matches)


@_fail_on_outage
def point_log(point_id, db_path=None):
    """Why was this point flagged? Answers from the validation log."""
    point_id = clean_point_id(point_id)
    point = db.get_point(point_id, db_path=db_path)
    if point is None:
        return ActionResult(None, f"{point_id} was not found.", point_id=point_id)
    # Answer from the validation log, never from the LLM: the reason is stored fact.
    log = db.get_validation_log(point_id, db_path=db_path)
    if not log:
        return ActionResult(None, f"No problems were logged for {point_id}.", point_id=point_id, data=[])
    reasons = "; ".join(entry["message"] for entry in log).rstrip(".")  # a reviewer's note may end in one
    if point["status"] == config.STATUS_ACCEPTED:
        # Accepted now: the logged failures are history (corrected, or waived by a reviewer).
        return ActionResult(None, f"{point_id} is {point['status']} now. Earlier log: {reasons}.",
                            point_id=point_id, data=log)
    return ActionResult(None, f"{point_id} log: {reasons}.", point_id=point_id, data=log)