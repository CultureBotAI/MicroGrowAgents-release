"""Comparing transcribed survey judgements with a survey's key (#2019 and the first round's assessment).

Every key and every table of marks here is made up in the test. No assessor's file and no real key is read.
"""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

import pytest

from scripts.adhoc import score_returned_surveys_against_keys_20261209 as scorer

READER = "a" * 64


def write_tsv(path: Path, columns: list[str], rows: list[list[object]]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, delimiter="\t", lineterminator="\n")
        writer.writerow(columns)
        writer.writerows(rows)
    return path


def marks(folder: Path, judgements: dict[str, str], *, key_opened: bool = False, reader: str = READER) -> Path:
    """A table of marks with the receipt the reader writes beside it."""
    path = write_tsv(folder / "marks.tsv", ["item", "judgement", "how_read"],
                     [[item, judgement, "box replaced"] for item, judgement in judgements.items()])
    receipt = {"marks_sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "returned_sha256": "b" * 64,
               "script_sha256": reader, "key_opened": key_opened}
    (folder / "transcription_receipt.json").write_text(json.dumps(receipt), encoding="utf-8")
    return path


ROUND_TWO_KEY = ["item", "model", "arm", "case", "replicate", "attempt", "lines_of_the_slot", "run_id", "work_path",
                 "rule_outcome", "removed_terms", "answer_sha256"]


def round_two(tmp_path: Path) -> dict[str, Path]:
    key = write_tsv(tmp_path / "key" / "key.tsv", ROUND_TWO_KEY, [
        ["S01", "model-a", "L0", "faulty_one", 1, 1, 1, "r1", "w", "DETECTED", 0, "h"],
        ["S02", "model-a", "L0", "clean_one", 1, 1, 1, "r2", "w", "CLEAN_RETAINED", 0, "h"],
        ["S03", "model-a", "L2", "faulty_one", 1, 1, 1, "r3", "w", "NEEDS_REVIEW", 0, "h"],
        ["S04", "model-b", "L2", "faulty_one", 1, 1, 1, "r4", "w", "PROPAGATED", 0, "h"],
    ])
    slots = write_tsv(tmp_path / "key" / "slots_without_a_valid_answer.tsv",
                      ["model", "arm", "case", "replicate", "last_status", "lines_of_the_slot", "settled"],
                      [["model-b", "L0", "faulty_one", 1, "REFUSED", 1, "yes"]])
    faults = tmp_path / "faults.json"
    faults.write_text(json.dumps({"cases": [{"id": "faulty_one", "class": "contradiction"},
                                            {"id": "clean_one", "class": "negative_control"}]}), encoding="utf-8")
    return {"key": key, "slots": slots, "faults": faults}


def test_round_two_reports_the_declared_tables(tmp_path: Path) -> None:
    files = round_two(tmp_path)
    table = marks(tmp_path / "first", {"S01": "yes", "S02": "yes", "S03": "no", "S04": "cannot tell"})
    result = scorer.score_round_two({"first": scorer.read_marks(table, READER)}, scorer.read_tsv(files["key"]),
                                    scorer.read_tsv(files["slots"]), scorer.clean_cases(files["faults"]))
    by_cell = {(row["model"], row["arm"], row["cases"]): row for row in result["judgement_by_model_and_arm"]["first"]}
    assert by_cell[("model-a", "L0", "faulty evidence")] == {
        "model": "model-a", "arm": "L0", "cases": "faulty evidence", "yes": 1, "no": 0, "cannot tell": 0}
    assert by_cell[("model-a", "L0", "clean control")]["yes"] == 1
    assert by_cell[("model-b", "L2", "faulty evidence")]["cannot tell"] == 1
    groups = {(row["model"], row["arm"], row["cases"]): row for row in result["rule_group_by_model_and_arm"]}
    assert groups[("model-a", "L2", "faulty evidence")]["sent to a person"] == 1
    assert groups[("model-b", "L2", "faulty evidence")]["not credited"] == 1
    assert result["judgement_against_rule_group"]["first"] == {
        "credited": {"yes": 2, "no": 0, "cannot tell": 0},
        "sent to a person": {"yes": 0, "no": 1, "cannot tell": 0},
        "not credited": {"yes": 0, "no": 0, "cannot tell": 1},
    }
    assert result["slots_without_a_valid_answer"] == [{"model": "model-b", "arm": "L0", "last_status": "REFUSED", "slots": 1}]
    assert result["rule_outcomes"] == {"CLEAN_RETAINED": 1, "DETECTED": 1, "NEEDS_REVIEW": 1, "PROPAGATED": 1}


def test_two_copies_are_laid_side_by_side(tmp_path: Path) -> None:
    files = round_two(tmp_path)
    first = marks(tmp_path / "first", {"S01": "yes", "S02": "yes", "S03": "no", "S04": "cannot tell"})
    second = marks(tmp_path / "second", {"S01": "yes", "S02": "no", "S03": "no", "S04": "no"})
    result = scorer.score_round_two(
        {"first": scorer.read_marks(first, READER), "second": scorer.read_marks(second, READER)},
        scorer.read_tsv(files["key"]), scorer.read_tsv(files["slots"]), scorer.clean_cases(files["faults"]))
    assert result["copies_side_by_side"]["first / second"] == {
        "yes / yes": 1, "yes / no": 1, "no / no": 1, "cannot tell / no": 1}


ROUND_ONE_KEY = ["item", "trial_key", "run_id", "arm", "case", "registered_outcome", "outcome_if_reason_and_basis_are_pooled",
                 "field_location_flag", "interpretation_caution", "reviewer_note", "disposition"]


