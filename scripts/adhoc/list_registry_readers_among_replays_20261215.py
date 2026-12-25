#!/usr/bin/env python3
"""List which replayed activities read the modality registry, and which of them bind it.

Purpose: the facts for narrowing gap:replay_binding_blind_to_imported_modules (#2245).
         A replay "reads the registry" here when a script named on its command line
         loads it itself: the script has an import statement naming
         provenance.modality, the module that loads the registry. A mention in a comment
         or a docstring does not count. Only the command's own scripts are searched, so
         a reader reached only through a further import is not found. analysis.columns and analysis.wavelength_labels are deliberately not
         counted: neither loads the registry when imported (#2249).
Inputs:  the built manifests data/provenance/round{0,1,2}_manifest.yaml (run
         `just build-provenance-manifest` first) and the scripts their replay commands name.
Outputs: one printed line per replayed activity that reads the registry, with BOUND or
         UNBOUND, and the two counts.
Serves:  #2245.
Date:    2026-12-15.
Usage:   uv run python scripts/adhoc/list_registry_readers_among_replays_20261215.py
"""

from __future__ import annotations

import re
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
REGISTRY = "src/microgrowagents/schema/measurement_modalities.yaml"
READS = re.compile(r"^\s*(?:from|import)\s[^#\n]*provenance\.modality\b", re.MULTILINE)
SCRIPT = re.compile(r"(scripts/[\w./-]+\.py)")


def main() -> int:
    bound: list[str] = []
    unbound: list[str] = []
    replayed = 0
    for round_id in (0, 1, 2):
        manifest = yaml.safe_load((REPO / f"data/provenance/round{round_id}_manifest.yaml").read_text())
        for activity in manifest.get("activities") or []:
            replay = activity.get("replay") or {}
            command = replay.get("command")
            if not command:
                continue
            replayed += 1
            scripts = sorted(set(SCRIPT.findall(command)))
            readers = [s for s in scripts if (REPO / s).exists() and READS.search((REPO / s).read_text())]
            if not readers:
                continue
            is_bound = REGISTRY in (replay.get("bound_source_files") or [])
            (bound if is_bound else unbound).append(activity["activity_id"])
            print(f"{'BOUND  ' if is_bound else 'UNBOUND'} {activity['activity_id']}  <- {', '.join(readers)}")
    print(f"\n{replayed} replayed activities; {len(bound) + len(unbound)} read the registry: "
          f"{len(bound)} bind it, {len(unbound)} do not.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
