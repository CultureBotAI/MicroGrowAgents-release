"""Fit logistic and Gompertz growth curves to raw Biolog kinetic data.

The round-2 (DBTL2) growth data ships per-condition rollups
(``condition_design_outputs_merged.csv``) with pre-computed kinetic metrics
(AUC, max_delta, μ_max, doubling_time). The default round-2 adapter
(``scripts/build_round2_replicate_statistics.py``) trusts those values.

This script provides an independent, in-house fit so we can:

1. Sanity-check the collaborator's rollup by comparing per-condition μ_max,
   K (carrying capacity), and AUC.
2. Produce a per-well parameter table for future use (e.g., propagating
   uncertainty from individual fits into the response-surface step).
3. Catch wells where the Gompertz / logistic model fits poorly (R² < 0.9),
   which is a common failure mode for Biolog plates that saturate, lag
   pathologically, or carry dye-reduction artifacts at 590 nm.

Both models are 3-parameter (Zwietering et al., 1990 parameterisation):

    logistic:  y(t) = A / (1 + exp(4 * mu_max / A * (lambda - t) + 2))
    Gompertz:  y(t) = A * exp(-exp(mu_max * e / A * (lambda - t) + 1))

where A = K - y0 is the asymptotic OD increase and ``lambda`` is the lag time (h).

``mu_max`` IS NOT A SPECIFIC GROWTH RATE. This docstring said "maximum specific growth
rate (h⁻¹)" until 2026-07-29, and that was wrong. In the Zwietering parameterisation
``mu_max`` is the maximum ABSOLUTE SLOPE of the fitted curve, with units of OD/hour. The
two differ by the biomass at which the slope is measured, so they are not
interchangeable and ln(2)/mu_max is not a doubling time. Comparing this column against
the collaborator's own per-condition estimate for the same wells makes the size of the
error concrete: median 0.0042 here against 0.1665 there.

Two output columns exist for the same reason — the wrong names are load-bearing in saved
outputs and are kept, with correctly-named siblings beside them:

* ``AUC`` integrates RAW od, so it is dominated by the unblanked starting baseline.
  ``AUC_above_baseline`` integrates the curve actually fitted, and is the quantity the
  ART training input calls ``AUC_740_mean``.
* ``doubling_time_h`` is ln(2)/mu_max, which is hours-per-OD rather than hours.
  ``inverse_max_slope_h_per_OD`` carries the same number under a name that says so.
* ``mu_max`` collides by NAME with the collaborator's ``mu_max_*_mean_per_h``, which
  really is a specific growth rate in 1/h. ``max_slope_od_per_h`` carries this script's
  value under a name that cannot be confused with it (#691). The registry of both
  quantities, and the guard against a frame silently carrying them together, live in
  ``microgrowagents.analysis.mu_max_estimators``.

Nothing should rank conditions on ``AUC`` or ``doubling_time_h``.

Usage::

    uv run python scripts/fit_kinetic_curves.py \\
        data/experimental/plate_designs_v10_maxprooptblock_long__round2_results \\
        --model gompertz \\
        --output outputs/round2_kinetic_fits

The script writes a per-well TSV (parameters + R²) and a per-condition
comparison TSV that joins the in-house aggregate against the collaborator's
rollup.
"""

from __future__ import annotations

import argparse
import math
import re
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

from scipy.optimize import OptimizeWarning, curve_fit

from microgrowagents.analysis.mu_max_estimators import (
    INHOUSE_SIBLING_COLUMN as MU_MAX_SIBLING,
    data_dictionary_markdown,
)


WELL_RE = re.compile(r"^[A-H](0[1-9]|1[0-2])$")


def gompertz(t: np.ndarray, A: float, mu_max: float, lag: float) -> np.ndarray:
    """Zwietering Gompertz model (3-param).

    Numerical guard: clip the inner exponential argument to avoid overflow
    when the fit drifts to large ``lag`` or small ``A``.
    """
    inner = (mu_max * math.e / A) * (lag - t) + 1.0
    inner = np.clip(inner, -50.0, 50.0)
    return A * np.exp(-np.exp(inner))


def logistic(t: np.ndarray, A: float, mu_max: float, lag: float) -> np.ndarray:
    """Zwietering logistic model (3-param)."""
    arg = (4.0 * mu_max / A) * (lag - t) + 2.0
    arg = np.clip(arg, -50.0, 50.0)
    return A / (1.0 + np.exp(arg))


MODELS = {"gompertz": gompertz, "logistic": logistic}

