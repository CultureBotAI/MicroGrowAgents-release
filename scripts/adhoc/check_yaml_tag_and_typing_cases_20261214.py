"""Check the YAML parsing cases raised by the second review of PR #2199.

Purpose: show how PyYAML's SafeLoader treats explicit tags, ``=`` value keys and
YAML 1.1 scalar forms, and scan real sidecar files for those features, so the
key-exclusion comparison's strict loader can refuse them without refusing a real file.
Inputs: zero or more YAML paths (``--scan``). Outputs: a printed report; nothing written.
Prints no values from the scanned files, only counts and tag names.
Serves: #2198 and the agy review of PR #2199. Date: 2026-12-14.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import yaml

CASES = {
    "value key under a float tag": "x: !!float {=: 600.0, extra: ignored}\n",
    "pairs with int vs bool": ("x: !!pairs [a: 1]\n", "x: !!pairs [a: true]\n"),
    "set drops values": ("x: !!set {a: null}\n", "x: !!set {a: mutated}\n"),
    "YAML 1.1 no vs false": ("x: false\n", "x: no\n"),
    "sexagesimal vs decimal": ("x: 600.0\n", "x: 10:00.0\n"),
    "timestamp offsets": ("x: 2026-07-31T12:00:00Z\n", "x: 2026-07-31T14:00:00+02:00\n"),
}


def show_cases() -> None:
    for name, case in CASES.items():
        if isinstance(case, str):
            print(f"{name}: {yaml.safe_load(case)!r}")
            continue
        first, second = (yaml.safe_load(text)["x"] for text in case)
        same_type = type(first) is type(second)
        print(f"{name}: equal={first == second} same_type={same_type} "
              f"same_repr={repr(first) == repr(second)}")


def scan(path: Path) -> None:
    tags: dict[str, int] = {}
    anchors = 0
    for event in yaml.parse(path.read_text(), Loader=yaml.SafeLoader):
        tag = getattr(event, "tag", None)
        if tag is not None:
            tags[tag] = tags.get(tag, 0) + 1
        if getattr(event, "anchor", None) is not None or isinstance(event, yaml.AliasEvent):
            anchors += 1
    leaf_types: dict[str, int] = {}

    def walk(node: object) -> None:
        if isinstance(node, dict):
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)
        else:
            leaf_types[type(node).__name__] = leaf_types.get(type(node).__name__, 0) + 1

    walk(yaml.safe_load(path.read_text()))
    print(f"{path.name} ({path.parent.name[-40:]}): explicit tags {tags or 'none'}, "
          f"anchors/aliases {anchors}, leaf types {dict(sorted(leaf_types.items()))}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Check YAML parsing cases for PR #2199.")
    parser.add_argument("--scan", nargs="*", type=Path, default=[])
    args = parser.parse_args()
    show_cases()
    for path in args.scan:
        scan(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
