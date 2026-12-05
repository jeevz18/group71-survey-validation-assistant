"""Module 3 - the one reply shape every action returns."""

from dataclasses import dataclass, field
from typing import Any, Optional

from .labels import Label


@dataclass
class ActionResult:
    label: Optional[Label]          # None = no action was taken
    message: str                    # plain English, without the label word
    point_id: Optional[str] = None
    validation_status: Optional[str] = None  # ACCEPTED / FLAGGED / NEEDS_INFO / ERROR
    errors: list = field(default_factory=list)
    missing_fields: list = field(default_factory=list)
    record: Optional[dict] = None   # cleaned record: keep as conversation state
    data: Any = None                # payload for read-only actions
