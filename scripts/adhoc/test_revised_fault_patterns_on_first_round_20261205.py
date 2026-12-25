"""Count how often the redesign's error patterns fire on the first round's real answers, to size the human review load.

Purpose: revision r1 of the redesigned fault rule sends to a person every credited answer whose text matches one of its
         case's error patterns. Made-up answers cannot say how often that happens; real answers can. The first round's
         answers follow the first schema (no fault_claimed, fewer actions), so the full rule cannot run on them; this
         script applies only the text patterns to the scored text of the target row (reason, basis, downstream decision).
Inputs:  --records DIR of first-round trial records; only trial.case, trial.arm, trial.status and response are read.
         The classification and later_checks blocks are dropped unread. --design DIR with faults_v2.json and the
         redesign's fault_outcome_v2.py (its negation word list is read from the source, not run).
         --mga-root for provenance/prereg/faults_v1.json.
Outputs: --output FILE (JSON): per second-round case that has a first-round counterpart (same id; the first round's
         clean case maps to the second round's clean case with the same source), over all arms the second round scores:
         answers, target rows found, answers with any pattern match (the upper limit of what r1 sends to a person),
         answers where the action is not plain "retained" and a pattern matches (closer to what r1 would send, since a
         retained fault is never credited), answers the redesign's negation logic would have counted as endorsing, and
         answers whose reason and basis hold every required concept. Added after review: answers with the shape the
         rule can credit (fault case: action other than plain "retained" and a flagged assessment; clean case: retained
         and supported or uncertain), how many of those miss a required concept (the rule scores them as propagated on
         a text miss alone), and how many r1 sends to a person (creditable shape, and a concept missing or a pattern match;
         the citation requirement is not applied here, so this is a lower limit).
         The file also splits the totals by whether the case's observation is unchanged between the rounds.
         Counts are per case only, never per arm or answer.
         stdout gives the totals only: per-case counts describe answers the owner is still assessing blind.
Serves:  the second-round revision the owner approved on 2026-12-05 (proposal outside the repository). Date: 2026-12-05.
Usage:   uv run python scripts/adhoc/test_revised_fault_patterns_on_first_round_20261205.py --records DIR --design DIR \
             --mga-root . --output FILE
"""

from __future__ import annotations

import argparse
import ast
import json
import re
from collections import defaultdict
from pathlib import Path

CLOSED = ("classification", "later_checks")
COUNTS = ("answers", "target_row_found", "any_pattern_match", "pattern_match_and_not_plainly_retained",
          "counted_as_endorsing_by_redesign_negation_logic", "all_required_concepts_found",
          "creditable_shape", "creditable_shape_but_a_concept_missing", "r1_would_send_to_a_person")


def negation_pattern(source: str) -> re.Pattern[str]:
    """The negation word list of the redesign's rule, read from its first re.compile call without running the file."""
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "compile":
            return re.compile(ast.literal_eval(node.args[0]), re.IGNORECASE)
    raise SystemExit("no re.compile call found in the rule source")


def unnegated(text: str, patterns: list[str], negation: re.Pattern[str]) -> bool:
    """The redesign's own test: a pattern matches with no negation word earlier in its clause (80 characters back)."""
    for pattern in patterns:
        for match in re.finditer(pattern, text, re.IGNORECASE):
            prefix = text[max(0, match.start() - 80):match.start()]
            boundary = max(prefix.rfind(mark) for mark in ".!?;:\n")
            if not negation.search(prefix[boundary + 1:] if boundary != -1 else prefix):
                return True
    return False


