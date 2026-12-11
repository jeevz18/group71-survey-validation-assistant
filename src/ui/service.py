"""Thin Streamlit adapter for the shared dialogue manager."""

from __future__ import annotations

from datetime import datetime
from typing import Callable
from uuid import uuid4

from src import clock
from src.api.client import ApiClient
from src.dialogue.manager import handle_message
from src.dialogue.state import clear_session, get_session


class ChatService:
    def __init__(
        self,
        api: ApiClient,
        now: Callable[[], datetime] | None = None,
        session_id: str | None = None,
    ):
        self.api = api
        self.now = now or clock.now
        self.session_id = session_id or uuid4().hex

    @property
    def session(self):
        return get_session(self.session_id)

    def send(self, text: str) -> str:
        result = handle_message(
            self.session_id,
            text,
            now=self.now(),
            api=self.api,
        )
        return result["reply"]

    def reset(self) -> None:
        clear_session(self.session_id)
        self.session_id = uuid4().hex
