"""
Data and Rules - Synthetic data generator.

Run:   python -m src.data.seed

What it does
1. Creates a fresh SQLite database (data/survey.db).
2. Adds 2 synthetic survey projects and the required-field rules.
3. Adds clean, valid survey points (status ACCEPTED).
4. Optionally adds a few already-flagged points so the chatbot can
   demo questions like "show flagged points".
5. Writes the PLANTED TEST CASES for the UI tests:
       tests/fixtures/test_cases.json   (input records + expected result)
       tests/fixtures/planted_errors.csv (same, as a simple table)

Everything is synthetic: site names, point IDs, coordinates, elevations,
surveyor codes (S-01..) and instrument codes are invented. The coordinates
are arbitrary numbers chosen only to look realistic. Fixed random seed =
same data on every run (reproducible for evaluators).
"""

import argparse
import csv
import json
import random
from datetime import datetime, timedelta
from pathlib import Path

from src.data import db
from src.rules import config
from src.rules.validator import validate_record

RANDOM_SEED = 42
FIXTURES_DIR = config.PROJECT_ROOT / "tests" / "fixtures"

# "Current time" used for the planted test cases, so expected results never change
TEST_NOW = "2026-12-05T12:00:00"

# ---------------------------------------------------------------------
# Synthetic projects
# ---------------------------------------------------------------------
PROJECTS = [
    {
        "project_id": "PRJ-01",
        "site_name": "Synthetic Site A - Lake Boundary Survey",
        "coord_system": "WGS84",
        "utm_zone": None,
        "min_x": 77.580, "max_x": 77.610,      # longitude
        "min_y": 13.030, "max_y": 13.060,      # latitude
        "start_date": "2026-11-01",
        "end_date": "2027-06-30",      # long enough for the demo, video and Phase II
    },
    {
        "project_id": "PRJ-02",
        "site_name": "Synthetic Site B - Road Alignment Survey",
        "coord_system": "UTM",
        "utm_zone": 43,
        "min_x": 365_000, "max_x": 372_000,    # easting (m)
        "min_y": 2_052_000, "max_y": 2_060_000,  # northing (m)
        "start_date": "2026-11-10",
        "end_date": "2027-06-30",
    },
]

# Extra fields required per point type
REQUIRED_FIELDS = {
    "control": ["elevation", "instrument"],   # control points need height + instrument
    "boundary": ["instrument"],
    "topo": ["elevation"],
}

SURVEYORS = ["S-01", "S-02", "S-03", "S-04"]
INSTRUMENTS = ["GNSS-R1", "GNSS-R2", "TS-Leica-01", "TS-Topcon-02"]


# ---------------------------------------------------------------------
# Builders
# ---------------------------------------------------------------------
def _random_time(rng, start, end):
    """Random datetime between two dates, during field hours (08:00-17:59)."""
    days = (end.date() - start.date()).days
    day = start.date() + timedelta(days=rng.randint(0, days))
    return datetime(day.year, day.month, day.day, rng.randint(8, 17), rng.randint(0, 59))


def make_clean_points(rng):
    """Valid points for both projects. Includes P-17 and P-71 for clarification demos."""
    points = []
    last_day = datetime(2026, 12, 4, 18, 0)

    # PRJ-01 (WGS84, synthetic site A, ground level about 890-930 m)
    prj1 = PROJECTS[0]
    ids = [f"P-{i:02d}" for i in range(1, 21)] + ["P-71"]
    for pid in ids:
        ptype = rng.choice(["control", "boundary", "topo"])
        points.append({
            "point_id": pid,
            "project_id": "PRJ-01",
            "point_type": ptype,
            "coord_system": "WGS84",
            "lat": round(rng.uniform(prj1["min_y"] + 0.001, prj1["max_y"] - 0.001), 6),
            "lon": round(rng.uniform(prj1["min_x"] + 0.001, prj1["max_x"] - 0.001), 6),
            "elevation": round(rng.uniform(890, 930), 2),
            "observed_at": _random_time(rng, datetime(2026, 11, 2, 8, 0), last_day).isoformat(),
            "surveyor": rng.choice(SURVEYORS),
            "instrument": rng.choice(INSTRUMENTS),
        })

    # PRJ-02 (UTM zone 43, synthetic site B, ground level about 560-600 m)
    prj2 = PROJECTS[1]
    for i in range(1, 11):
        ptype = rng.choice(["control", "boundary", "topo"])
        points.append({
            "point_id": f"U-{i:02d}",
            "project_id": "PRJ-02",
            "point_type": ptype,
            "coord_system": "UTM",
            "easting": round(rng.uniform(prj2["min_x"] + 50, prj2["max_x"] - 50), 2),
            "northing": round(rng.uniform(prj2["min_y"] + 50, prj2["max_y"] - 50), 2),
            "utm_zone": 43,
            "elevation": round(rng.uniform(560, 600), 2),
            "observed_at": _random_time(rng, datetime(2026, 11, 11, 8, 0), last_day).isoformat(),
            "surveyor": rng.choice(SURVEYORS),
            "instrument": rng.choice(INSTRUMENTS),
        })
    return points


