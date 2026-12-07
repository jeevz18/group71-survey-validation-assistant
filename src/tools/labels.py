"""Module 3 - status labels shown to the user for every action result."""

from enum import Enum


class Label(str, Enum):
    """
    The only four words the user ever sees as a result.

    Inheriting from str means a Label converts to plain JSON text as-is.
    A result with no label at all (None) means no action was taken: the
    bot is asking a question or explaining a problem.
    """
    SUCCESS = "SUCCESS"          # done, and the database confirmed it
    SIMULATED = "SIMULATED"      # dry run: checked only, nothing written
    FAILED = "FAILED"            # not done (outage, rejected write, bad request)
    PENDING_APPROVAL = "PENDING APPROVAL"  # saved, waiting for a reviewer


def label_for_write(saved, success_label=Label.SUCCESS):
    """
    Label for an action that writes to the database.
    The success label is only returned if the write really happened,
    so a failed save can never be reported as success.
    """
    return success_label if saved else Label.FAILED
