# Video script: Jeevitha A (Member 2, data and rule engine)

**Length:** about 4.5 minutes. The whole team video must be 12–20 minutes for four people, so each part is 3–5 minutes.
**What the brief requires in each member's part:** identify yourself; name your own files, functions and configuration; explain a design choice; **run or test your own code on screen**; describe one technical challenge and how you solved it. Slides alone, or someone else presenting for you, are not enough.

---

## Before you record (10 minutes)

1. Open a terminal in the project folder and get the latest code:
   ```bash
   cd C:\Users\Lenovo\Documents\group71-survey
   git pull
   ```
2. Delete the old database so the seed step looks fresh: delete `data\survey.db` if it exists.
3. Open in VS Code (as tabs, in this order): `src/data/schema.sql`, `src/rules/config.py`, `src/rules/validator.py`, `src/tools/submit.py`, `src/dialogue/manager.py`.
4. Open `docs/M2_DESIGN.pdf` at **Figure 1** (architecture) in a PDF viewer.
5. Open the GitHub repository page in the browser (signed in as jeevz18).
6. Make the terminal font larger (Ctrl + mouse wheel) and close notifications, email and chat.
7. Do one practice run of the three commands so you know the output.

---

## 0:00 – Who you are and the problem (30 s)

*Screen: GitHub repository page.*

> "Hello, I'm Jeevitha A, registration number 2025AA05523, Member 2 of Group 71. I built the data and rule engine.
> Our project is the Geospatial Land-Survey Field-Record Validation Assistant. Surveyors record points in the field: point ID, project, coordinates, elevation, time, surveyor and instrument. Mistakes like a missing elevation, the wrong coordinate system or a point outside the site are usually found days later in the office, and the crew has to go back. Our chatbot checks each record while the surveyor is still on site: it asks for missing details, and it accepts the record or explains exactly what is wrong."

## 0:30 – Architecture (45 s)

*Screen: `docs/M2_DESIGN.pdf`, Figure 1. Point at each box as you name it.*

> "This is our architecture, with four modules, one per member.
> The surveyor types a message in the **chat interface**, built by Spoorthy.
> It goes to the **FastAPI backend and action layer**, built by Dayashri, which decides the action and returns a clear label: SUCCESS, SIMULATED, FAILED or PENDING APPROVAL.
> The **dialogue manager**, built by Sai, uses the Gemini language model to turn the user's words into a structured record, and keeps the conversation context so the user never repeats information.
> Every record is then checked by **my module, the data and rule engine**: a SQLite database with synthetic survey data and 12 validation rules.
> The key point: the language model only understands the text. My rules make every decision, so the bot can never invent an approval."

## 1:15 – My files (20 s)

*Screen: VS Code file explorer. Expand the folders.*

> "My code is in three places: `src/data` has the database schema, the database functions and the synthetic data generator; `src/rules` has the 12 validation rules and their configuration; and `tests/test_m2_rules.py` has my 30 unit tests."

## 1:35 – Build the database (30 s)

*Screen: terminal.*
```bash
python -m src.data.seed
```
> "This creates the SQLite database with synthetic data only: 2 projects, 31 valid survey points and 3 example problem points. It uses a fixed random seed, so every team member gets exactly the same data. It also writes 14 planted test cases that Spoorthy uses for the end-to-end tests."

*Switch to `src/data/schema.sql` and scroll slowly.*
> "There are four tables: projects with their site boundary and dates, required fields per point type, the survey points with their status, and a validation log that records every rule failure and status change."

## 2:05 – Run the rules (50 s)

*Screen: terminal.*
```bash
python -m src.rules.demo
```
> "These are 14 planted records, each with one deliberate mistake. All 14 give the expected result."

*Scroll back and point at three of them:*
- **TC-03:** > "A control point without an elevation gives NEEDS_INFO, not an error. That tells the dialogue manager to ask the user for the elevation instead of rejecting the record."
- **TC-06:** > "A UTM record sent to a project that uses WGS84 is flagged as a coordinate-system mismatch."
- **TC-09:** > "A point outside the site boundary is flagged, and the message says why, in plain English."

## 2:55 – How the other modules use it (20 s)

*Screen: `src/tools/submit.py` (line 23), then `src/dialogue/manager.py` (line 65).*
> "The other modules call my functions instead of writing SQL. Dayashri's submit action calls my `save_point`, and it says SUCCESS only if `save_point` returns True. Sai's dialogue manager calls my `validate_record` on every turn. The full function reference is in `docs/interfaces.md`."

## 3:15 – Design choice (30 s)

*Screen: `src/rules/config.py`, then `validate_record` in `src/rules/validator.py`.*
> "My main design choice was to keep every decision in plain Python rules, not in the language model. The result is always one of four statuses, ACCEPTED, NEEDS_INFO, FLAGGED or ERROR, and every rejection comes with a rule name, the field and a message. All the limits, like the elevation range of minus 100 to 9000 metres, are in this one config file, so they are easy to change and to test."

## 3:45 – Challenge and solution (35 s)

*Screen: `validator.py` and `src/data/db.py` (you can scroll while you talk).*
> "My challenge: when I tested with the kind of input a real chatbot sends, the code crashed. A time with a timezone like plus 5:30 caused an error, and a missing database file crashed the whole program. Also, a flagged record could never be corrected, because it counted as a duplicate.
> I fixed all three. Timezones are converted before comparing. Any database problem now returns an ERROR status instead of crashing, so the bot can honestly say FAILED. And only accepted or pending records count as duplicates, so a flagged record can be corrected and resubmitted. I added six tests for these cases."

## 4:20 – Tests passing (20 s)

*Screen: terminal.*
```bash
pytest -v tests/test_m2_rules.py
```
> "All 30 tests pass: the 14 planted cases, the database functions and the robustness cases. That's my module. Over to Dayashri."
*(Use the name of whoever comes next in the team's agreed order.)*

**End at about 4:40.** Write down your start and end times in the final team video; they go in the contribution matrix.

---

## If something goes wrong while recording
- **"Survey database not found":** run `python -m src.data.seed` again.
- **`pytest` not found:** run `pip install -r requirements.txt`, or use `python -m pytest -v tests/test_m2_rules.py`.
- **A mistake while speaking:** pause for 3 seconds and repeat the sentence; cut the pause out when editing.
