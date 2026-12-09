"""Module 3 - what a reviewer can take on.

A reviewer judges unusual but readable values (outside the site, odd
elevation). Missing or unreadable data cannot be judged: fix it first.
"""

import math

NUMBER_FIELDS = ("lat", "lon", "easting", "northing", "utm_zone", "elevation")
# A failure here means the value cannot be read or stored, so it cannot be waived.
UNREADABLE_RULES = ("INVALID_COORDINATES", "INVALID_TIMESTAMP")


def _is_number(value):
    """True for 12.5 or '12.5' (SQLite stores numeric text as a number). False for 'abc', 'nan', True."""
    if isinstance(value, bool):
        return False
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def _not_numbers(record):
    """Number fields holding something unreadable. The engine files a text elevation under ELEVATION_RANGE."""
    return [name for name in NUMBER_FIELDS
            if record.get(name) is not None and not _is_number(record[name])]


def blocking_reason(result):
    """Plain-English reason a reviewer cannot take this record yet, or None."""
    if result.missing_fields:
        return f"required details are missing ({', '.join(result.missing_fields)})"
    bad = _not_numbers(result.record or {})
    if bad:
        return f"{', '.join(bad)} must be a number"
    unreadable = [err["message"] for err in result.errors if err["rule"] in UNREADABLE_RULES]
    return "; ".join(unreadable) or None