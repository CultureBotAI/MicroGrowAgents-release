"""Register a complete scored prospective account, preserving generative boundaries."""

from __future__ import annotations

import argparse
import json
import re
import shlex
from pathlib import Path
from typing import Any

from score_program import (
    ROOT,
    audit_trial_inventory,
    claude_open_slots,
    is_claude_cohort,
    read_json,
    write_json,
)
from microgrowagents.analysis.agentic_evidence import digest, verify_bundle


def require_complete_report(
    report: Path, *, root: Path = ROOT, accept_unresolved: bool = False
) -> dict[str, Any]:
    """Refuse to describe unfinished sampling as a completed program account.

    With ``accept_unresolved`` (Claude cohorts), a report whose sampling has ended but
    whose required comparisons are not all measured (status UNRESOLVED) is accepted and
    registered as unresolved, never as measured.
    """
    summary = read_json(report / "summary.json")
    allowed = ("MEASURED", "UNRESOLVED") if accept_unresolved else ("MEASURED",)
    if summary.get("status") not in allowed:
        raise ValueError("prospective program report is incomplete")
    if not (report / "MANIFEST.json").is_file():
        raise ValueError("report snapshot inventory is absent")
    problems = verify_bundle(report)
    if problems:
        raise ValueError("report snapshot drift: " + "; ".join(problems))
    metadata = read_json(report / "MANIFEST.json")["metadata"]
    register = root / metadata["run_register"]
    if (
        not register.resolve().is_relative_to(root.resolve())
        or not register.is_file()
        or digest(register) != metadata["run_register_sha256"]
    ):
        raise ValueError("report snapshot does not match the current run register")
    return summary


def program_groups(
    config: dict[str, Any], runs: list[dict[str, Any]]
) -> tuple[list[tuple[str, list[dict[str, Any]]]], list[dict[str, Any]]]:
    """Include only the activity groups declared for this registered cohort."""
    from run_program import registered_phases

    phases = registered_phases(config)
    if any(run["phase"] not in phases for run in runs):
        raise ValueError("response phase is outside the registered cohort")
    groups = [
        ("ladder_" + arm, [run for run in runs if run["phase"] == "ladder" and run["arm"] == arm])
        for arm in ["L0", "L1", "L2", "L3"]
    ] if "ladder" in phases else []
    if "fault" in phases:
        groups.append(("fault_trials", [run for run in runs if run["phase"] == "fault"]))
    definitions = (
        read_json(ROOT / config["paths"]["historical_activities"])["activities"]
        if "historical" in phases else []
    )
    groups.extend(
        (row["key"], [run for run in runs if run.get("activity") == row["key"]])
        for row in definitions
    )
    return groups, definitions


def verify_activation_receipts(
    config: dict[str, Any], runs: list[dict[str, Any]], commit: str
) -> list[dict[str, Any]]:
    """Check the zero-call activation receipt of each attempted block of a Claude cohort.

    Every execution-sequence block of this cohort that has an attempt needs
    ``<results>/activation/block-<order>.json``. It is checked by the launcher's own
    ``check_activation_receipt``, the check the launcher applies before every session
    (#1351, #1357), which also requires the receipt to have been recorded no later than
    the block's first attempt started. A block with no attempt has nothing to attest,
    but a receipt present for it is checked too. Returns the receipts' paths and sha256
    for the registration.
    """
    from run_claude_program import check_activation_receipt

    policy = read_json(ROOT / config["paths"]["runtime_policy"])
    blocks = {block["order"]: block for block in config["execution_sequence"]["blocks"]}
    receipts = []
    for order, block in sorted(blocks.items()):
        if block["cohort"] != config["prereg_id"]:
            continue
        path = ROOT / config["paths"]["results"] / "activation" / f"block-{order}.json"
        attempts = [run for run in runs if run["model_group"] == block["model_group"]]
        if not path.is_file():
            if attempts:
                raise ValueError(f"activation receipt missing for sequence block {order}: "
                                 f"{path.relative_to(ROOT)}")
            continue
        receipt = read_json(path)
        check_activation_receipt(config, block, receipt, commit, policy, root=ROOT, runs=runs)
        receipts.append({"block_order": order, "path": str(path.relative_to(ROOT)),
                         "sha256": digest(path)})
    return receipts


