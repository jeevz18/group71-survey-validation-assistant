"""Streamlit chat interface for the Survey Validation Assistant."""

from __future__ import annotations

import os

import streamlit as st

from src.ui.api_client import ApiClient
from src.ui.service import ChatService


st.set_page_config(page_title="Survey Validation Assistant", page_icon="S", layout="wide")

st.title("Survey Validation Assistant")
st.markdown(
    "A conversational assistant for checking **land-survey field records before submission**. "
    "Describe a survey point in plain language; the assistant checks required details, asks "
    "follow-up questions when information is missing, and explains validation issues."
)
with st.expander("What information should I provide?", expanded=True):
    st.write("You can give the details in one message or let the assistant ask for missing values.")
    field_columns = st.columns(3)
    with field_columns[0]:
        st.markdown("**Every point**")
        st.write("Point ID, project ID, point type, coordinate system, observation time, and surveyor.")
    with field_columns[1]:
        st.markdown("**Location and type-specific details**")
        st.write("WGS84 needs latitude and longitude. UTM needs easting, northing, and zone.")
        st.write("Control and topo points need elevation. Control and boundary points need an instrument.")
    with field_columns[2]:
        st.markdown("**Try an example**")
        st.write("Use the sidebar examples to submit a complete point or try a follow-up conversation.")

with st.expander("Who can use this app?"):
    persona_columns = st.columns(3)
    with persona_columns[0]:
        st.markdown("**Field surveyor**")
        st.write("Submit an observation, answer questions about missing values, and correct a flagged record.")
    with persona_columns[1]:
        st.markdown("**Reviewer / QA officer**")
        st.write("Look up points, inspect why a point was flagged, and approve, hold, or reject a review.")
    with persona_columns[2]:
        st.markdown("**Project coordinator**")
        st.write("Check point records and validation explanations to coordinate updates across the survey team.")

with st.expander("How do I start?"):
    steps = st.columns(3)
    with steps[0]:
        st.markdown("**Submit a point**")
        st.code("Submit topo P-91 for PRJ-01, WGS84, lat 13.045, lon 77.596, elevation 905.2, 9:15 today, surveyor S-03.")
    with steps[1]:
        st.markdown("**Answer a follow-up**")
        st.write("If asked for elevation, reply `912.4 m`. The assistant remembers the rest of the record.")
    with steps[2]:
        st.markdown("**Ask about saved points**")
        st.write("Try `Find P71` or `Why was P-81 flagged?`")

with st.expander("Recommended actions by persona"):
    st.markdown(
        "- **Field surveyor:** provide the requested record detail, correct any field identified by validation, "
        "and consult the project reviewer if the source information is uncertain.\n"
        "- **Reviewer / QA officer:** review the validation explanation and approve, hold, or reject the record "
        "according to the project's quality process.\n"
        "- **Project coordinator:** use point lookups and review outcomes to coordinate corrections with the "
        "survey team and follow up on records awaiting a decision."
    )
with st.expander("What the response labels mean"):
    st.markdown(
        "- **SUCCESS** — the backend confirmed the requested change or save.\n"
        "- **SIMULATED** — validation was demonstrated without saving a record.\n"
        "- **PENDING APPROVAL** — a flagged record was sent for review.\n"
        "- **FAILED** — the action did not complete; the assistant must not claim it was saved.\n"
        "- **No label** — the assistant is asking a question, showing a lookup, or explaining a validation result."
    )

backend_url = st.sidebar.text_input(
    "Backend URL",
    value=os.getenv("SURVEY_API_URL", "http://127.0.0.1:8000"),
)

def start_new_conversation() -> None:
    previous_service = st.session_state.get("chat_service")
    if previous_service:
        previous_service.reset()
    st.session_state.chat_messages = []
    st.session_state.chat_service = ChatService(ApiClient(backend_url))


if "chat_messages" not in st.session_state:
    st.session_state.chat_messages = []
if "chat_service" not in st.session_state:
    st.session_state.chat_service = ChatService(ApiClient(backend_url))
elif st.session_state.chat_service.api.base_url != backend_url:
    start_new_conversation()

if st.sidebar.button("Start new conversation"):
    start_new_conversation()

api = st.session_state.chat_service.api
health = api.health()
if health.get("label") == "FAILED":
    st.sidebar.error("API not reachable")
else:
    st.sidebar.success("API reachable")
    st.sidebar.caption("The database is checked when you submit an action.")

st.sidebar.subheader("Complete example record")
st.sidebar.code(
    "Submit control point P-900 for PRJ-01, WGS84,\n"
    "lat 13.045, lon 77.596, elevation 912.4 m,\n"
    "observed at 10:32 today, surveyor S-03,\n"
    "instrument GNSS-R1.",
    language="text",
)
st.sidebar.subheader("Try a follow-up")
st.sidebar.code(
    "Submit control point P-901 for PRJ-01, WGS84,\n"
    "lat 13.045, lon 77.596, 10:32 today,\n"
    "surveyor S-03, instrument GNSS-R1.",
    language="text",
)
st.sidebar.caption("The assistant should ask for elevation. Reply with `912.4 m` to continue.")

st.subheader("Chat with the assistant")
st.caption("You can submit a record, correct a flagged value, find a saved point, or ask why it was flagged.")

for message in st.session_state.chat_messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

prompt = st.chat_input("Submit or ask about a survey point...")
if prompt:
    st.session_state.chat_messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    reply = st.session_state.chat_service.send(prompt)
    st.session_state.chat_messages.append({"role": "assistant", "content": reply})
    with st.chat_message("assistant"):
        st.markdown(reply)
