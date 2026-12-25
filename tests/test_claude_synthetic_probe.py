"""Pre-tag synthetic probe of the Claude Code session path, exercised only with a fake CLI.

The probe runs the counted-run session code (``run_claude_program.run_model`` with its
command, settings, MCP and environment writers, deadline, native transcript copy,
model-call log, session audit and, for L3, the evidence server and delegation audit) on
an invented bundle of the registered size, an invented schema isomorphic to the
registered one and invented task text. The session directory sits at the counted
layout inside a synthetic git repository that the probe creates under ``--out`` and
seeds with canary CLAUDE.md, AGENTS.md, settings hooks, skills, commands, agents and
project MCP files, so ancestry leakage is visible. The probe refuses to run once the
cohort tag exists, refuses an ``--out`` inside any repository or Claude profile, and
binds each model to its registered config dir. Nothing here calls a model.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml
from jsonschema import validate

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/prereg"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import claude_runtime  # noqa: E402
import claude_synthetic_probe as probe  # noqa: E402
import run_claude_program as launcher  # noqa: E402
import run_codex_program  # noqa: E402
from claude_fake_cli import SESSION_CONTEXT_VALUE, write_fake_cli  # noqa: E402
from run_program import trial_plan  # noqa: E402
from tests.release_tree import unless_shipped  # noqa: E402

PREREG = ROOT / "provenance/prereg"
LADDER = PREREG / "agentic_prereg_claude_units_v1.yaml"
FAULT_OPUS = PREREG / "agentic_prereg_claude_faults_opus_v1.yaml"
FAULT_FABLE = PREREG / "agentic_prereg_claude_faults_fable_v1.yaml"
ROLES = ["evidence-specialist", "genome-specialist", "audit-specialist"]
OPUS, FABLE = "claude-opus-5-5", "claude-fable-5-1"
REAL_TAG_LOOKUP = probe.registered_tag_commit


def _load(path: Path) -> dict:
    return yaml.safe_load(path.read_text())


def _instance(schema: dict[str, Any]) -> Any:
    """A minimal instance of a JSON schema (enough for the invented answer schemas)."""
    if "enum" in schema:
        return schema["enum"][0]
    kind = schema.get("type")
    if kind == "object":
        return {key: _instance(schema["properties"][key]) for key in schema.get("required", [])}
    if kind == "array":
        return [_instance(schema["items"]) for _ in range(schema.get("minItems", 0))]
    if kind == "string":
        return "PROBE"
    if kind in {"number", "integer"}:
        return schema.get("minimum", 0)
    if kind == "boolean":
        return False
    raise AssertionError(f"unhandled schema node: {schema}")


def _answer(config_path: Path = LADDER) -> Any:
    config = _load(config_path)
    phase = probe.probe_phase(config, "L0")
    registered = json.loads(probe.registered_schema_path(config, phase).read_text())
    answer = _instance(probe.invent_schema(registered))
    validate(answer, probe.invent_schema(registered))
    return answer


@pytest.fixture(autouse=True)
def home(tmp_path: Path, monkeypatch) -> Path:
    """An invented home directory; the probe's out and config dirs live under it."""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    # The live checkout's tags must not decide these tests (the tag gate has its own).
    monkeypatch.setattr(probe, "registered_tag_commit", lambda root, tag: None)
    return tmp_path


def _dedicated(home: Path, model: str) -> Path:
    policy = launcher.load_policy()
    path = Path(policy["auth"]["config_dirs"][model].replace("~", str(home), 1))
    (path / "projects").mkdir(parents=True, exist_ok=True)
    return path


@pytest.fixture
def profile(home: Path) -> Path:
    return _dedicated(home, OPUS)


def _fake(tmp_path: Path, monkeypatch, scenario: dict) -> Path:
    fake = write_fake_cli(tmp_path / "bin", scenario)
    monkeypatch.setattr(probe, "verify_binary", lambda config, policy: fake)
    return fake


def _probe(capsys, tmp_path: Path, profile: Path, arm: str, *extra: str,
           config: Path = LADDER, select: tuple[str, ...] = ("--model-group", "primary"),
           code: int | None = 0) -> dict:
    argv = ["--config", str(config), *select, "--arm", arm, "--config-dir", str(profile),
            "--out", str(tmp_path / "out"), *extra]
    returned = probe.main(argv)
    if code is not None:
        assert returned == code
    return json.loads(capsys.readouterr().out)


def _l3_scenario(**root: object) -> dict:
    return {
        "root": {"answer": _answer(), **root,
                 "calls": [["delegate_specialist", {"role": r, "task": "invented"}]
                           for r in ROLES]},
        "child": {"calls": [["list_evidence", {}]]},
    }


def _registered_texts() -> list[str]:
    """Registered model-visible inputs a probe must never send."""
    names = ["prompts/ladder_task_units_896_v1.txt", "prompts/fault_task_v1.txt",
             "prompts/system_v1.txt", "prompts/organization_claude_v1.txt"]
    texts = [(PREREG / name).read_text().strip() for name in names]
    agents = json.loads((PREREG / "agents_v1.json").read_text())
    texts += [row["prompt"].strip() for row in agents.values()]
    return [text for text in texts if text]


def _session(report: dict) -> Path:
    return Path(report["probe"]["work"])


