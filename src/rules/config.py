"""
Data and rules - Rule configuration.

All thresholds used by the rule engine live here, so they are easy to
explain, change and test. Nothing in validator.py is hard-coded.
"""

import os
from pathlib import Path

# ---------------------------------------------------------------------
# Database location (can be overridden with an environment variable,
# e.g. in tests or on BITS Prayogshala)
# ---------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = os.getenv("SURVEY_DB_PATH", str(PROJECT_ROOT / "data" / "survey.db"))

# ---------------------------------------------------------------------
# Coordinate systems we support
# ---------------------------------------------------------------------
SUPPORTED_COORD_SYSTEMS = ["WGS84", "UTM"]

# Valid numeric ranges for each coordinate system
WGS84_LAT_RANGE = (-90.0, 90.0)            # degrees
WGS84_LON_RANGE = (-180.0, 180.0)          # degrees
UTM_EASTING_RANGE = (100_000.0, 900_000.0)  # metres
UTM_NORTHING_RANGE = (0.0, 10_000_000.0)    # metres
UTM_ZONE_RANGE = (1, 60)

# Plausible elevation on land, in metres
ELEVATION_RANGE_M = (-100.0, 9_000.0)

# ---------------------------------------------------------------------
# Fields every record must have, whatever its type
# ---------------------------------------------------------------------
BASE_REQUIRED_FIELDS = [
    "point_id",
    "project_id",
    "point_type",
    "coord_system",
    "observed_at",
    "surveyor",
]

# Coordinate fields required for each coordinate system
COORD_FIELDS = {
    "WGS84": ["lat", "lon"],
    "UTM": ["easting", "northing", "utm_zone"],
}

# Point types we recognise (extra required fields per type are in the
# required_fields table, filled by seed.py)
POINT_TYPES = ["control", "boundary", "topo"]

# ---------------------------------------------------------------------
# Possible results of validation
# ---------------------------------------------------------------------
STATUS_ACCEPTED = "ACCEPTED"      # all rules passed
STATUS_FLAGGED = "FLAGGED"        # at least one rule failed
STATUS_NEEDS_INFO = "NEEDS_INFO"  # only problem is missing fields -> bot should ask
STATUS_ERROR = "ERROR"            # database unavailable -> nothing was checked or saved

# Statuses the action layer (backend module) may set on a saved point
STATUS_PENDING_APPROVAL = "PENDING_APPROVAL"
STATUS_ON_HOLD = "ON_HOLD"
STATUS_REJECTED = "REJECTED"
ALL_SAVED_STATUSES = [STATUS_ACCEPTED, STATUS_FLAGGED, STATUS_NEEDS_INFO,
                      STATUS_PENDING_APPROVAL, STATUS_ON_HOLD, STATUS_REJECTED]

# A point ID that is already saved with one of these statuses cannot be
# submitted again (DUPLICATE_ID). Points saved as FLAGGED / NEEDS_INFO /
# REJECTED may be resubmitted with corrections, which replaces the old row.
BLOCKING_STATUSES = [STATUS_ACCEPTED, STATUS_PENDING_APPROVAL, STATUS_ON_HOLD]

# Spellings the dialogue manager / LLM may produce, mapped to the canonical value
COORD_SYSTEM_ALIASES = {
    "WGS84": "WGS84", "WGS 84": "WGS84", "WGS-84": "WGS84", "EPSG:4326": "WGS84",
    "UTM": "UTM", "UTM43N": "UTM", "UTM 43N": "UTM", "UTM ZONE 43N": "UTM", "EPSG:32643": "UTM",
}

# Set SURVEY_FORCE_DB_FAILURE=1 to simulate a database outage
# (used by the failure-recovery tests of Members 3 and 4).
FORCE_DB_FAILURE_ENV = "SURVEY_FORCE_DB_FAILURE"
