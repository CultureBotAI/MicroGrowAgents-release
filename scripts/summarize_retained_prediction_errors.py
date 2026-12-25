"""Summarize retained predictions without fitting models or changing frozen results (#1358).

The populations are the 590 nm benchmark and the four 590 nm response-surface targets.
Every input is listed in the folder's ``sources.json``; no other file is read (#1805).
"""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import io
from itertools import combinations
import json
from pathlib import Path
import platform
import subprocess
import sys
from typing import Any

import numpy as np

from microgrowagents.analysis.archived_reasoning_replay import _publish
from microgrowagents.analysis.prediction_error_summary import (
    paired_error_bootstrap,
    point_metrics,
)

ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / "provenance/prediction_error_supplement"
FILES = {
    "benchmark_predictions_590.tsv", "benchmark_metadata_590.json", "benchmark_results_590.tsv",
    "surface_raw_conditions_590.tsv", "surface_plate_conditions_590.tsv", "surface_skill_590.tsv",
}
LEARNED = ("RandomForest", "GradientBoosting", "GaussianProcess")
CONDITIONS = {f"MPOB_{i:03d}" for i in range(1, 70)} | {"ctrl_media"}


@dataclass
class Dataset:
    """One retained target/prediction population, with its sampling and score scope."""

    name: str
    y: np.ndarray
    predictions: dict[str, np.ndarray]
    identities: list[str]
    units: str
    #: Resampling groups. None here: every row is one condition. The 590 nm ART summary,
    #: which reuses this class, sets one group per design.
    groups: list[str] | None = None
    excluded_identities: tuple[str, ...] = ()


def sha(data: bytes) -> str:
    """Fingerprint the same captured bytes that are parsed or published."""
    return hashlib.sha256(data).hexdigest()


def read_table(contents: bytes, delimiter: str) -> list[dict[str, str]]:
    """Refuse ambiguous headers and ragged records instead of dropping values."""
    reader = csv.DictReader(io.StringIO(contents.decode("utf-8")), delimiter=delimiter, strict=True)
    fields = reader.fieldnames
    if (not fields or len(fields) != len(set(fields))
            or any(not field or field.strip() != field for field in fields)):
        raise ValueError("Table requires unique nonempty headers")
    records = list(reader)
    if not records or any(None in row or None in row.values() for row in records):
        raise ValueError("Empty or ragged table")
    return records


def vector(rows: list[dict[str, str]], column: str) -> np.ndarray:
    """Parse a complete finite numeric column without coercing missing values."""
    result = np.asarray([float(row[column]) for row in rows], dtype=float)
    if not np.isfinite(result).all():
        raise ValueError(f"Nonfinite column: {column}")
    return result


def check_close(actual: float, expected: float, name: str, tolerance: float) -> None:
    """Check a recorded metric at its explicitly retained precision."""
    if not np.isfinite(expected) or abs(actual - expected) > tolerance:
        raise ValueError(f"archived {name} mismatch: {actual} versus {expected}")


def unique_ids(rows: list[dict[str, str]], key: str) -> list[str]:
    """Reject missing or duplicated observation identities."""
    names = [row[key] for row in rows]
    if len(names) != len(set(names)) or any(not name or name.strip() != name for name in names):
        raise ValueError("Observation identities must be unique and nonempty")
    return names


