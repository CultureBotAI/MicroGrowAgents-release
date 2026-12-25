"""Supplementary shared-control sensitivity of measured Round-2 growth AUC (#1253).

Reads pinned inputs without fitting curves or modifying the historical campaign.
Outputs must be new. All uncertainty is conditional on the observed four plates.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
try:
    from analyze_growth_auc_primary import CANDIDATES, CONTROL, integrals
    from fit_kinetic_curves import _load_biolog
finally:
    sys.path.pop(0)

from microgrowagents.analysis.plate_control_sensitivity import bootstrap_means, rank_candidates

METHODS = ("raw", "subtracted", "ratio")
PLAN = Path("provenance/exploratory/anova_factor_decomposition_v1.yaml")


def sha256(path: Path) -> str:
    """Hash a file without modifying it."""
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def check_pin(path: Path, expected: str) -> str:
    """Refuse changed inputs rather than updating a pin."""
    actual = sha256(path)
    if actual != expected:
        raise ValueError(f"SHA256 mismatch: {path}")
    return actual


def prepare_output(path: Path) -> None:
    """Create only a fresh output directory, never reuse a historical destination."""
    path.mkdir(parents=True, exist_ok=False)


def validate_screen(wells: pd.DataFrame) -> None:
    """Enforce the complete observed design, without a fitted-curve quality filter."""
    if len(wells) != 292:
        raise ValueError("Expected 292 measured wells")
    if wells.duplicated(["plate", "well"]).any():
        raise ValueError("Unexpected duplicate plate/well identity")
    if set(wells.plate) != {1, 2, 3, 4} or not np.isfinite(wells.auc).all():
        raise ValueError("Expected four plates and finite measured AUC values")
    candidates = wells[wells.condition != CONTROL]
    if (candidates.groupby("condition").plate.nunique() != 1).any():
        raise ValueError("Each candidate must occupy one plate")
    if candidates.condition.nunique() != 69 or not (
        candidates.groupby("condition").size() == 4
    ).all():
        raise ValueError("Expected 69 candidates with four wells each")
    controls = wells[wells.condition == CONTROL].groupby("plate").size()
    if controls.to_dict() != {1: 4, 2: 4, 3: 4, 4: 4}:
        raise ValueError("Expected four MP_plus wells on each plate")


def verify_measured_auc(time: np.ndarray, signal: np.ndarray, reference: float) -> float:
    """Reuse the measured signed integral and check the retained well-level value."""
    auc = integrals(time, signal)[1]
    if not np.isfinite(reference) or abs(auc - reference) > 1e-12:
        raise ValueError("Measured AUC mismatch against retained well-level table")
    return abs(auc - reference)


def load_inputs(input_root: Path) -> tuple[pd.DataFrame, dict, list[dict]]:
    """Check immutable raw pins, assignments and independently reproduced AUC bytes."""
    frozen = json.loads((ROOT / "frozen_baseline.json").read_text())["entities"]
    source = yaml.safe_load((ROOT / PLAN).read_text())["inputs"]["r2_per_well_590"]
    receipts = []

    def pinned(record: dict, identity: str) -> Path:
        path = input_root / record["path"]
        receipts.append({"identity": identity, "path": record["path"],
                         "sha256": check_pin(path, record["sha256"])})
        return path

    table = pd.read_csv(pinned(source, "r2_per_well_590"), sep="\t")
    assignment = pd.read_excel(pinned(frozen["ent:r2_well_assignment"], "ent:r2_well_assignment"))
    assignment["Well"] = assignment.Well.str.replace(
        r"^([A-H])(\d)$", r"\g<1>0\g<2>", regex=True
    )
    calibration = assignment.Condition_ID.str.fullmatch(r"Nd_[\d.]+uM")
    if len(assignment) != 340 or int(calibration.sum()) != 48:
        raise ValueError("Expected 340 assignments including 48 Nd calibration wells")
    key = ["Plate", "Well", "Condition_ID", "Replicate"]
    expected = assignment.loc[~calibration, key].sort_values(key).reset_index(drop=True)
    observed = table[key].sort_values(key).reset_index(drop=True)
    pd.testing.assert_frame_equal(expected, observed, check_dtype=False)
    wells = table.rename(columns={"Plate": "plate", "Well": "well",
                                 "Condition_ID": "condition", "AUC_above_baseline": "auc"})
    validate_screen(wells)
    diagnostics: dict = {"sample_wells": 292, "candidates": 69,
                         "calibration_wells_excluded": 48, "fit_quality_exclusions": 0,
                         "poor_fit_wells_retained": int((~table.fit_quality_ok).sum()),
                         "plates": []}
    for plate in range(1, 5):
        identity = f"ent:r2_biolog_raw_{plate}"
        raw = _load_biolog(pinned(frozen[identity], identity), 590)
        time = (raw["Read At"] - raw["Read At"].iloc[0]).dt.total_seconds().to_numpy() / 3600
        if len(time) != 144 or not np.isclose(time[-1], 47.66583333333333, atol=1e-10):
            raise ValueError("Expected complete 144-read observed 0–47.666 h window")
        errors = [verify_measured_auc(time, raw[row.well].to_numpy(float), row.auc)
                  for row in wells[wells.plate == plate].itertuples()]
        diagnostics["plates"].append({"plate": plate, "timepoints": len(time),
                                      "start_h": float(time[0]), "end_h": float(time[-1]),
                                      "max_auc_error": max(errors)})
    return wells[["plate", "well", "condition", "auc"]], diagnostics, receipts


def interval(values: np.ndarray) -> tuple[float, float]:
    """Pointwise empirical percentile interval over explicitly finite estimates."""
    finite = values[np.isfinite(values)]
    if not len(finite):
        return (float("nan"), float("nan"))
    low, high = np.quantile(finite, [0.025, 0.975], method="linear")
    return float(low), float(high)


def analyze(wells: pd.DataFrame, seed: int, iterations: int) -> dict[str, pd.DataFrame]:
    """Calculate point estimates and joint well-bootstrap uncertainty for all methods."""
    samples = bootstrap_means(wells, seed=seed, n_bootstrap=iterations)
    candidate_ids = list(samples.candidate_ids)
    raw_means = wells[wells.condition != CONTROL].groupby("condition").auc.mean()
    control_means = wells[wells.condition == CONTROL].groupby("plate").auc.mean()
    raw = raw_means.loc[candidate_ids].to_numpy()
    denominator = control_means.loc[list(samples.candidate_plates)].to_numpy()
    ratio = np.divide(raw, denominator, out=np.full_like(raw, np.nan), where=denominator != 0)
    points = {"raw": raw, "subtracted": raw - denominator, "ratio": ratio}
    point_ranks = {method: rank_candidates(values[None, :], top_k=5)
                   for method, values in points.items()}
    rows = []
    for method in METHODS:
        draws = getattr(samples, method)
        ranks = rank_candidates(draws, top_k=5)
        for j, candidate in enumerate(candidate_ids):
            lo, hi = interval(draws[:, j])
            rank_lo, rank_hi = interval(ranks.average_ranks[:, j])
            valid = ranks.valid_rows
            rows.append({"condition": candidate, "plate": samples.candidate_plates[j],
                         "validated": candidate in CANDIDATES, "method": method,
                         "estimate": points[method][j], "ci_low": lo, "ci_high": hi,
                         "finite_effect_iterations": int(np.isfinite(draws[:, j]).sum()),
                         "rank": point_ranks[method].average_ranks[0, j],
                         "rank_shift_from_raw": (point_ranks[method].average_ranks[0, j]
                                                 - point_ranks["raw"].average_ranks[0, j]),
                         "rank_ci_low": rank_lo, "rank_ci_high": rank_hi,
                         "mean_bootstrap_rank": (float(ranks.average_ranks[valid, j].mean())
                                                 if valid.any() else np.nan),
                         "point_top5_weight": point_ranks[method].top_k_membership[0, j],
                         "top5_probability": (float(ranks.top_k_membership[valid, j].mean())
                                               if valid.any() else np.nan),
                         "valid_ranking_iterations": int(valid.sum())})
    controls = []
    differences = []
    for j, plate in enumerate(samples.plate_ids):
        group = wells[(wells.plate == plate) & (wells.condition == CONTROL)].sort_values("well")
        values = group.auc.to_numpy()
        mean, sd = float(values.mean()), float(values.std(ddof=1))
        half = float(stats.t.ppf(0.975, len(values) - 1) * sd / np.sqrt(len(values)))
        draws = samples.control_means[:, j]
        lo, hi = interval(draws)
        near_zero = max(1e-12, 1e-12 * float(np.max(np.abs(values))))
        controls.append({"plate": plate, "wells": ",".join(group.well), "n": len(values),
                         "mean": mean, "sd": sd, "min_well": values.min(),
                         "max_well": values.max(), "t95_low": mean - half,
                         "t95_high": mean + half, "bootstrap95_low": lo,
                         "bootstrap95_high": hi, "denominator_min": draws.min(),
                         "denominator_max": draws.max(), "zero_denominators": int((draws == 0).sum()),
                         "negative_denominators": int((draws < 0).sum()),
                         "near_zero_threshold": near_zero,
                         "near_zero_denominators": int((np.abs(draws) <= near_zero).sum()),
                         "bootstrap_interval_crosses_zero": lo <= 0 <= hi,
                         "t_interval_crosses_zero": mean - half <= 0 <= mean + half})
    for j, k in combinations(range(len(samples.plate_ids)), 2):
        lo, hi = interval(samples.control_means[:, j] - samples.control_means[:, k])
        p, q = samples.plate_ids[j], samples.plate_ids[k]
        differences.append({"plate_a": p, "plate_b": q,
                            "mean_difference": control_means[p] - control_means[q],
                            "ci_low": lo, "ci_high": hi})
    agreements = []
    for a, b in combinations(METHODS, 2):
        valid = np.isfinite(points[a]).all() and np.isfinite(points[b]).all()
        correlation_defined = (valid and np.any(points[a] != points[a][0])
                               and np.any(points[b] != points[b][0]))
        wa, wb = point_ranks[a].top_k_membership[0], point_ranks[b].top_k_membership[0]
        agreements.append({"method_a": a, "method_b": b,
                           "spearman": float(stats.spearmanr(points[a], points[b]).statistic)
                           if correlation_defined else np.nan,
                           "kendall_tau_b": float(stats.kendalltau(points[a], points[b]).statistic)
                           if correlation_defined else np.nan,
                           "top5_shared_weight": float(np.minimum(wa, wb).sum()),
                           "top5_jaccard": float(np.minimum(wa, wb).sum()
                                                  / np.maximum(wa, wb).sum()),
                           "max_absolute_rank_shift": float(np.max(np.abs(
                               point_ranks[a].average_ranks - point_ranks[b].average_ranks)))})
    return {"candidate_estimates": pd.DataFrame(rows), "control_summary": pd.DataFrame(controls),
            "control_differences": pd.DataFrame(differences),
            "rank_agreement": pd.DataFrame(agreements)}


def make_figure(wells: pd.DataFrame, tables: dict[str, pd.DataFrame], destination: Path) -> None:
    """Render observed control variation, rank shifts and joint-bootstrap top-five support."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    figure, axes = plt.subplots(1, 3, figsize=(14, 4.8), layout="constrained")
    controls = tables["control_summary"]
    for row in controls.itertuples():
        values = wells[(wells.plate == row.plate) & (wells.condition == CONTROL)].auc
        axes[0].scatter(row.plate + np.linspace(-0.09, 0.09, len(values)), values, color="#506680")
        axes[0].errorbar(row.plate, row.mean,
                         yerr=[[row.mean - row.t95_low], [row.t95_high - row.mean]],
                         fmt="D", color="black", capsize=4)
    axes[0].set(xlabel="Plate", ylabel="590 nm AUC (absorbance · h)", xticks=[1, 2, 3, 4],
                title="MP_plus wells; mean and t 95% CI")
    estimates = tables["candidate_estimates"]
    ranks = estimates.pivot(index="condition", columns="method", values="rank")
    for method, color in [("subtracted", "#007c91"), ("ratio", "#ae4b24")]:
        axes[1].scatter(ranks.raw, ranks[method], s=18, alpha=0.7, label=method, color=color)
    axes[1].plot([1, 69], [1, 69], "k--", lw=0.7)
    axes[1].set(xlabel="Unnormalized rank", ylabel="Normalized rank", title="Candidate ordering (1 = highest)")
    axes[1].legend()
    selected = sorted(set(estimates.loc[estimates.point_top5_weight > 0, "condition"]) | set(CANDIDATES))
    probability = estimates.pivot(index="condition", columns="method", values="top5_probability")
    array = probability.loc[selected, list(METHODS)].to_numpy()
    mesh = axes[2].imshow(array, vmin=0, vmax=1, cmap="Blues", aspect="auto")
    axes[2].set(xticks=range(3), xticklabels=METHODS, yticks=range(len(selected)),
                yticklabels=[s + (" *" if s in CANDIDATES else "") for s in selected],
                title="Bootstrap top-five membership\n* Carried into validation")
    for i, row in enumerate(array):
        for j, value in enumerate(row):
            axes[2].text(j, i, f"{value:.2f}", ha="center", va="center",
                         color="white" if value > 0.6 else "black", fontsize=8)
    figure.colorbar(mesh, ax=axes[2], shrink=0.65)
    figure.savefig(destination / "shared_control_sensitivity.png", dpi=180)
    figure.savefig(destination / "shared_control_sensitivity.pdf")
    plt.close(figure)


