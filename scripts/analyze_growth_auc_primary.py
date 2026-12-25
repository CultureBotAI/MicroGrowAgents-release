"""Reanalyze measured growth using explicit observed-window AUC definitions.

Retrospective calculations only. No fitted growth model or agentic run is invoked.
New outputs must go to an empty directory; historical results are preserved.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
import pandas as pd
from scipy import stats
from scipy.integrate import trapezoid
from statsmodels.stats.multitest import multipletests

if TYPE_CHECKING:
    from matplotlib.figure import Figure

CONTROL = "ctrl_media"
CANDIDATES = ["MPOB_008", "MPOB_068", "MPOB_045", "MPOB_058", "MPOB_041"]
VALIDATION = Path("data/experimental/round2_validation/48well/omics_growth_long.csv")
ROUND1 = Path("data/experimental/plate_designs_v10_maxprooptblock_long__results")


def integrals(time: np.ndarray, values: np.ndarray) -> tuple[float, float]:
    """Signed trapezoids over the observed interval, with and without first OD."""
    if (
        len(time) < 2
        or len(time) != len(values)
        or not np.isfinite(time).all()
        or not np.isfinite(values).all()
        or not (np.diff(time) > 0).all()
    ):
        raise ValueError("Need finite values at at least two strictly increasing times")
    return (float(trapezoid(values, time)), float(trapezoid(values - values[0], time)))


def welch_row(values: np.ndarray, reference: np.ndarray) -> dict[str, float | int]:
    """Two-sided Welch test and pointwise 95% CI for an absolute mean difference."""
    if min(len(values), len(reference)) < 2 or not np.isfinite(np.r_[values, reference]).all():
        raise ValueError("Each comparison needs at least two finite observations per group")
    n, nc = len(values), len(reference)
    mean, cm = float(values.mean()), float(reference.mean())
    sd, csd = float(values.std(ddof=1)), float(reference.std(ddof=1))
    a, b = sd**2 / n, csd**2 / nc
    se = np.sqrt(a + b)
    if se <= 0:
        raise ValueError("Cannot estimate Welch uncertainty with zero variance in both groups")
    df = (a + b) ** 2 / (a**2 / (n - 1) + b**2 / (nc - 1))
    difference = mean - cm
    test = stats.ttest_ind(values, reference, equal_var=False)
    half = stats.t.ppf(0.975, df) * se
    return dict(
        n=n,
        mean=mean,
        sd=sd,
        reference_n=nc,
        reference_mean=cm,
        reference_sd=csd,
        mean_difference=difference,
        percent_change=100 * difference / cm if cm > 0 else np.nan,
        t=float(test.statistic),
        df=float(df),
        p=float(test.pvalue),
        ci_low=float(difference - half),
        ci_high=float(difference + half),
    )


def validation_metrics(long: pd.DataFrame) -> pd.DataFrame:
    """Retain all measured wells and derive explicitly named growth summaries."""
    required = {"condition", "well", "time_h", "OD600_blank_subtracted"}
    if not required.issubset(long.columns):
        raise ValueError(f"Missing required columns: {sorted(required - set(long.columns))}")
    identities = long[["condition", "well"]]
    if identities.isna().to_numpy().any() or any(
        identities[column].astype(str).str.strip().eq("").any() for column in identities
    ):
        raise ValueError("Missing condition or well identity; no observation may be discarded")
    if (long.groupby("well", observed=True).condition.nunique() != 1).any():
        raise ValueError("Each physical well must identify exactly one condition")
    if set(long.condition) != set(CANDIDATES + [CONTROL, "MP"]):
        raise ValueError("Expected all seven conditions in the complete observed plate")
    rows = []
    time_grid = None
    for (condition, well), group in long.groupby(["condition", "well"]):
        group = group.sort_values("time_h")
        t = group.time_h.to_numpy(float)
        v = group.OD600_blank_subtracted.to_numpy(float)
        if len(t) != 145:
            raise ValueError("Expected all 145 recorded timepoints in every well")
        if time_grid is None:
            time_grid = t
        elif not np.array_equal(time_grid, t):
            raise ValueError("All wells must share the same complete observed time grid")
        raw, above = integrals(t, v)
        rows.append(
            dict(
                condition=condition,
                well=well,
                n_timepoints=len(t),
                first_time_h=t[0],
                last_time_h=t[-1],
                first_od=v[0],
                auc_blank_corrected=raw,
                auc_above_first=above,
                peak_robust=float(
                    pd.Series(v).rolling(5, center=True, min_periods=5).median().max()
                ),
                peak_raw=float(v.max()),
                endpoint=float(v[-1]),
            )
        )
    wells = pd.DataFrame(rows)
    if len(wells) != 21 or not (wells.groupby("condition").size() == 3).all():
        raise ValueError("Expected seven conditions with three wells each")
    return wells


def validation_contrasts(wells: pd.DataFrame, metric: str) -> pd.DataFrame:
    """Compare five candidates and the development control as one Holm family."""
    if set(wells.condition) != set(CANDIDATES + [CONTROL, "MP"]):
        raise ValueError("Expected all seven conditions for the six-contrast family")
    rows = []
    for name, reference in [(c, CONTROL) for c in CANDIDATES] + [(CONTROL, "MP")]:
        rows.append(
            dict(
                condition=name,
                reference=reference,
                metric=metric,
                **welch_row(
                    wells.loc[wells.condition == name, metric].to_numpy(float),
                    wells.loc[wells.condition == reference, metric].to_numpy(float),
                ),
            )
        )
    table = pd.DataFrame(rows)
    table["p_holm"] = multipletests(table.p, method="holm")[1]
    return table


def validation_figure(
    long: pd.DataFrame, wells: pd.DataFrame, tests: pd.DataFrame, out: Path
) -> Figure:
    """Show every measured trajectory summary and all replicate AUC observations."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    order = ["MP", CONTROL, *CANDIDATES]
    colors = dict(
        zip(order, ["#777777", "#151515", "#0072B2", "#009E73", "#CC79A7", "#D55E00", "#E69F00"])
    )

    def shown(c: str) -> str:
        return "MP_plus" if c == CONTROL else c

    first = long.sort_values("time_h").groupby("well").OD600_blank_subtracted.first()
    curve = long.assign(delta_od=long.OD600_blank_subtracted - long.well.map(first))
    means = curve.groupby(["condition", "time_h"]).delta_od.agg(["mean", "std"]).reset_index()
    fig, axes = plt.subplots(2, 1, figsize=(7.2, 7.6), gridspec_kw={"height_ratios": [1.1, 1]})
    for name in order:
        d = means[means.condition == name]
        axes[0].plot(d.time_h, d["mean"], color=colors[name], label=shown(name), lw=1.7)
        axes[0].fill_between(
            d.time_h, d["mean"] - d["std"], d["mean"] + d["std"], color=colors[name], alpha=0.1
        )
    axes[0].set(
        xlabel="Time since assay start (h)",
        ylabel="ΔOD$_{600}$ (blank-corrected)",
        title="48-well growth curves (mean ± SD, n = 3)",
    )
    axes[0].legend(fontsize=8, ncol=2, frameon=False)
    summaries = wells.groupby("condition").auc_above_first.agg(["mean", "std"])
    lower = min(0.0, wells.auc_above_first.min(), (summaries["mean"] - summaries["std"]).min())
    upper = max(0.0, wells.auc_above_first.max(), (summaries["mean"] + summaries["std"]).max())
    padding = 0.05 * max(upper - lower, 1e-6)
    for i, name in enumerate(order):
        values = wells.loc[wells.condition == name, "auc_above_first"].to_numpy(float)
        axes[1].scatter(np.arange(3) * 0.10 + i - 0.10, values, s=28, color=colors[name], zorder=3)
        axes[1].errorbar(
            i,
            values.mean(),
            yerr=values.std(ddof=1),
            color=colors[name],
            fmt="_",
            capsize=5,
            markersize=15,
        )
        if name != "MP":
            row = tests[tests.condition == name].iloc[0]
            stars = (
                "***"
                if row.p_holm < 0.001
                else "**"
                if row.p_holm < 0.01
                else "*"
                if row.p_holm < 0.05
                else "ns"
            )
            change = (
                f"{row.percent_change:+.1f}%"
                if np.isfinite(row.percent_change)
                else "change undefined"
            )
            label = f"{change}\n{stars}"
            axes[1].text(i, values.max() + padding, label, ha="center", va="bottom", fontsize=8)
    axes[1].set(
        xticks=range(7),
        xticklabels=[shown(c) for c in order],
        ylabel="AUC above first reading (OD·h)",
        ylim=(lower - padding, upper + 4 * padding),
        title=f"Observed interval: {wells.first_time_h.min():.3f}–{wells.last_time_h.max():.3f} h",
    )
    axes[1].tick_params(axis="x", rotation=40)
    for label, ax in zip("AB", axes):
        ax.text(-0.09, 1.05, label, transform=ax.transAxes, fontsize=15, fontweight="bold")
        ax.spines[["top", "right"]].set_visible(False)
    fig.text(
        0.52,
        0.015,
        "MP_plus vs MP; candidates vs MP_plus. Two-sided Welch tests.\n"
        "Holm across six contrasts: * p < 0.05, ** p < 0.01, *** p < 0.001; ns ≥ 0.05.",
        ha="center",
        fontsize=8,
    )
    fig.tight_layout(rect=(0.015, 0.06, 1, 1))
    for ext in ["png", "pdf"]:
        fig.savefig(out / f"48well_auc_primary.{ext}", dpi=220)
    plt.close(fig)
    return fig


