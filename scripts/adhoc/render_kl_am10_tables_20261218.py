#!/usr/bin/env python3
"""Print the AM10 tables of the knowledge-layer attribution report from a run's output files.

Purpose: the numbers of the section "A1 from the plated start points (AM10)" of
docs/exploratory/KNOWLEDGE_LAYER_ATTRIBUTION_20261119.md are copied from this script's output,
so the report shows how each was read from the run.
Input: an output directory of scripts/run_knowledge_layer_attribution.py that holds A1.json,
A1_AM10.json and A4_directional_AM10.tsv (argument 1). Read only.
Output: Markdown on stdout. Nothing is written.
Serves: #2280. Date: 2026-12-18.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd

LABEL = {"Phosphate": "Phosphate", "NH4": "(NH4)2SO4", "Co": "CoCl2", "Succinate": "Succinate",
         "Methanol": "Methanol", "PQQ": "PQQ"}
RESPONSE = {"E1": "E1 (590 nm AUC)", "max_Abs740_absolute": "740 nm peak", "AUC_740_mean": "740 nm AUC",
            "max_OD600_absolute": "600 nm peak"}


def num(x: float, digits: int = 3) -> str:
    text = f"{x:.{digits}f}"
    if float(text) == 0:   # no "-0.000"
        text = text.lstrip("-")
    return text.replace("-", "−")


def factor_table(result: dict[str, Any]) -> list[str]:
    lines = ["| Factor | Shapley (start → MP_plus) | 95% CI | HC2 95% CI (AM1) | One at a time from start | From MP_plus |",
             "| --- | ---: | --- | --- | ---: | ---: |"]
    for row in result["factors"]:
        lines.append(f"| {LABEL[row['factor']]} | {num(row['shapley'])} | {num(row['shapley_low'])}, {num(row['shapley_high'])} "
                     f"| {num(row['shapley_low_hc2'])}, {num(row['shapley_high_hc2'])} "
                     f"| {num(row['oat_from_mp'])} | {num(row['oat_from_mp_plus'])} |")
    lo, hi = result["total_ci"]
    lo2, hi2 = result["total_ci_hc2"]
    lines.append(f"| **Total** | **{num(result['total'])}** | {num(lo)}, {num(hi)} | {num(lo2)}, {num(hi2)} | | |")
    return lines


def totals_table(a1: dict[str, Any], ratios: dict[str, Any]) -> list[str]:
    lines = ["| Response | M3 | MQ | M1 | GP | Predicted % change (M3) |", "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for response, models in a1.items():
        pct = ratios[response]["predicted_pct"]   # None when the predicted response at the start is <= 0
        shown = "undefined" if pct is None else f"{num(pct, 1)}%"
        cells = " | ".join(num(models[m]["primary"]["total"]) for m in ("M3", "MQ", "M1", "GP"))
        lines.append(f"| {RESPONSE[response]} | {cells} | {shown} |")
    return lines


def interval_counts(a1: dict[str, Any]) -> list[str]:
    """Per factor: in how many of the response x model x variant cells the raw interval lies below 0,
    above 0, or includes 0."""
    lines = ["| Factor | Interval below 0 | Includes 0 | Above 0 | Cells |", "| --- | ---: | ---: | ---: | ---: |"]
    for factor in LABEL:
        below = above = cells = 0
        for models in a1.values():
            for variants in models.values():
                for result in variants.values():
                    row = next(r for r in result["factors"] if r["factor"] == factor)
                    cells += 1
                    below += row["shapley_high"] < 0
                    above += row["shapley_low"] > 0
        lines.append(f"| {LABEL[factor]} | {below} | {cells - below - above} | {above} | {cells} |")
    return lines


def distance_lines(distance: dict[str, Any]) -> list[str]:
    p, z = distance["primary"], distance["zero_level_extrapolation"]
    return [f"- Mahalanobis distance {num(p['mahalanobis'], 2)} ({num(z['mahalanobis'], 2)} at zero level); designs: "
            f"median {num(p['design_median_mahalanobis'], 2)}, maximum {num(p['design_max_mahalanobis'], 2)}.",
            f"- M3 leverage {num(p['leverage_M3'])} (designs' maximum {num(p['design_max_leverage_M3'])}); "
            f"M1 leverage {num(p['leverage_M1'])} (designs' maximum {num(p['design_max_leverage_M1'])})."]


def section(name: str, a1: dict[str, Any], distance: dict[str, Any], ratios: dict[str, Any]) -> list[str]:
    primary = a1["E1"]["M3"]["primary"]
    zero = a1["E1"]["M3"]["zero_level_extrapolation"]
    lo, hi = primary["f_start_ci"]
    out = [f"### {name}", "",
           f"E1, M3, primary: f(start) = {num(primary['f_start'])} ({num(lo)}, {num(hi)}), "
           f"f(MP_plus) = {num(primary['f_end'])}.", ""]
    out += factor_table(primary) + [""]
    out += [f"Zero-level total (E1, M3): {num(zero['total'])} ({num(zero['total_ci'][0])}, {num(zero['total_ci'][1])}).", ""]
    out += totals_table(a1, ratios) + [""] + interval_counts(a1) + [""] + distance_lines(distance) + [""]
    return out


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        raise SystemExit(f"usage: {Path(argv[0]).name} <output directory of the run>")
    root = Path(argv[1])
    registered = json.loads((root / "A1.json").read_text(encoding="utf-8"))
    amended = json.loads((root / "A1_AM10.json").read_text(encoding="utf-8"))
    reg_distance = {"primary": registered["distance"]["mp_primary"],
                    "zero_level_extrapolation": registered["distance"]["mp_zero_sensitivity"]}
    lines = section("registered (mp_primary)", registered["a1"], reg_distance, registered["ratio_to_48well"])
    for name, entry in amended["start_points"].items():
        lines += [f"<!-- {name}: {entry['amendment']}; primary point {entry['points']['primary']} -->"]
        lines += section(name, entry["a1"], entry["distance"], entry["ratio_to_48well"])
    a4 = pd.read_csv(root / "A4_directional_AM10.tsv", sep="\t")
    lines += ["### Directional statements at each start point", "",
              "| Start point | Statements | Id | Factor | Move (start → MP_plus, mM) | Expected sign (registered) | Shapley "
              "| 95% CI | Label | HC2 95% CI | HC2 label (AM1) | Registered label | Sensitivity agreement |",
              "| --- | --- | --- | --- | --- | --- | ---: | --- | --- | --- | --- | --- | --- |"]
    for r in a4.itertuples():
        lines.append(f"| {r.start_point} | {r.statement_table} | {r.id} | {LABEL[r.factor]} "
                     f"| {r.start_level:g} → {r.mp_plus_level:g} "
                     f"| {int(r.expected_sign):+d} ({int(r.registered_expected_sign):+d}) | {num(r.shapley)} "
                     f"| {num(r.low)}, {num(r.high)} | {r.label} | {num(r.low_hc2)}, {num(r.high_hc2)} "
                     f"| {r.label_hc2_AM1} | {r.registered_label} | {r.sensitivity_agreement} |")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