#: Below this, the fitted PARAMETERS do not describe the data and must not be ranked on.
#: The module docstring has claimed this threshold since it was written; until 2026-07-29
#: nothing enforced it, so 10 round-2 wells with R2 down to 0.074 fed fitted slopes into
#: condition means — and on `max_slope_740` the three worst-fitted conditions occupied
#: three of the top five places. Now surfaced as `fit_quality_ok` per well.
R2_THRESHOLD = 0.9


def fit_one_well(
    times_h: np.ndarray,
    od: np.ndarray,
    model: str = "gompertz",
) -> dict:
    """Fit a single growth curve. Returns a dict of parameters plus R²/RMSE/AUC.

    Returns ``mu_max=NaN`` if the fit fails or the curve has insufficient signal
    (delta OD < 0.02 across the run).
    """
    func = MODELS[model]
    y0 = float(od[0])
    y = od - y0  # work in OD-above-baseline so the asymptote A == K - y0
    span = float(np.nanmax(y) - np.nanmin(y))
    # numpy 2.x renamed trapz -> trapezoid; fall back for older versions.
    trapezoid = getattr(np, "trapezoid", np.trapz)
    # `AUC` integrates RAW od and is therefore dominated by the starting baseline:
    # the Biolog exports are unblanked, so a well that never grew still accumulates
    # y0 x duration. Kept under its original name because saved outputs reference it.
    auc = float(trapezoid(od, times_h))
    # `AUC_above_baseline` integrates the same curve the fit uses. This is the
    # blank-corrected quantity, and it is what the ART training input calls
    # `AUC_740_mean` — subtracting y0 x duration from `AUC` reproduces that column to
    # 5e-4 with Spearman 1.0 across all 69 conditions. Added 2026-07-29 after a review
    # of PR #88 found the metric-sensitivity table ranking on the raw integral: on the
    # raw version 3 conditions clear q<0.10 and none positively, on this one 32 clear
    # it and 18 positively, and MPOB_008/MPOB_058 swap first and second place.
    auc_above_baseline = float(trapezoid(y, times_h))

    if span < 0.02 or np.all(~np.isfinite(y)):
        return {
            "y0": y0,
            "A": float("nan"),
            "mu_max": float("nan"),
            MU_MAX_SIBLING: float("nan"),
            "lag": float("nan"),
            "K": float("nan"),
            "doubling_time_h": float("nan"),
            "R2": float("nan"),
            "RMSE": float("nan"),
            "AUC": auc,
            "AUC_above_baseline": auc_above_baseline,
            "inverse_max_slope_h_per_OD": float("nan"),
            "fit_ok": False,
            "fit_quality_ok": False,
        }

    p0 = (max(span, 0.05), 0.2, max(times_h[0], 1.0))
    bounds = ([1e-3, 1e-4, 0.0], [10.0, 10.0, times_h[-1]])
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", OptimizeWarning)
            popt, _ = curve_fit(func, times_h, y, p0=p0, bounds=bounds, maxfev=4000)
    except Exception:
        return {
            "y0": y0,
            "A": float("nan"),
            "mu_max": float("nan"),
            MU_MAX_SIBLING: float("nan"),
            "lag": float("nan"),
            "K": float("nan"),
            "doubling_time_h": float("nan"),
            "R2": float("nan"),
            "RMSE": float("nan"),
            "AUC": auc,
            "AUC_above_baseline": auc_above_baseline,
            "inverse_max_slope_h_per_OD": float("nan"),
            "fit_ok": False,
            "fit_quality_ok": False,
        }

    A, mu_max, lag = popt
    y_hat = func(times_h, A, mu_max, lag)
    ss_res = float(np.sum((y - y_hat) ** 2))
    ss_tot = float(np.sum((y - y.mean()) ** 2)) or 1e-12
    r2 = 1.0 - ss_res / ss_tot
    rmse = math.sqrt(ss_res / len(y))
    # `doubling_time_h` IS NOT A DOUBLING TIME, and the name is retained only because
    # saved outputs reference it. In the Zwietering parameterisation used above, `mu_max`
    # is the maximum ABSOLUTE SLOPE of the fitted curve — units of OD/hour — not a
    # specific growth rate in 1/hour. So ln(2)/mu_max has units of hour/OD and is not a
    # time. The magnitudes say so plainly: this column's median is ~164 h against the
    # collaborator's 4.19 h for the same wells, a ~39x discrepancy.
    #
    # Computing a real doubling time needs a specific rate, i.e. the slope divided by the
    # biomass at which it was measured; that is a different quantity from anything fitted
    # here. Until someone derives it, `inverse_max_slope_h_per_OD` carries the value under
    # a name that states what it is, and nothing should rank on it.
    dt = math.log(2.0) / mu_max if mu_max > 0 else float("nan")

    return {
        "y0": y0,
        "A": A,
        "mu_max": mu_max,
        "lag": lag,
        # Same number, under a name that states the quantity and its unit. See #691:
        # the collaborator's mu_max_*_per_h is a specific growth rate in 1/h, this is a
        # maximum absolute slope in OD/h, and joined on Condition_ID they read as one
        # column disagreeing with itself by ~40x.
        MU_MAX_SIBLING: mu_max,
        "K": y0 + A,
        "doubling_time_h": dt,
        "inverse_max_slope_h_per_OD": dt,
        "R2": r2,
        "RMSE": rmse,
        "AUC": auc,
        "AUC_above_baseline": auc_above_baseline,
        # `fit_ok` means the optimiser CONVERGED on a curve with signal. It says nothing
        # about whether the curve describes the data, and this module's docstring claimed
        # to catch poor fits (R2 < 0.9) while nothing ever filtered on it — 10 of 292
        # round-2 wells sit below that line, one at R2 = 0.074.
        #
        # Kept as two separate flags because they answer different questions and the
        # distinction is load-bearing: a well whose Gompertz fit is meaningless still has
        # a perfectly good MEASURED curve, so quantities integrated from the data
        # (AUC_above_baseline) remain valid where fitted PARAMETERS (mu_max, A, lag) do
        # not. Collapsing them would either discard good data or launder bad parameters.
        "fit_ok": True,
        "fit_quality_ok": bool(r2 >= R2_THRESHOLD),
    }


