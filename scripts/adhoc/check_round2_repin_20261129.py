#!/usr/bin/env python3
"""Show that the Round-2 digest change of 2026-11-29 is the stated edits and nothing else.

Purpose: evidence for re-pinning the Round-2 entry of SEMANTIC_GOLDEN in
tests/test_provenance_builder_modules.py. The person who ran ART's 590 nm run answered the
four questions of 2026-11-25 on 2026-11-28, and the owner had the answers recorded
(#1787). Three things changed in the Round-2 record:
    1. the description, consequence and remediation of gap:r2_art_590_run_not_held record
       the answers as that person's statements, what was checked and what is still open;
    2. the note of act:r2_art_590_run's model fit gives that person's statement about
       model selection inside the partitions, in place of "not known here";
    3. the description of that activity's nondeterminism adds their statement that a rerun
       will not reproduce the result to the last digit.
The script builds the manifests in memory, checks that every other manifest's digest is
unchanged, puts the previous values back in a copy of the Round-2 manifest (the gap's three
fields from the gap record at the previous commit), and checks that the digest equals the
previously pinned value.

It works in the development repository only: the public copy of the builder is stripped,
and the previous gap record is read from git.

Input:  the working tree; git; the previous values below.
Output: printed digests; exit 1 if any check fails.
Serves: #1787 (gap:r2_art_590_run_not_held). Date: 2026-11-29.
"""

from __future__ import annotations

import copy
from pathlib import Path
import subprocess
import sys

import yaml

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "src"))

from microgrowagents.provenance import builder  # noqa: E402
from tests.test_provenance_builder_modules import SEMANTIC_GOLDEN, _digest  # noqa: E402

PREVIOUS_ROUND2 = "9c54195d48bd58ff257ff70cb085d700a6fa9ced2eb961bd398d09ba416c6f81"
PREVIOUS_COMMIT = "e9688df2b75caa25530b28502cd46c8ab1f580ae"
GAP = "gap:r2_art_590_run_not_held"
GAP_PATH = "provenance/gaps/r2_art_590_run_not_held.yaml"
GAP_FIELDS = ("description", "consequence", "remediation")
RUN = "act:r2_art_590_run"
NOTE_BEFORE = (
    "Ensemble, over 288 wells. Recomputed from the delivered prediction array by "
    "scripts/summarize_art_590_prediction_errors.py. Whether ART chose its models and "
    "ensemble weights inside each partition is not known here; if it did not, this is "
    "optimistic."
)
NOTE_NOW = (
    "Ensemble, over 288 wells. Recomputed from the delivered prediction array by "
    "scripts/summarize_art_590_prediction_errors.py. Whether ART chose its models and "
    "ensemble weights inside each partition: the person who ran it states that it did "
    "(gap:r2_art_590_run_not_held). The run's log shows the search and the ensemble fit "
    "repeated ten times in cross-validation, but that each used only its partition's "
    "training designs is not checked here; if it did not, this is optimistic."
)
RERUN_SENTENCE = (
    " The person who ran it states that a rerun will not reproduce the result to the last "
    "digit, because TPOT limits each pipeline evaluation to five minutes, so its results "
    "depend on machine load (gap:r2_art_590_run_not_held)."
)


def previous_gap() -> dict:
    """The gap record as it was at the previous commit."""
    text = subprocess.run(
        ["git", "-C", str(REPO), "show", f"{PREVIOUS_COMMIT}:{GAP_PATH}"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return yaml.safe_load(text)


def main() -> int:
    built = dict(builder.build_all())
    failures = []
    for name, data in built.items():
        if name != "round2_manifest.yaml" and _digest(data) != SEMANTIC_GOLDEN[name]:
            failures.append(f"{name} changed: {_digest(data)}")
    round2 = built["round2_manifest.yaml"]
    restored = copy.deepcopy(round2)
    gap = next(g for g in restored["gaps"] if g["gap_id"] == GAP)
    before = previous_gap()
    for field in GAP_FIELDS:
        if gap[field] == before[field]:
            failures.append(f"the gap's {field} did not change")
        gap[field] = before[field]
    run = next(a for a in restored["activities"] if a["activity_id"] == RUN)
    (fit,) = run["model_fit"]
    if fit["note"] != NOTE_NOW:
        failures.append("the model fit's note is not the new text")
    else:
        fit["note"] = NOTE_BEFORE
    record = run["nondeterminism"]
    if not record["description"].endswith(RERUN_SENTENCE):
        failures.append("the nondeterminism description does not end with the new sentence")
    else:
        record["description"] = record["description"][: -len(RERUN_SENTENCE)]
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