def program_destinations(config: dict[str, Any]) -> tuple[Path, Path]:
    """Keep a separately registered follow-up out of the original account files."""
    return (
        ROOT / config["paths"].get("program_manifest", "data/provenance/agentic_program_manifest.yaml"),
        ROOT / config["paths"].get("registration", "provenance/agentic_program_runs.json"),
    )


def program_identifier(config: dict[str, Any], kind: str, name: str) -> str:
    """Give separately registered activities and entities distinct identities."""
    from run_program import registered_phases

    namespace = config.get("provenance_namespace", "agentic")
    if (
        not isinstance(namespace, str)
        or re.fullmatch(r"[a-z][a-z0-9_]*", namespace) is None
        or (
            registered_phases(config) != ("ladder", "fault", "historical")
            and namespace == "agentic"
        )
    ):
        raise ValueError("follow-up provenance_namespace must be valid and distinct from agentic")
    if kind not in {"act", "ent"}:
        raise ValueError("program identifier kind must be act or ent")
    return f"{kind}:{namespace}_{name}"


def main() -> int:
    import yaml
    from microgrowagents.provenance.builder.assembly import assemble
    from microgrowagents.provenance.builder.runtime import activity, common_agents, entity, replay
    from run_program import check_frozen_protocol, registered_phases, trial_plan, validated_runs
    from run_codex_program import require_config_member

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config", type=Path, default=ROOT / "provenance/prereg/agentic_prereg_v1.yaml"
    )
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument(
        "--manifest", type=Path
    )
    parser.add_argument(
        "--registration", type=Path
    )
    args = parser.parse_args()
    report = args.report.resolve()
    config = yaml.safe_load(args.config.read_text())
    claude = is_claude_cohort(config)
    summary = require_complete_report(report, root=ROOT, accept_unresolved=claude)
    phases = registered_phases(config)
    manifest_path, registration_path = program_destinations(config)
    args.manifest = args.manifest or manifest_path
    args.registration = args.registration or registration_path
    harness = config["execution"]["harness"]
    if harness == "Codex CLI":
        from run_codex_program import validated_runs

        provider = "OpenAI"
    elif harness == "Claude Code CLI":
        if is_claude_cohort(config):
            from run_claude_program import validated_runs
        provider = "Anthropic"
    else:
        raise ValueError("unregistered execution harness")
    commit = check_frozen_protocol(
        ROOT,
        ROOT / config["paths"]["protocol_inventory"],
        config["execution"]["requires_tag"],
    )
    require_config_member(ROOT, ROOT / config["paths"]["protocol_inventory"], args.config)
    if read_json(report / "MANIFEST.json")["metadata"]["prereg_commit"] != commit:
        raise ValueError("report snapshot uses a different preregistration commit")
    if args.registration.exists() or args.manifest.exists():
        raise FileExistsError(
            "retain the existing registration; choose new destinations for an amended account"
        )
    activities, entities = [], []
    agents = [row for row in common_agents() if row["agent_id"] != "agent:claude_code"]
    agents.extend(
        {
            "agent_id": "agent:program_" + group,
            "agent_type": "LANGUAGE_MODEL",
            "name": model,
            "provider": provider,
            "model_id": model,
            "interface": harness,
            "description": "Registered model identity verified against each retained native session.",
            "acted_on_behalf_of": "agent:analyst",
        }
        for group, model in config["models"].items()
    )
    specs = {}
    inputs = []
    for name, path in [
        ("protocol", ROOT / config["paths"]["protocol_inventory"]),
        ("evidence", ROOT / config["paths"]["evidence"] / "MANIFEST.json"),
    ]:
        key = program_identifier(config, "ent", name)
        inputs.append(key)
        entities.append(
            entity(
                key,
                "Prospective program " + name,
                "CONFIG",
                path=str(path.relative_to(ROOT)),
                frozen=True,
                freeze_rationale="Pinned by the preregistration commit " + commit,
                retention_tier="ARCHIVAL",
            )
        )
    register_path = ROOT / config["paths"]["results"] / "run_register.jsonl"
    if read_json(report / "MANIFEST.json")["metadata"]["run_register"] != str(
        register_path.relative_to(ROOT)
    ):
        raise ValueError("report snapshot uses a different run register")
    runs = [json.loads(line) for line in register_path.read_text().splitlines() if line.strip()]
    if harness == "Codex CLI" or is_claude_cohort(config):
        from run_codex_program import require_accounted_sessions

        require_accounted_sessions(ROOT, config, runs)
    runs = validated_runs(ROOT, config, runs, commit)
    coverage = audit_trial_inventory(trial_plan(config, "all"), runs)
    receipts: list[dict[str, Any]] = []
    activations: list[str] = []
    if claude:
        # A Claude account may end unresolved (a refusal or another terminal record, or an
        # unscorable comparison), but never while the launcher could still attempt a slot.
        open_slots = claude_open_slots(config, runs)
        if open_slots:
            raise ValueError(f"prospective sampling is still open: {len(open_slots)} slots "
                             "could still be attempted")
        if summary["status"] == "MEASURED" and coverage["status"] != "MEASURED":
            raise ValueError("a MEASURED report needs every registered slot VALID")
        receipts = verify_activation_receipts(config, runs, commit)
        for receipt in receipts:
            key = program_identifier(config, "ent", f"activation_block_{receipt['block_order']}")
            activations.append(key)
            entities.append(
                entity(
                    key,
                    f"Activation receipt of execution-sequence block {receipt['block_order']}",
                    "LOG",
                    path=receipt["path"],
                    frozen=True,
                    freeze_rationale="Zero-call activation receipt, verified against the tag "
                    "commit and pinned binary at registration",
                    retention_tier="ARCHIVAL",
                )
            )
    elif coverage["status"] != "MEASURED":
        raise ValueError("prospective trial inventory is incomplete")
    groups, definitions = program_groups(config, runs)
    for key, group in groups:
        aid = program_identifier(config, "act", key)
        generated = []
        for run in group:
            # Every output, including failed attempts, remains addressable. The
            # manifest stores paths/hashes, never transcript or output payloads.
            for index, (path, sha) in enumerate(sorted(run.get("artifacts", {}).items())):
                if digest(ROOT / path) != sha:
                    raise ValueError("run artifact drift: " + path)
                eid = program_identifier(config, "ent", f"{run['run_id'].replace('-', '_')}_{index}")
                generated.append(eid)
                entities.append(
                    entity(
                        eid,
                        f"Prospective {key} run artifact {index}",
                        "REPORT",
                        path=path,
                        generated_by=aid,
                        frozen=True,
                        freeze_rationale="Observed run bytes; all attempts retained",
                        retention_tier="ARCHIVAL",
                    )
                )
        node = activity(
            aid,
            "Prospective " + key,
            "RECOMMENDATION_GENERATION",
            "NONDETERMINISTIC_GENERATIVE",
            used=(inputs[:1] if key == "ladder_L0" else inputs) + activations,
            generated=generated,
            was_associated_with=sorted({"agent:program_" + run["model_group"] for run in group}),
            nondeterminism={
                "kind": "LLM_GENERATION",
                "description": "Independent sessions with the pinned model IDs and fixed prompts; includes retained failed attempts.",
                "verification_strategy": "Recompute decision metrics from hashed outputs and actual model/tool logs. No model is invoked during verification.",
                "frozen_outputs": generated,
                "downstream_determinism_restored": True,
            },
        )
        definition = next((row for row in definitions if row["key"] == key), None)
        if definition:
            input_id = program_identifier(config, "ent", "inputs_" + key)
            entities.append(
                entity(
                    input_id,
                    "Pinned historical-task inputs " + key,
                    "CONFIG",
                    path=definition["bundle"] + "/MANIFEST.json",
                    frozen=True,
                    freeze_rationale=definition["fidelity"],
                    retention_tier="ARCHIVAL",
                )
            )
            node["used"] = [inputs[0], input_id]
            spec = {
                "run_register": str(
                    (report / "activity_registers" / (key + ".json")).relative_to(ROOT)
                ),
                "comparison_reference": definition["comparison_reference"],
                "reference_sha256": digest(ROOT / definition["comparison_reference"]),
                "comparison_method": "DECISION_CONCORDANCE",
                "models": list(config["models"].values()),
                "minimum_runs_per_model": 5,
                "preregistration_ref": config["execution"]["requires_tag"] + "@" + commit,
                "prompt_ref": definition["prompt"],
                "prompt_sha256": definition["prompt_sha256"],
                "fidelity": definition["fidelity"],
            }
            node["llm_activity"] = spec
            specs[definition["activity_id"]] = spec
        activities.append(node)
    control_path = str((report / "deterministic.json").relative_to(ROOT))
    control_entity = program_identifier(config, "ent", "controls")
    control_activity = program_identifier(config, "act", "controls")
    entities.append(
        entity(
            control_entity,
            "D0, D1, and historical reference scores",
            "REPORT",
            path=control_path,
            generated_by=control_activity,
        )
    )
    activities.append(
        activity(
            control_activity,
            "Evaluate frozen deterministic controls",
            "STATISTICAL_ANALYSIS",
            "DETERMINISTIC",
            used=inputs,
            generated=[control_entity],
            replay=replay(
                "uv run python scripts/prereg/replay_controls.py --output "
                + shlex.quote(control_path),
                "env:mga_current_2026_07",
                expected_outputs=[control_entity],
                comparison_method="BYTEWISE",
            ),
        )
    )
    for filename in [
        "MANIFEST.json",
        "summary.json",
        "trace_audit.json",
        "ladder_runs.json",
        "fault_runs.json",
        "ladder_table.tsv",
    ]:
        entities.append(
            entity(
                program_identifier(config, "ent", "report_" + filename.replace(".", "_")),
                "Scored program " + filename,
                "REPORT",
                path=str((report / filename).relative_to(ROOT)),
                frozen=True,
                freeze_rationale="Scored snapshot; referenced run artifacts are individually hashed",
                retention_tier="ARCHIVAL",
            )
        )
    manifest = assemble(
        manifest_id="microgrow:" + config["prereg_id"],
        round_id=config["prereg_id"],
        round_meta={
            "round_id": config["prereg_id"],
            "summary": "Prospective evaluation account linked to DBTL0/1/2, with no new wet-lab execution.",
        },
        agents=agents,
        entities=entities,
        activities=activities,
        modalities=[],
        corrections=[],
        claims=[],
        gaps=[],
        derived_from=None,
        statement="Prospective model responses are frozen boundary outputs. Control computations are replayable; concordance is measured separately from deterministic replay.",
    )
    require_complete_report(report, root=ROOT, accept_unresolved=claude)
    args.manifest.parent.mkdir(parents=True, exist_ok=True)
    args.manifest.write_text(yaml.safe_dump(manifest, sort_keys=False, allow_unicode=True))
    write_json(
        args.registration,
        {
            **({"registered_phases": list(phases)} if "registered_phases" in config else {}),
            **({"provenance_namespace": config["provenance_namespace"]}
               if "provenance_namespace" in config else {}),
            "cohort": config["prereg_id"],
            "configuration": str(args.config.resolve().relative_to(ROOT.resolve())),
            "harness": harness,
            "prereg_commit": commit,
            "report": str(report.relative_to(ROOT)),
            "report_sha256": digest(report / "summary.json"),
            "activities": specs,
            "program_manifest": str(args.manifest.relative_to(ROOT)),
            "program_manifest_sha256": digest(args.manifest),
            # A Claude account is registered with its completeness: an UNRESOLVED one keeps
            # its unresolved comparisons and is never presented as measured.
            **({
                "status": summary["status"],
                "models": config["models"],
                "all_required_comparisons_measured":
                    summary["all_required_comparisons_measured"],
                "unresolved_required_comparisons": summary["unresolved_required_comparisons"],
                "terminal_measurement_disposition":
                    summary["terminal_measurement_disposition"],
                "activation_receipts": receipts,
            } if claude else {}),
        },
    )
    print(f"Registered {len(groups)} prospective activity groups and deterministic controls")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
