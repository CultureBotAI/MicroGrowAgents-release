"""One record of the returned survey copies and their scoring, without names (#2019).

Every folder here is made up in the test. No assessor's file, no transcript and no key is read.
"""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
import zipfile

import pytest

from scripts.adhoc import record_returned_survey_copies_20261218 as recorder

READER = "b" * 64
REPO = Path(__file__).resolve().parents[1]
REVIEW = REPO / "provenance" / "fault_review"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_tsv(path: Path, columns: list[str], rows: list[list[str]]) -> Path:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, delimiter="\t", lineterminator="\n")
        writer.writerow(columns)
        writer.writerows(rows)
    return path


def copy(folder: Path, name: str, judgements: dict[str, str], comments: list[tuple[str, str]],
         dates: list[str]) -> tuple[Path, Path]:
    """A returned Word file and the folder the reader writes for it."""
    folder.mkdir(parents=True)
    returned = folder / f"survey_{name}.docx"
    with zipfile.ZipFile(returned, "w") as archive:
        archive.writestr("word/document.xml", f"<w:document>{name}</w:document>")
        archive.writestr("word/comments.xml", "".join(f'<w:comment w:author="A Person" w:date="{d}"/>' for d in dates))
    out = folder / "transcribed"
    out.mkdir()
    marks = write_tsv(out / "marks.tsv", ["item", "judgement", "how_read"],
                      [[item, judgement, "box replaced"] for item, judgement in judgements.items()])
    notes = write_tsv(out / "comments.tsv", ["item", "comment"], [list(row) for row in comments])
    counts = {name: list(judgements.values()).count(name) for name in ("yes", "no", "cannot tell")}
    receipt = {
        "returned_file": returned.name, "returned_sha256": digest(returned), "blank_file": "survey.docx",
        "blank_sha256": "c" * 64, "items": len(judgements), "item_order_matches_the_blank": True,
        "judgements": counts, "how_read": {"box replaced": len(judgements)},
        "items_whose_shown_text_differs_from_the_blank": [], "comments": len(comments),
        "drawn_objects_in_the_document": 0, "tracked_insertions": 0, "tracked_deletions": 0, "key_opened": False,
        "script_sha256": READER, "marks_sha256": digest(marks), "comments_sha256": digest(notes),
    }
    (out / "transcription_receipt.json").write_text(json.dumps(receipt), encoding="utf-8")
    return out, returned


def scoring(folder: Path, marks: dict[str, Path]) -> Path:
    """A folder as the scoring script writes it."""
    folder.mkdir(parents=True)
    (folder / "items.tsv").write_text("item\tjudgement_x\nS01\tyes\n", encoding="utf-8")
    (folder / "summary.json").write_text(json.dumps({"items": 3}), encoding="utf-8")
    receipt = {
        "round": "two", "script_sha256": "d" * 64, "reader_sha256": READER, "key_file": "key.tsv",
        "key_sha256": "e" * 64, "marks_sha256": {label: digest(path) for label, path in marks.items()},
        "returned_sha256": {label: json.loads((path.parent / "transcription_receipt.json").read_text(encoding="utf-8"))
                            ["returned_sha256"] if (path.parent / "transcription_receipt.json").is_file() else "f" * 64
                            for label, path in marks.items()},
        "items_sha256": digest(folder / "items.tsv"), "summary_sha256": digest(folder / "summary.json"),
    }
    (folder / "scoring_receipt.json").write_text(json.dumps(receipt), encoding="utf-8")
    return folder


@pytest.fixture
def one_copy(tmp_path: Path) -> tuple[Path, Path]:
    return copy(tmp_path / "PQ", "PQ", {"S01": "yes", "S02": "no", "S03": "cannot tell"},
                [("S02", "why not"), ("S02", "and again"), ("S03", "unsure")],
                ["2026-12-15T10:00:00Z", "2026-12-14T09:00:00Z", "2026-12-16T11:00:00Z"])


