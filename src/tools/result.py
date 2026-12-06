"""Module 3 - the one reply shape every action returns."""

from dataclasses import dataclass, field
from typing import Any, Optional

from .labels import Label


@dataclass
class ActionResult:
    """
    What every action and every endpoint returns, success or failure.

    One shape means the dialogue manager and the UI need no special cases.
    A fresh instance is built per call: the list fields use default_factory,
    so two results never share the same list object.

    The usual reading:
      label is None + NEEDS_INFO -> ask for missing_fields
      label is None + FLAGGED    -> explain errors, ask for a correction
      label is SUCCESS           -> the database confirmed the write
      label is FAILED            -> nothing was saved or changed
    """
    label: Optional[Label]          # None = no action was taken
    message: str                    # plain English, without the label word
    point_id: Optional[str] = None
    validation_status: Optional[str] = None  # ACCEPTED / FLAGGED / NEEDS_INFO / ERROR
    errors: list = field(default_factory=list)
    missing_fields: list = field(default_factory=list)
    record: Optional[dict] = None   # cleaned record: keep as conversation state
    data: Any = None                # payload for read-only actions
