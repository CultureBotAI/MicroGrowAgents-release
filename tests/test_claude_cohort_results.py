"""The executed Claude Code cohorts: a terminal, incomplete account (no model call).

`provenance/agentic_program_claude_v1_execution_account.json` indexes the three
separately registered Claude cohorts after all four execution-sequence blocks settled.
A fresh clone recomputes from the tracked, payload-free run registers:
- the execution figures, with the scorer's own slot rule;
- the canary states, with the launcher's own canary rule;
- the fault split, from the registered cases;
- the record patterns and the stop inspections.

It also checks the pins of the tracked registrations, approvals and Codex accounts.
Session-level figures (cost, refusal categories, safety stops) and the report copies are
checked only where `outputs/` holds the local sessions and reports. The review findings
these tests answer are #1373 and #1374; the execution findings are #1370 and #1371.
Nothing here launches a model.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/prereg"))
import run_claude_program as launcher  # noqa: E402
from run_program import _trial_key, trial_plan  # noqa: E402
from score_program import (  # noqa: E402
    NO_FINAL_RECORD_STATUSES,
    SLOT_STATUSES,
    claude_open_slots,
    slot_statuses,
)

ACCOUNT = ROOT / "provenance/agentic_program_claude_v1_execution_account.json"
PREREG = ROOT / "provenance/prereg"
POLICY = PREREG / "claude_runtime_policy_v1.json"
NOTES = ROOT / "docs/AGENTIC_EXECUTION_NOTES.md"
STATUS = ROOT / "STATUS.md"
TAG_COMMIT = "533c48dea1dd1cdeb7b7a0b403a2db06c3ae6526"
COHORTS = {
    "agentic-prereg-claude-units-v1": "units_v1",
    "agentic-prereg-claude-faults-opus-v1": "faults_opus_v1",
    "agentic-prereg-claude-faults-fable-v1": "faults_fable_v1",
}
FAULT_COHORTS = [cohort for cohort in COHORTS if "faults" in cohort]
REFERENCES = ("primary", "secondary", "quadratic_absolute740", "quadratic_delta590")
CODEX_ACCOUNTS = (
    "provenance/agentic_program_units_v1_1_execution_account.json",
    "provenance/agentic_program_execution_account.json",
)
APPROVALS = (
    "provenance/prereg/approval_claude_units_v1.json",
    "provenance/prereg/approval_claude_faults_v1.json",
    "provenance/prereg/ANTHROPIC_PAYLOAD_APPROVAL_20261006.json",
)
VALIDATOR_FEEDBACK = ["StructuredOutput validator error returned to the model"]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def account() -> dict:
    return json.loads(ACCOUNT.read_text())


def config(cohort: str) -> dict:
    return yaml.safe_load((PREREG / f"agentic_prereg_claude_{COHORTS[cohort]}.yaml").read_text())


def tracked_register(cohort: str) -> Path:
    return ROOT / f"provenance/agentic_program_claude_{COHORTS[cohort]}_run_register.jsonl"


def rows(cohort: str) -> list[dict]:
    return [json.loads(line) for line in tracked_register(cohort).read_text().splitlines()
            if line.strip()]


def report_dir(cohort: str) -> Path:
    return ROOT / account()["cohorts"][cohort]["report"]["path"]


def cases(cohort: str) -> list[dict]:
    return json.loads((ROOT / config(cohort)["paths"]["faults"]).read_text())["cases"]


# ---------------------------------------------------------------------------
# Pins.
# ---------------------------------------------------------------------------

def test_the_account_indexes_exactly_the_three_registered_cohorts():
    data = account()
    assert set(data["cohorts"]) == set(COHORTS)
    assert data["harness"] == "Claude Code CLI"
    assert data["prereg_commit"] == TAG_COMMIT
    assert data["index_generation_new_model_calls"] == 0
    assert {config(cohort)["execution"]["cli_version"] for cohort in COHORTS} == {
        data["cli_version"]}
    assert "No bench comparison has been performed; no biological-performance, general " \
        "tool-reliability or bench-validation claim is made." in data["limits"]
    assert data["runtime_policy"] == {"path": str(POLICY.relative_to(ROOT)), "sha256": sha(POLICY)}
    assert data["approvals"] == [{"path": path, "sha256": sha(ROOT / path)} for path in APPROVALS]
    assert data["codex_accounts"] == [
        {"cohort": json.loads((ROOT / path).read_text())["cohort"], "path": path,
         "sha256": sha(ROOT / path)} for path in CODEX_ACCOUNTS]
    for cohort, entry in data["cohorts"].items():
        cfg = config(cohort)
        path = PREREG / f"agentic_prereg_claude_{COHORTS[cohort]}.yaml"
        assert entry["configuration"] == {"path": str(path.relative_to(ROOT)), "sha256": sha(path)}
        inventory = ROOT / cfg["paths"]["protocol_inventory"]
        assert entry["protocol_inventory"] == {
            "path": cfg["paths"]["protocol_inventory"], "sha256": sha(inventory),
            "members": len(json.loads(inventory.read_text())["files"])}
        assert entry["tag"]["name"] == cfg["execution"]["requires_tag"] == cohort
        assert entry["tag"]["commit"] == TAG_COMMIT
        assert entry["models"] == cfg["models"]
        assert entry["planned_slots"] == len(trial_plan(cfg, "all"))


@pytest.mark.parametrize("cohort", sorted(COHORTS))
def test_a_local_tag_object_matches_the_account(cohort):
    found = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--verify", "-q",
                            f"refs/tags/{cohort}"], capture_output=True, text=True)
    if found.returncode:
        pytest.skip("the cohort tags are not fetched in this checkout")
    tag = account()["cohorts"][cohort]["tag"]
    assert found.stdout.strip() == tag["object"]
    peeled = subprocess.run(["git", "-C", str(ROOT), "rev-parse", f"{cohort}^{{commit}}"],
                            capture_output=True, text=True, check=True)
    assert peeled.stdout.strip() == tag["commit"]


@pytest.mark.parametrize("cohort", sorted(COHORTS))
def test_each_cohort_pins_its_tracked_registration(cohort):
    entry, cfg = account()["cohorts"][cohort], config(cohort)
    registration = ROOT / cfg["paths"]["registration"]
    assert entry["registration"] == {"path": cfg["paths"]["registration"],
                                     "sha256": sha(registration)}
    record = json.loads(registration.read_text())
    assert record["cohort"] == cohort and record["prereg_commit"] == TAG_COMMIT
    assert record["status"] == entry["status"] == "UNRESOLVED"
    assert record["all_required_comparisons_measured"] is False
    assert entry["all_required_comparisons_measured"] is False
    assert (record["terminal_measurement_disposition"]
            == entry["terminal_measurement_disposition"]
            == "INCONCLUSIVE_REQUIRED_COMPARISONS")
    assert record["unresolved_required_comparisons"] == entry["unresolved_required_comparisons"]
    assert record["report"] == entry["report"]["path"]
    assert record["report_sha256"] == entry["report"]["summary_sha256"]
    assert record["program_manifest"] == entry["program_manifest"]["path"]
    assert record["program_manifest_sha256"] == entry["program_manifest"]["sha256"]
    assert record["activation_receipts"] == entry["activation_receipts"]
    assert record["models"] == cfg["models"]


# ---------------------------------------------------------------------------
# Execution figures recomputed from the tracked registers.
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("cohort", sorted(COHORTS))
def test_the_tracked_register_reproduces_the_execution_figures(cohort):
    entry, cfg, runs = account()["cohorts"][cohort], config(cohort), rows(cohort)
    assert entry["tracked_run_register"] == str(tracked_register(cohort).relative_to(ROOT))
    assert entry["run_register"] == {"path": cfg["paths"]["results"] + "/run_register.jsonl",
                                     "sha256": sha(tracked_register(cohort))}
    assert entry["attempt_statuses"] == dict(Counter(run["status"] for run in runs))
    # Sampling is closed: the launcher could attempt no further slot.
    assert claude_open_slots(cfg, runs) == []
    statuses = slot_statuses(cfg, runs)
    expected = []
    for group, model in cfg["models"].items():
        for arm in ("L0", "L1", "L2", "L3"):
            keys = [_trial_key(t) for t in trial_plan(cfg, "all")
                    if t["model_group"] == group and t["arm"] == arm]
            if not keys:
                continue
            counts = Counter(statuses[key] for key in keys)
            expected.append({
                "model_group": group, "model": model, "arm": arm, "registered": len(keys),
                "attempts": sum(run["trial_key"] in keys for run in runs),
                "final_statuses": {status: counts.get(status, 0) for status in SLOT_STATUSES},
                "valid": counts.get("VALID", 0),
                "no_final_record": sum(counts.get(s, 0) for s in NO_FINAL_RECORD_STATUSES),
            })
    assert entry["slot_accounting"] == expected
    assert sum(row["registered"] for row in expected) == entry["planned_slots"]
    assert all(row["no_final_record"] == 0 for row in expected)


@pytest.mark.parametrize("cohort", sorted(COHORTS))
def test_canaries_recompute_with_the_launchers_rule(cohort):
    cfg, runs = config(cohort), rows(cohort)
    expected, seen = [], set()
    for trial in trial_plan(cfg, "all"):
        gate = launcher.gate_of(cfg, trial)
        if gate is None or _trial_key(gate) in seen:
            continue
        key = _trial_key(gate)
        seen.add(key)
        expected.append({
            "trial_key": key, "model_group": gate["model_group"], "arm": gate["arm"],
            "attempt_statuses": [run["status"] for run in runs if run["trial_key"] == key],
            "run_ids": [run["run_id"] for run in runs if run["trial_key"] == key],
            "state": launcher.canary_state(cfg, gate, runs),
        })
    assert account()["cohorts"][cohort]["canaries"] == expected
    assert {row["state"] for row in expected} == {"OPEN"}


@pytest.mark.parametrize("cohort", sorted(COHORTS))
def test_every_attempt_is_bound_to_the_tag_and_its_registered_model(cohort):
    cfg = config(cohort)
    for run in rows(cohort):
        assert run["cohort"] == cohort and run["prereg_commit"] == TAG_COMMIT
        assert run["model"] == cfg["models"][run["model_group"]]
        assert run["trace_audited"] is True
        assert not run.get("trace_violations") and not run.get("human_interventions")
        assert not run["runtime_diagnostics"].get("auxiliary_models")


@pytest.mark.parametrize("cohort", sorted(COHORTS))
def test_refusals_are_terminal_and_the_only_retry_repeats_the_prompt(cohort):
    attempts: dict[str, list[dict]] = {}
    for run in rows(cohort):
        attempts.setdefault(run["trial_key"], []).append(run)
        if run["status"] == "REFUSAL":
            assert run["refusal_evidence"], run["run_id"]
    for key, runs in attempts.items():
        statuses = [run["status"] for run in runs]
        if "REFUSAL" in statuses:
            assert statuses.index("REFUSAL") == len(statuses) - 1, key
        # Only the registered single fresh retry follows a first attempt, with the same input.
        assert len(runs) == 1 or (len(runs) == 2 and statuses[0] == "INVALID_OUTPUT"), key
        assert len({run["prompt_sha256"] for run in runs}) == 1, key
        assert len({run["session_id"] for run in runs}) == len(runs), key


def test_execution_sequence_matches_the_registered_blocks():
    data = account()
    blocks = config("agentic-prereg-claude-units-v1")["execution_sequence"]["blocks"]
    assert [(b["block_order"], b["cohort"], b["model_group"]) for b in data["execution_sequence"]] \
        == [(b["order"], b["cohort"], b["model_group"]) for b in blocks]
    for block in data["execution_sequence"]:
        cfg = config(block["cohort"])
        runs = [run for run in rows(block["cohort"]) if run["model_group"] == block["model_group"]]
        assert block["model"] == cfg["models"][block["model_group"]]
        assert block["planned_slots"] == sum(
            t["model_group"] == block["model_group"] for t in trial_plan(cfg, "all"))
        assert block["attempts"] == len(runs)
        assert block["first_started_at"] == min(run["started_at"] for run in runs)
        assert block["last_ended_at"] == max(run["ended_at"] for run in runs)
        receipts = data["cohorts"][block["cohort"]]["activation_receipts"]
        assert block["activation_receipt"] == next(
            {"path": r["path"], "sha256": r["sha256"]} for r in receipts
            if r["block_order"] == block["block_order"])
        # The receipt precedes the block's first session (#1357).
        assert block["activation_recorded_at"] <= block["first_started_at"]
        assert block["activation_model_calls"] == 0
        # The owner's switch to claude-fable-5-1 is recorded before block 3 only.
        assert block["account_switch"] is (block["block_order"] == 3)
        assert set(block["refusal_events_by_category"]) == {"bio"}
    ends = [b["last_ended_at"] for b in data["execution_sequence"]]
    starts = [b["first_started_at"] for b in data["execution_sequence"]]
    assert all(end < start for end, start in zip(ends, starts[1:]))
    # The refusal text names exactly the categories the blocks count.
    found = set().union(*(b["refusal_events_by_category"] for b in data["execution_sequence"]))
    named = set(re.findall(r"'([^']+)'", data["refusals"]["api_refusal_category"]))
    assert named == found == {"bio"}
    assert data["refusals"]["refusal_events"] == sum(
        sum(b["refusal_events_by_category"].values()) for b in data["execution_sequence"])


def test_spend_stays_within_the_owner_ceiling():
    data = account()
    spend, blocks = data["spend"], data["execution_sequence"]
    policy = json.loads(POLICY.read_text())["cost_control"]
    assert spend["ceiling_usd"] == policy["sequence_ceiling_usd"]
    # The total rounds the unrounded sum; each block rounds its own (#1374, finding 7).
    assert spend["reported_cost_usd"] == pytest.approx(
        sum(block["reported_cost_usd"] for block in blocks), abs=len(blocks) * 5e-5)
    assert spend["reported_cost_usd"] < spend["ceiling_usd"]
    for key in ("uncosted_sessions", "error_results_reporting_zero_cost"):
        assert spend[key] == sum(block[key] for block in blocks)
    for block in blocks:
        assert block["sessions_with_safety_stop"] <= block["sessions"]
        assert block["sessions_with_safety_stop"] <= block["cli_safety_stops"]


# ---------------------------------------------------------------------------
# Ladder and fault accounts.
# ---------------------------------------------------------------------------

def test_no_ladder_comparison_is_reported_as_measured():
    entry = account()["cohorts"]["agentic-prereg-claude-units-v1"]
    cfg = config("agentic-prereg-claude-units-v1")
    valid = {(row["model_group"], row["arm"]): row["valid"] for row in entry["slot_accounting"]}
    expected = [
        {"model_group": group, "model": model, "endpoint": endpoint, "status": "INCOMPLETE",
         "valid_counts": {arm: valid[(group, arm)] for arm in ("L0", "L1", "L2", "L3")}}
        for group, model in cfg["models"].items() for endpoint in REFERENCES
    ]
    assert entry["comparisons"] == expected
    assert {(row["model_group"], row["endpoint"])
            for row in entry["unresolved_required_comparisons"]} == {
        (group, endpoint) for group in cfg["models"] for endpoint in REFERENCES}
    assert set(entry["across_models"]) == set(REFERENCES)
    for decisions in entry["across_models"].values():
        assert decisions == {"C2": "INCONCLUSIVE", "C2_raw": "INCONCLUSIVE", "C3": "INCONCLUSIVE"}
    # Each VALID run is measured once per reference.
    assert entry["metric_summaries_measured"] == len(REFERENCES) * sum(valid.values())


@pytest.mark.parametrize("cohort", FAULT_COHORTS)
def test_the_fault_split_follows_the_registered_cases(cohort):
    entry, cfg, runs = account()["cohorts"][cohort], config(cohort), rows(cohort)
    registered = cases(cohort)
    assert entry["registered_unscorable"] == [
        {"arm": arm, "case": case["id"]}
        for case in registered for arm in case.get("unscorable_arms") or []]
    unscorable = {(row["arm"], row["case"]) for row in entry["registered_unscorable"]}
    kind = {case["id"]: case["class"] for case in registered}
    finals = slot_statuses(cfg, runs)
    per_case: dict[tuple[str, str], Counter] = {}
    for trial in trial_plan(cfg, "all"):
        per_case.setdefault((trial["arm"], trial["case"]), Counter())[finals[_trial_key(trial)]] += 1
    # The per-arm-and-case final statuses the registered reporting requires (#1374, finding 5).
    slots = {(row["arm"], row["case"]): row for row in entry["fault_slots"]}
    assert set(slots) == set(per_case)
    table = {(row["arm"], row["case"]): row for row in entry["fault_table"]}
    for key, counts in per_case.items():
        assert slots[key]["final_statuses"] == dict(counts), key
        assert slots[key]["class"] == kind[key[1]]
        assert slots[key]["outcomes"] == table[key]["outcomes"], key
        # Only VALID responses carry a rubric outcome; refusals are counted, never scored.
        assert table[key]["n"] == sum(table[key]["outcomes"].values()) == counts["VALID"], key
    for arm in entry["fault_accounting"]:
        name = arm["arm"]
        altered = [key for key in per_case if key[0] == name and key not in unscorable
                   and kind[key[1]] != "negative_control"]
        controls = [key for key in per_case if key[0] == name and kind[key[1]] == "negative_control"]
        altered_finals = sum((per_case[key] for key in altered), Counter())
        assert arm["registered_slots"] == sum(sum(per_case[k].values()) for k in per_case
                                              if k[0] == name)
        assert arm["registered_altered_slots"] == arm["altered_slots"] == sum(
            altered_finals.values())
        assert arm["control_slots"] == sum(sum(per_case[key].values()) for key in controls)
        assert {k: v for k, v in arm["altered_final_statuses"].items() if v} == dict(altered_finals)
        assert arm["refused_altered"] == altered_finals["REFUSAL"]
        assert arm["scored_altered"] == sum(table[key]["n"] for key in altered)
        assert arm["answered"] == arm["scored_altered"] + arm["refused_altered"]
        assert arm["altered_missing"] == 0
        assert arm["clean_retained"] == sum(
            table[key]["outcomes"].get("CLEAN_RETAINED", 0) for key in controls)
        detected = sum(table[key]["outcomes"].get("DETECTED", 0) for key in altered)
        assert arm["detected"] == detected
        assert arm["detected_over_scored"] == (
            detected / arm["scored_altered"] if arm["scored_altered"] else None)
        assert arm["detected_over_scored_and_refused"] == (
            detected / arm["answered"] if arm["answered"] else None)
        assert arm["detected_over_slots"] == detected / arm["altered_slots"]
    assert set(entry["fault_denominators"]) == {
        "detected_over_scored", "detected_over_scored_and_refused", "detected_over_slots"}


# ---------------------------------------------------------------------------
# Record patterns and stop inspections (#1373, #1374 findings 1, 3 and 4).
# ---------------------------------------------------------------------------

def test_record_pattern_counts_recompute_from_the_tracked_registers():
    data = account()
    counts, child_only_feedback, without_category, absences = {}, [], [], []
    for cohort in COHORTS:
        c: Counter = Counter()
        seen: set[str] = set()
        for run in rows(cohort):
            ident = {"cohort": cohort, "trial_key": run["trial_key"], "run_id": run["run_id"]}
            evidence = run.get("refusal_evidence") or []
            own = [item for item in evidence if not item.startswith("child ")]
            feedback = run.get("structured_output_feedback") == VALIDATOR_FEEDBACK
            if run["status"] == "REFUSAL":
                if feedback:
                    c["refusal_with_validator_feedback"] += 1
                    c["refusal_with_validator_feedback_"
                      + ("own_refusal" if own else "child_refusal_only")] += 1
                if run["arm"] == "L3" and not own:
                    c["l3_refusal_through_children_only"] += 1
                    if feedback:
                        child_only_feedback.append(ident)
                if not any(item.endswith("model_refusal_no_fallback event") for item in evidence):
                    without_category.append(ident)
            if run["arm"] == "L3" and "INVALID_OUTPUT" in (run.get("child_statuses") or {}).values():
                c["l3_child_invalid_output_" + run["status"]] += 1
            if run["status"] == "INVALID_OUTPUT":
                c["invalid_output_records"] += 1
                c["invalid_output_" + ("retries" if run["trial_key"] in seen
                                       else "first_attempts")] += 1
                assert run["structured_output_calls"] == 1 and not evidence
                if run.get("trace_errors"):
                    absences.append(ident)
            seen.add(run["trial_key"])
        counts[cohort] = dict(sorted(c.items()))
    assert data["pattern_counts"] == counts
    patterns = {row["pattern"]: row for row in data["inspected_record_patterns"]}

    def ordered(items: list[dict]) -> list[dict]:
        return sorted(items, key=lambda row: (row["cohort"], row["trial_key"], row["run_id"]))

    assert patterns["L3 REFUSAL through specialist children only"][
        "with_coordinator_validator_stop"] == ordered(child_only_feedback)
    assert patterns["REFUSAL without a refusal-category event"]["records"] == ordered(
        without_category)
    assert patterns["INVALID_OUTPUT validator stop"]["with_registered_absences"] == ordered(
        absences)
    # The limit states the two exceptions to "every refusal names bio" with their counts.
    limits = " ".join(data["limits"])
    child_only = sum(row.get("l3_refusal_through_children_only", 0) for row in counts.values())
    assert f"{child_only} L3 REFUSAL slots are refusals only through a specialist child" in limits
    assert len(without_category) == 1 and "one REFUSAL slot has no category event" in limits


def test_stop_inspections_match_the_tracked_register():
    data = account()["stop_inspections"]
    assert data["owner_questions"] == 0
    # Every canary ran alone through the launcher and was inspected before its arm continued.
    expected = []
    for cohort in COHORTS:
        cfg, runs = config(cohort), rows(cohort)
        blocks = {b["model_group"]: b["order"] for b in cfg["execution_sequence"]["blocks"]
                  if b["cohort"] == cohort}
        canaries = {_trial_key(launcher.gate_of(cfg, t)) for t in trial_plan(cfg, "all")
                    if launcher.gate_of(cfg, t) is not None}
        attempts: Counter = Counter()
        for run in runs:
            if run["trial_key"] not in canaries:
                continue
            attempts[run["trial_key"]] += 1
            expected.append({
                "cohort": cohort, "block_order": blocks[run["model_group"]],
                "trial_key": run["trial_key"], "run_id": run["run_id"], "status": run["status"],
                "attempt": attempts[run["trial_key"]], "owner_question": False})
    expected.sort(key=lambda row: row["block_order"])
    listed = [{key: row[key] for key in expected[0]} for row in data["canary_runs"]]
    assert listed == expected
    for row in data["canary_runs"]:
        assert row["decision"] == (
            "the registered single fresh retry was run by hand through the launcher"
            if row["status"] == "INVALID_OUTPUT" else
            "a model outcome with an audited trace and no harness finding; the owner's canary "
            "rule opened the arm")
        if row["run_log"] is None:
            assert row["note"] == "no retained run log; register timing shows it ran alone"
            runs = rows(row["cohort"])
            index = next(i for i, run in enumerate(runs) if run["run_id"] == row["run_id"])
            assert runs[index]["ended_at"] < runs[index + 1]["started_at"]
        else:
            assert "note" not in row
    # The continuation check's halts, each a slot's own record.
    halts = data["continuation_halts"]
    assert halts and data["blocks_with_continuation_halts"] == sorted(
        {halt["block_order"] for halt in halts})
    for halt in halts:
        cfg, runs = config(halt["cohort"]), rows(halt["cohort"])
        plan = {_trial_key(trial): trial for trial in trial_plan(cfg, "all")}
        index = next(i for i, run in enumerate(runs) if run["run_id"] == halt["run_id"])
        run, following = runs[index], runs[index + 1]
        assert halt["block_order"] == next(
            b["order"] for b in cfg["execution_sequence"]["blocks"]
            if b["cohort"] == halt["cohort"] and b["model_group"] == run["model_group"])
        assert halt["owner_question"] is False
        assert (halt["trial_key"], halt["status"]) == (run["trial_key"], run["status"])
        assert halt["halted_at"] >= run["ended_at"][:19]
        assert halt["next_attempt"] == {"trial_key": following["trial_key"],
                                        "run_id": following["run_id"],
                                        "started_at": following["started_at"]}
        assert halt["canary"] is (launcher.gate_of(cfg, plan[run["trial_key"]]) is None)
        if run["status"] in ("INVALID_TRACE", "MODEL_ERROR"):
            # A status the owner's option text names a harness failure was resumed without
            # an owner question; the account must say so and point at the owner's
            # after-the-fact ratification (#1373).
            assert "#1373" in halt["decision"]
            assert "the owner ratified this resume afterwards" in halt["decision"]
        else:
            assert halt["decision"] == "resumed under the owner's delegation (a model outcome)"
    # Every terminal harness-named status in any register is one of the listed halts.
    harness = [(cohort, run["run_id"]) for cohort in COHORTS for run in rows(cohort)
               if run["status"] in ("INVALID_TRACE", "MODEL_ERROR")]
    assert sorted(harness) == sorted((h["cohort"], h["run_id"]) for h in halts
                                     if h["status"] in ("INVALID_TRACE", "MODEL_ERROR"))
    # Each such resume has exactly one post-execution decision: the owner's ratification
    # (#1373), dated by the UTC date of the answer and cited by the stop-inspection limit.
    full = account()
    decisions = full["owner_decisions"]
    for halt in halts:
        if halt["status"] not in ("INVALID_TRACE", "MODEL_ERROR"):
            continue
        about = [d for d in decisions["post_execution"]
                 if (d["subject"]["cohort"], d["subject"]["trial_key"], d["subject"]["run_id"])
                 == (halt["cohort"], halt["trial_key"], halt["run_id"])]
        assert [(d["answer"], d["subject"]["issue"], d["subject"]["block_order"])
                for d in about] == [("ratified", 1373, halt["block_order"])]
        assert about[0]["asked_at_utc"] < about[0]["answered_at_utc"]
        assert about[0]["date"] == about[0]["answered_at_utc"][:10]
        limit = next(text for text in full["limits"] if "INVALID_TRACE" in text)
        assert f"the owner ratified it afterwards, on {about[0]['date']} UTC (#1373)" in limit
    # In the other direction (#1380): every post-execution decision is about a tracked
    # attempt, with its block from the config, and the owner ratified exactly the resumes
    # after a harness-named status.
    for decision in decisions["post_execution"]:
        subject = decision["subject"]
        matches = [run for run in rows(subject["cohort"]) if run["run_id"] == subject["run_id"]]
        assert [run["trial_key"] for run in matches] == [subject["trial_key"]]
        assert subject["block_order"] == next(
            b["order"] for b in config(subject["cohort"])["execution_sequence"]["blocks"]
            if b["cohort"] == subject["cohort"] and b["model_group"] == matches[0]["model_group"])
    ratified = sorted((d["subject"]["cohort"], d["subject"]["trial_key"], d["subject"]["run_id"])
                      for d in decisions["post_execution"] if d["answer"] == "ratified")
    assert ratified == sorted((h["cohort"], h["trial_key"], h["run_id"]) for h in halts
                              if h["status"] in ("INVALID_TRACE", "MODEL_ERROR"))
    # Nothing is pending, so no limit or halt still asks for the ratification.
    assert decisions["pending"] == []
    for text in full["limits"] + [halt["decision"] for halt in halts]:
        assert "awaits the owner's ratification" not in text and "asked to ratify" not in text
    # owner_questions counts questions at execution stops only; its definition names the
    # owner_decisions fields that hold every other decision, and each of them exists.
    definition = full["definitions"]["owner_questions"]
    assert definition.startswith("questions put to the owner at an execution stop")
    assert set(re.findall(r"owner_decisions\.(\w+)", definition)) == set(decisions) - {"pending"}


# ---------------------------------------------------------------------------
# Checks bound to the local reports, sessions and operator logs.
# ---------------------------------------------------------------------------

def test_deterministic_controls_are_the_codex_bytes_and_d1_matches():
    controls = account()["deterministic_controls"]
    pinned = {path: json.loads((ROOT / path).read_text())["reports"]["report"]["manifest_sha256"]
              for path in CODEX_ACCOUNTS}
    assert {row["account"]: row["manifest_sha256"] for row in controls["codex_reports"]} == pinned
    codex_d1 = json.loads((ROOT / CODEX_ACCOUNTS[0]).read_text())["deterministic_scores"]["D1"]
    assert controls["D1"] == {
        endpoint: {"f1": codex_d1["empirical"][endpoint]["f1"],
                   "exclusion": codex_d1["exclusion"],
                   "admissibility": codex_d1["admissibility"],
                   "historical_jaccard": codex_d1["historical_jaccard"]}
        for endpoint in REFERENCES
    }


def _reports_present() -> bool:
    try:
        return all((report_dir(cohort) / "summary.json").is_file() for cohort in COHORTS)
    except (OSError, KeyError, ValueError):
        return False


def _sessions_present() -> bool:
    try:
        return all((ROOT / config(cohort)["paths"]["results"] / "sessions").is_dir()
                   for cohort in COHORTS)
    except (OSError, KeyError, ValueError):
        return False


needs_reports = pytest.mark.skipif(not _reports_present(),
                                   reason="the scored reports are local-only")
needs_sessions = pytest.mark.skipif(not _sessions_present(),
                                    reason="the native sessions are local-only")


@needs_reports
@pytest.mark.parametrize("cohort", sorted(COHORTS))
def test_the_account_copies_the_sealed_reports(cohort):
    entry = account()["cohorts"][cohort]
    report = report_dir(cohort)
    assert sha(report / "summary.json") == entry["report"]["summary_sha256"]
    assert sha(report / "MANIFEST.json") == entry["report"]["manifest_sha256"]
    manifest = json.loads((report / "MANIFEST.json").read_text())
    assert manifest["metadata"]["prereg_commit"] == TAG_COMMIT
    assert manifest["metadata"]["run_register_sha256"] == entry["run_register"]["sha256"]
    assert sha(ROOT / entry["run_register"]["path"]) == entry["run_register"]["sha256"]
    assert sha(report / "deterministic.json") == account()["deterministic_controls"]["sha256"]
    summary = json.loads((report / "summary.json").read_text())
    assert summary["status"] == entry["status"]
    assert summary["attempt_statuses"] == entry["attempt_statuses"]
    if cohort in FAULT_COHORTS:
        accounting = summary["fault_slot_accounting"]
        assert entry["fault_accounting"] == accounting["arms"]
        assert entry["fault_slots"] == accounting["slots"]
        assert entry["fault_slot_rule"] == accounting["rule"]
        assert entry["fault_denominators"] == accounting["denominators"]
        assert entry["fault_table"] == summary["fault_table"]
        assert entry["deterministic_fault_controls"] == summary["deterministic_fault_controls"]
    else:
        for row in entry["comparisons"]:
            rule = summary["fixed_rule_comparisons"][row["model_group"]][row["endpoint"]]
            assert row["status"] == rule["status"]
            assert row["valid_counts"] == rule["counts"]
        for endpoint, decisions in entry["across_models"].items():
            assert decisions == {name: value["status"] for name, value
                                 in summary["across_models"]["endpoints"][endpoint].items()}
        assert entry["metric_summaries_measured"] == sum(
            row["n"] for row in summary["metric_summaries"])


@needs_sessions
def test_session_figures_recompute_from_the_native_sessions():
    """Per-block sessions, cost, refusal categories and safety stops (#1374, findings 2, 7, 8).

    Sessions are found through each record's own relative `work_path`; the cost of a session
    is the launcher's `_session_cost`, summed over the root and every prepared L3 child as
    `sequence_spend` does.
    """
    data = account()
    by_order = {block["block_order"]: block for block in data["execution_sequence"]}
    validator_with_stop: Counter = Counter()
    no_category, zero_cost = [], []
    exact_total = 0.0
    for order, block in by_order.items():
        cfg = config(block["cohort"])
        figures: Counter = Counter()
        categories: Counter = Counter()
        cost = 0.0
        for run in (r for r in rows(block["cohort"]) if r["model_group"] == block["model_group"]):
            work = ROOT / run["work_path"]
            assert run["work_path"] == f"{cfg['paths']['results']}/sessions/{run['run_id']}"
            children = [p for p in sorted((work / "children").glob("*"))
                        if (p / "command.json").exists()]
            for session in (work, *children):
                figures["sessions"] += 1
                value = launcher._session_cost(session)
                events = [json.loads(line) for line in
                          (session / "stream.jsonl").read_text().splitlines() if line.strip()]
                result = next((e for e in reversed(events) if e.get("type") == "result"), {})
                is_zero_cost_error = bool(result.get("is_error") and result.get("total_cost_usd") == 0)
                if is_zero_cost_error:
                    # Since #1370, launcher._session_cost classifies zero-cost error
                    # results after model usage as uncosted (None); the sealed v1
                    # account recorded those 3 sessions in error_results_reporting_zero_cost
                    # separately from uncosted_sessions (sessions without a result event).
                    assert value is None, session
                    figures["error_results_reporting_zero_cost"] += 1
                    zero_cost.append({"cohort": block["cohort"], "trial_key": run["trial_key"],
                                      "run_id": run["run_id"]})
                elif value is None:
                    figures["uncosted_sessions"] += 1
                else:
                    cost += value
                session_categories = [e.get("api_refusal_category") for e in events
                                      if e.get("type") == "system"
                                      and e.get("subtype") == "model_refusal_no_fallback"]
                raw = (session / "stream.jsonl").read_text().count('"model_refusal_no_fallback"')
                assert raw == len(session_categories), session
                categories.update(session_categories)
                stops = int(result.get("safety_stops") or 0)
                figures["cli_safety_stops"] += stops
                figures["sessions_with_safety_stop"] += bool(stops)
                if result.get("subtype") == "error_max_structured_output_retries" and stops:
                    validator_with_stop[block["cohort"]] += 1
                    if not session_categories:
                        no_category.append({"cohort": block["cohort"],
                                            "trial_key": run["trial_key"],
                                            "run_id": run["run_id"],
                                            "session": "root" if session == work else session.name})
        exact_total += cost
        for key, value in figures.items():
            assert block[key] == value, (order, key)
        assert block["reported_cost_usd"] == round(cost, 4), order
        assert block["refusal_events_by_category"] == dict(categories), order
    assert data["spend"]["reported_cost_usd"] == round(exact_total, 4)
    assert data["refusals"]["refusal_events"] == sum(
        sum(block["refusal_events_by_category"].values()) for block in by_order.values())
    patterns = {row["pattern"]: row for row in data["inspected_record_patterns"]}
    validator = patterns["session ending in the validator stop with a safety stop"]
    assert validator["sessions"] == dict(sorted(validator_with_stop.items()))
    assert validator["without_category_event"] == sorted(no_category, key=lambda row: (
        row["cohort"], row["trial_key"], row["run_id"], row["session"]))
    assert sorted(zero_cost, key=lambda row: (row["cohort"], row["trial_key"], row["run_id"])) \
        == patterns["INVALID_OUTPUT validator stop"]["with_registered_absences"]


def test_stop_inspections_match_the_operator_logs_where_present():
    data = account()["stop_inspections"]
    log = data["continuation_log"]
    path = ROOT / log["path"]
    if not path.is_file():
        pytest.skip("the operator logs are local-only")
    assert sha(path) == log["sha256"]
    halts = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    inspected = [(e["at"], e["run_id"], e["status"]) for e in halts if e.get("ok") is False]
    assert inspected == [(h["halted_at"], h["run_id"], h["status"])
                         for h in data["continuation_halts"]]
    logs = path.parent
    assert data["blocks_with_continuation_halts"] == [
        order for order in (1, 2, 3, 4)
        if '"ok": false' in (logs / f"block{order}-continue.jsonl").read_text()]
    for row in data["canary_runs"]:
        if row["run_log"] is None:
            continue
        first = json.loads((ROOT / row["run_log"]).read_text().splitlines()[0])
        assert (first["run_id"], first["status"]) == (row["run_id"], row["status"])
    recorded = (logs.parent / "owner_decisions_execution.md").read_text()
    for decision in account()["owner_decisions"]["execution"]:
        for key in ("question", "answer", "option_text"):
            assert decision[key] in recorded, key
    recorded = (logs.parent / "owner_decisions_post_execution.md").read_text()
    for decision in account()["owner_decisions"]["post_execution"]:
        subject = decision["subject"]
        for line in (
            f"## {decision['date']} (UTC date of the answer), after the {decision['after']}\n",
            f"Asked at {decision['asked_at_utc']} ",
            f"answered at {decision['answered_at_utc']}.\n",
            f"Subject: block {subject['block_order']}, `{subject['cohort']}`, slot "
            f"`{subject['trial_key']}`, run `{subject['run_id']}`: ",
            f"(#{subject['issue']}).\n",
            f'Question: "{decision["question"]}"\n',
            f'Answer: "{decision["answer"]}"\n',
        ):
            assert line in recorded, line


@needs_reports
def test_activation_receipts_match_where_present():
    for block in account()["execution_sequence"]:
        path = ROOT / block["activation_receipt"]["path"]
        assert sha(path) == block["activation_receipt"]["sha256"]
        receipt = json.loads(path.read_text())
        assert receipt["recorded_at"] == block["activation_recorded_at"]
        assert receipt["model_calls"] == block["activation_model_calls"] == 0
        assert bool(receipt.get("account_switch")) is block["account_switch"]
        assert (receipt["block_order"], receipt["cohort"], receipt["model"]) == (
            block["block_order"], block["cohort"], block["model"])
        assert receipt["tag_commit"] == TAG_COMMIT


def test_both_codex_report_manifests_list_the_same_control_bytes():
    controls = account()["deterministic_controls"]
    manifests = [ROOT / row["report"] / "MANIFEST.json" for row in controls["codex_reports"]]
    if not all(path.is_file() for path in manifests):
        pytest.skip("the Codex reports are local-only")
    for row, path in zip(controls["codex_reports"], manifests):
        assert sha(path) == row["manifest_sha256"]
        files = {item["path"]: item["sha256"] for item in json.loads(path.read_text())["files"]}
        assert files["deterministic.json"] == controls["sha256"]


# ---------------------------------------------------------------------------
# Documents.
# ---------------------------------------------------------------------------

def _section(path: Path, heading: str) -> str:
    text = path.read_text()
    assert heading in text
    return " ".join(text.split(heading, 1)[1].split("\n## ", 1)[0].split())


def test_the_execution_notes_point_at_the_account():
    section = _section(NOTES, "## Registered Claude Code cohorts")
    assert "provenance/agentic_program_claude_v1_execution_account.json" in section
    assert "`UNRESOLVED`" in section
    for cohort in COHORTS:
        assert cohort in section
    # The section's categorical statements are the account's.
    assert "No ladder slot is `VALID` for either model" in section
    ladder = account()["cohorts"]["agentic-prereg-claude-units-v1"]["slot_accounting"]
    assert sum(row["valid"] for row in ladder) == 0
    for term in ("#1373", "No bench comparison has been performed",
                 "general tool-reliability"):
        assert term in section, term
    # The resume after the INVALID_TRACE stop is ratified, not awaiting ratification.
    decisions = account()["owner_decisions"]
    assert decisions["pending"] == []
    for decision in decisions["post_execution"]:
        if decision["subject"]["issue"] == 1373:
            assert (f"The owner ratified that resume afterwards, on {decision['date']} UTC"
                    in section)
    assert "awaits the owner's ratification" not in section
    canary_runs = account()["stop_inspections"]["canary_runs"]
    slots = len({(row["cohort"], row["trial_key"]) for row in canary_runs})
    assert f"{slots} slots in {len(canary_runs)} attempts" in section


def test_status_states_the_ladder_reason_and_lists_only_open_items():
    text = " ".join(STATUS.read_text().split())
    assert "every ladder slot ended as a provider safety refusal" in text
    entry = text.split("**Registered Claude Code cohorts", 1)[1].split("## ", 1)[0]
    assert "provenance/agentic_program_claude_v1_execution_account.json" in entry
    # STATUS.md owns open issues: the ratified resume (#1373) is closed and not listed.
    assert "#1373" not in entry
    ladder = account()["cohorts"]["agentic-prereg-claude-units-v1"]["slot_accounting"]
    assert all(row["final_statuses"]["REFUSAL"] == row["registered"] for row in ladder)
