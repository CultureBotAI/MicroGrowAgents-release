#!/usr/bin/env python3
"""Probe: ART's held-out error at 590 nm on condition means, beside the 590 nm benchmark.

Purpose: inform the owner's open question in #1787 (may ART's 590 nm score be compared
    with the 590 nm benchmark?). ART's delivered score is over wells; the benchmark's is
    over condition means. ART gives every replicate of a design one held-out prediction, so
    its error can also be taken over condition means. This probe does that, and scores the
    benchmark's saved predictions on the same conditions. It is exploratory: nothing here
    is a recorded result, and the two cross-validation schemes still differ (ten folds of
    designs for ART; one condition left out at a time for the benchmark).
Inputs (tracked, read-only): provenance/art_590_prediction_errors/inputs/*.csv and
    provenance/prediction_error_supplement/inputs/benchmark_predictions_590.tsv.
Output: JSON on stdout.
Serves: #1787. Date: 2026-11-24.

Superseded the same day: the owner allowed the comparison, and it is now a recorded result of
``scripts/summarize_art_590_prediction_errors.py``. This probe is kept because its output was
quoted in #1787 when the question was put to the owner.
"""

from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from microgrowagents.analysis.prediction_error_summary import point_metrics  # noqa: E402

ART = REPO / "provenance/art_590_prediction_errors/inputs"
BENCH = REPO / "provenance/prediction_error_supplement/inputs/benchmark_predictions_590.tsv"


def rows(path: Path, delimiter: str) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle, delimiter=delimiter))


def scores(y: np.ndarray, prediction: np.ndarray) -> dict[str, float]:
    m = point_metrics(y, prediction)
    out = {"n": int(len(y)), "r2": round(float(m["r2"]), 4), "rmse": round(float(m["rmse"]), 4),
           "mae": round(float(m["mae"]), 4)}
    if m.get("spearman") is not None:
        out["spearman"] = round(float(m["spearman"]), 4)
    return out


def main() -> int:
    training = rows(ART / "art_training_590.csv", ",")
    wells = np.array([float(r["AUC_590"]) for r in training])
    designs = [r["Line Name"].rsplit("-r", 1)[0] for r in training]
    ensemble = next(r for r in rows(ART / "art_cv_590.csv", ",") if r["Name"] == "Ensemble Model (L1)")
    predicted = np.array([float(v) for v in ensemble["Predictions"].strip()[1:-1].split()])
    by_design: dict[str, list[tuple[float, float]]] = defaultdict(list)
    for design, y, p in zip(designs, wells, predicted):
        by_design[design].append((y, p))
    names = sorted(by_design)
    art_mean = np.array([np.mean([y for y, _ in by_design[d]]) for d in names])
    art_pred = np.array([by_design[d][0][1] for d in names])

    bench = rows(BENCH, "\t")
    key = "condition" if "condition" in bench[0] else next(iter(bench[0]))
    target = next(c for c in bench[0] if c.lower().startswith("y") or "observed" in c.lower()
                  or c == "AUC_590_mean")
    models = [c for c in bench[0] if c not in (key, target, "fold")]
    by_condition = {r[key]: r for r in bench}
    shared = [d for d in names if d in by_condition]
    result: dict[str, Any] = {
        "art_wells": scores(wells, predicted),
        "art_condition_means": scores(art_mean, art_pred),
        "conditions_in_art": len(names), "conditions_in_benchmark": len(bench),
        "shared_conditions": len(shared),
        "target_agreement_on_shared_max_abs_difference": round(float(max(
            abs(float(by_condition[d][target]) - art_mean[names.index(d)]) for d in shared)), 6),
        "benchmark_all_conditions": {}, "benchmark_on_shared_conditions": {},
        "art_on_shared_conditions": scores(
            np.array([art_mean[names.index(d)] for d in shared]),
            np.array([art_pred[names.index(d)] for d in shared])),
    }
    for model in models:
        y_all = np.array([float(r[target]) for r in bench])
        p_all = np.array([float(r[model]) for r in bench])
        result["benchmark_all_conditions"][model] = scores(y_all, p_all)
        y_s = np.array([float(by_condition[d][target]) for d in shared])
        p_s = np.array([float(by_condition[d][model]) for d in shared])
        result["benchmark_on_shared_conditions"][model] = scores(y_s, p_s)
    print(json.dumps(result, indent=2))
    return 0


def paired_differences() -> dict[str, object]:
    """Paired bootstrap over the shared conditions: ART minus each benchmark model."""
    from microgrowagents.analysis.prediction_error_summary import paired_error_bootstrap

    training = rows(ART / "art_training_590.csv", ",")
    ensemble = next(r for r in rows(ART / "art_cv_590.csv", ",") if r["Name"] == "Ensemble Model (L1)")
    predicted = [float(v) for v in ensemble["Predictions"].strip()[1:-1].split()]
    by_design: dict[str, list[tuple[float, float]]] = defaultdict(list)
    for row, p in zip(training, predicted):
        by_design[row["Line Name"].rsplit("-r", 1)[0]].append((float(row["AUC_590"]), p))
    bench = {r["condition"]: r for r in rows(BENCH, "\t")}
    shared = sorted(d for d in by_design if d in bench)
    y = np.array([float(bench[d]["observed"]) for d in shared])
    predictions = {"ART": np.array([by_design[d][0][1] for d in shared])}
    for model in ("pred_RandomForest", "pred_GradientBoosting", "pred_GaussianProcess"):
        predictions[model] = np.array([float(bench[d][model]) for d in shared])
    draws = paired_error_bootstrap(y, predictions, 2000, 0)
    out: dict[str, object] = {"n": len(shared), "iterations": 2000, "seed": 0}
    for model in list(predictions)[1:]:
        for error in ("rmse", "mae"):
            difference = draws["ART"][error] - draws[model][error]
            low, high = np.percentile(difference, [2.5, 97.5])
            out[f"ART_minus_{model}_{error}"] = [round(float(low), 4), round(float(high), 4)]
    return out


if __name__ == "__main__":
    if "--differences" in sys.argv:
        print(json.dumps(paired_differences(), indent=2))
        raise SystemExit(0)
    raise SystemExit(main())
