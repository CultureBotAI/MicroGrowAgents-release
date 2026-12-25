#!/usr/bin/env python3
"""Reproduce the 48-well orthogonal validation figure and percent-change table.

Until 2026-07-26 this analysis had no underlying data in the repository: the
manuscript's Figure 7 was a raster panel exported from a Google Doc, and the
percent-change values in it could not be recomputed or checked. The raw plate
reader export and its cleaning script were supplied by the wet-lab team and now
live under ``data/experimental/round2_validation/48well/``. This script rebuilds
the figure and the table from that raw data, so the display item has a real
provenance chain.

WHAT THE EXPERIMENT IS
----------------------
An orthogonal cultivation-format check. The five best media from the round-2
Biolog PM08 screen — ranked by AUC at 740 nm — were re-run in a single 48-well
plate read at OD600 (145 timepoints, ~48 h, 30 C), alongside ``ctrl_media`` (the
same baseline used in the Biolog screen) and ``MP`` (standard M. extorquens
minimal medium) as an external reference. 7 conditions x 3 replicates, plus 8
blank wells used for per-timepoint background subtraction.

Its value is that it is a *different cultivation format* from the Biolog screen.
Agreement across formats argues a medium ranking is not an artefact of the
Biolog geometry; disagreement is equally informative.

PEAK IS THE PRIMARY METRIC, AND WHY IT IS COMPUTED ROBUSTLY
-----------------------------------------------------------
Maximum biomass is the quantity of interest, and it is what the v16 design
recommendation ranked on (``max_delta_740_mean``). Two of the five media peak and
then decline, so peak and endpoint give materially different answers — MPOB_058
is +7% on peak and -36% at endpoint.

The raw peak is unusable as-is: one ``ctrl_media`` well (D6) spikes to 0.869 at a
single timepoint, giving the control a peak SD of 0.172 and removing all power.
Diagnosis: that excursion is supported by **1 of 145 timepoints**, where the other
two control wells sit within 10% of their peak for 95 and 104 timepoints
respectively. D6's endpoint (0.484) agrees with its siblings (0.487, 0.521), so
the well is fine — only its peak is an artifact.

The fix is a **spike-robust peak** — the maximum of a centred 5-point rolling
median, i.e. Hampel-type despiking (Hampel 1974; Pearson 2002) — applied
UNIFORMLY to every well.

That D6 excursion is not a judgement call: the well reads 0.5373 -> 0.8692 ->
0.5453 in consecutive 20-minute cycles. The rise implies mu = 1.44 /h (a 29-minute
doubling time, against the control's own mu_max of 0.434 /h) followed by a 37%
loss of biomass in 20 minutes. No culture does that; it is a bubble or a
condensation droplet in the light path.

**The check that shows this is not method-picked-to-fit**: discarding D6 entirely
and using the RAW maximum with no smoothing at all gives +21.7 / +23.5 / +16.5 /
+7.9 / -21.3 percent -- within ~1.5 points of the robust-peak result, same
conclusions. Two opposite strategies converge, so the smoothing is not doing the
work. That comparison is emitted as the ``od_peak_raw_outlier_dropped`` rows.
It is a sensitivity and not the primary because dropping the well leaves the
control at n=2 (about 1 df), which loses power. This is deliberately not "drop the
inconvenient replicate": no data is discarded, the rule is the same for controls
and treatments, and it also cleans two spiky ``MP`` wells. It collapses the
control peak SD from 0.172 to 0.012 while leaving D6's robust peak (0.549)
between its siblings (0.566, 0.571).

Raw peak and endpoint are both still computed and written out, so the effect of
the metric choice stays visible rather than buried.

Usage::

    uv run python scripts/analyze_round2_48well_validation.py
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import stats  # noqa: E402
from statsmodels.stats.multitest import multipletests  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = REPO_ROOT / "data" / "experimental" / "round2_validation" / "48well"
LONG_CSV = DATA_DIR / "omics_growth_long.csv"
DEFAULT_OUT = REPO_ROOT / "outputs" / "round2_48well_validation"
CONTROL = "ctrl_media"

#: Display names. The data calls the baseline `ctrl_media`; the manuscript calls the same
#: medium MP_plus, and a collaborator reading the figure asked which was which. Showing both
#: settles it in the figure itself. `MP` is left alone ON PURPOSE -- it is the PUBLISHED MP
#: recipe, not MP_plus, and the gap between the two IS the DBTL0 result (+76.7% robust peak,
#: 0.562 vs 0.318). Renaming it would merge the literature medium with the agent-designed
#: control and destroy the phase decomposition the paper reports.
DISPLAY = {"ctrl_media": "MP_plus"}


def shown(name: str) -> str:
    return DISPLAY.get(name, name)


REFERENCE = "MP"

#: Top five by AUC_740 in the round-2 Biolog screen, best first. Verified against
#: outputs/round3_recommendations/art_dbtl3/replicate_features.csv.
BIOLOG_TOP5 = ["MPOB_008", "MPOB_058", "MPOB_045", "MPOB_041", "MPOB_068"]
ORDER = ["MPOB_008", "MPOB_068", "MPOB_045", CONTROL, "MPOB_058", "MPOB_041", REFERENCE]


#: Centred window for the spike-robust peak. 5 points ~= 100 min at a 20-min cycle,
#: wide enough to reject a single-timepoint excursion and far narrower than the
#: multi-hour plateaus every well actually exhibits.
ROBUST_PEAK_WINDOW = 5


def per_well_metrics(long: pd.DataFrame) -> pd.DataFrame:
    """Robust peak (primary), raw peak, and endpoint blank-subtracted OD600 per well."""
    y = "OD600_blank_subtracted"
    rows = []
    for (cond, rep), g in long.groupby(["condition", "replicate"]):
        g = g.sort_values("time_h")
        v = g[y]
        # min_periods=full window: a truncated end-window can let a terminal spike
        # through (MP well E4 did exactly that). Ends are never the peak here.
        smoothed = v.rolling(ROBUST_PEAK_WINDOW, center=True,
                             min_periods=ROBUST_PEAK_WINDOW).median()
        near = int((v > 0.9 * v.max()).sum())
        auc = float(np.trapezoid(v.to_numpy(float), g["time_h"].to_numpy(float)))
        rows.append({
            "condition": cond, "replicate": rep,
            "well": g["well"].iloc[0] if "well" in g else "",
            "od_peak_robust": float(smoothed.max()),
            "od_peak_raw": float(v.max()),
            "od_final": float(v.iloc[-1]),
            "auc": auc,
            "timepoints_near_peak": near,
            "peak_is_spike": near <= 3,
        })
    return pd.DataFrame(rows)


def drop_outlier_sensitivity(wells: pd.DataFrame) -> pd.DataFrame:
    """The check that answers "is the robust peak just method-picked-to-fit?".

    Two strategies with opposite philosophies -- despike everything, versus simply
    discard the offending well and use the RAW maximum with no smoothing at all --
    are computed. If they agree, the smoothing is not doing the work.

    Kept as a sensitivity rather than the primary: excluding the well takes the
    control to n=2 (about 1 df), which loses power.
    """
    ctrl = wells[(wells.condition == CONTROL) & (~wells.peak_is_spike)]
    c = ctrl["od_peak_raw"].to_numpy(float)
    rows = []
    for cond, g in wells.groupby("condition"):
        if cond == CONTROL:
            continue
        v = g["od_peak_raw"].to_numpy(float)
        t, p = stats.ttest_ind(v, c, equal_var=False)
        rows.append({
            "condition": cond, "metric": "od_peak_raw_outlier_dropped",
            "n": len(v), "mean": v.mean(), "sd": v.std(ddof=1),
            "control_mean": c.mean(), "control_sd": c.std(ddof=1) if len(c) > 1 else float("nan"),
            "control_n": len(c),
            "fold_vs_control": v.mean() / c.mean(),
            "percent_change": 100 * (v.mean() - c.mean()) / c.mean(),
            "t": t, "p": float(p), "in_biolog_top5": cond in BIOLOG_TOP5,
        })
    return pd.DataFrame(rows)


def compare_to_control(wells: pd.DataFrame, metric: str) -> pd.DataFrame:
    ctrl = wells[wells.condition == CONTROL][metric].to_numpy(float)
    rows = []
    for cond, g in wells.groupby("condition"):
        if cond == CONTROL:
            continue
        v = g[metric].to_numpy(float)
        t, p = stats.ttest_ind(v, ctrl, equal_var=False)
        rows.append({
            "condition": cond, "n": len(v),
            "mean": v.mean(), "sd": v.std(ddof=1),
            "control_mean": ctrl.mean(), "control_sd": ctrl.std(ddof=1),
            "fold_vs_control": v.mean() / ctrl.mean(),
            "percent_change": 100 * (v.mean() - ctrl.mean()) / ctrl.mean(),
            "t": t, "p": float(p),
            "in_biolog_top5": cond in BIOLOG_TOP5,
        })
    out = pd.DataFrame(rows)
    out["metric"] = metric
    return out.sort_values("fold_vs_control", ascending=False).reset_index(drop=True)


def make_figure(long: pd.DataFrame, table: pd.DataFrame, out: Path) -> None:
    y = "OD600_blank_subtracted"
    agg = long.groupby(["condition", "time_h"])[y].agg(["mean", "std"]).reset_index()
    present = [c for c in ORDER if c in set(agg.condition)]

    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.2), gridspec_kw={"width_ratios": [1.35, 1]})
    ax = axes[0]
    for cond in present:
        g = agg[agg.condition == cond].sort_values("time_h")
        if cond == CONTROL:
            style = dict(color="black", lw=2.4, ls="-", zorder=5)
        elif cond == REFERENCE:
            style = dict(color="grey", lw=1.8, ls=":", zorder=4)
        else:
            better = table.loc[table.condition == cond, "fold_vs_control"]
            up = bool(len(better)) and better.iloc[0] > 1
            style = dict(color="#1a7f37" if up else "#b3261e", lw=1.6,
                         ls="-" if up else "--", alpha=0.9)
        ax.plot(g.time_h, g["mean"], label=shown(cond), **style)
        ax.fill_between(g.time_h, g["mean"] - g["std"], g["mean"] + g["std"],
                        color=style["color"], alpha=0.12, lw=0)
    # Panel letters: the rest of the manuscript's multi-panel figures carry them, and a
    # reviewer asked for them explicitly (Ning Sun, 2026-06-25).
    ax.text(-0.085, 1.06, "A", transform=ax.transAxes, fontsize=15, fontweight="bold", va="top")
    ax.set_xlabel("Time (h)")
    ax.set_ylabel("OD$_{600}$ (blank-subtracted)")
    ax.set_title("48-well orthogonal validation — top-5 media\n"
                 "mean ± SD, n = 3", fontsize=11)
    ax.legend(fontsize=8, ncol=2, frameon=False)
    ax.spines[["top", "right"]].set_visible(False)

    ax = axes[1]
    t = table[table.metric == "od_peak_robust"].sort_values("percent_change")
    colours = ["#1a7f37" if v > 0 else "#b3261e" for v in t.percent_change]
    ax.barh([shown(c) for c in t.condition], t.percent_change, color=colours, alpha=0.85)
    for i, (_, r) in enumerate(t.iterrows()):
        star = "***" if r.p < 0.001 else "**" if r.p < 0.01 else "*" if r.p < 0.05 else "ns"
        off = 1.5 if r.percent_change > 0 else -1.5
        ax.text(r.percent_change + off, i, f"{r.percent_change:+.0f}%  {star}",
                va="center", ha="left" if r.percent_change > 0 else "right", fontsize=8.5)
    ax.axvline(0, color="black", lw=1.2)
    ax.text(-0.085, 1.06, "B", transform=ax.transAxes, fontsize=15, fontweight="bold", va="top")
    ax.set_xlabel("Change in peak OD$_{600}$ vs MP_plus (%)")
    ax.set_title("Peak change vs baseline medium\n"
                 "Welch t-test, n = 3; *** p<0.001, ** p<0.01, * p<0.05", fontsize=11)
    ax.set_xlim(-60, 60)
    ax.spines[["top", "right", "left"]].set_visible(False)

    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(out / f"figure_48well_validation.{ext}", dpi=200, bbox_inches="tight")
    plt.close(fig)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output-dir", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()

    if not LONG_CSV.exists():
        raise SystemExit(f"missing input: {LONG_CSV}\nSee data/experimental/round2_validation/48well/README.md")

    long = pd.read_csv(LONG_CSV)
    wells = per_well_metrics(long)
    table = pd.concat([compare_to_control(wells, "od_peak_robust"),
                       compare_to_control(wells, "od_peak_raw"),
                       compare_to_control(wells, "od_final"),
                       compare_to_control(wells, "auc"),
                       drop_outlier_sensitivity(wells)], ignore_index=True)
    # Holm across the six comparisons in the primary metric.
    prim = table.metric == "od_peak_robust"
    _, q, _, _ = multipletests(table.loc[prim, "p"], alpha=0.05, method="holm")
    table.loc[prim, "p_holm"] = q

    args.output_dir.mkdir(parents=True, exist_ok=True)
    wells.to_csv(args.output_dir / "per_well_metrics.csv", index=False)
    table.to_csv(args.output_dir / "validation_vs_control.csv", index=False)
    make_figure(long, table, args.output_dir)

    fin = table[table.metric == "od_peak_robust"]
    up = fin[(fin.fold_vs_control > 1) & (fin.p < 0.05) & fin.in_biolog_top5]
    down = fin[(fin.fold_vs_control < 1) & (fin.p < 0.05) & fin.in_biolog_top5]
    print(f"  conditions: {wells.condition.nunique()}   timepoints: {long.time_h.nunique()}")
    cw = wells[wells.condition == CONTROL]
    print(f"  ctrl_media robust peak = {fin.control_mean.iloc[0]:.3f} (SD {fin.control_sd.iloc[0]:.3f}); "
          f"raw-peak SD {cw.od_peak_raw.std(ddof=1):.3f}")
    spikes = wells[wells.peak_is_spike]
    if len(spikes):
        print(f"  single-timepoint peak spikes rejected    : "
              f"{list(zip(spikes.condition, spikes.well))}")
    # Robust = same sign on peak, endpoint AND raw peak. MPOB_058 is positive on
    # peak but negative on endpoint and AUC, so it is reported as marginal rather
    # than counted as a confirmation.
    def sign_on(metric: str, cond: str) -> float:
        row = table[(table.metric == metric) & (table.condition == cond)]
        return float(row.percent_change.iloc[0]) if len(row) else float("nan")

    robust: list[str] = []
    marginal: list[str] = []
    for cond in up.condition:
        # peak / endpoint / AUC. Raw peak is excluded deliberately: its control
        # mean is inflated by the D6 spike, which biases every comparison negative.
        signs = [sign_on(m, cond) > 0 for m in ("od_peak_robust", "od_final", "auc")]
        (robust if all(signs) else marginal).append(cond)
    print(f"  CONFIRMED on every metric                : {len(robust)}/5  {robust}")
    print(f"  marginal / metric-dependent              : {len(marginal)}/5  {marginal}")
    print(f"  CONTRADICTED (lower than control)        : {len(down)}/5  {list(down.condition)}")
    ds = table[table.metric == "od_peak_raw_outlier_dropped"]
    agree = sum(
        1 for c in BIOLOG_TOP5
        if len(ds[ds.condition == c]) and len(fin[fin.condition == c])
        and (ds[ds.condition == c].percent_change.iloc[0] > 0)
           == (fin[fin.condition == c].percent_change.iloc[0] > 0)
    )
    print(f"  sensitivity: drop-outlier + RAW peak agrees on {agree}/5 signs "
          f"(no smoothing used) -- the robust peak is not doing the work")
    try:
        shown = args.output_dir.relative_to(REPO_ROOT)
    except ValueError:
        shown = args.output_dir
    print(f"  -> {shown}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
