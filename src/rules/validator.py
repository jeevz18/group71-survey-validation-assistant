"""
Data and rules - Rule engine for survey field records.

Main entry point:  validate_record(record) -> result dict

The rule engine is deterministic: the same record always gives the same
result. The LLM never decides whether a record is valid; it
only turns the user's words into a record and calls this function.

Result format:
    {
        "point_id": "P-17",
        "status": "ACCEPTED" | "FLAGGED" | "NEEDS_INFO" | "ERROR",
        "errors": [ {"rule": ..., "field": ..., "message": ...}, ... ],
        "missing_fields": ["elevation", ...],
        "record": { ...the normalised record... }
    }

validate_record never raises: if the database cannot be read, it returns
status "ERROR" (rule DATABASE_UNAVAILABLE) and nothing is accepted.
"""

import sqlite3
from datetime import datetime

from src import clock
from src.data import db
from src.rules import config

TEXT_FIELDS = ["point_id", "project_id", "point_type", "coord_system",
               "observed_at", "surveyor", "instrument"]


# ---------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------
def _error(rule, field, message):
    return {"rule": rule, "field": field, "message": message}


def _is_blank(value):
    return value is None or (isinstance(value, str) and value.strip() == "")


def _to_number(value):
    """Return value as float, or None if it is not a number."""
    if isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _parse_timestamp(value):
    """
    Return a naive datetime in the survey time zone, or None if the text is not an ISO timestamp.
    Times with a timezone (e.g. '+05:30' or 'Z') are converted to the survey time zone,
    so they can be compared with 'now' and the project dates.
    """
    if isinstance(value, datetime):
        parsed = value
    else:
        try:
            parsed = datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
        except (TypeError, ValueError):
            return None
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(clock.TIMEZONE).replace(tzinfo=None)
    return parsed


def normalise_record(record):
    """
    Return a cleaned copy of the record, so small spelling differences from
    the chat / LLM do not cause false errors:
      ' p-17 ' -> 'P-17', 'prj-01' -> 'PRJ-01', 'Control' -> 'control',
      'wgs84' / 'EPSG:4326' -> 'WGS84', 'utm 43n' -> 'UTM', '' -> None.
    Anything that is not a dict is treated as an empty record.
    """
    if not isinstance(record, dict):
        return {}
    clean = dict(record)
    for field in TEXT_FIELDS:
        value = clean.get(field)
        if isinstance(value, str):
            clean[field] = value.strip() or None
    for field in ("point_id", "project_id"):
        if isinstance(clean.get(field), str):
            clean[field] = clean[field].upper()
    if isinstance(clean.get("point_type"), str):
        clean["point_type"] = clean["point_type"].lower()
    if isinstance(clean.get("coord_system"), str):
        key = " ".join(clean["coord_system"].upper().split())
        clean["coord_system"] = config.COORD_SYSTEM_ALIASES.get(key, clean["coord_system"])
    return clean


def _in_range(value, low_high):
    low, high = low_high
    return low <= value <= high


# ---------------------------------------------------------------------
# Individual rules - each returns a list of errors (empty = passed)
# ---------------------------------------------------------------------
def check_required_fields(record, db_path=None):
    """MISSING_FIELD: base fields, coordinate fields and type-specific fields."""
    required = list(config.BASE_REQUIRED_FIELDS)

    system = record.get("coord_system")
    if system in config.COORD_FIELDS:
        required += config.COORD_FIELDS[system]

    point_type = record.get("point_type")
    if point_type:
        required += db.get_required_fields(point_type, db_path=db_path)

    missing = []
    for field in required:
        if field not in missing and _is_blank(record.get(field)):
            missing.append(field)
    return [_error("MISSING_FIELD", f, f"Required field '{f}' is missing") for f in missing]


def check_point_type(record):
    """UNKNOWN_POINT_TYPE: point type must be one we recognise."""
    point_type = record.get("point_type")
    if _is_blank(point_type) or point_type in config.POINT_TYPES:
        return []
    return [_error("UNKNOWN_POINT_TYPE", "point_type",
                   f"Point type '{point_type}' is not one of {config.POINT_TYPES}")]