def _load_biolog(csv_path: Path, wavelength: int) -> pd.DataFrame:
    df = pd.read_csv(csv_path)
    df.columns = [c.lstrip("﻿") for c in df.columns]
    df = df[df["Wavelength"] == wavelength].copy()
    df["Read At"] = pd.to_datetime(df["Read At"])
    df = df.sort_values("Read At").reset_index(drop=True)
    return df


def fit_plate(
    csv_path: Path,
    plate_num: int,
    well_assign: pd.DataFrame,
    model: str,
    wavelength: int,
) -> pd.DataFrame:
    """Fit every sample well on one Biolog plate. Returns a per-well DataFrame."""
    plate = _load_biolog(csv_path, wavelength=wavelength)
    elapsed = (plate["Read At"] - plate["Read At"].iloc[0]).dt.total_seconds().values / 3600.0
    well_cols = [c for c in plate.columns if WELL_RE.match(c)]

    # Map wells to Condition_ID for this plate (drop calibration standards).
    plate_wells = well_assign[well_assign["Plate"] == plate_num].copy()
    plate_wells["Well"] = (
        plate_wells["Well"].astype(str).str.replace(r"^([A-H])(\d)$", r"\g<1>0\g<2>", regex=True)
    )
    plate_wells = plate_wells[~plate_wells["Condition_ID"].astype(str).str.match(r"^Nd_[\d.]+uM$")]
    cond_lookup = dict(zip(plate_wells["Well"], plate_wells["Condition_ID"]))
    rep_lookup = dict(zip(plate_wells["Well"], plate_wells["Replicate"]))

    rows = []
    for well in well_cols:
        if well not in cond_lookup:
            continue
        od = plate[well].astype(float).values
        params = fit_one_well(elapsed, od, model=model)
        rows.append(
            {
                "Plate": plate_num,
                "Well": well,
                "Condition_ID": cond_lookup[well],
                "Replicate": rep_lookup[well],
                **params,
            }
        )
    return pd.DataFrame(rows)


