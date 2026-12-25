"""Compare two modality sidecars key by key, printing key names only (never values).

Purpose: test whether a "compare with declared keys left out" rule would verify the
round-2 sidecars that stopped re-rendering byte-identical after #2089 (MGA #2198), and
which key list it needs (the private-sidecar redacted_keys, or a wider list).
Inputs: two YAML files (recorded July file, current render) and optional --exclude keys
in dotted form (e.g. wavelength_evidence.basis).
Output: to stdout, the differing dotted keys, and whether the files are equal once the
excluded keys are dropped. Values are not printed (they may carry attribution text).
Date: 2026-12-13. Committed with the #2198 fix, whose replay rule declares the wider
list (both keys) that this check showed the Nd sidecar needs.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import yaml


def flatten(node: object, prefix: str = "") -> dict[str, object]:
    """Flatten nested mappings to dotted keys; lists stay as leaf values."""
    if isinstance(node, dict):
        out: dict[str, object] = {}
        for key, value in node.items():
            out.update(flatten(value, f"{prefix}{key}." if prefix or key else ""))
        return out if out else {prefix.rstrip("."): node}
    return {prefix.rstrip("."): node}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("recorded", type=Path)
    ap.add_argument("render", type=Path)
    ap.add_argument("--exclude", nargs="*", default=[])
    args = ap.parse_args()
    a = flatten(yaml.safe_load(args.recorded.read_text()))
    b = flatten(yaml.safe_load(args.render.read_text()))
    differing = sorted(k for k in a.keys() | b.keys() if a.get(k, object()) != b.get(k, object()))
    only_a = sorted(a.keys() - b.keys())
    only_b = sorted(b.keys() - a.keys())
    print("differing keys:", differing or "none")
    print("only in recorded:", only_a or "none", "| only in render:", only_b or "none")
    remaining = [k for k in differing if k not in set(args.exclude)]
    print("excluded:", args.exclude or "none")
    print("equal after exclusion:", not remaining, "| still differing:", remaining or "none")
    return 0 if not remaining else 1


if __name__ == "__main__":
    raise SystemExit(main())
