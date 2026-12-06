"""
Module 3 - FastAPI endpoints. Every reply, errors included, is an ActionResult.

Request flow:  HTTP request -> endpoint -> action in src/tools -> ActionResult -> JSON.

Endpoints (full contract with examples: docs/API_FOR_M1.md):
    POST /validate /submit /simulate /request-review   body: {"record": {...}}
    POST /approve /hold /reject                        body: {"point_id": "P-96", "note": "..."}
    GET  /health  /search?text=  /points/{id}  /points/{id}/log

The endpoints hold no business rules: the rule engine decides, the actions act,
and this file only wires HTTP to them and logs each request.
"""

import logging
from dataclasses import asdict
from typing import Optional

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

from src.tools.labels import Label
from src.tools.lookup import get_point, point_log, search_points
from src.tools.request_review import request_review
from src.tools.result import ActionResult
from src.tools.review import approve, hold, reject
from src.tools.simulate import simulate
from src.tools.submit import submit
from src.tools.validate import validate

log = logging.getLogger("survey.api")

# One endpoint per action: record actions take a record, decisions take a point ID.
RECORD_ACTIONS = {"validate": validate, "submit": submit, "simulate": simulate,
                  "request-review": request_review}
DECISION_ACTIONS = {"approve": approve, "hold": hold, "reject": reject}

# Longest slice of a request shown in the log, so one huge input cannot flood it.
LOG_LIMIT = 300

class RecordRequest(BaseModel):
    """Body for the record actions. Pydantic rejects a non-dict record with a 422."""
    record: dict


class DecisionRequest(BaseModel):
    """Body for reviewer decisions. An empty point_id is rejected before any action runs."""
    point_id: str = Field(min_length=1)
    note: Optional[str] = None   # the reviewer's reason, kept in the audit log


def _failure(status_code, message):
    """A FAILED ActionResult as an HTTP error, so even bad requests keep the one reply shape."""
    body = asdict(ActionResult(Label.FAILED, f"{message} Nothing was changed."))
    return JSONResponse(status_code=status_code, content=body)


def create_app(db_path=None):
    """db_path=None uses the configured database; tests pass a temporary one."""
    app = FastAPI(title="Survey Validation Assistant - M3 backend")

    def reply(endpoint, result, request_body):
        """Log one line per request (input, status, label), then return the result as a dict."""
        # FAILED is logged as a WARNING so problems can be filtered out of the normal traffic.
        level = logging.WARNING if result.label is Label.FAILED else logging.INFO
        log.log(level, "endpoint=%s request=%.*s status=%s label=%s", endpoint, LOG_LIMIT,
                request_body, result.validation_status, result.label.value if result.label else None)
        return asdict(result)

    # Factories bind name/action per route; a bare loop variable would point every route at the last action.

    def record_route(name, action):
        """Build the endpoint for an action that takes a record."""
        def endpoint(req: RecordRequest):
            """Run the action on the posted record."""
            return reply(name, action(req.record, db_path=db_path), req.record)
        return endpoint

    def decision_route(name, action):
        """Build the endpoint for a reviewer decision on a point ID."""
        def endpoint(req: DecisionRequest):
            """Apply the reviewer's decision to the point."""
            return reply(name, action(req.point_id, note=req.note, db_path=db_path),
                         req.model_dump())
        return endpoint

    # Register every action from the two tables above: adding an action is one dict entry.
    for name, action in RECORD_ACTIONS.items():
        app.add_api_route(f"/{name}", record_route(name, action), methods=["POST"])
    for name, action in DECISION_ACTIONS.items():
        app.add_api_route(f"/{name}", decision_route(name, action), methods=["POST"])

    @app.get("/health")
    def health():
        """Is the server up? Liveness only: it does not check the database."""
        # Liveness only: never touches the database, and is not logged (probes are noisy).
        return asdict(ActionResult(None, "Backend is up."))

    # Read-only lookups are GETs. Same reply shape, same logging.
    @app.get("/points/{point_id}")
    def read_point(point_id: str):
        """Show one saved point."""
        return reply("point", get_point(point_id, db_path=db_path), point_id)

    @app.get("/points/{point_id}/log")
    def read_point_log(point_id: str):
        """Why was this point flagged? Answers from the stored validation log."""
        return reply("point-log", point_log(point_id, db_path=db_path), point_id)

    @app.get("/search")
    def search(text: str):
        """Find points for an unclear ID such as 'P71'. A guess comes back as a question."""
        return reply("search", search_points(text, db_path=db_path), text)

    # Even framework and unexpected errors keep the one reply shape (FAILED).
    @app.exception_handler(RequestValidationError)
    async def _bad_request(request: Request, exc: RequestValidationError):
        """Malformed body or missing parameter: 422 with a FAILED reply."""
        # Log where and why (field + error type) but never the input itself.
        problems = [(".".join(str(part) for part in err["loc"]), err["type"]) for err in exc.errors()]
        log.warning("bad request on %s: %s", request.url.path, problems)
        return _failure(422, "Invalid request.")

    @app.exception_handler(StarletteHTTPException)
    async def _routing_error(request: Request, exc: StarletteHTTPException):
        """Unknown URL (404) or wrong method (405): FastAPI's default {"detail": ...} would break the one shape."""
        log.warning("%s on %s %s", exc.status_code, request.method, request.url.path)
        return _failure(exc.status_code, f"{exc.detail}.")

    @app.exception_handler(Exception)
    async def _unexpected(request: Request, exc: Exception):
        """Last line of defence: log the traceback, answer 500 with FAILED, never crash or fake success."""
        log.exception("unhandled error on %s", request.url.path)
        return _failure(500, "Unexpected error.")

    return app