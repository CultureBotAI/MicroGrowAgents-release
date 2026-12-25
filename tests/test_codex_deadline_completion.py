"""A completion amendment preserves the failed trial and permits one bounded retry."""

from __future__ import annotations

import copy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

import pytest
import yaml

from microgrowagents.analysis.agentic_evidence import digest
from tests.test_codex_provenance_registration import write_json

pytest_plugins = ["tests.test_codex_provenance_registration"]


def test_registered_completion_keeps_the_prior_treatment_and_scoring_contract():
    root = Path(__file__).resolve().parents[1]
    base = root / "provenance/prereg"
    old = yaml.safe_load((base / "agentic_prereg_codex_units_896_v1.yaml").read_text())
    new = yaml.safe_load((base / "agentic_prereg_codex_units_v1_1.yaml").read_text())
    for key in ["models", "sampling", "arms", "comparisons", "reference_limits", "exclusions",
                "canary", "organization_policy", "registered_phases"]:
        assert new[key] == old[key], key
    assert {k: v for k, v in new["execution"].items() if k != "requires_tag"} == {
        k: v for k, v in old["execution"].items() if k != "requires_tag"
    }
    mutable_paths = {"protocol_inventory", "results", "registration", "program_manifest", "authorization", "carry_forward"}
    assert {k: v for k, v in new["paths"].items() if k not in mutable_paths} == {
        k: v for k, v in old["paths"].items() if k not in mutable_paths
    }
    carry = json.loads((root / new["paths"]["carry_forward"]).read_text())
    assert len(carry["runs"]) == 35
    assert len(carry["deadline_retries"]) == 1
    assert carry["source_results"] == old["paths"]["results"] != new["paths"]["results"]
    assert len(new["completion_scope"]["pending_keys_unordered"]) == 6


def pin_run(raw):
    return {
        "run_id": raw["run_id"],
        "cohort": raw["cohort"],
        "prereg_commit": raw["prereg_commit"],
        "record_sha256": hashlib.sha256(
            json.dumps(raw, sort_keys=True, allow_nan=False).encode()
        ).hexdigest(),
    }


def separate_context(account):
    _, config, cfg, ledger, _, _, _ = account
    root = cfg.parent
    raw = json.loads(ledger.read_text())
    prior = {
        "prereg_id": "completion",
        "source_results": config["paths"]["results"],
        "runs": [pin_run(raw)],
        "register_prefix": {
            "path": str(ledger.relative_to(root)),
            "size_bytes": ledger.stat().st_size,
            "sha256": digest(ledger),
        },
    }
    config["prereg_id"] = "completion"
    config["paths"].update(results="outputs/completion", carry_forward="carry.json")
    write_json(root / "carry.json", prior)
    return root, config, ledger, raw, prior


@pytest.mark.parametrize("change", [None, "unregistered_old", "unregistered_new", "moved_run", "escape"])
def test_separate_namespace_preserves_prior_sessions_and_checks_both_inventories(account, change):
    from run_codex_program import require_accounted_sessions, validated_runs

    root, config, ledger, raw, prior = separate_context(account)
    before = ledger.read_bytes()
    if change in {"unregistered_old", "unregistered_new"}:
        parent = "codex" if change.endswith("old") else "completion"
        (root / "outputs" / parent / "sessions/orphan").mkdir(parents=True)
    elif change == "moved_run":
        raw["work_path"] = "outputs/completion/sessions/" + raw["run_id"]
    elif change == "escape":
        prior["source_results"] = "../outside"
        write_json(root / "carry.json", prior)
    if change:
        with pytest.raises(ValueError, match="session|repository"):
            require_accounted_sessions(root, config, [raw])
    else:
        require_accounted_sessions(root, config, [raw])
        rows = validated_runs(root, config, [raw], "new-commit")
        assert rows[0]["status"] == rows[0]["original_status"] == "VALID"
        assert rows[0]["work_path"] == raw["work_path"]
    assert ledger.read_bytes() == before


@pytest.mark.parametrize("change", ["appended_source", "other_source_ledger"])
def test_preserved_source_ledger_is_a_whole_file_pin(account, change):
    from run_codex_program import require_accounted_sessions, validated_runs

    root, config, ledger, raw, prior = separate_context(account)
    if change == "appended_source":
        with ledger.open("a") as stream:
            stream.write("\n")
    else:
        other = root / "another-register.jsonl"
        other.write_bytes(ledger.read_bytes())
        prior["register_prefix"]["path"] = "another-register.jsonl"
        write_json(root / "carry.json", prior)
    with pytest.raises(ValueError, match="source ledger"):
        require_accounted_sessions(root, config, [raw])
    with pytest.raises(ValueError, match="source ledger"):
        validated_runs(root, config, [raw], "new-commit")


