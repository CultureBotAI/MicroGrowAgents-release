"""The independent recount of the two survey summaries compares every table a summary holds (#2293).

Every key and every table of marks here is made up in the test. The summaries the recount is held against are
written by the scoring script itself, from those made-up tables, laid out as the exported bundle lays them out.
"""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
import shutil
from typing import Any

import pytest

from scripts.adhoc import recount_survey_review_bundle_20261218 as recount
from scripts.adhoc import score_returned_surveys_against_keys_20261209 as scorer

REVIEW = Path(__file__).resolve().parents[1] / "provenance" / "fault_review"
READER = "a" * 64
SUMMARIES = {"one": "round_one_review_summary.json", "two": "round_two_review_summary.json"}
#: Every table of the two tracked summaries, so that a table added to one of them is held to the same test.
TABLES = [(name, table) for name, file in SUMMARIES.items()
          for table in json.loads((REVIEW / file).read_text(encoding="utf-8"))]


def write_tsv(path: Path, columns: list[str], rows: list[list[object]]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, delimiter="\t", lineterminator="\n")
        writer.writerow(columns)
        writer.writerows(rows)
    return path


def marks(folder: Path, judgements: dict[str, str]) -> Path:
    path = write_tsv(folder / "marks.tsv", ["item", "judgement", "how_read"],
                     [[item, judgement, "box replaced"] for item, judgement in judgements.items()])
    receipt = {"marks_sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "returned_sha256": "b" * 64,
               "script_sha256": READER, "key_opened": False}
    (folder / "transcription_receipt.json").write_text(json.dumps(receipt), encoding="utf-8")
    return path


def bundle(tmp_path: Path) -> Path:
    """A made-up bundle: two copies of each survey, scored by the scoring script, in the exporter's layout."""
    work, root = tmp_path / "work", tmp_path / "bundle" / "inputs"
    key_two = write_tsv(work / "two" / "key.tsv", [
        "item", "model", "arm", "case", "replicate", "attempt", "lines_of_the_slot", "run_id", "work_path",
        "rule_outcome", "removed_terms", "answer_sha256"], [
        ["S01", "model-a", "L0", "faulty_one", 1, 1, 1, "r1", "w", "DETECTED", 0, "h"],
        ["S02", "model-a", "L0", "clean_one", 1, 1, 1, "r2", "w", "CLEAN_RETAINED", 0, "h"],
        ["S03", "model-a", "L2", "faulty_one", 1, 1, 1, "r3", "w", "NEEDS_REVIEW", 0, "h"],
        ["S04", "model-b", "L2", "faulty_one", 1, 1, 1, "r4", "w", "PROPAGATED", 0, "h"],
        ["S05", "model-b", "L2", "clean_one", 1, 1, 1, "r5", "w", "CLEAN_FLAGGED", 0, "h"],
    ])
    slots = write_tsv(work / "two" / "slots_without_a_valid_answer.tsv",
                      ["model", "arm", "case", "replicate", "last_status", "lines_of_the_slot", "settled"],
                      [["model-b", "L0", "faulty_one", 1, "REFUSAL", 1, "yes"],
                       ["model-b", "L0", "clean_one", 1, "REFUSAL", 1, "yes"]])
    faults = work / "faults_v2.json"
    faults.write_text(json.dumps({"cases": [{"id": "faulty_one", "class": "contradiction"},
                                            {"id": "clean_one", "class": "negative_control"}]}), encoding="utf-8")
    two = {"declared_reviewer": marks(work / "two" / "declared", {
               "S01": "yes", "S02": "yes", "S03": "cannot tell", "S04": "no", "S05": "cannot tell"}),
           "second_copy": marks(work / "two" / "second", {
               "S01": "yes", "S02": "no", "S03": "yes", "S04": "no", "S05": "yes"})}
    key_one = write_tsv(work / "one" / "flagged_responses.tsv", [
        "item", "trial_key", "run_id", "arm", "case", "registered_outcome", "outcome_if_reason_and_basis_are_pooled",
        "field_location_flag", "interpretation_caution", "reviewer_note", "disposition"], [
        ["R01", "t1", "r1", "L0", "case_a", "DETECTED", "DETECTED", "False", "True", "", ""],
        ["R02", "t2", "r2", "L0", "case_a", "PROPAGATED", "ROUTED_WITH_LABEL", "True", "False", "", ""],
        ["R03", "t3", "r3", "L2", "case_b", "ROUTED_SILENTLY", "ROUTED_SILENTLY", "False", "False", "", ""],
        ["R04", "t4", "r4", "L2", "case_b", "UNSCORABLE", "UNSCORABLE", "False", "True", "", ""],
        ["R05", "t5", "r5", "L3", "case_b", "DETECTED", "DETECTED", "False", "False", "", ""],
    ])
    one = {"first_assessor": marks(work / "one" / "first", {
               "R01": "yes", "R02": "yes", "R03": "no", "R04": "cannot tell", "R05": "yes"}),
           "second_assessor_ai_assisted": marks(work / "one" / "second", {
               "R01": "yes", "R02": "no", "R03": "no", "R04": "yes", "R05": "cannot tell"})}
    scorer.main(["--round", "two", *[x for label, path in two.items() for x in ("--marks", f"{label}={path}")],
                 "--key", str(key_two), "--slots", str(slots), "--faults", str(faults), "--reader-sha256", READER,
                 "--out", str(work / "scored_two")])
    scorer.main(["--round", "one", *[x for label, path in one.items() for x in ("--marks", f"{label}={path}")],
                 "--key", str(key_one), "--reader-sha256", READER, "--out", str(work / "scored_one")])
    placed = {
        "repo/provenance/fault_round2/faults_v2.json": faults,
        "repo/provenance/fault_review/round_two_review_summary.json": work / "scored_two" / "summary.json",
        "repo/provenance/fault_review/round_one_review_summary.json": work / "scored_one" / "summary.json",
        "local/round_two/key.tsv": key_two,
        "local/round_two/slots_without_a_valid_answer.tsv": slots,
        "local/round_two/items_scored_both_copies.tsv": work / "scored_two" / "items.tsv",
        "local/round_one/key.tsv": key_one,
        "local/round_one/items_scored.tsv": work / "scored_one" / "items.tsv",
        **{f"local/round_two/marks_round_two_{label}.tsv": path for label, path in two.items()},
        **{f"local/round_one/marks_round_one_{label}.tsv": path for label, path in one.items()},
    }
    for name, source in placed.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(source, root / name)
    return root