def _base_wgs84(point_id, **overrides):
    """A valid PRJ-01 control point; overrides plant one error."""
    record = {
        "point_id": point_id,
        "project_id": "PRJ-01",
        "point_type": "control",
        "coord_system": "WGS84",
        "lat": 13.045210,
        "lon": 77.596430,
        "elevation": 912.40,
        "observed_at": "2026-12-04T10:32:00",
        "surveyor": "S-03",
        "instrument": "GNSS-R1",
    }
    record.update(overrides)
    return record


def make_planted_cases():
    """
    New submissions with exactly ONE planted problem each (plus two valid ones).
    These are NOT saved in the database - UI tests feeds them to
    validate_record() and compares with 'expected_status' / 'expected_rules'.
    """
    cases = [
        ("TC-01", "Valid WGS84 control point", _base_wgs84("N-01"),
         "ACCEPTED", []),
        ("TC-02", "Valid UTM topo point",
         {"point_id": "N-02", "project_id": "PRJ-02", "point_type": "topo",
          "coord_system": "UTM", "easting": 368_450.25, "northing": 2_056_120.80,
          "utm_zone": 43, "elevation": 578.30, "observed_at": "2026-12-03T15:10:00",
          "surveyor": "S-02", "instrument": "TS-Leica-01"},
         "ACCEPTED", []),
        ("TC-03", "Control point missing elevation", _base_wgs84("N-03", elevation=None),
         "NEEDS_INFO", ["MISSING_FIELD"]),
        ("TC-04", "Unknown project ID", _base_wgs84("N-04", project_id="PRJ-99"),
         "FLAGGED", ["UNKNOWN_PROJECT"]),
        ("TC-05", "Duplicate of saved point P-17", _base_wgs84("P-17"),
         "FLAGGED", ["DUPLICATE_ID"]),
        ("TC-06", "UTM record submitted to a WGS84 project",
         _base_wgs84("N-06", coord_system="UTM", lat=None, lon=None,
                     easting=368_000.0, northing=2_055_000.0, utm_zone=43),
         "FLAGGED", ["COORD_SYSTEM_MISMATCH"]),
        ("TC-07", "Unsupported coordinate system", _base_wgs84("N-07", coord_system="NAD83"),
         "FLAGGED", ["UNSUPPORTED_COORD_SYSTEM"]),
        ("TC-08", "Latitude out of range", _base_wgs84("N-08", lat=95.0),
         "FLAGGED", ["INVALID_COORDINATES"]),
        ("TC-09", "Point outside the site boundary", _base_wgs84("N-09", lat=13.200),
         "FLAGGED", ["OUTSIDE_SITE"]),
        ("TC-10", "Observation time in the future",
         _base_wgs84("N-10", observed_at="2030-01-01T09:00:00"),   # stays in the future
         "FLAGGED", ["FUTURE_TIMESTAMP"]),
        ("TC-11", "Observation before project start",
         _base_wgs84("N-11", observed_at="2026-10-15T09:00:00"),
         "FLAGGED", ["OUTSIDE_PROJECT_DATES"]),
        ("TC-12", "Badly formatted timestamp", _base_wgs84("N-12", observed_at="yesterday 10am"),
         "FLAGGED", ["INVALID_TIMESTAMP"]),
        ("TC-13", "Implausible elevation", _base_wgs84("N-13", elevation=12_000),
         "FLAGGED", ["ELEVATION_RANGE"]),
        ("TC-14", "Unknown point type", _base_wgs84("N-14", point_type="benchmark"),
         "FLAGGED", ["UNKNOWN_POINT_TYPE"]),
    ]
    return [
        {"case_id": cid, "description": desc, "record": rec,
         "expected_status": status, "expected_rules": rules}
        for cid, desc, rec, status, rules in cases
    ]