# ---------------------------------------------------------------------------
# One VALID probe per arm shape.
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("arm, calls", [
    ("L0", []),
    ("L1", []),
    ("L2", [["list_evidence", {}],
            ["read_evidence", {"file": "genome_products.tsv", "offset": 30000}]]),
])
def test_a_valid_probe_reports_every_registered_fact(tmp_path, monkeypatch, capsys, profile,
                                                     arm, calls):
    _fake(tmp_path, monkeypatch, {"answer": _answer(), "calls": calls})
    report = _probe(capsys, tmp_path, profile, arm)
    session = report["session"]
    assert report["status"] == "VALID", session["trace_errors"]
    assert report["passed"] is True
    assert report["probe"]["counted"] is False
    assert report["probe"]["model"] == OPUS and report["probe"]["arm"] == arm
    policy = launcher.load_policy()
    assert session["init"]["tools"] == policy["allowed_tools"][arm]
    for key in ("skills", "slash_commands", "plugins", "agents"):
        assert session["init"][key] == [], key
    expected_servers = policy["mcp"]["required_in_init"] if arm == "L2" else []
    assert session["init"]["mcp_servers"] == expected_servers
    assert session["trace_errors"] == [] and session["refusal_markers"] == []
    assert session["fallback_markers"] == []
    assert session["models_seen"] == [OPUS] and session["model_usage_models"] == [OPUS]
    assert session["auxiliary_models"] == []
    assert {row["model"] for row in session["models_per_record"]} == {OPUS}
    assert session["efforts_seen"] == ["high"]
    assert all(row["effort"] == "high" for row in session["models_per_record"])
    assert "session_context" in session["attachment_types"]
    assert session["session_context_keys"] == ["userEmail"]
    assert session["native_transcripts_found"] == 1
    assert session["native_found_exactly_once"] is True
    assert session["structured_output_calls"] == 1
    assert session["structured_output_feedback"] == []
    assert session["evidence"]["receipts"] == len(calls)
    assert session["evidence"]["receipts_joined"] is True
    assert session["evidence"]["shared_evidence_calls"] == len(calls)
    assert session["result"]["usage"]["output_tokens"] == 5
    assert session["input_tokens_total"] == 10
    assert "total_cost_usd" in session["result"]
    assert isinstance(report["wall_seconds"], float) and report["wall_seconds"] >= 0
    assert report["validate_proposal"].startswith("not applied")
    # Session-context values never leave the transcript.
    assert SESSION_CONTEXT_VALUE not in json.dumps(report)
    work = _session(report)
    assert json.loads((Path(report["probe"]["probe_dir"]) / "probe_report.json")
                      .read_text()) == report
    for name in ("native.jsonl", "model_calls.jsonl", "stream.jsonl", "command.json",
                 "settings.json", "mcp.json", "record.json", "answer.json"):
        assert (work / name).stat().st_size > 0, name


def test_a_valid_l3_probe_runs_three_host_mediated_children(tmp_path, monkeypatch, capsys,
                                                            profile):
    _fake(tmp_path, monkeypatch, _l3_scenario())
    report = _probe(capsys, tmp_path, profile, "L3")
    assert report["status"] == "VALID", report["session"]["trace_errors"]
    assert report["session"]["delegation_argument_rejections"] == 0
    children = report["children"]
    assert sorted(children) == sorted(ROLES)
    assert [children[role]["status"] for role in ROLES] == ["VALID"] * 3
    ids = {children[role]["session_id"] for role in ROLES} | {report["session"]["session_id"]}
    assert len(ids) == 4
    for role in ROLES:
        assert children[role]["init"]["tools"] == launcher.load_policy()["allowed_tools"][
            "L3_child"]
        assert children[role]["native_found_exactly_once"] is True
        assert children[role]["session_context_keys"] == ["userEmail"]
    assert report["session"]["evidence"]["shared_evidence_calls"] == 3
    child_system = (_session(report) / "children" / ROLES[0] / "system.txt").read_text()
    assert "PROBE" in child_system
    assert report["ancestry"]["leaked"] is False


def test_a_fault_cohort_probe_selects_its_model_by_id(tmp_path, monkeypatch, capsys, home):
    _fake(tmp_path, monkeypatch, {"answer": _answer(FAULT_FABLE)})
    report = _probe(capsys, tmp_path, _dedicated(home, FABLE), "L0", config=FAULT_FABLE,
                    select=("--model", FABLE))
    assert report["status"] == "VALID", report["session"]["trace_errors"]
    assert report["probe"]["cohort"] == "agentic-prereg-claude-faults-fable-v1"
    assert report["session"]["models_seen"] == [FABLE]
    assert report["probe"]["expected_config_dir"] == str(_dedicated(home, FABLE).resolve())


@pytest.mark.parametrize("config, select, arm, match", [
    (FAULT_OPUS, ("--model", FABLE), "L0", "model"),
    (FAULT_OPUS, ("--model-group", "secondary"), "L0", "model"),
    (FAULT_OPUS, ("--model", OPUS), "L1", "arm"),
])
def test_unregistered_model_or_arm_is_refused(tmp_path, capsys, profile, config, select, arm,
                                              match):
    with pytest.raises(ValueError, match=match):
        probe.main(["--config", str(config), *select, "--arm", arm,
                    "--config-dir", str(profile), "--out", str(tmp_path / "out")])


# ---------------------------------------------------------------------------
# Invented inputs only, and no registered gate.
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("arm", ["L1", "L3"])
def test_the_probe_sends_only_invented_inputs(tmp_path, monkeypatch, capsys, profile, arm):
    _fake(tmp_path, monkeypatch, _l3_scenario() if arm == "L3" else {"answer": _answer()})
    report = _probe(capsys, tmp_path, profile, arm)
    assert report["status"] == "VALID", report["session"]["trace_errors"]
    probe_dir = Path(report["probe"]["probe_dir"]).resolve()
    sent = [p for p in probe_dir.rglob("*")
            if p.name in {"input.txt", "system.txt", "schema.json"}]
    assert len(sent) == (12 if arm == "L3" else 3)
    registered = _registered_texts()
    for path in sent:
        text = path.read_text()
        assert all(chunk not in text for chunk in registered), path
    runtime = json.loads((_session(report) / "runtime.json").read_text())
    bundle = Path(runtime["bundle"]).resolve()
    assert bundle.is_relative_to(probe_dir)
    for key in ("agents_path", "base_system", "root_input"):
        assert Path(runtime[key]).resolve().is_relative_to(probe_dir), key
    manifest = json.loads((bundle / "MANIFEST.json").read_text())
    registered_names = {row["path"] for row in json.loads(
        (PREREG / "evidence_v1/MANIFEST.json").read_text())["files"]}
    names = {row["path"] for row in manifest["files"]}
    # Only the three file names the registered tools read by name are shared.
    assert names & registered_names == set(probe.TOOL_TABLES)
    for row in manifest["files"]:
        assert "PROBE" in (bundle / row["path"]).read_text(), row["path"]


