"""Record how Round-2 growth relates to each design factor, and how the 69 delivered designs fill their ranges.

Purpose: a tracked source for rank correlations, the levels of the five media carried forward, bin counts
         and the two feasibility rules. Computed independently of any other script.
Inputs:  the two tracked condition tables under provenance/prediction_error_supplement/inputs/
Outputs: provenance/reproduction/round2_factor_associations_2026-12-03.json (must not exist)
Serves:  the release records (PR #1904). Date: 2026-12-03.
Usage:   uv run --extra analysis python scripts/adhoc/record_round2_factor_associations_20261203.py
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

REPO = Path(__file__).resolve().parents[2]
OUTPUT = REPO / "provenance/reproduction/round2_factor_associations_2026-12-03.json"
INPUTS = {
    "raw": "provenance/prediction_error_supplement/inputs/surface_raw_conditions_590.tsv",
    "plate_adjusted": "provenance/prediction_error_supplement/inputs/surface_plate_conditions_590.tsv",
}
#: Factor -> column of the tables. CoCl2 and PQQ are in uM, the others in mM.
COLUMNS = {"Total_Phosphate": "Phosphates", "(NH4)2SO4": "NH4SO4", "CoCl2": "CoCl2",
           "Succinate": "Succinate", "Methanol": "Methanol", "PQQ": "PQQ"}
CARRIED = ["MPOB_008", "MPOB_041", "MPOB_045", "MPOB_058", "MPOB_068"]


def rounded(value: float) -> float:
    """Six significant digits."""
    return float(f"{value:.6g}")


def record() -> dict[str, Any]:
    """The whole record."""
    tables = {name: pd.read_csv(REPO / path, sep="\t").query("condition != 'ctrl_media'") for name, path in INPUTS.items()}
    design = tables["raw"].set_index("condition")[list(COLUMNS.values())]
    correlations: dict[str, Any] = {}
    for name, table in tables.items():
        correlations[name] = {}
        for factor, column in COLUMNS.items():
            result = stats.spearmanr(table[column], table["auc_above_baseline"])
            correlations[name][factor] = {"rho": rounded(result.statistic), "p": rounded(result.pvalue)}
    growth = {name: table.set_index("condition").auc_above_baseline for name, table in tables.items()}
    pair = stats.spearmanr(design.Methanol, design.Succinate)
    offsets = (growth["raw"] - growth["plate_adjusted"]).round(6).value_counts().sort_index()
    osmolarity = 3 * design.Phosphates + 3 * design.NH4SO4 + 3 * design.Succinate + design.Methanol
    ratio = (design.Methanol + design.Succinate) / design.NH4SO4
    return {
        "schema_version": 1,
        "record_date": "2026-12-03",
        "generator": "scripts/adhoc/record_round2_factor_associations_20261203.py",
        "inputs": {name: {"path": path, "sha256": hashlib.sha256((REPO / path).read_bytes()).hexdigest()}
                   for name, path in INPUTS.items()},
        "designs": "the 69 delivered designs; the shared control is left out",
        "units": "CoCl2 and PQQ in uM, the other factors in mM",
        "rank_correlation_with_growth_area": correlations,
        "correlation_note": "Spearman, two-sided p, not adjusted for six factors. A rank correlation cannot show an "
                            "optimum inside a range, and the factors were varied together.",
        "media_carried_forward": {name: {factor: rounded(design.loc[name, column]) for factor, column in COLUMNS.items()}
                                  for name in CARRIED},
        "designs_with_total_phosphate_below_10_mM": {
            "among_the_ten_with_most_growth": {
                name: int((design.Phosphates[values.nlargest(10).index] < 10).sum()) for name, values in growth.items()},
            "among_all_69": int((design.Phosphates < 10).sum()),
        },
        "rank_correlation_of_methanol_and_succinate_levels": {"rho": rounded(pair.statistic), "p": rounded(pair.pvalue)},
        "growth_area_subtracted_by_the_plate_adjustment": [
            {"value": rounded(value), "designs": int(n)} for value, n in offsets.items()],
        "designs_per_tenth_of_range": {factor: np.histogram(design[column], bins=10)[0].tolist() for factor, column in COLUMNS.items()},
        "bin_definition": "ten equal-width bins between the smallest and largest delivered level of each factor",
        "feasibility_rules": {
            "osmolarity_proxy": "3*Total_Phosphate + 3*(NH4)2SO4 + 3*Succinate + Methanol <= 800 mM",
            "carbon_to_nitrogen_proxy": "2 < (Methanol + Succinate) / (NH4)2SO4 < 100",
            "designs_meeting_both": int(((osmolarity <= 800) & (ratio > 2) & (ratio < 100)).sum()),
            "largest_osmolarity_proxy_mM": rounded(osmolarity.max()),
            "smallest_ratio": rounded(ratio.min()),
            "largest_ratio": rounded(ratio.max()),
        },
    }


if __name__ == "__main__":
    with OUTPUT.open("x", encoding="utf-8") as handle:
        handle.write(json.dumps(record(), indent=2) + "\n")
    print(f"wrote {OUTPUT.relative_to(REPO)}")
