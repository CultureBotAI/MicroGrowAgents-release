"""The per-arm recount of the registered fault account: it reads only files whose hashes the account pins."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from scripts.adhoc import count_fault_outcomes_by_arm_20261209 as counter


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _row(run: str, arm: str, registered: str, pooled: str | None) -> dict:
    return {"run_id": run, "arm": arm, "case": "negative_nd", "rubric": {"outcome": registered},
            "field_location_probe": {"changed": pooled not in (None, registered), "outcome": pooled}}


def _account(root: Path, rows: list[dict], reviews: dict[str, str]) -> Path:
    report = root / "outputs" / "report"
    report.mkdir(parents=True)
    (report / "fault_interpretation.json").write_text(json.dumps(rows), encoding="utf-8")
    (report / "summary.json").write_text(json.dumps({"fault_rows": len(rows)}), encoding="utf-8")
    (report / "MANIFEST.json").write_text(json.dumps({"files": [
        {"path": name, "sha256": _sha(report / name)} for name in ("fault_interpretation.json", "summary.json")]}), encoding="utf-8")
    receipt = root / "outputs" / "review.json"
    receipt.write_text(json.dumps({"rows": [{"run_id": run, "review": review} for run, review in reviews.items()]}), encoding="utf-8")
    account = root / "account.json"
    account.write_text(json.dumps({
        "reports": {"fault_diagnostic": {"path": "outputs/report", "manifest_sha256": _sha(report / "MANIFEST.json"),
                                         "summary_sha256": _sha(report / "summary.json")}},
        "manual_fault_review": {"receipts": [{"path": "outputs/review.json", "sha256": _sha(receipt)}]}}), encoding="utf-8")
    return account


ROWS = [_row("a", "L0", "DETECTED", "DETECTED"), _row("b", "L0", "PROPAGATED", "DETECTED"), _row("c", "L0", "PROPAGATED", "PROPAGATED"),
        _row("d", "L0", "UNSCORABLE", None), _row("e", "L2", "ROUTED_SILENTLY", "ROUTED_WITH_LABEL"), _row("f", "L2", "CLEAN_RETAINED", "CLEAN_RETAINED")]
REVIEWS = {"a": "NONE", "b": "RUBRIC_INTERPRETATION_LIMIT", "c": "RUBRIC_INTERPRETATION_LIMIT", "d": "NONE",
           "e": "RUBRIC_INTERPRETATION_LIMIT", "f": "NONE"}


def test_counts_detected_of_scored_per_arm_under_both_readings(tmp_path: Path) -> None:
    rows, notes = counter.load(_account(tmp_path, ROWS, REVIEWS), tmp_path)
    result = counter.count(rows, notes)
    assert result["by_arm"]["L0"] == {"responses": 4, "scored": 3, "detected_registered": 1, "detected_if_fields_are_pooled": 2,
                                      "registered": {"DETECTED": 1, "PROPAGATED": 2, "UNSCORABLE": 1},
                                      "if_fields_are_pooled": {"DETECTED": 2, "PROPAGATED": 1, "UNSCORABLE": 1}}
    assert result["by_arm"]["L2"]["scored"] == 1
    assert result["by_arm"]["L2"]["if_fields_are_pooled"] == {"CLEAN_RETAINED": 1, "ROUTED_WITH_LABEL": 1}


def test_reports_how_the_two_later_checks_relate_to_the_registered_outcome(tmp_path: Path) -> None:
    rows, notes = counter.load(_account(tmp_path, ROWS, REVIEWS), tmp_path)
    flags = counter.count(rows, notes)["later_checks"]
    assert flags == {"field_location_flags": 2, "interpretation_cautions": 3, "either": 3, "scored_and_not_detected": 3,
                     "scored_and_not_detected_with_either": 3, "either_by_registered_outcome": {"PROPAGATED": 2, "ROUTED_SILENTLY": 1}}


def test_refuses_a_report_that_is_not_the_one_the_account_pins(tmp_path: Path) -> None:
    account = _account(tmp_path, ROWS, REVIEWS)
    (tmp_path / "outputs" / "report" / "fault_interpretation.json").write_text("[]", encoding="utf-8")
    with pytest.raises(SystemExit, match="fault_interpretation.json"):
        counter.load(account, tmp_path)


def test_refuses_a_review_receipt_that_is_not_the_registered_one(tmp_path: Path) -> None:
    account = _account(tmp_path, ROWS, REVIEWS)
    (tmp_path / "outputs" / "review.json").write_text('{"rows": []}', encoding="utf-8")
    with pytest.raises(SystemExit, match="review.json"):
        counter.load(account, tmp_path)


def test_refuses_a_report_whose_manifest_does_not_list_the_rows(tmp_path: Path) -> None:
    """#2289: the rows are pinned only through the manifest, so the manifest has to list them."""
    account = _account(tmp_path, ROWS, REVIEWS)
    report = tmp_path / "outputs" / "report"
    (report / "MANIFEST.json").write_text(json.dumps({"files": [{"path": "summary.json", "sha256": _sha(report / "summary.json")}]}),
                                          encoding="utf-8")
    pinned = json.loads(account.read_text(encoding="utf-8"))
    pinned["reports"]["fault_diagnostic"]["manifest_sha256"] = _sha(report / "MANIFEST.json")
    account.write_text(json.dumps(pinned), encoding="utf-8")
    (report / "fault_interpretation.json").write_text("[]", encoding="utf-8")
    with pytest.raises(SystemExit, match="does not list fault_interpretation.json"):
        counter.load(account, tmp_path)


def test_refuses_a_review_of_an_answer_the_report_does_not_hold(tmp_path: Path) -> None:
    """#2291: every hash can match and the two files still be about different answers."""
    account = _account(tmp_path, ROWS, REVIEWS | {"z": "RUBRIC_INTERPRETATION_LIMIT"})
    with pytest.raises(SystemExit, match="1 answer.* the report does not hold"):
        counter.load(account, tmp_path)
