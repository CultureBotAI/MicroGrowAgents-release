#!/usr/bin/env python3
"""Review prerequisite/link-argument distinction for #1457, 2026-10-19.

Inputs: repository lineage fixture and retained lineage JSON outputs, read-only.
Outputs: new owned fixture directories and an exclusive review JSON receipt.
This executes repository inspection code only; no candidate native code or builds.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shlex
from typing import Any


def load(path: Path, name: str) -> Any:
    """Import a repository test helper without changing the search path."""
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ValueError("Cannot load retained repository helper")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--lineage", type=Path, action="append", default=[])
    args = parser.parse_args()
    args.output = args.output.resolve()
    args.output.mkdir(parents=True, exist_ok=False)
    repo = Path(__file__).resolve().parents[2]
    fixtures = load(repo / "tests/test_linux_link_lineage.py", "lineage_review_fixtures")
    results: dict[str, Any] = {"helper_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    for name, old, new in (
        ("implicit-only-archive", " | pkg/lib.a\n", " | pkg/lib.a pkg/unused.a\n"),
        ("argument-only-archive", " LINK_ARGS = -shared pkg/lib.a\n", " LINK_ARGS = -shared pkg/lib.a pkg/unused.a\n"),
        ("rpath-option-is-not-an-input", " LINK_ARGS = -shared pkg/lib.a\n", " LINK_ARGS = -shared pkg/lib.a -Wl,-rpath,pkg/unused.a\n"),
    ):
        scenario = args.output / name
        scenario.mkdir()
        retained, ledgers = fixtures.make_join_fixture(scenario)
        ninja = retained / "numpy-build/build.ninja"
        original = ninja.read_text()
        if original.count(old) != 1:
            raise ValueError("Fixture mutation is not unique")
        ninja.write_text(original.replace(old, new))
        ledger_path = ledgers / "numpy-linux.json"
        ledger = json.loads(ledger_path.read_bytes())
        for record in ledger["build_receipt"]["historical_record_hashes"]:
            if record["path"] == "numpy-build/build.ninja":
                record["sha256"] = fixtures.audit.hash_file(ninja)
        ledger_path.write_text(json.dumps(ledger))
        try:
            joined = fixtures.audit.join_package(retained, ledgers, "numpy", scenario / "joined")
            results[name] = {
                "accepted": True,
                "target": joined["shared_targets"]["pkg/module.so"],
                "outside_final_inputs": joined["compiled_objects_outside_final_shared_inputs"],
            }
        except ValueError as error:
            results[name] = {"accepted": False, "error": str(error)}
    results["retained_target_comparisons"] = []
    for path in args.lineage:
        data = json.loads(path.read_bytes())
        differences = []
        for name, target in data["shared_targets"].items():
            arguments = target.get("verified_link_recipe", {}).get("link_args")
            if arguments is None:
                arguments = shlex.split(target.get("link_args") or "")
            argument_archives = sorted(token for token in arguments if token.endswith(".a") and not token.startswith("/"))
            prerequisites = sorted(target["submitted_static_archives"])
            if argument_archives != prerequisites:
                differences.append({"target": name, "argument_archives": argument_archives,
                                    "prerequisite_archives": prerequisites})
        results["retained_target_comparisons"].append({
            "path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "package": data["package"], "differences": differences,
            "scope": "Literal relative .a arguments only; no general linker-command interpretation",
        })
    with (args.output / "review.json").open("x") as stream:
        json.dump(results, stream, indent=2)
        stream.write("\n")
    print(json.dumps({name: results[name]["accepted"] for name in (
        "implicit-only-archive", "argument-only-archive", "rpath-option-is-not-an-input")}, indent=2))


if __name__ == "__main__":
    main()
