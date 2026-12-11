# Video script: Dayashri D (Member 3, backend API and action layer)

**Length:** about 5 minutes (4:30 if you take the cut noted in the use-case scene). The team video is 12–20 minutes for four people, so each part is 3–5 minutes.

**What the brief requires in each member's part:** identify your own files, functions and APIs; explain a design choice; run or test your own work; describe one technical challenge and its resolution; show startup, the repository and evidence of working code. This script covers each one, and the checklist at the end maps them.

**How you record:** one screen, on BITS Prayogshala, in JupyterLab, running `evidence/backend_demo_notebook.ipynb` cell by cell. The notebook is the demo, and the lab URL on screen is also your Prayogshala evidence. Press **Shift+Enter** to run a cell.

---

## Before you record (15 minutes)

1. Open JupyterLab on Prayogshala. Upload `evidence/backend_demo_notebook.ipynb` (drag it into the file browser). The notebook clones the repository into your home folder by itself.
2. **Kernel → Restart Kernel and Clear All Outputs.**
3. Off camera, run sections **0, 1, 2 and 4** (environment, get the code, install, helpers; about a minute). Section 4 matters: section 5 and every use case need its helpers. In section 1 check the last lines: it should print the tag `assignment-1` (or `main` if the tag is not created yet) and a commit ID. If it prints a different commit from the team's final one, stop and tell Sai.
4. Make the text bigger (Ctrl and +). Close mail, chat and notifications.
5. Never open or print `.env`. The notebook does not show the key; do not add a cell that does.
6. Open two more tabs: the GitHub repository page (for the structure), and `docs/DESIGN.md` at **Figure 3.2** in the preview.
7. Do one full practice run (about 3 minutes), then **restart and clear outputs again** and re-run sections 0, 1, 2 and 4.
8. Leave `RUN_LIVE = False` in section 21. The free Gemini allowance is limited per day, a live call is not needed for the video, and the notebook prints the saved results instead.
9. During the practice run (step 7), take the screenshots listed in `evidence/README.md`, section "Screenshots to capture on BITS Prayogshala". They use the same cells as the video, so nothing extra has to be run.

## Cell run order (the whole video uses only these cells)

| When | Sections to run, in this order |
|---|---|
| Off camera | 0, 1, 2, 4 |
| 0:50 | 5 |
| 1:10 | 3 |
| 1:35 | 7, 8, then 14, 15, 16 (optional: 13) |
| 2:45 | 19, then 20 (optional: 19b, 19c) |
| 3:20 | 22, 23, 24, then 26, 27 |
| 4:25 | 21 |

Skip: 6, 9 to 12, 17, 18, 25, 28. Each cell used above works on its own once 0, 1, 2, 4 and 5 have run, and 5 must run before 7 onwards. Section 3 must run before 19b, 26 and 27. Do not run 22 until you are finished with the use cases, because it stops the server and restarts it in outage mode.

---

## 0:00 Who you are (20 s)

*Screen: the notebook title cell.*

> "Hello, I'm Dayashri D, registration number 2025AA05351, Member 3 of Group 71. I built the **backend API and action layer** of our Survey Validation Assistant. I also built the evaluation that measures how well the language model understands the user."

## 0:20 Where the backend sits (30 s)

*Screen: `docs/DESIGN.md`, Figure 3.2. Point to each box.*

> "The user chats in Spoorthy's page. Sai's dialogue manager turns the text into a record. My backend receives it over HTTP, calls Jeevitha's rule engine, and returns **one reply shape** with a clear label: SUCCESS, SIMULATED, PENDING APPROVAL or FAILED.
> The key rule: the language model only reads the text. The rules decide, and my layer decides what is said. The bot can never claim a save that did not happen."

## 0:50 Repository and my files (20 s)

*Screen: GitHub repository page for a few seconds, then back to the notebook. Run section 5.*

> "This is the repository. My files are `src/api/app.py` and `main.py` for the server, `src/tools/` for the actions, `src/clock.py` for the survey time zone, `tests/backend` for my tests, and `src/evaluation` for the model evaluation. The cell prints their sizes: about 650 lines in total."

*The cell also starts the server and lists the endpoints.*

> "The server starts with `python -m src.api.main`. It exposes eleven endpoints: submit, simulate, request-review, approve, hold, reject, search, validate, points, the point log and health."

## 1:10 Tests (25 s)

*Screen: run section 3. Talk while it runs (about 25 seconds).*

