# Video script: Jeevitha A (data and rule engine)

Before recording: open VS Code and a terminal in the project folder. Note the time when you start and finish; it goes in the contribution matrix.

Sai Kumar T S (coordinator) records the opening team intro. Part A below is suggested text you can send him. You record **Part B** (your own module), which comes right after Sai's part.

---

## Part A: Team intro (suggested text for Sai Kumar T S, coordinator, about 2 minutes, at the start of the video)

**Team (30 s)**
> "We are Group 71. Our project is the Geospatial Land-Survey Field-Record Validation Assistant, a chatbot that checks surveyors' field records before they are accepted. Our team: I'm Sai Kumar T S, coordinator, and I built the dialogue manager with the LLM. Jeevitha A built the data and rule engine, Dayashri D built the backend and action layer, and Spoorthy N Kumar built the chat interface and the testing."

**Problem (30 s)**
> "Surveyors record points in the field, and errors like a missing elevation, wrong coordinate system or a point outside the site are often found days later. Our assistant catches them while the surveyor is still on site: it asks for missing details, checks the record against rules, and accepts it or explains what is wrong."

**Repository structure (30 s)**
Show the GitHub repository page, then the folders: `src/data`, `src/rules` (data and rules), `src/dialogue` (dialogue), `src/api` (backend), `src/ui` (chat UI), `tests`, `docs`, `evidence`, `report`.

**App startup (30 s)**
Run the team's startup command (owned by Dayashri D) and show the chat UI opening.
> "Each of us will now show and run our own module."

---

## Part B: Data and rule engine (about 3.5 minutes)

**0:00 – Introduce yourself (20 s)**
> "I'm Jeevitha A, registration number 2025AA05523, Member 2. I built the data and rule engine: the SQLite database, the synthetic data, the 12 validation rules, and the functions the other modules call."

Show the folders `src/data/`, `src/rules/` and `tests/` in VS Code.

**0:20 – Build the database (30 s)**
```
python -m src.data.seed
```
> "This creates the SQLite database with synthetic data: 2 projects, 31 valid survey points and 3 example problem points. It uses a fixed random seed, so everyone gets exactly the same data. It also writes 14 planted test cases for Spoorthy N Kumar, who runs the end-to-end tests."

Briefly open `src/data/schema.sql` and point at the four tables.

**0:50 – Show the rules working (60 s)**
```
python -m src.rules.demo
```
> "These are 14 planted records, each with one deliberate mistake. All 14 give the expected result."

Point at three of them:
- **TC-03:** "A control point without an elevation gives NEEDS_INFO, not an error. That tells the chatbot to ask the user for the elevation."
- **TC-06:** "A UTM record sent to a WGS84 project is flagged as a coordinate-system mismatch."
- **TC-09:** "A point outside the site boundary is flagged, with the reason."

**1:50 – Design choice (30 s)**
Open `src/rules/config.py`, then `validate_record` in `src/rules/validator.py`.
> "My main design choice: the language model only understands the user's words. These Python rules make every decision, so the bot can never invent an approval, and every rejection has a reason. All limits, like the elevation range, are in one config file."

**2:20 – Challenge and solution (40 s)**
> "My challenge: when I tested with inputs a real chatbot sends, the code crashed. For example, a time with a timezone like plus 5:30 caused an error, and a missing database file crashed the program. Also, a flagged record could never be corrected, because it counted as a duplicate. I fixed all three: timezones are converted, any database problem returns an ERROR status instead of crashing, and flagged records can be resubmitted. I added six tests for these cases."

**3:00 – Tests passing (30 s)**
```
pytest -v tests/test_m2_rules.py
```
> "30 tests, all passing: the 14 planted cases, the database functions, and the robustness cases. Other modules use my code through `docs/interfaces.md`. Now over to [next member]."