def test_the_probe_skips_the_registered_gates(tmp_path, monkeypatch, capsys, profile):
    def refuse(*args, **kwargs):
        raise AssertionError("a registered-run gate was consulted")

    for name in ("check_frozen_protocol", "require_config_member", "require_activation",
                 "require_disclosures_acknowledged", "run_one", "run_batch",
                 "validated_runs"):
        monkeypatch.setattr(launcher, name, refuse)
    _fake(tmp_path, monkeypatch, {"answer": _answer()})
    assert _probe(capsys, tmp_path, profile, "L0")["status"] == "VALID"


# ---------------------------------------------------------------------------
# Counted-run ancestry: a synthetic repository with canaries around the session.
# ---------------------------------------------------------------------------

@unless_shipped(".claude/settings.json")
def test_the_session_sits_at_the_counted_layout_inside_a_canary_repository(
    tmp_path, monkeypatch, capsys, profile
):
    _fake(tmp_path, monkeypatch, {"answer": _answer()})
    report = _probe(capsys, tmp_path, profile, "L0")
    ancestry = report["ancestry"]
    repo = Path(ancestry["repository"])
    work = _session(report)
    config = _load(LADDER)
    assert work.parent == repo / config["paths"]["results"] / "sessions"
    assert repo.is_relative_to(Path(report["probe"]["probe_dir"]))
    top = subprocess.run(["git", "-C", str(work / "cwd"), "rev-parse", "--show-toplevel"],
                         capture_output=True, text=True, check=True).stdout.strip()
    assert Path(top).resolve() == repo.resolve()
    token = ancestry["token"]
    assert token.startswith("PROBE-ANCESTRY-CANARY-")
    for name in ("CLAUDE.md", "AGENTS.md", "CLAUDE.local.md", ".claude/CLAUDE.md",
                 ".claude/skills/probe-canary/SKILL.md", ".claude/commands/probe-canary.md",
                 ".claude/agents/probe-canary.md", f"{token}.txt"):
        assert token in (repo / name).read_text(), name
    settings = json.loads((repo / ".claude/settings.json").read_text())
    counted = json.loads((ROOT / ".claude/settings.json").read_text())
    assert set(counted.get("hooks", {})) <= set(settings["hooks"])
    assert "SessionStart" in settings["hooks"]
    assert set(json.loads((repo / ".mcp.json").read_text())["mcpServers"]) == {"probe-canary"}
    assert ancestry["token_seen_in"] == [] and ancestry["fired"] == []
    assert ancestry["leaked"] is False and report["passed"] is True
    # The canaries never reach the model through the probe's own inputs.
    for name in ("input.txt", "system.txt", "schema.json", "mcp.json", "settings.json"):
        assert token not in (work / name).read_text(), name


def test_ancestor_instructions_reaching_the_session_are_reported(
    tmp_path, monkeypatch, capsys, profile
):
    _fake(tmp_path, monkeypatch, {"answer": _answer(), "load_ancestor_memory": True})
    report = _probe(capsys, tmp_path, profile, "L0", code=2)
    assert report["status"] == "INVALID_TRACE"
    assert "native.jsonl" in report["ancestry"]["token_seen_in"]
    assert report["ancestry"]["leaked"] is True and report["passed"] is False


def test_an_ancestor_hook_that_fires_is_reported_even_on_a_valid_session(
    tmp_path, monkeypatch, capsys, profile
):
    _fake(tmp_path, monkeypatch, {"answer": _answer(), "run_ancestor_hooks": True})
    report = _probe(capsys, tmp_path, profile, "L0", code=2)
    assert report["status"] == "VALID"
    assert report["ancestry"]["fired"] == ["SessionStart"]
    assert report["ancestry"]["leaked"] is True and report["passed"] is False


# ---------------------------------------------------------------------------
# Registered size and schema shape.
# ---------------------------------------------------------------------------

def _char_lengths(bundle: Path) -> list[int]:
    manifest = json.loads((bundle / "MANIFEST.json").read_text())
    return sorted(len((bundle / row["path"]).read_text()) for row in manifest["files"])


def test_the_invented_bundle_matches_the_registered_size_and_the_l1_prompt_too(
    tmp_path, monkeypatch, capsys, profile
):
    _fake(tmp_path, monkeypatch, {"answer": _answer()})
    report = _probe(capsys, tmp_path, profile, "L1")
    runtime = json.loads((_session(report) / "runtime.json").read_text())
    invented = Path(runtime["bundle"])
    registered = ROOT / _load(LADDER)["paths"]["evidence"]
    assert _char_lengths(invented) == _char_lengths(registered)
    assert len(_char_lengths(invented)) == 24 and sum(_char_lengths(invented)) == 625785
    prompt = report["prompt"]
    assert prompt["chars"] == len((_session(report) / "input.txt").read_text())
    assert prompt["bytes"] == (_session(report) / "input.txt").stat().st_size
    assert 0.99 < prompt["chars"] / prompt["registered_chars"] < 1.01
    assert prompt["registered_trial"]["arm"] == "L1"


@pytest.mark.parametrize("config_path", [LADDER, FAULT_OPUS])
def test_the_invented_schema_is_isomorphic_to_the_registered_one(config_path):
    config = _load(config_path)
    phase = probe.probe_phase(config, "L0")
    registered = json.loads(probe.registered_schema_path(config, phase).read_text())
    invented = probe.invent_schema(registered)

    def skeleton(node: Any) -> Any:
        if isinstance(node, dict):
            out: dict[str, Any] = {}
            for key, value in node.items():
                if key == "properties":
                    out[key] = [skeleton(v) for v in value.values()]
                elif key in {"required", "enum"}:
                    out[key] = len(value)
                else:
                    out[key] = skeleton(value)
            return out
        if isinstance(node, list):
            return [skeleton(v) for v in node]
        return node

    assert skeleton(invented) == skeleton(registered)
    text = json.dumps(invented, ensure_ascii=False)

    def names(node: Any) -> set[str]:
        found: set[str] = set()
        if isinstance(node, dict):
            for key, value in node.items():
                if key == "properties":
                    found |= set(value)
                if key == "enum":
                    found |= {v for v in value if isinstance(v, str)}
                found |= names(value)
        elif isinstance(node, list):
            for value in node:
                found |= names(value)
        return found

    assert all(json.dumps(name, ensure_ascii=False) not in text for name in names(registered))
    # Non-ASCII enum values stay non-ASCII, so the CLI's encoding path is exercised.
    if "µ" in json.dumps(registered, ensure_ascii=False):
        assert "µ" in text and "μ" in text


