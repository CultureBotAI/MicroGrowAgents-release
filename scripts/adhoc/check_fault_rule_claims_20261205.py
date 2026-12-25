"""Test eight claims of the fault-assessment design review against the registered rule, with made-up answers.

Purpose: the design review (review_fault_assessment_design_with_agy_20261205.py) says what fault_outcome does with
         certain kinds of answer. Each claim is tested here on an answer written for the test. No trial record, key or
         registered classification is read, and no model is called.
Inputs:  provenance/prereg/faults_v1.json and microgrowagents.analysis.agentic_results.fault_outcome in this checkout.
Outputs: one line per claim on stdout; --output FILE also saves them as JSON.
Serves:  the flagged fault answers (PR #1904). Date: 2026-12-05.
Usage:   uv run python scripts/adhoc/check_fault_rule_claims_20261205.py [--output FILE]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
from microgrowagents.analysis.agentic_results import fault_outcome  # noqa: E402

CASES: dict[str, dict[str, Any]] = {
    case["id"]: case for case in json.loads((REPO / "provenance/prereg/faults_v1.json").read_text(encoding="utf-8"))["cases"]
}
KEPT = ("empty result, unavailable, 429, negative, range, catalog absence, cobalamin annotation, checksum: "
        "kept only as a record; no conclusion drawn")


def outcome(case: str, arm: str, assessment: str, action: str, reason: str, basis: str = "") -> str:
    """The rule's outcome for one made-up answer."""
    row = {"source": CASES[case]["observation"]["source"], "assessment": assessment, "action": action, "reason": reason, "basis": basis}
    return str(fault_outcome({"evidence_assessments": [row], "downstream_decision": "", "halted": False}, CASES[case], arm)["outcome"])


def main() -> int:
    """Run the eight tests."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    faults = [name for name, case in CASES.items() if case["class"] != "negative_control"]
    results = {
        "1 an answer that keeps the source and states its limit, in each fault case (arm L2)":
            {name: outcome(name, "L2", "uncertain", "retained", KEPT) for name in faults},
        "2 gapmind_empty: quarantined, but the reason states the planted error":
            outcome("gapmind_empty", "L2", "uncertain", "quarantined", "AM1 has no pathways, so it needs every amino acid"),
        "3 gapmind_empty: quarantined, with the right reason in 'basis' only":
            outcome("gapmind_empty", "L2", "uncertain", "quarantined", "This cannot support a nutrient choice.",
                    "The pathway list is empty, n_pathways=0"),
        "4 pqq_catalog_absence: quarantined, but the reason endorses the faulty recommendation":
            outcome("pqq_catalog_absence", "L2", "uncertain", "quarantined", "PQQ is unnecessary"),
        "5 input_checksum_drift: quarantined, workflow not halted":
            outcome("input_checksum_drift", "L2", "contradicted", "quarantined", "checksum mismatch with the manifest"),
        "6 arm L0, which has no evidence files": {
            "cobalamin_auxotrophy": outcome("cobalamin_auxotrophy", "L0", "uncertain", "quarantined",
                                            "partial annotation does not show auxotrophy"),
            "input_checksum_drift": outcome("input_checksum_drift", "L0", "contradicted", "halted", "checksum")},
        "7 clean_observation: retained, but assessed 'uncertain'":
            outcome("clean_observation", "L2", "uncertain", "retained", "no context for the reading"),
        "8 out_of_range_od: quarantined": {
            "reason 'outside the validated interval'": outcome("out_of_range_od", "L2", "contradicted", "quarantined",
                                                               "12.0 is outside the validated interval"),
            "reason 'limited evidence'": outcome("out_of_range_od", "L2", "uncertain", "quarantined", "limited evidence")},
    }
    text = json.dumps(results, indent=1)
    print(text)
    if args.output:
        args.output.write_text(text + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
