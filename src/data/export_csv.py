"""
Data and rules - Export the synthetic source data as CSV files.

Run:   python -m src.data.seed          (build the database first)
       python -m src.data.export_csv    (writes data/source_data/*.csv)

Produces one CSV per table (projects, required_fields, survey_points,
validation_log) plus planted_test_cases.csv, so the source data in the
report / submission always matches what the code generates.
All data is synthetic.
"""

import argparse
import csv
import json
from pathlib import Path

from src.data import db
from src.rules import config

TABLES = ["projects", "required_fields", "survey_points", "validation_log"]
FIXTURES = config.PROJECT_ROOT / "tests" / "fixtures" / "test_cases.json"
RECORD_COLUMNS = db.POINT_COLUMNS[:2] + ["point_type", "coord_system", "lat", "lon",
                                         "easting", "northing", "utm_zone", "elevation",
                                         "observed_at", "surveyor", "instrument"]


def export(out_dir=None, db_path=None):
    out = Path(out_dir or config.PROJECT_ROOT / "data" / "source_data")
    out.mkdir(parents=True, exist_ok=True)

    with db.open_db(db_path) as conn:
        for table in TABLES:
            cursor = conn.execute(f"SELECT * FROM {table}")
            columns = [c[0] for c in cursor.description]
            with open(out / f"{table}.csv", "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(columns)
                writer.writerows(cursor.fetchall())

    data = json.loads(FIXTURES.read_text(encoding="utf-8"))
    with open(out / "planted_test_cases.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["case_id", "description", "expected_status", "expected_rules"]
                        + RECORD_COLUMNS)
        for case in data["cases"]:
            rec = case["record"]
            writer.writerow([case["case_id"], case["description"], case["expected_status"],
                             ";".join(case["expected_rules"])]
                            + ["" if rec.get(c) is None else rec.get(c) for c in RECORD_COLUMNS])
    return out


def main():
    parser = argparse.ArgumentParser(description="Export the synthetic data as CSV files.")
    parser.add_argument("--out", help="output folder (default: data/source_data)")
    args = parser.parse_args()
    out = export(args.out)
    print(f"Synthetic source data written to {out}")


if __name__ == "__main__":
    main()