> "My tests run against the real API and a temporary database. First my 149 backend tests, then the whole suite: 229 tests pass. They include tests that force every write to fail, and tests that check the API reply against the shape the document promises."

## 1:35 The use cases, live (70 s)

*Run sections 7 and 8, then 14, 15 and 16, one after another. Read each result aloud.*

> "**Missing detail:** P-90 without an elevation. The backend answers NEEDS INFO, asks for the elevation, and saves nothing. With the elevation, SUCCESS: saved.
> **Flagged record:** P-96 has an elevation of 12000 metres. The rules flag it and `submit` never saves it. The user can send it to a reviewer: the label is PENDING APPROVAL. The reviewer rejects it, and the log now reads as history."

*Cut if you are over time: section 13, the dry run (`SIMULATED`, and nothing is written).*

## 2:45 Two safeguards from testing (35 s)

*Run sections 19 and 20. Optional (+20 s): also run 19b and 19c. 19b shows the four race tests pass; 19c removes the compare-and-swap on purpose and the race test fails, then the file is restored.*

> "Two problems showed up in end-to-end testing. First, a point that was already decided could be decided again. Now the first approve works, and a second approve or reject answers FAILED, 'not waiting for review, nothing was changed'.
> Second, time. The rules compare times, and a lab machine in another zone would give wrong answers. `src/clock.py` reads and compares everything in one survey time zone, India time. The cell proves it: three different machine zones, the same survey time. A time two hours ahead is flagged as in the future."

## 3:20 Design choice and technical challenge (65 s)

*Run sections 22, 23 and 24 (24 prints `label_for_write` and where it is used). Skip 25, it is slow. Then run 26 and 27.*

> "My challenge: **the bot must never say 'saved' when it was not saved.** A write can fail while everything before it looks fine.
> Here the database is down. The answer is FAILED, 'nothing was saved'. After a restart, the same kind of request succeeds.
> The design choice: **one function decides the label**, `label_for_write`. No action writes the word SUCCESS itself; the label follows the write result, never the validation alone.
> But a test that always passes proves nothing. So I broke the function on purpose. Four tests fail. I restore it, and all 229 pass again."

*While the break runs (about 15 s), point at `4 failed` when it appears, then at `229 passed` in section 27.*

## 4:25 Measuring the real model (40 s)

*Run section 21. It prints the offline run, then the two saved laptop Gemini runs (original prompt, after the fix). The lab run is not printed by the notebook: just say it (see below).*

> "I also built `src/evaluation`. It sends 34 test messages to the extractor and scores intent and fields. Offline, the rule-based extractor gets 23 of 34 exactly right.
> These are my saved Gemini runs, three repeats each. With the first prompt, 94 of 102 exactly right, with three wrong values and four invented fields. One prompt fix, and 101 of 102, with no wrong or invented values.
> Two honest caveats: the same 34 messages found the problem and checked the fix, so the after figure is optimistic. And one call in the 102 failed with a service error, a 503 from Gemini, so it counts as a miss. Those two were run on my laptop. On the BITS Prayogshala machine the same fixed prompt got all 102 exactly right, with no failed call; that run is in the repository as `evidence/extraction_eval/lab-gemini-3x_summary.md`."

## 5:05 Close (10 s)

> "That is the backend: eleven endpoints, 149 tests, and a label that follows the write. The code, the tests and the evaluation logs are in the repository. Thank you."

*Stop recording. Write down the mm:ss where your part starts and ends, and send it to Sai for the contribution matrix.*

---

## Brief checklist

| The brief asks for | Where it is in your part |
|---|---|
| Identify yourself | 0:00 |
| Own files, functions and APIs | 0:50 (files, 11 endpoints), `label_for_write` at 3:20 |
| Design choice | 3:20 (one function decides the label) |
| Run or test your own work | 1:10 tests, 1:35 live use cases, section 21 evaluation |
| One technical challenge and its resolution | 3:20 (never say "saved" when it was not) |
| Application startup, repository, working code | 0:50 (server start, GitHub page), 1:35 |

## If something goes wrong

- **A cell fails or hangs:** stop the recording, restart the kernel, re-run sections 0 to 2 off camera, and start the scene again. Do not edit around it.
- **The server will not start:** the notebook picks a free port, so it is rarely the port. Run section 4 again, then section 5.
- **Section 26 shows a different number of failed tests:** do not say "four". Say what the screen shows, and check the code has not changed since the notebook was last verified (4 failed, 225 passed).
- **Section 21 numbers:** read them from the screen, not from this script.
