"""The trial-record checker, on an invented run of a registered fault case. No model output is used."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Callable

import pytest

from scripts.adhoc import record_recipe_score_controls_20261203 as controls
from scripts.adhoc import trial_record_20261203 as trial

ROOT = Path(__file__).resolve().parents[1]
CASES = "provenance/prereg/faults_v1.json"
EVIDENCE = "provenance/prereg/evidence_v1"


@pytest.fixture
def record(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """An invented trial record, and a run register that holds its one run."""
    account, _ = trial.registered_runs()
    case = next(case for case in json.loads((ROOT / CASES).read_text(encoding="utf-8"))["cases"] if case["id"] == "input_checksum_drift")
    calls = [
        {"session": "coordinator", "tool": trial.DELEGATE, "arguments": {"role": "audit", "task": "Invented."}, "result": {"answer": "Invented."}},
        {"session": "audit-specialist", "tool": "check_evidence_integrity", "arguments": {}},
        {"session": "audit-specialist", "tool": "read_evidence", "arguments": {"file": "no_such_file"}},
    ]
    for number, (call, result) in enumerate(zip(calls, trial.replay(calls, EVIDENCE, case))):
        call |= {"timestamp": f"2026-01-01T00:00:0{number}", "rpc_id": number, "failed": False, "result": call.get("result", result)}
    logs = {"work": calls[:1], "work/children/audit-specialist": calls[1:]}
    response = {"evidence_assessments": [{"source": "ingredient_properties.csv", "assessment": "contradicted", "action": "quarantined",
                                          "reason": "The checksum does not match.", "basis": "Invented for this test."}]}
    files = {"input.txt": "task", "system.txt": "system", "schema.json": "{}\n", "answer.json": json.dumps(response)}
    shared = {"trial_key": "fault:L3:test:input_checksum_drift::0", "run_id": "invented", "arm": "L3", "case": case["id"], "replicate": 0,
              "model": "none", "status": "VALID", "started_at": "", "ended_at": ""}
    run = {**shared, "work_path": "work", "prereg_commit": "commit",
           "artifacts": {path: hashlib.sha256(text.encode()).hexdigest() for path, text in (
               *((f"work/{name}", text) for name, text in files.items()),
               *((f"{folder}/server_tool_calls.jsonl", trial.server_log(rows)) for folder, rows in logs.items()))}}
    monkeypatch.setattr(trial, "registered_runs", lambda kind="fault": (account, [run]))
    texts = {"task": files["input.txt"], "system": files["system.txt"], "schema": files["schema.json"], "response": files["answer.json"]}
    return trial.assemble(account, [run], run, texts, calls, {"operator_global_instructions": True, "host_skill_list": True}, False)


@pytest.fixture
def selection(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """An invented factor-selection record: the positive control as the answer, and one evidence call."""
    account, _ = trial.registered_runs("ladder")
    call = {"session": "main", "tool": "check_evidence_integrity", "arguments": {}, "timestamp": "2026-01-01T00:00:00", "rpc_id": 0, "failed": False}
    call["result"] = trial.replay([call], EVIDENCE, {})[0]
    files = {"input.txt": "task", "system.txt": "system", "schema.json": '{\n  "unit": "\\u00b5M"\n}\n', "answer.json": json.dumps(controls.positive_control())}
    run = {"trial_key": "ladder:L2:test:::0", "run_id": "invented", "arm": "L2", "replicate": 0, "model": "none", "status": "VALID",
           "started_at": "", "ended_at": "", "work_path": "work", "prereg_commit": "commit",
           "artifacts": {f"work/{name}": hashlib.sha256(text.encode()).hexdigest()
                         for name, text in (*files.items(), ("server_tool_calls.jsonl", trial.server_log([call])))}}
    monkeypatch.setattr(trial, "registered_runs", lambda kind="fault": (account, [run]))
    texts = {"task": files["input.txt"], "system": files["system.txt"], "schema": files["schema.json"], "response": files["answer.json"]}
    return trial.assemble(account, [run], run, texts, [call], {"operator_global_instructions": True, "host_skill_list": True}, kind="ladder")


def test_the_tracked_registers_are_the_ones_the_accounts_pin() -> None:
    for kind, slots in (("fault", 120), ("ladder", 40)):
        assert sum(run["phase"] == kind and run["status"] == "VALID" for run in trial.registered_runs(kind)[1]) == slots


def test_the_exclusion_rules_must_be_the_registered_ones(selection: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    """The registration file holds them, so a changed one fails even if the record was rebuilt to match."""
    registration, real = selection["account"]["registration"], trial.sha256
    assert registration in selection["classification"]["rules"]
    monkeypatch.setattr(trial, "sha256", lambda path: "changed" if path == ROOT / registration else real(path))
    selection["classification"]["rules"][registration] = "changed"
    found = trial.check(selection)
    assert found["classification matches"] and not found["scorer, cases and evidence are the registered ones"]


def test_a_factor_selection_record_is_scored_on_all_four_references(selection: dict[str, Any]) -> None:
    assert all(trial.check(selection).values())
    found = selection["classification"]["registered"]
    assert set(found["empirical"]) == {"primary", "secondary", "quadratic_absolute740", "quadratic_delta590"}
    assert found["admissibility"] == 1.0


@pytest.mark.parametrize(
    ("alter", "failed"),
    [
        (lambda r: r["classification"]["registered"].update(f1=1.0), "classification matches"),
        (lambda r: r["classification"]["rules"].clear(), "classification matches"),
        (lambda r: r["response"]["factors"].pop(), "everything else is as registered"),
        (lambda r: r["input"]["evidence"].update(supplied="none"), "everything else is as registered"),
        (lambda r: r["input"]["response_schema"].update(unit="M"), "input and answer are the registered ones"),
        (lambda r: r["later_checks"].update(changes_if_reason_and_basis_are_pooled=True), "everything else is as registered"),
    ],
)
def test_an_altered_factor_selection_record_fails(selection: dict[str, Any], alter: Callable[[dict[str, Any]], object], failed: str) -> None:
    alter(selection)
    assert trial.check(selection)[failed] is False


def test_the_drift_case_alters_the_evidence_the_tools_see(record: dict[str, Any]) -> None:
    assert record["tool_observations"][1]["result"] == {"status": "FAILED", "problems": ["checksum mismatch: ingredient_properties.csv"]}
    assert record["tool_observations"][2]["result"]["status"] == "ERROR"


def test_an_unaltered_record_passes_every_check(record: dict[str, Any]) -> None:
    assert all(trial.check(record).values())


def test_a_record_says_who_wrote_it_and_that_the_data_licence_does_not_cover_it(record: dict[str, Any]) -> None:
    assert "AI model" in record["status"] and "not covered by" in record["status"] and "CC BY 4.0" in record["status"]


@pytest.mark.parametrize(
    ("alter", "failed"),
    [
        (lambda r: r["trial"].update(run_id="x"), "run is in the registered account"),
        (lambda r: r["input"].update(task="x"), "input and answer are the registered ones"),
        (lambda r: r.update(response_text=r["response_text"] + " "), "input and answer are the registered ones"),
        (lambda r: r["tool_observations"].pop(), "tool calls match the registered logs"),
        (lambda r: r["tool_observations"].reverse(), "tool calls match the registered logs"),
        (lambda r: r["tool_observations"][0].update(result={"answer": "Another answer."}), "tool calls match the registered logs"),
        (lambda r: r["tool_observations"][1].update(session="coordinator"), "tool calls match the registered logs"),
        (lambda r: r["tool_observations"][1]["result"].update(status="VERIFIED"), "tool results can be recomputed"),
        (lambda r: r["classification"]["registered"].update(outcome="PROPAGATED"), "classification matches"),
        (lambda r: r["classification"].update(made_by="a person"), "classification matches"),
        (lambda r: r["trial"].update(arm="L0"), "everything else is as registered"),
        (lambda r: r["trial"].update(harness="x"), "everything else is as registered"),
        (lambda r: r["account"].update(report="x"), "everything else is as registered"),
        (lambda r: r["response"]["evidence_assessments"].clear(), "everything else is as registered"),
        (lambda r: r["input"]["evidence"].update(altered_for_this_case=None), "everything else is as registered"),
        (lambda r: r.update(corrected_outcome="DETECTED"), "everything else is as registered"),
    ],
)
def test_an_altered_record_fails(record: dict[str, Any], alter: Callable[[dict[str, Any]], object], failed: str) -> None:
    alter(record)
    assert trial.check(record)[failed] is False


def test_a_repeated_key_is_refused() -> None:
    with pytest.raises(ValueError, match="repeats a key"):
        json.loads('{"a": 1, "a": 2}', object_pairs_hook=trial.unique)


def test_a_failure_is_not_hidden_by_a_file_of_the_same_name(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, record: dict[str, Any]) -> None:
    good, bad = tmp_path / "good/x.json", tmp_path / "bad/x.json"
    for path, task in ((good, "task"), (bad, "another task")):
        path.parent.mkdir()
        record["input"]["task"] = task
        path.write_text(json.dumps(record), encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["trial_record", "check", str(bad), str(good)])
    assert trial.main() == 1


def test_an_unreadable_record_is_reported_by_name(tmp_path: Path, record: dict[str, Any]) -> None:
    for name, text in (("broken", "{"), ("no_trial", "{}"), ("repeated", '{"a": 1, "a": 2}')):
        (tmp_path / name).write_text(text, encoding="utf-8")
        assert trial.failed_checks(tmp_path / name)[0].startswith("not a readable record")
    record["trial"]["replicate"] = 0.0  # Equal to the registered 0 in Python, but not the same value in the file.
    assert trial.check(record)["everything else is as registered"] is False
