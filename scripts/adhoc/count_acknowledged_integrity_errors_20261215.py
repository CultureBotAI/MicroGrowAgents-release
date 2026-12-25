#!/usr/bin/env python3
"""Count the integrity errors that declared gaps acknowledge, per manifest and code.

Purpose: #2250 narrows what a gap acknowledges. Before and after that change, this lists
         every integrity ERROR in the built manifests, whether a gap acknowledges it, and
         which open gaps name its subject, so the effect of the change is measured, not
         assumed. A checkout without data/ and outputs/ raises errors that the
         data-holding checkout does not, so run it in both.
Inputs:  the manifests named on the command line; with none,
         data/provenance/round{0,1,2}_manifest.yaml and campaign_index.yaml (built).
         With --built, every manifest the builder makes in memory, which adds round 3
         (it is not written to disk).
Outputs: one line per manifest and code with the counts, then the acknowledging gaps.
Serves:  #2250. Date: 2026-12-15.
Usage:   uv run python scripts/adhoc/count_acknowledged_integrity_errors_20261215.py [--built | manifest ...]
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path
import sys

from microgrowagents.provenance.manifest import check_manifest_integrity, load_manifest

REPO = Path(__file__).resolve().parents[2]
NAMES = ("campaign_index.yaml", "round0_manifest.yaml", "round1_manifest.yaml", "round2_manifest.yaml")


def _manifests() -> list[tuple[str, dict]]:
    if sys.argv[1:] == ["--built"]:
        from microgrowagents.provenance import builder
        from microgrowagents.provenance.builder.runtime import read_only_hash_cache

        with read_only_hash_cache():  # a count must not write the hash cache under data/
            built = dict(builder.build_all())
            built["round3_manifest.yaml"] = builder.build_round3(built["round2_manifest.yaml"])
        return list(built.items())
    paths = [Path(arg) for arg in sys.argv[1:]] or [REPO / "data" / "provenance" / name for name in NAMES]
    loaded: list[tuple[str, dict]] = []
    for path in paths:
        if not path.exists():
            print(f"{path.name}: absent")
            continue
        loaded.append((path.name, load_manifest(path)))
    return loaded


def main() -> int:
    total = 0
    for name, manifest in _manifests():
        errors = [issue for issue in check_manifest_integrity(manifest) if issue.severity == "ERROR"]
        counts = Counter((issue.code, issue.acknowledged) for issue in errors)
        print(f"{name}: {len(errors)} error(s)")
        for (code, acknowledged), count in sorted(counts.items()):
            print(f"  {code}: {count} {'acknowledged' if acknowledged else 'not acknowledged'}")
        naming: Counter[str] = Counter()
        for issue in errors:
            if not issue.acknowledged:
                continue
            total += 1
            for gap in manifest.get("gaps") or []:
                if gap.get("status") == "CLOSED":
                    continue
                named = set(gap.get("affected_activities") or []) | set(gap.get("affected_entities") or [])
                if issue.subject in named:
                    naming[f"{gap['gap_id']} ({issue.code})"] += 1
        for gap_and_code, count in sorted(naming.items()):
            print(f"    names the subject directly: {gap_and_code} x{count}")
    print(f"acknowledged in all: {total}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