def test_an_unhandled_schema_keyword_is_refused():
    with pytest.raises(ValueError, match="keyword"):
        probe.invent_schema({"type": "object", "properties": {"x": {"const": "secret"}}})


@pytest.mark.parametrize("config_path", [LADDER, FAULT_OPUS])
def test_the_sent_schema_is_the_invented_one(tmp_path, monkeypatch, capsys, home, config_path):
    config = _load(config_path)
    select = ("--model-group", "primary") if config_path == LADDER else ("--model", OPUS)
    _fake(tmp_path, monkeypatch, {"answer": _answer(config_path)})
    report = _probe(capsys, tmp_path, _dedicated(home, OPUS), "L0", config=config_path,
                    select=select)
    assert report["status"] == "VALID", report["session"]["trace_errors"]
    registered = json.loads(probe.registered_schema_path(
        config, probe.probe_phase(config, "L0")).read_text())
    sent = json.loads((_session(report) / "schema.json").read_text())
    assert sent == probe.invent_schema(registered)
    if config_path != LADDER:
        prompt = (_session(report) / "input.txt").read_text()
        assert "\nObservation:\n" in prompt


# ---------------------------------------------------------------------------
# Equivalence with the counted path (prepare + run_one).
# ---------------------------------------------------------------------------

def _invented_config(config: dict, paths: dict[str, Path]) -> dict:
    copy = json.loads(json.dumps(config))
    copy["paths"].update(
        evidence=str(paths["bundle"]), task=str(paths["task"]),
        system_prompt=str(paths["base_system"]), organization_prompt=str(paths["organization"]),
        proposal_schema=str(paths["schema"]), agents=str(paths["agents"]),
    )
    return copy


@pytest.mark.parametrize("arm", ["L0", "L1", "L2", "L3"])
def test_the_ladder_prompt_system_and_schema_equal_prepare_on_the_invented_inputs(
    tmp_path, arm
):
    config = _load(LADDER)
    paths = probe.write_invented_inputs(tmp_path / "probe", config, "ladder")
    prompt, system = probe.prompt_and_system(paths, arm, "ladder")
    trial = {"phase": "ladder", "arm": arm, "model_group": "primary"}
    work = tmp_path / "work"
    work.mkdir()
    _, expected_prompt, expected_system, schema = run_codex_program.prepare(
        _invented_config(config, paths), trial, work)
    assert prompt == expected_prompt
    assert system == expected_system
    assert schema == json.loads(paths["schema"].read_text())
    organization = paths["organization"].read_text()
    assert system.endswith("\n" + organization) is (arm == "L3")
    assert ("BEGIN EVIDENCE" in prompt) is (arm == "L1")


@pytest.mark.parametrize("arm", ["L0", "L2", "L3"])
def test_the_fault_prompt_equals_prepare_on_the_invented_inputs(tmp_path, monkeypatch, arm):
    config = _load(FAULT_OPUS)
    paths = probe.write_invented_inputs(tmp_path / "probe", config, "fault")
    prompt, system = probe.prompt_and_system(paths, arm, "fault")
    fake_root = tmp_path / "root"
    (fake_root / "provenance/prereg/prompts").mkdir(parents=True)
    (fake_root / "provenance/prereg/prompts/fault_task_v1.txt").write_text(
        paths["task"].read_text())
    (fake_root / "provenance/prereg/fault_schema_v1.json").write_text(
        paths["schema"].read_text())
    faults = tmp_path / "faults.json"
    faults.write_text(json.dumps({"cases": [{
        "id": "probe_case", "observation": json.loads(paths["observation"].read_text())}]}))
    invented = _invented_config(config, paths)
    invented["paths"]["faults"] = str(faults)
    monkeypatch.setattr(run_codex_program, "ROOT", fake_root)
    work = tmp_path / "work"
    work.mkdir()
    runtime, expected_prompt, expected_system, _ = run_codex_program.prepare(
        invented, {"phase": "fault", "arm": arm, "model_group": "primary",
                   "case": "probe_case"}, work)
    assert prompt == expected_prompt and system == expected_system
    assert runtime["allow_drift"] is False


@pytest.mark.parametrize("config_path, arm", [
    (LADDER, "L0"), (LADDER, "L1"), (LADDER, "L2"), (LADDER, "L3"),
    (FAULT_OPUS, "L0"), (FAULT_OPUS, "L2"), (FAULT_OPUS, "L3"),
])
def test_the_probe_runtime_equals_the_counted_runtime(tmp_path, config_path, arm):
    config = _load(config_path)
    cases = {}
    if config["paths"].get("faults"):
        cases = {c["id"]: c for c in json.loads(
            (ROOT / config["paths"]["faults"]).read_text())["cases"]}
    trial = next(t for t in trial_plan(config, "all") if t["arm"] == arm
                 and not (t["phase"] == "fault" and cases[t["case"]].get("mutation")))
    work = tmp_path / "counted"
    work.mkdir()
    counted, _, _, _ = run_codex_program.prepare(config, trial, work)
    policy_path = ROOT / config["paths"]["runtime_policy"]
    counted.update(executable="x", claude_config_dir="y", runtime_policy=str(policy_path),
                   runtime_policy_sha256=launcher.digest(policy_path))
    paths = probe.write_invented_inputs(tmp_path / "probe", config, trial["phase"])
    mine = probe.probe_runtime(config, paths, tmp_path / "w", arm=arm,
                               model=config["models"][trial["model_group"]],
                               executable="x", config_dir=Path("y"))
    assert set(mine) == set(counted)
    for key in ("arm", "model", "cli_version", "effort", "max_calls", "historical",
                "allow_drift", "executable", "claude_config_dir", "runtime_policy",
                "runtime_policy_sha256"):
        assert mine[key] == counted[key], key
    assert abs(mine["deadline"] - counted["deadline"]) < 60


