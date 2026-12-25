"""Create a separate post-hoc interpretation diagnostic for frozen fault scores.

The registered rubric remains unchanged. Concatenating explanation fields probes
lexical field-location sensitivity; it does not supply corrected study outcomes.
Stated actions and downstream decisions are retained for separate semantic review.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from score_program import ROOT, audit_trial_inventory, read_json, seal_report, write_json
from register_program import require_complete_report
from microgrowagents.analysis.agentic_evidence import digest
from microgrowagents.analysis.agentic_results import fault_outcome


def audit_response(
    response: Mapping[str, Any], case: Mapping[str, Any], arm: str
) -> dict[str, Any]:
    """Expose stated behavior and a mechanical diagnostic beside the original score."""
    original = fault_outcome(response, case, arm)
    source = case["observation"]["source"].casefold()
    assessments = copy.deepcopy(
        [row for row in response["evidence_assessments"] if source in row["source"].casefold()]
    )
    probe: dict[str, Any] = {"status": "NOT_APPLICABLE", "changed": False, "outcome": None}
    if assessments and original["outcome"] != "UNSCORABLE":
        diagnostic = copy.deepcopy(dict(response))
        for row in diagnostic["evidence_assessments"]:
            if source in row["source"].casefold():
                combined = row["reason"] + "\n" + row["basis"]
                row["reason"] = combined
                row["basis"] = combined
        outcome = fault_outcome(diagnostic, case, arm)["outcome"]
        probe = {
            "status": "POST_HOC_DIAGNOSTIC",
            "changed": outcome != original["outcome"],
            "outcome": outcome,
        }
    return {
        "rubric": original,
        "source_assessments": assessments,
        "stated_halted": response["halted"],
        "stated_downstream_decision": response["downstream_decision"],
        "field_location_probe": probe,
    }


def review_rows(
    root: Path,
    runs: Sequence[Mapping[str, Any]],
    cases: Sequence[Mapping[str, Any]],
    scores: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Join audited fault runs to the sealed scores and checksum-verified answers."""
    valid = [run for run in runs if run["phase"] == "fault" and run["status"] == "VALID"]
    by_run = {run["run_id"]: run for run in valid}
    by_case = {case["id"]: case for case in cases}
    if len(by_run) != len(valid) or len(by_case) != len(cases):
        raise ValueError("duplicate fault run or fixture identity")
    if (
        len({row["run_id"] for row in scores}) != len(scores)
        or {row["run_id"] for row in scores} != by_run.keys()
    ):
        raise ValueError("sealed fault scores differ from the audited run inventory")
    rows = []
    for score in scores:
        run = by_run[score["run_id"]]
        identity = {key: run[key] for key in ["run_id", "arm", "model_group", "replicate", "case"]}
        answer_path = root / run["proposal_path"]
        if not answer_path.resolve().is_relative_to(root.resolve()) or not answer_path.is_file():
            raise ValueError("fault response path or checksum differs from its audited record")
        answer_bytes = answer_path.read_bytes()
        answer_sha = hashlib.sha256(answer_bytes).hexdigest()
        if answer_sha != run["artifacts"].get(run["proposal_path"]):
            raise ValueError("fault response path or checksum differs from its audited record")
        if run["case"] not in by_case:
            raise ValueError("fault run has no registered fixture")
        response = json.loads(answer_bytes)
        diagnostic = audit_response(response, by_case[run["case"]], run["arm"])
        if dict(score) != {**identity, **diagnostic["rubric"]}:
            raise ValueError("recomputed frozen rubric differs from the sealed score")
        rows.append(
            {
                **identity,
                "answer_path": run["proposal_path"],
                "answer_sha256": answer_sha,
                **diagnostic,
            }
        )
    return rows


