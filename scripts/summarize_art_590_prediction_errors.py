#!/usr/bin/env python3
"""Summarize the held-out prediction error of the delivered 590 nm ART run (#1787).

The owner asked on 2026-11-24 for the 590 nm ART results to be analysed here. The run's
cross-validated metrics and its training table are tracked, unchanged, under
``provenance/art_590_prediction_errors/inputs`` with a source record. This script applies
the method of ``scripts/summarize_retained_prediction_errors.py`` to them: errors pooled
over held-out wells, and percentile intervals from resamples of whole designs. That
script summarizes the 590 nm benchmark and surfaces in its own folder; this is a sibling.

It also sets ART beside the 590 nm benchmark of that supplement (owner decision of
2026-11-24): at condition level, on the conditions both have, with the paired difference
in error and no claim that one model predicts better than another.

No model is fitted, no delivered script is run and no model file is read. The inputs are
checked before use: their bytes against the source record, the designs and their six
factor values against the 590 nm condition table of that supplement (#1805), each stated
metric against its own prediction array, and the benchmark's saved predictions against
the pin its own supplement holds. Two files of that supplement are read, each only as its
source record pins it; no file of another ART run is read.

Usage, from an installed checkout, into an absent destination:

    uv run python scripts/summarize_art_590_prediction_errors.py \\
      --output-dir outputs/reproduction/art-590-prediction-errors --iterations 2000 --seed 0

``--iterations`` sets the resamples of the well-level table. The condition-level section
always uses ``CONDITION_DRAWS`` resamples of conditions, with the same seed.
"""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import importlib.metadata
import json
import math
from pathlib import Path
import platform
import subprocess
import sys
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from microgrowagents.analysis.archived_reasoning_replay import _publish  # noqa: E402
from microgrowagents.analysis.prediction_error_summary import (  # noqa: E402
    paired_error_bootstrap,
    point_metrics,
)
from scripts import summarize_retained_prediction_errors as base  # noqa: E402

INPUTS = ROOT / "provenance/art_590_prediction_errors"
EXISTING = ROOT / "provenance/prediction_error_supplement"
FILES = {"art_cv_590.csv", "art_training_590.csv"}
FACTORS = ("Phosphates", "NH4SO4", "CoCl2", "Succinate", "Methanol", "PQQ")
#: The reference of the factor check: one row per condition, with the six factors and the
#: number of wells, as the benchmark supplement's source record pins it (#1805).
CONDITION_TABLE = "surface_raw_conditions_590.tsv"
#: The ART table gives these two factors in mM and the condition table gives them in µM:
#: the ART value times this scale is the table's value. The other four are in one unit.
FACTOR_SCALE = {"CoCl2": 1000.0, "PQQ": 1000.0}
#: Relative tolerance for the two scaled factors only. Measured on 2026-11-25: the scaled
#: values equal the table's with no difference at all, so this allows rounding of the
#: product and nothing else. The four unscaled factors are compared as numbers.
SCALE_TOLERANCE = 1e-12
#: The design the delivered run left out of training (its decision D1 of 2026-11-22).
EXCLUDED = "MPOB_001"
UNITS = "delivered AUC_590 units (net of the first read, 48 h)"
#: The benchmark's saved held-out predictions, one row per condition, as its supplement pins them.
BENCHMARK = "benchmark_predictions_590.tsv"
BENCHMARK_MODELS = {"pred_RandomForest": "Random forest",
                    "pred_GradientBoosting": "Gradient boosting",
                    "pred_GaussianProcess": "Gaussian process"}
ENSEMBLE = "Ensemble Model (L1)"
ART_LABEL = "ART ensemble"
#: The benchmark's observed condition means are written to a few decimals. A larger gap from
#: the mean of ART's wells would mean the two were scored against different quantities.
TARGET_TOLERANCE = 1e-3
CONDITION_UNITS = "condition means of delivered AUC_590 units (net of the first read, 48 h)"
#: Resamples for the condition-level section. One interval ends within 0.01 of zero, so the
#: Monte Carlo error of 2,000 draws would decide which side of zero it falls on (#1807).
CONDITION_DRAWS = 100_000
MODELS = {"Neural Regressor", "Random Forest Regressor", "Support Vector Regressor",
          "Kernel Ridge Regressor", "K-NN Regressor", "Gaussian Process Regressor",
          "Gradient Boosting Regressor", "Ensemble Model (L1)"} | {
              f"TPOT Regressor {i}" for i in range(1, 9)}