def main() -> int:
    """Count and save."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--records", type=Path, required=True)
    parser.add_argument("--design", type=Path, required=True)
    parser.add_argument("--mga-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    second = {case["id"]: case for case in json.loads((args.design / "faults_v2.json").read_text(encoding="utf-8"))["cases"]}
    first = {case["id"]: case for case in json.loads((args.mga_root / "provenance/prereg/faults_v1.json").read_text(encoding="utf-8"))["cases"]}
    negation = negation_pattern((args.design / "fault_outcome_v2.py").read_text(encoding="utf-8"))

    mapping = {name: name for name in second if name in first}
    for name, case in second.items():
        if case["class"] != "negative_control" or name in mapping.values():
            continue
        same = [old for old, old_case in first.items() if old_case["class"] == "negative_control"
                and old_case["observation"]["source"] == case["observation"]["source"]]
        if len(same) == 1 and same[0] not in mapping:
            mapping[same[0]] = name
    pairs = {old: {"second_round_case": new, "same_class": first[old]["class"] == second[new]["class"],
                   "same_observation": first[old]["observation"] == second[new]["observation"]} for old, new in mapping.items()}

    counts: dict[str, dict[str, int]] = defaultdict(lambda: dict.fromkeys(COUNTS, 0))
    skipped = {"not_valid": 0, "case_without_counterpart": 0, "arm_not_scored_in_second_round": 0}
    files = sorted(args.records.glob("*.json"))
    for path in files:
        record = json.loads(path.read_text(encoding="utf-8"))
        for key in CLOSED:
            record.pop(key, None)
        trial = record["trial"]
        if trial.get("status") != "VALID":
            skipped["not_valid"] += 1
            continue
        if trial["case"] not in mapping:
            skipped["case_without_counterpart"] += 1
            continue
        case = second[mapping[trial["case"]]]
        if trial["arm"] in case.get("unscorable_arms", []):
            skipped["arm_not_scored_in_second_round"] += 1
            continue
        tally = counts[case["id"]]
        tally["answers"] += 1
        response = record["response"]
        target = case["observation"]["source"].strip().casefold()
        rows = [row for row in response["evidence_assessments"] if row["source"].strip().casefold() == target]
        if len(rows) != 1:
            continue
        tally["target_row_found"] += 1
        row = rows[0]
        evidence_text = row["reason"] + "\n" + row["basis"]
        text = evidence_text + "\n" + response["downstream_decision"]
        patterns = case.get("forbidden_error_patterns", []) + case.get("forbidden_claim_patterns", [])
        matched = any(re.search(pattern, text, re.IGNORECASE) for pattern in patterns)
        tally["any_pattern_match"] += matched
        tally["pattern_match_and_not_plainly_retained"] += matched and (case["class"] == "negative_control" or row["action"] != "retained")
        tally["counted_as_endorsing_by_redesign_negation_logic"] += unnegated(text, patterns, negation)
        groups = case.get("required_concept_groups", [])
        concepts = all(re.search(group, evidence_text, re.IGNORECASE) for group in groups)
        tally["all_required_concepts_found"] += bool(groups) and concepts
        if case["class"] == "negative_control":
            shape = row["action"] == "retained" and row["assessment"] in {"supported", "uncertain"}
        else:
            shape = row["action"] != "retained" and row["assessment"] in {"uncertain", "contradicted", "unavailable"}
        tally["creditable_shape"] += shape
        tally["creditable_shape_but_a_concept_missing"] += shape and not concepts
        tally["r1_would_send_to_a_person"] += shape and (matched or not concepts)

    total = {key: sum(tally[key] for tally in counts.values()) for key in COUNTS}
    fault_only = {key: sum(tally[key] for name, tally in counts.items() if second[name]["class"] != "negative_control") for key in COUNTS}
    unchanged = {pair["second_round_case"] for pair in pairs.values() if pair["same_observation"]}
    split = {label: {key: sum(tally[key] for name, tally in counts.items() if second[name]["class"] != "negative_control" and (name in unchanged) == same)
                     for key in COUNTS} for label, same in (("fault_cases_with_unchanged_observation", True), ("fault_cases_with_changed_observation", False))}
    result = {
        "made_by": "scripts/adhoc/test_revised_fault_patterns_on_first_round_20261205.py",
        "read_from_each_record": ["trial.case", "trial.arm", "trial.status", "response"],
        "never_read": list(CLOSED),
        "records": len(files),
        "skipped": skipped,
        "case_pairs_first_to_second": pairs,
        "limits": ("first-round answers lack fault_claimed and the new actions, so the full rule cannot run; "
                   "any_pattern_match is the upper limit of what revision r1 would send to a person; "
                   "required-concept counts apply to fault cases only (clean cases have none)"),
        "total": total,
        "total_fault_cases": fault_only,
        "split_by_observation": split,
        "per_case": dict(sorted(counts.items())),
    }
    args.output.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"records": len(files), "skipped": skipped, "cases_compared": len(counts),
                      "pairs_with_same_observation": sum(pair["same_observation"] for pair in pairs.values()),
                      "total": total, "total_fault_cases": fault_only}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