def round1_metrics(data_root: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Sparse partial-run summaries; the first reading at 17 h is not inoculation."""
    # Existing loader owns the plate-specific timepoint spelling and well identity.
    from check_round1_growth_nd_pairing import load_growth

    wells = load_growth(data_root / ROUND1)
    if len(wells) != 288 or wells.duplicated(["Plate", "Well"]).any():
        raise ValueError("Round-1 plate/well identities are not 288 unique wells")
    expected_wells = {f"{row}{column}" for row in "ABCDEFGH" for column in range(1, 13)}
    expected_conditions = {CONTROL, *(f"MPOB_{number:03d}" for number in range(1, 70))}
    if set(wells.Condition_ID) != expected_conditions:
        raise ValueError("Expected the recorded Round-1 design identities MPOB_001–MPOB_069")
    for plate, g in wells.groupby("Plate"):
        if set(g.Well) != expected_wells:
            raise ValueError(f"Expected complete physical well identities A1–H12 on plate {plate}")
        if len(g[g.Condition_ID == CONTROL]) != 4:
            raise ValueError(f"Expected four control wells on plate {plate}")
    measured = wells[["OD600_t1", "OD600_t2", "OD600_t3"]].to_numpy(float)
    values = [integrals(np.array([17.0, 30.0, 46.0]), y) for y in measured]
    wells["sparse_auc_observed_17_46"] = [v[0] for v in values]
    wells["sparse_auc_above_17h"] = [v[1] for v in values]
    rows = []
    for metric in ["sparse_auc_observed_17_46", "sparse_auc_above_17h", "OD600_t3"]:
        family = []
        for condition, g in wells[wells.Condition_ID != CONTROL].groupby("Condition_ID"):
            if len(g) != 4 or g.Plate.nunique() != 1:
                raise ValueError("Expected four wells per design on a single plate")
            plate = int(g.Plate.iloc[0])
            ctrl = wells[(wells.Plate == plate) & (wells.Condition_ID == CONTROL)]
            family.append(
                dict(
                    condition=condition,
                    plate=plate,
                    metric=metric,
                    **welch_row(g[metric].to_numpy(float), ctrl[metric].to_numpy(float)),
                )
            )
        table = pd.DataFrame(family)
        if len(table) != 69:
            raise ValueError("Expected all 69 designed conditions")
        table["p_holm"] = multipletests(table.p, method="holm")[1]
        table["q_bh"] = multipletests(table.p, method="fdr_bh")[1]
        rows.append(table)
    return wells, pd.concat(rows, ignore_index=True)


def main() -> None:
    """Write a separate retrospective analysis without overwriting older outputs."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    if args.out_dir.exists() and any(args.out_dir.iterdir()):
        raise SystemExit("Refusing to overwrite an existing output directory")
    long = pd.read_csv(args.data_root / VALIDATION)
    wells = validation_metrics(long)
    tables = [
        validation_contrasts(wells, m)
        for m in ["auc_above_first", "auc_blank_corrected", "peak_robust", "peak_raw", "endpoint"]
    ]
    r1w, r1t = round1_metrics(args.data_root)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    wells.to_csv(args.out_dir / "48well_per_well.csv", index=False)
    pd.concat(tables, ignore_index=True).to_csv(args.out_dir / "48well_contrasts.csv", index=False)
    r1w.to_csv(args.out_dir / "round1_per_well.csv", index=False)
    r1t.to_csv(args.out_dir / "round1_contrasts.csv", index=False)
    validation_figure(long, wells, tables[0], args.out_dir)
    inputs = [VALIDATION, *[ROUND1 / f"plate{i}.tsv" for i in (1, 2, 3)]]
    meta = dict(
        analysis_status="retrospective; outcome-aware metric choice",
        primary_48well="auc_above_first; signed trapezoid of blank-corrected OD minus first reading",
        observed_48well_hours=[float(long.time_h.min()), float(long.time_h.max())],
        n_48well=21,
        n_times_per_well=145,
        smoothing=False,
        clipping=False,
        exclusions=False,
        family_48well="five candidates vs ctrl_media plus ctrl_media vs MP; two-sided Welch; Holm(6), separately per metric",
        confidence_intervals="pointwise 95% Welch intervals for absolute mean differences; not simultaneous",
        round1="three observed readings at 17, 30, 46 h; no 0 h measurement; unblanked inferred OD600; partial-run integral only",
        family_round1="own-plate Welch contrasts across all 69 designs; Holm(69) and BH(69), separately per metric",
        original_accounts="unchanged; no model fits or agentic runs",
        inputs={
            str(p): hashlib.sha256((args.data_root / p).read_bytes()).hexdigest() for p in inputs
        },
        versions=dict(
            numpy=np.__version__, pandas=pd.__version__, scipy=__import__("scipy").__version__
        ),
    )
    (args.out_dir / "RUN_METADATA.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(
        tables[0][
            [
                "condition",
                "reference",
                "mean",
                "sd",
                "percent_change",
                "p",
                "p_holm",
                "ci_low",
                "ci_high",
            ]
        ].to_string(index=False)
    )
    print("Round-1 positive contrasts passing Holm 0.05:")
    print(
        r1t[(r1t.mean_difference > 0) & (r1t.p_holm < 0.05)][
            ["condition", "metric", "mean_difference", "p_holm"]
        ].to_string(index=False)
    )


if __name__ == "__main__":
    main()
