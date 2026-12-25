#!/usr/bin/env python3
"""Show that the Round-2 digest change of 2026-11-30 is the stated edits and nothing else.

Purpose: evidence for re-pinning the Round-2 entry of SEMANTIC_GOLDEN in
tests/test_provenance_builder_modules.py. On 2026-11-30 the person who ran ART's 590 nm run
released five of its files, now tracked under provenance/art_590_run/, and stated terms
(#1787; wording corrected after the review in #1849). Five things changed in the Round-2
record:
    1. the description and remediation of gap:r2_art_590_run_not_held say what is now held,
       record the reply and what was checked against it;
    2. the parameters of act:r2_art_590_run cite the tracked configuration and decision
       record instead of the delivered archive;
    3. sentences of that activity's description say what the tracked files let this
       repository check;
    4. the activity's dates are given as its decision record and state record give them;
    5. the first sentences of its nondeterminism description say which files are now tracked.
The script builds the manifests in memory, checks that every other manifest's digest is
unchanged, puts the previous values back in a copy of the Round-2 manifest (the gap's fields
from the gap record at the previous commit), and checks that the digest equals the
previously pinned value.

It works in the development repository only: the previous gap record is read from git.

Input:  the working tree; git; the previous values below.
Output: printed digests; exit 1 if any check fails.
Serves: #1787 (gap:r2_art_590_run_not_held). Date: 2026-11-30.
"""

from __future__ import annotations

import copy
import os
import subprocess
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "src"))

from microgrowagents.provenance import builder  # noqa: E402
from tests.test_provenance_builder_modules import SEMANTIC_GOLDEN, _digest  # noqa: E402

PREVIOUS_ROUND2 = "6f8d18cd5f27753abbecba28928007b26f5ac836b795994910af02c9464cac7b"
PREVIOUS_COMMIT = "e65081bb95095f9374a8060c471cc591faee5ccf"
GAP = "gap:r2_art_590_run_not_held"
GAP_PATH = "provenance/gaps/r2_art_590_run_not_held.yaml"
CHANGED_GAP_FIELDS = ("description", "remediation")
RUN = "act:r2_art_590_run"
DESCRIPTION_NOW = (
    "The dates, the reason for the exclusion and the parameters below are as the run's own "
    "files state them; since 2026-11-30 its configuration, its state record, its excluded "
    "wells and its decision record are tracked under provenance/art_590_run/ (#1787). Nothing "
    "here checks that the run used the partition count and the seed its configuration gives, "
    "or the dates its state record gives. The coefficient of variation the decision record "
    "gives for the excluded design is checked: recalculated from the raw reads, its four wells "
    "give 40 %; the shape of their growth curves is not checked. The response, the absent "
    "design and the model list are checked from the two tracked tables."
)
DATES_NOW = (
    "Its settings were decided on 2026-11-22 and it ran from 06:57 to 10:43 UTC on 2026-11-23, "
    "as its decision record and its state record give, after the round-2 analyses"
)
DATES_BEFORE = "Made on 2026-11-22 and 2026-11-23, after the round-2 analyses"
DESCRIPTION_BEFORE = (
    "The dates, the reason for the exclusion and the parameters below are as the delivered "
    "archive's own text files state them; those files are not in this repository or in the "
    "release. Nothing here checks the partition count, the seed, the dates or the reason for "
    "the exclusion; the response, the absent design and the model list are checked from the "
    "two tracked files."
)
SOURCES_BEFORE = {
    "response": "config_used.json of the delivered archive (not held here)",
    "num_sklearn_models": "config_used.json of the delivered archive (not held here)",
    "num_tpot_models": "config_used.json of the delivered archive (not held here)",
    "cross_val_partitions": "config_used.json of the delivered archive (not held here)",
    "seed": "config_used.json of the delivered archive (not held here)",
    "excluded_design": "DECISION_LOG.md of the delivered archive (not held here)",
}
NONDETERMINISM_NOW = (
    "The fit was run outside this repository. Its model files, its software image, its "
    "decision log and its intermediate files are not held here, so it cannot be run again "
    "from this repository. Its configuration, its state record and a package list written "
    "afterwards from the ART image that the person who ran it identifies as the run's are "
    "tracked under provenance/art_590_run/ (#1787). "
)
NONDETERMINISM_BEFORE = (
    "The fit was run outside this repository. Its model files, its fitting environment, its "
    "configuration, its decision log and its intermediate files are not held here, so it "
    "cannot be run again from this repository. "
)


def previous_gap() -> dict:
    """The gap record as it was at the previous commit, read without touching the index."""
    text = subprocess.run(
        ["git", "-C", str(REPO), "show", f"{PREVIOUS_COMMIT}:{GAP_PATH}"],
        check=True,
        capture_output=True,
        text=True,
        env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"},
    ).stdout
    return yaml.safe_load(text)


def swap(text: str, now: str, before: str, what: str, failures: list[str]) -> str:
    """Put the previous text back, once, or record why it could not be."""
    if text.count(now) != 1:
        failures.append(f"{what}: the new text is not there exactly once")
        return text
    return text.replace(now, before)


def main() -> int:
    """Undo the stated edits in a copy and compare digests."""
    built = dict(builder.build_all())
    failures: list[str] = []
    for name, data in built.items():
        if name != "round2_manifest.yaml" and _digest(data) != SEMANTIC_GOLDEN[name]:
            failures.append(f"{name} changed: {_digest(data)}")
    round2 = built["round2_manifest.yaml"]
    restored = copy.deepcopy(round2)
    gap = next(g for g in restored["gaps"] if g["gap_id"] == GAP)
    before = previous_gap()
    for field in CHANGED_GAP_FIELDS:
        if gap[field] == before[field]:
            failures.append(f"the gap's {field} did not change")
        gap[field] = before[field]
    for field in ("consequence", "status", "severity"):
        if gap[field] != before[field]:
            failures.append(f"the gap's {field} changed, which is not one of the stated edits")
    run = next(a for a in restored["activities"] if a["activity_id"] == RUN)
    run["description"] = swap(
        run["description"], DESCRIPTION_NOW, DESCRIPTION_BEFORE, "description", failures
    )
    run["description"] = swap(run["description"], DATES_NOW, DATES_BEFORE, "dates", failures)
    for parameter in run["parameters"]:
        parameter["source"] = SOURCES_BEFORE[parameter["name"]]
    record = run["nondeterminism"]
    record["description"] = swap(
        record["description"], NONDETERMINISM_NOW, NONDETERMINISM_BEFORE, "nondeterminism", failures
    )
    print(f"round2 now:             {_digest(round2)}")
    print(f"round2, changes undone: {_digest(restored)}")
    print(f"round2 previously:      {PREVIOUS_ROUND2}")
    if _digest(restored) != PREVIOUS_ROUND2:
        failures.append("undoing the changes does not reproduce the previous digest")
    if _digest(round2) != SEMANTIC_GOLDEN["round2_manifest.yaml"]:
        failures.append("the current digest is not the pinned one")
    for failure in failures:
        print("FAIL:", failure)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
