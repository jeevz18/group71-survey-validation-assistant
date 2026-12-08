"""Conversation state (context memory) for one chat session."""

from dataclasses import dataclass, field


@dataclass
class SessionState:
    surveyor: str | None = None                  # remembered for the whole session
    record: dict = field(default_factory=dict)   # the record being built or corrected
    errors: list = field(default_factory=list)   # last rule errors, if flagged
    validation_status: str | None = None
    awaiting_review_confirmation: bool = False

    def merge(self, new_fields: dict) -> dict:
        """Merge newly extracted fields into the current record and return it."""
        new = {k: v for k, v in new_fields.items() if v not in (None, "")}

        # A different point ID means the user has started a new record.
        old_id = str(self.record.get("point_id", "")).strip().upper()
        new_id = str(new.get("point_id", "")).strip().upper()
        if old_id and new_id and old_id != new_id:
            self.clear_record()

        self.record.update(new)

        if "surveyor" in new:
            self.surveyor = new["surveyor"]
        elif self.surveyor and self.record:
            self.record.setdefault("surveyor", self.surveyor)

        return dict(self.record)

    def clear_record(self) -> None:
        """Forget the current record but keep the surveyor."""
        self.record = {}
        self.errors = []
        self.validation_status = None
        self.awaiting_review_confirmation = False


_sessions: dict[str, SessionState] = {}


def get_session(session_id: str) -> SessionState:
    """Return the state for a session, creating it on first use."""
    return _sessions.setdefault(session_id, SessionState())


def clear_session(session_id: str) -> None:
    """Remove a conversation when its UI session is reset."""
    _sessions.pop(session_id, None)
