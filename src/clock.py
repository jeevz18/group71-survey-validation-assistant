import os
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

DEFAULT_TIMEZONE = "Asia/Kolkata"
TIMEZONE_NAME = os.getenv("SURVEY_TIMEZONE", DEFAULT_TIMEZONE)

def _load(name):
    try:
        return ZoneInfo(name)
    except ZoneInfoNotFoundError:
        if name == DEFAULT_TIMEZONE:  # no tz database (e.g. Windows): India has no daylight saving
            return timezone(timedelta(hours=5, minutes=30), "IST")
        raise

TIMEZONE = _load(TIMEZONE_NAME)

def now():
    """Current wall-clock time in the survey time zone, as a naive datetime."""
    return datetime.now(TIMEZONE).replace(tzinfo=None)
