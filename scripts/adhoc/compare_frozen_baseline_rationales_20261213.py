"""List frozen entities whose baseline freeze_rationale differs from the built manifests'.

Purpose: #2145 and #2146. ``verify_frozen_baseline.py --update`` keeps an unchanged entry
byte for byte, rationale included, so a rationale the builder later corrects stays stale in
``frozen_baseline.json``. This script shows every such difference, so a rationale-only
edit of the baseline can be scoped to what actually drifted.

Every frozen manifest row that has a repository path (the rows the baseline pins, as
``frozen_entities_from_manifests`` selects them) is compared with the baseline entry of the
same id, so an id that recurs across rounds is checked once per round (#2152). Ids on one
side only are reported apart from rationale drift: a manifest-only id needs a pin, not a
text edit, and a baseline-only id is listed even when it has no rationale (#2153). An id
listed ONLY IN BASELINE has no frozen manifest row with a path; it may still appear in
the manifests as an external record (#2172). A missing rationale counts as "" on both
sides, as ``frozen_entities_from_manifests`` does.

Inputs: ``frozen_baseline.json`` and the manifests under ``data/provenance/`` (run
``just build-provenance-manifest`` first). Read only; writes nothing.
Output: the differences on stdout. Exit 0 when the two sides agree, 1 when anything
differs, 2 when the baseline or a manifest is missing or cannot be read or parsed, so nothing was
compared (#2155, #2171).
Tests: tests/test_scripts/test_compare_frozen_baseline_rationales_2145.py.
Date: 2026-12-13.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from verify_frozen_baseline import frozen_entities_from_manifests  # noqa: E402


def classify(baseline: dict[str, dict[str, Any]], rows: list[dict[str, Any]]) -> dict[str, list[Any]]:
    """Sort the two sides into rationale drift and one-sided ids.

    ``baseline`` is ``frozen_baseline.json``'s ``entities``; ``rows`` are the frozen
    manifest rows, one per round an id appears in.
    """
    drift: list[tuple[str, str, str, str]] = []
    only_in_manifests: list[tuple[str, str]] = []
    for row in rows:
        eid = row["entity_id"]
        if eid not in baseline:
            only_in_manifests.append((eid, row["round"]))
            continue
        old = baseline[eid].get("freeze_rationale") or ""
        new = row.get("freeze_rationale") or ""
        if old != new:
            drift.append((eid, row["round"], old, new))
    in_manifests = {row["entity_id"] for row in rows}
    only_in_baseline = sorted(eid for eid in baseline if eid not in in_manifests)
    return {"drift": drift, "only_in_manifests": only_in_manifests, "only_in_baseline": only_in_baseline}


def main(
    manifest_dir: Path = ROOT / "data" / "provenance",
    baseline_path: Path = ROOT / "frozen_baseline.json",
) -> int:
    """Print the differences; return 0, 1 or 2 as the module docstring says."""
    try:
        baseline = json.loads(baseline_path.read_text())["entities"]
        rows = frozen_entities_from_manifests(manifest_dir)
    except (OSError, json.JSONDecodeError, yaml.YAMLError, AttributeError, KeyError, TypeError) as error:
        # The baseline or a manifest is missing, unreadable, malformed, or not shaped as
        # expected (#2155, #2171).
        print(f"not compared: {type(error).__name__}: {error}", file=sys.stderr)
        return 2
    result = classify(baseline, rows)
    for eid, rnd, old, new in result["drift"]:
        print(f"{eid} ({rnd})\n  baseline: {old!r}\n  manifest: {new!r}")
    for eid, rnd in result["only_in_manifests"]:
        print(f"ONLY IN MANIFESTS {eid} ({rnd}): needs a pin, not a rationale edit")
    for eid in result["only_in_baseline"]:
        print(f"ONLY IN BASELINE {eid}")
    n_drift = len({eid for eid, *_ in result["drift"]})
    print(
        f"{n_drift} of {len(baseline)} baselined entities have a differing rationale; "
        f"{len(result['only_in_manifests'])} manifest rows not baselined; "
        f"{len(result['only_in_baseline'])} baselined ids not in the manifests"
    )
    return 1 if any(result.values()) else 0


if __name__ == "__main__":
    raise SystemExit(main())