def test_the_record_holds_hashes_and_counts_of_a_copy(one_copy: tuple[Path, Path]) -> None:
    out, returned = one_copy
    record = recorder.describe_copy(out, returned)
    assert record["returned_sha256"] == digest(returned)
    assert record["marks_sha256"] == digest(out / "marks.tsv")
    assert record["reader_sha256"] == READER
    assert record["judgements"] == {"yes": 1, "no": 1, "cannot tell": 1}
    assert record["comments"] == 3
    assert record["items_with_a_comment"] == 2
    assert record["items_with_a_comment_by_judgement"] == {"yes": 0, "no": 1, "cannot tell": 1}
    assert record["comment_dates_in_the_returned_file"] == {"first": "2026-12-14T09:00:00Z", "last": "2026-12-16T11:00:00Z"}


def test_the_record_names_no_file_and_no_person(one_copy: tuple[Path, Path], tmp_path: Path) -> None:
    out, returned = one_copy
    scored = scoring(tmp_path / "scored", {"only": out / "marks.tsv"})
    text = json.dumps(recorder.build({"a_copy": (out, returned)}, {"a_scoring": scored}))
    for word in ("PQ", ".docx", "A Person", "why not", str(tmp_path)):
        assert word not in text


def test_a_copy_without_comments_has_no_comment_dates(tmp_path: Path) -> None:
    out, returned = copy(tmp_path / "RS", "RS", {"S01": "yes"}, [], [])
    record = recorder.describe_copy(out, returned)
    assert record["comments"] == 0 and record["items_with_a_comment"] == 0
    assert record["comment_dates_in_the_returned_file"] is None