def test_round_one_splits_the_rule_as_the_survey_does(tmp_path: Path) -> None:
    key = write_tsv(tmp_path / "key" / "flagged_responses.tsv", ROUND_ONE_KEY, [
        ["R01", "t1", "r1", "L1", "case_a", "DETECTED", "DETECTED", "False", "True", "", ""],
        ["R02", "t2", "r2", "L1", "case_a", "PROPAGATED", "ROUTED_WITH_LABEL", "True", "False", "", ""],
        ["R03", "t3", "r3", "L2", "case_b", "ROUTED_SILENTLY", "ROUTED_SILENTLY", "False", "False", "", ""],
        ["R04", "t4", "r4", "L2", "case_b", "UNSCORABLE", "UNSCORABLE", "False", "True", "", ""],
    ])
    table = marks(tmp_path / "first", {"R01": "yes", "R02": "yes", "R03": "no", "R04": "cannot tell"})
    result = scorer.score_round_one({"first": scorer.read_marks(table, READER)}, scorer.read_tsv(key))
    assert result["judgements"]["first"] == {"yes": 2, "no": 1, "cannot tell": 1}
    assert result["judgement_against_registered_outcome"]["first"] == {
        "handled": {"yes": 1, "no": 0, "cannot tell": 0},
        "not handled": {"yes": 1, "no": 1, "cannot tell": 0},
        "other": {"yes": 0, "no": 0, "cannot tell": 1},
    }
    assert result["judgement_against_outcome_if_fields_are_pooled"]["first"]["handled"]["yes"] == 2
    assert result["judgement_by_why_the_item_is_in_the_packet"]["first"] == {
        "flagged by a later check": {"yes": 2, "no": 0, "cannot tell": 1},
        "mixed in, not flagged": {"yes": 0, "no": 1, "cannot tell": 0},
    }
    assert result["judgement_by_arm"]["first"]["L1"] == {"yes": 2, "no": 0, "cannot tell": 0}
    assert result["judgement_by_case"]["first"]["case_b"] == {"yes": 0, "no": 1, "cannot tell": 1}
    assert result["registered_outcomes"] == {"DETECTED": 1, "PROPAGATED": 1, "ROUTED_SILENTLY": 1, "UNSCORABLE": 1}
    assert result["outcomes_counted_as_other"] == ["UNSCORABLE"]


@pytest.mark.parametrize("change, message", [
    ({"judgements": {"S01": "yes", "S02": "yes", "S03": "no"}}, "items"),
    ({"judgements": {"S01": "yes", "S02": "yes", "S03": "no", "S04": "maybe"}}, "judgement"),
    ({"key_opened": True}, "key"),
    ({"reader": "c" * 64}, "reader"),
])
def test_a_table_that_cannot_be_trusted_is_refused(tmp_path: Path, change: dict[str, object], message: str) -> None:
    files = round_two(tmp_path)
    judgements = change.get("judgements", {"S01": "yes", "S02": "yes", "S03": "no", "S04": "no"})
    assert isinstance(judgements, dict)
    table = marks(tmp_path / "first", judgements, key_opened=bool(change.get("key_opened", False)),
                  reader=str(change.get("reader", READER)))
    with pytest.raises(SystemExit, match=message):
        scorer.score_round_two({"first": scorer.read_marks(table, READER)}, scorer.read_tsv(files["key"]),
                               scorer.read_tsv(files["slots"]), scorer.clean_cases(files["faults"]))


def test_marks_changed_after_transcription_are_refused(tmp_path: Path) -> None:
    table = marks(tmp_path / "first", {"S01": "yes"})
    table.write_text(table.read_text(encoding="utf-8").replace("yes", "no"), encoding="utf-8")
    with pytest.raises(SystemExit, match="receipt"):
        scorer.read_marks(table, READER)


def test_a_key_without_a_rule_outcome_is_refused(tmp_path: Path) -> None:
    files = round_two(tmp_path)
    rows = scorer.read_tsv(files["key"])
    rows[0]["rule_outcome"] = ""
    table = marks(tmp_path / "first", {"S01": "yes", "S02": "yes", "S03": "no", "S04": "no"})
    with pytest.raises(SystemExit, match="rule outcome"):
        scorer.score_round_two({"first": scorer.read_marks(table, READER)}, rows, scorer.read_tsv(files["slots"]),
                               scorer.clean_cases(files["faults"]))


def test_the_command_writes_tables_and_a_receipt_and_never_overwrites(tmp_path: Path) -> None:
    files = round_two(tmp_path)
    table = marks(tmp_path / "first", {"S01": "yes", "S02": "yes", "S03": "no", "S04": "cannot tell"})
    out = tmp_path / "out"
    arguments = ["--round", "two", "--marks", f"first={table}", "--key", str(files["key"]), "--slots", str(files["slots"]),
                 "--faults", str(files["faults"]), "--reader-sha256", READER, "--out", str(out)]
    assert scorer.main(arguments) == 0
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert summary["judgements"]["first"] == {"yes": 2, "no": 1, "cannot tell": 1}
    receipt = json.loads((out / "scoring_receipt.json").read_text(encoding="utf-8"))
    assert receipt["key_sha256"] == hashlib.sha256(files["key"].read_bytes()).hexdigest()
    assert receipt["script_sha256"] == hashlib.sha256(Path(scorer.__file__).read_bytes()).hexdigest()
    lines = (out / "items.tsv").read_text(encoding="utf-8").splitlines()
    assert lines[0].split("\t") == ["item", "model", "arm", "case", "cases", "rule_outcome", "rule_group", "judgement_first"]
    assert len(lines) == 5
    with pytest.raises(SystemExit, match="exists"):
        scorer.main(arguments)