def _shown(name: str) -> str:
    """The repository path of a file of the existing supplement, for a receipt."""
    path = EXISTING / "inputs" / name
    return str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else name


def _pinned(name: str) -> tuple[bytes, dict[str, Any]]:
    """A file of the existing supplement, read only as that supplement's record pins it."""
    pin = json.loads((EXISTING / "sources.json").read_text())["inputs"][name]
    content = (EXISTING / "inputs" / name).read_bytes()
    if base.sha(content) != pin["sha256"] or len(content) != pin["size_bytes"]:
        raise ValueError(f"SHA256/size mismatch: {name} of the existing supplement")
    return content, {"path": _shown(name), "sha256": pin["sha256"],
                     "size_bytes": pin["size_bytes"]}


def _same_factor(factor: str, value: float, expected: float) -> bool:
    """Whether a well's factor value is the condition table's, in the table's unit."""
    scale = FACTOR_SCALE.get(factor)
    if scale is None:
        return value == expected
    return math.isclose(value * scale, expected, rel_tol=SCALE_TOLERANCE, abs_tol=0.0)


def load(directory: Path) -> tuple[base.Dataset, dict[str, Any]]:
    """Verify the two inputs and return the 590 nm ART population."""
    contract_bytes = (directory / "sources.json").read_bytes()
    contract = json.loads(contract_bytes)
    if contract["schema_version"] != 1 or set(contract["inputs"]) != FILES:
        raise ValueError("Unsupported or incomplete source inventory")
    inputs: dict[str, bytes] = {}
    for name, record in contract["inputs"].items():
        content = (directory / "inputs" / name).read_bytes()
        if base.sha(content) != record["sha256"] or len(content) != record["size_bytes"]:
            raise ValueError(f"SHA256/size mismatch: {name}")
        inputs[name] = content

    training = base.read_table(inputs["art_training_590.csv"], ",")
    identities = base.unique_ids(training, "Line Name")
    groups = [name.rsplit("-r", 1)[0] for name in identities]
    sizes = Counter(groups)
    expected_groups = base.CONDITIONS - {EXCLUDED}
    if (set(sizes) != expected_groups or sizes["ctrl_media"] != 16
            or any(size != 4 for name, size in sizes.items() if name != "ctrl_media")):
        raise ValueError("ART replicate/group inventory mismatch")

    # The condition table has no wells, so the well names are checked here: the replicates
    # of a design are numbered from 1 without a gap, r1 to r4 and r1 to r16 for the control.
    labels: dict[str, list[str]] = {}
    for name, group in zip(identities, groups):
        labels.setdefault(group, []).append(name.rpartition("-r")[2] if "-r" in name else "")
    misnumbered = [group for group, found in labels.items()
                   if sorted(found) != sorted(str(i) for i in range(1, len(found) + 1))]
    if misnumbered:
        raise ValueError(f"{len(misnumbered)} designs have replicates not numbered from 1 "
                         "to their number of wells")

    # The condition table is an input of this check too: use it only as its own supplement
    # pins it.
    reference_bytes, reference_pin = _pinned(CONDITION_TABLE)
    reference_rows = base.read_table(reference_bytes, "\t")
    reference = dict(zip(base.unique_ids(reference_rows, "condition"), reference_rows))
    unknown = sorted(set(groups) - set(reference))
    if unknown:
        raise ValueError(f"{len(unknown)} designs are not in the 590 nm condition table")
    miscounted = [name for name, size in sizes.items() if int(reference[name]["n_wells"]) != size]
    if miscounted:
        raise ValueError(f"{len(miscounted)} designs have a number of wells other than the "
                         "590 nm condition table's")
    differing = sum(1 for row, group in zip(training, groups) for factor in FACTORS
                    if not _same_factor(factor, float(row[factor]),
                                        float(reference[group][factor])))
    if differing:
        raise ValueError(f"{differing} factor values differ from the 590 nm condition table")
    absent = sorted(set(reference) - set(groups))
    if absent != [EXCLUDED]:
        raise ValueError(f"conditions of the 590 nm condition table absent here: {absent}; "
                         f"expected only {EXCLUDED}")

    y = base.vector(training, "AUC_590")
    cv = base.read_table(inputs["art_cv_590.csv"], ",")
    if set(base.unique_ids(cv, "Name")) != MODELS:
        raise ValueError("ART model inventory mismatch")
    predictions: dict[str, np.ndarray] = {}
    worst = {"MAE": 0.0, "MSE": 0.0, "$R^2$": 0.0}
    for row in cv:
        text = row["Predictions"].strip()
        if not text.startswith("[") or not text.endswith("]"):
            raise ValueError("Malformed ART prediction array")
        prediction = np.asarray([float(value) for value in text[1:-1].split()])
        if len(prediction) != len(y):
            raise ValueError(f"{row['Name']}: {len(prediction)} predictions for {len(y)} wells")
        metrics = point_metrics(y, prediction)
        for value, field in ((metrics["mae"], "MAE"), (metrics["rmse"] ** 2, "MSE"),
                             (metrics["r2"], "$R^2$")):
            base.check_close(float(value), float(row[field]), f"ART {field}", 1e-8)
            worst[field] = max(worst[field], abs(float(value) - float(row[field])))
        # ART gives every replicate of a design the same held-out prediction. Requiring that
        # ties the grouping of wells into designs, and so the resampling groups, to the rows
        # that were scored: a table in which one well's name moved to another design does not
        # pass. It does not tell two whole designs apart if their names were exchanged, and no
        # number here depends on that.
        per_design: dict[str, set[float]] = {}
        for group, value in zip(groups, prediction):
            per_design.setdefault(group, set()).add(float(value))
        split = sum(1 for values in per_design.values() if len(values) != 1)
        if split:
            raise ValueError(f"{row['Name']}: {split} designs carry more than one held-out "
                             "prediction; the grouping of wells does not match the scored rows")
        predictions[row["Name"]] = prediction
    dataset = base.Dataset("art_590", y, predictions, identities, UNITS, groups=groups,
                           excluded_identities=(EXCLUDED,))
    return dataset, {
        "sources_sha256": base.sha(contract_bytes),
        "inputs": contract["inputs"],
        "reference_condition_table": reference_pin,
        "one_held_out_prediction_per_design": True,
        "factor_values_that_differ_from_the_condition_table": differing,
        "factor_unit_scale": {
            "art_value_times_scale_equals_table_value": dict(FACTOR_SCALE),
            "art_table_unit": "millimolar", "condition_table_unit": "micromolar",
            "relative_tolerance": SCALE_TOLERANCE,
            "columns_compared_as_written": [f for f in FACTORS if f not in FACTOR_SCALE],
        },
        "conditions_of_the_table_absent_here": absent,
        "stated_metric_max_absolute_difference": worst,
    }


