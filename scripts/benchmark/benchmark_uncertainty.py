#!/usr/bin/env python3
"""Uncertainty supplement to the dry held-out benchmark.

The recorded supplement is for the benchmark ``REPRODUCIBILITY.md`` lists as
``held-out-benchmark-590``, the default ``--target`` and ``--archived``. ``--target
AUC_740_mean`` also runs, but needs ``--archived`` pointed at that benchmark's own table, and
its naive reference stays the training-fold one below, not the global-mean baseline of
``held-out-benchmark-740``.

Re-runs the same seeded leave-one-condition-out benchmark as
``run_dry_benchmark.py`` (same data, factors, models, seeds) but keeps the
per-condition held-out predictions and, for the Gaussian process, the
predictive standard deviation. From those it reports what the summary table
cannot:

* held-out negative log predictive density (NLPD) for the Gaussian process,
  against a naive Gaussian reference (fold-mean, fold-SD);
* empirical coverage of central predictive intervals at several nominal
  levels (calibration), plus standardized-residual statistics;
* paired bootstrap intervals (over conditions) for each model's held-out R²
  and for pairwise R² differences, with the fraction of resamples in which
  each model ranks first.

It first checks that its point predictions reproduce the archived
``benchmark_results.tsv`` metrics within a stated tolerance, so the new numbers
describe the reported benchmark and not a different fit. The archived output
directory is never written to. Choose a new output directory; existing destinations
are refused before loading inputs. Reports are staged privately and published with
an exclusive directory rename; failed candidates are not deliberately removed.

Usage: uv run python scripts/benchmark/benchmark_uncertainty.py
Outputs (under --output-dir, default outputs/table_s2_benchmark_590_uncertainty):
predictions.tsv, uncertainty_results.{json,md}, RUN_METADATA.json
"""

from __future__ import annotations

import argparse
import csv
import ctypes
import errno
import hashlib
import io
import json
import math
import os
import subprocess
import sys
import tempfile
import warnings
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import numpy as np
from scipy.stats import norm
from sklearn.model_selection import LeaveOneOut

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_dry_benchmark as rdb  # noqa: E402

DEFAULT_OUT = REPO / "outputs/table_s2_benchmark_590_uncertainty"
ARCHIVED = REPO / "outputs/table_s2_benchmark_590/benchmark_results.tsv"
LEVELS = (0.5, 0.8, 0.9, 0.95)
R2_TOLERANCE = 0.003  # same tolerance REPRODUCIBILITY.md states for the archived table


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def loocv_with_std(X, y):
    """Leave-one-condition-out predictions for all three learned models and the
    naive fold mean; the Gaussian process also returns its predictive SD, taken
    from the fitted regressor on standardized inputs (the pipeline's predict()
    cannot return it)."""
    loo = LeaveOneOut()
    fns = rdb.models()
    pred = {k: np.zeros_like(y) for k in fns}
    gp_std = np.zeros_like(y)
    naive_mu = np.zeros_like(y)
    naive_sd = np.zeros_like(y)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for tr, te in loo.split(X):
            for label, fn in fns.items():
                m = fn()
                m.fit(X[tr], y[tr])
                if label == "GaussianProcess":
                    Xs = m.named_steps["standardscaler"].transform(X[te])
                    mu, sd = m.named_steps["gaussianprocessregressor"].predict(Xs, return_std=True)
                    pred[label][te], gp_std[te] = mu, sd
                else:
                    pred[label][te] = m.predict(X[te])
            naive_mu[te] = y[tr].mean()
            naive_sd[te] = y[tr].std(ddof=1)
    return pred, gp_std, naive_mu, naive_sd


def nlpd(y, mu, sd):
    """Mean negative log predictive density under a Gaussian predictive."""
    return float(-np.mean(norm.logpdf(y, loc=mu, scale=sd)))


def coverage(y, mu, sd, level):
    z = norm.ppf(0.5 + level / 2)
    return float(np.mean(np.abs(y - mu) <= z * sd))


def r2(y, pred):
    ss_res = np.sum((y - pred) ** 2)
    ss_tot = np.sum((y - y.mean()) ** 2)
    return 1 - ss_res / ss_tot


