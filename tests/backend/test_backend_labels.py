"""
Backend tests – status labels.

Run:    python -m pytest -v tests/backend/test_backend_labels.py
"""

from src.tools.labels import Label, label_for_write


def test_the_four_labels_from_the_brief():
    assert [label.value for label in Label] == [
        "SUCCESS", "SIMULATED", "FAILED", "PENDING APPROVAL"]


def test_labels_serialise_as_plain_strings():
    assert Label.PENDING_APPROVAL == "PENDING APPROVAL"


def test_confirmed_write_gets_success_label():
    assert label_for_write(True) is Label.SUCCESS


def test_confirmed_write_can_use_another_success_label():
    assert label_for_write(True, Label.PENDING_APPROVAL) is Label.PENDING_APPROVAL


def test_failed_write_is_always_failed_never_success():
    assert label_for_write(False) is Label.FAILED
    assert label_for_write(False, Label.PENDING_APPROVAL) is Label.FAILED