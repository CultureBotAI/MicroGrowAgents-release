#!/usr/bin/env python3
"""Prototype: mark unreleased files NOT_RELEASED in scratch copies of the deposit manifests.

Purpose: test the change proposed in #1776 before any code is written. In scratch copies
    of the four deposit copies, every entity marked IN_REPO whose path is in neither the
    built public tree nor the deposit candidate gets ``availability: NOT_RELEASED``; the
    pins between the copies are recomputed as the views script does. The verifier and the
    schema validation are then run on the result by hand (see the commands in the PR).
Inputs (read-only): --public-tree, --candidate, --views (the four deposit copies).
Outputs: the four rewritten copies under --output (must not exist), and a JSON summary on
    stdout: per file, how many entities were rewritten. No tracked file is touched.
Serves: #1776, #1777. Date: 2026-11-24. Run with the environment of the tree under test.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml

from microgrowagents.provenance.builder.orchestrator import render_yaml
from microgrowagents.provenance.manifest import canonical_manifest_sha256

ROUNDS = ("round0_manifest.yaml", "round1_manifest.yaml", "round2_manifest.yaml")
INDEX = "campaign_index.yaml"
VALUE = "NOT_RELEASED"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--public-tree", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--views", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True)  # refuses an existing destination

    members = {item["repository_path"]
               for item in json.loads(args.candidate.read_text())["payload_items"]}
    loaded = {name: yaml.safe_load((args.views / name).read_text()) for name in (*ROUNDS, INDEX)}
    before = {name: canonical_manifest_sha256(loaded[name]) for name in ROUNDS}
    after: dict[str, str] = {}
    summary: dict[str, dict[str, int]] = {}
    for name in (*ROUNDS, INDEX):
        structure = loaded[name]
        rewritten = 0
        for entity in structure.get("entities") or []:
            path = entity.get("path")
            if entity.get("availability") == "IN_REPO" and path and path not in members \
                    and not (args.public_tree / path).exists():
                entity["availability"] = VALUE
                rewritten += 1
        pins = structure.get("derived_from_manifests") if name in ROUNDS \
            else structure.get("round_manifests")
        repinned = 0
        for pin in pins or []:
            upstream = next((n for n in ROUNDS if before[n] == pin.get("sha256")), None)
            if upstream is None:
                raise ValueError(f"{name}: a pin matches no copy: {pin.get('manifest_id')}")
            pin["sha256"] = after[upstream]
            repinned += 1
        text = render_yaml(structure)
        (args.output / name).write_text(text)
        if name in ROUNDS:
            after[name] = canonical_manifest_sha256(yaml.safe_load(text))
        summary[name] = {"rewritten": rewritten, "pins_recomputed": repinned}
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