def bootstrap_r2(y, preds: dict, n_boot: int, seed: int):
    """Paired bootstrap over conditions: every model is scored on the same resample."""
    rng = np.random.default_rng(seed)
    labels = list(preds)
    n = len(y)
    draws = {k: np.empty(n_boot) for k in labels}
    for b in range(n_boot):
        idx = rng.integers(0, n, n)
        yb = y[idx]
        if np.var(yb) == 0:
            for k in labels:
                draws[k][b] = np.nan
            continue
        for k in labels:
            draws[k][b] = r2(yb, preds[k][idx])
    out: dict[str, Any] = {"n_boot": n_boot, "seed": seed, "per_model": {}, "pairwise_difference": {}, "fraction_ranked_first": {}}
    for k in labels:
        d = draws[k][np.isfinite(draws[k])]
        out["per_model"][k] = {"point": float(r2(y, preds[k])), "ci95": [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]}
    for i, a in enumerate(labels):
        for b_ in labels[i + 1:]:
            diff = draws[a] - draws[b_]
            diff = diff[np.isfinite(diff)]
            out["pairwise_difference"][f"{a} - {b_}"] = {
                "point": float(r2(y, preds[a]) - r2(y, preds[b_])),
                "ci95": [float(np.percentile(diff, 2.5)), float(np.percentile(diff, 97.5))],
                "fraction_positive": float(np.mean(diff > 0)),
            }
    mat = np.vstack([draws[k] for k in labels])
    ok = np.all(np.isfinite(mat), axis=0)
    best = np.argmax(mat[:, ok], axis=0)
    for i, k in enumerate(labels):
        out["fraction_ranked_first"][k] = float(np.mean(best == i))
    return out


def read_archived(path: Path) -> dict[str, dict[str, float]]:
    """Read a complete, unambiguous reference for the required learned models."""
    return _parse_archived(path.read_bytes())


def _parse_archived(contents: bytes) -> dict[str, dict[str, float]]:
    """Validate one captured reference, whose exact bytes can also be hashed."""
    required = set(rdb.models())
    records: dict[str, dict[str, float]] = {}
    with io.StringIO(contents.decode("utf-8"), newline="") as fh:
        reader = csv.DictReader(fh, delimiter="\t", strict=True)
        fields = reader.fieldnames
        if (not fields or len(set(fields)) != len(fields)
                or any(not field or field.strip() != field for field in fields)
                or not {"model", "R2"}.issubset(fields)):
            raise ValueError("archive requires unique headers containing model and R2")
        for row in reader:
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"malformed archive record at line {reader.line_num}")
            label = row["model"]
            if not label or label.strip() != label:
                raise ValueError(f"invalid model identity at line {reader.line_num}")
            if label in records:
                raise ValueError(f"duplicate model record at line {reader.line_num}")
            try:
                metrics = {key: float(value) for key, value in row.items() if key != "model"}
            except ValueError as exc:
                raise ValueError(f"invalid numeric field at line {reader.line_num}") from exc
            if label in required and not math.isfinite(metrics["R2"]):
                raise ValueError(f"nonfinite required R2 at line {reader.line_num}")
            records[label] = metrics
    missing = required - records.keys()
    if missing:
        raise ValueError(f"archive lacks required model records: {', '.join(sorted(missing))}")
    return records


def _assert_archive_unchanged(path: Path, expected_sha256: str) -> None:
    """Refuse publication if the reference no longer has its validated bytes."""
    try:
        observed = sha256(path)
    except OSError as exc:
        raise SystemExit(f"archived benchmark unavailable before publication: {path}") from exc
    if observed != expected_sha256:
        raise SystemExit(f"archived benchmark changed during replay: {path}")


def git_commit():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
    except Exception:
        return None