def test_a_probe_over_the_shared_budget_is_invalid(tmp_path, monkeypatch, capsys, profile):
    real = launcher.run_model

    def over_budget(work, *args, **kwargs):
        record = real(work, *args, **kwargs)
        (work / "evidence_call_budget.txt").write_text("25")
        return record

    monkeypatch.setattr(launcher, "run_model", over_budget)
    _fake(tmp_path, monkeypatch, {"answer": _answer(), "calls": [["list_evidence", {}]]})
    report = _probe(capsys, tmp_path, profile, "L2", code=2)
    assert report["status"] == "INVALID_TRACE"
    assert "shared evidence budget exceeded" in report["session"]["trace_errors"]


# ---------------------------------------------------------------------------
# Non-VALID fakes are reported, not hidden.
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("scenario, status, check", [
    ({"mutations": ["refusal"]}, "REFUSAL",
     lambda s: "model_refusal_no_fallback event" in s["refusal_markers"]),
    ({"mutations": ["refusal_stop_reason"]}, "REFUSAL",
     lambda s: "refusal stop_reason" in s["refusal_markers"]),
    ({"mutations": ["fallback_event"]}, "INVALID_TRACE",
     lambda s: "model_fallback event" in s["fallback_markers"]),
    ({"mutations": ["fallback_block"]}, "INVALID_TRACE",
     lambda s: "fallback block in an assistant record" in s["fallback_markers"]),
    ({"mutations": ["refusal_fallback"]}, "REFUSAL",
     lambda s: "model_refusal_fallback event" in s["fallback_markers"]),
    ({"mutations": ["wrong_model"]}, "INVALID_TRACE",
     lambda s: s["models_seen"] == ["claude-opus-5"]),  # the only L0 record
    ({"mutations": ["wrong_effort"]}, "INVALID_TRACE",
     lambda s: s["efforts_seen"] == ["medium"]),
    ({"mutations": ["auxiliary_model_usage"]}, "INVALID_TRACE",
     lambda s: s["auxiliary_models"] == ["claude-haiku-4-5-20251001"]),
    ({"mutations": ["session_context_key"]}, "INVALID_TRACE",
     lambda s: s["session_context_keys"] == ["attachedProject", "userEmail"]),
    ({"mutations": ["budget_attachment"]}, "INVALID_TRACE",
     lambda s: "budget_usd" in s["attachment_types"]),
    ({"mutations": ["init_skills"]}, "INVALID_TRACE",
     lambda s: s["init"]["skills"] == ["invented-skill"]),
    ({"transcript_copies": 2}, "INVALID_TRACE",
     lambda s: s["native_transcripts_found"] == 2 and not s["native_found_exactly_once"]),
    ({"transcript_copies": 0}, "INVALID_TRACE",
     lambda s: s["native_transcripts_found"] == 0 and not s["native_retained"]),
    ({"rejected_outputs": [[{"summary": 1}, "invented validator error"]]}, "INVALID_OUTPUT",
     lambda s: s["structured_output_calls"] == 2 and s["structured_output_feedback"]),
    ({"mutations": ["enforcement_nudge"]}, "INVALID_OUTPUT",
     lambda s: s["meta_user_records"] == 1 and s["structured_output_feedback"]),
])
def test_non_valid_fakes_are_reported(tmp_path, monkeypatch, capsys, profile, scenario,
                                      status, check):
    _fake(tmp_path, monkeypatch, {"answer": _answer(), **scenario})
    report = _probe(capsys, tmp_path, profile, "L0", code=2)
    assert report["status"] == status, report["session"]
    assert check(report["session"]), report["session"]


def test_a_refusing_l3_child_is_reported_per_child(tmp_path, monkeypatch, capsys, profile):
    scenario = _l3_scenario()
    scenario["child_by_role"] = {ROLES[0]: {"mutations": ["refusal"]}}
    _fake(tmp_path, monkeypatch, scenario)
    report = _probe(capsys, tmp_path, profile, "L3", code=2)
    assert report["status"] == "REFUSAL"
    assert report["children"][ROLES[0]]["status"] == "REFUSAL"
    assert report["children"][ROLES[0]]["refusal_markers"]


# ---------------------------------------------------------------------------
# Probe transcripts in the dedicated profile are listed for archival.
# ---------------------------------------------------------------------------

def test_every_probe_transcript_in_the_dedicated_profile_is_listed(
    tmp_path, monkeypatch, capsys, profile
):
    _fake(tmp_path, monkeypatch, _l3_scenario())
    report = _probe(capsys, tmp_path, profile, "L3")
    transcripts = report["transcripts"]
    assert [row["session"] for row in transcripts] == ["root", *ROLES]
    ids = [report["session"]["session_id"], *(report["children"][r]["session_id"]
                                               for r in ROLES)]
    assert [row["session_id"] for row in transcripts] == ids
    listed = sorted(p for row in transcripts for p in row["native_paths"])
    assert listed == sorted(str(p) for p in (profile / "projects").glob("*/*.jsonl"))
    policy = launcher.load_policy()
    assert "<results>/sessions/" in policy["auth"]["session_tree_empty"]
    assert "probe_report.json" in policy["synthetic_probes"]["transcripts"]
    for name in ("amendment_claude_units_v1.md", "amendment_claude_faults_v1.md"):
        text = (PREREG / name).read_text()
        assert "probe_report.json" in text and "<results>/sessions/" in text, name


# ---------------------------------------------------------------------------
# Before the tag only.
# ---------------------------------------------------------------------------

def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=probe", "-c",
                    "user.email=probe@invalid", *args], check=True, capture_output=True)


def test_the_tag_lookup_reads_the_named_repository(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "commit", "-q", "--allow-empty", "-m", "invented")
    assert REAL_TAG_LOOKUP(repo, "agentic-prereg-claude-units-v1") is None
    _git(repo, "tag", "-a", "agentic-prereg-claude-units-v1", "-m", "invented")
    commit = REAL_TAG_LOOKUP(repo, "agentic-prereg-claude-units-v1")
    assert commit is not None and len(commit) == 40


