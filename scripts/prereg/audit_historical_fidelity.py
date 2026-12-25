"""Retain historical target qualifications beside unchanged frozen concordance.

This separate reporting supplement preserves reference metadata omitted by the
frozen summary. It does not reconstruct missing history or replace any score.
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
from microgrowagents.provenance.llm_activity import LLMActivitySpec, verify_concordance


def _pinned_json(root: Path, pins: Mapping[str, str], relative: str) -> dict[str, Any]:
    """Read a contained historical input only when its frozen checksum matches."""
    path = (root / relative).resolve()
    if Path(relative).is_absolute() or not path.is_relative_to(root.resolve()) or not path.is_file():
        raise ValueError("frozen historical input path is absent or outside the root")
    payload = path.read_bytes()
    if hashlib.sha256(payload).hexdigest() != pins.get(relative):
        raise ValueError("frozen historical input checksum differs: " + relative)
    value = json.loads(payload)
    if not isinstance(value, dict):
        raise ValueError("frozen historical input must be an object")
    return value


def review_rows(
    root: Path, config: Mapping[str, Any], report: Path,
    runs: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Join pinned target metadata to recomputed, unchanged historical measurements."""
    if "historical_activities" not in config["paths"]:
        raise ValueError("this cohort has no historical activity inventory")
    members = read_json(root / config["paths"]["protocol_inventory"])["files"]
    pins = {member["path"]: member["sha256"] for member in members}
    if len(pins) != len(members):
        raise ValueError("duplicate frozen historical input inventory entry")
    definitions = _pinned_json(root, pins, config["paths"]["historical_activities"])["activities"]
    expected = {definition["key"] for definition in definitions}
    historical = read_json(report / "summary.json").get("historical", {})
    if not definitions or len(expected) != len(definitions) or set(historical) != expected:
        raise ValueError("historical activity inventory differs from the scored account")
    rows = []
    for definition in definitions:
        key = definition["key"]
        relative = definition["comparison_reference"]
        reference = _pinned_json(root, pins, relative)
        if not isinstance(reference.get("target_fidelity"), str) or not reference["target_fidelity"].strip():
            raise ValueError("historical comparison reference lacks target_fidelity")
        activity_register = report / "activity_registers" / (key + ".json")
        expected_register = {
            "activity_id": definition["activity_id"],
            "fidelity": definition["fidelity"],
            "runs": [dict(run) for run in runs if run.get("activity") == key],
        }
        if read_json(activity_register) != expected_register:
            raise ValueError("historical activity register differs from the audited cohort: " + key)
        spec = LLMActivitySpec(
            str(activity_register.resolve().relative_to(root.resolve())),
            relative,
            tuple(config["models"].values()),
            reference_sha256=pins[relative],
        )
        measured = {"fidelity": definition["fidelity"], **verify_concordance(spec, root)}
        if measured["status"] != "MEASURED" or historical[key] != measured:
            raise ValueError("historical measurement differs from the complete frozen account: " + key)
        rows.append({
            "activity": key,
            "activity_id": definition["activity_id"],
            "execution_fidelity": definition["fidelity"],
            "comparison_reference": relative,
            "comparison_reference_sha256": pins[relative],
            "comparison_reference_metadata": {name: value for name, value in reference.items() if name != "decisions"},
            "unchanged_measurement": measured,
        })
    return rows


def write_audit(
    report: Path, output: Path, root: Path, config: Mapping[str, Any],
    runs: Sequence[Mapping[str, Any]],
) -> None:
    """Seal a supplement joined to the CLI's native-audited runs and frozen inputs."""
    report, output, root = report.resolve(), output.resolve(), root.resolve()
    if (
        not report.is_relative_to(root)
        or not output.is_relative_to(root)
        or output.is_relative_to(report)
        or report.is_relative_to(output)
    ):
        raise ValueError("the supplement must use a separate directory inside the declared root")
    if output.exists():
        raise FileExistsError("retain the existing historical fidelity supplement")
    require_complete_report(report, root=root)
    manifest_sha = digest(report / "MANIFEST.json")
    metadata = read_json(report / "MANIFEST.json")["metadata"]
    rows = review_rows(root, config, report, runs)
    require_complete_report(report, root=root)
    if digest(report / "MANIFEST.json") != manifest_sha or review_rows(root, config, report, runs) != rows:
        raise ValueError("source report or historical inputs changed during fidelity reporting")
    output.mkdir(parents=True, exist_ok=False)
    write_json(output / "historical_fidelity.json", rows)
    write_json(output / "summary.json", {
        "status": "POST_HOC_FIDELITY_SUPPLEMENT",
        "review_issue": 899,
        "source_report": str(report.relative_to(root)),
        "source_report_manifest_sha256": manifest_sha,
        "diagnostic_code": "scripts/prereg/audit_historical_fidelity.py",
        "diagnostic_code_sha256": digest(Path(__file__)),
        "historical_activities": len(rows),
        "method": "Retain exact frozen comparison-reference metadata beside recomputed, unchanged concordance and missingness.",
        "interpretation_limits": [
            "This supplement was introduced after responses were inspected; it does not change targets, projections, denominators or original scores.",
            "Execution fidelity and comparison-target fidelity are separate qualifications; neither is established by a MEASURED completion label.",
            "An absent expected decision key remains missing; its contribution to the frozen concordance denominator is not independent evidence of substantive disagreement.",
            "Attested, deterministic-template and coarse-projection targets do not establish exact historical model-decision or full-report equivalence.",
            "Source-attribution fields are preserved as registered metadata; this supplement does not independently recover or verify the historical source beyond the pinned reference.",
        ],
    })
    seal_report(output, root / metadata["run_register"], root,
                metadata["prereg_commit"], metadata["run_register_sha256"])


def main() -> int:
    """Re-audit the complete frozen Codex account before supplementing its report."""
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
    report, output = (root / args.report).resolve(), (root / args.output).resolve()
    config = yaml.safe_load(config_path.read_text())
    if config["execution"]["harness"] != "Codex CLI":
        raise ValueError("the historical fidelity supplement is scoped to the Codex cohort")
    paths = config["paths"]
    commit = check_frozen_protocol(root, root / paths["protocol_inventory"], config["execution"]["requires_tag"])
    require_config_member(root, root / paths["protocol_inventory"], config_path)
    if ROOT.resolve() != root:
        check_frozen_protocol(ROOT, ROOT / paths["protocol_inventory"], config["execution"]["requires_tag"])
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
    write_audit(report, output, root, config, runs)
    print(json.dumps({"status": "POST_HOC_FIDELITY_SUPPLEMENT", "output": str(output)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
