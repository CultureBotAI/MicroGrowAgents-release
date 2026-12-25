#!/usr/bin/env python3
"""Probe plain-file schema/reader agreement for #1462 on 2026-10-19.

Inputs: the local notice assembler and synthetic text. Outputs: a new local proof
directory with recipe and JSON result. No retained candidate code is executed.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
from typing import Any


def run(output: Path) -> dict[str, Any]:
    """Preserve a minimal plain-file recipe accepted by the validator."""
    helper = Path(__file__).with_name("assemble_notice_collection_1462.py")
    spec = importlib.util.spec_from_file_location("reviewed_notice_assembler", helper)
    if spec is None or spec.loader is None:
        raise ValueError("Assembler unavailable")
    module: Any = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    output.mkdir(parents=True, exist_ok=False)
    payload = b"Synthetic exact notice\n"
    source = output / "NOTICE.txt"
    source.write_bytes(payload)
    checksum = hashlib.sha256(payload).hexdigest()
    recipe = {
        "schema_version": 1, "issue": 1462, "status": "draft", "approval": "pending",
        "delivery_route": "undecided", "incorporation_complete": False,
        "artifacts": [{"id": "wheel", "package": "example", "version": "1", "platform": "linux", "filename": "example.whl", "sha256": "0" * 64}],
        "sources": [{"id": "source", "kind": "file", "filename": source.name, "sha256": checksum}],
        "materials": [{"id": "notice", "output": "notices/NOTICE.txt", "source_id": "source", "member_sha256": checksum, "selection": {"kind": "whole"}, "sha256": checksum, "bytes": len(payload)}],
        "components": [{"id": "example", "artifact_ids": ["wheel"], "material_ids": ["notice"], "evidence_locators": ["synthetic fixture"], "applicability": "proposed", "open_actions": ["review"]}],
    }
    recipe_path = output / "recipe.json"
    recipe_path.write_text(json.dumps(recipe, indent=2) + "\n")
    result: dict[str, Any] = {
        "issue": 1462,
        "reviewed_helper_sha256": hashlib.sha256(helper.read_bytes()).hexdigest(),
        "review_helper_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "candidate_executed": False,
        "network_performed": False,
    }
    module.read_recipe(recipe_path)
    result["recipe_accepted"] = True
    try:
        module.assemble(recipe_path, output / "collection", {"source": source})
        result["assembled"] = True
        result["verification"] = module.verify(recipe_path, output / "collection", {})
    except (KeyError, ValueError, OSError) as exc:
        result["assembled"] = False
        result["error_type"] = type(exc).__name__
        result["error"] = str(exc)
    result["collection_created"] = (output / "collection").exists()
    (output / "review.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return result


def main() -> None:
    """Run the preserved synthetic probe in an exclusively new directory."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.output), sort_keys=True))


if __name__ == "__main__":
    main()
