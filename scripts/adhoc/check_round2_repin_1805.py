#!/usr/bin/env python3
"""Show that the Round-2 digest change of 2026-11-25 is one added gap record and two reworded texts.

Purpose: evidence for re-pinning the Round-2 entry of SEMANTIC_GOLDEN in
tests/test_provenance_builder_modules.py. ``gap:r2_art_590_run_not_held`` records what this
repository does not hold of the 590 nm ART run (#1805, #1807). Two texts were reworded so
that they are true in the development build and in the public build, which holds only the
590 nm ART run (#1811): the last sentence of the round summary, and one sentence added to
the description of the archived 740 nm benchmark. The script builds the manifests in
memory, checks that every other manifest's digest is unchanged, removes the new gap record
from a copy of the Round-2 manifest, puts the two previous texts back, and checks that the
digest equals the previously pinned value. Nothing else that the semantic digest covers may
differ for that to hold. The reproducibility statement was reworded too; the digest leaves
that block out, so the script only checks that the statement holds two phrases of the new
wording. No test pins the statement's text.

It works in the development repository only: the public copy of the builder is stripped,
so the digest there is another one. It holds at the commit that merged #1810; the next
change to the Round-2 digest is checked by ``check_round2_repin_1812.py``.

Input:  the working tree; the previously pinned Round-2 digest below.
Output: printed digests; exit 1 if any check fails.
Serves: #1805. Date: 2026-11-25.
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

PREVIOUS_ROUND2 = "f78f7af07295044be9e6b958430711c6dc844fcc86cb547ec15bdadaf54bf1a6"
ADDED_GAP = "gap:r2_art_590_run_not_held"
#: The round summary's last sentence, now and before.
SUMMARY_NOW = "ART, an external tool, was fitted to this round's data outside this repository."
SUMMARY_BEFORE = "Produced the ART DBTL3 recommendation batch."
#: The sentence added to the archived benchmark's description.
BENCHMARK = "act:r2_held_out_benchmark"
BENCHMARK_ADDED = (" The archived run also read a metric table of ART's earlier run for a "
                   "comparison row; the release carries no file of that run (#1670, #1805).")


def _mappings(node: object) -> list[dict]:
    """Every mapping inside ``node``, itself included."""
    found: list[dict] = []
    if isinstance(node, dict):
        found.append(node)
        for value in node.values():
            found.extend(_mappings(value))
    elif isinstance(node, list):
        for value in node:
            found.extend(_mappings(value))
    return found


def main() -> int:
    built = dict(builder.build_all())
    failures = []
    for name, data in built.items():
        if name != "round2_manifest.yaml" and _digest(data) != SEMANTIC_GOLDEN[name]:
            failures.append(f"{name} changed: {_digest(data)}")
    round2 = built["round2_manifest.yaml"]
    restored = copy.deepcopy(round2)
    before = len(restored["gaps"])
    restored["gaps"] = [gap for gap in restored["gaps"] if gap["gap_id"] != ADDED_GAP]
    if before - len(restored["gaps"]) != 1:
        failures.append(f"removed {before - len(restored['gaps'])} gap records, expected 1")
    holders = [node for node in _mappings(restored) if isinstance(node.get("summary"), str)
               and node["summary"].endswith(SUMMARY_NOW)]
    if len(holders) != 1:
        failures.append(f"{len(holders)} records end their summary with the new sentence, expected 1")
    else:
        text = holders[0]["summary"]
        holders[0]["summary"] = text[: -len(SUMMARY_NOW)] + SUMMARY_BEFORE
    benchmark = next(a for a in restored["activities"] if a["activity_id"] == BENCHMARK)
    if not benchmark["description"].endswith(BENCHMARK_ADDED):
        failures.append("the benchmark's description does not end with the added sentence")
    else:
        benchmark["description"] = benchmark["description"][: -len(BENCHMARK_ADDED)]
    statement = str((round2.get("reproducibility") or {}).get("reproducibility_statement", ""))
    if "ART's fitting is where the chain breaks" not in statement or "unpinned;" not in statement:
        failures.append("the reproducibility statement is not the reworded one")
    print(f"round2 now:                {_digest(round2)}")
    print(f"round2, changes undone:    {_digest(restored)}")
    print(f"round2 previously:         {PREVIOUS_ROUND2}")
    if _digest(restored) != PREVIOUS_ROUND2:
        failures.append("undoing the three changes does not reproduce the previous digest")
    if _digest(round2) != SEMANTIC_GOLDEN["round2_manifest.yaml"]:
        failures.append("the current digest is not the pinned one")
    for failure in failures:
        print("FAIL:", failure)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
