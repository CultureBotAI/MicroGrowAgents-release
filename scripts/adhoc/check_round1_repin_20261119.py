#!/usr/bin/env python3
"""Show that the Round-1 digest change of 2026-11-19 is exactly the KG path rename.

Purpose: freeze-exception evidence for re-pinning the Round-1 entry of SEMANTIC_GOLDEN in
tests/test_provenance_builder_modules.py (owner decision of 2026-11-19: rename
``data/raw/kg_microbe_core/old/`` to ``historical/``). Builds the manifests in memory, finds
the one entity whose path changed (``ent:kg_microbe_0124``), checks that every other
manifest's digest is unchanged, then puts the old path back in a copy of the Round-1
manifest and checks that its digest equals the previously pinned value.

Input:  the working tree; the previously pinned Round-1 digest below. Building the manifests
        may refresh the gitignored describe-file cache when the KG files are present.
Output: printed digests; exit 1 if any check fails.
Serves: pull request #1647 (freeze-exception evidence). Date: 2026-11-19.
"""

from __future__ import annotations

import copy
from pathlib import Path
import sys

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "src"))

from microgrowagents.provenance import builder  # noqa: E402
from tests.test_provenance_builder_modules import SEMANTIC_GOLDEN, _digest  # noqa: E402

PREVIOUS_ROUND1 = "e16c29c2e6f07ce2bc424a1ee397aa6ba5f6e431f92d9b3669ede286309b7202"
OLD = "data/raw/kg_microbe_core/old/merged-kg_nodes.tsv"
NEW = "data/raw/kg_microbe_core/historical/merged-kg_nodes.tsv"


def main() -> int:
    built = dict(builder.build_all())
    failures = []
    for name, data in built.items():
        digest = _digest(data)
        if name != "round1_manifest.yaml" and digest != SEMANTIC_GOLDEN[name]:
            failures.append(f"{name} changed: {digest}")
    round1 = built["round1_manifest.yaml"]
    entity = next(e for e in round1["entities"] if e["entity_id"] == "ent:kg_microbe_0124")
    if entity.get("path") != NEW:
        failures.append(f"ent:kg_microbe_0124 path is {entity.get('path')!r}, expected {NEW!r}")
    new_digest = _digest(round1)
    restored = copy.deepcopy(round1)
    for item in restored["entities"]:
        if item["entity_id"] == "ent:kg_microbe_0124":
            item["path"] = OLD
    restored_digest = _digest(restored)
    print(f"round1 now:            {new_digest}")
    print(f"round1, path restored: {restored_digest}")
    print(f"round1 previously:     {PREVIOUS_ROUND1}")
    if restored_digest != PREVIOUS_ROUND1:
        failures.append("restoring the old path does not reproduce the previous digest")
    for failure in failures:
        print("FAIL:", failure)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
