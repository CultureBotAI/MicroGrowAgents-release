#!/usr/bin/env python3
"""Show that Round 2's digest change for the embedding gap's amendment is that edit alone.

Purpose: evidence for re-pinning round2 in SEMANTIC_GOLDEN
(tests/test_provenance_builder_modules.py). The remediation of
gap:r2_embedding_not_distributable gains one amendment, which records decision 2 of the KG
terms review of 2026-11-29 (the v2 embedding is left out of the next dated candidate) and the
owner's decision of 2026-12-01 that the deposit carries cleaned copies of the two edge files
(#1842), as the owner chose on 2026-12-01 (#1858) before the next dated candidate. The
script removes that amendment from a copy of the fresh build and checks that Round 2's digest
equals the previously pinned value, and that the other three digests and their pins are main's
values at 8ea2c2a9, written out below.

It runs in the development repository only. In the public tree the Round-2 builder is
already stripped and the builds carry no Git history, so every digest differs there.

Input:  the working tree; the previous value below.
Output: printed digests; exit 1 if any check fails.
Serves: the embedding gap's amendment (owner decision of 2026-12-01). Date: 2026-12-01 (UTC).
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "src"))

from microgrowagents.provenance import builder  # noqa: E402
from tests.test_provenance_builder_modules import SEMANTIC_GOLDEN, _digest  # noqa: E402

PREVIOUS = "bdedf6cf37e8a7193b4829ebb3611a82129c67d40216ebf2620ffba4da206c5c"
#: the other three pins on main at 8ea2c2a9, written out so that a re-pin of another round
#: in the same change is caught (review of #1858)
UNCHANGED = {
    "campaign_index.yaml": "fc9178dd71dee903be971a3d37104cbaa79dbfa79164e82e507d76c097fa4f7b",
    "round0_manifest.yaml": "552cecb7d484bc61e0b521aca0fd9d40bc5f1ef2b42a1d5e8bb5577c1ea8fdfc",
    "round1_manifest.yaml": "58860e425fc03f22a22a5dff8041f50205f97dad31416fbc27b6f92e50322a82",
}
GAP = "gap:r2_embedding_not_distributable"
#: the amendment starts here and runs to the end of the remediation
MARK = " AMENDED 2026-12-01 (UTC), as the owner chose that day (#1858):"
#: how the remediation ended before the amendment
ENDING = "DONE WHEN: a fresh clone obtains every artifact from a citable identifier and the checksums verify."


def main() -> int:
    """Remove the amendment in a copy and compare digests."""
    built = dict(builder.build_all())
    failures: list[str] = []
    for name, pinned in UNCHANGED.items():
        if _digest(built[name]) != pinned or SEMANTIC_GOLDEN[name] != pinned:
            failures.append(f"{name}: the digest or its pin changed")
    restored = copy.deepcopy(built["round2_manifest.yaml"])
    (gap,) = [g for g in restored["gaps"] if g["gap_id"] == GAP]
    text = gap["remediation"]
    if text.count(MARK) != 1:
        failures.append("the remediation does not hold the amendment exactly once")
    else:
        before = text[: text.index(MARK)]
        if not before.endswith(ENDING):
            failures.append("the text before the amendment does not end as it did")
        gap["remediation"] = before
    now, undone = _digest(built["round2_manifest.yaml"]), _digest(restored)
    print(f"round2_manifest.yaml: now {now[:16]}  undone {undone[:16]}  previously {PREVIOUS[:16]}")
    if undone != PREVIOUS:
        failures.append("removing the amendment does not reproduce the previous digest")
    if now != SEMANTIC_GOLDEN["round2_manifest.yaml"]:
        failures.append("round2_manifest.yaml: the current digest is not the pinned one")
    for failure in failures:
        print("FAIL:", failure)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