def load_benchmark() -> tuple[dict[str, dict[str, float]], dict[str, Any]]:
    """The 590 nm benchmark's saved held-out predictions, checked against their own pin.

    Returns ``{condition: {"observed": ..., <model label>: ...}}`` and the pin.
    """
    content, pin = _pinned(BENCHMARK)
    rows = base.read_table(content, "\t")
    if set(base.unique_ids(rows, "condition")) != base.CONDITIONS:
        raise ValueError("benchmark condition inventory mismatch")
    table = {row["condition"]: {"observed": float(row["observed"]),
                                **{label: float(row[column])
                                   for column, label in BENCHMARK_MODELS.items()}}
             for row in rows}
    if not all(np.isfinite(list(values.values())).all() for values in table.values()):
        raise ValueError("non-finite value in the benchmark predictions")
    return table, pin


def condition_level(dataset: base.Dataset, benchmark: dict[str, dict[str, float]],
                    iterations: int, seed: int) -> dict[str, Any]:
    """ART's ensemble beside the benchmark models, on the condition means both have.

    ART gives every replicate of a design one held-out prediction, so its error can be taken
    over conditions: that prediction against the condition mean. The benchmark models are
    scored from their saved predictions on the same conditions and against the same target,
    the benchmark's observed condition mean. The differences are ART minus each model, with
    intervals from one set of resampled conditions shared by all models. Each difference
    carries two intervals, the percentile one and the basic one (twice the estimate minus
    the percentile bounds), because for a skewed difference they can disagree about zero.
    """
    if not dataset.groups:
        raise ValueError("the dataset names no design for its wells")
    wells: dict[str, list[float]] = {}
    held: dict[str, float] = {}
    for group, observed_value, prediction in zip(dataset.groups, dataset.y,
                                                 dataset.predictions[ENSEMBLE]):
        wells.setdefault(group, []).append(float(observed_value))
        if held.setdefault(group, float(prediction)) != float(prediction):
            raise ValueError(f"{group} carries more than one held-out prediction")
    shared = sorted(set(wells) & set(benchmark))
    observed = np.asarray([benchmark[name]["observed"] for name in shared])
    means = np.asarray([float(np.mean(wells[name])) for name in shared])
    gap = float(np.max(np.abs(means - observed)))
    if gap > TARGET_TOLERANCE:
        raise ValueError(f"condition means differ from the benchmark's target by up to {gap:.3g}; "
                         "the two were not scored against the same quantity")
    predictions = {ART_LABEL: np.asarray([held[name] for name in shared])}
    for label in BENCHMARK_MODELS.values():
        predictions[label] = np.asarray([benchmark[name][label] for name in shared])
    draws = paired_error_bootstrap(observed, predictions, iterations, seed)
    rows: list[dict[str, Any]] = []
    for label, prediction in predictions.items():
        metrics: dict[str, Any] = dict(point_metrics(observed, prediction))
        # No top-k column beside a comparison that names no winner.
        metrics.pop("precision_at_k", None)
        metrics.pop("precision_at_k_reason", None)
        metrics.update(dataset="art_590_beside_benchmark_590", model=label, units=CONDITION_UNITS)
        for error in ("rmse", "mae"):
            metrics[f"{error}_ci95"] = np.percentile(draws[label][error], [2.5, 97.5]).tolist()
        rows.append(metrics)
    by_model = {row["model"]: row for row in rows}
    differences: list[dict[str, Any]] = []
    for label in BENCHMARK_MODELS.values():
        for error in ("rmse", "mae"):
            low, high = np.percentile(draws[ART_LABEL][error] - draws[label][error],
                                      [2.5, 97.5]).tolist()
            estimate = by_model[ART_LABEL][error] - by_model[label][error]
            basic = [2 * estimate - high, 2 * estimate - low]
            differences.append({
                "model": label, "error": error, "art_minus_model": estimate,
                "ci95": [low, high], "interval_includes_zero": bool(low <= 0.0 <= high),
                "ci95_basic": basic,
                "basic_interval_includes_zero": bool(basic[0] <= 0.0 <= basic[1])})
    return {
        "n": len(shared), "units": CONDITION_UNITS, "iterations": iterations,
        "target": "the benchmark's observed condition means",
        "target_max_absolute_difference_from_art_well_means": gap,
        "conditions_scored_by_the_benchmark_and_absent_from_art": sorted(set(benchmark) - set(wells)),
        "metrics": rows, "differences": differences,
    }


