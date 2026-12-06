"""
Module 3 tests - read-only lookups.

Run:   python -m pytest -v tests/m3/test_m3_lookup.py
"""

import pytest

from src.data import db
from src.tools.labels import Label
from src.tools.lookup import get_point, point_log, search_points


def test_get_point_shows_the_saved_record(temp_db):
    result = get_point("P-71", db_path=temp_db)
    assert result.label is None and result.point_id == "P-71"
    assert result.data["project_id"] == "PRJ-01" and "status ACCEPTED" in result.message


def test_get_point_cleans_up_the_id(temp_db):
    assert get_point(" p-71 ", db_path=temp_db).point_id == "P-71"


def test_get_point_unknown_is_not_found_not_failed(temp_db):
    result = get_point("P-404", db_path=temp_db)
    assert result.label is None and result.data is None and "not found" in result.message


def test_uc4_hyphen_missing_finds_the_right_point(temp_db):
    result = search_points("P71", db_path=temp_db)
    assert result.message == "Found P-71." and result.point_id == "P-71"
    assert [match["point_id"] for match in result.data] == ["P-71"]


def test_a_close_but_different_id_is_a_question_not_an_answer(temp_db):
    result = search_points("P7", db_path=temp_db)      # only P-71 is near
    assert result.message == "Did you mean P-71?" and result.point_id is None


def test_several_matches_are_all_offered(temp_db):
    result = search_points("P-0", db_path=temp_db)
    assert result.message.startswith("Did you mean P-01 or P-02") and len(result.data) > 1


@pytest.mark.parametrize("text", ["ZZZ", "", None])
def test_search_with_no_match_says_so(temp_db, text):
    result = search_points(text, db_path=temp_db)
    assert result.label is None and result.data == [] and "No point matches" in result.message


def test_why_was_it_flagged_comes_from_the_log(pending_point, temp_db):
    result = point_log(pending_point, db_path=temp_db)
    assert result.label is None and "ELEVATION_RANGE" in [row["rule"] for row in result.data]
    assert result.message.startswith("P-96 log:")


def test_clean_point_has_nothing_in_its_log(temp_db):
    result = point_log("P-71", db_path=temp_db)
    assert result.data == [] and result.message == "No problems were logged for P-71."


def test_log_of_unknown_point_is_not_found(temp_db):
    assert "not found" in point_log("P-404", db_path=temp_db).message


@pytest.mark.parametrize("lookup", [get_point, search_points, point_log])
def test_database_outage_is_failed(lookup, tmp_path):
    result = lookup("P-71", db_path=str(tmp_path / "nope.db"))
    assert result.label is Label.FAILED and "unavailable" in result.message


def test_lookups_never_write(temp_db, pending_point):
    before = (db.list_points(db_path=temp_db), db.get_validation_log("P-96", db_path=temp_db))
    get_point("P-96", db_path=temp_db)
    search_points("P96", db_path=temp_db)
    point_log("P-96", db_path=temp_db)
    assert before == (db.list_points(db_path=temp_db), db.get_validation_log("P-96", db_path=temp_db))