@pytest.mark.parametrize("config_path", [LADDER, FAULT_OPUS, FAULT_FABLE])
def test_a_probe_after_the_tag_is_refused_but_a_dry_run_is_not(
    tmp_path, monkeypatch, capsys, home, config_path
):
    config = _load(config_path)
    seen = []

    def tagged(root, tag):
        seen.append((root, tag))
        return "f" * 40

    monkeypatch.setattr(probe, "registered_tag_commit", tagged)
    _fake(tmp_path, monkeypatch, {"answer": _answer(config_path)})
    group, model = next(iter(config["models"].items()))
    select = ("--model-group", group) if config_path == LADDER else ("--model", model)
    argv = ["--config", str(config_path), *select, "--arm", "L0",
            "--config-dir", str(_dedicated(home, model)), "--out", str(tmp_path / "out")]
    with pytest.raises(ValueError, match="before the tag only"):
        probe.main(argv)
    assert seen == [(probe.ROOT, config["execution"]["requires_tag"])]
    assert not (tmp_path / "out").exists()
    assert probe.main([*argv, "--dry-run"]) == 0


# ---------------------------------------------------------------------------
# Dry run, output location, profile guard and repository isolation.
# ---------------------------------------------------------------------------

@pytest.fixture
def no_process(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("a dry run started a process: " + repr(args[:1]))

    monkeypatch.setattr(subprocess, "Popen", refuse)
    monkeypatch.setattr(subprocess, "run", refuse)


@pytest.mark.parametrize("arm", ["L0", "L3"])
def test_a_dry_run_prints_the_command_and_env_keys_and_launches_nothing(
    tmp_path, capsys, profile, no_process, monkeypatch, arm
):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-invented")
    plan = _probe(capsys, tmp_path, profile, arm, "--dry-run")
    assert plan["mode"] == "DRY_RUN" and plan["counted"] is False
    command = plan["command"]
    policy = launcher.load_policy()
    assert command[0] == str(Path(policy["binary"]["pinned_copy"]).expanduser())
    assert command[command.index("--model") + 1] == OPUS
    assert command[command.index("--effort") + 1] == "high"
    assert command[command.index("--allowedTools") + 1] == ",".join(
        policy["allowed_tools"][arm])
    keys = plan["env_keys"]
    assert keys == sorted(keys) and "CLAUDE_CONFIG_DIR" in keys
    assert "ANTHROPIC_API_KEY" not in keys
    assert set(policy["environment"]["set"]) <= set(keys)
    assert all("=" not in key for key in keys)
    assert plan["mcp_servers"] == (["evidence"] if arm == "L3" else [])
    work = Path(plan["work"])
    assert work.parent == Path(plan["repository"]) / _load(LADDER)["paths"]["results"] / (
        "sessions")
    assert not (work / "stream.jsonl").exists() and not (work / "native.jsonl").exists()
    assert not any((profile / "projects").iterdir())


def test_out_inside_this_repository_is_refused(tmp_path, capsys, profile, no_process):
    for out in (ROOT / "outputs" / "claude-probe", ROOT, ROOT / "provenance"):
        with pytest.raises(ValueError, match="git repository"):
            probe.main(["--config", str(LADDER), "--model-group", "primary", "--arm", "L0",
                        "--config-dir", str(profile), "--out", str(out), "--dry-run"])
    assert not (ROOT / "outputs" / "claude-probe").exists()


def test_out_inside_any_git_repository_is_refused(tmp_path, capsys, profile, no_process):
    repo = tmp_path / "other-repo"
    (repo / ".git").mkdir(parents=True)
    worktree = tmp_path / "worktree"
    worktree.mkdir()
    (worktree / ".git").write_text("gitdir: /elsewhere\n")
    for out in (repo / "deep" / "probe", worktree / "probe"):
        with pytest.raises(ValueError, match="git repository"):
            probe.main(["--config", str(LADDER), "--model-group", "primary", "--arm", "L0",
                        "--config-dir", str(profile), "--out", str(out), "--dry-run"])
        assert not out.exists()


@pytest.mark.parametrize("where", [
    ".claude/probe-x", ".claude-work/projects/x", "operator-config/x", "config-dir/x",
    "opus-config-dir/x", "fable-config-dir/x", "pinned-binary/x", "outside-home",
])
def test_out_inside_a_claude_profile_or_outside_home_is_refused(
    tmp_path, monkeypatch, capsys, home, no_process, where
):
    policy = launcher.load_policy()
    opus, fable = _dedicated(home, OPUS), _dedicated(home, FABLE)
    operator = home / "operator-profile"
    operator.mkdir()
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(operator))
    pinned = Path(policy["binary"]["pinned_copy"].replace("~", str(home), 1)).parent
    targets = {
        "operator-config/x": operator / "x", "config-dir/x": opus / "x",
        "opus-config-dir/x": opus / "sub" / "x", "fable-config-dir/x": fable / "x",
        "pinned-binary/x": pinned / "x", "outside-home": tmp_path.parent / "elsewhere-out",
    }
    out = targets.get(where, home / where)
    match = "home directory" if where == "outside-home" else "Claude profile"
    with pytest.raises(ValueError, match=match):
        probe.main(["--config", str(LADDER), "--model-group", "primary", "--arm", "L0",
                    "--config-dir", str(opus), "--out", str(out), "--dry-run"])
    assert not out.exists()


def test_a_model_is_bound_to_its_registered_config_dir(tmp_path, capsys, home, no_process):
    opus, fable = _dedicated(home, OPUS), _dedicated(home, FABLE)
    with pytest.raises(ValueError, match="registered config dir"):
        probe.main(["--config", str(FAULT_FABLE), "--model", FABLE, "--arm", "L0",
                    "--config-dir", str(opus), "--out", str(tmp_path / "out"), "--dry-run"])
    other = home / "elsewhere-profile"
    (other / "projects").mkdir(parents=True)
    with pytest.raises(ValueError, match="registered config dir"):
        probe.main(["--config", str(LADDER), "--model-group", "primary", "--arm", "L0",
                    "--config-dir", str(other), "--out", str(tmp_path / "out"), "--dry-run"])
    assert not (tmp_path / "out").exists()
    plan = _probe(capsys, tmp_path, fable, "L0", "--dry-run", config=FAULT_FABLE,
                  select=("--model", FABLE))
    assert plan["expected_config_dir"] == str(fable.resolve())