def summarize(dataset: base.Dataset, iterations: int, seed: int) -> dict[str, Any]:
    """Pooled held-out errors with intervals; no ranking metrics and no paired comparison.

    The errors are replicate-level, so condition-ranking metrics are not adopted, and no
    all-pairs comparison among ART's models is added.
    """
    draws = paired_error_bootstrap(dataset.y, dataset.predictions, iterations, seed,
                                   groups=dataset.groups)
    rows: list[dict[str, Any]] = []
    for label, prediction in dataset.predictions.items():
        metrics: dict[str, Any] = dict(point_metrics(dataset.y, prediction))
        metrics.update(dataset=dataset.name, model=label, units=dataset.units)
        metrics["fold_mean_skill"] = None
        metrics["spearman"] = None
        metrics["precision_at_k"] = None
        metrics["precision_at_k_reason"] = (
            "Replicate-level ART errors; condition-ranking metrics not adopted here.")
        for error in ("rmse", "mae"):
            metrics[f"{error}_ci95"] = np.percentile(draws[label][error], [2.5, 97.5]).tolist()
        rows.append(metrics)
    coverage = [{"dataset": dataset.name, "n": len(dataset.y), "units": dataset.units,
                 "groups": len(set(dataset.groups or [])),
                 "excluded_identities": list(dataset.excluded_identities)}]
    return {"metrics": rows, "paired_differences": [], "coverage": coverage}


