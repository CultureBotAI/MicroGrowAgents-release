#!/usr/bin/env python3
"""Show that Round 2's digest change for #2039 and #2041 is two descriptions of the 48-well plate.

Purpose: evidence for re-pinning round2 in SEMANTIC_GOLDEN
(tests/test_provenance_builder_modules.py). The description of the 48-well export and the
description of its cleaning activity now say what the operator answered on 2026-12-08: the
eight wells used as blanks were left empty, and the three wells of a condition were inoculated
from one preculture. The script puts the old wording back in a copy of the fresh build and
checks that Round 2's digest equals the previously pinned value, and that the other three
digests and their pins are unchanged.

It runs in the development repository only, as for check_round2_repin_20261203.py.

Input:  the working tree; the previous value below.
Output: printed digests; exit 1 if any check fails.
Serves: #2039, #2041. Date: 2026-12-08 (US Pacific).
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

PREVIOUS = "7708c874456d05de4ea88ba776c2850324b2021d36acf13b3b3e34dd0dd2c3ea"
UNCHANGED = {
    "campaign_index.yaml": "fc9178dd71dee903be971a3d37104cbaa79dbfa79164e82e507d76c097fa4f7b",
    "round0_manifest.yaml": "552cecb7d484bc61e0b521aca0fd9d40bc5f1ef2b42a1d5e8bb5577c1ea8fdfc",
    "round1_manifest.yaml": "58860e425fc03f22a22a5dff8041f50205f97dad31416fbc27b6f92e50322a82",
}
#: (list, identifier key, identifier, field, text now, text before)
EDITS = (
    (
        "entities",
        "entity_id",
        "ent:r2_48well_raw",
        "description",
        "conditions x 3 wells, the wells of a condition inoculated from one preculture, "
        "plus 8 wells used as blanks. The operator's notes record those 8 wells as left "
        "empty (answers of 2026-12-08); the delivered README calls them media-only "
        "blanks. Obtained from ",
        "conditions x 3 replicates plus 8 blank wells. Obtained from ",
    ),
    (
        "activities",
        "activity_id",
        "act:r2_48well_clean",
        "description",
        "the 8 blank wells, which the operator's notes record as left empty (answers of "
        "2026-12-08) and the delivered README calls media-only, maps wells ",
        "the 8 blank wells, maps wells ",
    ),
)


def main() -> int:
    """Put the old wording back in a copy and compare digests."""
    built: dict[str, Any] = dict(builder.build_all())
    failures = [
        f"{name}: the digest or its pin changed"
        for name, pinned in UNCHANGED.items()
        if _digest(built[name]) != pinned or SEMANTIC_GOLDEN[name] != pinned
    ]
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