@pytest.fixture
def deadline_account(account):
    from run_codex_program import retained_artifact_paths

    root, config, ledger, raw, prior = separate_context(account)
    work = root / raw["work_path"]
    start = datetime(2026, 1, 1, tzinfo=timezone.utc).timestamp()
    config["registered_phases"] = ["ladder"]
    config["sampling"].update(runs_per_model_per_ladder_arm=3, effort="high")
    config["execution"].update(timeout_seconds=1200, max_evidence_calls=24, cli_version="0.154.0")
    runtime = {
        "model": raw["model"], "arm": "L3", "historical": False,
        "deadline": start + 1200, "max_calls": 24, "effort": "high",
        "cli_version": "0.154.0",
    }
    write_json(work / "runtime.json", runtime)
    (work / "answer.json").unlink()
    (work / "input.txt").write_text("unchanged input\n")
    (work / "system.txt").write_text("unchanged system\n")
    write_json(work / "schema.json", {"type": "object"})
    raw.pop("case")
    raw.update(
        phase="ladder", arm="L3", replicate=2, trial_key="ladder:L3:primary:::2",
        status="TIMEOUT", started_at=datetime.fromtimestamp(start, timezone.utc).isoformat(),
        ended_at=datetime.fromtimestamp(start + 1200.3, timezone.utc).isoformat(),
        shared_evidence_calls=24, prompt_sha256=digest(work / "input.txt"),
    )
    entry = {
        "run_id": raw["run_id"], "trial_key": raw["trial_key"],
        "registration": config["prereg_id"], "maximum_replacement_attempts": 1,
        "owner_authorized": True, "prior_outcomes_inspected": True,
    }
    prior["deadline_retries"] = [entry]

    def save():
        raw["artifacts"] = {
            str(p.relative_to(root)): digest(p) for p in retained_artifact_paths(work)
        }
        write_json(work / "record.json", raw)
        write_json(ledger, raw)
        prior["runs"] = [pin_run(raw)]
        prior["register_prefix"].update(size_bytes=ledger.stat().st_size, sha256=digest(ledger))
        write_json(root / "carry.json", prior)

    save()
    return root, config, ledger, raw, prior, entry, runtime, save


@pytest.mark.parametrize("change", [None, "unapproved", "undisclosed", "more_attempts", "boolean_limit", "wrong_trial", "wrong_registration", "not_timeout", "late_budget", "budget_overrun", "duplicate", "unpinned"])
def test_only_one_explicit_pinned_deadline_retry_can_be_authorized(deadline_account, change):
    from run_codex_program import validated_runs

    root, config, ledger, raw, prior, entry, runtime, save = deadline_account
    if change == "unapproved":
        entry["owner_authorized"] = False
    elif change == "undisclosed":
        entry["prior_outcomes_inspected"] = False
    elif change in {"more_attempts", "boolean_limit"}:
        entry["maximum_replacement_attempts"] = 2 if change == "more_attempts" else True
    elif change == "wrong_trial":
        entry["trial_key"] = "ladder:L3:primary:::1"
    elif change == "wrong_registration":
        entry["registration"] = "unregistered"
    elif change == "not_timeout":
        raw["status"] = "INVALID_TRACE"
    elif change == "late_budget":
        config["execution"]["timeout_seconds"] = 2400
    elif change == "budget_overrun":
        raw["shared_evidence_calls"] = 25
    elif change == "duplicate":
        prior["deadline_retries"].append(copy.deepcopy(entry))
    elif change == "unpinned":
        entry["run_id"] = "unretained"
    save()
    before = ledger.read_bytes()
    if change:
        with pytest.raises(ValueError, match="deadline"):
            validated_runs(root, config, [raw], "new-commit")
    else:
        rows = validated_runs(root, config, [raw], "new-commit")
        assert rows[0]["status"] == rows[0]["original_status"] == "TIMEOUT"
        assert rows[0]["deadline_retry"]["run_id"] == raw["run_id"]
        assert rows[0].get("infrastructure_retry") is None
        assert json.loads((root / raw["work_path"] / "record.json").read_text()) == raw
    assert ledger.read_bytes() == before


@pytest.mark.parametrize("replacement_status", ["VALID", "TIMEOUT", "INVALID_OUTPUT"])
def test_one_fresh_attempt_consumes_deadline_exception_regardless_of_outcome(deadline_account, replacement_status):
    from codex_deadline_amendment import deadline_replacement_context, verify_deadline_replacements
    from run_codex_program import validated_runs

    root, config, _, raw, prior, entry, _, _ = deadline_account
    rows = validated_runs(root, config, [raw], "new-commit")
    gate, authorization = deadline_replacement_context(raw, rows)
    assert gate == [] and authorization["run_id"] == raw["run_id"]
    new = {**raw, "run_id": "fresh", "status": replacement_status,
           "deadline_retry": None, "deadline_replacement": {
               "source_run_id": raw["run_id"], "registration": config["prereg_id"]}}
    combined = [*rows, new]
    verify_deadline_replacements(combined, [entry])
    assert deadline_replacement_context(raw, combined) == (combined, None)
    with pytest.raises(ValueError, match="deadline replacement"):
        verify_deadline_replacements([*combined, {**new, "run_id": "another"}], [entry])
    with pytest.raises(ValueError, match="deadline replacement"):
        verify_deadline_replacements([rows[0], {**new, "deadline_replacement": None}], [entry])


def test_deadline_replacement_cannot_receive_edited_prompt_or_schema(deadline_account):
    from codex_infrastructure_audit import verify_replacement_input
    from run_codex_program import validated_runs

    root, config, _, raw, _, _, _, _ = deadline_account
    auth = validated_runs(root, config, [raw], "new-commit")[0]["deadline_retry"]
    verify_replacement_input(auth, "unchanged input\n", "unchanged system\n", {"type": "object"})
    with pytest.raises(ValueError, match="replacement input drift"):
        verify_replacement_input(auth, "edited with feedback", "unchanged system\n", {"type": "object"})