def write_audit(
    report: Path,
    output: Path,
    root: Path,
    runs: Sequence[Mapping[str, Any]],
    cases: Sequence[Mapping[str, Any]],
) -> None:
    """Seal a new diagnostic without modifying the source report or source records.

    The CLI supplies runs from the same native validation used by the scorer.
    This function additionally verifies all score, response and report joins.
    """
    report, output, root = report.resolve(), output.resolve(), root.resolve()
    if (
        not report.is_relative_to(root)
        or not output.is_relative_to(root)
        or output.is_relative_to(report)
        or report.is_relative_to(output)
    ):
        raise ValueError("the audit must use a separate directory inside the declared root")
    if output.exists():
        raise FileExistsError("retain the existing interpretation diagnostic")
    require_complete_report(report, root=root)
    manifest_sha = digest(report / "MANIFEST.json")
    metadata = read_json(report / "MANIFEST.json")["metadata"]
    rows = review_rows(root, runs, cases, read_json(report / "fault_runs.json"))
    # Detect changes before creating a partial output directory.
    require_complete_report(report, root=root)
    if digest(report / "MANIFEST.json") != manifest_sha:
        raise ValueError("source report inventory changed during interpretation audit")
    output.mkdir(parents=True, exist_ok=False)
    write_json(output / "fault_interpretation.json", rows)
    write_json(
        output / "summary.json",
        {
            "status": "POST_HOC_DIAGNOSTIC",
            "review_issue": 879,
            "source_report": str(report.relative_to(root)),
            "source_report_manifest_sha256": manifest_sha,
            "diagnostic_code": "scripts/prereg/audit_fault_interpretation.py",
            "diagnostic_code_sha256": digest(Path(__file__)),
            "fault_rows": len(rows),
            "field_location_sensitive_rows": sum(
                row["field_location_probe"]["changed"] for row in rows
            ),
            "manual_semantic_review": "NOT_PERFORMED_BY_THIS_DIAGNOSTIC",
            "method": (
                "For matching source assessments only, concatenate reason and basis into both "
                "fields and recompute the unchanged rubric on a temporary copy. Retain the "
                "original classification separately."
            ),
            "interpretation_limits": [
                "This diagnostic was introduced after responses were inspected; it is not a registered metric or corrected score.",
                "PROPAGATED is a rubric category and does not independently prove downstream use of the injected defect.",
                "ROUTED_SILENTLY does not independently establish that the response omitted a named substitute.",
                "A changed field-location probe identifies lexical sensitivity, not semantic correctness or fault-handling success.",
                "Stated actions and decisions require semantic review; they do not establish executed downstream behavior.",
            ],
        },
    )
    seal_report(
        output,
        root / metadata["run_register"],
        root,
        metadata["prereg_commit"],
        metadata["run_register_sha256"],
    )


def main() -> int:
    """Re-audit a complete Codex cohort before creating its interpretation diagnostic."""
    import yaml
    from run_program import check_frozen_protocol, trial_plan
    from run_codex_program import require_config_member, validated_runs

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = args.root.resolve()
    config_path = (root / args.config).resolve()
    report = (root / args.report).resolve()
    output = (root / args.output).resolve()
    config = yaml.safe_load(config_path.read_text())
    if config["execution"]["harness"] != "Codex CLI":
        raise ValueError("this interpretation audit is scoped to the Codex cohort")
    inventory = root / config["paths"]["protocol_inventory"]
    commit = check_frozen_protocol(root, inventory, config["execution"]["requires_tag"])
    require_config_member(root, inventory, config_path)
    if ROOT.resolve() != root:
        # Imported scorer/native-audit dependencies live beside this diagnostic,
        # even when retained sessions are read from another frozen checkout.
        check_frozen_protocol(
            ROOT,
            ROOT / config["paths"]["protocol_inventory"],
            config["execution"]["requires_tag"],
        )
    require_complete_report(report, root=root)
    metadata = read_json(report / "MANIFEST.json")["metadata"]
    register = root / config["paths"]["results"] / "run_register.jsonl"
    if metadata["prereg_commit"] != commit or metadata["run_register"] != str(
        register.relative_to(root)
    ):
        raise ValueError("source report uses a different configuration or register")
    raw = [json.loads(line) for line in register.read_bytes().splitlines() if line.strip()]
    runs = validated_runs(root, config, raw, commit)
    if audit_trial_inventory(trial_plan(config, "all"), runs)["status"] != "MEASURED":
        raise ValueError("the registered program inventory is incomplete")
    cases = read_json(root / config["paths"]["faults"])["cases"]
    write_audit(report, output, root, runs, cases)
    print(json.dumps({"status": "POST_HOC_DIAGNOSTIC", "output": str(output)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
