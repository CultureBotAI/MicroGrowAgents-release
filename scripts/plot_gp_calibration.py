"""Calibration of the Gaussian-process predictive distribution on the retained 590 nm benchmark (#1493).

Reads the retained leave-one-condition-out predictions of the held-out benchmark
(``provenance/prediction_error_supplement/inputs/benchmark_predictions_590.tsv``, a
byte-identical copy of ``outputs/table_s2_benchmark_590_uncertainty/predictions.tsv``)
and reports, without fitting any model:

* empirical coverage of central Gaussian intervals at 48 nominal levels
  (``numpy.linspace(0.05, 0.99, 48)``) for the Gaussian process, for the Gaussian
  process without MPOB_009 (its largest standardized residual), and for the naive
  fold-mean/fold-SD reference;
* held-out negative log predictive density (NLPD) for both predictives;
* the common scale on the GP predictive SD that minimizes NLPD, searched over
  0.5-3.0 in steps of 0.01, with and without MPOB_009;
* the mean absolute calibration error, ``mean(|coverage - level|)``;
* a 10-bin histogram of the probability integral transform, ``Phi((y - mu) / sd)``.

These numbers were first computed on 2026-09-25, read-only from the same retained
predictions, by code that was not kept; this generator reproduces every one of them
(``tests/test_gp_calibration.py``; the three log-density values are compared to a
1e-12 relative tolerance across platforms, and matched exactly when verified on
2026-10-20). The two-panel figure redraws the calibration curves and the PIT histogram
from them under matplotlib's default style, so a local ``matplotlibrc`` cannot change
it. At the default 200 dpi with the locked matplotlib 3.10.8 and Pillow 12.3.0 on
macOS arm64, its PNG was byte-identical to the image retained from that date (sha256
e07dda01...). The tests pin its decoded pixels on that platform only, because Agg
rasterizes differently on Linux x86_64 with the same versions; a structural test
checks the drawn series and bars on every platform.

Outputs (in a new ``--output-dir``): ``gp_calibration.json``, ``gp_calibration.png``,
``gp_calibration.pdf`` and ``RUN_METADATA.json``. Existing destinations are refused.

Usage: uv run python scripts/plot_gp_calibration.py --output-dir outputs/reproduction/gp-calibration
"""

from __future__ import annotations

import argparse
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timezone
import importlib.metadata
import io
import json
from pathlib import Path
import platform
import subprocess
import sys
from typing import TYPE_CHECKING, Any

import numpy as np
from scipy.stats import norm

if TYPE_CHECKING:
    from matplotlib.figure import Figure

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from microgrowagents.analysis.archived_reasoning_replay import _publish  # noqa: E402
from scripts.summarize_retained_prediction_errors import (  # noqa: E402
    read_table,
    sha,
    unique_ids,
    vector,
)

INPUTS = ROOT / "provenance/prediction_error_supplement"
PREDICTIONS = "benchmark_predictions_590.tsv"
COLUMNS = ("condition", "observed", "pred_GaussianProcess", "gp_predictive_sd",
           "naive_fold_mean", "naive_fold_sd")
EXCLUDED = "MPOB_009"
LEVELS = np.linspace(0.05, 0.99, 48)
SCALES = np.linspace(0.5, 3.0, 251)
PIT_BINS = 10
BLUE, ORANGE, GREY = "#1f5fa8", "#c7652b", "#999999"


@dataclass(frozen=True)
class RetainedPredictions:
    """Held-out targets with the GP and naive Gaussian predictives, one row per condition."""

    conditions: tuple[str, ...]
    y: np.ndarray
    gp_mean: np.ndarray
    gp_sd: np.ndarray
    naive_mean: np.ndarray
    naive_sd: np.ndarray
    source: dict[str, Any]


def load_predictions(directory: Path) -> RetainedPredictions:
    """Verify the retained predictions against their recorded identity, then parse them strictly."""
    record = json.loads((directory / "sources.json").read_bytes())["inputs"][PREDICTIONS]
    content = (directory / "inputs" / PREDICTIONS).read_bytes()
    if sha(content) != record["sha256"] or len(content) != record["size_bytes"]:
        raise ValueError(f"SHA256/size mismatch: {PREDICTIONS}")
    rows = read_table(content, "\t")
    if not set(COLUMNS) <= set(rows[0]):
        raise ValueError(f"Missing columns: {PREDICTIONS}")
    conditions = tuple(unique_ids(rows, "condition"))
    if len(conditions) != 70 or EXCLUDED not in conditions:
        raise ValueError("Expected 70 unique held-out conditions including " + EXCLUDED)
    gp_sd, naive_sd = vector(rows, "gp_predictive_sd"), vector(rows, "naive_fold_sd")
    if (gp_sd <= 0).any() or (naive_sd <= 0).any():
        raise ValueError("Predictive standard deviations must be positive")
    path = (directory / "inputs" / PREDICTIONS).resolve()
    source = {"path": str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path),
              "original_path": record["original_path"], "sha256": record["sha256"],
              "size_bytes": record["size_bytes"]}
    return RetainedPredictions(conditions, vector(rows, "observed"), vector(rows, "pred_GaussianProcess"),
                               gp_sd, vector(rows, "naive_fold_mean"), naive_sd, source)


