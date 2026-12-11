# Video script: Jeevitha A (Member 2): introduction, architecture, and data and rule engine

**Position:** first in the video (final video order: Member 2 Jeevitha, Member 1 Sai, Member 3 Dayashri, Member 4 Spoorthy).
**Length:** about 4 minutes, around 560 spoken words. Read at a calm pace.
**Team plan for Member 2:** problem statement and objectives; overall architecture and technology stack; synthetic dataset and database structure; demonstrate the validation rules and results; one technical challenge and its resolution.
**Required of every member (brief):** introduce yourself and your module, show your own code, run it, and explain one challenge.

---

## Before you record (10 minutes)

1. In a terminal:
   ```bash
   cd C:\Users\Lenovo\Documents\group71-survey
   git pull
   pip install -r requirements.txt
   ```
   Delete `data\survey.db` if it exists, so the seed step starts fresh.
2. Open these windows, in this order:
   - Browser: the GitHub repository page (https://github.com/jeevz18/group71-survey-validation-assistant).
   - PDF viewer: `docs\DESIGN.pdf` at **Figure 1** (architecture).
   - VS Code with tabs: `src/data/schema.sql`, `src/rules/config.py`, `src/rules/validator.py`.
   - The terminal, font enlarged (Ctrl + mouse wheel).
3. Close email, chat and notifications. Do one practice run of the three commands.

---

## 0:00 – Introduction (15 s)
*Screen: GitHub repository page.*

> "Hello, we are Group 71, and our project is the **Geospatial Land-Survey Field-Record Validation Assistant**. I'm Jeevitha A, registration number 2025AA05523, Member 2. I'll introduce the problem and the architecture, and then show my module, the data and rule engine."

## 0:15 – Problem statement and objectives (40 s)
*Screen: stay on GitHub, or show the README.*

> "Surveyors record points in the field: a point ID, the project, coordinates, elevation, time, surveyor and instrument. These records often have mistakes: a missing elevation, the wrong coordinate system, a mistyped latitude, or a point outside the site. Today these errors are found days later in the office, and the crew has to go back to site.
> Our chatbot checks each record **while the surveyor is still on site**. It asks for missing details, accepts a correct record, or explains exactly what is wrong. Office reviewers only handle records that need human judgement.
> Our objectives are measurable: every planted test case gives the expected result, every rule is tested, missing information is asked for instead of rejected, and the bot **never reports a record as saved unless it really was**. We use only synthetic data."

## 0:55 – Architecture and technology stack (50 s)
*Screen: `DESIGN.pdf`, Figure 1. Point at each box as you name it.*

> "Here is the architecture. It has four layers, one per team member.
> The surveyor chats in a **Streamlit** web interface, built by Spoorthy.
> Messages go to a **FastAPI** backend and action layer, built by Dayashri. It runs the actions and labels every result clearly: SUCCESS, SIMULATED, FAILED or PENDING APPROVAL.
> The **dialogue manager**, built by Sai, uses Google's **Gemini** model to turn the user's words into a structured record, and remembers the conversation so the user never repeats information.
> Every record is checked by my **data and rule engine**: a **SQLite** database and 12 validation rules in plain Python. Everything is tested with **pytest**.
> The key design decision: the language model only *understands* the text. My rules make every decision, so the bot can never invent an approval."

*Switch to GitHub and point at the folders:*
> "The repository follows this: `src/ui`, `src/api` and `src/tools`, `src/dialogue`, and my folders `src/data` and `src/rules`, with tests in `tests`."

## 1:45 – Synthetic dataset and database structure (40 s)
*Screen: terminal.*
```bash
python -m src.data.seed
```
> "This creates the SQLite database with **synthetic data only**: two survey projects, one in latitude-longitude (WGS84) and one in UTM, 31 valid survey points and three example problem points. It uses a fixed random seed, so every team member gets exactly the same data. It also writes 14 planted test cases that Spoorthy uses for testing."

*Switch to `src/data/schema.sql` and scroll slowly.*
> "There are four tables: **projects**, with each site's boundary and dates; **required fields** for each point type; **survey points** with their status; and a **validation log** that records every rule failure and status change, so we can always explain why a point was flagged."

## 2:25 – Validation rules and results (50 s)
*Screen: terminal.*
```bash
python -m src.rules.demo
```
> "These are the 14 planted records, each with one deliberate mistake, and all 14 give the expected result. Three examples:"

*Scroll up and point at each one:*
- > "**TC-03:** a control point without an elevation gives **NEEDS_INFO**, not an error, so the bot asks for the elevation instead of rejecting the record."
- > "**TC-06:** a UTM record sent to a project that uses latitude-longitude is flagged as a **coordinate-system mismatch**."
- > "**TC-09:** a point outside the site boundary is **flagged**, with the reason in plain English."

*Switch to `src/rules/config.py`, then `validate_record` in `validator.py`.*
> "All the limits, like the elevation range of minus 100 to 9000 metres, are in this one config file. `validate_record` runs the 12 rules and always returns one of four statuses, ACCEPTED, NEEDS_INFO, FLAGGED or ERROR, with the rule, the field and a message for each problem. The backend and the dialogue manager both call this function."

## 3:15 – Technical challenge and resolution (30 s)
*Screen: `validator.py` or `src/data/db.py`.*

> "My challenge: when I tested with input that a real chatbot sends, my code crashed. A time with a timezone like plus 5:30 caused an error, a missing database file crashed the program, and a flagged record could never be corrected, because it counted as a duplicate.
> I fixed all three: timezones are converted before comparing; any database problem returns an **ERROR** status instead of crashing, so the bot can honestly say FAILED; and only accepted or pending points count as duplicates, so a flagged record can be corrected and resubmitted. I added tests for each case."

## 3:45 – Tests passing and handover (15 s)
*Screen: terminal.*
```bash
pytest -v tests/test_m2_rules.py
```
> "All 31 tests of my module pass. Now Dayashri will show how the backend uses the rule engine."

**End at about 4:00.** Note your start and end times in the final video for the contribution matrix (for example 00:00–04:00).

---

## If something goes wrong while recording
- **"Survey database not found":** run `python -m src.data.seed` again.
- **`pytest` not found:** use `python -m pytest -v tests/test_m2_rules.py`.
- **A mistake while speaking:** pause for 3 seconds and say the sentence again; cut the pause out when editing.