def load_datasets(directory: Path) -> tuple[list[Dataset], dict[str, Any]]:
    """Verify source bytes, complete coverage, row alignment and original score definitions."""
    contract_bytes = (directory / "sources.json").read_bytes()
    contract = json.loads(contract_bytes)
    if contract["schema_version"] != 1 or set(contract["inputs"]) != FILES:
        raise ValueError("Unsupported or incomplete source inventory")
    inputs: dict[str, bytes] = {}
    for name, record in contract["inputs"].items():
        content = (directory / "inputs" / name).read_bytes()
        if sha(content) != record["sha256"] or len(content) != record["size_bytes"]:
            raise ValueError(f"SHA256/size mismatch: {name}")
        inputs[name] = content
    metadata = json.loads(inputs["benchmark_metadata_590.json"])
    if metadata["target"] != "AUC_590_mean" or metadata["n_conditions"] != 70:
        raise ValueError("Unexpected benchmark target/coverage")
    if metadata["archived_tsv_sha256"] != sha(inputs["benchmark_results_590.tsv"]):
        raise ValueError("Benchmark archive does not match original metadata")
    rows = read_table(inputs["benchmark_predictions_590.tsv"], "\t")
    identities = unique_ids(rows, "condition")
    if set(identities) != CONDITIONS:
        raise ValueError("Benchmark condition inventory mismatch")
    y = vector(rows, "observed")
    predictions = {label: vector(rows, f"pred_{label}") for label in LEARNED}
    predictions["FoldMean"] = vector(rows, "naive_fold_mean")
    if not np.allclose(predictions["FoldMean"], (y.sum() - y) / (len(y) - 1), atol=5.1e-7, rtol=0):
        raise ValueError("Retained benchmark fold means mismatch")
    archived = {row["model"]: row for row in read_table(inputs["benchmark_results_590.tsv"], "\t")}
    for label, pred in predictions.items():
        original = archived["Naive (fold mean)" if label == "FoldMean" else label]
        metrics = point_metrics(y, pred)
        for field, original_field in (("r2", "R2"), ("mae", "MAE")):
            check_close(float(metrics[field]), float(original[original_field]), original_field, 5.1e-5)
        if label != "FoldMean":
            for field, original_field in (("spearman", "Spearman_rho"), ("precision_at_k", "Precision@5")):
                check_close(float(metrics[field]), float(original[original_field]), original_field, 5.1e-5)
    datasets = [Dataset("benchmark_590", y, predictions, identities, "absorbance*h")]
    skills = read_table(inputs["surface_skill_590.tsv"], "\t")
    surface_checks = []
    for mode in ("raw", "plate"):
        rows = read_table(inputs[f"surface_{mode}_conditions_590.tsv"], "\t")
        if set(unique_ids(rows, "condition")) != CONDITIONS:
            raise ValueError("Surface condition inventory mismatch")
        for metric, unit in (("auc_above_baseline", "absorbance*h"), ("max_slope", "absorbance/h")):
            fields = (metric, f"{metric}_heldout_pred", f"{metric}_heldout_resid")
            missing = [row["condition"] for row in rows if not row[metric]]
            expected_missing = ["MPOB_009"] if metric == "max_slope" else []
            if missing != expected_missing or any(
                any(bool(row[key]) for key in fields) and not all(bool(row[key]) for key in fields)
                for row in rows
            ):
                raise ValueError("Unexpected surface missing-value pattern")
            usable = [row for row in rows if row[metric]]
            y, pred, residual = [vector(usable, key) for key in fields]
            if not np.allclose(y - pred, residual, atol=1e-12, rtol=0):
                raise ValueError("Retained surface residual mismatch")
            baseline = (y.sum() - y) / (len(y) - 1)
            selected = [row for row in skills if row["metric"] == metric
                        and row["reference_mode"] == mode and row["control"] == "included"]
            if len(selected) != 1 or int(selected[0]["n"]) != len(y):
                raise ValueError("Surface skill coverage mismatch")
            original = selected[0]
            rmse = float(np.sqrt(np.mean((y - pred) ** 2)))
            null_rmse = float(np.sqrt(np.mean((y - baseline) ** 2)))
            skill = 1 - (rmse / null_rmse) ** 2
            for value, field in ((rmse, "nested_loocv_rmse"), (null_rmse, "null_loocv_rmse"), (skill, "r2_nested")):
                check_close(value, float(original[field]), field, 1e-9)
            name = f"surface_{mode}_{metric}_590"
            surface_checks.append({"dataset": name, "retained_r2_nested": float(original["r2_nested"]),
                                   "verified_fold_mean_skill": skill})
            datasets.append(Dataset(name, y, {"RBF": pred, "FoldMean": baseline},
                                    unique_ids(usable, "condition"), unit,
                                    excluded_identities=tuple(missing)))
    return datasets, {"sources_sha256": sha(contract_bytes), "inputs": contract["inputs"],
                      "benchmark_original_metadata": metadata,
                      "surface_score_checks": surface_checks}


