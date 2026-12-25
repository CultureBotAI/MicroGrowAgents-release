#!/usr/bin/env python3
"""Show that the Round-2 digest change for #1846 is one clause of one gap and nothing else.

Purpose: evidence for re-pinning the Round-2 entry of SEMANTIC_GOLDEN in
tests/test_provenance_builder_modules.py. On 2026-11-30 the person who ran ART's 590 nm run
named, in a second reply, the ART files they cannot release. One clause of the
remediation of gap:r2_art_590_run_not_held now says so; the script checks that the
remediation equals the previous one with that clause replaced, and nothing else. The script builds the manifests in
memory, checks that every other manifest's digest is unchanged, checks that the gap's other
fields are unchanged, puts the previous remediation back (from the gap record at the
previous commit) in a copy of the Round-2 manifest, and checks that the digest equals the
previously pinned value.

It works in the development repository only: the previous gap record is read from git.

Input:  the working tree; git; the previous values below.
Output: printed digests; exit 1 if any check fails.
Serves: #1846, #1787 (gap:r2_art_590_run_not_held). Date: 2026-11-30.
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

PREVIOUS_ROUND2 = "280227f66e1d7fba758ae9455ad80e5070b220d8917044f4f6e94ed7e4a5b895"
PREVIOUS_COMMIT = "111abba0dd0d8fbeafe812dee18209790dff4227"
GAP = "gap:r2_art_590_run_not_held"
GAP_PATH = "provenance/gaps/r2_art_590_run_not_held.yaml"
OLD_CLAUSE = ", without saying which folder or which files."
NEW_CLAUSE = (
    "; asked which, they named in a second reply that day (US Pacific) the local change, and "
    "the run's archive as it is, since it holds a copy of that change, and added that the saved "
    "model objects may also be left out."
)


def folded(text: str) -> str:
    """The text with every run of whitespace folded to one space."""
    return " ".join(text.split())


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


def main() -> int:
    """Undo the stated edit in a copy and compare digests."""
    built = dict(builder.build_all())
    failures: list[str] = []
    for name, data in built.items():
        if name != "round2_manifest.yaml" and _digest(data) != SEMANTIC_GOLDEN[name]:
            failures.append(f"{name} changed: {_digest(data)}")
    round2 = built["round2_manifest.yaml"]
    restored = copy.deepcopy(round2)
    gap = next(g for g in restored["gaps"] if g["gap_id"] == GAP)
    before = previous_gap()
    # #1853: the remediation is the previous one with exactly one clause replaced
    if folded(before["remediation"]).count(OLD_CLAUSE) != 1:
        failures.append("the previous remediation does not hold the old clause exactly once")
    if folded(before["remediation"]).replace(OLD_CLAUSE, NEW_CLAUSE) != folded(gap["remediation"]):
        failures.append("the remediation differs from the previous one by more than the clause")
    for field in ("description", "consequence", "status", "severity"):
        if gap[field] != before[field]:
            failures.append(f"the gap's {field} changed, which is not the stated edit")
    gap["remediation"] = before["remediation"]
    print(f"round2 now:             {_digest(round2)}")
    print(f"round2, change undone:  {_digest(restored)}")
    print(f"round2 previously:      {PREVIOUS_ROUND2}")
    if _digest(restored) != PREVIOUS_ROUND2:
        failures.append("undoing the change does not reproduce the previous digest")
    if _digest(round2) != SEMANTIC_GOLDEN["round2_manifest.yaml"]:
        failures.append("the current digest is not the pinned one")
    for failure in failures:
        print("FAIL:", failure)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
