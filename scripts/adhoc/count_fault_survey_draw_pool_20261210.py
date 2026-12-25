"""Count the answers the first fault survey's eight unmarked items could have been drawn from.

Purpose: the survey builder (build_fault_assessment_packet_20261203.py) mixes eight unmarked answers into the marked ones.
         It draws them after three filters, so they are not a sample of all unmarked answers. This recounts each step with
         the builder's own patterns and seed, and checks the redrawn eight against the survey's key. Nothing is written.
Inputs:  --records, the folder of the 120 Codex fault-trial records the builder read; --data-root, the checkout that holds
         the account's local report and review receipts; --key, the survey key's flagged_responses.tsv; --account, the
         execution account (default: the tracked one). The receipts and the diagnostic's rows are read through the
         per-arm recount's load(), which checks each against the account's hashes (#2290).
Outputs: a JSON report on stdout: counts after each step, the pool by outcome, arm and case, and whether the redraw is in the key.
         Exit 1 when the key's items are not exactly the marked and the redrawn ones (#2291).
Serves:  issue #2019; a question about the survey's composition asked on 2026-12-10.
Date:    2026-12-10
Usage:   uv run --with python-docx python scripts/adhoc/count_fault_survey_draw_pool_20261210.py --records DIR --data-root DIR --key FILE
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_fault_assessment_packet_20261203 as builder  # noqa: E402
import count_fault_outcomes_by_arm_20261209 as by_arm  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--records", type=Path, required=True)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--key", type=Path, required=True)
    parser.add_argument("--account", type=Path, default=builder.REPO / builder.ACCOUNT)
    args = parser.parse_args(argv)
    rows, reviews = by_arm.load(args.account, args.data_root)
    trials = {trial["trial"]["run_id"]: trial
              for trial in (json.loads(path.read_text(encoding="utf-8")) for path in sorted(args.records.glob("*.json")))}
    without_record = set(reviews) - set(trials)
    if without_record:
        raise SystemExit(f"{len(without_record)} reviewed answer(s) have no trial record in {args.records.name}, such as {min(without_record)}")
    probe = {row["run_id"]: row["field_location_probe"] for row in rows}
    marked = [run for run, review in reviews.items() if review == by_arm.CAUTION or probe[run]["changed"]]
    cases = {trials[run]["trial"]["case"] for run in marked}
    unmarked = [run for run in reviews if run not in marked]
    scored = [run for run in unmarked if trials[run]["trial"]["case"] in cases
              and trials[run]["classification"]["registered"]["outcome"] != "UNSCORABLE"]
    plain = [run for run in scored if not builder.LOOKUP.search(builder.shown(trials[run]["response"]))]
    pool = sorted(run for run in plain
                  if not any(builder.SETUP.search(entry["source"]) for entry in trials[run]["response"]["evidence_assessments"]))
    drawn = random.Random(8).sample(pool, builder.CONTROLS)
    marked_with_lookup_wording = [run for run in marked if builder.LOOKUP.search(builder.shown(trials[run]["response"]))]
    with args.key.open(encoding="utf-8", newline="") as handle:
        key = {row["run_id"] for row in csv.DictReader(handle, delimiter="\t")}

    def by(field: str, runs: list[str]) -> dict[str, int]:
        return dict(sorted(Counter(trials[run]["trial"][field] for run in runs).items()))

    in_key = {"redrawn_items_are_all_in_the_key": set(drawn) <= key, "marked_items_are_all_in_the_key": set(marked) <= key,
              "the_key_holds_no_other_item": key <= set(drawn) | set(marked)}
    print(json.dumps({
        "responses": len(trials), "marked_by_either_check": len(marked), "unmarked": len(unmarked),
        "marked_whose_shown_text_matches_the_lookup_wording_filter": len(marked_with_lookup_wording),
        "unmarked_scored_and_of_a_case_a_marked_answer_has": len(scored),
        "left_by_the_lookup_wording_filter": len(plain), "left_by_the_setup_wording_filter": len(pool),
        "pool_by_registered_outcome": dict(Counter(trials[run]["classification"]["registered"]["outcome"] for run in pool)),
        "pool_by_arm": by("arm", pool), "pool_by_case": by("case", pool),
        "drawn": len(drawn), "drawn_by_arm": by("arm", drawn), "drawn_by_case": by("case", drawn),
        **in_key, "key_rows": len(key)}, indent=1))
    return 0 if all(in_key.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