def markdown_table(frame: pd.DataFrame) -> str:
    """Small dependency-free Markdown table with explicitly missing estimates."""
    def cell(value: object) -> str:
        return f"{value:.4f}" if isinstance(value, float) else str(value)
    return "\n".join(["| " + " | ".join(frame.columns) + " |",
                       "| " + " | ".join(["---"] * len(frame.columns)) + " |"] +
                      ["| " + " | ".join(cell(v) for v in row) + " |"
                       for row in frame.itertuples(index=False, name=None)])


def write_report(tables: dict[str, pd.DataFrame], diagnostics: dict, output: Path,
                 seed: int, iterations: int) -> None:
    """Write technical results with the conditional uncertainty contract attached."""
    estimates = tables["candidate_estimates"]
    top = estimates[estimates.point_top5_weight > 0].sort_values(["method", "rank"])
    validation = estimates[estimates.validated].sort_values(["condition", "method"])
    controls = tables["control_summary"]
    denominator_counts = controls[["zero_denominators", "negative_denominators",
                                   "near_zero_denominators"]].sum().to_dict()
    invalid_rankings = {method: iterations - int(estimates.loc[estimates.method == method,
                                                              "valid_ranking_iterations"].iloc[0])
                        for method in METHODS}
    minimum_control_mean = float(controls["mean"].min())
    control_mean_ratio = (
        f"{float(controls['mean'].max()) / minimum_control_mean:.4f}"
        if minimum_control_mean != 0 else "undefined (minimum control mean is zero)"
    )
    text = f"""# Round-2 shared-control sensitivity — supplementary analysis

New retrospective sensitivity analysis, not an original campaign activity. Frozen results and pins
are unchanged. Endpoint: signed within-well first-reading-subtracted 590 nm absorbance AUC,
0–{diagnostics['plates'][0]['end_h']:.6f} h (144 readings). All 292 measured wells are retained,
including {diagnostics['poor_fit_wells_retained']} wells failing fitted-curve QC. The 48 Nd calibration
assignments are excluded from this growth screen. Each of 69 designed media occupies one plate
with four wells; MP_plus has four wells on each plate. Uncertainty concerns within-run replicate wells.

Unnormalized means already subtract each well's baseline. Subtracted and ratio estimates use
the mean of that candidate's own plate controls. They assume, respectively, a transferable
additive or multiplicative plate effect. Media-by-plate interactions cannot be estimated here.

## MP_plus controls

All AUC units are absorbance · h. SD is sample SD (ddof=1). t intervals use df=3 and assume
independent, approximately normal well errors. Bootstrap intervals are pointwise 2.5–97.5
percentiles, conditional on the observed wells; neither interval includes new-plate variability.
Four control wells provide limited information about the tails. Differences describe controls,
not an equivalence test for absence of plate effects.

{markdown_table(tables['control_summary'][['plate', 'wells', 'n', 'mean', 'sd', 't95_low', 't95_high', 'bootstrap95_low', 'bootstrap95_high']])}

Plate-mean range: {controls['mean'].max() - controls['mean'].min():.4f} absorbance · h;
largest/smallest mean ratio: {control_mean_ratio}.
The six descriptive control differences below have pointwise bootstrap intervals; they are
not a multiplicity-adjusted testing family and do not identify a causal plate effect.

{markdown_table(tables['control_differences'])}

## Ranking agreement

Descending average ranks; Kendall tau-b and Spearman over all 69 candidates. Ties at the fifth
position share the remaining top-five membership weight. Rank shift is normalized minus raw:
negative values indicate a rise. Controls are never ranked as candidates.

{markdown_table(tables['rank_agreement'])}

## Point-estimate top five and uncertainty

Effect intervals are pointwise percentile intervals, not simultaneous or selection-adjusted.
Top-five frequency is bootstrap membership, not a posterior probability or a significance test.

{markdown_table(top[['method', 'condition', 'plate', 'estimate', 'ci_low', 'ci_high', 'rank', 'rank_ci_low', 'rank_ci_high', 'top5_probability']])}

## Candidates carried into validation

This is a fixed historical candidate set; evaluating it at 590 nm does not redefine its selection
basis. Their original ordering and subsequent 600 nm validation remain unchanged.

{markdown_table(validation[['condition', 'plate', 'method', 'rank', 'rank_shift_from_raw', 'rank_ci_low', 'rank_ci_high', 'top5_probability']])}

## Resampling and denominators

NumPy default_rng seed {seed}; {iterations:,} iterations. Independently sample four wells with
replacement per candidate and four controls per plate. Reuse each plate's single sampled control
mean across all its candidates, and the same candidate draw across all three methods. This
preserves the shared-reference covariance. Resampling holds candidate identities and plates fixed.
Empirical bootstrap support cannot recover unobserved plate effects or well dependencies.

Zero denominators produce undefined ratios. Signed ratios are not clipped; negative and numerically
near-zero denominators (max(1e-12, 1e-12 × maximum absolute observed control AUC)) are counted.
Zero-crossing t/bootstrap intervals flag unstable ratio interpretation. Ranking iterations with
any undefined candidate are excluded as a whole and counted; finite effect intervals explicitly
report their denominators. Inspect control_summary.tsv and candidate_estimates.tsv before use.

Observed denominator flags across plate/iteration draws: {denominator_counts}.
Undefined complete-ranking iterations by method: {invalid_rankings}.
At this iteration count, the maximum Monte Carlo SE of a membership frequency is
{0.5 / np.sqrt(iterations):.5f}; sampling uncertainty is a separate limitation.

## Relation to earlier analyses

The retained 590 nm nested response-surface analysis compared raw and control-subtracted AUC
prediction skill (R² 0.6453 versus 0.5885 with the control included), not ranking uncertainty.
The historical tau 0.8090 and identical top five describe 740 nm AUC. The explicit plate-blocked
regression addressed Nd absorbance. benchmark_uncertainty.py resamples condition-level prediction
errors, not shared control wells. Those artifacts are preserved.

![Controls, candidate rank changes and top-five membership](shared_control_sensitivity.png)

## Interpretation boundary

Use rank_agreement.tsv, candidate_estimates.tsv and the control diagnostics together. Agreement
supports only descriptive within-run robustness under the examined normalizations. Exact ordering
near the fifth-place boundary requires the rank intervals and membership frequencies. Stronger
generalization to new plates/runs or a candidate-specific correction requires independently
replicated candidate placement across plates/runs. No candidate pairwise testing is performed.

RUN_METADATA.json records sources, code/environment, settings and every output checksum.
"""
    (output / "REPORT.md").write_text(text)