def summarize(datasets: list[Dataset], iterations: int, seed: int) -> dict[str, Any]:
    """Pool held-out errors; pair bootstrap draws only within identical target populations."""
    rows: list[dict[str, Any]] = []
    differences = []
    coverage = []
    for dataset in datasets:
        draws = paired_error_bootstrap(dataset.y, dataset.predictions, iterations, seed, groups=dataset.groups)
        coverage.append({"dataset": dataset.name, "n": len(dataset.y), "units": dataset.units,
                         "groups": len(set(dataset.groups)) if dataset.groups else len(dataset.y),
                         "identities": dataset.identities, "excluded_identities": dataset.excluded_identities})
        baseline = dataset.predictions.get("FoldMean")
        for label, pred in dataset.predictions.items():
            metrics: dict[str, Any] = dict(point_metrics(dataset.y, pred))
            metrics.update(dataset=dataset.name, model=label, units=dataset.units)
            metrics["fold_mean_skill"] = (float(1 - np.sum((dataset.y - pred) ** 2)
                                               / np.sum((dataset.y - baseline) ** 2))
                                           if baseline is not None else None)
            if label == "FoldMean":
                metrics["spearman"] = None
                metrics["precision_at_k"] = None
                metrics["precision_at_k_reason"] = (
                    "Fold means are a predictive-error baseline, not a candidate ranker; archived chance Precision@5=5/70 is separate.")
            for error in ("rmse", "mae"):
                metrics[f"{error}_ci95"] = np.percentile(draws[label][error], [2.5, 97.5]).tolist()
            rows.append(metrics)
        for first, second in combinations(dataset.predictions, 2):
            for error in ("rmse", "mae"):
                values = draws[first][error] - draws[second][error]
                a = next(row for row in rows if row["dataset"] == dataset.name and row["model"] == first)
                b = next(row for row in rows if row["dataset"] == dataset.name and row["model"] == second)
                differences.append({"dataset": dataset.name, "first": first, "second": second,
                                    "metric": error, "point": a[error] - b[error],
                                    "ci95": np.percentile(values, [2.5, 97.5]).tolist(),
                                    "interpretation": "negative favors first; conditional paired percentile interval"})
    return {"metrics": rows, "paired_differences": differences, "coverage": coverage}


def as_tsv(rows: list[dict[str, Any]]) -> bytes:
    """Serialize table rows with blanks for undefined values, not numeric substitutions."""
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=list(rows[0]), delimiter="\t", lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode()


def report(summary: dict[str, Any], iterations: int, seed: int) -> bytes:
    """Render a technical account with endpoint, score and conditional-uncertainty limits."""
    lines = ["# Retained prediction error supplement", "",
             "New retrospective metric summary; no models, curves or scientific endpoints were refitted.",
             "Historical outputs, pins and the R² >= 0.9 fitted-parameter inclusion rule are unchanged.", "",
             "## Definitions and scope", "",
             "RMSE = sqrt(mean((observed - predicted)^2)); MAE = mean(abs(observed - predicted)).",
             "Errors are pooled over held-out observations, never averaged single-observation fold RMSEs.",
             "Conventional R² = 1 - SSE/SST about the overall observed mean. Fold-mean skill =",
             "1 - SSE/SSE_fold_mean; the retained response-surface r2_nested uses this latter definition.",
             "They order models identically on fixed observations but have different denominators.",
             "Spearman and top-five recovery describe prioritization, not absolute prediction error.",
             "Cutoff ties make top-five recovery undefined here; no tie is broken to improve a score.", "",
             "Benchmark rows use the stored six-decimal predictions and rounded AUC_590_mean target.",
             "Surface rows use separately retained full-precision targets; their AUC differs from the",
             "benchmark rollup by up to about 0.0005 absorbance*h. Do not pool these as one benchmark.",
             "Surface control-included predictions are retained. The separate control-excluded fits",
             "have recorded RMSEs only; new MAE/ranking summaries for those fits are outside this run.",
             "The missing surface slope for MPOB_009 remains missing; all 70 measured-AUC conditions remain.", "",
             "## Error and ranking tables", ""]
    for coverage in summary["coverage"]:
        lines.extend([f"### {coverage['dataset']}", "",
                      f"n={coverage['n']}; units: {coverage['units']}; resampling groups={coverage['groups']}.", "",
                      "| Model | RMSE [95% interval] | MAE [95% interval] | Conventional R² | Fold-mean skill | Spearman | Top-five recovery |",
                      "|---|---:|---:|---:|---:|---:|---:|"])
        for row in summary["metrics"]:
            if row["dataset"] != coverage["dataset"]:
                continue
            cells = [row["model"]]
            for error in ("rmse", "mae"):
                low, high = row[f"{error}_ci95"]
                cells.append(f"{row[error]:.6g} [{low:.6g}, {high:.6g}]")
            cells.extend("—" if row[key] is None else f"{row[key]:.6g}"
                         for key in ("r2", "fold_mean_skill", "spearman", "precision_at_k"))
            lines.append("| " + " | ".join(cells) + " |")
        lines.append("")
    lines.extend(["## Paired differences", "",
                  "| Population | First minus second | Error | Difference | 95% interval |",
                  "|---|---|---|---:|---|"])
    for row in summary["paired_differences"]:
        low, high = row["ci95"]
        lines.append(f"| {row['dataset']} | {row['first']} minus {row['second']} | {row['metric']} | "
                     f"{row['point']:.6g} | [{low:.6g}, {high:.6g}] |")
    lines.extend(["", "## Uncertainty and interpretation", "",
                  f"B={iterations}; seed={seed}; NumPy default_rng/PCG64; pointwise 95% percentile intervals.",
                  "Every model in a population uses the same sampled conditions.",
                  "All intervals condition on retained predictions and the observed experiment. They omit",
                  "retraining variability and do not establish transfer to new plates/runs; shared plate",
                  "effects and overlapping training folds are not modeled by condition resampling.",
                  "These are descriptive percentile intervals, not simultaneous or calibrated model-selection",
                  "tests. Existing R² intervals and the separate #945 limitation remain unchanged.",
                  "A negative paired difference favors the first model. Do not infer a stable winner from",
                  "a point-score ordering alone.",
                  "Fold-mean ranking cells are deliberately blank: the archived 5/70 chance expectation",
                  "is not a measured ranking of the fold means.",
                  "No Gompertz residual or parameter uncertainty analysis was performed. High in-sample R²",
                  "alone remains insufficient to establish reliable nonlinear parameters; changing its",
                  "historical inclusion rule would be a separate sensitivity analysis.", "",
                  "RUN_METADATA.json binds source bytes, code revision/hashes, environment, settings and outputs."])
    return ("\n".join(lines) + "\n").encode()


