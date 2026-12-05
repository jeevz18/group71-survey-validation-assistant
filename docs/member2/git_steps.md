# GitHub: repository setup and coordinator tasks (Jeevitha A)

**Repository:** https://github.com/jeevz18/group71-survey-validation-assistant (public)
**Owner account:** jeevz18 (Jeevitha A, coordinator)

## Already done
- Public repository created on the jeevz18 account.
- The data and rule engine uploaded to `main` in small commits from jeevz18. Your commit IDs are listed by:
  ```bash
  git log --oneline --author="jeevz18"
  ```
- Local project folder linked to GitHub: `C:\Users\Lenovo\Documents\group71-survey`

## 1. Invite the team (do this now, not after they finish)
Each member must push their own code from their own account, so they need access **before** they start.
1. Ask Sai Kumar T S, Dayashri D and Spoorthy N Kumar for their GitHub usernames.
2. Open the repository on GitHub, then **Settings → Collaborators → Add people**, enter each username and send the invitation.
3. Each of them accepts the invitation from their email.

Or, from a terminal (replace the usernames):
```bash
gh api -X PUT repos/jeevz18/group71-survey-validation-assistant/collaborators/<username> -f permission=push
```

Then send them the repository link and point them to `docs/HANDOVER_M2.md`.

## 2. Merging their work
They push their own branch and open a pull request. On GitHub, open **Pull requests**, check that the files are only in their own folder and that the tests still pass, then click **Merge**.

## 3. When you change your own module later
```bash
git checkout main
git pull
git checkout -b jeevitha-<short-description>
# edit, then run: pytest -v tests/test_m2_rules.py
git add <files>
git commit -m "Describe the change"
git push -u origin jeevitha-<short-description>
```
Then open a pull request and merge it.

## 4. Coordinator files to add later
`README.md`, `.env.example`, `CONTRIBUTIONS.md`, `STREAM_LINK.txt`, `report/Group_71_A1_PhaseI_Report.pdf`. Add them the same way as in step 3.

## 5. Final tag (after everything is merged)
```bash
git checkout main
git pull
git tag assignment-1
git push origin assignment-1
```
Check on GitHub (**Tags**) that `assignment-1` is there before submitting on the LMS.
