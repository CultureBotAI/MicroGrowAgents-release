#!/usr/bin/env python3
"""Show that the Round-1 and Round-2 digest changes of 2026-12-11 are one gap record's added sentences.

Purpose: evidence for re-pinning the Round-1 and Round-2 entries of SEMANTIC_GOLDEN in
tests/test_provenance_builder_modules.py. On 2026-12-11 the operator named the reader model
of round 1's growth reads and confirmed the wavelength of both rounds' arsenazo reads (#2030),
and ``gap:missing_instrument_detail`` was narrowed by sentences put in front of its
description; its status, severity and every other field are unchanged. The gap is carried by
both rounds. The script builds the manifests in memory and requires exactly the four it
expects. It checks the campaign index and Round 0 against the digests pinned at the base
commit (9e1a9b7c), not against the current pins, so a change there cannot pass by being
re-pinned with it. It then takes the added sentences off the gap's description in a copy of
each round's manifest and checks that the digest equals the previously pinned value. Nothing
else that the semantic digest covers may differ for that to hold.

The campaign index's own reference hashes of the round manifests do change (the round files
change); its semantic digest leaves those hashes out, so it is the digest that is unchanged.

It works in the development repository only: the public copy of the builder is stripped, so
the digests there are other ones.

Input:  the working tree; the previously pinned Round-1 and Round-2 digests below.
Output: printed digests; exit 1 if any check fails.
Serves: #2030. Date: 2026-12-11.
"""

from __future__ import annotations

import copy
from pathlib import Path
import sys

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "src"))

from microgrowagents.provenance import builder  # noqa: E402
from microgrowagents.provenance.builder.runtime import read_only_hash_cache  # noqa: E402
from tests.test_provenance_builder_modules import SEMANTIC_GOLDEN, _digest  # noqa: E402

PREVIOUS = {
    "round1_manifest.yaml": "58860e425fc03f22a22a5dff8041f50205f97dad31416fbc27b6f92e50322a82",
    "round2_manifest.yaml": "2eca33ce6f871bdfac52f7b9f86a3848f4b3e28c952c2533fbee4d8b8a881d10",
}
UNCHANGED = {  # pinned at the base commit 9e1a9b7c
    "campaign_index.yaml": "fc9178dd71dee903be971a3d37104cbaa79dbfa79164e82e507d76c097fa4f7b",
    "round0_manifest.yaml": "552cecb7d484bc61e0b521aca0fd9d40bc5f1ef2b42a1d5e8bb5577c1ea8fdfc",
}
GAP = "gap:missing_instrument_detail"
ADDED = (  # the exact sentences put in front of the description (#2085)
    "NARROWED 2026-12-11. The operator named the reader model of round 1's growth reads, a BioTek Synergy H4 "
    "(docs/EXPERIMENTALIST_QS_RESOLVED.md, section 0h, answer 3). For the arsenazo reads, the operator confirmed "
    "one wavelength for both rounds and pointed to the data files' labels, which name 660 nm; that the same answer "
    "confirms the Synergy H4 for both rounds is the record's reading of it (answer 2). A model name is not an "
    "export header, so the serial, firmware and settings of those runs remain unrecorded. "
)
PREVIOUS_STARTS = "NARROWED 2026-07-28. "


def main() -> int:
    with read_only_hash_cache():  # the build must not write data/provenance/.describe_file_cache.json
        built = dict(builder.build_all())
    failures = []
    if set(built) != set(UNCHANGED) | set(PREVIOUS):
        failures.append(f"built {sorted(built)}, expected {sorted(set(UNCHANGED) | set(PREVIOUS))}")
    for name, pinned in UNCHANGED.items():
        if name not in built:
            continue
        print(f"{name}: {_digest(built[name])} (base commit: {pinned})")
        if _digest(built[name]) != pinned:
            failures.append(f"{name} changed: {_digest(built[name])}")
    for name, previous in PREVIOUS.items():
        if name not in built:
            continue
        manifest = built[name]
        restored = copy.deepcopy(manifest)
        gaps = [gap for gap in restored.get("gaps", []) if gap["gap_id"] == GAP]
        if len(gaps) != 1:
            failures.append(f"{name}: {len(gaps)} records of {GAP}, expected 1")
            continue
        text = gaps[0]["description"]
        if not (text.startswith(ADDED) and text[len(ADDED):].startswith(PREVIOUS_STARTS)):
            failures.append(f"{name}: the description is not exactly the added sentences followed by the previous text")
            continue
        gaps[0]["description"] = text[len(ADDED):]
        print(f"{name} now:                {_digest(manifest)}")
        print(f"{name}, sentences off:     {_digest(restored)}")
        print(f"{name} previously:         {previous}")
        if _digest(restored) != previous:
            failures.append(f"{name}: taking the added sentences off does not reproduce the previous digest")
        if _digest(manifest) != SEMANTIC_GOLDEN[name]:
            failures.append(f"{name}: the current digest is not the pinned one")
    for failure in failures:
        print("FAIL:", failure)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
