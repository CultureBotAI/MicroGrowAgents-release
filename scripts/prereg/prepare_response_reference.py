"""Freeze evaluator-only response-surface sensitivity references before LLM runs."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from microgrowagents.analysis.agentic_evidence import digest
from microgrowagents.analysis.agentic_results import quadratic_sensitivity

STATISTICS = "outputs/plate_designs_v10_maxprooptblock_long__round2_results_experimental_analysis_absolute/v10_maxprooptblock_long__round2_results_replicate_statistics_absolute.tsv"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    reference = json.loads((ROOT / "provenance/prereg/reference_v1.json").read_text())
    design_path = ROOT / reference["winner_source"]["path"]
    if digest(design_path) != reference["winner_source"]["sha256"]:
        raise ValueError("design source differs from the frozen reference")
    with design_path.open() as stream:
        rows = sorted(csv.DictReader(stream), key=lambda row: row["condition"])
    with (ROOT / STATISTICS).open() as stream:
        statistics = {row["Condition_ID"]: row for row in csv.DictReader(stream, delimiter="\t")}
    names = reference["historical_factors"]
    columns = ["Phosphates", "NH4SO4", "CoCl2", "Succinate", "Methanol", "PQQ"]
    x = [[float(row[column]) for column in columns] for row in rows]
    responses = {
        "quadratic_absolute740": [
            float(statistics[row["condition"]]["max_Abs740_absolute"]) for row in rows
        ],
        "quadratic_delta590": [float(row["max_delta_590_mean"]) for row in rows],
    }
    value: dict[str, Any] = {
        "method": "standardized full quadratic OLS; normalized drop-factor R2 loss; all terms involving a factor removed together",
        "control_anchor": "retained",
        "conditions": [row["condition"] for row in rows],
        "sources": [
            {"path": str(path.relative_to(ROOT)), "sha256": digest(path)}
            for path in [design_path, ROOT / STATISTICS]
        ],
        "endpoints": {
            key: quadratic_sensitivity(x, response, names) for key, response in responses.items()
        },
        "limitation": "descriptive sensitivity, not a Sobol index or demonstrated predictive skill; threshold sensitivity uses the same 0.15/0.10 convention",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        stream.write(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")
    print(
        json.dumps(
            {
                key: {
                    name: row[name] for name in ["n", "r2", "loocv_q2", "normalized_contributions"]
                }
                for key, row in value["endpoints"].items()
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
