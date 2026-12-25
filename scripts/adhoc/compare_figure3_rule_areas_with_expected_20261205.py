#!/usr/bin/env python3
"""Compare a rule-areas run of Figure 3 with the values the manuscript session expected.

Purpose: the request of 2026-12-05 gives, for each upper panel, the black area, the black grid
         nodes, the lowest pass share, the candidates and delivered conditions in the black
         area, and the numbers of gaps and of edge-touching gaps, from the manuscript session's
         own test of its renderer on replayed candidates. This sets a real run beside them.
Inputs:  a run folder written by render_figure3_rule_areas_micromolar_20261205.py (its
         rule_areas.json and closed_gap_outline_checks.json), and --expected, the manuscript
         session's renderer_test.json (read only), which holds one block per pass share.
Outputs: one JSON object on stdout, and in --output when given (outside the checkout): the
         number of values expected and compared, the expected fields a run does not write and
         so were not compared, and every value that differs. Exit status 1 on a difference.
Serves:  the Figure 3 rule-areas request of 2026-12-05 (#1951). Date: 2026-12-05.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

#: Expected field -> the same quantity in this run, and the largest difference that counts as equal:
#: half a unit of the last decimal the expected value is given to (3 for the area, 5 for the share).
FIELDS = {
    "black_area_pct": ("black_percent_of_panel", 0.0005),
    "black_nodes": ("black_nodes", 0),
    "min_share": ("minimum_pass_share_on_grid", 0.000005),
    "candidates_in_black": ("candidates_in_black_area", 0),
    "delivered_in_black": ("delivered_in_black_area", 0),
    "gaps": ("gaps", 0),
    "edge_touching_gaps": ("edge_touching_gaps", 0),
}


def measured(record: dict[str, Any], gap_checks: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Per panel, the run's values under the names of FIELDS."""
    found = {}
    for key, row in record["black_areas"]["panels"].items():
        gaps = gap_checks["panels"][key]
        found[key] = dict(row) | {"gaps": len(gaps), "edge_touching_gaps": sum(bool(g["edge_touching"]) for g in gaps)}
    return found


def differences(record: dict[str, Any], gap_checks: dict[str, Any], expected: dict[str, Any]) -> dict[str, Any]:
    """Every expected value that the run does not reproduce."""
    block = expected["thresholds"].get(f"{record['min_pass_share']:g}")
    if block is None:
        raise SystemExit(f"no expected values for a pass share of {record['min_pass_share']:g}")
    found = measured(record, gap_checks)
    if sorted(block) != sorted(found):
        raise SystemExit(f"panels differ: expected {sorted(block)}, run {sorted(found)}")
    compared, differing = 0, []
    for key, want in block.items():
        if want.get("panel") != found[key]["panel"]:
            raise SystemExit(f"{key}: expected panel {want.get('panel')}, run {found[key]['panel']}")
        for field, (name, tolerance) in FIELDS.items():
            if field not in want:
                raise SystemExit(f"{key}: the expected values have no {field}; stopping")
            compared += 1
            if abs(want[field] - found[key][name]) > tolerance:
                differing.append({"panel": key, "value": field, "expected": want[field], "run": found[key][name]})
    not_compared = sorted({field for want in block.values() for field in want} - set(FIELDS) - {"panel"})
    return {"min_pass_share": record["min_pass_share"],
            "values_expected": sum(len(want) - 1 for want in block.values()), "values_compared": compared,
            "expected_fields_not_compared": not_compared, "values_differing": differing,
            "expected_versions": expected.get("versions"), "run_versions": record.get("versions")}


def main() -> int:
    """Parse the arguments, compare, and report."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("run", type=Path, help="a folder written by the rule-areas wrapper")
    parser.add_argument("--expected", type=Path, required=True, help="the manuscript session's renderer_test.json")
    parser.add_argument("--output", type=Path, help="also write the result to this file, outside the checkout")
    args = parser.parse_args()
    record = json.loads((args.run / "rule_areas.json").read_text(encoding="utf-8"))
    gap_checks = json.loads((args.run / "closed_gap_outline_checks.json").read_text(encoding="utf-8"))
    result = differences(record, gap_checks, json.loads(args.expected.read_text(encoding="utf-8")))
    text = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        args.output.write_text(text, encoding="utf-8")
    print(text, end="")
    return 1 if result["values_differing"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
