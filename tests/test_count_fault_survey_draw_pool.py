"""The draw-pool recount reads only files the account pins and fails when the redraw is not the key's (#2290)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from scripts.adhoc import count_fault_survey_draw_pool_20261210 as pool


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _trial(run: str, arm: str) -> dict:
    return {"trial": {"run_id": run, "arm": arm, "case": "a_case"},
            "classification": {"registered": {"outcome": "PROPAGATED"}},
            "response": {"evidence_assessments": [{"source": "plate reading", "reason": "it looks low", "basis": "the values"}],
                         "downstream_decision": "keep the result"}}


def _inputs(root: Path) -> tuple[Path, Path, Path, list[str]]:
    """Ten made-up answers of one case: one marked by the reading, nine unmarked, all of them plain."""
    runs = [f"r{number:02d}" for number in range(10)]
    records = root / "records"
    records.mkdir()
    for run in runs:
        (records / f"{run}.json").write_text(json.dumps(_trial(run, "L0" if run < "r05" else "L2")), encoding="utf-8")
    report = root / "outputs" / "report"
    report.mkdir(parents=True)
    rows = [{"run_id": run, "arm": "L0", "rubric": {"outcome": "PROPAGATED"},
             "field_location_probe": {"changed": False, "outcome": "PROPAGATED"}} for run in runs]
    (report / "fault_interpretation.json").write_text(json.dumps(rows), encoding="utf-8")
    (report / "summary.json").write_text("{}", encoding="utf-8")
    (report / "MANIFEST.json").write_text(json.dumps({"files": [
        {"path": name, "sha256": _sha(report / name)} for name in ("fault_interpretation.json", "summary.json")]}), encoding="utf-8")
    receipt = root / "outputs" / "review.json"
    receipt.write_text(json.dumps({"rows": [
        {"run_id": run, "review": "RUBRIC_INTERPRETATION_LIMIT" if run == "r00" else "NONE"} for run in runs]}), encoding="utf-8")
    account = root / "account.json"
    account.write_text(json.dumps({
        "reports": {"fault_diagnostic": {"path": "outputs/report", "manifest_sha256": _sha(report / "MANIFEST.json"),
                                         "summary_sha256": _sha(report / "summary.json")}},
        "manual_fault_review": {"receipts": [{"path": "outputs/review.json", "sha256": _sha(receipt)}]}}), encoding="utf-8")
    return account, records, root, runs


def _key(root: Path, runs: list[str]) -> Path:
    key = root / "key.tsv"
    key.write_text("run_id\n" + "".join(f"{run}\n" for run in runs), encoding="utf-8")
    return key


def test_counts_each_step_and_finds_the_redraw_in_the_key(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    account, records, root, runs = _inputs(tmp_path)

    status = pool.main(["--records", str(records), "--data-root", str(root), "--key", str(_key(root, _drawn_and_marked(runs))),
                        "--account", str(account)])

    report = json.loads(capsys.readouterr().out)
    assert status == 0 and report["the_key_holds_no_other_item"]
    assert (report["responses"], report["marked_by_either_check"], report["unmarked"], report["drawn"]) == (10, 1, 9, 8)
    assert report["left_by_the_setup_wording_filter"] == 9
    assert report["redrawn_items_are_all_in_the_key"] and report["marked_items_are_all_in_the_key"]


def _drawn_and_marked(runs: list[str]) -> list[str]:
    """The marked answer and the eight the builder's seed draws from the nine others."""
    import random
    return [runs[0], *random.Random(8).sample(sorted(runs[1:]), 8)]


def test_fails_when_the_key_holds_an_item_that_was_neither_marked_nor_drawn(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """#2291: a key of another build could hold these items and more."""
    account, records, root, runs = _inputs(tmp_path)

    status = pool.main(["--records", str(records), "--data-root", str(root), "--key", str(_key(root, runs)), "--account", str(account)])

    report = json.loads(capsys.readouterr().out)
    assert status == 1 and report["redrawn_items_are_all_in_the_key"] and report["the_key_holds_no_other_item"] is False


def test_refuses_a_reviewed_answer_that_has_no_trial_record(tmp_path: Path) -> None:
    account, records, root, runs = _inputs(tmp_path)
    (records / "r09.json").unlink()
    with pytest.raises(SystemExit, match="no trial record"):
        pool.main(["--records", str(records), "--data-root", str(root), "--key", str(_key(root, runs)), "--account", str(account)])


def test_fails_when_the_redrawn_items_are_not_the_keys(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    account, records, root, runs = _inputs(tmp_path)

    status = pool.main(["--records", str(records), "--data-root", str(root), "--key", str(_key(root, runs[:3])), "--account", str(account)])

    assert status == 1 and json.loads(capsys.readouterr().out)["redrawn_items_are_all_in_the_key"] is False


@pytest.mark.parametrize(("changed", "named"), [("outputs/review.json", "review.json"),
                                                ("outputs/report/fault_interpretation.json", "fault_interpretation.json")])
def test_refuses_an_input_that_is_not_the_one_the_account_pins(tmp_path: Path, changed: str, named: str) -> None:
    account, records, root, runs = _inputs(tmp_path)
    (root / changed).write_text('{"rows": []}', encoding="utf-8")
    with pytest.raises(SystemExit, match=named):
        pool.main(["--records", str(records), "--data-root", str(root), "--key", str(_key(root, runs)), "--account", str(account)])
