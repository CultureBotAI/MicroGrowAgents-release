"""Register the selected Codex cohort without reverting to Claude (#857)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from microgrowagents.analysis.agentic_evidence import digest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/prereg"))
from score_program import seal_report  # noqa: E402
from tests.test_codex_program_runtime import trace  # noqa: E402


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value) + "\n")


@pytest.fixture
def account(tmp_path, monkeypatch, request):
    """One complete, tagged synthetic fault slot with actual native wire shapes."""
    import register_program
    import run_program
    from microgrowagents.provenance.builder import assembly, runtime

    for module in (register_program, run_program):
        monkeypatch.setattr(module, "ROOT", tmp_path)
    for module in (assembly, runtime):
        monkeypatch.setattr(module, "REPO_ROOT", tmp_path)
    config = {
        "prereg_id": "test-codex-cohort",
        "models": {"primary": "test-model"},
        "execution": {"harness": "Codex CLI", "requires_tag": "test-codex-cohort"},
        "sampling": {"runs_per_model_per_ladder_arm": 0, "run_order_seed": 731},
        "paths": {
            "protocol_inventory": "inventory.json",
            "evidence": "evidence",
            "faults": "faults.json",
            "historical_activities": "activities.json",
            "results": "outputs/codex",
        },
    }
    cfg = tmp_path / "codex.yaml"
    if getattr(request, "param", None):
        config["provenance_namespace"] = request.param
    cfg.write_text(yaml.safe_dump(config))
    write_json(tmp_path / "evidence/MANIFEST.json", {"files": []})
    write_json(tmp_path / "activities.json", {"activities": []})
    write_json(
        tmp_path / "faults.json",
        {
            "models": ["primary"],
            "arms": ["L0"],
            "cases": [{"id": "invented"}],
            "runs_per_model_arm_case": 1,
        },
    )
    write_json(
        tmp_path / "inventory.json",
        {"files": [{"path": "codex.yaml", "sha256": digest(cfg)}]},
    )
    for command in (
        ["init", "-q"],
        ["add", "."],
        [
            "-c",
            "user.name=Fixture",
            "-c",
            "user.email=fixture@example.invalid",
            "commit",
            "-qm",
            "freeze",
        ],
        ["tag", config["prereg_id"]],
    ):
        subprocess.run(["git", "-C", str(tmp_path), *command], check=True, capture_output=True)
    commit = subprocess.check_output(
        ["git", "-C", str(tmp_path), "rev-parse", "HEAD"], text=True
    ).strip()
    work = tmp_path / "outputs/codex/sessions/invented"
    stream, native, _ = trace()
    stream = [r for r in stream if r.get("item", {}).get("type") != "mcp_tool_call"]
    native = [
        r
        for r in native
        if r.get("payload", {}).get("type") not in {"custom_tool_call", "custom_tool_call_output"}
    ]
    work.mkdir(parents=True)
    for name, rows in (("stream.jsonl", stream), ("native.jsonl", native)):
        (work / name).write_text("".join(json.dumps(r) + "\n" for r in rows))
    write_json(
        work / "runtime.json", {"model": "test-model", "arm": "L0", "cli_version": "0.154.0"}
    )
    write_json(work / "answer.json", {"ok": True})
    run = {
        "phase": "fault",
        "arm": "L0",
        "model_group": "primary",
        "model": "test-model",
        "case": "invented",
        "replicate": 0,
        "run_id": "invented",
        "status": "VALID",
        "trial_key": "fault:L0:primary:invented::0",
        "cohort": config["prereg_id"],
        "prereg_commit": commit,
        "work_path": str(work.relative_to(tmp_path)),
        "artifacts": {str(p.relative_to(tmp_path)): digest(p) for p in sorted(work.iterdir())},
    }
    write_json(work / "record.json", run)
    ledger = tmp_path / "outputs/codex/run_register.jsonl"
    write_json(ledger, run)
    report = tmp_path / "outputs/codex/report"
    write_json(report / "summary.json", {"status": "MEASURED"})
    for name in ("trace_audit.json", "ladder_runs.json", "fault_runs.json", "deterministic.json"):
        write_json(report / name, [])
    (report / "ladder_table.tsv").write_text("arm\tmodel\n")
    seal_report(report, ledger, tmp_path, commit, digest(ledger))
    manifest = tmp_path / "data/program.yaml"
    registration = tmp_path / "provenance/program.json"
    args = [
        "register_program",
        "--config",
        str(cfg),
        "--report",
        str(report),
        "--manifest",
        str(manifest),
        "--registration",
        str(registration),
    ]
    monkeypatch.setattr(sys, "argv", args)
    return register_program, config, cfg, ledger, report, manifest, registration


def test_complete_codex_account_uses_frozen_configuration_and_native_model_identity(account):
    module, config, cfg, _, _, manifest, registration = account
    assert module.main() == 0
    result = yaml.safe_load(manifest.read_text())
    assert result["round_id"] == config["prereg_id"]
    agents = {row["agent_id"]: row for row in result["agents"]}
    activity = next(
        row for row in result["activities"] if row["activity_id"] == "act:agentic_fault_trials"
    )
    assert activity["was_associated_with"] == ["agent:program_primary"]
    assert agents["agent:program_primary"]["model_id"] == "test-model"
    assert agents["agent:program_primary"]["provider"] == "OpenAI"
    assert agents["agent:program_primary"]["interface"] == "Codex CLI"
    saved = json.loads(registration.read_text())
    assert saved["cohort"] == config["prereg_id"]
    assert saved["configuration"] == cfg.name
    with pytest.raises(FileExistsError, match="existing registration"):
        module.main()


def test_completed_report_cannot_hide_an_unregistered_session_directory(account):
    """Final provenance must include every attempted session, including interruptions (#886)."""
    module, _, cfg, _, _, manifest, registration = account
    (cfg.parent / "outputs/codex/sessions/unregistered").mkdir()
    with pytest.raises(ValueError, match="unregistered session.*reconciliation"):
        module.main()
    assert not manifest.exists() and not registration.exists()


@pytest.mark.parametrize("account", ["agentic_units_896_v1"], indirect=True)
def test_namespaced_manifest_keeps_all_cohort_references_within_its_own_nodes(account):
    """Exercise the real registrar, sealed fixture and native audit together (#898)."""
    module, _, _, _, _, manifest, registration = account
    assert module.main() == 0
    result = yaml.safe_load(manifest.read_text())
    entities = {row["entity_id"] for row in result["entities"]}
    activities = {row["activity_id"] for row in result["activities"]}
    assert entities and all(key.startswith("ent:agentic_units_896_v1_") for key in entities)
    assert activities and all(key.startswith("act:agentic_units_896_v1_") for key in activities)
    for node in result["entities"]:
        if node.get("generated_by"):
            assert node["generated_by"] in activities
    for node in result["activities"]:
        references = node.get("used", []) + node.get("generated", [])
        references += node.get("nondeterminism", {}).get("frozen_outputs", [])
        references += node.get("replay", {}).get("expected_outputs", [])
        assert set(references) <= entities
    assert json.loads(registration.read_text())["provenance_namespace"] == "agentic_units_896_v1"


@pytest.mark.parametrize(
    "change", ["unlisted_config", "different_report_commit", "foreign_native_model"]
)
def test_codex_registration_rejects_borrowed_or_inconsistent_evidence(account, change):
    module, _, cfg, ledger, report, manifest, registration = account
    if change == "unlisted_config":
        extra = cfg.with_name("unlisted.yaml")
        extra.write_bytes(cfg.read_bytes())
        sys.argv[sys.argv.index("--config") + 1] = str(extra)
    elif change == "different_report_commit":
        (report / "MANIFEST.json").unlink()
        seal_report(report, ledger, cfg.parent, "b" * 40, digest(ledger))
    else:
        run = json.loads(ledger.read_text())
        work = cfg.parent / run["work_path"]
        native = work / "native.jsonl"
        native.write_text(
            native.read_text().replace('"model": "test-model"', '"model": "substitute"')
        )
        run["artifacts"][str(native.relative_to(cfg.parent))] = digest(native)
        write_json(work / "record.json", run)
        write_json(ledger, run)
        (report / "MANIFEST.json").unlink()
        seal_report(report, ledger, cfg.parent, run["prereg_commit"], digest(ledger))
    with pytest.raises(ValueError, match="configuration|commit|model"):
        module.main()
    assert not manifest.exists() and not registration.exists()
