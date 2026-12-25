#!/usr/bin/env python3
"""Compare the operator's table of 48-well media (reply of 2026-12-16) with the round-2 design.

Purpose: the operator's reply of 2026-12-16 attaches a table of six factor concentrations
         for seven media on the 48-well plate, with no units. This looks up each condition
         in round 2's per-condition roll-up (ent:r2_condition_rollup, which holds the
         designed concentrations by condition id) and prints both sets of values side by
         side, so the record can say whether the table restates the design and in which
         units. The table's control row is compared with the roll-up's control,
         ctrl_media; that the two are the same medium is read from the values. A condition
         the roll-up does not hold is printed as given.
Inputs:  the table, typed below from the image attachment (values as shown there);
         argv[1], a CSV with a condition identifier column and the six factor columns.
Outputs: per condition and factor: the operator's value, the design's value, and whether
         they agree to the operator's printed precision. Exit 1 if any differs.
Serves:  the record of the operator's reply of 2026-12-16. Date: 2026-12-16.
Usage:   uv run python scripts/adhoc/compare_operator_48well_table_with_design_20261216.py \
             data/experimental/plate_designs_v10_maxprooptblock_long__round2_results/condition_design_outputs_merged.csv
"""

from __future__ import annotations

import csv
from pathlib import Path
import sys

FACTORS = ("Phosphates", "NH4SO4", "CoCl2", "Succinate", "Methanol", "PQQ")
OPERATOR = {  # as shown in the attachment; "(blank)" is None
    "MPOB_008": ("6.061", "9.812", "0.000917", "18.655", "66.293", "0.000118"),
    "MPOB_058": ("2.354", "13.167", "0.074869", "7.727", "141.377", "0.000362"),
    "MPOB_045": ("0.587", "41.842", "0.047592", "65.975", "233.637", "0.004894"),
    "MPOB_041": ("8.164", "11.270", "0.026385", "4.788", "353.778", "0.003283"),
    "MPOB_068": ("1.504", "26.856", "0.034831", "41.150", "258.401", "0.000242"),
    "control_MBOP": ("25", "50", "0.001", "15", "125", "0.001"),
    "MP": ("30", "8", "0.002", None, "50", "0"),
}


SAME_AS = {"control_MBOP": "ctrl_media"}  # the table's label: the roll-up's label


def _decimals(text: str) -> int:
    return len(text.split(".")[1]) if "." in text else 0


def main() -> int:
    rows = list(csv.DictReader(Path(sys.argv[1]).open(newline="", encoding="utf-8")))
    header = list(rows[0])
    print("columns:", header)
    id_column = next(c for c in header if any(str(r[c]).strip() == "MPOB_008" for r in rows))
    columns = {f: next(c for c in header if c.lower().replace("_", "").startswith(f.lower()[:5])) for f in FACTORS}
    by_id = {r[id_column].strip(): r for r in rows}
    status = 0
    for condition, values in OPERATOR.items():
        row = by_id.get(SAME_AS.get(condition, condition))
        if row is None:
            print(f"{condition}: not in the file; operator gives {values}")
            continue
        for factor, shown in zip(FACTORS, values):
            design = float(row[columns[factor]])
            agrees = shown is not None and round(design, _decimals(shown)) == float(shown)
            status |= 0 if agrees else 1
            print(f"{condition} {factor}: operator {shown}  design {design!r} ({columns[factor]})  {'agrees' if agrees else 'DIFFERS'}")
    return status


if __name__ == "__main__":
    raise SystemExit(main())
