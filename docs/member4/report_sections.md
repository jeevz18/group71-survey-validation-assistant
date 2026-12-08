# Report sections: Spoorthy N Kumar, Member 4 — Interface and Evaluation

Use this as the Module 4 contribution in the combined report. Replace the screenshot placeholders with genuine captures from BITS Prayogshala.

## 1. Interface implementation

The Streamlit chat interface sends conversational survey-record requests to the FastAPI backend. It presents required-field guidance, persona-specific workflows, example records, backend status, validation outcomes, and follow-up prompts. Conversation state preserves the record while a surveyor supplies missing information or corrects a flagged field.

The interface supports complete record submission, missing-field clarification, flagged-record correction, point lookup, validation-log explanation, reviewer confirmation, reviewer decisions, and retry after a backend failure. It reports a save as `SUCCESS` only when the backend confirms that the record was saved.

The validation engine—not the language model—decides whether a record is accepted. For repeatable tests, the fake extractor is selected with `LLM_PROVIDER=fake`; tests use the real FastAPI application and temporary SQLite databases.

## 2. End-to-end scenario results

These scenarios were verified by driving the Streamlit chat widget with `AppTest`, the real FastAPI routes with `TestClient`, and a temporary seeded SQLite database.

| ID | User flow | Expected result | Actual |
|---|---|---|---|
| UI-01 | Submit a complete WGS84 topo point | `SUCCESS`; point stored as `ACCEPTED` | PASS |
| UI-02 | Submit a complete UTM point in project zone 43 | `SUCCESS`; zone and point stored | PASS |
| UI-03 | Submit a control point without elevation, then reply with elevation | Ask for elevation; save after the follow-up | PASS |
| UI-04 | Submit an out-of-bound point, then correct latitude | Flag without accepting; save corrected point | PASS |
| UI-05 | Submit UTM coordinates with zone 44 to the zone-43 project | Flag the zone mismatch; do not save | PASS |
| UI-06 | Submit a point for an unknown project | Flag the project; do not save | PASS |
| UI-07 | Request review for a flagged point | Ask for confirmation; send only after “yes” | PASS |
| UI-08 | Force a database outage, then restore and retry | Return `FAILED`, retain the record, then save on retry | PASS |
| UI-09 | Find a saved point and ask why P-81 was flagged | Return the stored point and validation-log reason | PASS |

Automated coverage is in `tests/test_e2e_ui_integration.py` and `tests/test_e2e_ui_service.py`. The integration tests use deterministic parsing; they do not measure Gemini accuracy or substitute for the live presentation.

**Latest repository verification:** 186 tests passed. Pytest reported one dependency deprecation warning from Starlette's test client; there were no test failures.

## 3. Conversation transcript samples

These transcript samples were produced by the deterministic offline extractor against the real API and a temporary seeded database.

### Complete WGS84 submission

**Surveyor:** Submit topo point P-921 for PRJ-01, WGS84, lat 13.045, lon 77.596, elevation 905.2, 9:15 today, surveyor S-03.<br>
**Assistant:** `SUCCESS: P-921 passed all checks and was saved. Would you like to check another point?`

### Missing information and follow-up

**Surveyor:** Submit control point P-922 for PRJ-01, WGS84, lat 13.045, lon 77.596, 10:32 today, surveyor S-03, instrument GNSS-R1.<br>
**Assistant:** `P-922 is missing: elevation. What is the elevation?`<br>
**Surveyor:** 912.4 m.<br>
**Assistant:** `SUCCESS: P-922 passed all checks and was saved. Would you like to check another point?`

### Flagged point corrected

**Surveyor:** Submit boundary point P-923 for PRJ-01, WGS84, lat 13.20, lon 77.596, 9:15 today, surveyor S-03, instrument GNSS-R1.<br>
**Assistant:** `P-923 was flagged: Point lies outside the site boundary of PRJ-01 (Synthetic Site A - Lake Boundary Survey). Please review and correct the flagged details: coordinates.`<br>
**Surveyor:** Latitude 13.045.<br>
**Assistant:** `SUCCESS: P-923 passed all checks and was saved. Would you like to check another point?`

