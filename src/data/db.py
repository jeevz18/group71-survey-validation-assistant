"""
Data and rules - Database helper functions.

Other modules (dialogue manager, backend, UI) should use ONLY these
functions to read or write survey data, never raw SQL. This keeps the
database design inside the rule engine.

Errors
- The read functions raise DatabaseUnavailable if the database file is
  missing, not seeded or broken, so an outage is never mistaken for
  "no such point".
- save_point() and update_status() never raise: they return False when
  nothing was written, so the backend can honestly report FAILED.
"""

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from src import clock
from src.rules import config

SCHEMA_FILE = Path(__file__).with_name("schema.sql")

# Columns of survey_points that come from a submitted record
POINT_COLUMNS = [
    "point_id", "project_id", "point_type", "coord_system",
    "lat", "lon", "easting", "northing", "utm_zone",
    "elevation", "observed_at", "surveyor", "instrument",
]


class DatabaseUnavailable(Exception):
    """The survey database is missing, not seeded, or cannot be used."""


# ---------------------------------------------------------------------
# Connection and setup
# ---------------------------------------------------------------------
def get_connection(db_path=None, create=False):
    """
    Open the SQLite database. Rows behave like dictionaries.

    The file is only created when create=True (used by init_db / seed).
    Otherwise a missing file raises DatabaseUnavailable instead of silently
    creating an empty database. The caller must close the connection;
    prefer open_db() which does that automatically.
    """
    if os.getenv(config.FORCE_DB_FAILURE_ENV) == "1":
        raise DatabaseUnavailable(
            f"Simulated database outage ({config.FORCE_DB_FAILURE_ENV}=1)")
    path = Path(db_path or config.DB_PATH)
    if create:
        path.parent.mkdir(parents=True, exist_ok=True)
    elif not path.exists():
        raise DatabaseUnavailable(
            f"Survey database not found at {path}. Run: python -m src.data.seed")
    try:
        conn = sqlite3.connect(str(path), timeout=5)
    except sqlite3.Error as exc:
        raise DatabaseUnavailable(f"Cannot open survey database at {path}: {exc}") from exc
    conn.row_factory = sqlite3.Row
    return conn


@contextmanager
def open_db(db_path=None, create=False):
    """Open the database, commit on success, roll back on error, always close."""
    conn = get_connection(db_path, create=create)
    try:
        with conn:                      # commit / rollback
            yield conn
    except sqlite3.OperationalError as exc:
        # e.g. "no such table": the file exists but was never seeded
        raise DatabaseUnavailable(f"Survey database is not usable: {exc}. "
                                  "Run: python -m src.data.seed") from exc
    finally:
        conn.close()


