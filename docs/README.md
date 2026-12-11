# Documentation guide

Group 71, Survey Validation Assistant. Start with `DESIGN.md`; the report is `report/REPORT.md` (PDF: `report/Group_71_A1_PhaseI_Report.pdf`).

## Design (start here)

| File | What it covers |
|---|---|
| `DESIGN.md` | The whole system design: overview and requirements coverage (section 1), data and rule engine (2), backend API and action layer (3), Streamlit interface and conversation flow (4), dialogue manager (5), with the architecture diagrams and technology decisions |
| `M1_DESIGN.md` | The dialogue manager's own design note (Sai Kumar T S); the same module is covered in `DESIGN.md` section 5 |

## Interfaces between modules

| File | What it covers |
|---|---|
| `interfaces.md` | The rule engine functions other modules call (`validate_record`, `save_point`, `find_points`, ...) and their return values (Jeevitha A) |
| `API_CONTRACT.md` | The 11 backend endpoints, request and reply shapes, and the four labels, with real replies from the running server (Dayashri D) |

## Team working notes (not part of the design)

Kept as a record of how the work was split and handed over.

| File | What it is |
|---|---|
| `HANDOVER_DATA_RULES.md` | Jeevitha's handover of the data and rule engine, and each member's tasks |
| `HANDOVER_BACKEND.md` | Dayashri's handover of the backend to the dialogue and UI owners |
| `member2/` | Jeevitha A: video script (`video_script.md`) and repository steps (`git_steps.md`) |
| `member3/` | Dayashri D: video script (`video_script.md`) and the technical challenge write-up (`technical_challenge.md`, referenced in report section 6.3) |

Test totals quoted in older notes (188, 229) are from earlier runs; the current totals are 231 (249 with the Streamlit UI tests), as in `README.md`.
