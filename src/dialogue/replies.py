"""Wording of the bot's answers and the status labels shown to the user."""

SUCCESS = "SUCCESS"
FAILED = "FAILED"
NEEDS_INFO = "NEEDS INFO"
FLAGGED = "FLAGGED"
PENDING = "PENDING APPROVAL"
SIMULATED = "SIMULATED"
INFO = "INFO"

HELP = ("I can submit and check survey points, show saved points, explain why a point "
        "was flagged, and send flagged points to a reviewer.")
NOT_SAVED_HINT = 'Nothing was saved. Say "save it" to save this record.'


def _names(fields: list) -> str:
    fields = [str(f) for f in fields]
    if len(fields) <= 1:
        return "".join(fields)
    return ", ".join(fields[:-1]) + " and " + fields[-1]


def ask_missing(point_id: str, point_type: str | None, missing: list) -> str:
    who = f"{point_id} is a {point_type} point, so " if point_type and point_id else ""
    if len(missing) == 1:
        return f"{who}I also need the {missing[0]}. What was it?" if who else \
            f"I still need the {missing[0]}. What was it?"
    return f"{who}I still need: {_names(missing)}. Could you give them?" if who else \
        f"I still need: {_names(missing)}. Could you give them?"


_FRIENDLY = {"lat": "latitude", "lon": "longitude", "coord_system": "coordinate system",
             "point_type": "point type", "project_id": "project ID", "point_id": "point ID",
             "observed_at": "observation time", "utm_zone": "UTM zone"}


def flagged(explanation: str, fields: list) -> str:
    fields = [_FRIENDLY.get(f, f) for f in dict.fromkeys(fields) if f]
    ask = f" Please check the {_names(fields)}." if fields else ""
    return f"{explanation}{ask}"


def saved(point_id: str) -> str:
    return f"{point_id} passed all checks. {SUCCESS}: record saved."


def not_saved(point_id: str) -> str:
    return (f"{FAILED}: {point_id} passed the checks but could not be saved "
            f"(it may already exist). Nothing was saved.")


def outage() -> str:
    return f"{FAILED}: the database is unavailable, so nothing was checked or saved. Please try again later."


def llm_down() -> str:
    return f"{FAILED}: I could not understand the message because the language model is unavailable. Nothing was saved."