def parse_args(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--target", choices=rdb.TARGETS, default="AUC_590_mean")
    p.add_argument("--merged", type=Path, default=rdb.MERGED)
    p.add_argument("--archived", type=Path, default=ARCHIVED, help="archived benchmark TSV the point predictions must reproduce")
    p.add_argument("--output-dir", type=Path, default=DEFAULT_OUT)
    p.add_argument("--n-boot", type=int, default=2000)
    p.add_argument("--seed", type=int, default=0)
    return p.parse_args(argv)


def _publish_directory_exclusively(candidate: Path, out: Path) -> None:
    """Atomically publish a directory without replacing any destination entry."""
    source_bytes, destination_bytes = os.fsencode(candidate), os.fsencode(out)
    if b"\x00" in source_bytes or b"\x00" in destination_bytes:
        raise ValueError("embedded NUL in publication path")
    if sys.platform == "win32":
        # Windows rename refuses existing files and directories.
        os.rename(candidate, out)
        return
    libc = ctypes.CDLL(None, use_errno=True)
    if sys.platform == "darwin":
        rename = getattr(libc, "renamex_np", None)
        if rename is None:
            raise OSError(errno.ENOTSUP, "exclusive directory publication unavailable")
        rename.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint]
        rename.restype = ctypes.c_int
        result = rename(source_bytes, destination_bytes, 0x00000004)  # RENAME_EXCL
    elif sys.platform.startswith("linux"):
        rename = getattr(libc, "renameat2", None)
        if rename is None:
            raise OSError(errno.ENOTSUP, "exclusive directory publication unavailable")
        rename.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
        rename.restype = ctypes.c_int
        result = rename(-100, source_bytes, -100, destination_bytes, 1)  # AT_FDCWD, RENAME_NOREPLACE
    else:
        raise OSError(errno.ENOTSUP, "exclusive directory publication unavailable")
    if result != 0:
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error), str(candidate), None, str(out))


@contextmanager
def _staged_output_directory(out: Path) -> Iterator[Path]:
    """Keep partial reports private, without cleaning up failed publications."""
    if sys.platform == "win32":
        version = sys.version_info[:3]
        minimum_patch = {(3, 10): 15, (3, 11): 10, (3, 12): 4}
        if version[2] < minimum_patch.get(version[:2], 0):
            raise OSError(errno.ENOTSUP, "private staging requires a newer Windows Python maintenance release")
    out.parent.mkdir(parents=True, exist_ok=True)
    candidate = Path(tempfile.mkdtemp(prefix=".uncertainty-", dir=out.parent))
    yield candidate
    _publish_directory_exclusively(candidate, out)


