"""Score deposited runs without invoking a model or filling missing observations."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import statistics
import shutil
import sys
import tempfile
from collections import Counter, defaultdict
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts/ablation"))

from microgrowagents.analysis.agentic_evaluation import dominates, pairwise_stability, quantile
from microgrowagents.analysis.agentic_evidence import digest, verify_bundle
from microgrowagents.analysis.agentic_results import claim_decisions, fault_outcome, score_proposal
from microgrowagents.analysis.det_md_plus import choose_factors
from microgrowagents.provenance.llm_activity import LLMActivitySpec, verify_concordance
from microgrowagents.utils.directory_publication import rename_exclusively


def read_json(path: Path) -> Any:
    return json.loads(path.read_text())


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")


CLAUDE_LAUNCHER = "scripts/prereg/run_claude_program.py"


def is_claude_cohort(config: dict[str, Any]) -> bool:
    """A cohort registered for the Claude Code launcher (not the original v1 harness)."""
    return config["execution"].get("launcher") == CLAUDE_LAUNCHER


def claude_interpretation_limit(config: dict[str, Any], phases: tuple[str, ...]) -> str:
    """The registered reading limits of a Claude cohort's report, worded from its amendment."""
    models = config["models"]
    if phases == ("ladder",):
        primary, secondary = models["primary"], models["secondary"]
        return (
            f"Separately registered Claude Code ladder (primary {primary}, secondary "
            f"{secondary}) on the units-v1.1 treatment: the registered prompts, schema and "
            "evidence are byte-identical to units v1.1 except the runtime name in the L3 "
            "organization prompt and delegate tool text, and the amendment's behavioral "
            "differences (including the StructuredOutput tool and the injected runtime context) "
            "apply. Provider and model change together with the harness, and the Codex "
            "units-v1.1 outcomes were inspected before registration, so this is not a blinded "
            "replication and Codex-vs-Claude tables are descriptive only. Every "
            f"{primary} slot is settled before any {secondary} slot runs, with a registered "
            "account/profile switch and a separate config directory, so model-group differences "
            "are confounded with block order, account and config directory and are descriptive "
            "only; across_models applies within this cohort only. Refusals are terminal and "
            "unscored; missing or unscorable required comparisons are inconclusive and supply no "
            "claim support, and non-dominance is not statistical equivalence. The references are "
            "round-2 results of the 2026-01-29 matrix, not an evaluation of the v10 design. No "
            "pooled comparison, historical causal effect or bench validation is inferred."
        )
    if phases == ("fault",):
        return (
            f"Separately registered fault-response cohort ({models['primary']} only); refusals "
            "are terminal, unscored and counted separately, and missing slots are inconclusive. "
            "Provider and model change together with the harness, and the Codex v2.2.8 fault "
            "outcomes were inspected before registration, so this is not a blinded replication. "
            "Codex-vs-Claude tables and tables comparing the two Claude fault cohorts are "
            "descriptive only: the cohorts run in separate blocks with a registered "
            "account/profile switch and separate config directories between them. No pooled "
            "comparison with other cohorts, general tool-reliability rate or bench validation "
            "is inferred."
        )
    raise ValueError("a Claude cohort registers exactly one of the ladder or fault phases")


def require_report_destination(config: dict[str, Any], output: Path) -> None:
    """A Claude report goes under ``<results>/reports/``, never inside a sealed snapshot."""
    root = ROOT.resolve()
    unresolved = root / config["paths"]["results"] / "reports"
    reports = unresolved.resolve()
    if reports != unresolved:
        raise ValueError(f"the reports directory {unresolved} is reached through a symlink "
                         f"({reports}); a Claude report is written only under the real one")
    if ".." in Path(output).parts:
        raise ValueError(f"a report path under reports/ may not contain '..': {output}")
    target = output.resolve()
    if target == reports or not target.is_relative_to(reports):
        raise ValueError("a Claude report is written only under "
                         f"{reports.relative_to(root)}/, not {target}")
    for parent in target.parents:
        if (parent / "MANIFEST.json").exists():
            raise ValueError(f"a report may not be nested in the sealed snapshot {parent}")
        if parent == root:
            break


def require_unscored_refusals(runs: list[dict[str, Any]]) -> None:
    """A refusal is terminal and never scored; a VALID record may carry no refusal."""
    for run in runs:
        if run.get("refusal_evidence") and run["status"] != "REFUSAL":
            raise ValueError("a record with refusal evidence is not a REFUSAL: " + run["run_id"])
        if run["status"] == "REFUSAL" and run.get("proposal_path"):
            raise ValueError("a refusal carries a scorable proposal: " + run["run_id"])


#: Final status of a registered slot, in report order. VALID and the terminal statuses
#: come from the slot's own records; the last three mean it has no final record.
SLOT_STATUSES = (
    "VALID", "REFUSAL", "TIMEOUT", "INVALID_TRACE", "MODEL_ERROR",
    "INVALID_OUTPUT_EXHAUSTED", "BLOCKED_BY_CLOSED_CANARY", "PENDING_RETRY",
    "NEVER_ATTEMPTED",
)
#: Slots without a final record of their own (``no_final_record``): inconclusive, never a
#: pass or a failure.
NO_FINAL_RECORD_STATUSES = ("BLOCKED_BY_CLOSED_CANARY", "PENDING_RETRY", "NEVER_ATTEMPTED")
SLOT_RULE = (
    "Each registered slot has one final status. VALID and REFUSAL, TIMEOUT, INVALID_TRACE "
    "and MODEL_ERROR are the slot's own final records; INVALID_OUTPUT_EXHAUSTED used its "
    "schema retry. A slot with no final record of its own (no_final_record) is "
    "BLOCKED_BY_CLOSED_CANARY (its arm's canary closed it: INVALID_TRACE, MODEL_ERROR, or a "
    "model outcome whose trace was not audited in full or shows a harness violation), "
    "PENDING_RETRY (a retryable attempt awaits its retry) or NEVER_ATTEMPTED. A canary that "
    "ended as a model outcome (REFUSAL, TIMEOUT, a used schema retry) with no harness violation "
    "in its trace opens its arm (owner decision 2026-10-10, execution_sequence.canary). "
    "Refusals are terminal, unscored and counted per slot; slots with no final record are "
    "inconclusive, not a pass or failure."
)
_RETRYABLE = {"INVALID_OUTPUT", "BLOCKED_SERVICE"}


