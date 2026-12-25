#!/usr/bin/env python3
"""Show that Round 2's digest change for #1828 is the corrected figure and table labels alone.

Purpose: evidence for re-pinning round2 in SEMANTIC_GOLDEN
(tests/test_provenance_builder_modules.py). Two record labels and one gap's remediation named
figure and table numbers that are no longer right. The script puts the old wording back in a copy
of the fresh build and checks that Round 2's digest equals the previously pinned value, and that
the other three digests and their pins are main's values at 00c4251f, written out below.

It runs in the development repository only, as for check_round2_repin_20261201.py.

Input:  the working tree; the previous value below.
Output: printed digests; exit 1 if any check fails.
Serves: #1828. Date: 2026-12-03 (US Pacific).
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "src"))

from microgrowagents.provenance import builder  # noqa: E402
from tests.test_provenance_builder_modules import SEMANTIC_GOLDEN, _digest  # noqa: E402

PREVIOUS = "73044af8c4fbad2787b2d7955ff310d39e97ec77415de4d67934e1a03f86abeb"
UNCHANGED = {
    "campaign_index.yaml": "fc9178dd71dee903be971a3d37104cbaa79dbfa79164e82e507d76c097fa4f7b",
    "round0_manifest.yaml": "552cecb7d484bc61e0b521aca0fd9d40bc5f1ef2b42a1d5e8bb5577c1ea8fdfc",
    "round1_manifest.yaml": "58860e425fc03f22a22a5dff8041f50205f97dad31416fbc27b6f92e50322a82",
}
#: (list, identifier key, identifier, field, text now, text before)
EDITS = (
    ("entities", "entity_id", "ent:r2_det_md_figure_s2", "label", "Earlier drawing of Figure S2", "Supplementary Figure S2"),
    ("entities", "entity_id", "ent:r2_benchmark_results", "label", "benchmark at 740 nm:", "benchmark (Table S2):"),
    ("gaps", "gap_id", "gap:r2_retracted_frontier_still_live_in_artifacts", "remediation", "The former Table S1", "Table S1"),
    ("gaps", "gap_id", "gap:r2_retracted_frontier_still_live_in_artifacts", "remediation", "The former Figure S3", "Figure S3"),
)


def main() -> int:
    """Put the old wording back in a copy and compare digests."""
    built: dict[str, Any] = dict(builder.build_all())
    failures = [f"{name}: the digest or its pin changed" for name, pinned in UNCHANGED.items()
                if _digest(built[name]) != pinned or SEMANTIC_GOLDEN[name] != pinned]
    restored = copy.deepcopy(built["round2_manifest.yaml"])
    for group, key, identifier, field, now_text, before in EDITS:
        (record,) = [row for row in restored[group] if row[key] == identifier]
        if record[field].count(now_text) != 1:
            failures.append(f"{identifier}: {field} does not hold the new wording exactly once")
        record[field] = record[field].replace(now_text, before)
    now, undone = _digest(built["round2_manifest.yaml"]), _digest(restored)
    print(f"round2_manifest.yaml: now {now[:16]}  undone {undone[:16]}  previously {PREVIOUS[:16]}")
    if undone != PREVIOUS:
        failures.append("putting the old wording back does not reproduce the previous digest")
    if now != SEMANTIC_GOLDEN["round2_manifest.yaml"]:
        failures.append("round2_manifest.yaml: the current digest is not the pinned one")
    for failure in failures:
        print("FAIL:", failure)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
