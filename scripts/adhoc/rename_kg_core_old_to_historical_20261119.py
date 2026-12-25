#!/usr/bin/env python3
"""Rename the 2026-01-24 KG-Microbe core location from ``old/`` to ``historical/`` in live files.

Purpose: owner decision of 2026-11-19. The local folder ``data/raw/kg_microbe_core/old/``
holds the 2026-01-24 snapshot (the graph the round-1 design saw); it is renamed to
``historical/`` on disk, and an ``old`` symlink keeps already-recorded paths resolving.
This script changes the live references: the KG hash script, the KG hash manifest (keys
only; every hash, size and note stays, and ``combined_sha256`` is computed over sorted
hashes, so it is unchanged), the hash-script test, the Round-1 provenance builder and the
deposit guide's layout table.

Dated records (deposit candidates of 2026-10-13, 2026-10-15 and 2026-11-16, and the dated
staging script) are not edited: they record what was true when they were written.

Input:  the tracked files below (rewritten in place).
Output: the rewritten files. Each rule must match its expected count, or nothing is written.
Serves: the owner's rename of 2026-11-19 (#1411 deposit layout), pull request #1647. Date: 2026-11-19.
"""

from __future__ import annotations

import json
from pathlib import Path
import sys

REPO = Path(__file__).resolve().parents[2]
OLD = "data/raw/kg_microbe_core/old/"
NEW = "data/raw/kg_microbe_core/historical/"

TEXT_RULES = {
    "scripts/hash_kg_artifacts.py": 5,
    "tests/test_kg_semantic_digest.py": 1,
    "src/microgrowagents/provenance/builder/round1.py": 1,
    "docs/ZENODO_DEPOSIT.md": 1,
}
MANIFEST = "kg_artifacts_manifest.json"


def rewrite_text() -> dict[str, str]:
    texts = {}
    for name, expected in TEXT_RULES.items():
        text = (REPO / name).read_text(encoding="utf-8")
        count = text.count(OLD)
        if count != expected:
            raise ValueError(f"{name}: {count} occurrence(s) of {OLD}, expected {expected}")
        texts[name] = text.replace(OLD, NEW)
    return texts


def rewrite_manifest() -> str:
    raw = (REPO / MANIFEST).read_text(encoding="utf-8")
    data = json.loads(raw)
    if json.dumps(data, indent=2, sort_keys=True) + "\n" != raw:
        raise ValueError(f"{MANIFEST} does not round-trip; refusing to rewrite it")
    checksums = data["checksums"]
    moved = [key for key in checksums if key.startswith(OLD)]
    if len(moved) != 2:
        raise ValueError(f"{MANIFEST}: {len(moved)} keys under {OLD}, expected 2")
    for key in moved:
        checksums[NEW + key[len(OLD):]] = checksums.pop(key)
    return json.dumps(data, indent=2, sort_keys=True) + "\n"


def main() -> int:
    """Rewrite every file only after every rule has matched."""
    texts = rewrite_text()
    texts[MANIFEST] = rewrite_manifest()
    for name, text in texts.items():
        (REPO / name).write_text(text, encoding="utf-8")
    print(f"rewrote {len(texts)} file(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