def make_flagged_examples():
    """A few problem records saved in the DB, so 'show flagged points' has results."""
    return [
        _base_wgs84("P-81", lat=13.210, observed_at="2026-11-20T11:15:00"),        # outside site
        _base_wgs84("P-82", elevation=15_500, observed_at="2026-11-22T09:40:00"),  # bad elevation
        _base_wgs84("P-83", instrument=None, observed_at="2026-11-25T14:05:00"),   # needs info
    ]


# ---------------------------------------------------------------------
# Main build
# ---------------------------------------------------------------------
def build_database(db_path=None, include_flagged_examples=True, write_fixtures=True):
    """Create a fresh database filled with synthetic data. Returns a summary dict."""
    rng = random.Random(RANDOM_SEED)
    path = Path(db_path or config.DB_PATH)
    if path.exists():
        path.unlink()                      # always start fresh (reproducible)
    db.init_db(str(path))

    with db.open_db(str(path)) as conn:
        for p in PROJECTS:
            conn.execute(
                "INSERT INTO projects VALUES (:project_id, :site_name, :coord_system, :utm_zone, "
                ":min_x, :max_x, :min_y, :max_y, :start_date, :end_date)", p)
        for ptype, fields in REQUIRED_FIELDS.items():
            for f in fields:
                conn.execute("INSERT INTO required_fields VALUES (?, ?)", (ptype, f))

    now = datetime.fromisoformat(TEST_NOW)
    clean = make_clean_points(rng)
    for rec in clean:
        result = validate_record(rec, db_path=str(path), now=now)
        assert result["status"] == config.STATUS_ACCEPTED, (rec["point_id"], result)
        db.save_point(rec, result["status"], result["errors"], db_path=str(path))

    flagged = []
    if include_flagged_examples:
        for rec in make_flagged_examples():
            result = validate_record(rec, db_path=str(path), now=now)
            db.save_point(rec, result["status"], result["errors"], db_path=str(path))
            flagged.append((rec["point_id"], result["status"]))

    cases = make_planted_cases()
    if write_fixtures:
        FIXTURES_DIR.mkdir(parents=True, exist_ok=True)
        with open(FIXTURES_DIR / "test_cases.json", "w", encoding="utf-8") as f:
            json.dump({"test_now": TEST_NOW, "cases": cases}, f, indent=2)
        with open(FIXTURES_DIR / "planted_errors.csv", "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["case_id", "point_id", "description", "expected_status", "expected_rules"])
            for c in cases:
                writer.writerow([c["case_id"], c["record"]["point_id"], c["description"],
                                 c["expected_status"], ";".join(c["expected_rules"])])

    return {"db_path": str(path), "projects": len(PROJECTS), "clean_points": len(clean),
            "flagged_examples": flagged, "planted_cases": len(cases)}


def main():
    parser = argparse.ArgumentParser(description="Build the synthetic survey database.")
    parser.add_argument("--db", help="Path to the SQLite file (default: data/survey.db)")
    parser.add_argument("--no-flagged", action="store_true",
                        help="Do not add the example flagged points")
    args = parser.parse_args()

    summary = build_database(args.db, include_flagged_examples=not args.no_flagged)
    print("Synthetic survey database created")
    print(f"  Database        : {summary['db_path']}")
    print(f"  Projects        : {summary['projects']}")
    print(f"  Clean points    : {summary['clean_points']}")
    print(f"  Flagged examples: {summary['flagged_examples']}")
    print(f"  Planted cases   : {summary['planted_cases']} -> tests/fixtures/")


if __name__ == "__main__":
    main()
