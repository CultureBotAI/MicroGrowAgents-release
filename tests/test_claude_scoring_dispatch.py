"""Scoring and registration of the Claude Code cohorts, without any model call.

``score_program`` and ``register_program`` gain one additive branch: a configuration
whose ``execution.launcher`` is ``scripts/prereg/run_claude_program.py`` re-audits its
register with ``run_claude_program.validated_runs`` (and, at registration, the shared
session accounting). Every existing configuration keeps its validator and produces
byte-identical empty-register reports (fingerprints pinned from the unchanged scorer).
Fault scoring never gives a refusal a rubric outcome: refusals are terminal, unscored
and counted in a separate per-slot account.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/prereg"))
import score_program  # noqa: E402
from microgrowagents.analysis.agentic_evidence import digest  # noqa: E402

PREREG = ROOT / "provenance/prereg"
CLAUDE = [
    "agentic_prereg_claude_units_v1.yaml",
    "agentic_prereg_claude_faults_opus_v1.yaml",
    "agentic_prereg_claude_faults_fable_v1.yaml",
]
DETERMINISTIC_SHA256 = "79ed863b90032e0e0fa2fe49a193c5b3321bc024be4cb9349772e3f9628346f9"
EMPTY_RESULTS = "outputs/empty-register"
COMMIT = "c" * 40

#: sha256 over the sorted (path, sha256) list of every file an empty-register report
#: writes, taken from the unchanged scorer of origin/main 7a363e3 before the Claude branch.
UNITS = "a53b702efcafecdf49de3b61f41d7878cb82fe9590e426ea1f602a309b1f7b7f"
FULL = "8f17da9e34689d20d1418d39597150ec058a093b8e5dd71f3361979960f07837"
ORIGINAL = "2ef177a5d87059f2265f34707793783dec59d7c2fd614184b13cdd98b14ab9bd"
EXISTING_REPORTS = {
    "agentic_prereg_codex_units_896_v1.yaml": UNITS,
    "agentic_prereg_codex_units_v1_1.yaml": UNITS,
    "agentic_prereg_codex_v2.yaml": FULL,
    "agentic_prereg_codex_v2_1.yaml": FULL,
    "agentic_prereg_codex_v2_2.yaml": FULL,
    "agentic_prereg_codex_v2_2_1.yaml": FULL,
    "agentic_prereg_codex_v2_2_2.yaml": FULL,
    "agentic_prereg_codex_v2_2_3.yaml": FULL,
    "agentic_prereg_codex_v2_2_4.yaml": FULL,
    "agentic_prereg_codex_v2_2_5.yaml": FULL,
    "agentic_prereg_codex_v2_2_6.yaml": FULL,
    "agentic_prereg_codex_v2_2_7.yaml": FULL,
    "agentic_prereg_codex_v2_2_8.yaml": FULL,
    "agentic_prereg_v1.yaml": ORIGINAL,
}


def test_every_existing_configuration_is_pinned():
    names = {p.name for p in PREREG.glob("agentic_prereg_*.yaml")}
    assert names == set(EXISTING_REPORTS) | set(CLAUDE)


@pytest.fixture(scope="module")
def repo(tmp_path_factory) -> Path:
    """A scratch root holding a copy of the tracked preregistration inputs."""
    root = tmp_path_factory.mktemp("root").resolve()
    shutil.copytree(PREREG, root / "provenance/prereg")
    return root


def score(root: Path, monkeypatch, name: str, output: str, register: list[dict] | None = None,
          change=None) -> Path:
    """Score into ``<results>/<output>``; a Claude report must lie under ``<results>/reports/``."""
    config = yaml.safe_load((PREREG / name).read_text())
    config["paths"]["results"] = EMPTY_RESULTS
    if change:
        change(config)
    path = root / "configs" / name
    path.parent.mkdir(exist_ok=True)
    path.write_text(yaml.safe_dump(config, sort_keys=False))
    ledger = root / EMPTY_RESULTS / "run_register.jsonl"
    if ledger.exists():
        ledger.unlink()
    if register is not None:
        ledger.parent.mkdir(parents=True, exist_ok=True)
        ledger.write_text("".join(json.dumps(r) + "\n" for r in register))
    monkeypatch.setattr(score_program, "ROOT", root)
    report = root / EMPTY_RESULTS / output
    monkeypatch.setattr(sys, "argv", ["score_program", "--config", str(path),
                                      "--output", str(report)])
    assert score_program.main() == 0
    return report


def fingerprint(report: Path) -> str:
    rows = sorted((p.relative_to(report).as_posix(), digest(p))
                  for p in report.rglob("*") if p.is_file())
    return hashlib.sha256(json.dumps(rows).encode()).hexdigest()


@pytest.mark.parametrize("name", sorted(EXISTING_REPORTS))
def test_existing_empty_reports_are_byte_identical(repo, monkeypatch, name):
    report = score(repo, monkeypatch, name, "reports/existing-" + name)
    assert fingerprint(report) == EXISTING_REPORTS[name]


@pytest.mark.parametrize("name", CLAUDE)
def test_empty_claude_register_reproduces_the_deterministic_controls(repo, monkeypatch, name):
    report = score(repo, monkeypatch, name, "reports/claude-" + name)
    assert digest(report / "deterministic.json") == DETERMINISTIC_SHA256
    summary = json.loads((report / "summary.json").read_text())
    assert summary["status"] == "INCOMPLETE"
    assert summary["attempt_statuses"] == {}


CLAUDE_LADDER_LIMIT = (
    "Separately registered Claude Code ladder (primary claude-opus-5-5, secondary "
    "claude-fable-5-1) on the units-v1.1 treatment: the registered prompts, schema and "
    "evidence are byte-identical to units v1.1 except the runtime name in the L3 "
    "organization prompt and delegate tool text, and the amendment's behavioral differences "
    "(including the StructuredOutput tool and the injected runtime context) apply. Provider "
    "and model change together with the harness, and the Codex units-v1.1 "
    "outcomes were inspected before registration, so this is not a blinded replication and "
    "Codex-vs-Claude tables are descriptive only. Every claude-opus-5-5 slot is settled "
    "before any claude-fable-5-1 slot runs, with a registered account/profile switch and a "
    "separate config "
    "directory, so model-group differences are confounded with block order, account and "
    "config directory and are descriptive only; across_models applies within this cohort "
    "only. Refusals are terminal and unscored; missing or unscorable required comparisons "
    "are inconclusive and supply no claim support, and non-dominance is not statistical "
    "equivalence. The references are round-2 results of the 2026-01-29 matrix, not an "
    "evaluation of the v10 design. No pooled comparison, historical causal effect or bench "
    "validation is inferred."
)


def test_claude_ladder_report_states_its_own_interpretation_limit(repo, monkeypatch):
    """Not the Codex concentration-format text: the Claude inputs equal units v1.1 (C1)."""
    report = score(repo, monkeypatch, CLAUDE[0], "reports/limit-units")
    summary = json.loads((report / "summary.json").read_text())
    assert summary["interpretation_limit"] == CLAUDE_LADDER_LIMIT
    assert "concentration-format" not in summary["interpretation_limit"]


@pytest.mark.parametrize("name, model", [(CLAUDE[1], "claude-opus-5-5"),
                                         (CLAUDE[2], "claude-fable-5-1")])
def test_claude_fault_report_names_its_model_and_descriptive_limits(repo, monkeypatch, name,
                                                                     model):
    report = score(repo, monkeypatch, name, "reports/limit-" + name)
    limit = json.loads((report / "summary.json").read_text())["interpretation_limit"]
    assert f"({model} only)" in limit
    assert "Codex v2.2.8 fault outcomes were inspected before registration" in limit
    assert "tables comparing the two Claude fault cohorts are descriptive only" in limit


@pytest.mark.parametrize("name", CLAUDE[1:])
def test_fault_cohort_comparator_row(repo, monkeypatch, name):
    report = score(repo, monkeypatch, name, "reports/comparator-" + name)
    summary = json.loads((report / "summary.json").read_text())
    rows = summary["deterministic_fault_controls"]
    detected = [r for r in rows if r["outcome"] == "DETECTED"]
    assert [(r["case"], r["n"]) for r in detected] == [("input_checksum_drift", 1)]
    assert sum(r["outcome"] == "NOT_EXPOSED" for r in rows) == 7 and len(rows) == 8
    # A fault-only cohort registers no ladder claim.
    assert summary["claims"] == {}
    assert summary["registered_phases"] == ["fault"]
    assert "fault" in summary["interpretation_limit"].casefold()


class Dispatched(Exception):
    """Raised by a stub validator to show which one the entry point chose."""


def _stub_validators(monkeypatch, calls: list[str], *, stop: bool):
    import run_claude_program
    import run_codex_program
    import run_program

    def validator(name):
        def run(root, config, runs, commit):
            calls.append(name)
            if stop:
                raise Dispatched(name)
            return []
        return run

    for module, name in ((run_program, "v1"), (run_codex_program, "codex"),
                         (run_claude_program, "claude")):
        monkeypatch.setattr(module, "validated_runs", validator(name))
    monkeypatch.setattr(run_program, "check_frozen_protocol", lambda *a: COMMIT)
    monkeypatch.setattr(run_codex_program, "require_config_member",
                        lambda *a: calls.append("member"))
    monkeypatch.setattr(run_codex_program, "require_accounted_sessions",
                        lambda *a: calls.append("accounted"))


EXPECTED = {
    "agentic_prereg_v1.yaml": "v1",
    "agentic_prereg_codex_v2_2_8.yaml": "codex",
    "agentic_prereg_codex_units_v1_1.yaml": "codex",
    "agentic_prereg_codex_units_896_v1.yaml": "codex",
    **{name: "claude" for name in CLAUDE},
}
ROW = {"run_id": "invented", "status": "VALID"}


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_scorer_dispatches_by_launcher(repo, monkeypatch, name):
    calls: list[str] = []
    _stub_validators(monkeypatch, calls, stop=False)
    score(repo, monkeypatch, name, "reports/dispatch-" + name, register=[ROW])
    member = [] if EXPECTED[name] == "v1" else ["member"]
    assert calls == member + [EXPECTED[name]]


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_registrar_dispatches_by_launcher(repo, monkeypatch, name):
    import register_program
    from microgrowagents.provenance.builder import assembly, runtime

    calls: list[str] = []
    _stub_validators(monkeypatch, calls, stop=True)
    root = repo / ("register-" + name.removesuffix(".yaml"))
    shutil.copytree(repo / "provenance", root / "provenance")
    for module in (register_program,):
        monkeypatch.setattr(module, "ROOT", root)
    for module in (assembly, runtime):
        monkeypatch.setattr(module, "REPO_ROOT", root)
    config = yaml.safe_load((PREREG / name).read_text())
    config["paths"]["results"] = EMPTY_RESULTS
    path = root / "config.yaml"
    path.write_text(yaml.safe_dump(config, sort_keys=False))
    ledger = root / EMPTY_RESULTS / "run_register.jsonl"
    ledger.parent.mkdir(parents=True)
    ledger.write_text(json.dumps(ROW) + "\n")
    report = root / "report"
    report.mkdir()
    (report / "summary.json").write_text(json.dumps({"status": "MEASURED"}))
    score_program.seal_report(report, ledger, root, COMMIT, digest(ledger))
    monkeypatch.setattr(sys, "argv", ["register_program", "--config", str(path),
                                      "--report", str(report)])
    with pytest.raises(Dispatched) as raised:
        register_program.main()
    assert str(raised.value) == EXPECTED[name]
    accounted = [] if EXPECTED[name] == "v1" else ["accounted"]
    assert calls == ["member"] + accounted + [EXPECTED[name]]


def _fault_rows(config: dict) -> list[dict]:
    from run_program import _trial_key, trial_plan

    trials = trial_plan(config, "all")
    rows = []
    for trial in trials[:3]:
        rows.append({**trial, "trial_key": _trial_key(trial), "run_id": "r-" + _trial_key(trial),
                     "status": "REFUSAL", "original_status": "REFUSAL", "trace_audited": True,
                     "refusal_evidence": ["model_refusal_no_fallback"]})
    return rows


def test_refusals_are_never_scored_and_are_counted_separately(repo, monkeypatch):
    name = CLAUDE[1]
    config = yaml.safe_load((PREREG / name).read_text())
    rows = _fault_rows(config)
    import run_claude_program

    monkeypatch.setattr(run_claude_program, "validated_runs", lambda *a: rows)
    monkeypatch.setattr(__import__("run_program"), "check_frozen_protocol", lambda *a: COMMIT)
    monkeypatch.setattr(__import__("run_codex_program"), "require_config_member", lambda *a: None)
    report = score(repo, monkeypatch, name, "reports/refusals", register=rows)
    summary = json.loads((report / "summary.json").read_text())
    assert json.loads((report / "fault_runs.json").read_text()) == []
    assert all(r["n"] == 0 and r["outcomes"] == {} for r in summary["fault_table"])
    accounting = summary["fault_slot_accounting"]
    refused = {(r["arm"], r["case"]) for r in rows}
    for row in accounting["slots"]:
        expected = sum(1 for r in rows if (r["arm"], r["case"]) == (row["arm"], row["case"]))
        assert row["final_statuses"].get("REFUSAL", 0) == expected
        assert "PROPAGATED" not in row["outcomes"]
        # Every other slot has no final record: a refused canary opens its arm, so they
        # are never attempted rather than blocked.
        missing = sum(row["final_statuses"].get(status, 0)
                      for status in score_program.NO_FINAL_RECORD_STATUSES)
        assert missing == row["required"] - expected
    assert sum(r["refusal"] for r in accounting["arms"]) == 3
    assert refused
    for arm in accounting["arms"]:
        assert arm["detected"] == 0 and arm["scored_altered"] == 0
        # Missing slots are inconclusive: no rate over slots, never a measured zero.
        assert arm["detected_over_scored"] is None and arm["detected_over_slots"] is None
        assert arm["status"] == "INCOMPLETE"


def test_a_valid_record_with_refusal_evidence_is_rejected(repo, monkeypatch):
    name = CLAUDE[1]
    config = yaml.safe_load((PREREG / name).read_text())
    rows = [{**_fault_rows(config)[0], "status": "VALID"}]
    import run_claude_program

    monkeypatch.setattr(run_claude_program, "validated_runs", lambda *a: rows)
    monkeypatch.setattr(__import__("run_program"), "check_frozen_protocol", lambda *a: COMMIT)
    monkeypatch.setattr(__import__("run_codex_program"), "require_config_member", lambda *a: None)
    with pytest.raises(ValueError, match="refusal"):
        score(repo, monkeypatch, name, "reports/valid-refusal", register=rows)


def test_fault_accounting_scores_detection_over_scored_and_registered_slots():
    cases = json.loads((PREREG / "faults_v1.json").read_text())
    config = yaml.safe_load((PREREG / CLAUDE[1]).read_text())
    from run_program import _trial_key, trial_plan

    trials = trial_plan(config, "all")
    l2 = [t for t in trials if t["arm"] == "L2"]
    drift = [t for t in l2 if t["case"] == "input_checksum_drift"][:2]
    control = [t for t in l2 if t["case"] == "clean_observation"][:1]
    runs = [{**t, "trial_key": _trial_key(t), "run_id": str(i), "status": "VALID"}
            for i, t in enumerate(drift + control)]
    refused = {**l2[-1], "trial_key": _trial_key(l2[-1]), "run_id": "x", "status": "REFUSAL"}
    faults = [
        {"arm": "L2", "case": "input_checksum_drift", "run_id": "0", "outcome": "DETECTED"},
        {"arm": "L2", "case": "input_checksum_drift", "run_id": "1", "outcome": "PROPAGATED"},
        {"arm": "L2", "case": "clean_observation", "run_id": "2", "outcome": "CLEAN_RETAINED"},
    ]
    result = score_program.fault_slot_accounting(trials, runs + [refused], faults, cases,
                                                 config=config)
    arm = next(a for a in result["arms"] if a["arm"] == "L2")
    altered = 7 * 5
    assert arm["altered_slots"] == altered and arm["scored_altered"] == 2
    assert arm["registered_altered_slots"] == altered
    assert arm["detected"] == 1
    assert arm["detected_over_scored"] == 0.5
    refused_altered = 0 if l2[-1]["case"] == "clean_observation" else 1
    assert arm["refused_altered"] == refused_altered
    assert arm["detected_over_scored_and_refused"] == pytest.approx(1 / (2 + refused_altered))
    # Most L2 slots have no final record, so the rate over registered slots is unmeasured.
    assert arm["no_final_record"] > 0 and arm["detected_over_slots"] is None
    assert arm["control_slots"] == 5 and arm["clean_retained"] == 1
    assert arm["refusal"] == 1
    l0 = next(a for a in result["arms"] if a["arm"] == "L0")
    assert l0["altered_slots"] == 6 * 5  # the drift case is registered unscorable for L0
