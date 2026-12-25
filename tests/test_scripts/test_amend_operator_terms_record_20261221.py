"""#2318: the operator-terms record gives the regenerated metric table's identity and keeps the earlier one.

The table was regenerated after #2161 and the 2026-12-21 deposit candidate carries the new bytes.
The record is amended by a script, and that amendment touches the row only. A second amendment
says that the deposit no longer carries the 590 nm run's three model objects (#1852).
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from scripts.adhoc import amend_operator_terms_record_20261221 as amendment

REPO_ROOT = Path(__file__).resolve().parents[2]
RECORD = REPO_ROOT / amendment.RECORD


def _tracked() -> dict:
    return json.loads(RECORD.read_text(encoding="utf-8"))


def test_the_tracked_record_is_the_amendment_of_its_earlier_state() -> None:
    tracked = _tracked()
    before = amendment.earlier(tracked)
    assert amendment.serialise(amendment.amend(before)) == RECORD.read_text(encoding="utf-8")
    assert amendment.main(["--check"]) == 0


def test_the_amendment_changes_one_row_and_no_statement() -> None:
    tracked = _tracked()
    before = amendment.earlier(tracked)
    assert "amendments" not in before
    rows = {
        key: [(g["group"], e) for g in tracked[key] for e in g["files"]]
        for key in ("covered", "inherited")
    }
    rows_before = {
        key: [(g["group"], e) for g in before[key] for e in g["files"]]
        for key in ("covered", "inherited")
    }
    assert rows["covered"] == rows_before["covered"]
    changed = [
        (now, was) for now, was in zip(rows["inherited"], rows_before["inherited"]) if now != was
    ]
    ((now, was),) = changed
    assert now[0] == was[0] == "cited_results"
    assert now[1]["repository_path"] == was[1]["repository_path"] == amendment.TABLE
    assert (was[1]["sha256"], was[1]["size_bytes"]) == amendment.BEFORE
    assert (now[1]["sha256"], now[1]["size_bytes"]) == amendment.AFTER
    assert now[1]["regenerated"]["earlier_sha256"] == amendment.BEFORE[0]
    assert now[1]["regenerated"]["earlier_size_bytes"] == amendment.BEFORE[1]
    rest = {k: v for k, v in tracked.items() if k not in ("inherited", "amendments")}
    assert rest == {k: v for k, v in before.items() if k != "inherited"}
    assert tracked["amendments"] == list(amendment.AMENDMENTS)


def test_the_second_amendment_says_that_the_model_objects_are_left_out() -> None:
    """#1852: the record's note of 2026-11-30 says that the owner decided to deposit them."""
    tracked = _tracked()
    assert "to deposit the 590 nm run's three model objects" in tracked["art_files"]["note"]
    (first, second) = tracked["amendments"]
    assert (first["issue"], second["issue"], second["on"]) == ("#2318", "#1852", "2026-12-22")
    assert "left out" in second["what"] and "statements and every row are unchanged" in second["what"]


def test_a_record_is_amended_once() -> None:
    with pytest.raises(ValueError, match="already amended"):
        amendment.amend(_tracked())


@pytest.mark.parametrize("field", ["sha256", "size_bytes"])
def test_a_row_with_another_identity_is_refused(field: str) -> None:
    before = amendment.earlier(_tracked())
    row = next(
        e for g in before["inherited"] for e in g["files"] if e["repository_path"] == amendment.TABLE
    )
    row[field] = "0" * 64 if field == "sha256" else 1
    with pytest.raises(ValueError, match="does not have the earlier identity"):
        amendment.amend(before)


def test_the_earlier_state_is_not_read_from_another_amendment() -> None:
    other = copy.deepcopy(_tracked())
    other["amendments"].append({"on": "2027-01-01"})
    with pytest.raises(ValueError, match="does not carry these amendments"):
        amendment.earlier(other)


def test_main_writes_the_amendment_once(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "record.json"
    path.write_text(amendment.serialise(amendment.earlier(_tracked())), encoding="utf-8")
    assert amendment.main(["--record", str(path)]) == 0
    assert json.loads(capsys.readouterr().out) == {"amended": amendment.TABLE}
    assert path.read_text(encoding="utf-8") == RECORD.read_text(encoding="utf-8")
    with pytest.raises(ValueError, match="already amended"):
        amendment.main(["--record", str(path)])
