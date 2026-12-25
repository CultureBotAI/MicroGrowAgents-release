"""Review literal comment boundaries for Flang source evidence, #1457, 2026-10-19.

Inputs: current passive source-inspection helper and synthetic source-text fixtures.
Outputs: exclusive owned review JSON; no candidate execution, source build or network.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    helper = Path(__file__).with_name("inspect_flang_runtime_sources_20261019.py")
    spec = importlib.util.spec_from_file_location("reviewed_flang_sources", helper)
    if spec is None or spec.loader is None:
        raise RuntimeError("inspection helper cannot be loaded")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    fixtures = {
        "scope/header.h": b'#define GRANT "BSD-3-Clause"\n',
        "scope/source.cpp": b'const char *notice = "/* licence text */";\n',
    }
    results = []
    for name, raw in fixtures.items():
        record, _ = module.source_record(name, raw)
        results.append({"path": name, "input_sha256": hashlib.sha256(raw).hexdigest(),
                        "noncomment_correctly_unclassified": record["leading_comment"] is None})
    report = {"issue": 1457, "producer_sha256": hashlib.sha256(helper.read_bytes()).hexdigest(),
              "fixtures": results, "all_correct": all(row["noncomment_correctly_unclassified"] for row in results)}
    args.output.mkdir(parents=True, exist_ok=False)
    with (args.output / "review.json").open("x") as stream:
        stream.write(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps(report))
    return 0 if report["all_correct"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
