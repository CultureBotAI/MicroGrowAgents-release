#!/usr/bin/env python3
"""Check the verifier's treatment of NOT_RELEASED files against the real deposit copies.

Purpose: #1794. In the development checkout every file the manifests name is present, so
    after the availability step of #1776 each of the marked records should be hashed and
    found equal to its recorded hash, and no released record should change status. Both are
    checked. The marked records are also tallied by the determinism class of every step
    that lists them, which is the count the documents quote.
Inputs (read-only): --copies, the four deposit copies; --candidate; the checkout's files.
Output: JSON counts on stdout; exit 1 if any marked file differs or a count is unexpected.
Serves: #1794. Date: 2026-11-24. Development checkout only.
"""

from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from microgrowagents.provenance.manifest import (  # noqa: E402
    ChecksumResult,
    _reference_names,
    classify_missing,
    regenerated_notes,
    verify_entity_checksums,
)
from scripts.adhoc import deposit_copy_availability_1776 as availability  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--copies", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--commit", default="HEAD")
    parser.add_argument("--root", type=Path, default=REPO, help="where the files are")
    args = parser.parse_args()
    released = availability.released_paths(
        REPO, args.commit, availability.member_paths(args.candidate))
    counts: dict[str, dict[str, int]] = {}
    classes: collections.Counter[str] = collections.Counter()
    reasons: collections.Counter[str] = collections.Counter()
    failed = False
    for name in availability.ROUNDS:
        manifest = yaml.safe_load((args.copies / name).read_text())
        marked, changed = availability.mark_unreleased(manifest, released)
        before = {r.entity_id: r.status for r in verify_entity_checksums(manifest, args.root)}
        results = verify_entity_checksums(marked, args.root)
        tally = collections.Counter(result.status for result in results)
        verdict = classify_missing(results)
        moved = sum(1 for r in results
                    if r.entity_id not in changed and before[r.entity_id] != r.status)
        counts[name] = {**dict(sorted(tally.items())), "marked": len(changed),
                        "lost": len(verdict.lost), "released_records_whose_status_changed": moved}
        if tally.get("REGENERATED_DIFFERS") or tally.get("MISMATCH") or verdict.lost or moved:
            failed = True
        if tally.get("REGENERATED_MATCH", 0) != len(changed):
            failed = True
        # how each marked record was generated: every step that lists it, or its generated_by
        steps: dict[str, set[str]] = collections.defaultdict(set)
        kinds = {str(a.get("activity_id")): str(a.get("determinism"))
                 for a in manifest.get("activities") or []}
        for activity in manifest.get("activities") or []:
            for entity_id in _reference_names(activity.get("generated")):
                steps[entity_id].add(str(activity.get("determinism") or "class not recorded"))
        for entity in manifest.get("entities") or []:
            for step in _reference_names(entity.get("generated_by")):
                steps[str(entity["entity_id"])].add(kinds.get(step, "not a step of this manifest"))
        for entity_id in changed:
            found = sorted(steps.get(str(entity_id), set()))
            classes[" + ".join(found) if found else "no generating step"] += 1
        # what the warning would say of each marked record if its file differed (#1808)
        differing = [ChecksumResult(str(entity_id), "a/path", "REGENERATED_DIFFERS", "0", "1")
                     for entity_id in changed]
        for note in regenerated_notes(marked, differing):
            said = note.split("A NOT_RELEASED file never fails this check", 1)[1]
            reason = ("frozen" if "frozen" in said else "an input" if "an input" in said
                      else "same bytes expected" if "same bytes, so" in said
                      else "compared another way" if "is compared by" in said
                      else "no reason given")
            reasons[reason] += 1
    print(json.dumps({"by_round": counts,
                      "marked_records_by_how_they_were_generated": dict(sorted(classes.items())),
                      "what_the_warning_would_say_of_a_difference": dict(sorted(reasons.items()))},
                     indent=2))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