def report(summary: dict[str, Any], checks: dict[str, Any], iterations: int, seed: int) -> bytes:
    """A technical account: what was scored, how, and what the numbers do not show."""
    coverage = summary["coverage"][0]
    scale = checks["factor_unit_scale"]
    lines = [
        "# Held-out prediction error of the delivered 590 nm ART run", "",
        "A retrospective summary of delivered predictions. No model was fitted here, no",
        "delivered script was run and no model file was read.", "",
        "## What was scored", "",
        f"n={coverage['n']} wells of {coverage['groups']} designs; units: {coverage['units']}.",
        f"The delivered run left one design, {EXCLUDED}, out of its training table (4 wells).",
        "The six factor columns equal those of the 590 nm condition table of the other",
        "supplement for every well, with CoCl2 and PQQ converted from mM to µM.",
        "The run was made on 2026-11-22 and 2026-11-23, after the Round-2 analyses, with 10",
        "cross-validation partitions and seed 10, as its own records state. The owner decided",
        "on 2026-11-24 that the date and the excluded design are said wherever this score is",
        "reported (#1787).", "",
        "Every replicate of a design carries the same held-out prediction, and the error in",
        "the table below is taken over wells. The 590 nm benchmark of the other supplement is",
        "scored over condition means, so the well-level figures are not set beside it. The",
        "comparison is made at condition level, in its own section.", "",
        "## Checks made before scoring", "",
        "- input bytes against the source record;",
        "- the replicates of every design numbered from 1 to its number of wells, and that",
        "  number against the 590 nm condition table;",
        "- factor values that differ from the 590 nm condition table: "
        f"{checks['factor_values_that_differ_from_the_condition_table']}. CoCl2 and PQQ are",
        "  in mM here and in µM there, so they are compared after multiplying by "
        f"{scale['art_value_times_scale_equals_table_value']['CoCl2']:g}, to a",
        f"  relative tolerance of {scale['relative_tolerance']:g}; the other four are compared "
        "as written;",
        "- conditions of that table absent here: "
        f"{', '.join(checks['conditions_of_the_table_absent_here'])};",
        "- MAE, MSE and R² stated in the delivered file against a recalculation from its",
        "  prediction arrays, for all 16 models: largest absolute difference "
        f"{max(checks['stated_metric_max_absolute_difference'].values()):.3g};",
        "- one held-out prediction per design in every model, which ties the grouping of wells",
        "  into designs to the scored rows.", "",
        "## Definitions", "",
        "RMSE = sqrt(mean((observed - predicted)^2)); MAE = mean(abs(observed - predicted)).",
        "Errors are pooled over held-out wells, never averaged per fold.",
        "Conventional R² = 1 - SSE/SST about the overall observed mean.", "",
        "## Errors", "",
        "| Model | RMSE [95% interval] | MAE [95% interval] | Conventional R² |",
        "|---|---:|---:|---:|",
    ]
    for row in summary["metrics"]:
        cells = [row["model"]]
        for error in ("rmse", "mae"):
            low, high = row[f"{error}_ci95"]
            cells.append(f"{row[error]:.6g} [{low:.6g}, {high:.6g}]")
        cells.append(f"{row['r2']:.6g}")
        lines.append("| " + " | ".join(cells) + " |")
    lines.extend([
        "", "## Uncertainty and interpretation", "",
        f"B={iterations}; seed={seed}; NumPy default_rng/PCG64; pointwise 95% percentile intervals.",
        "Whole designs are resampled, keeping all four replicates of a candidate or all 16 of",
        "the control; the error stays replicate-weighted, matching the delivered score.",
        "The intervals condition on the delivered predictions and the observed experiment. They",
        "omit retraining variability and do not establish transfer to new plates or runs; shared",
        "plate effects and overlapping training folds are not modeled by resampling designs.",
        "These are descriptive percentile intervals, not simultaneous or calibrated",
        "model-selection tests. Do not infer a stable winner among the 16 models from a",
        "point-score ordering alone.",
        "No ranking metric is given for the 16 models: the errors are at replicate level, and",
        "no paired comparison among them is made.",
    ])
    block = summary.get("condition_level")
    if block:
        absent = ", ".join(block["conditions_scored_by_the_benchmark_and_absent_from_art"])
        lines.extend([
            "", "## Beside the 590 nm benchmark, on condition means", "",
            f"n={block['n']} conditions, the ones both ART and the benchmark scored; units:",
            f"{block['units']}.",
            "ART is scored on its one held-out prediction per design against the condition mean.",
            "The benchmark models are scored from their saved held-out predictions on the same",
            "conditions and against the same target. The mean of ART's wells and the benchmark's",
            "target differ by at most "
            f"{block['target_max_absolute_difference_from_art_well_means']:.2g}.", "",
            "| Model | RMSE [95% interval] | MAE [95% interval] | Conventional R² | Spearman |",
            "|---|---:|---:|---:|---:|",
        ])
        for row in block["metrics"]:
            cells = [row["model"]]
            for error in ("rmse", "mae"):
                low, high = row[f"{error}_ci95"]
                cells.append(f"{row[error]:.6g} [{low:.6g}, {high:.6g}]")
            cells.extend([f"{row['r2']:.6g}", f"{row['spearman']:.6g}"])
            lines.append("| " + " | ".join(cells) + " |")
        lines.extend([
            "", "Paired difference in error, ART minus the model, over the same "
            f"{block['iterations']} resampled", "sets of conditions:", "",
            "| Model | Error | ART minus model | 95% percentile interval | 95% basic interval |",
            "|---|---|---:|---:|---:|",
        ])
        for difference in block["differences"]:
            low, high = difference["ci95"]
            basic_low, basic_high = difference["ci95_basic"]
            lines.append(f"| {difference['model']} | {difference['error'].upper()} | "
                         f"{difference['art_minus_model']:.6g} | [{low:.6g}, {high:.6g}] | "
                         f"[{basic_low:.6g}, {basic_high:.6g}] |")
        differences = block["differences"]
        outside = [d for d in differences if not d["interval_includes_zero"]]
        split = [d for d in differences
                 if d["interval_includes_zero"] != d["basic_interval_includes_zero"]]
        nearest = min(differences, key=lambda d: min(abs(d["ci95"][0]), abs(d["ci95"][1])))
        margin = min(abs(nearest["ci95"][0]), abs(nearest["ci95"][1]))
        width = nearest["ci95"][1] - nearest["ci95"][0]

        def named(items: list[dict[str, Any]]) -> str:
            return ", ".join(f"{d['model']} {d['error'].upper()}" for d in items)

        lines.extend([
            "", "No claim is made that one model predicts better than another.",
            f"All intervals in this section come from {block['iterations']} resamples of "
            f"conditions with seed {seed}.",
            f"They are pointwise and are not adjusted for the {len(differences)} comparisons. "
            "The basic",
            "interval is twice the estimate minus the percentile bounds.",
            (f"{len(outside)} of the {len(differences)} percentile intervals exclude zero: "
             f"{named(outside)}." if outside else
             f"All {len(differences)} percentile intervals include zero."),
            f"The percentile interval with a bound nearest zero is {named([nearest])}: "
            f"{margin:.2g} from zero on a width of {width:.2g}.",
            (f"The two kinds of interval disagree about zero for {named(split)}, so for that "
             "comparison the answer depends on how the interval is formed." if split else
             "The two kinds of interval agree about zero for every comparison."),
            "The comparison is not a controlled one:", "",
            f"- {absent} is not among these conditions. ART never saw it. The benchmark models",
            "  had it in their training folds when they predicted the other conditions.",
            "- ART was cross-validated in 10 partitions; the benchmark left one condition out at",
            "  a time, so each of its models was trained on more conditions per prediction.",
            "- ART's training table has one row per well; the benchmark models were fitted to",
            "  condition means.",
            "- The person who ran ART states that it chose its models and its ensemble weights",
            "  inside each partition, from that partition's training designs only",
            "  (gap:r2_art_590_run_not_held). That is not checked here; if it did not, its",
            "  held-out error is optimistic.",
            "- ART's run was made in November 2026, after the benchmark.",
        ])
    lines.extend([
        "", "RUN_METADATA.json binds source bytes, code revision and hashes, environment, settings",
        "and outputs.",
    ])
    return ("\n".join(lines) + "\n").encode()


