"""The check behind #1869's table (scripts/adhoc/list_candidate_paths_absent_from_public_tree_1869.py)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts.adhoc import list_candidate_paths_absent_from_public_tree_1869 as listing


def test_it_lists_each_2026_11_26_record_path_and_whether_the_tree_has_it(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    record = {
        "derived_from": {"path": "provenance/deposit/candidate_2026-11-26.json"},
        "notes": ["provenance/deposit/successor_additions_2026-11-26.json gives each pin.",
                  "provenance/deposit/successor_additions_2026-11-26.json again"],
        "other": "provenance/deposit/candidate_2026-12-02.json",
    }
    (tmp_path / "record.json").write_text(json.dumps(record), encoding="utf-8")
    tree = tmp_path / "tree"
    (tree / "provenance/deposit").mkdir(parents=True)
    (tree / "provenance/deposit/candidate_2026-11-26.json").write_text("{}", encoding="utf-8")
    assert listing.main([str(tmp_path / "record.json"), str(tree)]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines == [
        "IN TREE  provenance/deposit/candidate_2026-11-26.json  <- .derived_from.path",
        "ABSENT   provenance/deposit/successor_additions_2026-11-26.json  <- .notes[]",
    ]


def test_it_asks_for_both_arguments(capsys: pytest.CaptureFixture[str]) -> None:
    assert listing.main([]) == 2
    assert "usage" in capsys.readouterr().err