def compare_to_collaborator(
    per_well: pd.DataFrame,
    collaborator_csv: Path,
) -> pd.DataFrame:
    """Aggregate per-well fits to per-condition, then join the collaborator's rollup.

    Reports per-condition difference and the Pearson correlation between
    in-house and collaborator μ_max / AUC / doubling time.
    """
    agg = (
        per_well.groupby("Condition_ID")
        .agg(
            mu_max_inhouse=("mu_max", "mean"),
            mu_max_inhouse_std=("mu_max", "std"),
            max_slope_inhouse_od_per_h=("mu_max", "mean"),
            AUC_inhouse=("AUC", "mean"),
            doubling_time_inhouse=("doubling_time_h", "mean"),
            K_inhouse=("K", "mean"),
            R2_mean=("R2", "mean"),
            fit_ok_fraction=("fit_ok", "mean"),
        )
        .reset_index()
    )

    rollup = pd.read_csv(collaborator_csv).rename(columns={"condition": "Condition_ID"})
    keep = [
        "Condition_ID",
        "mu_max_740_mean_per_h",
        "AUC_740_mean",
        "doubling_time_740_mean_h",
    ]
    keep = [c for c in keep if c in rollup.columns]
    joined = agg.merge(rollup[keep], on="Condition_ID", how="left")
    if "mu_max_740_mean_per_h" in joined.columns:
        # delta_mu_max subtracts a specific rate in 1/h from a maximum slope in OD/h, so it
        # has NO UNIT and is not a discrepancy in any quantity (#691). It is retained
        # because saved outputs reference it, and joined by a ratio, which is what actually
        # characterises the ~40x separation between the two estimators.
        joined["delta_mu_max"] = joined["mu_max_inhouse"] - joined["mu_max_740_mean_per_h"]
        joined["ratio_collab_per_h_to_inhouse_od_per_h"] = (
            joined["mu_max_740_mean_per_h"] / joined["mu_max_inhouse"]
        )
    if "AUC_740_mean" in joined.columns:
        joined["delta_AUC"] = joined["AUC_inhouse"] - joined["AUC_740_mean"]
    return joined


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("data_dir", type=Path, help="Round-2 source directory")
    parser.add_argument("--model", choices=["gompertz", "logistic"], default="gompertz")
    parser.add_argument(
        "--wavelength", type=int, default=740, help="740 and 590 are both biomass OD (#263)"
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("outputs/round2_kinetic_fits"),
        help="Output directory for per-well + per-condition TSVs",
    )
    args = parser.parse_args()

    args.output.mkdir(parents=True, exist_ok=True)
    well_assign = pd.read_excel(args.data_dir / "well_assignment.xlsx")

    csvs = sorted(args.data_dir.glob("SN1_PM08_custom_SN1_*_RawReads.csv"))
    if not csvs:
        raise SystemExit(f"No Biolog RawReads CSVs found in {args.data_dir}")
    print(f"Fitting {args.model} model at {args.wavelength} nm on {len(csvs)} plates...")
    per_well_dfs = []
    for plate_num, csv in enumerate(csvs, start=1):
        df = fit_plate(csv, plate_num, well_assign, args.model, args.wavelength)
        per_well_dfs.append(df)
        print(
            f"  plate {plate_num}: {len(df)} wells, "
            f"{int(df['fit_ok'].sum())} fits OK, "
            f"median R²={df['R2'].median():.3f}"
        )
    per_well = pd.concat(per_well_dfs, ignore_index=True)
    per_well.to_csv(
        args.output / f"per_well_{args.model}_{args.wavelength}nm.tsv", sep="\t", index=False
    )
    # Ship the data dictionary beside the table (#691). outputs/ is gitignored, so the
    # tables travel to collaborators and into the deposit without the repository around
    # them; the column that says which mu_max this is has to travel with them.
    (args.output / "MU_MAX_DATA_DICTIONARY.md").write_text(
        data_dictionary_markdown(), encoding="utf-8"
    )

    collab = args.data_dir / "condition_design_outputs_merged.csv"
    if collab.exists() and args.wavelength == 740:
        comparison = compare_to_collaborator(per_well, collab)
        comparison.to_csv(
            args.output / f"per_condition_compare_{args.model}_{args.wavelength}nm.tsv",
            sep="\t",
            index=False,
        )
        ok = comparison.dropna(subset=["mu_max_inhouse", "mu_max_740_mean_per_h"])
        if len(ok) > 1:
            corr_mu = ok["mu_max_inhouse"].corr(ok["mu_max_740_mean_per_h"])
            corr_auc = (
                ok["AUC_inhouse"].corr(ok["AUC_740_mean"]) if "AUC_740_mean" in ok else float("nan")
            )
            print(f"\nComparison vs collaborator (n={len(ok)} conditions):")
            print(f"  Pearson r(μ_max in-house, collaborator) = {corr_mu:.3f}")
            print(f"  Pearson r(AUC in-house, collaborator)   = {corr_auc:.3f}")
            # NOT labelled h⁻¹: this differences OD/h against 1/h, so it has no unit.
            # The ratio is the number that means something.
            ratio = ok["ratio_collab_per_h_to_inhouse_od_per_h"].median()
            print(
                f"  median |Δ| (OD/h minus 1/h — NO UNIT)   = {ok['delta_mu_max'].abs().median():.4f}"
            )
            print(f"  median collaborator/in-house ratio       = {ratio:.1f}x")
            print("  NOTE: these are DIFFERENT quantities (#691); the correlation above is")
            print("        agreement in ORDERING, not in value.")
    else:
        print("\nSkipping comparison (no rollup at 740 nm).")
    print(f"\n✓ Wrote outputs to {args.output}/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