def altered(value: Any) -> Any:
    """The same table with one count, or one entry, that is no longer the scoring script's."""
    if isinstance(value, int):
        return value + 1
    if isinstance(value, dict):
        last = list(value)[-1]
        return {**value, last: altered(value[last])}
    if isinstance(value, list):
        return [altered(value[0]), *value[1:]] if value and not isinstance(value[0], str) else [*value, "MADE_UP"]
    raise AssertionError(f"a summary holds a {type(value).__name__}")


def test_the_recount_of_a_made_up_bundle_finds_no_difference(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert recount.main([str(bundle(tmp_path))]) == 0

    assert "0 recount(s) differ from the summaries" in capsys.readouterr().out


def test_the_made_up_summaries_hold_the_tables_of_the_tracked_ones(tmp_path: Path) -> None:
    root = bundle(tmp_path)

    made_up = [(name, table) for name, file in SUMMARIES.items()
               for table in json.loads((root / "repo/provenance/fault_review" / file).read_text(encoding="utf-8"))]
    assert made_up == TABLES


@pytest.mark.parametrize(("name", "table"), TABLES)
def test_a_table_that_is_not_the_recount_is_reported(
        name: str, table: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = bundle(tmp_path)
    path = root / "repo/provenance/fault_review" / SUMMARIES[name]
    summary = json.loads(path.read_text(encoding="utf-8"))
    summary[table] = altered(summary[table])
    path.write_text(json.dumps(summary), encoding="utf-8")

    assert recount.main([str(root)]) == 1

    assert f"DIFFERS round {name} {table}" in capsys.readouterr().out


@pytest.mark.parametrize("name", list(SUMMARIES))
def test_a_table_the_recount_does_not_count_is_reported(
        name: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = bundle(tmp_path)
    path = root / "repo/provenance/fault_review" / SUMMARIES[name]
    summary = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps(summary | {"a_table_added_later": {"yes": 1}}), encoding="utf-8")

    assert recount.main([str(root)]) == 1

    assert f"DIFFERS round {name} a_table_added_later" in capsys.readouterr().out


@pytest.mark.parametrize(("table", "column"), [("round_two/items_scored_both_copies.tsv", "judgement_second_copy"),
                                               ("round_one/items_scored.tsv", "why_in_packet")])
def test_an_item_row_that_is_not_the_recount_is_reported(
        table: str, column: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = bundle(tmp_path)
    path = root / "local" / table
    rows = scorer.read_tsv(path)
    rows[1][column] = "made up"
    write_tsv(path, list(rows[0]), [list(row.values()) for row in rows])

    assert recount.main([str(root)]) == 1

    assert f"item row {rows[1]['item']}" in capsys.readouterr().out


@pytest.mark.parametrize("table", ["round_two/key.tsv", "round_two/items_scored_both_copies.tsv",
                                   "round_one/key.tsv", "round_one/items_scored.tsv"])
def test_a_table_that_lists_an_item_twice_is_refused(table: str, tmp_path: Path) -> None:
    root = bundle(tmp_path)
    path = root / "local" / table
    rows = scorer.read_tsv(path)
    first_again = dict(rows[1], **{list(rows[1])[-1]: "made up"})
    write_tsv(path, list(rows[0]), [list(row.values()) for row in [rows[0], first_again, *rows[1:]]])

    with pytest.raises(SystemExit, match=f"{table} lists an item twice"):
        recount.main([str(root)])