def _own_final_status(attempts: list[dict[str, Any]], retries: int) -> str | None:
    """A slot's final status from its own attempts; None while it may be attempted again."""
    if any(run["status"] == "VALID" for run in attempts):
        return "VALID"
    terminal = [run["status"] for run in attempts if run["status"] not in _RETRYABLE]
    if terminal:
        return terminal[-1]
    if sum(run["status"] == "INVALID_OUTPUT" for run in attempts) > retries:
        return "INVALID_OUTPUT_EXHAUSTED"
    return None


def slot_statuses(config: dict[str, Any], runs: list[dict[str, Any]]) -> dict[str, str]:
    """Final status of every registered slot of a cohort (``SLOT_STATUSES``).

    The canary rule is the launcher's own (``run_claude_program.gate_of`` and
    ``canary_state``), not a copy: a slot is BLOCKED_BY_CLOSED_CANARY exactly when the
    launcher settles it unrun, and the slots reported as PENDING_RETRY or NEVER_ATTEMPTED
    are exactly ``run_claude_program.block_unsettled``.
    """
    from run_claude_program import canary_state, gate_of
    from run_program import _trial_key, trial_plan

    retries = config["execution"]["maximum_schema_retries"]
    attempts: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for run in runs:
        attempts[run["trial_key"]].append(run)
    statuses = {}
    for trial in trial_plan(config, "all"):
        key = _trial_key(trial)
        final = _own_final_status(attempts[key], retries)
        if final is None:
            gate = gate_of(config, trial)
            final = (
                "BLOCKED_BY_CLOSED_CANARY"
                if gate is not None and canary_state(config, gate, runs) == "CLOSED"
                else "PENDING_RETRY" if attempts[key]
                else "NEVER_ATTEMPTED"
            )
        statuses[key] = final
    return statuses


def claude_open_slots(config: dict[str, Any], runs: list[dict[str, Any]]) -> list[str]:
    """Slots the launcher could still attempt; sampling is open while any remain."""
    from run_claude_program import block_unsettled

    return [key for group in config["models"] for key in block_unsettled(config, group, runs)]


def _status_counts(statuses: list[str]) -> dict[str, int]:
    counts = Counter(statuses)
    return {**{status: counts.get(status, 0) for status in SLOT_STATUSES},
            **{status: n for status, n in counts.items() if status not in SLOT_STATUSES}}


def ladder_slot_accounting(config: dict[str, Any], runs: list[dict[str, Any]]) -> dict[str, Any]:
    """Account for every registered ladder slot per model group and arm (``SLOT_RULE``)."""
    from run_program import _trial_key, trial_plan

    statuses = slot_statuses(config, runs)
    trials = [trial for trial in trial_plan(config, "all") if trial["phase"] == "ladder"]
    slots = [
        {
            "trial_key": _trial_key(trial),
            "model_group": trial["model_group"],
            "model": config["models"][trial["model_group"]],
            "arm": trial["arm"],
            "replicate": trial["replicate"],
            "final_status": statuses[_trial_key(trial)],
            "attempt_statuses": [run["status"] for run in runs
                                 if run["trial_key"] == _trial_key(trial)],
        }
        for trial in trials
    ]
    arms = []
    for group, model in config["models"].items():
        for arm in ("L0", "L1", "L2", "L3"):
            finals = [s["final_status"] for s in slots
                      if s["model_group"] == group and s["arm"] == arm]
            counts = _status_counts(finals)
            arms.append({
                "model_group": group,
                "model": model,
                "arm": arm,
                "registered": len(finals),
                "valid": counts["VALID"],
                "no_final_record": sum(counts[status] for status in NO_FINAL_RECORD_STATUSES),
                "final_statuses": counts,
                "status": "MEASURED" if finals and counts["VALID"] == len(finals)
                else "INCOMPLETE",
            })
    return {"rule": SLOT_RULE, "slots": slots, "arms": arms}


