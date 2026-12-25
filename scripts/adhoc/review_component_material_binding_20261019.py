"""Probe the #1462 matrix derivation boundary; 2026-10-19.

Inputs: reviewed producer, pinned source bindings and retained matrix packet.
Outputs: new owned scratch packets and review.json with mutation refusals.
No source-input changes, network access or candidate execution.
"""

from __future__ import annotations

import argparse
import copy
import json
import shutil
from pathlib import Path
from typing import Any, Callable

import build_component_material_matrix_20261019 as matrix


def refusal(action: Callable[[], Any]) -> dict[str, Any]:
    """Record a real refusal while preserving unexpected exceptions."""
    try:
        action()
    except (ValueError, OSError) as error:
        return {"refused": True, "error": str(error)}
    return {"refused": False}


def main() -> int:
    """Compare coordinated packet mutations with an independent fresh derivation."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--bindings", type=Path, required=True)
    parser.add_argument("--packet", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--previous-logical-matrix", type=Path)
    args = parser.parse_args()
    args.repo = args.repo.absolute()
    args.output = args.output.absolute()
    matrix.output_scope(args.repo, args.output)
    if args.output.exists():
        raise FileExistsError(args.output)
    original = {
        path.relative_to(args.packet).as_posix(): matrix.sha(path.read_bytes())
        for path in args.packet.rglob("*") if path.is_file()
    }
    expected = matrix.build_matrix(matrix.Inputs(args.repo, args.bindings))
    matrix.verify_packet(args.packet, expected)
    reconstructed = matrix.read_packet_matrix(args.packet)
    if reconstructed != expected:
        raise ValueError("shards differ from independently derived logical matrix")
    previous_comparison = None
    if args.previous_logical_matrix:
        previous_bytes = args.previous_logical_matrix.read_bytes()
        previous = matrix.read_json(previous_bytes)
        previous_generator = previous["generator_sha256"]
        previous["generator_sha256"] = expected["generator_sha256"]
        if previous != expected:
            raise ValueError("logical content changed beyond generator identity")
        previous_comparison = {
            "previous_logical_matrix_sha256": matrix.sha(previous_bytes),
            "previous_generator_sha256": previous_generator,
            "logical_fields_identical_except_generator": True,
        }
    args.output.mkdir(parents=True)
    cases: dict[str, dict[str, Any]] = {}
    for name in (
        "forged_summary",
        "elected_license",
        "promoted_host_role",
        "cross_platform_material",
        "missing_component",
        "duplicate_native_member",
        "missing_notice_component",
    ):
        forged = copy.deepcopy(expected)
        if name == "forged_summary":
            forged["coverage"]["component_binding_unresolved"] = 0
        elif name == "elected_license":
            forged["components"][0]["elected_license"] = "GPL-3.0-only"
            forged["approval"] = "approved"
        elif name == "promoted_host_role":
            candidate = next(
                row for row in forged["components"]
                if "host-" in json.dumps(row.get("target_scope"))
            )
            candidate["target_scope"] = {
                "aarch64-apple-darwin": {"roles": ["target-library"]}
            }
        elif name == "cross_platform_material":
            candidate = next(
                row for row in forged["materials"]
                if row["artifact_ids"]
                and all(matrix.LINUX in value for value in row["artifact_ids"])
            )
            candidate["artifact_ids"] = [
                value.replace(matrix.LINUX, matrix.MACOS)
                for value in candidate["artifact_ids"]
            ]
        elif name == "missing_component":
            forged["components"].pop()
        elif name == "duplicate_native_member":
            forged["artifacts"][0]["native_members"].append(
                copy.deepcopy(forged["artifacts"][0]["native_members"][0])
            )
        else:
            forged["notice_components"].pop()
        destination = args.output / name
        # Recompute both the summary and self-receipt: fresh source derivation
        # must reject even a coordinated, internally consistent forgery.
        matrix.write_packet(destination, forged)
        cases[name] = refusal(lambda: matrix.verify_packet(destination, expected))
    for name in ("false_receipt_scope", "receipt_symlink"):
        destination = args.output / name
        shutil.copytree(args.packet, destination)
        receipt_path = destination / "receipt.json"
        if name == "false_receipt_scope":
            receipt = matrix.read_json(receipt_path.read_bytes())
            receipt["all_bound_inputs_rechecked"] = False
            receipt_path.write_bytes(matrix.json_bytes(receipt))
        else:
            outside = args.output / "outside-packet-receipt.json"
            receipt_path.rename(outside)
            receipt_path.symlink_to(outside.resolve())
        cases[name] = refusal(lambda: matrix.verify_packet(destination, expected))

    shard_read_cases: dict[str, dict[str, Any]] = {}
    for name in (
        "missing_shard", "truncated_shard", "duplicate_shard",
        "traversal_shard", "symlink_shard",
    ):
        destination = args.output / name
        shutil.copytree(args.packet, destination)
        index_path = destination / "matrix.json"
        index = matrix.read_json(index_path.read_bytes())
        field = next(value for value in index["fields"].values() if value.get("shards"))
        descriptor = field["shards"][0]
        target_shard = destination / descriptor["path"]
        if name == "missing_shard":
            target_shard.unlink()
        elif name == "truncated_shard":
            target_shard.write_bytes(target_shard.read_bytes()[:-1])
        elif name == "duplicate_shard":
            field["shards"].append(copy.deepcopy(descriptor))
        elif name == "traversal_shard":
            descriptor["path"] = "../outside.json"
        else:
            outside = args.output / "outside-packet-shard.json"
            target_shard.rename(outside)
            target_shard.symlink_to(outside.resolve())
        index_path.write_bytes(matrix.json_bytes(index))
        cases[name] = refusal(lambda: matrix.verify_packet(destination, expected))
        shard_read_cases[name] = refusal(lambda: matrix.read_packet_matrix(destination))

    # The intentionally narrow requirements binding may tolerate unrelated
    # progress pointers, but must reject a changed requirement disposition.
    requirements = args.output / "requirements.json"
    value: dict[str, Any] = {
        "requirements": copy.deepcopy(expected["open_requirements"]),
        "followup_records": {},
    }
    requirements.write_bytes(matrix.json_bytes(value))
    binding = {
        **expected["requirements_field_binding"],
        "path": requirements.relative_to(args.repo).as_posix(),
    }
    matrix.verify_field(args.repo, binding)
    value["followup_records"] = {"review_probe": "additional-context"}
    requirements.write_bytes(matrix.json_bytes(value))
    matrix.verify_field(args.repo, binding)
    value["requirements"][0]["status"] = "closed"
    requirements.write_bytes(matrix.json_bytes(value))
    cases["altered_requirement"] = refusal(
        lambda: matrix.verify_field(args.repo, binding)
    )
    target = args.output / "output-target"
    target.mkdir()
    link = args.output / "output-link"
    link.symlink_to(target.resolve(), target_is_directory=True)
    cases["output_symlink"] = refusal(
        lambda: matrix.write_packet(link / "child", expected)
    )
    cases["output_symlink"]["no_target_child"] = not (target / "child").exists()
    source_unchanged = all(
        matrix.sha((args.packet / name).read_bytes()) == digest
        for name, digest in original.items()
    )
    report = {
        "issue": 1462,
        "producer_sha256": matrix.sha(Path(matrix.__file__).read_bytes()),
        "review_helper_sha256": matrix.sha(Path(__file__).read_bytes()),
        "input_bindings_sha256": matrix.sha(args.bindings.read_bytes()),
        "source_packet_hashes": original,
        "source_packet_unchanged": source_unchanged,
        "all_packet_files_within_1mib": all(
            (args.packet / name).stat().st_size <= 1024 * 1024 for name in original
        ),
        "previous_logical_comparison": previous_comparison,
        "shard_reader_cases": shard_read_cases,
        "unrelated_requirement_context_accepted": True,
        "cases": cases,
    }
    (args.output / "review.json").write_bytes(matrix.json_bytes(report))
    print(json.dumps({name: row["refused"] for name, row in cases.items()}, sort_keys=True))
    return 0 if source_unchanged and report["all_packet_files_within_1mib"] and all(
        row["refused"] for row in cases.values()
    ) and all(row["refused"] for row in shard_read_cases.values()
    ) and cases["output_symlink"]["no_target_child"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
