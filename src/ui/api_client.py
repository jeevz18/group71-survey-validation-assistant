"""Compatibility import for the shared FastAPI client."""

from src.api.client import ApiClient, EMPTY_RESULT, format_reply

__all__ = ["ApiClient", "EMPTY_RESULT", "format_reply"]