### Reviewer approval and rejection

**Surveyor:** Submit topo point P-925 for PRJ-01, WGS84, lat 13.045, lon 77.596, elevation 12000, 9:15 today, surveyor S-03.<br>
**Assistant:** `P-925 was flagged: Elevation 12000 m is outside the plausible range -100.0 to 9000.0 m. Please review and correct the flagged details: elevation.`<br>
**Surveyor:** Send the flagged record to the reviewer.<br>
**Assistant:** `P-925 is flagged. Would you like me to send it for reviewer approval? Reply yes or no.`<br>
**Surveyor:** Yes, send it.<br>
**Assistant:** `PENDING APPROVAL: P-925 was sent to a reviewer for approval.`<br>
**Reviewer:** Reject P-925, elevation reading is invalid.<br>
**Assistant:** `SUCCESS: P-925 status changed to REJECTED.`

### Failure and recovery

**Surveyor:** Submit topo point P-926 for PRJ-01, WGS84, lat 13.045, lon 77.596, elevation 905.2, 9:15 today, surveyor S-03.<br>
**Assistant:** `FAILED: P-926 could not be checked because the survey database is unavailable. Nothing was saved.`<br>
**Surveyor:** Submit P-926 again.<br>
**Assistant:** `SUCCESS: P-926 passed all checks and was saved. Would you like to check another point?`

## 4. Evaluation metrics

| Metric | Why it matters | Measurement and result |
|---|---|---|
| Scenario correctness | Confirms each supported workflow produces the expected status and database change | 9/9 listed automated scenarios pass |
| False-success count | A user must never be told a record was saved if it was not | 0 in the tested failure and negative scenarios |
| Clarification completion | Missing information should be requested without losing earlier fields | 1/1 tested multi-turn submission completed after one elevation reply |
| Negative-case containment | Invalid coordinates/project data must not be accepted or saved | 2/2 negative UI scenarios flagged and not stored |
| Failure recovery | Users should be able to retry after an outage without re-entering the full record | 1/1 tested outage/retry flow recovered and saved |

These are deterministic software checks, not a usability study or a production performance benchmark. No response-time or real-user satisfaction results are claimed.

## 5. Technical challenge and solution

**Challenge:** The validator checked that a UTM zone was in the numeric range 1–60 but did not compare it with the project’s configured zone. A PRJ-02 record in zone 44 was accepted even though the project uses zone 43.

**Solution:** The project consistency check now compares the submitted zone with the project zone and returns `COORD_SYSTEM_MISMATCH` on a mismatch. A regression test and Streamlit-to-API scenario confirm that the record is flagged and not saved. The offline extractor was also extended to parse easting, northing, and zone fields so UTM chat tests can run without an external model.

## 6. Limitations and future work

- Project boundaries are rectangular bounding boxes, not full survey polygons.
- Coordinate systems are validated but not transformed. Map visualization and coordinate transformation remain future work.
- Survey-document retrieval and advanced statistical anomaly analysis are not implemented; current checks are deterministic field and range rules.
- Reviewer personas are workflow guidance, not authenticated roles; the backend has no login or authorization.
- Automated scenarios use the deterministic fake extractor. Gemini behavior and real-user usability have not been evaluated by these tests.
- Screenshots from BITS Prayogshala still need to be captured for the final report.

## 7. Screenshot placeholders

- [Capture the Streamlit app overview and persona section on BITS Prayogshala.]
- [Capture a WGS84 or UTM successful chat.]
- [Capture the missing-elevation follow-up and resulting success.]
- [Capture the flagged-correction or wrong-UTM-zone scenario.]
- [Capture the test run and failure-recovery demonstration.]

## 8. AI assistance disclosure

AI assistance was used to help implement and test the Streamlit UI, UTM parsing and validation coverage, integration tests, and this report-section draft. The member should review these changes and be prepared to explain and reproduce them.
