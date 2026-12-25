#!/usr/bin/env python3
"""List every field that differs between two folders of provenance manifests.

Purpose: say what a new build of the manifests, or a new set of deposit copies, changes. List items are
         matched by their identifier, so a moved record is not reported as a change.
Inputs:  two folders, each with the three round manifests and the campaign index.
Outputs: one line for each field that differs, on stdout. Nothing is written.
Serves:  the deposit candidate of 2026-12-04 (#1411). Date: 2026-12-04.
"""

from __future__ import annotations

import argparse
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import yaml

MANIFESTS = ("round0_manifest.yaml", "round1_manifest.yaml", "round2_manifest.yaml", "campaign_index.yaml")
IDENTIFIERS = ("entity_id", "activity_id", "agent_id", "gap_id", "claim_id", "environment_id", "id", "manifest_id")
ABSENT = "<absent>"


def by_identifier(items: list[Any]) -> dict[str, Any]:
    """The items by their identifier, or by position when they have none."""
    return {
        next((str(item[key]) for key in IDENTIFIERS if isinstance(item, dict) and key in item), str(number)): item
        for number, item in enumerate(items)
    }


def differences(old: Any, new: Any, where: str = "") -> Iterator[tuple[str, Any, Any]]:
    """(field, old value, new value) for every field that differs."""
    if isinstance(old, list) and isinstance(new, list):
        old, new = by_identifier(old), by_identifier(new)
    if isinstance(old, dict) and isinstance(new, dict):
        for key in sorted({*old, *new}, key=str):
            yield from differences(old.get(key, ABSENT), new.get(key, ABSENT), f"{where}/{key}")
    elif old != new:
        yield where, old, new


def main() -> int:
    """Print the differences."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("old", type=Path)
    parser.add_argument("new", type=Path)
    args = parser.parse_args()
    for name in MANIFESTS:
        old, new = (yaml.safe_load((folder / name).read_text(encoding="utf-8")) for folder in (args.old, args.new))
        for where, before, after in differences(old, new):
            print(f"{name}{where}: {str(before)[:150]} -> {str(after)[:150]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
