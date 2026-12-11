# Technical challenge: proving the bot never fakes success (Backend, Dayashri D)

## The challenge

The Team Guide has one rule that cannot be broken: the bot may only say an action succeeded if it really did. In Backend that means: never say "saved" when the database did not save.

This is harder than it sounds, because a write can fail in many ways while everything before it looks fine:

- the record passes every rule, but `save_point` refuses the write (duplicate or database constraint);
- the database file is missing or unavailable;
- the code crashes in the middle of an action;
- a reviewer decision (`approve`, `hold`, `reject`) is accepted but the status update fails.

A naive version checks the record, saves it and prints "saved", and it is wrong exactly in these cases. Reading the code and believing it is correct was not enough for me. I wanted proof.

## How I solved it

**1. One place decides the label.** `label_for_write(saved)` in `src/tools/labels.py` returns `SUCCESS` only when `saved` is True and `FAILED` otherwise. No action writes the word `SUCCESS` itself. The label follows the write result, never the validation result alone.

**2. Every action has the same order:** validate, then write, then label from the write. Anything short of ACCEPTED is returned without a write. A database outage becomes `FAILED`. An unexpected crash is caught at the top and answered as `FAILED` with HTTP 500.

**3. Tests that force the failure.** For each action that writes, a test makes the write fail and checks the label:
- `test_failed_write_is_failed_never_success` (submit)
- `test_failed_write_is_failed_never_pending` (request review)
- `test_failed_update_is_failed_never_success` (reviewer actions)
- `test_failed_write_is_always_failed_never_success` (the label rule itself)
- `test_save_failure_is_never_reported_as_success` (a dialogue test: the same check through the chat)
- forced outage tests, using `SURVEY_FORCE_DB_FAILURE=1`, over HTTP as well.

**4. Checking that the tests can actually fail.** A test that always passes proves nothing. So I broke the safeguard on purpose, making `label_for_write` always return success, and ran the suite. **4 tests failed**: the three above that cover submit, request review and the label rule, and the dialogue manager's `test_save_failure_is_never_reported_as_success`, which checks the same rule through the chat. I restored the code and all 229 tests passed again. The reviewer actions did not fail, because `review.py` has its own check that stops before it ever reaches the label, so that path is protected twice.

## What I learned

The same check caught a mistake in my own work. My first API contract test built its expected reply shape from the code it was testing, so it could never fail. Breaking the code on purpose showed it passing, and I rewrote it to use the shape the API documents. Proving a test can fail is as important as writing it.

## Evidence

- `pytest -q tests --ignore=tests/test_e2e_ui_integration.py`: 229 passed at the time of this write-up. Two time-zone tests were added to `tests/test_clock.py` on 11 December 2026, so the current total is 231.
- The forced outage: started with `SURVEY_FORCE_DB_FAILURE=1`, a submit replies `FAILED: P-91 could not be checked because the survey database is unavailable. Nothing was saved.` Restarted normally, a new record gives `SUCCESS`.
- The deliberate break: with `label_for_write` changed to always return the success label, the same command reports 4 failed and 225 passed.