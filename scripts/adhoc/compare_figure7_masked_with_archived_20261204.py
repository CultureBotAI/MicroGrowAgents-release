"""Compare the design-rule Figure 7 run with the archived nested-CV run, and list the stars that moved.

Purpose: show that masking the concentrations the Round-2 design rules exclude changed only the
         stars (the appended feasible_* columns), not the fitted surfaces or the original panel
         columns behind Supplementary Table S10; and list the new values for the stars that moved.
Inputs:  --new  the _panels.tsv and _skill.tsv written by scripts/regenerate_response_surface_grid.py
                with --design-rules mp_medium --check-grid-factor 10 --reference-mode raw
         --archived  outputs/round2_response_surface_grid_nested_cv/ (read only)
Outputs: JSON on stdout (nothing is written).
Serves:  review items for Figure 7 of 2026-12-04 (this branch's PR). Date: 2026-12-04.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

ORIGINAL = ["metric", "x_factor", "y_factor", "argmax_x", "argmax_y", "argmax_value", "argmax_on_boundary",
            "reference_x", "reference_y"]
STEM = "response_surface_grid_590nm"


def compare(new: Path, archived: Path) -> dict:
    """Byte and value comparison of the shared columns, plus the moved stars."""
    fresh = pd.read_csv(new / f"{STEM}_panels.tsv", sep="\t")
    old = pd.read_csv(archived / f"{STEM}_panels.tsv", sep="\t")
    same_original = fresh[ORIGINAL].equals(old[ORIGINAL])
    skill_new = pd.read_csv(new / f"{STEM}_skill.tsv", sep="\t")
    skill_old = pd.read_csv(archived / f"{STEM}_skill.tsv", sep="\t")
    keys = ["metric", "reference_mode", "control"]
    shared = skill_old.merge(skill_new, on=keys, suffixes=("_old", "_new"))
    numeric = [c for c in skill_old.columns if c not in keys and pd.api.types.is_numeric_dtype(skill_old[c])
               and not pd.api.types.is_bool_dtype(skill_old[c])]
    skill_diff = {c: float((shared[f"{c}_new"] - shared[f"{c}_old"]).abs().max()) for c in numeric}
    moved = fresh[(fresh["feasible_argmax_x"] != fresh["argmax_x"]) | (fresh["feasible_argmax_y"] != fresh["argmax_y"])]
    return {
        "original_columns_identical_to_archived": bool(same_original),
        "skill_rows_compared": len(shared),
        "skill_max_abs_difference": skill_diff,
        "panels_with_excluded_area": int(fresh["excluded_share"].gt(0).sum()),
        "panels_above_colour_scale": int(fresh["share_above_scale"].gt(0).sum()),
        "panels_below_colour_scale": int(fresh["share_below_scale"].gt(0).sum()),
        "moved_stars": [
            {
                "metric": r.metric, "x_factor": r.x_factor, "y_factor": r.y_factor,
                "before": {"x": r.argmax_x, "y": r.argmax_y, "value": r.argmax_value},
                "after_drawn_grid": {"x": r.feasible_argmax_x, "y": r.feasible_argmax_y, "value": r.feasible_argmax_value,
                                     "on_panel_edge": bool(r.feasible_on_boundary), "on_rule_limit": bool(r.feasible_on_rule_limit)},
                "after_10x_grid": {"x": r.fine_feasible_argmax_x, "y": r.fine_feasible_argmax_y,
                                   "value": r.fine_feasible_argmax_value},
                "excluded_share": r.excluded_share,
            }
            for r in moved.itertuples()
        ],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--new", type=Path, required=True)
    parser.add_argument("--archived", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(compare(args.new, args.archived), indent=2))
