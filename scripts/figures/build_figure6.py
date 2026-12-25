"""Build Figure 6 from data: the Δ-performance table and the residual-Nd rebound (#712).

WHY THIS EXISTS
---------------
Figure 6's panel A had NO generator. ``build_figure5_with_mpob019.py`` opens it as an
image, and that image comes from ``split_figure5_further.py``, which says of its own
inputs: "Source images (already extracted from the gdoc)". So the published Δ table was a
crop of a crop of a raster lifted out of the document -- the same provenance class as
Figure 4 (#498), and nothing in this repository drew it.

That mattered, because the numbers had drifted from every data path:

    condition   published   this script (590 nm, own-plate)
    MPOB_008    +30 %       +32 %
    MPOB_058    +39 %       +39 %
    MPOB_045    +16 %        -2 %   <-- sign flip
    MPOB_041    +50 %       +56 %
    MPOB_068    +21 %        +9 %

The published Δ-slope column matched neither wavelength, neither estimator, and reported an
IMPROVEMENT for MPOB_045 where the data shows a small decrease. Its ΔAUC column, by
contrast, reproduced at 590 nm to within a point -- so half the table was traceable and
half was not.

WHICH ESTIMATOR, AND WHY THIS ONE
---------------------------------
The manuscript settles it: "the fitted maximum slope in OD h^-1 rather than a specific
growth rate because that is what the fit yields", against "the control wells on its OWN
plate". So: this repository's per-well Gompertz fit at 590 nm, own-plate ctrl_media, which
reproduces the Results' own figures for MPOB_008 (+71 % AUC, +32 % slope). It is NOT the
collaborator's ``mu_max_*_mean_per_h``, which is a specific rate in 1/h -- see #691. The
header says which, so the two can never be read as one.

USAGE
-----
    python scripts/figures/build_figure6.py
    python scripts/figures/build_figure6.py --out-dir outputs/figure6 --check
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
PER_WELL_590 = REPO / "outputs/round2_kinetic_fits_590/per_well_gompertz_590nm.tsv"
ND_TIMECOURSE = REPO / "outputs/figure5_mpob019_panel/mpob019_nd_timecourse.csv"
DEFAULT_OUT = REPO / "outputs/figure6"

#: The five top-biomass conditions, in the order the manuscript lists them.
TOP5 = ("MPOB_008", "MPOB_058", "MPOB_045", "MPOB_041", "MPOB_068")
CONTROL = "ctrl_media"

#: Elapsed hours for the arsenazo plate's three reads, per the Methods: "3, 6 and 9 h on
#: the arsenazo assay plate". The bare t1/t2/t3 labels are meaningless to a reader and the
#: caption already says "at 6 h and 9 h", so the axis says the same thing the caption does.
#: This paper's own standard (B0) is that every figure carries wavelength AND elapsed time.
#: An unrecognised label falls through unchanged rather than being guessed at.
TIMEPOINT_HOURS = {"t1": "3 h", "t2": "6 h", "t3": "9 h"}

#: Panel B's readout, named on the figure for the same reason.
ND_YLABEL = "Residual Nd (µM)\narsenazo III, 660 nm"

#: Column headers. "Δ μ_max" is the phrasing #683/#684 retired and the published render
#: still carried; the quantity is a maximum slope in OD/h, so the header says so.
AUC_HEADER = "Δ AUC\nabove baseline"
SLOPE_HEADER = "Δ fitted\nmaximum slope\n(OD h⁻¹)"
#: "vs own-plate control" is said once, in the panel subtitle, rather than twice inside
#: column headers too narrow to hold it -- the first draft clipped both (caught by looking
#: at the render).
PANEL_A_SUBTITLE = "Change vs the ctrl_media wells on each condition's OWN plate, 590 nm"


def _acceptable(per_well: pd.DataFrame) -> pd.DataFrame:
    """Wells whose Gompertz fit is usable, matching the Results' R² > 0.99 basis."""
    if "fit_quality_ok" not in per_well.columns:
        return per_well
    flag = per_well["fit_quality_ok"]
    return per_well[flag.astype(str).str.lower().isin(("true", "1"))]


def condition_deltas(per_well: pd.DataFrame, conditions=TOP5) -> pd.DataFrame:
    """Percent change vs the control wells on each condition's OWN plate.

    Own-plate is not a refinement, it is the only identifiable comparison this design
    supports: every condition's four replicates sit on one plate, so condition and plate
    are inseparable and a cross-plate contrast measures both at once.
    """
    ok = _acceptable(per_well)
    control = (
        ok[ok["Condition_ID"] == CONTROL].groupby("Plate")[["AUC_above_baseline", "mu_max"]].mean()
    )

    rows = []
    for cond in conditions:
        sub = ok[ok["Condition_ID"] == cond]
        if sub.empty:
            raise ValueError(f"{cond} has no acceptable fits in {PER_WELL_590.name}")
        plate = sub["Plate"].iloc[0]
        if plate not in control.index:
            raise ValueError(f"{cond} is on plate {plate}, which carries no {CONTROL} wells")
        ref = control.loc[plate]
        rows.append(
            {
                "condition": cond,
                "n_wells": len(sub),
                "auc_pct": 100 * (sub["AUC_above_baseline"].mean() / ref["AUC_above_baseline"] - 1),
                "slope_pct": 100 * (sub["mu_max"].mean() / ref["mu_max"] - 1),
            }
        )
    return pd.DataFrame(rows)


def _fmt(pct: float) -> str:
    """Signed percent with a real minus sign, not a hyphen — this is a figure."""
    return f"{pct:+.0f} %".replace("-", "\u2212")


