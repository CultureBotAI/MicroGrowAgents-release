"""What a Claude cohort's scored report states, from synthetic registers only.

No model is called. Each test scores invented proposals or statuses through the
maintained scorer (``score_program.main``) with the tag check and the trace re-audit
stubbed, the same way ``tests/test_claude_scoring_dispatch.py`` does, and checks the
report's identity, completeness and per-slot accounting.
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/prereg"))
# Imported before any test patches score_program.ROOT, which it copies at import (#1357).
import register_program  # noqa: E402
import score_program  # noqa: E402
from run_program import _trial_key, trial_plan  # noqa: E402

PREREG = ROOT / "provenance/prereg"
UNITS = "agentic_prereg_claude_units_v1.yaml"
FAULTS_OPUS = "agentic_prereg_claude_faults_opus_v1.yaml"
FAULTS_FABLE = "agentic_prereg_claude_faults_fable_v1.yaml"
RESULTS = "outputs/claude-synthetic"
COMMIT = "c" * 40


def load(name: str) -> dict:
    config = yaml.safe_load((PREREG / name).read_text())
    config["paths"]["results"] = RESULTS
    return config


@pytest.fixture(scope="module")
def repo(tmp_path_factory) -> Path:
    """A scratch root holding a copy of the tracked preregistration inputs."""
    root = tmp_path_factory.mktemp("root").resolve()
    shutil.copytree(PREREG, root / "provenance/prereg")
    return root


def rows_for(config: dict, statuses: dict[str, list[str]] | None = None,
             default: str | None = None) -> list[dict]:
    """Register rows for every registered slot: ``statuses[key]`` lists its attempts.

    Slots absent from ``statuses`` get one ``default`` attempt, or none when it is None.
    """
    rows = []
    for trial in trial_plan(config, "all"):
        key = _trial_key(trial)
        attempts = (statuses or {}).get(key, [default] if default else [])
        for index, status in enumerate(attempts):
            row = {**trial, "trial_key": key, "run_id": f"r{index}-{key}", "status": status,
                   "original_status": status, "model": config["models"][trial["model_group"]],
                   "started_at": "2026-10-11T00:00:00+00:00", "trace_audited": True}
            if status == "REFUSAL":
                row["refusal_evidence"] = ["invented refusal event"]
            rows.append(row)
    return rows


def run_score(root: Path, monkeypatch, name: str, output: str, rows: list[dict],
              config: dict | None = None) -> Path:
    """Score ``rows`` (already re-audited) for ``name`` into ``<results>/reports/<output>``."""
    import run_claude_program
    import run_codex_program
    import run_program

    config = config or load(name)
    path = root / "configs" / name
    path.parent.mkdir(exist_ok=True)
    path.write_text(yaml.safe_dump(config, sort_keys=False))
    ledger = root / RESULTS / "run_register.jsonl"
    ledger.parent.mkdir(parents=True, exist_ok=True)
    ledger.write_text("".join(json.dumps(r) + "\n" for r in rows))
    monkeypatch.setattr(run_claude_program, "validated_runs", lambda *a: rows)
    monkeypatch.setattr(run_program, "check_frozen_protocol", lambda *a: COMMIT)
    monkeypatch.setattr(run_codex_program, "require_config_member", lambda *a: None)
    monkeypatch.setattr(score_program, "ROOT", root)
    report = root / RESULTS / "reports" / output
    monkeypatch.setattr(sys, "argv", ["score_program", "--config", str(path),
                                      "--output", str(report)])
    assert score_program.main() == 0
    return report


def summary_of(report: Path) -> dict:
    return json.loads((report / "summary.json").read_text())


HISTORICAL = ["Total_Phosphate", "(NH4)2SO4", "CoCl2", "Succinate", "Methanol", "PQQ"]


def proposal(names: list[str], unit: str = "mM") -> dict:
    """An invented schema-shaped proposal over wide ranges (every winner reachable)."""
    return {
        "factors": [{"name": name, "min": 0.0001, "max": 1000.0, "unit": unit,
                     "objective_rationale": "invented"} for name in names],
        "excluded": [],
        "objectives_addressed": ["biomass", "nd_depletion"],
        "notes": "",
    }


def with_proposals(root: Path, rows: list[dict], make) -> list[dict]:
    """Deposit ``make(row)`` for every VALID row and point the row at it."""
    for row in rows:
        if row["status"] != "VALID":
            continue
        path = root / RESULTS / "proposals" / (row["run_id"].replace(":", "_") + ".json")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(make(row)))
        row["proposal_path"] = str(path.relative_to(root))
    return rows


# ---------------------------------------------------------------------------
# C2: every Claude report names its cohort and models, and every row its model.
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("name", [UNITS, FAULTS_OPUS, FAULTS_FABLE])
def test_summary_names_the_cohort_and_its_models(repo, monkeypatch, name):
    config = load(name)
    summary = summary_of(run_score(repo, monkeypatch, name, "identity-" + name, []))
    assert summary["cohort"] == config["prereg_id"]
    assert summary["models"] == config["models"]


def test_the_two_fault_reports_differ_in_identity(repo, monkeypatch):
    """Both fault cohorts use model group "primary"; only the identity fields tell them apart."""
    opus = summary_of(run_score(repo, monkeypatch, FAULTS_OPUS, "who-opus", []))
    fable = summary_of(run_score(repo, monkeypatch, FAULTS_FABLE, "who-fable", []))
    assert (opus["cohort"], fable["cohort"]) == (
        "agentic-prereg-claude-faults-opus-v1", "agentic-prereg-claude-faults-fable-v1")
    assert opus["models"] == {"primary": "claude-opus-5-5"}
    assert fable["models"] == {"primary": "claude-fable-5-1"}
    for summary, model in ((opus, "claude-opus-5-5"), (fable, "claude-fable-5-1")):
        accounting = summary["fault_slot_accounting"]
        assert {row["model"] for row in accounting["slots"]} == {model}
        assert {row["model"] for row in accounting["arms"]} == {model}


def test_every_scored_row_names_its_model(repo, monkeypatch):
    config = load(UNITS)
    rows = with_proposals(repo, rows_for(config, default="VALID"),
                          lambda row: proposal(HISTORICAL))
    report = run_score(repo, monkeypatch, UNITS, "row-models", rows)
    ladder = json.loads((report / "ladder_runs.json").read_text())
    assert len(ladder) == 40
    assert all(row["model"] == config["models"][row["model_group"]] for row in ladder)
    table = (report / "ladder_table.tsv").read_text().splitlines()
    assert table[0].split("\t")[:3] == ["model_group", "model", "arm"]
    assert {line.split("\t")[1] for line in table[1:]} == set(config["models"].values())

    config = load(FAULTS_FABLE)
    rows = with_proposals(repo, rows_for(config, default="VALID"),
                          lambda row: {"evidence_assessments": []})
    report = run_score(repo, monkeypatch, FAULTS_FABLE, "row-models-fault", rows)
    faults = json.loads((report / "fault_runs.json").read_text())
    assert len(faults) == 120 and {row["model"] for row in faults} == {"claude-fable-5-1"}


# ---------------------------------------------------------------------------
# C5, C6: one slot-level account per model and arm, for the ladder and the faults.
# ---------------------------------------------------------------------------

CATEGORIES = ["VALID", "REFUSAL", "TIMEOUT", "INVALID_TRACE", "MODEL_ERROR",
              "INVALID_OUTPUT_EXHAUSTED", "BLOCKED_BY_CLOSED_CANARY", "PENDING_RETRY",
              "NEVER_ATTEMPTED"]
LADDER_LEDGER = {
    # L1: the canary failed in the harness, so its arm stays closed (owner, 2026-10-10).
    "ladder:L1:primary:::0": ["MODEL_ERROR"],
    # L2: the canary has its schema retry left; nothing else may start yet.
    "ladder:L2:primary:::0": ["INVALID_OUTPUT"],
    # L3: the canary used its schema retry, a model outcome: its arm runs on.
    "ladder:L3:primary:::0": ["INVALID_OUTPUT", "INVALID_OUTPUT"],
    # L0: one of each terminal status after a VALID canary; r2 awaits its service retry.
    "ladder:L0:primary:::0": ["VALID"],
    "ladder:L0:primary:::1": ["TIMEOUT"],
    "ladder:L0:primary:::2": ["BLOCKED_SERVICE"],
    "ladder:L0:primary:::3": ["MODEL_ERROR"],
    "ladder:L0:primary:::4": ["INVALID_OUTPUT", "INVALID_TRACE"],
}


def test_ladder_slot_accounting_names_every_final_status():
    config = load(UNITS)
    rows = rows_for(config, LADDER_LEDGER)
    account = score_program.ladder_slot_accounting(config, rows)
    arms = {(a["model_group"], a["arm"]): a for a in account["arms"]}
    assert len(arms) == 8 and all(a["registered"] == 5 for a in arms.values())
    assert all(list(a["final_statuses"]) == CATEGORIES for a in arms.values())

    def counts(group, arm):
        return {k: v for k, v in arms[(group, arm)]["final_statuses"].items() if v}

    assert counts("primary", "L1") == {"MODEL_ERROR": 1, "BLOCKED_BY_CLOSED_CANARY": 4}
    assert counts("primary", "L2") == {"PENDING_RETRY": 1, "NEVER_ATTEMPTED": 4}
    assert counts("primary", "L3") == {"INVALID_OUTPUT_EXHAUSTED": 1, "NEVER_ATTEMPTED": 4}
    assert counts("primary", "L0") == {"VALID": 1, "TIMEOUT": 1, "PENDING_RETRY": 1,
                                       "MODEL_ERROR": 1, "INVALID_TRACE": 1}
    for arm in ("L0", "L1", "L2", "L3"):
        assert counts("secondary", arm) == {"NEVER_ATTEMPTED": 5}
        assert arms[("secondary", arm)]["model"] == "claude-fable-5-1"
    assert arms[("primary", "L1")]["no_final_record"] == 4
    assert arms[("primary", "L0")]["no_final_record"] == 1
    assert arms[("primary", "L0")]["valid"] == 1
    assert all(a["status"] == "INCOMPLETE" for a in arms.values())
    slots = {s["trial_key"]: s for s in account["slots"]}
    assert len(slots) == 40
    assert slots["ladder:L0:primary:::4"]["attempt_statuses"] == ["INVALID_OUTPUT",
                                                                 "INVALID_TRACE"]
    assert slots["ladder:L0:primary:::4"]["final_status"] == "INVALID_TRACE"
    assert slots["ladder:L1:primary:::3"]["model"] == "claude-opus-5-5"


def test_the_ladder_report_carries_the_slot_account(repo, monkeypatch):
    config = load(UNITS)
    rows = rows_for(config, {"ladder:L1:primary:::0": ["REFUSAL"]})
    summary = summary_of(run_score(repo, monkeypatch, UNITS, "ladder-slots", rows))
    account = summary["ladder_slot_accounting"]
    assert account == score_program.ladder_slot_accounting(config, rows)
    l1 = next(a for a in account["arms"] if (a["model_group"], a["arm"]) == ("primary", "L1"))
    assert l1["final_statuses"]["REFUSAL"] == 1
    # A refused canary opens its arm (owner decision 2026-10-10): the rest can still run.
    assert l1["final_statuses"]["NEVER_ATTEMPTED"] == 4
    assert l1["final_statuses"]["BLOCKED_BY_CLOSED_CANARY"] == 0


def test_a_complete_arm_is_measured():
    config = load(UNITS)
    account = score_program.ladder_slot_accounting(config, rows_for(config, default="VALID"))
    assert {a["status"] for a in account["arms"]} == {"MEASURED"}
    assert {a["no_final_record"] for a in account["arms"]} == {0}


@pytest.mark.parametrize("ledger", [
    {},
    LADDER_LEDGER,
    {"ladder:L1:primary:::0": ["VALID"], "ladder:L1:primary:::1": ["INVALID_OUTPUT"],
     "ladder:L2:secondary:::0": ["BLOCKED_SERVICE", "REFUSAL"]},
])
def test_open_slots_are_exactly_the_launchers_unsettled_slots(ledger):
    """PENDING_RETRY and NEVER_ATTEMPTED are the slots the launcher could still attempt."""
    from run_claude_program import block_unsettled

    config = load(UNITS)
    rows = rows_for(config, ledger)
    statuses = score_program.slot_statuses(config, rows)
    open_slots = {k for k, s in statuses.items() if s in {"PENDING_RETRY", "NEVER_ATTEMPTED"}}
    launcher = {k for group in config["models"] for k in block_unsettled(config, group, rows)}
    assert open_slots == launcher
    assert sorted(score_program.claude_open_slots(config, rows)) == sorted(launcher)


def fault_ledger(config: dict, arm: str, refuse: int = 0, attempted: int | None = None,
                 detected: int = 0) -> tuple[list[dict], list[dict]]:
    """Rows and rubric outcomes for one fault arm.

    The first ``refuse`` altered slots refuse, every other slot is VALID (or only the
    first ``attempted`` slots in plan order are attempted at all), and the first
    ``detected`` scored altered responses are DETECTED, the rest PROPAGATED.
    """
    cases = json.loads((PREREG / "faults_v1.json").read_text())
    by_case = {case["id"]: case for case in cases["cases"]}
    trials = [t for t in trial_plan(config, "all") if t["arm"] == arm]
    if attempted is not None:
        trials = trials[:attempted]
    statuses, outcomes = {}, []
    refused = 0
    for trial in trials:
        case = by_case[trial["case"]]
        altered = case["class"] != "negative_control" and arm not in case.get(
            "unscorable_arms", [])
        if altered and refused < refuse:
            statuses[_trial_key(trial)] = ["REFUSAL"]
            refused += 1
            continue
        statuses[_trial_key(trial)] = ["VALID"]
    rows = rows_for(config, statuses)
    for row in rows:
        if row["status"] != "VALID":
            continue
        case = by_case[row["case"]]
        if arm in case.get("unscorable_arms", []):
            outcome = "UNSCORABLE"
        elif case["class"] == "negative_control":
            outcome = "CLEAN_RETAINED"
        elif detected:
            outcome, detected = "DETECTED", detected - 1
        else:
            outcome = "PROPAGATED"
        outcomes.append({"run_id": row["run_id"], "arm": arm, "case": row["case"],
                         "outcome": outcome})
    return rows, outcomes


def fault_arm(config: dict, rows: list[dict], outcomes: list[dict], arm: str) -> dict:
    cases = json.loads((PREREG / "faults_v1.json").read_text())
    account = score_program.fault_slot_accounting(trial_plan(config, "all"), rows, outcomes,
                                                  cases, config=config)
    return next(a for a in account["arms"] if a["arm"] == arm)


def test_a_complete_fault_arm_is_measured_with_explicit_denominators():
    config = load(FAULTS_OPUS)
    rows, outcomes = fault_ledger(config, "L0", detected=6)
    arm = fault_arm(config, rows, outcomes, "L0")
    assert arm["status"] == "MEASURED"
    assert arm["registered_slots"] == 40 and arm["registered_altered_slots"] == 30
    assert arm["altered_slots"] == 30 and arm["scored_altered"] == 30
    assert arm["no_final_record"] == 0 and arm["refused_altered"] == 0
    assert arm["detected_over_scored"] == pytest.approx(6 / 30)
    assert arm["detected_over_slots"] == pytest.approx(6 / 30)
    assert arm["detected_over_scored_and_refused"] == pytest.approx(6 / 30)


def test_refused_altered_slots_count_as_non_detections_over_all_slots():
    """Every slot has a final record, so the rate over all registered slots is measured."""
    config = load(FAULTS_OPUS)
    rows, outcomes = fault_ledger(config, "L2", refuse=3, detected=7)
    arm = fault_arm(config, rows, outcomes, "L2")
    assert arm["registered_altered_slots"] == 35 and arm["refused_altered"] == 3
    assert arm["scored_altered"] == 32 and arm["no_final_record"] == 0
    assert arm["status"] == "INCOMPLETE"
    assert arm["refusal"] == 3 and arm["final_statuses"]["REFUSAL"] == 3
    assert arm["detected_over_scored"] == pytest.approx(7 / 32)
    assert arm["detected_over_scored_and_refused"] == pytest.approx(7 / 35)
    assert arm["detected_over_slots"] == pytest.approx(7 / 35)


@pytest.mark.parametrize("attempted", [0, 12])
def test_missing_fault_slots_leave_the_rate_over_slots_unmeasured(attempted):
    """A measured zero is never reported for slots that have no final record."""
    config = load(FAULTS_OPUS)
    rows, outcomes = fault_ledger(config, "L3", attempted=attempted)
    arm = fault_arm(config, rows, outcomes, "L3")
    assert arm["status"] == "INCOMPLETE"
    assert arm["no_final_record"] == 40 - attempted
    assert arm["detected_over_slots"] is None
    assert arm["detected"] == 0
    if attempted == 0:
        assert arm["detected_over_scored"] is None
        assert arm["final_statuses"]["NEVER_ATTEMPTED"] == 40
    else:
        assert arm["detected_over_scored"] == 0.0   # measured zero over scored responses


@pytest.mark.parametrize("canary_status, blocked", [("INVALID_TRACE", 39), ("MODEL_ERROR", 39),
                                                    ("TIMEOUT", 0), ("REFUSAL", 0)])
def test_only_a_harness_failure_of_the_fault_canary_closes_its_arm(canary_status, blocked):
    config = load(FAULTS_OPUS)
    from run_program import registered_canary

    trial = next(t for t in trial_plan(config, "all") if t["arm"] == "L2")
    canary = registered_canary(config, trial)
    rows = rows_for(config, {_trial_key(canary): [canary_status]})
    arm = fault_arm(config, rows, [], "L2")
    assert arm["final_statuses"][canary_status] == 1
    assert arm["final_statuses"]["BLOCKED_BY_CLOSED_CANARY"] == blocked
    assert arm["final_statuses"]["NEVER_ATTEMPTED"] == 39 - blocked
    assert arm["no_final_record"] == 39 and arm["detected_over_slots"] is None
    assert arm["altered_missing"] == 34 and arm["answered"] == (
        1 if canary_status == "REFUSAL" else 0)


# ---------------------------------------------------------------------------
# C3: tracked per-reference summaries, fixed-rule inputs and the across-model rule.
# C4: the report is MEASURED only when every required comparison is measured.
# ---------------------------------------------------------------------------

ARMS = ["L0", "L1", "L2", "L3"]
ENDPOINTS = ["primary", "secondary", "quadratic_absolute740", "quadratic_delta590"]
CODEX_METRIC_KEYS = {"admissibility", "arm", "comparison_status", "endpoint", "exclusion", "f1",
                     "factor_set_stability", "historical_jaccard", "model_group", "n",
                     "unscorable_selected_factors"}


def ladder_names(row: dict) -> list[str]:
    """Invented factor choices that make the fixed rules disagree across arms and models.

    Every choice includes Methanol, which no reference places in its indeterminate band,
    so every F1 is scorable; only the full historical set reaches every winner.
    """
    group, arm, replicate = row["model_group"], row["arm"], row["replicate"]
    if group == "primary":
        return {
            "L0": ["Total_Phosphate", "Methanol", "NaCl"] if replicate % 2 == 0
            else ["Methanol", "glucose"],
            "L1": HISTORICAL,
            "L2": ["Total_Phosphate", "(NH4)2SO4", "Succinate", "Methanol", "CaCl2"],
            "L3": HISTORICAL if replicate < 3 else ["Total_Phosphate", "(NH4)2SO4", "Methanol"],
        }[arm]
    return {
        "L0": HISTORICAL,
        "L1": ["Methanol", "NaCl"],
        "L2": HISTORICAL,
        "L3": ["Total_Phosphate", "(NH4)2SO4", "Methanol", "citrate"],
    }[arm]


def scored_ladder(repo, monkeypatch, output: str, statuses: dict | None = None,
                  names=ladder_names) -> tuple[Path, dict]:
    config = load(UNITS)
    rows = with_proposals(repo, rows_for(config, statuses, default="VALID"),
                          lambda row: proposal(names(row)))
    report = run_score(repo, monkeypatch, UNITS, output, rows)
    return report, summary_of(report)


@pytest.fixture(scope="module")
def complete(repo, tmp_path_factory) -> tuple[Path, dict]:
    with pytest.MonkeyPatch.context() as monkeypatch:
        return scored_ladder(repo, monkeypatch, "complete")


def test_metric_summaries_mirror_the_codex_account(complete):
    report, summary = complete
    ladder = json.loads((report / "ladder_runs.json").read_text())
    assert "quantile at 0.25" in summary["metric_summaries_rule"]
    rows = summary["metric_summaries"]
    # The units-v1.1 account's order: endpoints sorted within each group and arm.
    assert [(r["model_group"], r["arm"], r["endpoint"]) for r in rows] == [
        (group, arm, endpoint) for group in ("primary", "secondary") for arm in ARMS
        for endpoint in sorted(ENDPOINTS)]
    from microgrowagents.analysis.agentic_evaluation import pairwise_stability, quantile
    import statistics

    for row in rows:
        assert CODEX_METRIC_KEYS <= set(row)
        runs = [r for r in ladder if (r["model_group"], r["arm"]) == (row["model_group"],
                                                                      row["arm"])]
        assert row["n"] == 5 and row["registered_runs"] == 5 and row["missing_runs"] == 0
        assert row["model"] == summary["models"][row["model_group"]]
        claim = summary["claims"][row["model_group"]][row["endpoint"]]
        assert row["comparison_status"] == claim["status"] == "MEASURED"
        assert row["factor_set_stability"] == claim["stability"][row["arm"]]
        assert row["factor_set_stability"] == pairwise_stability([r["factors"] for r in runs])
        for metric in ("f1", "exclusion", "admissibility", "historical_jaccard"):
            values = [r["empirical"][row["endpoint"]]["f1"] if metric == "f1" else r[metric]
                      for r in runs]
            assert row[metric] == {"n": 5, "missing": 0,
                                   "median": statistics.median(values),
                                   "lower_quartile": quantile(values, 0.25)}


def test_fixed_rule_inputs_reproduce_every_claim_decision(complete):
    report, summary = complete
    d1 = json.loads((report / "deterministic.json").read_text())["D1"]["score"]
    seen = set()
    for group, endpoints in summary["claims"].items():
        for endpoint, claim in endpoints.items():
            inputs = summary["fixed_rule_comparisons"][group][endpoint]
            assert inputs["model"] == summary["models"][group]
            assert inputs["D1"] == {"f1": d1["empirical"][endpoint]["f1"],
                                    "exclusion": d1["exclusion"],
                                    "admissibility": d1["admissibility"],
                                    "historical_jaccard": d1["historical_jaccard"]}
            pairwise = inputs["pairwise"]
            assert {k: v["greater"] for k, v in pairwise.items()} == claim["greater"]
            for comparison in pairwise.values():
                metrics = comparison["metrics"].values()
                assert all(m["scorable"] for m in metrics)
                assert all(m["median_not_lower"] == (m["first_median"] >= m["second_median"])
                           for m in metrics)
                assert all(m["lower_quartile_exceeds"]
                           == (m["first_lower_quartile"] > m["second_median"]) for m in metrics)
                assert comparison["greater"] == (
                    all(m["median_not_lower"] for m in metrics)
                    and any(m["lower_quartile_exceeds"] for m in metrics))
            rules = inputs["rules"]
            for name in ("C2", "C3", "priors_non_dominance", "D1_L3_non_dominance",
                         "program_C2", "deterministic_core"):
                assert rules[name]["value"] == claim[name], (group, endpoint, name)
            c2 = rules["C2"]["inputs"]
            assert claim["C2"] == ((c2["L1>D1"] and c2["stable_L1"])
                                   or (c2["L2>D1"] and c2["stable_L2"]))
            core = rules["deterministic_core"]["inputs"]
            assert core["threshold"] == pytest.approx(core["L3_median_historical_jaccard"] - 1 / 6)
            assert claim["deterministic_core"] == (core["D1_historical_jaccard"]
                                                   >= core["threshold"])
            seen.update((name, rules[name]["value"]) for name in rules)
    # The invented choices exercise both outcomes of the rules that decide support.
    assert {("C2", True), ("C2", False), ("D1_L3_non_dominance", False)} <= seen


def test_across_models_needs_the_rule_in_both_groups(complete):
    _, summary = complete
    across = summary["across_models"]
    assert across["rule"] == load(UNITS)["comparisons"]["across_models"]
    assert set(across["endpoints"]) == set(ENDPOINTS)
    for endpoint, rules in across["endpoints"].items():
        assert set(rules) == {"C2", "C3", "C2_raw"}
        assert rules["C2"]["from"] == "program_C2" and rules["C2_raw"]["from"] == "C2"
        for name, decision in rules.items():
            values = {g: summary["claims"][g][endpoint][decision["from"]]
                      for g in ("primary", "secondary")}
            assert decision["by_group"] == values
            both, neither = (("HOLDS_IN_BOTH", "FAILS_IN_BOTH") if name == "C2_raw"
                             else ("SUPPORTED", "NOT_SUPPORTED"))
            expected = (both if all(values.values())
                        else neither if not any(values.values()) else "DISCORDANT")
            assert decision["status"] == expected


@pytest.mark.parametrize("claims, status", [
    ({"primary": {"MEASURED": True}, "secondary": {"MEASURED": True}}, "SUPPORTED"),
    ({"primary": {"MEASURED": False}, "secondary": {"MEASURED": False}}, "NOT_SUPPORTED"),
    ({"primary": {"MEASURED": True}, "secondary": {"MEASURED": False}}, "DISCORDANT"),
    ({"primary": {"MEASURED": True}, "secondary": {"UNSCORABLE": None}}, "INCONCLUSIVE"),
    ({"primary": {"INCOMPLETE": None}, "secondary": {"MEASURED": True}}, "INCONCLUSIVE"),
])
def test_across_models_decision(claims, status):
    built = {group: {"primary": {"status": next(iter(value)),
                                 **({"C2": value["MEASURED"], "C3": value["MEASURED"],
                                     "program_C2": value["MEASURED"]}
                                    if "MEASURED" in value else {})}}
             for group, value in claims.items()}
    decision = score_program.across_models(load(UNITS), built)["endpoints"]["primary"]
    raw = {"SUPPORTED": "HOLDS_IN_BOTH", "NOT_SUPPORTED": "FAILS_IN_BOTH"}.get(status, status)
    assert {name: d["status"] for name, d in decision.items()} == {
        "C2": status, "C3": status, "C2_raw": raw}


def test_a_complete_measured_cohort_is_measured(complete):
    _, summary = complete
    assert summary["status"] == "MEASURED"
    assert summary["all_required_comparisons_measured"] is True
    assert summary["unresolved_required_comparisons"] == []
    assert summary["terminal_measurement_disposition"] == "MEASURED_FIXED_RULE_DECISIONS"


def test_an_unscorable_comparison_keeps_the_cohort_unresolved(repo, monkeypatch):
    """Selecting only a factor in the Sobol-740 indeterminate band leaves its F1 unscorable."""
    def names(row):
        if (row["model_group"], row["arm"]) == ("secondary", "L2"):
            return ["CoCl2"]
        return ladder_names(row)

    _, summary = scored_ladder(repo, monkeypatch, "unscorable", names=names)
    assert summary["trial_inventory"]["status"] == "MEASURED"
    assert summary["claims"]["secondary"]["primary"]["status"] == "UNSCORABLE"
    assert summary["status"] == "UNRESOLVED"
    assert summary["all_required_comparisons_measured"] is False
    assert summary["unresolved_required_comparisons"] == [
        {"model_group": "secondary", "model": "claude-fable-5-1", "endpoint": "primary",
         "status": "UNSCORABLE"}]
    assert summary["terminal_measurement_disposition"] == "INCONCLUSIVE_REQUIRED_COMPARISONS"
    row = next(r for r in summary["metric_summaries"]
               if (r["model_group"], r["arm"], r["endpoint"]) == ("secondary", "L2", "primary"))
    assert row["f1"] == {"n": 5, "missing": 5, "median": None, "lower_quartile": None}
    rules = summary["fixed_rule_comparisons"]["secondary"]["primary"]["rules"]
    assert {rule["value"] for rule in rules.values()} == {None}
    assert summary["across_models"]["endpoints"]["primary"]["C2"]["status"] == "INCONCLUSIVE"


def test_a_refused_canary_leaves_its_arm_open(repo, monkeypatch):
    """A canary that refused opens its arm (owner decision 2026-10-10): sampling goes on."""
    blocked = {f"ladder:L1:secondary:::{replicate}": [] for replicate in range(1, 5)}
    _, summary = scored_ladder(repo, monkeypatch, "refused-canary-open",
                               {"ladder:L1:secondary:::0": ["REFUSAL"], **blocked})
    assert summary["status"] == "INCOMPLETE" and summary["open_slots"] == 4


def test_a_closed_canary_leaves_its_group_unresolved(repo, monkeypatch):
    """Sampling has ended (a harness failure of the canary closes its arm), but the arm
    lacks runs."""
    blocked = {f"ladder:L1:secondary:::{replicate}": [] for replicate in range(1, 5)}
    _, summary = scored_ladder(repo, monkeypatch, "closed-canary",
                               {"ladder:L1:secondary:::0": ["MODEL_ERROR"], **blocked})
    assert summary["status"] == "UNRESOLVED"
    assert summary["trial_inventory"]["status"] == "INCOMPLETE"
    assert summary["unresolved_required_comparisons"] == [
        {"model_group": "secondary", "model": "claude-fable-5-1", "endpoint": endpoint,
         "status": "INCOMPLETE"} for endpoint in ENDPOINTS]
    row = next(r for r in summary["metric_summaries"]
               if (r["model_group"], r["arm"], r["endpoint"]) == ("secondary", "L1", "primary"))
    assert (row["n"], row["missing_runs"]) == (0, 5)
    assert row["factor_set_stability"] is None
    assert row["f1"] == {"n": 0, "missing": 0, "median": None, "lower_quartile": None}
    l2 = next(r for r in summary["metric_summaries"]
              if (r["model_group"], r["arm"], r["endpoint"]) == ("secondary", "L2", "primary"))
    assert l2["f1"]["median"] is not None   # a complete arm keeps its descriptives
    inputs = summary["fixed_rule_comparisons"]["secondary"]["primary"]
    assert inputs["status"] == "INCOMPLETE"
    assert inputs["pairwise"] is None and inputs["rules"] is None


@pytest.mark.parametrize("statuses", [
    {key: [] for key in ("ladder:L1:primary:::0",)},          # one slot never attempted
    {"ladder:L2:secondary:::3": ["INVALID_OUTPUT"]},           # one retry still pending
])
def test_open_sampling_is_incomplete(repo, monkeypatch, statuses):
    _, summary = scored_ladder(repo, monkeypatch, "open-" + str(len(statuses)) +
                               next(iter(statuses)).replace(":", "_"), statuses)
    assert summary["status"] == "INCOMPLETE"
    assert summary["terminal_measurement_disposition"] is None
    assert summary["all_required_comparisons_measured"] is False


@pytest.mark.parametrize("refuse, attempted, status", [
    (0, None, "MEASURED"),
    (1, None, "UNRESOLVED"),
    (0, 30, "INCOMPLETE"),
])
def test_fault_cohort_completeness(repo, monkeypatch, refuse, attempted, status):
    config = load(FAULTS_OPUS)
    statuses = {}
    for arm in ("L0", "L2", "L3"):
        rows, _ = fault_ledger(config, arm, refuse=refuse if arm == "L2" else 0,
                               attempted=attempted if arm == "L3" else None)
        statuses.update({row["trial_key"]: [row["status"]] for row in rows})
    rows = with_proposals(repo, rows_for(config, statuses),
                          lambda row: {"evidence_assessments": []})
    summary = summary_of(run_score(repo, monkeypatch, FAULTS_OPUS,
                                   f"fault-complete-{refuse}-{attempted}", rows))
    assert summary["status"] == status
    unresolved = summary["unresolved_required_comparisons"]
    if status == "MEASURED":
        assert unresolved == [] and summary["all_required_comparisons_measured"] is True
        assert summary["terminal_measurement_disposition"] == "MEASURED_FIXED_RULE_DECISIONS"
    else:
        arm = "L2" if refuse else "L3"
        assert unresolved == [{"model_group": "primary", "model": "claude-opus-5-5",
                               "arm": arm, "status": "INCOMPLETE"}]
        assert summary["terminal_measurement_disposition"] == (
            "INCONCLUSIVE_REQUIRED_COMPARISONS" if status == "UNRESOLVED" else None)


# ---------------------------------------------------------------------------
# C4, C11: registration keeps an unresolved account unresolved and pins the
# activation receipts.
# ---------------------------------------------------------------------------

def receipt_for(config: dict, order: int, root: Path | None = None, **change) -> dict:
    """An activation receipt as ``run_claude_program --record-activation`` writes it.

    A later block of the same cohort (block 3) accounts for the earlier block's attempts
    in ``prior_sessions``, read from the register under ``root``.
    """
    import run_claude_program

    policy = json.loads((PREREG / "claude_runtime_policy_v1.json").read_text())
    block = next(b for b in config["execution_sequence"]["blocks"] if b["order"] == order)
    receipt = {
        "schema_version": 1, "cohort": block["cohort"], "block_order": order,
        "model_group": block["model_group"], "model": block["model"], "tag_commit": COMMIT,
        "claude_config_dir": str(run_claude_program.registered_config_dir(policy,
                                                                          block["model"])),
        "model_calls": 0, "inventory_verified": True, "session_tree_empty": True,
        "binary": {"path": str(Path(policy["binary"]["pinned_copy"]).expanduser()),
                   "sha256": policy["binary"]["sha256"],
                   "version_output": policy["binary"]["version_output"]},
        "auth_status_redacted": {"loggedIn": True, "authMethod": "claude.ai",
                                 "apiProvider": "firstParty", "subscriptionType": "max"},
        "auth_status_redacted_keys": ["email", "orgId", "orgName"],
        "recorded_at": "2026-10-10T00:00:00+00:00",
    }
    earlier = [b for b in config["execution_sequence"]["blocks"]
               if b["cohort"] == block["cohort"] and b["order"] < order]
    if earlier:
        if root is None:
            raise ValueError("a later block's receipt needs the root holding the register")
        register = root / RESULTS / "run_register.jsonl"
        groups = {b["model_group"] for b in earlier}
        lines = [json.loads(line) for line in register.read_text().splitlines()]
        records = next((i for i, row in enumerate(lines) if row["model_group"] not in groups),
                       len(lines))
        receipt.update(session_tree_empty=records == 0, prior_sessions={
            "after_blocks": [b["order"] for b in earlier], "register_records": records,
            "register_sha256": run_claude_program.register_prefix_sha256(register, records),
            "session_dirs": records, "all_accounted": True})
    previous = next((b for b in config["execution_sequence"]["blocks"]
                     if b["order"] == order - 1), None)
    if previous is not None and previous["model"] != block["model"]:
        receipt["account_switch"] = {
            "after_block": order - 1, "recorded_at": "2026-10-10T00:00:00+00:00",
            "unchanged": list(config["execution_sequence"]["account_switch"]["unchanged"])}
    return {**receipt, **change}


def deposit_receipts(root: Path, receipts: dict[int, dict]) -> None:
    folder = root / RESULTS / "activation"
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    for order, receipt in receipts.items():
        (folder / f"block-{order}.json").write_text(json.dumps(receipt, indent=2) + "\n")


def register(root: Path, monkeypatch, name: str, report: Path, rows: list[dict],
             tag: str) -> tuple[Path, Path]:
    import run_claude_program
    import run_codex_program
    import run_program
    from microgrowagents.provenance.builder import assembly, runtime

    monkeypatch.setattr(register_program, "ROOT", root)
    for module in (assembly, runtime):
        monkeypatch.setattr(module, "REPO_ROOT", root)
    monkeypatch.setattr(run_claude_program, "validated_runs", lambda *a: rows)
    monkeypatch.setattr(run_program, "check_frozen_protocol", lambda *a: COMMIT)
    monkeypatch.setattr(run_codex_program, "require_config_member", lambda *a: None)
    monkeypatch.setattr(run_codex_program, "require_accounted_sessions", lambda *a: None)
    manifest = root / "registrations" / tag / "manifest.yaml"
    registration = root / "registrations" / tag / "runs.json"
    monkeypatch.setattr(sys, "argv", [
        "register_program", "--config", str(root / "configs" / name), "--report", str(report),
        "--manifest", str(manifest), "--registration", str(registration)])
    assert register_program.main() == 0
    return manifest, registration


def scored_faults(repo, monkeypatch, output: str, refuse: int = 0,
                  attempted: int | None = None) -> tuple[Path, list[dict]]:
    config = load(FAULTS_OPUS)
    statuses = {}
    for arm in ("L0", "L2", "L3"):
        rows, _ = fault_ledger(config, arm, refuse=refuse if arm == "L2" else 0,
                               attempted=attempted if arm == "L3" else None)
        statuses.update({row["trial_key"]: [row["status"]] for row in rows})
    rows = with_proposals(repo, rows_for(config, statuses),
                          lambda row: {"evidence_assessments": []})
    return run_score(repo, monkeypatch, FAULTS_OPUS, output, rows), rows


def test_a_measured_fault_account_registers_with_its_activation_receipt(repo, monkeypatch):
    import yaml as _yaml

    config = load(FAULTS_OPUS)
    report, rows = scored_faults(repo, monkeypatch, "register-measured")
    deposit_receipts(repo, {2: receipt_for(config, 2)})
    manifest, registration = register(repo, monkeypatch, FAULTS_OPUS, report, rows, "measured")
    saved = json.loads(registration.read_text())
    assert saved["status"] == "MEASURED" and saved["models"] == config["models"]
    assert saved["all_required_comparisons_measured"] is True
    assert saved["unresolved_required_comparisons"] == []
    assert saved["terminal_measurement_disposition"] == "MEASURED_FIXED_RULE_DECISIONS"
    path = RESULTS + "/activation/block-2.json"
    from microgrowagents.analysis.agentic_evidence import digest

    assert saved["activation_receipts"] == [
        {"block_order": 2, "path": path, "sha256": digest(repo / path)}]
    entities = {row["path"]: row for row in _yaml.safe_load(manifest.read_text())["entities"]
                if row.get("path")}
    assert entities[path]["frozen"] is True and entities[path]["sha256"] == digest(repo / path)
    activities = _yaml.safe_load(manifest.read_text())["activities"]
    trials = next(a for a in activities if a["activity_id"].endswith("_fault_trials"))
    assert entities[path]["entity_id"] in trials["used"]


def test_an_unresolved_fault_account_registers_as_unresolved(repo, monkeypatch):
    config = load(FAULTS_OPUS)
    report, rows = scored_faults(repo, monkeypatch, "register-unresolved", refuse=1)
    deposit_receipts(repo, {2: receipt_for(config, 2)})
    _, registration = register(repo, monkeypatch, FAULTS_OPUS, report, rows, "unresolved")
    saved = json.loads(registration.read_text())
    assert saved["status"] == "UNRESOLVED"
    assert saved["all_required_comparisons_measured"] is False
    assert saved["unresolved_required_comparisons"] == [
        {"model_group": "primary", "model": "claude-opus-5-5", "arm": "L2",
         "status": "INCOMPLETE"}]
    assert saved["terminal_measurement_disposition"] == "INCONCLUSIVE_REQUIRED_COMPARISONS"


def test_an_open_account_is_never_registered(repo, monkeypatch):
    config = load(FAULTS_OPUS)
    report, rows = scored_faults(repo, monkeypatch, "register-open", attempted=30)
    deposit_receipts(repo, {2: receipt_for(config, 2)})
    with pytest.raises(ValueError, match="incomplete"):
        register(repo, monkeypatch, FAULTS_OPUS, report, rows, "open")


def test_registration_recomputes_open_sampling_from_the_register(repo, monkeypatch):
    """A MEASURED report cannot be registered over re-audited runs with an open slot."""
    config = load(FAULTS_OPUS)
    report, rows = scored_faults(repo, monkeypatch, "register-recompute")
    deposit_receipts(repo, {2: receipt_for(config, 2)})
    with pytest.raises(ValueError, match="still open"):
        register(repo, monkeypatch, FAULTS_OPUS, report, rows[:-1], "recompute")


@pytest.mark.parametrize("change, field", [
    ({"model_calls": 1}, "model_calls"),
    ({"model_calls": False}, "model_calls"),
    ({"tag_commit": "d" * 40}, "tag_commit"),
    ({"inventory_verified": 1}, "inventory_verified"),
    ({"cohort": "agentic-prereg-claude-faults-fable-v1"}, "cohort"),
    ({"model": "claude-fable-5-1"}, "model"),
    ({"binary": {"path": "/elsewhere/claude", "sha256": "0" * 64,
                 "version_output": "2.1.296 (Claude Code)"}}, "binary"),
])
def test_a_receipt_that_differs_from_registration_is_refused(repo, monkeypatch, change, field):
    config = load(FAULTS_OPUS)
    report, rows = scored_faults(repo, monkeypatch, "register-receipt-" + field +
                                 str(len(json.dumps(change))))
    deposit_receipts(repo, {2: receipt_for(config, 2, **change)})
    with pytest.raises(ValueError, match=f"block 2 .*{field}"):
        register(repo, monkeypatch, FAULTS_OPUS, report, rows, "receipt-" + field)


def test_a_missing_receipt_is_refused(repo, monkeypatch):
    report, rows = scored_faults(repo, monkeypatch, "register-no-receipt")
    deposit_receipts(repo, {})
    with pytest.raises(ValueError, match="activation receipt missing for sequence block 2"):
        register(repo, monkeypatch, FAULTS_OPUS, report, rows, "no-receipt")


def sequenced(rows: list[dict]) -> list[dict]:
    """The register order the launcher writes: every primary block row first."""
    return sorted(rows, key=lambda row: row["model_group"] != "primary")


def test_the_ladder_registers_both_blocks_and_the_account_switch(repo, monkeypatch):
    config = load(UNITS)
    rows = sequenced(with_proposals(repo, rows_for(config, default="VALID"),
                                    lambda row: proposal(ladder_names(row))))
    report = run_score(repo, monkeypatch, UNITS, "register-ladder", rows)
    switchless = receipt_for(config, 3, repo)
    del switchless["account_switch"]
    deposit_receipts(repo, {1: receipt_for(config, 1), 3: switchless})
    with pytest.raises(ValueError, match="block 3 .*account switch"):
        register(repo, monkeypatch, UNITS, report, rows, "ladder-no-switch")
    deposit_receipts(repo, {1: receipt_for(config, 1), 3: receipt_for(config, 3, repo)})
    _, registration = register(repo, monkeypatch, UNITS, report, rows, "ladder")
    saved = json.loads(registration.read_text())
    assert [r["block_order"] for r in saved["activation_receipts"]] == [1, 3]
    assert saved["status"] == "MEASURED"


# ---------------------------------------------------------------------------
# C12: a Claude report is written only under <results>/reports/, never nested.
# ---------------------------------------------------------------------------

def _score_to(root: Path, monkeypatch, output: Path) -> None:
    config = load(FAULTS_OPUS)
    path = root / "configs" / "destination.yaml"
    path.parent.mkdir(exist_ok=True)
    path.write_text(yaml.safe_dump(config, sort_keys=False))
    monkeypatch.setattr(score_program, "ROOT", root)
    monkeypatch.setattr(sys, "argv", ["score_program", "--config", str(path),
                                      "--output", str(output)])
    score_program.main()


@pytest.mark.parametrize("where", [
    "outputs/elsewhere/report",                    # outside the cohort's results
    RESULTS + "/report",                           # inside results, but not under reports/
    RESULTS + "/reports",                          # the reports directory itself
    "outputs/agentic_program_codex_v2_2_1/reports/claude",   # another cohort's tree
])
def test_a_claude_report_outside_its_reports_directory_is_refused(repo, monkeypatch, where):
    target = repo / where
    with pytest.raises(ValueError, match="reports"):
        _score_to(repo, monkeypatch, target)
    assert not (target / "summary.json").exists()


def test_a_claude_report_nested_in_a_sealed_snapshot_is_refused(repo, monkeypatch):
    sealed = repo / RESULTS / "reports" / "sealed"
    sealed.mkdir(parents=True, exist_ok=True)
    (sealed / "MANIFEST.json").write_text("{}\n")
    target = sealed / "nested"
    with pytest.raises(ValueError, match="sealed"):
        _score_to(repo, monkeypatch, target)
    assert not target.exists()


# ---------------------------------------------------------------------------
# Second review round (#1351, #1352).
# ---------------------------------------------------------------------------

def test_the_ladder_table_has_medians_only_for_five_measured_runs(repo, monkeypatch):
    config = load(UNITS)
    rows = with_proposals(repo, rows_for(config, {"ladder:L2:primary:::3": ["REFUSAL"]},
                                         default="VALID"),
                          lambda row: proposal(ladder_names(row)))
    report = run_score(repo, monkeypatch, UNITS, "table-five-runs", rows)
    import csv as _csv

    with (report / "ladder_table.tsv").open() as stream:
        table = {(r["model_group"], r["arm"]): r for r in _csv.DictReader(stream, delimiter="\t")}
    assert table[("primary", "L2")]["n"] == "4"
    assert all(table[("primary", "L2")][m] == "" for m in
               ("historical_jaccard", "f1", "exclusion", "admissibility"))
    assert table[("primary", "L1")]["f1"] != ""


@pytest.mark.parametrize("raw, program, c2, c2_raw", [
    (True, False, "NOT_SUPPORTED", "HOLDS_IN_BOTH"),
    (True, True, "SUPPORTED", "HOLDS_IN_BOTH"),
    (False, False, "NOT_SUPPORTED", "FAILS_IN_BOTH"),
])
def test_c2_support_across_models_means_program_c2(raw, program, c2, c2_raw):
    built = {group: {"primary": {"status": "MEASURED", "C2": raw, "C3": False,
                                 "program_C2": program}}
             for group in ("primary", "secondary")}
    decision = score_program.across_models(load(UNITS), built)
    rows = decision["endpoints"]["primary"]
    assert rows["C2"]["status"] == c2 and rows["C2_raw"]["status"] == c2_raw
    assert "program_C2" in decision["scope"]


def test_metric_summaries_follow_the_codex_endpoint_order(complete):
    _, summary = complete
    endpoints = []
    for row in summary["metric_summaries"]:
        if row["endpoint"] not in endpoints:
            endpoints.append(row["endpoint"])
    assert endpoints == sorted(endpoints)


@pytest.mark.parametrize("where", ["symlinked-reports", "dot-dot"])
def test_a_report_path_through_a_symlink_or_dot_dot_is_refused(repo, monkeypatch, tmp_path,
                                                               where):
    config = load(FAULTS_OPUS)
    results = repo / RESULTS
    results.mkdir(parents=True, exist_ok=True)
    if where == "symlinked-reports":
        monkeypatch.setattr(score_program, "ROOT", repo)
        real = tmp_path / "elsewhere"
        real.mkdir()
        reports = results / "reports"
        if reports.exists() or reports.is_symlink():
            shutil.move(str(reports), str(tmp_path / "saved-reports"))
        reports.symlink_to(real)
        try:
            with pytest.raises(ValueError, match="through a symlink"):
                score_program.require_report_destination(config, reports / "x")
        finally:
            reports.unlink()
            if (tmp_path / "saved-reports").exists():
                shutil.move(str(tmp_path / "saved-reports"), str(reports))
    else:
        monkeypatch.setattr(score_program, "ROOT", repo)
        with pytest.raises(ValueError, match="reports"):
            score_program.require_report_destination(
                config, repo / RESULTS / "reports" / "a" / ".." / "new")


@pytest.mark.parametrize("change, message", [
    ({"auth_status_redacted": {"loggedIn": True, "authMethod": "api_key",
                               "apiProvider": "firstParty"}}, "auth status"),
    ({"auth_status_redacted_keys": ["apiKeySource"]}, "auth status"),
    ({"claude_config_dir": "/invented/other"}, "claude_config_dir"),
    ({"recorded_at": None}, "recorded_at"),
    ({"recorded_at": "2026-10-12T00:00:00+00:00"}, "after the block's first attempt"),
])
def test_registration_checks_every_receipt_field_the_launcher_checks(repo, monkeypatch, change,
                                                                     message):
    config = load(FAULTS_OPUS)
    report, rows = scored_faults(repo, monkeypatch, "register-full-" + str(abs(hash(
        json.dumps(change, sort_keys=True))) % 10**8))
    deposit_receipts(repo, {2: receipt_for(config, 2, **change)})
    with pytest.raises(ValueError, match=message):
        register(repo, monkeypatch, FAULTS_OPUS, report, rows, "full-" + message[:8])


def test_registration_refuses_another_unchanged_list_and_a_missing_session_tree(repo,
                                                                                monkeypatch):
    config = load(UNITS)
    rows = sequenced(with_proposals(repo, rows_for(config, default="VALID"),
                                    lambda row: proposal(ladder_names(row))))
    report = run_score(repo, monkeypatch, UNITS, "register-ladder-strict", rows)
    bad_switch = receipt_for(config, 3, repo)
    bad_switch["account_switch"] = {**bad_switch["account_switch"], "unchanged": []}
    deposit_receipts(repo, {1: receipt_for(config, 1), 3: bad_switch})
    with pytest.raises(ValueError, match="account switch"):
        register(repo, monkeypatch, UNITS, report, rows, "ladder-unchanged")
    no_tree = receipt_for(config, 3, repo)
    del no_tree["prior_sessions"]
    deposit_receipts(repo, {1: receipt_for(config, 1), 3: no_tree})
    with pytest.raises(ValueError, match="session tree"):
        register(repo, monkeypatch, UNITS, report, rows, "ladder-no-tree")
