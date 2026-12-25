"""Compare every recorded replay command's script digest under two copies of replay_code.py.

Purpose: show that the #2226 change (binding scripts read with `git show <hash>:<path>`)
leaves every other command's `code_sha256` unchanged, so no VERIFIED stamp moves.
Inputs: --module-a and --module-b, two paths to replay_code.py (for example main's and the
branch's); --root, the checkout whose scripts are hashed and whose
data/provenance/round{0,1,2}_manifest.yaml list the commands.
Outputs: stdout, one line per activity whose digest differs, then a count.
Serves PR for #2225/#2226, 2026-12-14. Reads only; loads each module from its file so the
installed package does not decide which copy runs.
"""
from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

import yaml


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # dataclasses resolve their module by name
    spec.loader.exec_module(module)
    return module


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--module-a", type=Path, required=True)
    parser.add_argument("--module-b", type=Path, required=True)
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    a = load(args.module_a, "replay_code_a")
    b = load(args.module_b, "replay_code_b")
    total = changed = 0
    for name in ("round0", "round1", "round2"):
        path = args.root / "data/provenance" / f"{name}_manifest.yaml"
        manifest = yaml.safe_load(path.read_text())
        for activity in manifest["activities"]:
            command = (activity.get("replay") or {}).get("command")
            if not command:
                continue
            total += 1
            first = a.command_code_sha256(command, args.root)
            second = b.command_code_sha256(command, args.root)
            if first != second:
                changed += 1
                print(f"{activity['activity_id']}: {first} -> {second}")
    print(f"{changed} of {total} replay commands changed digest")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