def check_project_exists(record, project):
    """UNKNOWN_PROJECT: the project ID must exist."""
    project_id = record.get("project_id")
    if _is_blank(project_id) or project is not None:
        return []
    return [_error("UNKNOWN_PROJECT", "project_id", f"Project '{project_id}' does not exist")]


def check_duplicate(record, db_path=None):
    """
    DUPLICATE_ID: point ID must not already be saved as ACCEPTED,
    PENDING_APPROVAL or ON_HOLD. A point saved as FLAGGED / NEEDS_INFO /
    REJECTED may be resubmitted with corrections.
    """
    point_id = record.get("point_id")
    if _is_blank(point_id):
        return []
    existing = db.get_point(point_id, db_path=db_path)
    if existing is None or existing["status"] not in config.BLOCKING_STATUSES:
        return []
    return [_error("DUPLICATE_ID", "point_id",
                   f"Point '{point_id}' has already been recorded ({existing['status']})")]


def check_coord_system(record, project):
    """UNSUPPORTED_COORD_SYSTEM and project coordinate-system/UTM-zone consistency."""
    system = record.get("coord_system")
    if _is_blank(system):
        return []
    if system not in config.SUPPORTED_COORD_SYSTEMS:
        return [_error("UNSUPPORTED_COORD_SYSTEM", "coord_system",
                       f"Coordinate system '{system}' is not supported "
                       f"(use {' or '.join(config.SUPPORTED_COORD_SYSTEMS)})")]
    if project and system != project["coord_system"]:
        return [_error("COORD_SYSTEM_MISMATCH", "coord_system",
                       f"Project {project['project_id']} uses {project['coord_system']}, "
                       f"but this record is in {system}")]
    if system == "UTM" and project and project.get("utm_zone") is not None:
        record_zone = _to_number(record.get("utm_zone"))
        project_zone = _to_number(project["utm_zone"])
        if record_zone is not None and project_zone is not None and record_zone != project_zone:
            return [_error("COORD_SYSTEM_MISMATCH", "utm_zone",
                           f"Project {project['project_id']} uses UTM zone {project_zone:g}, "
                           f"but this record uses zone {record_zone:g}")]
    return []


def check_coordinates(record):
    """INVALID_COORDINATES: values must be numbers inside valid ranges."""
    system = record.get("coord_system")
    errors = []

    if system == "WGS84":
        checks = [("lat", config.WGS84_LAT_RANGE), ("lon", config.WGS84_LON_RANGE)]
    elif system == "UTM":
        checks = [("easting", config.UTM_EASTING_RANGE),
                  ("northing", config.UTM_NORTHING_RANGE),
                  ("utm_zone", config.UTM_ZONE_RANGE)]
    else:
        return []

    for field, valid_range in checks:
        raw = record.get(field)
        if _is_blank(raw):
            continue                      # already reported as MISSING_FIELD
        value = _to_number(raw)
        if value is None or not _in_range(value, valid_range):
            errors.append(_error("INVALID_COORDINATES", field,
                                 f"{field} = {raw} is outside the valid range "
                                 f"{valid_range[0]} to {valid_range[1]}"))
    return errors


def check_inside_site(record, project):
    """OUTSIDE_SITE: point must lie inside the project's boundary box."""
    if not project or record.get("coord_system") != project["coord_system"]:
        return []

    if project["coord_system"] == "WGS84":
        x, y = _to_number(record.get("lon")), _to_number(record.get("lat"))
    else:
        x, y = _to_number(record.get("easting")), _to_number(record.get("northing"))
    if x is None or y is None:
        return []

    inside = project["min_x"] <= x <= project["max_x"] and project["min_y"] <= y <= project["max_y"]
    if inside:
        return []
    return [_error("OUTSIDE_SITE", "coordinates",
                   f"Point lies outside the site boundary of {project['project_id']} "
                   f"({project['site_name']})")]