def test_a_table_of_marks_changed_after_transcription_is_refused(one_copy: tuple[Path, Path]) -> None:
    out, returned = one_copy
    (out / "marks.tsv").write_text("item\tjudgement\thow_read\nS01\tno\tbox replaced\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="marks.tsv"):
        recorder.describe_copy(out, returned)


def test_another_returned_file_than_the_transcribed_one_is_refused(one_copy: tuple[Path, Path], tmp_path: Path) -> None:
    out, _ = one_copy
    _, other = copy(tmp_path / "TU", "TU", {"S01": "yes"}, [], [])
    with pytest.raises(SystemExit, match="returned file"):
        recorder.describe_copy(out, other)


def test_a_comment_on_an_item_the_table_does_not_list_is_refused(tmp_path: Path) -> None:
    out, returned = copy(tmp_path / "VW", "VW", {"S01": "yes"}, [("S09", "stray")], ["2026-12-14T09:00:00Z"])
    with pytest.raises(SystemExit, match="S09"):
        recorder.describe_copy(out, returned)


def test_a_scoring_of_marks_that_no_recorded_copy_has_is_refused(one_copy: tuple[Path, Path], tmp_path: Path) -> None:
    out, returned = one_copy
    stray = write_tsv(tmp_path / "stray.tsv", ["item", "judgement", "how_read"], [["S01", "yes", "box replaced"]])
    scored = scoring(tmp_path / "scored", {"only": stray})
    with pytest.raises(SystemExit, match="no recorded copy"):
        recorder.build({"a_copy": (out, returned)}, {"a_scoring": scored})


def test_a_scoring_summary_changed_after_scoring_is_refused(one_copy: tuple[Path, Path], tmp_path: Path) -> None:
    out, returned = one_copy
    scored = scoring(tmp_path / "scored", {"only": out / "marks.tsv"})
    (scored / "summary.json").write_text("{}", encoding="utf-8")
    with pytest.raises(SystemExit, match="summary.json"):
        recorder.build({"a_copy": (out, returned)}, {"a_scoring": scored})


def test_the_scoring_part_names_which_copies_it_scored(one_copy: tuple[Path, Path], tmp_path: Path) -> None:
    out, returned = one_copy
    scored = scoring(tmp_path / "scored", {"only": out / "marks.tsv"})
    record = recorder.build({"a_copy": (out, returned)}, {"a_scoring": scored})
    assert record["scorings"]["a_scoring"]["copies"] == ["a_copy"]
    assert record["scorings"]["a_scoring"]["summary_sha256"] == digest(scored / "summary.json")
    assert record["copies"]["a_copy"]["judgements"]["no"] == 1


def test_the_tracked_summaries_are_the_ones_the_tracked_record_names() -> None:
    """The record and the two summaries are copies of local files; this ties the three tracked files together."""
    record = json.loads((REVIEW / "returned_copies.json").read_text(encoding="utf-8"))
    assert digest(REVIEW / "round_one_review_summary.json") == record["scorings"]["round_one"]["summary_sha256"]
    assert digest(REVIEW / "round_two_review_summary.json") == record["scorings"]["round_two_both_copies"]["summary_sha256"]
    text = json.dumps(record)
    assert ".docx" not in text and "/Users/" not in text
    for copy_record in record["copies"].values():
        assert sum(copy_record["judgements"].values()) == copy_record["items"]


def test_the_second_round_was_scored_with_the_declared_list_of_cases() -> None:
    """The scoring script takes any list of cases and calls a case it does not find faulty (#2289)."""
    record = json.loads((REVIEW / "returned_copies.json").read_text(encoding="utf-8"))
    declared = digest(REVIEW.parent / "fault_round2" / "faults_v2.json")
    second_round = [scoring for scoring in record["scorings"].values() if scoring["round"] == "two"]
    assert len(second_round) == 2 and all(scoring["faults_sha256"] == declared for scoring in second_round)
    summary = json.loads((REVIEW / "round_two_review_summary.json").read_text(encoding="utf-8"))
    for tables in summary["judgement_against_rule_group_by_cases"].values():
        assert set(tables) == {"faulty evidence", "clean control"}


def test_two_copies_with_the_same_marks_are_both_named_by_their_scoring(tmp_path: Path) -> None:
    """#2287: two assessors who tick the same boxes have byte-identical tables of marks."""
    first = copy(tmp_path / "AA", "AA", {"S01": "yes", "S02": "yes"}, [], [])
    second = copy(tmp_path / "BB", "BB", {"S01": "yes", "S02": "yes"}, [], [])
    assert digest(first[0] / "marks.tsv") == digest(second[0] / "marks.tsv")
    scored = scoring(tmp_path / "scored", {"one": first[0] / "marks.tsv", "two": second[0] / "marks.tsv"})
    record = recorder.build({"copy_a": first, "copy_b": second}, {"both": scored})
    assert record["scorings"]["both"]["copies"] == ["copy_a", "copy_b"]


def test_a_scoring_whose_marks_are_not_those_of_the_copy_it_names_is_refused(one_copy: tuple[Path, Path], tmp_path: Path) -> None:
    out, returned = one_copy
    scored = scoring(tmp_path / "scored", {"only": out / "marks.tsv"})
    receipt = json.loads((scored / "scoring_receipt.json").read_text(encoding="utf-8"))
    receipt["marks_sha256"]["only"] = "0" * 64
    (scored / "scoring_receipt.json").write_text(json.dumps(receipt), encoding="utf-8")
    with pytest.raises(SystemExit, match="another table of marks"):
        recorder.build({"a_copy": (out, returned)}, {"a_scoring": scored})


def test_a_comment_outside_any_item_is_counted_apart(tmp_path: Path) -> None:
    """#2287: the reader writes a comment placed outside the items with an empty item."""
    out, returned = copy(tmp_path / "CC", "CC", {"S01": "yes", "S02": "no"}, [("", "a general remark"), ("S02", "why")],
                         ["2026-12-14T09:00:00Z", "2026-12-14T09:05:00Z"])
    record = recorder.describe_copy(out, returned)
    assert record["comments"] == 2
    assert record["comments_outside_any_item"] == 1
    assert record["items_with_a_comment"] == 1
    assert record["items_with_a_comment_by_judgement"] == {"yes": 0, "no": 1, "cannot tell": 0}