def build_figure(deltas: pd.DataFrame, nd: pd.DataFrame) -> plt.Figure:
    """Panel A the Δ table, panel B the residual-Nd rebound. Writes nothing."""
    fig, (ax_tab, ax_nd) = plt.subplots(
        1, 2, figsize=(11, 3.4), gridspec_kw={"width_ratios": [1.35, 1.0], "wspace": 0.22}
    )

    # -------- Panel A: the table, drawn from the frame above --------
    ax_tab.axis("off")
    ax_tab.set_title(PANEL_A_SUBTITLE, fontsize=9, pad=14)
    table = ax_tab.table(
        cellText=[
            [r["condition"], _fmt(r["auc_pct"]), _fmt(r["slope_pct"])] for _, r in deltas.iterrows()
        ],
        colLabels=["Condition", AUC_HEADER, SLOPE_HEADER],
        cellLoc="center",
        loc="center",
        colWidths=[0.34, 0.33, 0.33],
    )
    table.auto_set_font_size(False)
    table.set_fontsize(8.5)
    table.scale(1, 1.9)
    for (row, _), cell in table.get_celld().items():
        cell.set_edgecolor("#b0b0b0")
        if row == 0:
            # The header carries up to three lines; at the body row height its first and
            # last lines were clipped. Give it its own, taller box.
            cell.set_height(cell.get_height() * 2.0)
            cell.set_facecolor("#1f4e5f")
            cell.set_text_props(color="white", fontweight="bold")
        elif row % 2 == 0:
            cell.set_facecolor("#f2f6f8")

    # -------- Panel B: residual Nd at t2 and t3 --------
    nd = nd.dropna(subset=["MPOB_019_mean"])
    x = range(len(nd))
    width = 0.38
    ax_nd.bar(
        [i - width / 2 for i in x],
        nd["MPOB_019_mean"],
        width,
        yerr=nd["MPOB_019_std"],
        capsize=3,
        color="#d95f02",
        label="MPOB_019",
    )
    ax_nd.bar(
        [i + width / 2 for i in x],
        nd["ctrl_media_mean"],
        width,
        yerr=nd["ctrl_media_std"],
        capsize=3,
        color="#999999",
        label="ctrl_media",
    )
    ax_nd.set_xticks(list(x))
    ax_nd.set_xticklabels([TIMEPOINT_HOURS.get(tp, tp) for tp in nd["timepoint"]])
    ax_nd.set_ylabel(ND_YLABEL, fontsize=9)
    first, last = (
        TIMEPOINT_HOURS.get(tp, tp) for tp in (nd["timepoint"].iloc[0], nd["timepoint"].iloc[-1])
    )
    # Title follows the axis. Leaving "t2/t3" here while the ticks read hours would just
    # move the meaningless label rather than remove it.
    ax_nd.set_title(
        f"Residual Nd at {first} and {last} — the rebound signals chemistry", fontsize=9, pad=14
    )
    ax_nd.legend(frameon=True, framealpha=0.9, fontsize=8)
    ax_nd.grid(True, axis="y", alpha=0.3)
    ax_nd.spines[["top", "right"]].set_visible(False)
    lo, hi = nd["MPOB_019_mean"].iloc[0], nd["MPOB_019_mean"].iloc[-1]
    ax_nd.annotate(
        f"Nd rises {lo:.2f} → {hi:.2f} µM\n(NdPO₄ redissolves as\nphosphate is consumed)",
        xy=(0.98, 0.96),
        xycoords="axes fraction",
        ha="right",
        va="top",
        fontsize=7.5,
        bbox=dict(boxstyle="round,pad=0.35", fc="#fff8e1", ec="#d0c090"),
    )

    # Panel letters go ABOVE the axes, not through set_title -- a second set_title call
    # does not replace the first, it draws over it, which put "B" through the middle of
    # panel B's own title in the first draft.
    for ax, letter in ((ax_tab, "A"), (ax_nd, "B")):
        ax.annotate(
            letter,
            xy=(-0.02, 1.16),
            xycoords="axes fraction",
            fontsize=13,
            fontweight="bold",
            va="top",
            ha="left",
        )

    # NOT tight_layout: a table lives in an axes it does not size, so matplotlib warns
    # that the result "might be incorrect" and then proves it by cropping the header.
    fig.subplots_adjust(left=0.03, right=0.98, top=0.84, bottom=0.12, wspace=0.22)
    return fig


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_OUT)
    ap.add_argument(
        "--check", action="store_true", help="print the computed deltas and exit without writing"
    )
    args = ap.parse_args(argv)

    for src in (PER_WELL_590, ND_TIMECOURSE):
        if not src.exists():
            print(f"missing input: {src}")
            return 2

    deltas = condition_deltas(pd.read_csv(PER_WELL_590, sep="\t"))
    nd = pd.read_csv(ND_TIMECOURSE)

    print("Δ vs own-plate ctrl_media — 590 nm per-well Gompertz fits")
    for _, r in deltas.iterrows():
        print(
            f"  {r['condition']:10s} n={int(r['n_wells'])}  "
            f"AUC {_fmt(r['auc_pct']):>7s}   max slope {_fmt(r['slope_pct']):>7s}"
        )
    if args.check:
        return 0

    args.out_dir.mkdir(parents=True, exist_ok=True)
    fig = build_figure(deltas, nd)
    png, pdf = args.out_dir / "figure6.png", args.out_dir / "figure6.pdf"
    fig.savefig(png, dpi=300, bbox_inches="tight")
    fig.savefig(pdf, bbox_inches="tight")
    plt.close(fig)
    print(f"\n✓ {png}\n✓ {pdf}  (vector — use this for placement)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
