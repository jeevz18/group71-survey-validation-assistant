"""Module 3 - FastAPI endpoints. Every reply, errors included, is an ActionResult."""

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
    record: dict


class DecisionRequest(BaseModel):
    point_id: str = Field(min_length=1)
    note: Optional[str] = None


def _failure(status_code, message):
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
        def endpoint(req: RecordRequest):
            return reply(name, action(req.record, db_path=db_path), req.record)
        return endpoint

    def decision_route(name, action):
        def endpoint(req: DecisionRequest):
            return reply(name, action(req.point_id, note=req.note, db_path=db_path),
                         req.model_dump())
        return endpoint

    for name, action in RECORD_ACTIONS.items():
        app.add_api_route(f"/{name}", record_route(name, action), methods=["POST"])
    for name, action in DECISION_ACTIONS.items():
        app.add_api_route(f"/{name}", decision_route(name, action), methods=["POST"])

    @app.get("/health")
    def health():
        # Liveness only: never touches the database, and is not logged (probes are noisy).
        return asdict(ActionResult(None, "Backend is up."))

    # Read-only lookups are GETs. Same reply shape, same logging.
    @app.get("/points/{point_id}")
    def read_point(point_id: str):
        return reply("point", get_point(point_id, db_path=db_path), point_id)

    @app.get("/points/{point_id}/log")
    def read_point_log(point_id: str):
        return reply("point-log", point_log(point_id, db_path=db_path), point_id)

    @app.get("/search")
    def search(text: str):
        return reply("search", search_points(text, db_path=db_path), text)        

    # Even framework and unexpected errors keep the one reply shape (FAILED).
    @app.exception_handler(RequestValidationError)
    async def bad_request(request: Request, exc: RequestValidationError):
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
    async def unexpected(request: Request, exc: Exception):
        """Last line of defence: log the traceback, answer 500 with FAILED, never crash or fake success."""        
        log.exception("unhandled error on %s", request.url.path)
        return _failure(500, "Unexpected error.")

    return app