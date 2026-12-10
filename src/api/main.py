"""
Backend - startup: seed the database if it is missing, then serve the API.

Run:   python -m src.api.main [--host 127.0.0.1] [--port 8000]

Environment variables (both are read by src/rules/config.py):
    SURVEY_DB_PATH=<file>          use a different database file (handy for demos and tests)
    SURVEY_FORCE_DB_FAILURE=1      make every database call fail, to demo FAILED recovery
"""

import argparse
import logging
from pathlib import Path

import uvicorn

from src.data import db, seed
from src.rules import config

from .app import create_app

log = logging.getLogger("survey.api")


def ensure_database(db_path=None):
    """Build the synthetic database if the file is missing. True if one was built."""
    path = Path(db_path or config.DB_PATH)
    if path.exists():
        return False
    try:
        seed.build_database(str(path), write_fixtures=False)  # don't touch the rule engine's fixtures
    except db.DatabaseUnavailable as exc:
        log.warning("could not seed the database: %s", exc)  # keep serving: replies say FAILED
        return False
    log.info("seeded a new database at %s", path)
    return True


def build_app(db_path=None):
    """Configure logging, make sure a database exists, and return the ready FastAPI app."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    ensure_database(db_path)
    return create_app(db_path=db_path)


def main():
    """Command-line entry point: read --host/--port and start the server."""
    parser = argparse.ArgumentParser(description="Start the survey validation backend.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    uvicorn.run(build_app(), host=args.host, port=args.port)


if __name__ == "__main__":
    main()
