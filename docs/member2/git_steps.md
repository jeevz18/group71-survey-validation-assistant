# GitHub: repository setup and owner tasks (Jeevitha A)

**Repository:** https://github.com/jeevz18/group71-survey-validation-assistant (public)
**Owner account:** jeevz18 (Jeevitha A, Member 2, data and rule engine)
**Team coordinator:** Jeevitha A (Member 2). She merges pull requests, keeps the coordinator files, tags the final version and submits.

## Already done
- Public repository created on the jeevz18 account.
- The data and rule engine uploaded to `main` in small commits from jeevz18. Your commit IDs are listed by:
  ```bash
  git log --oneline --author="jeevz18"
  ```
- Local project folder linked to GitHub: `C:\Users\Lenovo\Documents\group71-survey`

## 1. Invite the team (only you can do this, as the owner)
Each member must push their own code from their own account, so they need access **before** they start.
1. Ask Sai Kumar T S, Dayashri D and Spoorthy N Kumar for their GitHub usernames.
2. Open the repository on GitHub, then **Settings → Collaborators → Add people**, enter each username and send the invitation.
3. Each of them accepts the invitation from their email.

Or, from a terminal (replace the usernames):
```bash
gh api -X PUT repos/jeevz18/group71-survey-validation-assistant/collaborators/<username> -f permission=push
```

Then send them the repository link and the handover documents. Collaborators get write access, so they can push branches and open pull requests. Only you can invite people or change the repository's settings.

## 2. Reviewing changes to your module
You merge pull requests as coordinator. If a pull request touches `src/data/`, `src/rules/`, `tests/test_rules.py` or `tests/fixtures/`, check it first and confirm that `pytest -v tests/test_rules.py` still passes.

## 3. When you change your own module later
```bash
git checkout main
git pull
git checkout -b jeevitha-<short-description>
# edit, then run: pytest -v tests/test_rules.py
git add <files>
git commit -m "Describe the change"
git push -u origin jeevitha-<short-description>
```
Then open a pull request and merge it once the tests pass.

## 4. Coordinator files (you keep these)
`README.md`, `CONTRIBUTIONS.md`, `STREAM_LINK.txt`, `report/Group_71_A1_PhaseI_Report.pdf` (`.env.example` is Sai's). Fill the Stream link and timestamps with `python report/finalize.py`, then build the PDF with `python report/build_pdf.py`.

## 5. Final tag (you do this after everything is merged)
```bash
git checkout main
git pull
git tag assignment-1
git push origin assignment-1
```
Check on GitHub (**Tags**) that `assignment-1` is there before you submit on the LMS.
