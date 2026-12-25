"""Diagnose unit compatibility separately from the unchanged frozen ladder scores.

Accepted response strings may contain unit annotations the registered converter
cannot interpret. This post-hoc diagnostic exposes those cases and their matched
winner coordinates. It neither strips qualifiers nor supplies replacement scores.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from register_program import require_complete_report
from score_program import ROOT, audit_trial_inventory, read_json, seal_report, write_json
from microgrowagents.analysis.agentic_evidence import digest
from microgrowagents.analysis.agentic_evaluation import (
    canonical_factor,
    molar_range,
    winner_admissibility,
)
from microgrowagents.analysis.agentic_results import score_proposal


def audit_proposal(
    proposal: Mapping[str, Any], reference: Mapping[str, Any], masses: Mapping[str, float]
) -> dict[str, Any]:
    """Retain the original unit strings and exact frozen conversion availability."""
    coordinates = {
        name for levels in reference["winners_mM"].values() for name in levels
    }
    selected = {canonical_factor(factor["name"]) for factor in proposal["factors"]}
    defaults = {canonical_factor(name) for name in reference["base_mM"]}
    factors = []
    blocking = []
    for index, factor in enumerate(proposal["factors"]):
        name = canonical_factor(factor["name"])
        matched = sorted(raw for raw in coordinates if canonical_factor(raw) == name)
        bounds = molar_range(factor, masses)
        if matched and bounds is None:
            blocking.append(index)
        factors.append(
            {
                "index": index,
                "name": factor["name"],
                "canonical_factor": name,
                "unit": factor["unit"],
                "min": factor["min"],
                "max": factor["max"],
                "molar_range_mM": list(bounds) if bounds is not None else None,
                "matched_winner_coordinates": matched,
            }
        )
    return {
        "frozen_reachability": winner_admissibility(
            proposal["factors"], reference["winners_mM"], reference["base_mM"], masses
        ),
        "factors": factors,
        "blocking_factor_indices": blocking,
        "unknown_default_coordinates": sorted(
            name for name in coordinates if canonical_factor(name) not in selected | defaults
        ),
    }


def review_rows(
    root: Path,
    runs: Sequence[Mapping[str, Any]],
    scores: Sequence[Mapping[str, Any]],
    reference: Mapping[str, Any],
    exclusions: Mapping[str, Any],
    masses: Mapping[str, float],
) -> list[dict[str, Any]]:
    """Join validated ladder records, complete frozen scores and original answers."""
    valid = [run for run in runs if run["phase"] == "ladder" and run["status"] == "VALID"]
    by_run = {run["run_id"]: run for run in valid}
    if len(by_run) != len(valid):
        raise ValueError("duplicate ladder run identity")
    if (
        len({row["run_id"] for row in scores}) != len(scores)
        or {row["run_id"] for row in scores} != by_run.keys()
    ):
        raise ValueError("sealed ladder scores differ from the audited run inventory")
    rows = []
    for score in scores:
        run = by_run[score["run_id"]]
        identity = {key: run[key] for key in ("run_id", "arm", "model_group", "replicate")}
        path = root / run["proposal_path"]
        if not path.resolve().is_relative_to(root.resolve()) or not path.is_file():
            raise ValueError("ladder response path or checksum differs from its audited record")
        payload = path.read_bytes()
        checksum = hashlib.sha256(payload).hexdigest()
        if checksum != run["artifacts"].get(run["proposal_path"]):
            raise ValueError("ladder response path or checksum differs from its audited record")
        proposal = json.loads(payload)
        original = score_proposal(proposal, reference, exclusions, masses)
        if dict(score) != {**identity, **original}:
            raise ValueError("recomputed frozen ladder metrics differ from the sealed scores")
        rows.append(
            {
                **identity,
                "answer_path": run["proposal_path"],
                "answer_sha256": checksum,
                **audit_proposal(proposal, reference, masses),
            }
        )
    return rows


def write_audit(
    report: Path,
    output: Path,
    root: Path,
    runs: Sequence[Mapping[str, Any]],
    reference: Mapping[str, Any],
    exclusions: Mapping[str, Any],
    masses: Mapping[str, float],
) -> None:
    """Seal a separate diagnostic; missing required measurements stay missing."""
    report, output, root = report.resolve(), output.resolve(), root.resolve()
    if (
        not report.is_relative_to(root)
        or not output.is_relative_to(root)
        or output.is_relative_to(report)
        or report.is_relative_to(output)
    ):
        raise ValueError("the audit must use a separate directory inside the declared root")
    if output.exists():
        raise FileExistsError("retain the existing unit compatibility diagnostic")
    summary = require_complete_report(report, root=root)
    manifest_sha = digest(report / "MANIFEST.json")
    metadata = read_json(report / "MANIFEST.json")["metadata"]
    rows = review_rows(root, runs, read_json(report / "ladder_runs.json"),
                       reference, exclusions, masses)
    require_complete_report(report, root=root)
    if digest(report / "MANIFEST.json") != manifest_sha:
        raise ValueError("source report inventory changed during unit compatibility audit")
    output.mkdir(parents=True, exist_ok=False)
    write_json(output / "unit_compatibility.json", rows)
    write_json(
        output / "summary.json",
        {
            "status": "POST_HOC_DIAGNOSTIC",
            "review_issue": 896,
            "source_report": str(report.relative_to(root)),
            "source_report_manifest_sha256": manifest_sha,
            "diagnostic_code": "scripts/prereg/audit_unit_compatibility.py",
            "diagnostic_code_sha256": digest(Path(__file__)),
            "ladder_rows": len(rows),
            "rows_with_blocking_units": sum(bool(row["blocking_factor_indices"]) for row in rows),
            "rows_with_missing_defaults": sum(
                bool(row["unknown_default_coordinates"]) for row in rows
            ),
            "rows_with_unscorable_admissibility": sum(
                row["frozen_reachability"]["fraction"] is None for row in rows
            ),
            "registered_claim_statuses": {
                group: {endpoint: value["status"] for endpoint, value in values.items()}
                for group, values in summary.get("claims", {}).items()
            },
            "method": "Retain each unit string and use only the unchanged frozen converter; identify matched winner coordinates and absent defaults.",
            "interpretation_limits": [
                "This diagnostic was introduced after responses were inspected; it is not a registered metric or corrected score.",
                "A recognized concentration prefix does not establish solute basis, salt stoichiometry or composite identity.",
                "Unsupported strings remain unscorable; actual range inadmissibility remains a distinct measured outcome.",
                "Complete audited trial coverage does not establish measured C2/C3 comparisons when a required metric is missing.",
                "The diagnostic neither changes the registered prompts nor authorizes replacement trials.",
            ],
        },
    )
    seal_report(output, root / metadata["run_register"], root,
                metadata["prereg_commit"], metadata["run_register_sha256"])


def main() -> int:
    """Validate a complete frozen Codex account before diagnosing unit availability."""
    import yaml
    from run_program import check_frozen_protocol, trial_plan
    from run_codex_program import require_accounted_sessions, require_config_member, validated_runs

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
        raise ValueError("the unit compatibility audit is scoped to the Codex cohort")
    paths = config["paths"]
    commit = check_frozen_protocol(root, root / paths["protocol_inventory"],
                                   config["execution"]["requires_tag"])
    require_config_member(root, root / paths["protocol_inventory"], config_path)
    if ROOT.resolve() != root:
        check_frozen_protocol(ROOT, ROOT / paths["protocol_inventory"],
                              config["execution"]["requires_tag"])
    require_complete_report(report, root=root)
    metadata = read_json(report / "MANIFEST.json")["metadata"]
    register = root / paths["results"] / "run_register.jsonl"
    if metadata["prereg_commit"] != commit or metadata["run_register"] != str(register.relative_to(root)):
        raise ValueError("source report uses a different configuration or register")
    raw = [json.loads(line) for line in register.read_bytes().splitlines() if line.strip()]
    require_accounted_sessions(root, config, raw)
    runs = validated_runs(root, config, raw, commit)
    if audit_trial_inventory(trial_plan(config, "all"), runs)["status"] != "MEASURED":
        raise ValueError("the registered program inventory is incomplete")
    rules = yaml.safe_load((root / paths["d1_rules"]).read_text())
    reference = read_json(root / paths["reference"])
    surfaces = read_json(root / "provenance/prereg/response_surface_reference_v1.json")
    reference["indices"].update({key: value["normalized_contributions"]
                                 for key, value in surfaces["endpoints"].items()})
    write_audit(report, output, root, runs, reference, config["exclusions"], rules["molar_masses"])
    print(json.dumps({"status": "POST_HOC_DIAGNOSTIC", "output": str(output)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