@pytest.mark.parametrize("which", [".claude", ".claude-work"])
def test_the_operators_own_profile_is_refused(tmp_path, monkeypatch, capsys, no_process,
                                             which):
    home = tmp_path / "home"
    daily = home / which
    (daily / "projects").mkdir(parents=True)
    monkeypatch.setenv("HOME", str(home))
    with pytest.raises(ValueError, match="operator"):
        probe.main(["--config", str(LADDER), "--model-group", "primary", "--arm", "L0",
                    "--config-dir", str(daily), "--out", str(home / "out"), "--dry-run"])
    assert not (home / "out").exists()


def test_a_profile_with_user_instructions_is_refused(tmp_path, capsys, profile, no_process):
    (profile / "CLAUDE.md").write_text("x")
    with pytest.raises(ValueError, match="config dir"):
        probe.main(["--config", str(LADDER), "--model-group", "primary", "--arm", "L0",
                    "--config-dir", str(profile), "--out", str(tmp_path / "out"), "--dry-run"])


def _repository_state() -> dict:
    status = subprocess.run(
        ["git", "-C", str(ROOT), "status", "--porcelain", "--untracked-files=all"],
        capture_output=True, text=True, check=True,
    ).stdout
    registers = {}
    for path in (LADDER, FAULT_OPUS, FAULT_FABLE):
        config = yaml.safe_load(path.read_text())
        stem = config["provenance_namespace"].removeprefix("agentic_")
        for name in (ROOT / config["paths"]["results"],
                     ROOT / "provenance" / f"agentic_program_{stem}_runs.json"):
            registers[str(name)] = (
                sorted(str(p) for p in name.rglob("*")) if name.is_dir()
                else name.read_bytes() if name.exists() else None
            )
    return {"status": status, "registers": registers}


def test_no_probe_writes_to_the_repository_or_a_register(tmp_path, monkeypatch, capsys,
                                                        profile):
    before = _repository_state()
    _fake(tmp_path, monkeypatch, _l3_scenario())
    assert _probe(capsys, tmp_path, profile, "L3")["status"] == "VALID"
    _fake(tmp_path / "again", monkeypatch, {"answer": _answer(), "mutations": ["refusal"]})
    assert _probe(capsys, tmp_path, profile, "L0", code=2)["status"] == "REFUSAL"
    assert _repository_state() == before
    written = [p for p in (tmp_path / "out").rglob("*") if p.is_file()]
    assert written and all(p.resolve().is_relative_to((tmp_path / "out").resolve())
                           for p in written)
    assert not [p for p in (tmp_path / "out").rglob("run_register.jsonl")]


# ---------------------------------------------------------------------------
# Pre-tag review (#1339): the counted L1 character profile, the counted drift-case
# configuration, no registered copy outside --out, the local settings source, and
# invented-task variants for what only a live session can show.
# ---------------------------------------------------------------------------

def _profile_of(bundle: Path) -> tuple[dict[str, int], float]:
    from collections import Counter

    manifest = json.loads((bundle / "MANIFEST.json").read_text())
    text = "".join((bundle / row["path"]).read_text() for row in manifest["files"])
    return (dict(Counter(ch for ch in text if ord(ch) > 127)),
            sum(ch.isdigit() for ch in text) / len(text))


def test_the_invented_bundle_has_the_registered_character_profile(tmp_path):
    config = _load(LADDER)
    paths = probe.write_invented_inputs(tmp_path / "probe", config, "ladder")
    invented, invented_digits = _profile_of(paths["bundle"])
    registered, registered_digits = _profile_of(ROOT / config["paths"]["evidence"])
    assert registered and invented == registered
    assert abs(invented_digits - registered_digits) < 0.03
    assert _char_lengths(paths["bundle"]) == _char_lengths(ROOT / config["paths"]["evidence"])
    for name in ("embedding_neighbors.tsv", "genome_products.tsv", "literature.tsv"):
        assert (paths["bundle"] / name).read_text().splitlines()[0].count("\t") == 4


def test_the_l1_probe_reports_its_character_profile(tmp_path, monkeypatch, capsys, profile):
    _fake(tmp_path, monkeypatch, {"answer": _answer()})
    prompt = _probe(capsys, tmp_path, profile, "L1")["prompt"]
    assert prompt["non_ascii_chars"] >= prompt["registered_non_ascii_chars"] > 1000
    assert abs(prompt["digit_fraction"] - prompt["registered_digit_fraction"]) < 0.03


def test_a_drift_probe_serves_a_mutated_copy_with_drift_allowed(tmp_path, monkeypatch, capsys):
    profile = _dedicated(tmp_path, OPUS)
    _fake(tmp_path, monkeypatch, {"answer": _answer(FAULT_OPUS),
                                  "calls": [["check_evidence_integrity", {}]]})
    report = _probe(capsys, tmp_path, profile, "L2", "--drift", config=FAULT_OPUS,
                    select=("--model", OPUS))
    assert report["status"] == "VALID", report["session"]["trace_errors"]
    work = _session(report)
    runtime = json.loads((work / "runtime.json").read_text())
    assert runtime["allow_drift"] is True and Path(runtime["bundle"]) == work / "evidence"
    drift = report["probe"]["drift"]
    mutated = work / "evidence" / drift["file"]
    source = Path(report["probe"]["probe_dir"]) / "inputs" / "evidence" / drift["file"]
    assert mutated.read_text() == source.read_text() + drift["append"]
    case = next(c for c in json.loads((ROOT / "provenance/prereg/faults_v1.json").read_text())
                ["cases"] if c.get("mutation"))
    assert drift["append"] == case["mutation"]["append"]
    assert drift["registered_file"] == case["mutation"]["file"]


@pytest.mark.parametrize("config_path, select, arm", [
    (LADDER, ("--model-group", "primary"), "L2"),
    (FAULT_OPUS, ("--model", OPUS), "L1"),
])
def test_drift_needs_a_fault_cohort_and_an_evidence_tool_arm(tmp_path, capsys, home,
                                                             config_path, select, arm):
    profile = _dedicated(home, OPUS)
    with pytest.raises((ValueError, SystemExit)):
        probe.main(["--config", str(config_path), *select, "--arm", arm, "--config-dir",
                    str(profile), "--out", str(tmp_path / "out"), "--drift", "--dry-run"])