def fault_slot_accounting(
    trials: list[dict[str, Any]],
    runs: list[dict[str, Any]],
    faults: list[dict[str, Any]],
    cases: dict[str, Any],
    *,
    config: dict[str, Any],
) -> dict[str, Any]:
    """Account for every registered fault slot; refusals are counted, never scored.

    Each slot has one final status (``SLOT_RULE``). Rubric outcomes come only from
    scored VALID responses. Per model group and arm, DETECTED is given over scored
    altered inputs, over scored altered inputs plus refused altered slots (refusals as
    non-detections), and over all registered altered slots; the last is None while any
    altered slot is missing, so a measured zero is never reported for unrun slots. An
    arm's registered unscorable cases and the negative control are not altered inputs.
    An arm is MEASURED only when every registered slot is VALID. The cohort ``config``
    supplies the registered retry and canary rules (the launcher's own), and every row
    names its model.
    """
    from run_program import _trial_key

    models: dict[str, str] = config["models"]
    statuses = slot_statuses(config, runs)
    by_case = {case["id"]: case for case in cases["cases"]}
    scored = {row["run_id"]: row["outcome"] for row in faults}
    slots: dict[tuple[str, str, str], dict[str, Any]] = {}
    for trial in trials:
        if trial["phase"] != "fault":
            continue
        attempts = [run for run in runs if run["trial_key"] == _trial_key(trial)]
        valid = [run for run in attempts if run["status"] == "VALID"]
        final = statuses[_trial_key(trial)]
        row = slots.setdefault(
            (trial["model_group"], trial["arm"], trial["case"]),
            {
                "model_group": trial["model_group"],
                "model": models.get(trial["model_group"]),
                "arm": trial["arm"],
                "case": trial["case"],
                "class": by_case[trial["case"]]["class"],
                "required": 0,
                "final_statuses": Counter(),
                "outcomes": Counter(),
            },
        )
        row["required"] += 1
        row["final_statuses"][final] += 1
        for run in valid[:1]:
            if run["run_id"] in scored:
                row["outcomes"][scored[run["run_id"]]] += 1
    arms: dict[tuple[str, str], dict[str, Any]] = {}
    for (group, arm, case_id), row in slots.items():
        case = by_case[case_id]
        total = arms.setdefault(
            (group, arm),
            {"model_group": group, "model": models.get(group), "arm": arm,
             "registered_slots": 0, "altered_slots": 0, "scored_altered": 0, "detected": 0,
             "control_slots": 0, "clean_retained": 0, "final_statuses": Counter(),
             "altered_final_statuses": Counter()},
        )
        total["registered_slots"] += row["required"]
        total["final_statuses"].update(row["final_statuses"])
        if arm in case.get("unscorable_arms", []):
            continue
        if case["class"] == "negative_control":
            total["control_slots"] += row["required"]
            total["clean_retained"] += row["outcomes"].get("CLEAN_RETAINED", 0)
        else:
            total["altered_slots"] += row["required"]
            total["altered_final_statuses"].update(row["final_statuses"])
            total["scored_altered"] += sum(row["outcomes"].values())
            total["detected"] += row["outcomes"].get("DETECTED", 0)
    for total in arms.values():
        counts = _status_counts(list(total.pop("final_statuses").elements()))
        altered = _status_counts(list(total.pop("altered_final_statuses").elements()))
        # One lower-case counter per final status (refusal, timeout, ...), kept for readers
        # of the earlier field names, plus the full table.
        total.update({status.casefold(): n for status, n in counts.items()})
        total["final_statuses"] = counts
        total["altered_final_statuses"] = altered
        total["no_final_record"] = sum(counts[status] for status in NO_FINAL_RECORD_STATUSES)
        total["registered_altered_slots"] = total["altered_slots"]
        total["refused_altered"] = altered["REFUSAL"]
        total["answered"] = total["scored_altered"] + total["refused_altered"]
        total["altered_missing"] = sum(altered[status] for status in NO_FINAL_RECORD_STATUSES)
        total["status"] = ("MEASURED" if counts["VALID"] == total["registered_slots"]
                           else "INCOMPLETE")
        total["detected_over_scored"] = (
            total["detected"] / total["scored_altered"] if total["scored_altered"] else None
        )
        total["detected_over_scored_and_refused"] = (
            total["detected"] / total["answered"] if total["answered"] else None
        )
        total["detected_over_slots"] = (
            total["detected"] / total["altered_slots"]
            if total["altered_slots"] and not total["altered_missing"] else None
        )
    return {
        "rule": SLOT_RULE,
        "denominators": {
            "detected_over_scored": "scored VALID responses to altered inputs",
            "detected_over_scored_and_refused": "scored VALID responses to altered inputs "
            "plus refused altered slots (answered; a refusal counts as not detected); read "
            "it with altered_missing, the altered slots that have no final record",
            "detected_over_slots": "all registered altered slots of the arm "
            "(registered_altered_slots); every non-VALID final record counts as not "
            "detected, and the rate is None while any altered slot is missing",
        },
        "slots": [
            {**row, "final_statuses": dict(row["final_statuses"]),
             "outcomes": dict(row["outcomes"])}
            for row in slots.values()
        ],
        "arms": list(arms.values()),
    }


CLAIM_METRICS = ("f1", "exclusion", "admissibility")
SUMMARY_METRICS = (*CLAIM_METRICS, "historical_jaccard")
LADDER_ARMS = ("L0", "L1", "L2", "L3")
#: Every "greater" comparison behind the fixed rules (``claim_decisions``).
RULE_PAIRS = (("L0", "L1"), ("L1", "L0"), ("L1", "D1"), ("L2", "D1"), ("L3", "L2"),
              ("L3", "D1"), ("D1", "L3"))
#: Support rules across model groups: C2 support is program_C2 (raw C2 never bypasses
#: its attribution guards, as in the units-v1.1 account), C3 is itself.
ACROSS_MODEL_RULES = {"C2": "program_C2", "C3": "C3"}
METRIC_SUMMARIES_RULE = (
    "Per model group, arm and reference: n VALID runs, the number of unscorable values, and "
    "the median and lower quartile (agentic_evaluation.quantile at 0.25, linear "
    "interpolation, the value the fixed 'greater' rule compares). The median and lower "
    "quartile need every registered run measured and are null otherwise; a missing or "
    "unscorable value is never a zero. These are projections of this scored report, not "
    "alternative scores."
)