def check_timestamp(record, project, now):
    """INVALID_TIMESTAMP, FUTURE_TIMESTAMP and OUTSIDE_PROJECT_DATES."""
    raw = record.get("observed_at")
    if _is_blank(raw):
        return []

    observed = _parse_timestamp(raw)
    if observed is None:
        return [_error("INVALID_TIMESTAMP", "observed_at",
                       f"'{raw}' is not a valid timestamp (expected e.g. 2026-12-05T10:32:00)")]

    if observed > now:
        return [_error("FUTURE_TIMESTAMP", "observed_at",
                       f"Observation time {observed.isoformat()} is in the future")]

    if project:
        start = datetime.fromisoformat(project["start_date"])
        end = datetime.fromisoformat(project["end_date"]).replace(hour=23, minute=59, second=59)
        if not (start <= observed <= end):
            return [_error("OUTSIDE_PROJECT_DATES", "observed_at",
                           f"Observation date {observed.date()} is outside project dates "
                           f"{project['start_date']} to {project['end_date']}")]
    return []


def check_elevation(record):
    """ELEVATION_RANGE: elevation must be a plausible number."""
    raw = record.get("elevation")
    if _is_blank(raw):
        return []
    value = _to_number(raw)
    if value is None or not _in_range(value, config.ELEVATION_RANGE_M):
        low, high = config.ELEVATION_RANGE_M
        return [_error("ELEVATION_RANGE", "elevation",
                       f"Elevation {raw} m is outside the plausible range {low} to {high} m")]
    return []


# ---------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------
def validate_record(record, db_path=None, now=None):
    """
    Run every rule on one record and return the combined result.

    Parameters
    ----------
    record  : dict with the fields of one survey point
    db_path : optional path to the SQLite database (tests use a temp DB)
    now     : optional 'current time' (tests fix it so results are repeatable)
    """
    now = now or clock.now()
    record = normalise_record(record)
    try:
        return _run_rules(record, db_path, now)
    except (db.DatabaseUnavailable, sqlite3.Error) as exc:
        return {
            "point_id": record.get("point_id"),
            "status": config.STATUS_ERROR,
            "errors": [_error("DATABASE_UNAVAILABLE", None,
                              f"The record could not be checked: {exc}")],
            "missing_fields": [],
            "record": record,
        }


def _run_rules(record, db_path, now):
    project = None
    if not _is_blank(record.get("project_id")):
        project = db.get_project(record["project_id"], db_path=db_path)

    missing_errors = check_required_fields(record, db_path=db_path)

    coordinate_errors = check_coordinates(record)
    # Only check the site boundary when the coordinates themselves are valid,
    # otherwise one bad value would be reported twice.
    site_errors = [] if coordinate_errors else check_inside_site(record, project)

    rule_errors = (
        check_point_type(record)
        + check_project_exists(record, project)
        + check_duplicate(record, db_path=db_path)
        + check_coord_system(record, project)
        + coordinate_errors
        + site_errors
        + check_timestamp(record, project, now)
        + check_elevation(record)
    )

    if rule_errors:
        status = config.STATUS_FLAGGED
    elif missing_errors:
        status = config.STATUS_NEEDS_INFO
    else:
        status = config.STATUS_ACCEPTED

    return {
        "point_id": record.get("point_id"),
        "status": status,
        "errors": missing_errors + rule_errors,
        "missing_fields": [e["field"] for e in missing_errors],
        "record": record,
    }


def explain(result):
    """Turn a validation result into one plain-English sentence (handy for the dialogue manager and backend)."""
    pid = result.get("point_id") or "This record"
    if result["status"] == config.STATUS_ACCEPTED:
        return f"{pid} passed all checks."
    if result["status"] == config.STATUS_ERROR:
        return f"{pid} could not be checked because the survey database is unavailable. Nothing was saved."
    if result["status"] == config.STATUS_NEEDS_INFO:
        return f"{pid} is missing: {', '.join(result['missing_fields'])}."
    reasons = "; ".join(e["message"] for e in result["errors"])
    return f"{pid} was flagged: {reasons}."
