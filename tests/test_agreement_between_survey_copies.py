"""The table of two survey copies' judgements and Cohen's kappa, from a review summary's pair counts (#2019)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from scripts.adhoc import agreement_between_survey_copies_20261218 as agreement

REPO = Path(__file__).resolve().parents[1]
REVIEW = REPO / "provenance" / "fault_review"


def _summary(folder: Path, pairs: dict[str, dict[str, int]]) -> Path:
    path = folder / "summary.json"
    path.write_text(json.dumps({"items": 4, "copies_side_by_side": pairs}), encoding="utf-8")
    return path


def test_the_table_and_kappa_of_made_up_pairs() -> None:
    record = agreement.agreement("first / second", {"yes / yes": 2, "no / no": 1, "yes / no": 1})

    assert record["rows"] == "first" and record["columns"] == "second"
    assert record["table"]["yes"] == {"yes": 2, "no": 1, "cannot tell": 0}
    assert record["table"]["no"] == {"yes": 0, "no": 1, "cannot tell": 0}
    assert record["row_totals"] == {"yes": 3, "no": 1, "cannot tell": 0}
    assert record["column_totals"] == {"yes": 2, "no": 2, "cannot tell": 0}
    assert (record["items"], record["same_judgement"]) == (4, 3)
    assert record["observed_agreement_exact"] == "3/4"
    assert record["expected_agreement_exact"] == "1/2"  # (3 * 2 + 1 * 2 + 0 * 0) / 4 ** 2
    assert record["kappa_exact"] == "1/2" and record["kappa"] == 0.5


def test_kappa_can_be_negative() -> None:
    record = agreement.agreement("a / b", {"yes / no": 1, "no / yes": 1})

    assert record["same_judgement"] == 0
    assert record["kappa_exact"] == "-1" and record["kappa"] == -1.0


def test_kappa_is_not_defined_when_every_judgement_is_the_same() -> None:
    record = agreement.agreement("a / b", {"yes / yes": 5})

    assert record["expected_agreement_exact"] == "1"
    assert record["kappa"] is None and record["kappa_exact"] is None


@pytest.mark.parametrize(
    ("label", "pairs", "message"),
    [
        ("a / b", {"yes / maybe": 1}, "not a judgement"),
        ("a / b", {"yes": 1}, "not a pair"),
        ("a / b", {"yes / yes": -1}, "not a count"),
        ("a / b", {"yes / yes": 1.5}, "not a count"),
        ("a / b", {"yes / yes": True}, "not a count"),
        ("a / b", {}, "no item"),
        ("a and b", {"yes / yes": 1}, "two copies"),
    ],
)
def test_pairs_it_cannot_read_are_refused(label: str, pairs: dict, message: str) -> None:
    with pytest.raises(SystemExit, match=message):
        agreement.agreement(label, pairs)


def test_the_record_names_its_summary_by_hash_and_is_not_written_twice(tmp_path: Path) -> None:
    summary = _summary(tmp_path, {"first / second": {"yes / yes": 3, "cannot tell / no": 1}})
    out = tmp_path / "agreement.json"

    assert agreement.main(["--summary", str(summary), "--out", str(out)]) == 0
    record = json.loads(out.read_text(encoding="utf-8"))
    assert record["summary_sha256"] == hashlib.sha256(summary.read_bytes()).hexdigest()
    assert record["items"] == 4 and record["table"]["cannot tell"]["no"] == 1

    with pytest.raises(SystemExit, match="refusing to overwrite"):
        agreement.main(["--summary", str(summary), "--out", str(out)])


def test_the_items_must_be_the_summarys(tmp_path: Path) -> None:
    summary = _summary(tmp_path, {"first / second": {"yes / yes": 3}})  # the summary says 4 items

    with pytest.raises(SystemExit, match="3 item.*summary has 4"):
        agreement.main(["--summary", str(summary)])


def test_a_summary_with_several_pairs_of_copies_needs_one_to_be_named(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    summary = _summary(tmp_path, {"a / b": {"yes / yes": 4}, "a / c": {"yes / no": 4}})

    with pytest.raises(SystemExit, match="--pair"):
        agreement.main(["--summary", str(summary)])
    with pytest.raises(SystemExit, match="no pair of copies named"):
        agreement.main(["--summary", str(summary), "--pair", "b / c"])
    assert agreement.main(["--summary", str(summary), "--pair", "a / c"]) == 0
    assert json.loads(capsys.readouterr().out)["same_judgement"] == 0


def test_the_tracked_record_is_what_the_script_gives_for_the_tracked_summary(capsys: pytest.CaptureFixture[str]) -> None:
    summary = REVIEW / "round_two_review_summary.json"
    tracked = (REVIEW / "round_two_agreement.json").read_text(encoding="utf-8")

    assert agreement.main(["--summary", str(summary)]) == 0
    assert capsys.readouterr().out == tracked

    record = json.loads(tracked)
    assert record["summary_sha256"] == hashlib.sha256(summary.read_bytes()).hexdigest()
    assert (record["rows"], record["columns"]) == ("declared_reviewer", "second_copy")
    assert (record["items"], record["same_judgement"]) == (44, 23)
    assert record["kappa_exact"] == "-8/69" and record["kappa"] == -0.1159