def main() -> None:
    """Run only on pinned sources, and retain a standalone reproducibility receipt."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=20261007)
    parser.add_argument("--iterations", type=int, default=50000)
    args = parser.parse_args()
    if args.output_dir.exists() or args.output_dir.is_symlink():
        raise FileExistsError(f"Output must be new: {args.output_dir}")
    if args.iterations < 100:
        raise ValueError("Use at least 100 bootstrap iterations")
    wells, diagnostics, sources = load_inputs(args.input_root)
    tables = analyze(wells, args.seed, args.iterations)
    prepare_output(args.output_dir)
    wells.to_csv(args.output_dir / "well_auc.tsv", sep="\t", index=False)
    for name, frame in tables.items():
        frame.to_csv(args.output_dir / f"{name}.tsv", sep="\t", index=False)
    make_figure(wells, tables, args.output_dir)
    write_report(tables, diagnostics, args.output_dir, args.seed, args.iterations)
    code_paths = [Path(__file__).relative_to(ROOT),
                  Path("src/microgrowagents/analysis/plate_control_sensitivity.py"),
                  Path("scripts/analyze_growth_auc_primary.py"), Path("scripts/fit_kinetic_curves.py"),
                  Path("frozen_baseline.json"), PLAN, Path("pyproject.toml"), Path("uv.lock")]
    for record in sources:
        check_pin(args.input_root / record["path"], record["sha256"])
    receipt: dict = {"schema_version": 1, "analysis": "round2-shared-control-auc-v1",
               "classification": "supplementary retrospective sensitivity; new activity",
               "created_utc": datetime.now(timezone.utc).isoformat(), "command": sys.argv,
               "git_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT,
                                                        text=True).strip(),
               "git_status": subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT,
                                                      text=True).splitlines(),
               "python": sys.version, "platform": platform.platform(),
               "packages": {p: importlib.metadata.version(p) for p in
                            ["numpy", "pandas", "scipy", "matplotlib", "openpyxl"]},
               "settings": {"seed": args.seed, "iterations": args.iterations,
                            "rng": "numpy.default_rng/PCG64", "interval": "pointwise percentile 95%",
                            "resampling": "independent candidate wells; one control draw per plate reused",
                            "exclusions": "48 calibration assignments only; no fit-quality exclusion"},
               "input_root": str(args.input_root.resolve()), "inputs": sources,
               "input_verification": diagnostics,
               "code_and_contract_sha256": {str(p): sha256(ROOT / p) for p in code_paths},
               "outputs": {p.name: sha256(p) for p in sorted(args.output_dir.iterdir()) if p.is_file()}}
    (args.output_dir / "RUN_METADATA.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(f"Verified {len(wells)} wells; wrote {len(receipt['outputs'])} outputs to {args.output_dir}")


if __name__ == "__main__":
    main()
