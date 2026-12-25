"""The tracked records of the model reviewers agree with one another and with the returned copies' records (#2019)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from scripts.adhoc import agreement_between_all_survey_copies_20261219 as every_pair

REVIEW = Path(__file__).resolve().parents[1] / "provenance" / "fault_review"
ROUNDS = {"one": ["first_assessor", "second_assessor_ai_assisted"], "two": ["declared_reviewer", "second_copy"]}
MODELS = ["claude-opus-5-5", "claude-fable-5-2", "gpt-6.3-astra", "gemini-4-neon-xhigh"]


def _load(name: str) -> dict:  # type: ignore[type-arg]
    return json.loads((REVIEW / name).read_text(encoding="utf-8"))


@pytest.mark.parametrize("name", list(ROUNDS))
def test_the_returned_copies_counts_are_those_of_the_summary_without_models(name: str) -> None:
    with_models, without = _load(f"round_{name}_review_summary_with_model_reviewers.json"), _load(f"round_{name}_review_summary.json")
    first, second = ROUNDS[name]
    assert with_models["items"] == without["items"]
    for label in ROUNDS[name]:
        assert with_models["judgements"][label] == without["judgements"][label]
    assert with_models["copies_side_by_side"][f"{first} / {second}"] == without["copies_side_by_side"][f"{first} / {second}"]


@pytest.mark.parametrize("name", list(ROUNDS))
def test_the_tracked_pair_tables_are_what_the_script_gives_for_the_tracked_summary(name: str, capsys: pytest.CaptureFixture[str]) -> None:
    summary = REVIEW / f"round_{name}_review_summary_with_model_reviewers.json"
    tracked = (REVIEW / f"round_{name}_agreement_every_pair.json").read_text(encoding="utf-8")

    assert every_pair.main(["--summary", str(summary)]) == 0
    assert capsys.readouterr().out == tracked
    record = json.loads(tracked)
    assert record["summary_sha256"] == hashlib.sha256(summary.read_bytes()).hexdigest()
    assert len(record["pairs"]) == 10 and record["copies"][:2] == ROUNDS[name]


def test_the_pair_of_returned_copies_of_the_second_survey_is_the_record_merged_before() -> None:
    before = _load("round_two_agreement.json")
    pair = _load("round_two_agreement_every_pair.json")["pairs"][0]
    assert pair == {key: before[key] for key in pair}


@pytest.mark.parametrize("name", list(ROUNDS))
def test_the_run_record_and_the_summary_name_the_same_model_copies_with_the_same_counts(name: str) -> None:
    runs, summary = _load("model_reviewer_runs.json"), _load(f"round_{name}_review_summary_with_model_reviewers.json")
    models = runs["surveys"][name]["models"]
    assert list(models) == runs["models_asked"] == MODELS
    with_copy = [model for model, entry in models.items() if entry["copy"] is not None]
    assert list(summary["judgements"]) == ROUNDS[name] + with_copy
    for model in with_copy:
        assert models[model]["judgements"] == summary["judgements"][model]
        assert models[model]["how_read"] == {"box replaced": summary["items"]}
        assert models[model]["items_whose_shown_text_differs_from_the_blank"] == []
        assert runs["scorings"][name]["marks_sha256"][model] == models[model]["marks_sha256"]
    assert runs["scorings"][name]["summary_sha256"] == hashlib.sha256(
        (REVIEW / f"round_{name}_review_summary_with_model_reviewers.json").read_bytes()).hexdigest()


@pytest.mark.parametrize("name", list(ROUNDS))
def test_a_model_without_a_copy_was_asked_twice_and_each_attempt_names_what_was_wrong(name: str) -> None:
    models = _load("model_reviewer_runs.json")["surveys"][name]["models"]
    without = {model: entry for model, entry in models.items() if entry["copy"] is None}
    assert list(without) == ["claude-opus-5-5"]
    for entry in without.values():
        assert [attempt["attempt"] for attempt in entry["attempts"]] == [1, 2]
        assert all(attempt["problems"] for attempt in entry["attempts"])
    for entry in models.values():
        if entry["copy"] is not None:
            assert len(entry["attempts"]) == 1 and entry["attempts"][0]["problems"] == []
            assert entry["attempts"][0]["reported_model"] == entry["attempts"][0]["asked_model"]


def test_the_records_hold_no_path_and_no_address() -> None:
    for path in sorted(REVIEW.glob("*model_reviewer*.json")) + sorted(REVIEW.glob("*every_pair.json")):
        text = path.read_text(encoding="utf-8")
        assert "/Users/" not in text and "/private/" not in text and "/var/" not in text and "@" not in text, path.name