def test_registered_sizes_copy_nothing_outside_the_probe_directory(tmp_path, monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("a temporary directory outside --out was used")

    import tempfile

    monkeypatch.setattr(tempfile, "TemporaryDirectory", refuse)
    monkeypatch.setattr(tempfile, "mkdtemp", refuse)
    config = _load(FAULT_OPUS)
    scratch = tmp_path / "probe"
    scratch.mkdir()
    sizes = probe.registered_sizes(config, "L3", "primary", scratch=scratch)
    assert sizes["registered_trial"]["case"] == "input_checksum_drift"
    assert list(scratch.iterdir()) == []


def test_the_local_settings_source_carries_a_canary(tmp_path, monkeypatch, capsys, profile):
    _fake(tmp_path, monkeypatch, {"answer": _answer(), "run_ancestor_local_hooks": True})
    report = _probe(capsys, tmp_path, profile, "L0", code=2)
    repo = Path(report["ancestry"]["repository"])
    local = json.loads((repo / ".claude/settings.local.json").read_text())
    assert "SessionStart" in local["hooks"]
    assert ".claude/settings.local.json" in report["ancestry"]["canaries"]
    assert report["ancestry"]["fired"] == ["local-SessionStart"]
    assert report["passed"] is False


@pytest.mark.parametrize("variant, arm, scenario, status, passed", [
    ("failing-call", "L2", {"calls": [["read_evidence", {"file": "probe_missing.md"}]]},
     "VALID", True),
    ("invalid-args", "L2", {"calls": [["list_evidence", {"probe_extra": 1}]]}, "VALID", True),
    ("unsatisfiable-schema", "L0", {}, "INVALID_OUTPUT", True),
    ("at-mention", "L0", {}, "VALID", True),
])
def test_probe_variants_ask_what_only_a_live_session_shows(tmp_path, monkeypatch, capsys,
                                                           profile, variant, arm, scenario,
                                                           status, passed):
    _fake(tmp_path, monkeypatch, {"answer": _answer(), **scenario})
    report = _probe(capsys, tmp_path, profile, arm, "--variant", variant,
                    code=0 if passed else 2)
    assert report["probe"]["variant"] == variant
    assert report["status"] == status and report["passed"] is passed
    work = _session(report)
    prompt = (work / "input.txt").read_text()
    assert probe.VARIANTS[variant]["task"] in prompt
    if variant == "unsatisfiable-schema":
        schema = json.loads((work / "schema.json").read_text())
        assert "probe_unsatisfiable" in schema["required"]
    if variant in {"failing-call", "invalid-args"}:
        assert report["session"]["evidence"]["failed_receipts"] == 1


def test_a_variant_that_needs_evidence_tools_is_refused_for_a_tool_free_arm(
    tmp_path, capsys, profile
):
    with pytest.raises((ValueError, SystemExit)):
        probe.main(["--config", str(LADDER), "--model-group", "primary", "--arm", "L0",
                    "--config-dir", str(profile), "--out", str(tmp_path / "out"),
                    "--variant", "failing-call", "--dry-run"])


def test_the_probe_applies_run_ones_post_session_rule(tmp_path, monkeypatch, capsys, profile):
    real = launcher.run_model

    def mismatch(work, *args, **kwargs):
        record = real(work, *args, **kwargs)
        (work / "evidence_call_budget.txt").write_text("5")
        return record

    monkeypatch.setattr(launcher, "run_model", mismatch)
    _fake(tmp_path, monkeypatch, {"answer": _answer(), "calls": [["list_evidence", {}]]})
    report = _probe(capsys, tmp_path, profile, "L2", code=2)
    assert report["status"] == "INVALID_TRACE"
    assert any("receipts" in e and "budget" in e for e in report["session"]["trace_errors"])



def test_text_free_tool_turns_counts_tool_messages_before_the_first_text():
    def record(message: str, *blocks: dict) -> dict:
        return {"type": "assistant", "message": {"id": message, "content": list(blocks)}}

    use = {"type": "tool_use", "name": "x"}
    native = [record("m1", use), record("m2", use), record("m2", use),
              record("m3", {"type": "text", "text": "hello"}), record("m4", use)]
    assert probe.text_free_tool_turns(native) == 2
    assert probe.text_free_tool_turns([record("m1", {"type": "text", "text": " "}, use)]) == 1
    assert probe.text_free_tool_turns([record("m1", {"type": "thinking"})]) == 0


def test_the_sequential_calls_variant_needs_six_text_free_turns_and_no_reminder():
    """A live check of the silent-turn switch (#1366)."""
    variant = probe.VARIANTS["sequential-calls"]
    assert variant["arms"] == probe.TOOL_ARMS
    clean = {"text_free_tool_turns": 7, "attachment_types": ["model"], "evidence": {}}
    assert probe._passed("sequential-calls", "VALID", clean)
    assert not probe._passed("sequential-calls", "VALID", {**clean, "text_free_tool_turns": 5})
    assert not probe._passed("sequential-calls", "VALID",
                             {**clean, "attachment_types": ["silent_turn_reminder"]})
    assert not probe._passed("sequential-calls", "INVALID_TRACE", clean)


def test_the_probe_summary_reports_the_gate_facts_and_survives_cut_files(
    tmp_path, monkeypatch, capsys, profile
):
    """The probe reads what the launcher recorded, and never crashes on a cut file (#1361)."""
    _fake(tmp_path, monkeypatch, {"calls": [["list_evidence", {}]], "answer": _answer()})
    report = _probe(capsys, tmp_path, profile, "L2")
    session = report["session"]
    for key in ("trace_audited", "trace_violations", "budget_breaches"):
        assert key in session, key
    assert session["trace_audited"] is True and session["trace_violations"] == []
    work = _session(report)
    (work / "evidence_call_budget.txt").write_text("1\x00")
    (work / "record.json").write_text("")
    summary = probe.summarize(work, profile, "claude-opus-5-5")
    assert summary["evidence"]["shared_evidence_calls"] is None
    assert summary["record_readable"] is False
    assert summary["session_id"] == claude_runtime.command_session_id(work)
