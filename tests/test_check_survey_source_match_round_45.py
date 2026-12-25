"""The check of how the survey builder matched the tested source looks where the builder looked (#2297).

Every answer, case and key here is made up in the test.
"""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from scripts.adhoc import check_survey_source_match_round_45_20261218 as check

COLUMNS = ["item", "model", "arm", "case", "run_id", "rule_outcome", "answer_sha256"]


def folder(tmp_path: Path, source_in_the_case: str, sources_in_the_answer: list[str], *, answer_sha256: str | None = None) -> list[str]:
    """A results folder with one answer, its key and its list of cases, as the arguments of the check."""
    answer = {"evidence_assessments": [{"source": source} for source in sources_in_the_answer]}
    path = tmp_path / "results" / "sessions" / "run-1" / "answer.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(answer), encoding="utf-8")
    faults: dict[str, Any] = {"models": [{"id": "model-a"}],
                              "cases": [{"id": "case_one", "observation": {"source": source_in_the_case}}]}
    (tmp_path / "faults.json").write_text(json.dumps(faults), encoding="utf-8")
    with (tmp_path / "key.tsv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, delimiter="\t", lineterminator="\n")
        writer.writerow(COLUMNS)
        writer.writerow(["S01", "model-a", "L0", "case_one", "run-1", "DETECTED",
                         answer_sha256 or hashlib.sha256(path.read_bytes()).hexdigest()])
    return [str(tmp_path / "key.tsv"), str(tmp_path / "results"), str(tmp_path / "faults.json")]


def test_one_assessment_of_the_tested_source_is_one_exact_match(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert check.main(folder(tmp_path, "growth table", ["growth table", "a second table"])) == 0

    assert capsys.readouterr().out.strip() == "{'one exact match': 1}"


def test_a_source_the_builder_masked_is_not_an_exact_match(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The builder masks a maker's name in the answer before it looks for the tested source, so it finds none."""
    assert check.main(folder(tmp_path, "notes by Gemini", ["notes by Gemini", "a second table"])) == 0

    out = capsys.readouterr().out
    assert "S01\tmodel-a\tL0\tcase_one\tDETECTED\tas the builder matched 0, after strip and casefold 1, of 2" in out
    assert "'one exact match'" not in out


def test_a_source_that_differs_in_letter_case_is_reported(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert check.main(folder(tmp_path, "growth table", ["Growth Table "])) == 0

    assert "as the builder matched 0, after strip and casefold 1, of 1" in capsys.readouterr().out


def test_an_answer_that_is_not_the_one_the_key_names_is_refused(tmp_path: Path) -> None:
    with pytest.raises(SystemExit, match="S01: the answer file is not the one the key names"):
        check.main(folder(tmp_path, "growth table", ["growth table"], answer_sha256="0" * 64))