def init_db(db_path=None):
    """Create all tables if they do not exist yet."""
    with open_db(db_path, create=True) as conn:
        conn.executescript(SCHEMA_FILE.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------
# Read functions
# ---------------------------------------------------------------------
def get_project(project_id, db_path=None):
    """Return one project as a dict, or None if it does not exist."""
    with open_db(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM projects WHERE project_id = ?", (project_id,)
        ).fetchone()
    return dict(row) if row else None


def list_projects(db_path=None):
    """Return all projects."""
    with open_db(db_path) as conn:
        rows = conn.execute("SELECT * FROM projects ORDER BY project_id").fetchall()
    return [dict(r) for r in rows]


def get_required_fields(point_type, db_path=None):
    """Return the extra fields required for a point type, e.g. ['elevation', 'instrument']."""
    with open_db(db_path) as conn:
        rows = conn.execute(
            "SELECT field_name FROM required_fields WHERE point_type = ? ORDER BY field_name",
            (point_type,),
        ).fetchall()
    return [r["field_name"] for r in rows]


def get_point(point_id, db_path=None):
    """Return one saved survey point as a dict, or None."""
    with open_db(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM survey_points WHERE point_id = ?", (point_id,)
        ).fetchone()
    return dict(row) if row else None


def find_points(text, limit=5, db_path=None):
    """
    Find points whose ID looks like the given text.
    Used by the dialogue manager for clarification, e.g. user says
    'P17' -> returns P-17 (and similar IDs such as P-71 if no exact match).
    """
    cleaned = (text or "").strip().upper().replace(" ", "")
    if not cleaned:
        return []
    if "-" not in cleaned and cleaned[0].isalpha():
        cleaned = cleaned[0] + "-" + cleaned[1:]          # 'P17' -> 'P-17'

    with open_db(db_path) as conn:
        exact = conn.execute(
            "SELECT * FROM survey_points WHERE UPPER(point_id) = ?", (cleaned,)
        ).fetchall()
        if exact:
            return [dict(r) for r in exact]

        digits = "".join(ch for ch in cleaned if ch.isdigit())
        rows = conn.execute(
            "SELECT * FROM survey_points WHERE UPPER(point_id) LIKE ? ORDER BY point_id",
            (f"%{cleaned}%",),
        ).fetchall()
        if not rows and digits:
            # Same digits in any order, e.g. P-17 vs P-71 (common typo)
            all_rows = conn.execute(
                "SELECT * FROM survey_points ORDER BY point_id"
            ).fetchall()
            rows = [
                r for r in all_rows
                if sorted("".join(c for c in r["point_id"] if c.isdigit())) == sorted(digits)
            ]
    return [dict(r) for r in rows[:limit]]


def list_points(project_id=None, status=None, db_path=None):
    """List saved points, optionally filtered by project and/or status."""
    query = "SELECT * FROM survey_points WHERE 1 = 1"
    params = []
    if project_id:
        query += " AND project_id = ?"
        params.append(project_id)
    if status:
        query += " AND status = ?"
        params.append(status)
    query += " ORDER BY point_id"
    with open_db(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
    return [dict(r) for r in rows]


def get_validation_log(point_id, db_path=None):
    """Return the logged rule failures and status changes for a point."""
    with open_db(db_path) as conn:
        rows = conn.execute(
            "SELECT rule, field, message, status, checked_at FROM validation_log "
            "WHERE point_id = ? ORDER BY log_id",
            (point_id,),
        ).fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------
# Write functions (never raise; return True only if really written)
# ---------------------------------------------------------------------
def save_point(record, status, errors=None, db_path=None):
    """
    Save a validated record and its rule failures.

    Returns True if saved, False if it could not be saved:
    - the point ID is already saved as ACCEPTED / PENDING_APPROVAL / ON_HOLD
    - the status is not a valid status
    - the database is unavailable or the write failed
    A point previously saved as FLAGGED / NEEDS_INFO / REJECTED is replaced
    by the corrected record (its old log entries are kept as history).
    Never raises, so the backend can report FAILED honestly.
    """
    from src.rules.validator import normalise_record   # local import avoids a cycle

    record = normalise_record(record)
    if status not in config.ALL_SAVED_STATUSES or not record.get("point_id"):
        return False

    now = clock.now().isoformat(timespec="seconds")
    values = [record.get(col) for col in POINT_COLUMNS] + [status, now]
    columns = ", ".join(POINT_COLUMNS + ["status", "created_at"])
    placeholders = ", ".join("?" for _ in values)

    try:
        with open_db(db_path) as conn:
            existing = conn.execute(
                "SELECT status FROM survey_points WHERE point_id = ?", (record["point_id"],)
            ).fetchone()
            if existing is not None:
                if existing["status"] in config.BLOCKING_STATUSES:
                    return False                      # genuine duplicate
                conn.execute("DELETE FROM survey_points WHERE point_id = ?",
                             (record["point_id"],))   # corrected resubmission
            conn.execute(
                f"INSERT INTO survey_points ({columns}) VALUES ({placeholders})", values
            )
            for err in errors or []:
                conn.execute(
                    "INSERT INTO validation_log (point_id, rule, field, message, status, checked_at) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (record["point_id"], err["rule"], err.get("field"),
                     err["message"], status, now),
                )
        return True
    except (sqlite3.Error, DatabaseUnavailable):
        return False


def update_status(point_id, new_status, note=None, db_path=None, expected_statuses=None):
    """
    Change the status of a saved point, e.g. for approve / hold / reject
    actions (PENDING_APPROVAL -> ACCEPTED). The change is written to
    validation_log as an audit entry.

    Returns True if updated, False if the point does not exist, the status
    is invalid or the database is unavailable. Never raises.
    """
    if new_status not in config.ALL_SAVED_STATUSES:
        return False
    now = clock.now().isoformat(timespec="seconds")
    try:
        with open_db(db_path) as conn:
            row = conn.execute("SELECT status FROM survey_points WHERE point_id = ?",
                               (point_id,)).fetchone()
            if row is None:
                return False
            if expected_statuses is not None and row["status"] not in expected_statuses:
                return False
            changed = conn.execute(  # compare-and-swap: only if nobody changed it since the read
                "UPDATE survey_points SET status = ? WHERE point_id = ? AND status = ?",
                (new_status, point_id, row["status"]),
            ).rowcount
            if changed != 1:
                return False
            message = f"Status changed from {row['status']} to {new_status}"
            if note:
                message += f": {note}"
            conn.execute(
                "INSERT INTO validation_log (point_id, rule, field, message, status, checked_at) "
                "VALUES (?, 'STATUS_CHANGE', 'status', ?, ?, ?)",
                (point_id, message, new_status, now),
            )
        return True
    except (sqlite3.Error, DatabaseUnavailable):
        return False
