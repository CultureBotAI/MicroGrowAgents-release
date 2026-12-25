"""A survey key is compared with the survey's items case by case (#2287).

The key, the evidence lines and the cases here are made up. No real key or survey is read.
"""

from __future__ import annotations

import pytest

from scripts.adhoc import check_survey_key_matches_survey_items_20261209 as check

CASES = {"case_a": '{"x": 1}', "case_b": '{"x": 2}'}


def rows(*pairs: tuple[str, str]) -> list[dict[str, str]]:
    return [{"item": item, "case": case} for item, case in pairs]


def test_items_whose_evidence_is_the_keyed_case_match() -> None:
    result = check.compare(rows(("S01", "case_a"), ("S02", "case_b")), {"S01": '{"x": 1}', "S02": '{"x": 2}'}, CASES)
    assert result["items_whose_evidence_is_the_keyed_case"] == 2 and result["items_that_do_not_match"] == []


def test_an_item_under_another_case_does_not_match() -> None:
    result = check.compare(rows(("S01", "case_b")), {"S01": '{"x": 1}'}, CASES)
    assert result["items_that_do_not_match"] == ["S01"]


def test_an_item_with_no_evidence_line_and_an_unknown_case_does_not_match() -> None:
    """Nothing was compared for it, so it must not count as matching."""
    result = check.compare(rows(("S01", "case_a"), ("S45", "no_such_case")), {"S01": '{"x": 1}'}, CASES)
    assert result["items_that_do_not_match"] == ["S45"]
    assert result["items_whose_evidence_is_the_keyed_case"] == 1


def test_an_item_of_the_blank_that_the_key_does_not_list_does_not_match() -> None:
    result = check.compare(rows(("S01", "case_a")), {"S01": '{"x": 1}', "S02": '{"x": 2}'}, CASES)
    assert result["items_that_do_not_match"] == ["S02"]


def test_a_key_that_lists_an_item_twice_is_refused() -> None:
    with pytest.raises(SystemExit, match="S01"):
        check.compare(rows(("S01", "case_a"), ("S01", "case_b")), {"S01": '{"x": 1}'}, CASES)
