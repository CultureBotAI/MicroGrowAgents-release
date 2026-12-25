#!/usr/bin/env python3
"""Print the five round-2 adapters' replay stamps and the two frozen sidecars' hashes.

Purpose: canary evidence for PR #2199 (#2198 and the review issues #2201-#2213). After a
manifest build in a checkout, this shows each adapter's verification_status, the prefix of
each replay obstacle (STALE or UNVERIFIABLE and its reason, which carries no values), and
whether the Nd and same-well sidecars on disk still hash to their pins in
provenance/replay_inputs/matched_culture_pareto.json.

Input:  --root, a checkout whose data/provenance/round2_manifest.yaml has been built.
Output: printed lines only; nothing is written.
Serves: PR #2199. Date: 2026-12-14.
Usage:  uv run python scripts/adhoc/show_adapt_replay_stamps_20261214.py --root <checkout>
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import yaml

ADAPTERS = ("act:r2_adapt_growth", "act:r2_adapt_growth_t369", "act:r2_adapt_nd",
            "act:r2_adapt_redox", "act:r2_adapt_growth_samewell")
CONTRACT = Path("provenance/replay_inputs/matched_culture_pareto.json")


def main() -> int:
    parser = argparse.ArgumentParser(description="Print round-2 adapter replay stamps.")
    parser.add_argument("--root", type=Path, required=True)
    root = parser.parse_args().root.resolve()

    manifest = yaml.safe_load((root / "data/provenance/round2_manifest.yaml").read_text())
    activities = {a["activity_id"]: a for a in manifest["activities"]}
    for activity_id in ADAPTERS:
        spec = activities[activity_id].get("replay") or {}
        obstacles = [o for o in spec.get("known_obstacles") or []
                     if o.startswith(("Replay outcome STALE:", "Replay code binding UNVERIFIABLE:"))]
        print(f"{activity_id}: {spec.get('verification_status')}")
        for obstacle in obstacles:
            print(f"    {obstacle}")

    contract = json.loads((root / CONTRACT).read_text())
    for record in contract["private_original_sidecars"]:
        path = root / record["original_path"]
        actual = hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None
        state = "matches its pin" if actual == record["original_sha256"] else "DIFFERS from its pin"
        print(f"{Path(record['original_path']).parent.name[-40:]}/measurement_modality.yaml: "
              f"{(actual or 'absent')[:12]} {state}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
