"""HTTP client for the FastAPI backend."""

from __future__ import annotations

import json
from urllib import error, parse, request


EMPTY_RESULT = {
    "label": None,
    "message": "The backend did not return a reply.",
    "point_id": None,
    "validation_status": None,
    "errors": [],
    "missing_fields": [],
    "record": None,
    "data": None,
}


class ApiClient:
    def __init__(self, base_url: str = "http://127.0.0.1:8000", timeout: float = 5.0):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def health(self) -> dict:
        return self._send("GET", "/health")

    def submit(self, record: dict) -> dict:
        return self._send("POST", "/submit", {"record": record})

    def validate(self, record: dict) -> dict:
        return self._send("POST", "/validate", {"record": record})

    def simulate(self, record: dict) -> dict:
        return self._send("POST", "/simulate", {"record": record})

    def request_review(self, record: dict) -> dict:
        return self._send("POST", "/request-review", {"record": record})

    def search(self, text: str) -> dict:
        query = parse.urlencode({"text": text})
        return self._send("GET", f"/search?{query}")

    def point_log(self, point_id: str) -> dict:
        return self._send("GET", f"/points/{parse.quote(point_id)}/log")

    def review(self, action: str, point_id: str, note: str | None = None) -> dict:
        if action not in ("approve", "hold", "reject"):
            return dict(EMPTY_RESULT, label="FAILED", message=f"Unknown review action: {action}.")
        return self._send("POST", f"/{action}", {"point_id": point_id, "note": note})

    def _send(self, method: str, path: str, body: dict | None = None) -> dict:
        payload = None
        headers = {"Accept": "application/json"}
        if body is not None:
            payload = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"

        req = request.Request(
            f"{self.base_url}{path}",
            data=payload,
            headers=headers,
            method=method,
        )
        try:
            with request.urlopen(req, timeout=self.timeout) as response:
                data = json.loads(response.read().decode("utf-8"))
        except error.HTTPError as exc:
            try:
                data = json.loads(exc.read().decode("utf-8"))
            except (json.JSONDecodeError, UnicodeDecodeError):
                data = dict(EMPTY_RESULT)
                data.update({"label": "FAILED", "message": f"Backend returned HTTP {exc.code}."})
        except (error.URLError, TimeoutError, OSError):
            data = dict(EMPTY_RESULT)
            data.update({
                "label": "FAILED",
                "message": "The backend is unavailable. Nothing was saved.",
            })
        except json.JSONDecodeError:
            data = dict(EMPTY_RESULT)
            data.update({
                "label": "FAILED",
                "message": "The backend returned an invalid response.",
            })

        result = dict(EMPTY_RESULT)
        result.update(data if isinstance(data, dict) else {})
        return result


def format_reply(result: dict) -> str:
    """Use the same label-and-message display rule as the backend contract."""
    label = result.get("label")
    message = str(result.get("message") or "")
    return f"{label}: {message}" if label else message
