"""LLM access. Provider is chosen with LLM_PROVIDER in .env: 'gemini' (default) or 'fake'.

Settings are recorded here for the report (reproducibility).
"""

import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

TEMPERATURE = 0.0
MAX_OUTPUT_TOKENS = 512
DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"   # change with GEMINI_MODEL in .env
TIMEOUT_SECONDS = 20
ATTEMPTS = 3              # tries per call before the bot reports FAILED
RETRY_WAIT_SECONDS = 1.5


class LLMError(Exception):
    """The language model could not be reached or gave an unusable answer."""


def load_env(path: str = ".env") -> None:
    """Read KEY=VALUE lines from .env into os.environ (existing variables win)."""
    p = Path(path)
    if not p.exists():
        return
    for line in p.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def provider() -> str:
    load_env()
    return os.environ.get("LLM_PROVIDER", "gemini").lower()


def settings() -> dict:
    """The exact settings to quote in the report."""
    return {
        "provider": provider(),
        "model": os.environ.get("GEMINI_MODEL", DEFAULT_GEMINI_MODEL),
        "temperature": TEMPERATURE,
        "max_output_tokens": MAX_OUTPUT_TOKENS,
    }


def complete_json(system_prompt: str, user_text: str) -> str:
    """Send a prompt to Gemini and return the raw JSON text it answers with."""
    load_env()
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise LLMError("GEMINI_API_KEY is not set in .env")
    model = os.environ.get("GEMINI_MODEL", DEFAULT_GEMINI_MODEL)
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_text}]}],
        "generationConfig": {
            "temperature": TEMPERATURE,
            "maxOutputTokens": MAX_OUTPUT_TOKENS,
            "responseMimeType": "application/json",
        },
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": key},
        method="POST",
    )
    last_exc = None
    for attempt in range(ATTEMPTS):
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            return data["candidates"][0]["content"]["parts"][0]["text"]
        except (urllib.error.URLError, TimeoutError, KeyError, IndexError, ValueError) as exc:
            last_exc = exc          # transient errors (429, 503, timeout) get another try
            if attempt < ATTEMPTS - 1:
                time.sleep(RETRY_WAIT_SECONDS)
    detail = ""
    if hasattr(last_exc, "read"):
        try:
            detail = last_exc.read().decode("utf-8", "replace")[:300]
        except Exception:
            pass
    print(f"[llm] call failed after {ATTEMPTS} tries: {type(last_exc).__name__} {last_exc} {detail}", file=sys.stderr)
    raise LLMError(f"LLM call failed: {type(last_exc).__name__}") from last_exc