def run(directory: Path, output: Path, *, iterations: int, seed: int) -> dict[str, Any]:
    """Verify the sources, then publish to a new destination only."""
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"Output must be new: {output}")
    dataset, checks = load(directory)
    benchmark, checks["benchmark_predictions"] = load_benchmark()
    summary = summarize(dataset, iterations, seed)
    summary["condition_level"] = condition_level(dataset, benchmark, CONDITION_DRAWS, seed)
    payloads = {"summary.json": (json.dumps(summary, indent=2, allow_nan=False) + "\n").encode(),
                "metrics.tsv": base.as_tsv(summary["metrics"]),
                "condition_level.tsv": base.as_tsv(summary["condition_level"]["metrics"]),
                "REPORT.md": report(summary, checks, iterations, seed)}
    code_paths = [Path(__file__).resolve().relative_to(ROOT),
                  Path("scripts/summarize_retained_prediction_errors.py"),
                  Path("src/microgrowagents/analysis/prediction_error_summary.py"),
                  Path("src/microgrowagents/analysis/archived_reasoning_replay.py"),
                  Path("uv.lock"), Path("pyproject.toml")]
    receipt = {
        "schema_version": 1, "activity": "art-590-prediction-errors",
        "classification": "new retrospective diagnostics from delivered predictions",
        "created_utc": datetime.now(timezone.utc).isoformat(), "command": sys.argv,
        "git_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT,
                                                text=True).strip(),
        "git_status": subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT,
                                              text=True).splitlines(),
        "model_fitting_performed": False, "datasets": [dataset.name],
        "source_verification": checks,
        "settings": {"iterations": iterations, "seed": seed, "rng": "numpy.default_rng/PCG64",
                     "interval": "pointwise percentile 95%", "resampling": "whole designs",
                     "condition_level_resampling": "conditions, shared across models",
                     "condition_level_iterations": CONDITION_DRAWS,
                     "condition_level_intervals": "pointwise percentile 95% and basic 95%",
                     "art_weighting": "pooled replicate errors; unequal group sizes retained"},
        "environment": {"python": sys.version, "platform": platform.platform(),
                        "packages": {name: importlib.metadata.version(name)
                                     for name in ("numpy", "scipy")}},
        "code_sha256": {str(path): base.sha((ROOT / path).read_bytes()) for path in code_paths},
        "outputs": {name: base.sha(content) for name, content in payloads.items()},
    }
    payloads["RUN_METADATA.json"] = (json.dumps(receipt, indent=2, allow_nan=False) + "\n").encode()
    _publish(output, payloads)
    return receipt


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--input-dir", type=Path, default=INPUTS)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--iterations", type=int, default=2000,
                        help="resamples for the well-level table; the condition-level section "
                             f"always uses {CONDITION_DRAWS}")
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()
    receipt = run(args.input_dir, args.output_dir, iterations=args.iterations, seed=args.seed)
    print(f"Verified delivered predictions; wrote {len(receipt['outputs'])} outputs. "
          "No models fitted.")


if __name__ == "__main__":
    main()