def main(argv=None):
    args = parse_args(argv)
    out = args.output_dir
    if out.resolve() == ARCHIVED.parent.resolve():
        raise SystemExit("refusing to write into the archived benchmark directory")
    if out.exists() or out.is_symlink():
        raise SystemExit(f"refusing existing output destination: {out}")

    try:
        archive_bytes = args.archived.read_bytes()
        archived = _parse_archived(archive_bytes)
        archived_sha256 = hashlib.sha256(archive_bytes).hexdigest()
    except (OSError, ValueError, csv.Error) as exc:
        raise SystemExit(f"invalid archived benchmark {args.archived}: {exc}") from exc

    X, y, names = rdb.load(args.merged, args.target)
    pred, gp_std, naive_mu, naive_sd = loocv_with_std(X, y)

    # 1. reproduction check against the archived table
    repro = {}
    for label in pred:
        r2v, mae, rho, pak = rdb.metrics(y, pred[label])
        rec = {"R2": float(r2v), "MAE": float(mae), "Spearman_rho": float(rho), "Precision@5": float(pak)}
        if label in archived:
            rec["archived_R2"] = archived[label]["R2"]
            rec["R2_delta"] = r2v - archived[label]["R2"]
            rec["within_tolerance"] = bool(abs(rec["R2_delta"]) <= R2_TOLERANCE)
        repro[label] = rec
    reproduced = bool(all(v.get("within_tolerance", False) for v in repro.values())) if archived else None
    if reproduced is not True:
        failed = [label for label, values in repro.items() if not values.get("within_tolerance", False)]
        raise SystemExit(f"archived benchmark R2 tolerance exceeded for: {', '.join(failed)}")

    # 2. GP predictive distribution
    z = (y - pred["GaussianProcess"]) / gp_std
    gp = {
        "nlpd": nlpd(y, pred["GaussianProcess"], gp_std),
        "naive_reference_nlpd": nlpd(y, naive_mu, naive_sd),
        "coverage": {str(lvl): coverage(y, pred["GaussianProcess"], gp_std, lvl) for lvl in LEVELS},
        "naive_reference_coverage": {str(lvl): coverage(y, naive_mu, naive_sd, lvl) for lvl in LEVELS},
        "standardized_residuals": {"mean": float(z.mean()), "sd": float(z.std(ddof=1)),
                                    "fraction_abs_gt_2": float(np.mean(np.abs(z) > 2)), "max_abs": float(np.max(np.abs(z)))},
        "predictive_sd": {"min": float(gp_std.min()), "median": float(np.median(gp_std)), "max": float(gp_std.max())},
        "response_sd": float(y.std(ddof=1)),
    }

    # 2b. sensitivity: drop the condition with the largest |standardized residual|
    worst = int(np.argmax(np.abs(z)))
    keep = np.ones(len(y), dtype=bool)
    keep[worst] = False
    gp["sensitivity_excluding_largest_residual"] = {
        "condition": names[worst], "z": float(z[worst]), "n": int(keep.sum()),
        "nlpd": nlpd(y[keep], pred["GaussianProcess"][keep], gp_std[keep]),
        "naive_reference_nlpd": nlpd(y[keep], naive_mu[keep], naive_sd[keep]),
        "coverage": {str(lvl): coverage(y[keep], pred["GaussianProcess"][keep], gp_std[keep], lvl) for lvl in LEVELS},
        "standardized_residual_sd": float(z[keep].std(ddof=1)),
    }

    # 3. paired bootstrap for R²
    boot = bootstrap_r2(y, pred, args.n_boot, args.seed)

    results = {"target": args.target, "n_conditions": int(len(y)), "reproduction_of_archived_table": {"tolerance_R2": R2_TOLERANCE, "reproduced": reproduced, "per_model": repro},
               "gaussian_process_predictive": gp, "bootstrap_R2": boot,
               "notes": ["NLPD and coverage use the GP's Gaussian predictive on each held-out condition (kernel noise included), on the original response scale.",
                         "The naive reference predictive is Gaussian with the training-fold mean and SD.",
                         "Bootstrap resamples conditions with replacement; all models are scored on the same resample (paired). Intervals are percentile intervals.",
                         "Random forest and gradient boosting have no predictive distribution here, so NLPD is reported for the GP only."]}

    # Publish a complete candidate bound to the reference validated before fitting.
    _assert_archive_unchanged(args.archived, archived_sha256)
    with _staged_output_directory(out) as reports:
        with open(reports / "predictions.tsv", "x", newline="") as f:
            w = csv.writer(f, delimiter="\t")
            w.writerow(["condition", "observed", "pred_RandomForest", "pred_GradientBoosting", "pred_GaussianProcess", "gp_predictive_sd", "naive_fold_mean", "naive_fold_sd"])
            for i, nm in enumerate(names):
                w.writerow([nm, f"{y[i]:.6f}", f"{pred['RandomForest'][i]:.6f}", f"{pred['GradientBoosting'][i]:.6f}", f"{pred['GaussianProcess'][i]:.6f}", f"{gp_std[i]:.6f}", f"{naive_mu[i]:.6f}", f"{naive_sd[i]:.6f}"])
        with open(reports / "uncertainty_results.json", "x") as f:
            json.dump(results, f, indent=2)
        with open(reports / "uncertainty_results.md", "x") as f:
            f.write(f"# Held-out benchmark uncertainty supplement — {args.target}, n = {len(y)}\n\n")
            f.write(f"Reproduction of the archived table (tolerance ±{R2_TOLERANCE} R²): **{reproduced}**\n\n| Model | R² (this run) | R² (archived) | Δ |\n|---|---:|---:|---:|\n")
            for k, v in repro.items():
                f.write(f"| {k} | {v['R2']:+.4f} | {v.get('archived_R2', float('nan')):+.4f} | {v.get('R2_delta', float('nan')):+.4f} |\n")
            f.write(f"\n## Gaussian-process predictive distribution\n\nNLPD (held-out, mean per condition): **{gp['nlpd']:.3f}**; naive fold-mean/fold-SD reference: {gp['naive_reference_nlpd']:.3f} (lower is better).\n\n| Nominal central interval | GP empirical coverage | Naive reference |\n|---:|---:|---:|\n")
            for lvl in LEVELS:
                f.write(f"| {int(lvl*100)}% | {gp['coverage'][str(lvl)]:.3f} | {gp['naive_reference_coverage'][str(lvl)]:.3f} |\n")
            s = gp["standardized_residuals"]
            sx = gp["sensitivity_excluding_largest_residual"]
            f.write(f"\nExcluding the largest standardized residual ({sx['condition']}, z = {sx['z']:+.2f}; n = {sx['n']}): NLPD {sx['nlpd']:.3f} (naive reference {sx['naive_reference_nlpd']:.3f}); coverage " + ", ".join(f"{int(float(lvl)*100)}%: {v:.3f}" for lvl, v in sx['coverage'].items()) + f"; standardized-residual SD {sx['standardized_residual_sd']:.2f}.\n")
            f.write(f"\nStandardized residuals: mean {s['mean']:+.3f}, SD {s['sd']:.3f}, fraction |z|>2 = {s['fraction_abs_gt_2']:.3f}, max |z| = {s['max_abs']:.2f}. Predictive SD range {gp['predictive_sd']['min']:.3f}–{gp['predictive_sd']['max']:.3f} (median {gp['predictive_sd']['median']:.3f}) against a response SD of {gp['response_sd']:.3f}.\n")
            f.write(f"\n## Paired bootstrap over conditions (B = {boot['n_boot']}, seed {boot['seed']})\n\n| Model | R² | 95% interval | Fraction ranked first |\n|---|---:|---:|---:|\n")
            for k, v in boot["per_model"].items():
                f.write(f"| {k} | {v['point']:+.3f} | [{v['ci95'][0]:+.3f}, {v['ci95'][1]:+.3f}] | {boot['fraction_ranked_first'][k]:.3f} |\n")
            f.write("\n| Difference | Point | 95% interval | Fraction > 0 |\n|---|---:|---:|---:|\n")
            for k, v in boot["pairwise_difference"].items():
                f.write(f"| {k} | {v['point']:+.3f} | [{v['ci95'][0]:+.3f}, {v['ci95'][1]:+.3f}] | {v['fraction_positive']:.3f} |\n")
            f.write("\n" + "\n".join(f"- {n}" for n in results["notes"]) + "\n")
        import sklearn
        meta = {"script": "scripts/benchmark/benchmark_uncertainty.py", "git_commit": git_commit(), "target": args.target, "n_conditions": int(len(y)),
                "merged_csv": str(args.merged.relative_to(REPO)) if args.merged.is_relative_to(REPO) else str(args.merged), "merged_csv_sha256": sha256(args.merged),
                "archived_tsv": str(args.archived.relative_to(REPO)) if args.archived.is_relative_to(REPO) else str(args.archived), "archived_tsv_sha256": archived_sha256,
                "seeds": {"models": "random_state=0 as in run_dry_benchmark.py", "bootstrap": args.seed}, "n_boot": args.n_boot, "sklearn": sklearn.__version__, "numpy": np.__version__,
                "reproduced_archived_R2_within_tolerance": reproduced}
        with open(reports / "RUN_METADATA.json", "x") as f:
            json.dump(meta, f, indent=2)
        _assert_archive_unchanged(args.archived, archived_sha256)
    print(json.dumps({"reproduced": reproduced, "repro": {k: round(v["R2"], 4) for k, v in repro.items()}, "gp_nlpd": round(gp["nlpd"], 3), "naive_nlpd": round(gp["naive_reference_nlpd"], 3),
                      "coverage": gp["coverage"], "z": gp["standardized_residuals"], "boot": {k: v for k, v in boot["per_model"].items()}, "diff": boot["pairwise_difference"], "first": boot["fraction_ranked_first"]}, indent=1))


if __name__ == "__main__":
    main()
