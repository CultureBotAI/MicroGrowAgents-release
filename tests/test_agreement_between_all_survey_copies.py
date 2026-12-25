"""The table and Cohen's kappa of every pair of copies of one survey, from a review summary's pair counts (#2019)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from scripts.adhoc import agreement_between_all_survey_copies_20261219 as every_pair
from scripts.adhoc import agreement_between_survey_copies_20261218 as one_pair

PAIRS = {
    "first / second": {"yes / yes": 2, "no / no": 1, "yes / no": 1},
    "first / model-a": {"yes / yes": 3, "no / yes": 1},
    "second / model-a": {"yes / yes": 2, "no / yes": 2},
}


def _summary(folder: Path, pairs: dict[str, dict[str, int]], items: int = 4) -> Path:
    path = folder / "summary.json"
    path.write_text(json.dumps({"items": items, "copies_side_by_side": pairs}), encoding="utf-8")
    return path


def test_every_pair_of_the_summary_gets_the_table_and_kappa_of_the_one_pair_script(tmp_path: Path) -> None:
    summary = _summary(tmp_path, PAIRS)
    out = tmp_path / "agreement.json"

    assert every_pair.main(["--summary", str(summary), "--out", str(out)]) == 0
    record = json.loads(out.read_text(encoding="utf-8"))

    assert record["summary_sha256"] == hashlib.sha256(summary.read_bytes()).hexdigest()
    assert record["copies"] == ["first", "second", "model-a"]
    assert [pair["copies"] for pair in record["pairs"]] == list(PAIRS)
    for pair in record["pairs"]:
        expected = one_pair.agreement(pair["copies"], PAIRS[pair["copies"]])
        assert pair == {key: value for key, value in expected.items() if key != "what"}
    assert record["pairs"][0]["kappa_exact"] == "1/2"
    # A copy that says yes to every item agrees with any other copy exactly as often as chance would: kappa is 0.
    assert record["pairs"][1]["kappa_exact"] == "0" and record["pairs"][2]["kappa_exact"] == "0"
    assert record["items"] == 4


def test_the_record_is_printed_when_no_file_is_named_and_never_written_over(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    summary = _summary(tmp_path, PAIRS)

    assert every_pair.main(["--summary", str(summary)]) == 0
    assert len(json.loads(capsys.readouterr().out)["pairs"]) == 3

    out = tmp_path / "agreement.json"
    out.write_text("kept", encoding="utf-8")
    with pytest.raises(SystemExit, match="refusing to overwrite"):
        every_pair.main(["--summary", str(summary), "--out", str(out)])
    assert out.read_text(encoding="utf-8") == "kept"


@pytest.mark.parametrize(("pairs", "items", "message"), [
    ({}, 4, "no copies_side_by_side"),
    (PAIRS, 5, "the summary has 5"),
    ({"first / second": {"yes / perhaps": 4}}, 4, "not a judgement"),
    ({"first / second": [1, 2]}, 4, "not a mapping"),
])
def test_a_summary_it_cannot_read_is_refused(tmp_path: Path, pairs: dict, items: int, message: str) -> None:  # type: ignore[type-arg]
    with pytest.raises(SystemExit, match=message):
        every_pair.main(["--summary", str(_summary(tmp_path, pairs, items))])