def interval_coverage(y: np.ndarray, mu: np.ndarray, sd: np.ndarray,
                      levels: Iterable[float] = LEVELS) -> list[float]:
    """Fraction of observations inside each central Gaussian interval ``mu ± z(level) * sd``."""
    return [float(np.mean(np.abs(y - mu) <= norm.ppf(0.5 + level / 2) * sd)) for level in levels]


def gaussian_nlpd(y: np.ndarray, mu: np.ndarray, sd: np.ndarray) -> float:
    """Mean negative log predictive density under independent Gaussian predictives."""
    return float(-np.mean(norm.logpdf(y, loc=mu, scale=sd)))


def best_sd_scale(y: np.ndarray, mu: np.ndarray, sd: np.ndarray,
                  scales: np.ndarray = SCALES) -> tuple[float, float]:
    """Grid scale on the predictive SD with the lowest NLPD, and that NLPD."""
    values = [gaussian_nlpd(y, mu, scale * sd) for scale in scales]
    best = int(np.argmin(values))
    return float(scales[best]), values[best]


def pit_histogram(y: np.ndarray, mu: np.ndarray, sd: np.ndarray, bins: int = PIT_BINS) -> list[int]:
    """Counts of the probability integral transform in equal bins on [0, 1]."""
    counts, _ = np.histogram(norm.cdf((y - mu) / sd), bins=bins, range=(0.0, 1.0))
    return [int(count) for count in counts]


def calibration_summary(pred: RetainedPredictions) -> dict[str, Any]:
    """All calibration numbers, keyed as in the 2026-09-25 retained values."""
    z = (pred.y - pred.gp_mean) / pred.gp_sd
    if pred.conditions[int(np.argmax(np.abs(z)))] != EXCLUDED:
        raise ValueError(f"{EXCLUDED} is no longer the largest standardized residual")
    keep = np.asarray([name != EXCLUDED for name in pred.conditions])
    gp = interval_coverage(pred.y, pred.gp_mean, pred.gp_sd)
    gp_excl = interval_coverage(pred.y[keep], pred.gp_mean[keep], pred.gp_sd[keep])
    naive = interval_coverage(pred.y, pred.naive_mean, pred.naive_sd)
    scale, scaled_nlpd = best_sd_scale(pred.y, pred.gp_mean, pred.gp_sd)
    scale_excl, _ = best_sd_scale(pred.y[keep], pred.gp_mean[keep], pred.gp_sd[keep])

    def calibration_error(coverage: list[float]) -> float:
        return float(np.mean(np.abs(np.asarray(coverage) - LEVELS)))

    return {
        "n": len(pred.conditions),
        "levels": LEVELS.tolist(),
        "gp_coverage": gp,
        f"gp_coverage_excl_{EXCLUDED}": gp_excl,
        "naive_coverage": naive,
        "gp_nlpd": gaussian_nlpd(pred.y, pred.gp_mean, pred.gp_sd),
        "naive_nlpd": gaussian_nlpd(pred.y, pred.naive_mean, pred.naive_sd),
        "sd_scale_minimizing_nlpd": scale,
        "nlpd_at_best_scale": scaled_nlpd,
        f"sd_scale_minimizing_nlpd_excl_{EXCLUDED}": scale_excl,
        "mean_abs_calibration_error_gp": calibration_error(gp),
        f"mean_abs_calibration_error_gp_excl_{EXCLUDED}": calibration_error(gp_excl),
        "mean_abs_calibration_error_naive": calibration_error(naive),
        "pit_hist_10bins": pit_histogram(pred.y, pred.gp_mean, pred.gp_sd),
    }


def render(summary: dict[str, Any], dpi: int) -> tuple[bytes, bytes]:
    """Draw the figure as PNG and PDF bytes under matplotlib's default style.

    The style context covers both layout and saving, so a local ``matplotlibrc``
    cannot change the published figure.
    """
    import matplotlib.style

    with matplotlib.style.context("default"):
        figure = build_figure(summary)
        png, pdf = io.BytesIO(), io.BytesIO()
        figure.savefig(png, format="png", dpi=dpi)
        figure.savefig(pdf, format="pdf", metadata={"CreationDate": None})
    return png.getvalue(), pdf.getvalue()