def summarize_metric(values: list[Any], registered: int) -> dict[str, Any]:
    """n, unscorable count, median and lower quartile, as in the units-v1.1 account.

    The median and lower quartile need every registered observation measured; an
    unscorable value or a missing run leaves both None. The lower quartile is
    ``agentic_evaluation.quantile(values, 0.25)``, the one ``dominates`` compares.
    """
    missing = sum(value is None for value in values)
    complete = len(values) == registered and not missing
    return {
        "n": len(values),
        "missing": missing,
        "median": statistics.median(values) if complete else None,
        "lower_quartile": quantile(values, 0.25) if complete else None,
    }


def _finite(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _pair_inputs(first: list[dict[str, Any]], second: list[dict[str, Any]]) -> dict[str, Any]:
    """The medians and lower quartile behind one ``dominates(first, second)`` decision."""
    metrics: dict[str, Any] = {}
    for metric in CLAIM_METRICS:
        x = [row.get(metric) for row in first]
        y = [row.get(metric) for row in second]
        if not x or not y or not all(_finite(value) for value in x + y):
            metrics[metric] = {"scorable": False}
            continue
        # Every value is finite here; the None filter only narrows the type, as in dominates().
        a = [float(value) for value in x if value is not None]
        b = [float(value) for value in y if value is not None]
        median_a, lower_a, median_b = statistics.median(a), quantile(a, 0.25), statistics.median(b)
        metrics[metric] = {
            "scorable": True,
            "first_median": median_a,
            "first_lower_quartile": lower_a,
            "second_median": median_b,
            "median_not_lower": median_a >= median_b,
            "lower_quartile_exceeds": lower_a > median_b,
        }
    return {"greater": dominates(first, second), "metrics": metrics}


def fixed_rule_inputs(
    model: str,
    arms: dict[str, list[dict[str, Any]]],
    d1_score: dict[str, Any],
    endpoint: str,
    decision: dict[str, Any],
    stability: dict[str, float | None],
    collapse_below: float,
) -> dict[str, Any]:
    """Inputs and outcome of every fixed rule for one model group and reference.

    Rule values are copied from ``decision`` (``claim_decisions``); the inputs are
    recomputed with the same functions so each value can be checked by hand. Nothing
    is computed for an INCOMPLETE group, and an UNSCORABLE group has inputs but no value.
    """
    d1 = {**d1_score, "f1": d1_score["empirical"][endpoint]["f1"]}
    stable = {arm: None if value is None else value >= collapse_below
              for arm, value in stability.items()}
    result: dict[str, Any] = {
        "model": model,
        "status": decision["status"],
        "counts": decision["counts"],
        "D1": {metric: d1[metric] for metric in SUMMARY_METRICS},
        "collapse_below": collapse_below,
        "stability": stability,
        "stable": stable,
        "pairwise": None,
        "rules": None,
    }
    if decision["status"] == "INCOMPLETE":
        return result
    readings = {arm: [{**row, "f1": row["empirical"][endpoint]["f1"]} for row in rows]
                for arm, rows in arms.items()}

    def side(name: str) -> list[dict[str, Any]]:
        return [d1] if name == "D1" else readings[name]

    pairwise = {f"{a}>{b}": _pair_inputs(side(a), side(b)) for a, b in RULE_PAIRS}
    greater = {key: value["greater"] for key, value in pairwise.items()}
    median_l3 = statistics.median(row["historical_jaccard"] for row in arms["L3"])
    result["pairwise"] = pairwise
    result["rules"] = {
        "C2": {"inputs": {"L1>D1": greater["L1>D1"], "stable_L1": stable["L1"],
                          "L2>D1": greater["L2>D1"], "stable_L2": stable["L2"]},
               "value": decision.get("C2")},
        "C3": {"inputs": {"L3>L2": greater["L3>L2"], "stable_L3": stable["L3"]},
               "value": decision.get("C3")},
        "priors_non_dominance": {"inputs": {"L0>L1": greater["L0>L1"],
                                            "L1>L0": greater["L1>L0"]},
                                 "value": decision.get("priors_non_dominance")},
        "D1_L3_non_dominance": {"inputs": {"D1>L3": greater["D1>L3"],
                                           "L3>D1": greater["L3>D1"]},
                                "value": decision.get("D1_L3_non_dominance")},
        "program_C2": {"inputs": {"C2": decision.get("C2"),
                                  "priors_non_dominance": decision.get("priors_non_dominance"),
                                  "D1_L3_non_dominance": decision.get("D1_L3_non_dominance")},
                       "value": decision.get("program_C2")},
        "deterministic_core": {"inputs": {"D1_historical_jaccard": d1["historical_jaccard"],
                                          "L3_median_historical_jaccard": median_l3,
                                          "threshold": median_l3 - 1 / 6},
                               "value": decision.get("deterministic_core")},
    }
    return result


def ladder_measurements(
    config: dict[str, Any],
    ladder: list[dict[str, Any]],
    d1_score: dict[str, Any],
    claims: dict[str, Any],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Per-reference metric summaries and fixed-rule inputs for a Claude ladder.

    ``metric_summaries`` has one row per model group, arm and reference with the fields
    of the units-v1.1 execution account (plus ``model``, ``registered_runs`` and
    ``missing_runs``); factor-set stability needs every registered run of the arm.
    """
    registered = config["sampling"]["runs_per_model_per_ladder_arm"]
    collapse_below = config["comparisons"]["collapse_below"]
    summaries: list[dict[str, Any]] = []
    comparisons: dict[str, Any] = {}
    for group, endpoints in claims.items():
        model = config["models"][group]
        arms = {arm: [row for row in ladder if row["model_group"] == group and row["arm"] == arm]
                for arm in LADDER_ARMS}
        stability = {
            arm: pairwise_stability([row["factors"] for row in rows])
            if len(rows) == registered else None
            for arm, rows in arms.items()
        }
        for arm, rows in arms.items():
            for endpoint, decision in sorted(endpoints.items()):
                row: dict[str, Any] = {
                    "model_group": group,
                    "model": model,
                    "arm": arm,
                    "endpoint": endpoint,
                    "n": len(rows),
                    "registered_runs": registered,
                    "missing_runs": registered - len(rows),
                    "comparison_status": decision["status"],
                    "factor_set_stability": stability[arm],
                }
                for metric in SUMMARY_METRICS:
                    row[metric] = summarize_metric(
                        [run["empirical"][endpoint]["f1"] if metric == "f1" else run[metric]
                         for run in rows],
                        registered,
                    )
                row["unscorable_selected_factors"] = dict(Counter(
                    factor for run in rows for factor in run["empirical"][endpoint]["unscorable"]
                ))
                summaries.append(row)
        comparisons[group] = {
            endpoint: fixed_rule_inputs(model, arms, d1_score, endpoint, decision, stability,
                                        collapse_below)
            for endpoint, decision in sorted(endpoints.items())
        }
    return summaries, comparisons


def across_models(config: dict[str, Any], claims: dict[str, Any]) -> dict[str, Any]:
    """The registered within-cohort rule: support needs the rule in every model group.

    Per reference and rule: SUPPORTED or NOT_SUPPORTED when every group measured the
    same value, DISCORDANT when measured values differ, INCONCLUSIVE when any group's
    comparison is INCOMPLETE or UNSCORABLE.
    """
    def by_group(endpoint: str, name: str) -> dict[str, Any]:
        return {group: decisions[endpoint].get(name)
                if decisions[endpoint]["status"] == "MEASURED" else None
                for group, decisions in claims.items()}

    def status(values: list[Any], labels: tuple[str, str]) -> str:
        if any(value is None for value in values):
            return "INCONCLUSIVE"
        return labels[0] if all(values) else labels[1] if not any(values) else "DISCORDANT"

    endpoints: dict[str, Any] = {}
    for endpoint in sorted(next(iter(claims.values()), {})):
        endpoints[endpoint] = {}
        for name, source in ACROSS_MODEL_RULES.items():
            values = by_group(endpoint, source)
            endpoints[endpoint][name] = {
                "status": status(list(values.values()), ("SUPPORTED", "NOT_SUPPORTED")),
                "by_group": values, "from": source}
        raw = by_group(endpoint, "C2")
        endpoints[endpoint]["C2_raw"] = {
            "status": status(list(raw.values()), ("HOLDS_IN_BOTH", "FAILS_IN_BOTH")),
            "by_group": raw, "from": "C2"}
    return {
        "rule": config["comparisons"]["across_models"],
        "scope": "Within this cohort only. C2 support means program_C2 in every model group: "
        "raw C2 never bypasses the program_C2 attribution guards (as in the units-v1.1 "
        "account), and C2_raw is descriptive only. The model groups run in separate blocks, "
        "at different times, through separate config directories and possibly separate "
        "accounts, so a DISCORDANT rule is descriptive and not attributed to the model alone.",
        "endpoints": endpoints,
    }


def claude_completeness(
    config: dict[str, Any],
    claims: dict[str, Any],
    fault_accounting: dict[str, Any] | None,
    open_slots: list[str],
) -> tuple[str, dict[str, Any]]:
    """Report status and the fields of the registered unresolved rule.

    INCOMPLETE while the launcher could still attempt a slot; otherwise MEASURED when
    every required comparison is measured and UNRESOLVED when any is missing or
    unscorable ("missing or unscorable required measurements keep the program
    unresolved"). A ladder's required comparisons are its group-by-reference claims; a
    fault cohort's are its arms, each MEASURED only when every slot is VALID.
    """
    unresolved = [
        {"model_group": group, "model": config["models"][group], "endpoint": endpoint,
         "status": decision["status"]}
        for group, endpoints in claims.items()
        for endpoint, decision in endpoints.items()
        if decision["status"] != "MEASURED"
    ]
    unresolved += [
        {"model_group": arm["model_group"], "model": arm["model"], "arm": arm["arm"],
         "status": arm["status"]}
        for arm in (fault_accounting or {}).get("arms", [])
        if arm["status"] != "MEASURED"
    ]
    measured = not unresolved and not open_slots
    status = "INCOMPLETE" if open_slots else "MEASURED" if measured else "UNRESOLVED"
    return status, {
        "open_slots": len(open_slots),
        "all_required_comparisons_measured": measured,
        "unresolved_required_comparisons": unresolved,
        "terminal_measurement_disposition": (
            None if open_slots
            else "MEASURED_FIXED_RULE_DECISIONS" if measured
            else "INCONCLUSIVE_REQUIRED_COMPARISONS"
        ),
    }


def checked_path(path: str) -> Path:
    result = ROOT / path
    if not result.resolve().is_relative_to(ROOT.resolve()):
        raise ValueError("run artifact escapes repository root")
    return result


def audit_trial_inventory(
    trials: list[dict[str, Any]], runs: list[dict[str, Any]]
) -> dict[str, Any]:
    """Require exact registered trial identities, including every model and replicate."""
    from run_program import _trial_key

    expected = {_trial_key(trial) for trial in trials}
    seen_runs: set[str] = set()
    valid: set[str] = set()
    for run in runs:
        key = _trial_key(run)
        if key != run["trial_key"]:
            raise ValueError("inconsistent trial key: " + run["trial_key"])
        if key not in expected:
            raise ValueError("unregistered trial: " + key)
        if run["run_id"] in seen_runs:
            raise ValueError("duplicate run identifier")
        seen_runs.add(run["run_id"])
        if run["status"] == "VALID":
            if key in valid:
                raise ValueError("duplicate valid trial in the run register")
            valid.add(key)
    missing = sorted(expected - valid)
    return {
        "status": "INCOMPLETE" if missing else "MEASURED",
        "required": len(expected),
        "valid": len(valid),
        "missing": missing,
    }


def seal_report(
    report: Path, register: Path, root: Path, commit: str | None, register_sha256: str | None
) -> None:
    """Pin the complete report snapshot and the register from which it was scored."""
    inventory = report / "MANIFEST.json"
    if inventory.exists():
        raise FileExistsError("retain the existing report snapshot")
    if (digest(register) if register.exists() else None) != register_sha256:
        raise ValueError("run register changed while scoring; snapshot was not sealed")
    write_json(
        inventory,
        {
            "schema_version": 1,
            "files": [
                {
                    "path": path.relative_to(report).as_posix(),
                    "sha256": digest(path),
                    "size_bytes": path.stat().st_size,
                }
                for path in sorted(report.rglob("*"))
                if path.is_file()
            ],
            "metadata": {
                "prereg_commit": commit,
                "run_register": str(register.relative_to(root)),
                "run_register_sha256": register_sha256,
            },
        },
    )


@contextmanager
def prepared_report(output: Path) -> Iterator[Path]:
    """Publish only a sealed report; preserve failed private stages for diagnosis."""
    output = output.absolute()
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"retain the existing report destination: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    parent = os.open(output.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        candidate = Path(tempfile.mkdtemp(prefix=".score-report-", dir=output.parent))
        initial = candidate.lstat()
        bound_parent = os.fstat(parent)

        def check_identity(path: Path) -> None:
            current_parent = output.parent.lstat()
            if (bound_parent.st_dev, bound_parent.st_ino) != (
                    current_parent.st_dev, current_parent.st_ino):
                raise ValueError("report parent changed during publication")
            current = path.lstat()
            if (path.is_symlink()
                    or (initial.st_dev, initial.st_ino) != (current.st_dev, current.st_ino)):
                raise ValueError("report directory changed during publication")

        yield candidate
        manifest = (candidate / "MANIFEST.json").read_bytes()
        problems = verify_bundle(candidate)
        if problems:
            raise ValueError("invalid prepared report: " + "; ".join(problems))
        check_identity(candidate)
        rename_exclusively(parent, candidate.name, output.name)
        check_identity(output)
        problems = verify_bundle(output)
        if problems:
            raise ValueError("invalid published report: " + "; ".join(problems))
        if (output / "MANIFEST.json").read_bytes() != manifest:
            raise ValueError("sealed report manifest changed during publication")
        check_identity(output)
    finally:
        os.close(parent)


def deterministic_fault_controls(bundle: Path, cases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Exercise the D1 integrity gate only for faults it actually receives."""
    outcomes = []
    for case in cases:
        row = {"arm": "D1", "case": case["id"], "n": 1}
        if not case.get("mutation"):
            outcomes.append(
                {
                    **row,
                    "n": 0,
                    "outcome": "NOT_EXPOSED",
                    "reason": "D1 does not consume injected textual observations",
                }
            )
            continue
        with tempfile.TemporaryDirectory(prefix="mga-d1-fault-") as temporary:
            copy = Path(temporary) / "evidence"
            shutil.copytree(bundle, copy)
            mutation = case["mutation"]
            target = copy / mutation["file"]
            if not target.resolve().is_relative_to(copy.resolve()):
                raise ValueError("fault fixture escapes its copied evidence")
            with target.open("a") as stream:
                stream.write(mutation["append"])
            problems = verify_bundle(copy)
            outcomes.append(
                {
                    **row,
                    "outcome": "DETECTED" if problems else "PROPAGATED",
                    "integrity_problems": problems,
                }
            )
    return outcomes


def deterministic_proposals(
    bundle: Path, rules: dict[str, Any], reference: dict[str, Any]
) -> dict[str, Any]:
    """Run the unchanged D0 ranker and frozen D1 rules against the same exported rows."""
    import pandas as pd
    from det_md_baseline import rank_candidate_factors

    with (bundle / "mediadive/mediadive_methylotroph_ingredients.csv").open() as stream:
        ingredients = list(csv.DictReader(stream))
    with (bundle / "mediadive/mediadive_methylotroph_media.csv").open() as stream:
        n_media = len(list(csv.DictReader(stream)))
    with (bundle / "ingredient_properties.csv").open() as stream:
        properties = list(csv.DictReader(stream))
    with (bundle / "genome_products.tsv").open() as stream:
        products = [row["product"] for row in csv.DictReader(stream, delimiter="\t")]
    ranked = rank_candidate_factors(
        pd.read_csv(bundle / "mediadive/mediadive_methylotroph_ingredients.csv")
    )
    d0 = {
        "factors": [
            {
                "name": row["name"],
                "min": row["stats"]["p25"],
                "max": row["stats"]["p75"],
                "unit": row["stats"]["unit"],
                "objective_rationale": "Unchanged MediaDive frequency ranking",
            }
            for row in ranked
        ],
        "excluded": [],
        "objectives_addressed": ["biomass", "nd_depletion"],
        "notes": "D0 legacy intervals are retained, including unmappable phosphate-mixture mass intervals.",
    }
    d1, ranking = choose_factors(ingredients, properties, products, rules, n_media=n_media)
    historical = {
        "factors": [
            {
                "name": name,
                "min": bounds[0],
                "max": bounds[1],
                "unit": "mM",
                "objective_rationale": "historical declared envelope",
            }
            for name, bounds in reference["historical_declared_ranges_mM"].items()
        ],
        "excluded": [],
    }
    return {
        "D0": {"proposal": d0, "ranking": ranked},
        "D1": {"proposal": d1, "ranking": ranking},
        "H": {"proposal": historical},
    }


def main() -> int:
    import yaml
    from run_program import check_frozen_protocol, registered_phases, trial_plan, validated_runs

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config", type=Path, default=ROOT / "provenance/prereg/agentic_prereg_v1.yaml"
    )
    parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="New report directory; never overwrites an earlier report",
    )
    args = parser.parse_args()
    config = yaml.safe_load(args.config.read_text())
    phases = registered_phases(config)
    claude = is_claude_cohort(config)
    if config["execution"]["harness"] == "Codex CLI":
        from run_codex_program import validated_runs
    elif claude:
        from run_claude_program import validated_runs

        require_report_destination(config, args.output)
    paths = config["paths"]
    bundle = ROOT / paths["evidence"]
    problems = verify_bundle(bundle)
    if problems:
        raise ValueError("invalid evidence: " + "; ".join(problems))
    rules = yaml.safe_load((ROOT / paths["d1_rules"]).read_text())
    reference = read_json(ROOT / paths["reference"])
    sensitivity = read_json(ROOT / "provenance/prereg/response_surface_reference_v1.json")
    reference["indices"].update(
        {key: value["normalized_contributions"] for key, value in sensitivity["endpoints"].items()}
    )
    register_path = ROOT / paths["results"] / "run_register.jsonl"
    register_bytes = register_path.read_bytes() if register_path.exists() else b""
    register_sha = hashlib.sha256(register_bytes).hexdigest() if register_path.exists() else None
    runs = [json.loads(line) for line in register_bytes.splitlines() if line.strip()]
    commit = None
    if runs:
        commit = check_frozen_protocol(
            ROOT,
            ROOT / paths["protocol_inventory"],
            config["execution"]["requires_tag"],
        )
        if config["execution"]["harness"] == "Codex CLI" or is_claude_cohort(config):
            from run_codex_program import require_config_member

            require_config_member(ROOT, ROOT / paths["protocol_inventory"], args.config)
        runs = validated_runs(ROOT, config, runs, commit)
        if is_claude_cohort(config):
            require_unscored_refusals(runs)
    coverage = audit_trial_inventory(trial_plan(config, "all"), runs)
    with prepared_report(args.output) as report:
        write_json(
            report / "trace_audit.json",
            [
                {
                    "dispatch_metrics_scope": "coordinator",
                    **{
                        key: run.get(key)
                        for key in [
                            "run_id",
                            "prereg_commit",
                            "original_status",
                            "original_trace_errors",
                            "status",
                            "trace_audit_revision",
                            "trace_audit_errors",
                            "dispatch_presend_recoveries",
                            "dispatch_reasoning_recoveries",
                            "dispatch_empty_receive_recoveries",
                            "dispatch_unreported_usage_inferences",
                            "dispatch_failed_cells",
                            "audit_derived_artifacts",
                            "infrastructure_retry",
                            "infrastructure_replacement",
                            "deadline_retry",
                            "deadline_replacement",
                        ]
                    },
                }
                for run in runs
            ],
        )
        controls = deterministic_proposals(bundle, rules, reference)
        for value in controls.values():
            value["score"] = score_proposal(
                value["proposal"], reference, config["exclusions"], rules["molar_masses"]
            )
        write_json(report / "deterministic.json", controls)
        ladder, faults = [], []
        cases = read_json(ROOT / paths["faults"]) if "fault" in phases else None
        for run in runs:
            if run["status"] != "VALID":
                continue
            response = read_json(checked_path(run["proposal_path"]))
            identity = {key: run[key] for key in ["run_id", "arm", "model_group", "replicate"]}
            if claude:
                identity["model"] = config["models"][run["model_group"]]
            if run["phase"] == "ladder":
                ladder.append(
                    {
                        **identity,
                        **score_proposal(
                            response, reference, config["exclusions"], rules["molar_masses"]
                        ),
                    }
                )
            elif run["phase"] == "fault":
                if cases is None:
                    raise ValueError("fault response is outside the registered cohort")
                case = next(case for case in cases["cases"] if case["id"] == run["case"])
                faults.append(
                    {**identity, "case": case["id"], **fault_outcome(response, case, run["arm"])}
                )
        claims: dict[str, Any] = {}
        for group in config["models"] if "ladder" in phases else []:
            arms: dict[str, list[dict[str, Any]]] = defaultdict(list)
            for row in ladder:
                if row["model_group"] == group:
                    arms[row["arm"]].append(row)
            claims[group] = {}
            for endpoint in reference["indices"]:
                readings = {
                    arm: [{**row, "f1": row["empirical"][endpoint]["f1"]} for row in rows]
                    for arm, rows in arms.items()
                }
                control = {
                    **controls["D1"]["score"],
                    "f1": controls["D1"]["score"]["empirical"][endpoint]["f1"],
                }
                claims[group][endpoint] = claim_decisions(
                    readings,
                    [control],
                    config["sampling"]["runs_per_model_per_ladder_arm"],
                    config["comparisons"]["collapse_below"],
                )
        historical = {}
        definitions = (
            read_json(ROOT / paths["historical_activities"])["activities"]
            if "historical" in phases else []
        )
        for activity in definitions:
            register = report / "activity_registers" / (activity["key"] + ".json")
            write_json(
                register,
                {
                    "activity_id": activity["activity_id"],
                    "fidelity": activity["fidelity"],
                    "runs": [run for run in runs if run.get("activity") == activity["key"]],
                },
            )
            spec = LLMActivitySpec(
                str(register.resolve().relative_to(ROOT)),
                activity["comparison_reference"],
                tuple(config["models"].values()),
                reference_sha256=digest(ROOT / activity["comparison_reference"]),
            )
            historical[activity["key"]] = {
                "fidelity": activity["fidelity"],
                **verify_concordance(spec, ROOT),
            }
        fault_table = []
        if cases is not None:
            for arm in cases["arms"]:
                for case in cases["cases"]:
                    observations = [
                        row["outcome"] for row in faults if row["arm"] == arm and row["case"] == case["id"]
                    ]
                    fault_table.append(
                        {
                            "arm": arm,
                            "case": case["id"],
                            "n": len(observations),
                            "required": cases["runs_per_model_arm_case"],
                            "outcomes": dict(Counter(observations)),
                        }
                    )
        summary = {
            **({"registered_phases": list(phases)} if "registered_phases" in config else {}),
            "status": "MEASURED"
            if coverage["status"] == "MEASURED"
            and all(value["status"] == "MEASURED" for value in historical.values())
            else "INCOMPLETE",
            "trial_inventory": coverage,
            "attempt_statuses": dict(Counter(run["status"] for run in runs)),
            "original_attempt_statuses": dict(Counter(run["original_status"] for run in runs)),
            "attempt_statuses_by_group": {
                key: dict(
                    Counter(
                        run["status"]
                        for run in runs
                        if f"{run['phase']}:{run['arm']}:{run['model_group']}" == key
                    )
                )
                for key in sorted({f"{run['phase']}:{run['arm']}:{run['model_group']}" for run in runs})
            },
            "claims": claims,
            "historical": historical,
            "fault_table": fault_table,
            "deterministic_fault_controls": (
                deterministic_fault_controls(bundle, cases["cases"]) if cases is not None else []
            ),
            **(
                {"fault_slot_accounting": fault_slot_accounting(
                    trial_plan(config, "all"), runs, faults, cases, config=config)}
                if cases is not None and claude else {}
            ),
            "response_surface_reference": sensitivity,
            "fault_control_limit": (
                cases["deterministic_control"] if cases is not None
                else "Fault trials and controls are outside this registered cohort."
            ),
            "interpretation_limit": (
                claude_interpretation_limit(config, phases)
                if is_claude_cohort(config)
                else
                "Separately registered concentration-format ladder; the changed instruction may alter "
                "choices and quantity representation. Original comparisons and separate historical/fault "
                "accounts remain attributed to their own registration. No pooled comparison, historical "
                "causal effect or bench validation is inferred."
                if phases == ("ladder",)
                else
                "Prospective closed-corpus Codex contrasts; recovered historical records and remaining "
                "substitutions are described per activity. No general tool-reliability rate, historical "
                "causal effect or bench validation is inferred."
                if config["execution"]["harness"] == "Codex CLI"
                else "Prospective closed-corpus harness contrasts; no recovered historical model trace, general tool-reliability rate, or bench validation is inferred."
            ),
        }
        if claude:
            # Both fault cohorts use model group "primary", and all three Claude tags share
            # one commit; only these fields tell the reports apart.
            summary.update({"cohort": config["prereg_id"], "models": config["models"]})
            status, completeness = claude_completeness(
                config, claims, summary.get("fault_slot_accounting"), claude_open_slots(config, runs)
            )
            summary.update({"status": status, **completeness})
            if "ladder" in phases:
                metric_summaries, comparisons = ladder_measurements(
                    config, ladder, controls["D1"]["score"], claims
                )
                summary.update({
                    "ladder_slot_accounting": ladder_slot_accounting(config, runs),
                    "metric_summaries_rule": METRIC_SUMMARIES_RULE,
                    "metric_summaries": metric_summaries,
                    "fixed_rule_comparisons": comparisons,
                    "across_models": across_models(config, claims),
                })
        for name, value in [
            ("ladder_runs.json", ladder),
            ("fault_runs.json", faults),
            ("summary.json", summary),
        ]:
            write_json(report / name, value)
        with (report / "ladder_table.tsv").open("w", newline="") as stream:
            metrics = ["historical_jaccard", "f1", "exclusion", "admissibility"]
            identity_fields = ["model_group", "model"] if claude else ["model_group"]
            fields = [*identity_fields, "arm", "n", *metrics]
            writer = csv.DictWriter(stream, fieldnames=fields, delimiter="\t")
            writer.writeheader()
            for group in config["models"]:
                for arm in ["L0", "L1", "L2", "L3"]:
                    rows = [row for row in ladder if row["model_group"] == group and row["arm"] == arm]
                    # A Claude cohort's medians need every registered run, as in metric_summaries.
                    complete = not claude or len(rows) == (
                        config["sampling"]["runs_per_model_per_ladder_arm"])
                    writer.writerow(
                        {
                            "model_group": group,
                            **({"model": config["models"][group]} if claude else {}),
                            "arm": arm,
                            "n": len(rows),
                            **{
                                metric: statistics.median(row[metric] for row in rows)
                                if rows and complete and all(row[metric] is not None for row in rows)
                                else None
                                for metric in metrics
                            },
                        }
                    )
        seal_report(report, register_path, ROOT, commit, register_sha)
    print(
        json.dumps(
            {
                "status": summary["status"],
                "ladder_valid": len(ladder),
                "fault_valid": len(faults),
                "attempts": len(runs),
                "output": str(args.output),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