def run(directory: Path, output: Path, *, iterations: int, seed: int,
        selected: str | None = None) -> dict[str, Any]:
    """Verify all sources before publishing exclusively to a new destination."""
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"Output must be new: {output}")
    datasets, source = load_datasets(directory)
    if selected is not None:
        datasets = [item for item in datasets if item.name == selected]
        if not datasets:
            raise ValueError("Unknown dataset selection")
    summary = summarize(datasets, iterations, seed)
    payloads = {"summary.json": (json.dumps(summary, indent=2, allow_nan=False) + "\n").encode(),
                "metrics.tsv": as_tsv(summary["metrics"]),
                "REPORT.md": report(summary, iterations, seed)}
    if summary["paired_differences"]:
        payloads["paired_differences.tsv"] = as_tsv(summary["paired_differences"])
    code_paths = [Path(__file__).relative_to(ROOT),
                  Path("src/microgrowagents/analysis/prediction_error_summary.py"),
                  Path("src/microgrowagents/analysis/archived_reasoning_replay.py"),
                  Path("uv.lock"), Path("pyproject.toml")]
    receipt = {"schema_version": 1, "activity": "retained-prediction-error-supplement",
               "classification": "new retrospective diagnostics from retained predictions",
               "created_utc": datetime.now(timezone.utc).isoformat(), "command": sys.argv,
               "git_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
               "git_status": subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True).splitlines(),
               "model_fitting_performed": False, "exclusion_rule_changed": False,
               "datasets": [item.name for item in datasets], "source_verification": source,
               "settings": {"iterations": iterations, "seed": seed, "rng": "numpy.default_rng/PCG64",
                            "interval": "pointwise percentile 95%", "resampling": "paired conditions"},
               "environment": {"python": sys.version, "platform": platform.platform(),
                               "packages": {name: importlib.metadata.version(name) for name in ("numpy", "scipy")}},
               "code_sha256": {str(path): sha((ROOT / path).read_bytes()) for path in code_paths},
               "outputs": {name: sha(content) for name, content in payloads.items()}}
    payloads["RUN_METADATA.json"] = (json.dumps(receipt, indent=2, allow_nan=False) + "\n").encode()
    _publish(output, payloads)
    return receipt


def main() -> None:
    """Read retained references and write a separate, non-overwriting supplementary account."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=INPUTS)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--iterations", type=int, default=2000)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--dataset", help="Optional single-population canary")
    args = parser.parse_args()
    receipt = run(args.input_dir, args.output_dir, iterations=args.iterations, seed=args.seed, selected=args.dataset)
    print(f"Verified retained predictions; wrote {len(receipt['outputs'])} outputs. No models fitted.")


if __name__ == "__main__":
    main()