def build_figure(summary: dict[str, Any]) -> Figure:
    """Lay out the interval-calibration curves and the PIT histogram from ``summary``."""
    from matplotlib.figure import Figure

    figure = Figure(figsize=(9, 4))
    curves, histogram = figure.subplots(1, 2)
    levels = summary["levels"]
    curves.plot([0, 1], [0, 1], "--", color=GREY, linewidth=1, label="ideal")
    curves.plot(levels, summary["gp_coverage"], color=BLUE, linewidth=2,
                label=f"Gaussian process (n = {summary['n']})")
    curves.plot(levels, summary[f"gp_coverage_excl_{EXCLUDED}"], ":", color=BLUE, linewidth=1.2,
                label=f"GP excluding {EXCLUDED}")
    curves.plot(levels, summary["naive_coverage"], color=ORANGE, linewidth=1.5,
                label="naive fold mean/SD")
    curves.set(xlim=(0, 1), ylim=(0, 1), xlabel="Nominal central-interval level",
               ylabel="Fraction of held-out conditions inside")
    curves.set_title("A  Interval calibration", loc="left", fontsize=10)
    curves.legend(frameon=False, fontsize=8, loc="upper left")

    counts = summary["pit_hist_10bins"]
    edges = np.linspace(0.0, 1.0, len(counts) + 1)
    histogram.bar(edges[:-1], counts, width=np.diff(edges), align="edge", color=BLUE, edgecolor="white")
    histogram.axhline(summary["n"] / len(counts), linestyle="--", color=GREY, linewidth=1)
    histogram.set(xlabel="Probability integral transform", ylabel="Conditions")
    histogram.set_title("B  PIT histogram (flat = calibrated)", loc="left", fontsize=10)
    figure.tight_layout()
    return figure


def run(directory: Path, output: Path, *, dpi: int = 200) -> dict[str, Any]:
    """Verify the retained input, then publish numbers, figure and receipt to a new directory."""
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"Output must be new: {output}")
    from matplotlib import ft2font

    pred = load_predictions(directory)
    summary = calibration_summary(pred)
    png, pdf = render(summary, dpi)
    payloads = {"gp_calibration.json": (json.dumps(summary, indent=1, allow_nan=False) + "\n").encode(),
                "gp_calibration.png": png, "gp_calibration.pdf": pdf}
    code_paths = [Path(__file__).relative_to(ROOT),
                  Path("scripts/summarize_retained_prediction_errors.py"),
                  Path("src/microgrowagents/analysis/archived_reasoning_replay.py"),
                  Path("uv.lock"), Path("pyproject.toml")]
    receipt = {"schema_version": 1, "activity": "gp-calibration-figure",
               "classification": "retrospective calibration diagnostics from retained predictions",
               "created_utc": datetime.now(timezone.utc).isoformat(), "command": sys.argv,
               "git_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
               "git_status": subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True).splitlines(),
               "model_fitting_performed": False, "input": pred.source,
               "settings": {"levels": "numpy.linspace(0.05, 0.99, 48)",
                            "sd_scale_grid": "numpy.linspace(0.5, 3.0, 251)",
                            "excluded_condition": EXCLUDED, "pit_bins": PIT_BINS, "dpi": dpi},
               "environment": {"python": sys.version, "platform": platform.platform(),
                               "machine": platform.machine(),
                               "packages": {name: importlib.metadata.version(name)
                                            for name in ("numpy", "scipy", "matplotlib", "pillow")},
                               "freetype": ft2font.__freetype_version__},
               "code_sha256": {str(path): sha((ROOT / path).read_bytes()) for path in code_paths},
               "outputs": {name: sha(content) for name, content in payloads.items()}}
    payloads["RUN_METADATA.json"] = (json.dumps(receipt, indent=2, allow_nan=False) + "\n").encode()
    _publish(output, payloads)
    return receipt


def main() -> None:
    """Read the retained predictions and write a separate, non-overwriting calibration account."""
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--input-dir", type=Path, default=INPUTS)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--dpi", type=int, default=200)
    args = parser.parse_args()
    receipt = run(args.input_dir, args.output_dir, dpi=args.dpi)
    # The receipt lists the published outputs; RUN_METADATA.json is written beside them.
    print(f"Verified retained predictions; wrote {len(receipt['outputs']) + 1} files. No models fitted.")


if __name__ == "__main__":
    main()
