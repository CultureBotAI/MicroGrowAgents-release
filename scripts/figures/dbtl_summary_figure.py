"""Supplementary Figure S3 — DBTL summary across Rounds 1–3.

Not in the SI (manuscript session, 2026-10-09). "Supplementary Figure S3" above and in the
rendered titles is this script's historical label; #1288 tracks the labels.

Three-panel landscape figure for the MicroGrowAgents Patterns submission.

  Panel A. Round 1 (v10 design, 600 nm OD + uncalibrated arsenazo).
            Factor-range bar chart; no winners shown — Round 1's measurement
            modality is incompatible with Round 2 by design (see Spearman ρ ≈ 0
            in the manuscript).
  Panel B. Round 2 (same v10 design). MC Pareto biomass × Nd_µM scatter — the
            biomass axis is the same-well 600 nm OD600 by default, or the Biolog
            Abs740 (740 nm) with `--mc-source published` (#306) — with the three
            labelled winners (MPOB_058 stable; MPOB_008, MPOB_019 borderline).
            Sobol total-order indices as an inset bar chart.
  Panel C. Round 3 as the v16 computational recommendation, which was never plated
            (#1302) and is out of the manuscript (#1282); the ART-guided round 3 that
            did run is not shown.
            Top: factor-range delta v10 → v16. Bottom: anchor-allocation table.

All input data already in the source repo — pure rendering, no new computation.
Honest framing per the broader Patterns-revision reframe: panel-to-panel
annotations attribute decisions to specific MGA components but the load-bearing
work (MaxPro, MC Pareto, Sobol) is deterministic core; agents are at the edges.

Outputs:
    outputs/round3_summary_figure/figure_s3_dbtl_summary.{png,pdf}
"""

from __future__ import annotations

from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

mpl.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9,
    "axes.titlesize": 10,
    "axes.labelsize": 9,
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
    "legend.fontsize": 8,
})

REPO = Path(__file__).resolve().parents[2]
# Panel B is a RESULTS panel. It used to read outputs/round2_mc_pareto/, which is the
# RETRACTED frontier — it paired 24 h Biolog biomass with 6 h arsenazo Nd, two
# different physical plates on two different time bases. Default is now the
# same-well recomputation. `--mc-source published` reproduces the old figure for
# comparison; it is not a valid current result.
MC_SOURCES = {
    "samewell": REPO / "outputs/round2_mc_pareto_samewell/mc_pareto_membership.tsv",
    "published": REPO / "outputs/round2_mc_pareto/mc_pareto_membership.tsv",
}
MC = MC_SOURCES["samewell"]
MC_SOURCE = "samewell"
SOBOL = REPO / ("outputs/plate_designs_v10_maxprooptblock_long__round2_results"
                "_experimental_analysis_absolute/optimization/sensitivity_sobol_absolute.csv")
OUT = REPO / "outputs/round3_summary_figure"

# ---------------------------------------------------------------------------
# Factor inventories. Authoritative source: factors_v10.json (Round 1+2) and
# factors_v16.json (Round 3 computational). Hardcoded here so the figure is
# auditable from this single file.
# ---------------------------------------------------------------------------
FACTORS_V10 = {  # Round 1 + Round 2
    "Total_Phosphate (mM)":   (0.5,    50.0),
    "(NH₄)₂SO₄ (mM)":         (1.0,    100.0),
    "CoCl₂ (µM)":             (0.2,    100.0),   # 0.0002–0.1 mM
    "Succinate (mM)":         (0.4,    150.0),
    "Methanol (mM)":          (15.0,   150.0),
    "PQQ (µM)":               (0.05,   5.0),     # 5e-5 – 5e-3 mM
}

FACTORS_V16 = {  # Round 3 computational recommendation
    "Total_Phosphate (mM)":   (0.5,    75.0),    # ceiling 50→75
    "(NH₄)₂SO₄ (mM)":         (1.0,    100.0),
    "CoCl₂ (µM)":             ("fixed", 75.0),    # dropped from variable; pinned at 75 µM (Sobol-lowest)
    "Succinate (mM)":         (0.4,    150.0),
    "Methanol (mM)":          (15.0,   360.0),   # ceiling 150→360
    "PQQ (µM)":               (0.08,   5.0),
    "Nd³⁺ (µM)":              (0.0,    30.0),    # NEW variable factor
}


def load_mc_data() -> pd.DataFrame:
    df = pd.read_csv(MC, sep="\t")
    return df


def load_sobol(path: Path = SOBOL) -> dict[str, float]:
    """Read a fixed sensitivity table, retaining the historical default path."""
    df = pd.read_csv(path)
    df = df[df["measurement"] == "OD600"]
    # ingredient column has names like "Total_Phosphate_mM_first" — strip suffix.
    out = {}
    for _, row in df.iterrows():
        name = str(row["ingredient"]).replace("_first", "")
        # Map to display name
        disp = {
            "Total_Phosphate_mM": "Phosphate",
            "(NH4)2SO4_mM": "(NH₄)₂SO₄",
            "CoCl2": "CoCl₂",
            "Succinate_mM": "Succinate",
            "Methanol_mM": "Methanol",
            "PQQ": "PQQ",
        }.get(name, name)
        out[disp] = float(row["ST"])
    return out


# ---------------------------------------------------------------------------
# Drawing helpers
# ---------------------------------------------------------------------------

def panel_a_round1(ax: plt.Axes) -> None:
    """v10 factor ranges as a horizontal log bar chart (Round 1 + Round 2 design)."""
    factors = list(FACTORS_V10.items())
    n = len(factors)
    ypos = np.arange(n)[::-1]

    for y, (label, (lo, hi)) in zip(ypos, factors):
        ax.barh(y, hi - lo, left=lo, height=0.55,
                color="#cccccc", edgecolor="#444444", linewidth=0.6)
        # min/max ticks
        ax.text(lo, y, f" {lo:g}", ha="left", va="center", fontsize=7, color="#555")
        ax.text(hi, y, f"{hi:g} ", ha="right", va="center", fontsize=7, color="#555")

    ax.set_yticks(ypos)
    ax.set_yticklabels([k for k, _ in factors])
    ax.set_xscale("log")
    ax.set_xlim(0.04, 250)
    ax.set_xlabel("Concentration (log; mixed units per row)")
    ax.set_title("A — Round 1: v10 MaxPro design\n"
                 "69 conditions × 4 reps × 3 plates", loc="left", fontsize=10)
    ax.grid(True, axis="x", which="major", alpha=0.3)
    ax.spines[["top", "right"]].set_visible(False)
    ax.text(0.0, -0.16,
            "Measurements: 600 nm single-channel OD; uncalibrated arsenazo III.\n"
            "No winners shown — Round-1 modality is incompatible with Round 2.",
            transform=ax.transAxes, ha="left", fontsize=7.5, style="italic",
            color="#555")


def panel_b_round2(ax: plt.Axes, df_mc: pd.DataFrame, sobol: dict[str, float]) -> None:
    """Round 2: MC Pareto scatter + Sobol inset."""
    # Resolve the biomass mean column by what the source actually carries (#309): the
    # same-well frontier stores OD600_mean (600 nm), the published/cross-plate frontier
    # now stores Abs740_mean (740 nm) after the #306 relabel.
    bio_mean = "Abs740_mean" if "Abs740_mean" in df_mc.columns else "OD600_mean"
    d = df_mc.dropna(subset=[bio_mean, "Nd_uM_mean"]).copy()
    sc = ax.scatter(d[bio_mean], d["Nd_uM_mean"],
                    c=d["pareto_frequency"], cmap="viridis",
                    s=24, edgecolors="white", linewidths=0.4, vmin=0, vmax=1)
    cbar = plt.colorbar(sc, ax=ax, fraction=0.04, pad=0.02)
    cbar.set_label("MC Pareto freq.")

    # Labels for the three winners — placed along the right and bottom edges of
    # the scatter, well clear of the Sobol inset (which occupies the upper-right
    # quadrant at axes [0.62, 0.62, 0.30, 0.32]).
    # The labelled set is derived from the data, NOT hardcoded. It used to be a
    # literal MPOB_058/_008/_019 list, so switching the panel to the corrected
    # same-well frontier would have kept annotating the retracted winner set while
    # plotting corrected points — the worst of both.
    slots = [
        # (xtext_abs, ytext_abs, ha, va)
        (0.195, 2.85, "left", "center"),
        (0.195, 1.65, "left", "center"),
        (0.170, 0.85, "left", "top"),
    ]
    top = d.nlargest(len(slots), "pareto_frequency")
    for (xt, yt, ha, va), (_, row_s) in zip(slots, top.iterrows()):
        cid = row_s["Condition_ID"]
        row = d[d["Condition_ID"] == cid]
        x, y = row.iloc[0][bio_mean], row.iloc[0]["Nd_uM_mean"]
        freq = row.iloc[0]["pareto_frequency"]
        label = f"{cid}\n(MC {freq:.3f})"
        ax.annotate(label, xy=(x, y), xytext=(xt, yt),
                    arrowprops=dict(arrowstyle="-", color="#444", lw=0.6),
                    fontsize=7.5, ha=ha, va=va, weight="bold",
                    bbox=dict(boxstyle="round,pad=0.18", facecolor="white",
                              edgecolor="#888", linewidth=0.5))

    # Extend right slightly so labels fit comfortably
    ax.set_xlim(right=0.295)
    ax.set_ylim(bottom=0.5)

    ax.set_xlabel(f"{bio_mean.replace('_mean', '')} mean (t2)")
    ax.set_ylabel("Nd_µM (residual)", labelpad=4)  # short + padded
    subtitle = (
        "arsenazo plate 600 nm + Nd, same culture split two ways (t2)" if MC_SOURCE == "samewell"
        else "Biolog Odin 740 nm @24 h × arsenazo Nd @6 h — RETRACTED pairing"
    )
    ax.set_title(f"B — Round 2: same v10 condition IDs, new factor levels\n{subtitle}",
                 loc="left", fontsize=10)
    ax.grid(True, alpha=0.25)
    ax.spines[["top", "right"]].set_visible(False)

    # Sobol inset — top-right corner where the scatter is sparse
    inset = ax.inset_axes([0.62, 0.62, 0.30, 0.32])
    names = ["Phosphate", "(NH₄)₂SO₄", "Succinate", "Methanol", "CoCl₂", "PQQ"]
    sts = [sobol.get(n, 0.0) for n in names]
    order = np.argsort(sts)[::-1]
    inset.barh(np.arange(len(names))[::-1],
               [sts[i] for i in order],
               color=["#3b528b" if names[i] != "CoCl₂" else "#fde725" for i in order],
               edgecolor="black", linewidth=0.4)
    inset.set_yticks(np.arange(len(names))[::-1])
    inset.set_yticklabels([names[i] for i in order], fontsize=6.5)
    inset.set_xlabel("Sobol Sₜ", fontsize=6.5)
    inset.set_xlim(0, 0.72)
    inset.tick_params(axis="x", labelsize=6.5)
    inset.set_title("Factor sensitivity (biomass)", fontsize=7.5)
    inset.grid(True, axis="x", alpha=0.3)
    inset.spines[["top", "right"]].set_visible(False)

    caption = (
        "Growth and Nd come from one culture sampled at the same timepoints and\n"
        "split into two preparations (660 nm is dye-processed, 600 nm is not), so\n"
        "the pairing is contemporaneous rather than two reads of one well.\n"
        "Membership frequency is endpoint-dependent: on the\n"
        "increment definition nothing reaches the 0.8 stability threshold, so treat\n"
        "the ordering — not a sole winner — as the result. Condition and plate are\n"
        "also confounded (each condition on one plate)."
        if MC_SOURCE == "samewell" else
        "RETRACTED: Spearman ρ ≈ 0 vs Round 1 reflects the 600→740 nm + arsenazo\n"
        "calibration switch, not biological drift. MPOB_058 is composite-stable but\n"
        "chemistry-confounded (abiotic drift ≈4× others)."
    )
    ax.text(0.0, -0.16, caption,
            transform=ax.transAxes, ha="left", fontsize=7.5, style="italic", color="#555")


def panel_c_round3(ax_top: plt.Axes, ax_bot: plt.Axes) -> None:
    """Round 3 computational v16 design.

    Top sub-axis: factor-range delta v10 → v16 (horizontal bars).
    Bottom sub-axis: anchor-allocation strip (text table).
    """
    # Union of factor names (display order favoring importance)
    order = [
        "Total_Phosphate (mM)",
        "(NH₄)₂SO₄ (mM)",
        "Succinate (mM)",
        "Methanol (mM)",
        "CoCl₂ (µM)",
        "PQQ (µM)",
        "Nd³⁺ (µM)",
    ]
    n = len(order)
    ypos = np.arange(n)[::-1]

    for y, name in zip(ypos, order):
        v10 = FACTORS_V10.get(name)
        v16 = FACTORS_V16.get(name)
        if v10 is not None:
            lo, hi = v10
            ax_top.barh(y + 0.18, hi - lo, left=lo, height=0.3,
                        color="#cccccc", edgecolor="#666666", linewidth=0.4,
                        label="v10 (R1+R2)" if y == ypos[0] else None)
        if v16 is not None:
            lo_v16, hi_v16 = v16
            if lo_v16 == "fixed":  # CoCl₂ in v16 → pinned
                ax_top.scatter([hi_v16], [y - 0.18], marker="D", s=40,
                               color="#fde725", edgecolor="black", linewidth=0.5,
                               zorder=3,
                               label="v16 FIXED (was variable)" if y != ypos[0] else None)
                ax_top.text(hi_v16 * 1.4, y - 0.18, "  fixed = 75 µM",
                            ha="left", va="center", fontsize=7, color="#aa7700")
            else:
                color = "#21918c"
                if name == "Nd³⁺ (µM)":
                    color = "#440154"  # purple for NEW
                elif name == "Methanol (mM)" or name == "Total_Phosphate (mM)":
                    color = "#21918c"  # expanded
                ax_top.barh(y - 0.18, hi_v16 - lo_v16, left=lo_v16, height=0.3,
                            color=color, edgecolor="black", linewidth=0.4,
                            label="v16 (R3 comp.)" if y == ypos[0] else None)

    # Range-change annotations
    annot = {
        "Total_Phosphate (mM)": "ceiling 50→75",
        "Methanol (mM)":        "ceiling 150→360",
        "CoCl₂ (µM)":           "→ FIXED (low Sₜ)",
        "Nd³⁺ (µM)":            "NEW (XoxF probe)",
        "PQQ (µM)":             "lower 0.05→0.08",
    }
    for y, name in zip(ypos, order):
        msg = annot.get(name)
        if msg:
            ax_top.text(900, y, "  " + msg, ha="left", va="center",
                        fontsize=7, color="#222", style="italic")

    ax_top.set_yticks(ypos)
    ax_top.set_yticklabels(order)
    ax_top.set_xscale("log")
    ax_top.set_xlim(0.04, 12000)
    ax_top.set_xlabel("Concentration (log; mixed units per row)")
    ax_top.set_title("C — Round 3 (computational only; NOT run in this manuscript)\n"
                     "v16 design factor changes", loc="left", fontsize=10)
    ax_top.grid(True, axis="x", which="major", alpha=0.3)
    ax_top.spines[["top", "right"]].set_visible(False)
    ax_top.legend(loc="upper right", framealpha=0.92, fontsize=6.5,
                  handlelength=1.4, handletextpad=0.4)

    # Bottom anchor-allocation strip — text table.
    #
    # These numbers are a PROPOSAL that is currently ON HOLD, and the "Source"
    # column cites a RETRACTED result: the 0.922 / 0.514 frequencies come from the
    # superseded frontier that paired 24 h Biolog biomass with 6 h arsenazo Nd. On
    # the same-well axis MPOB_058 falls to 0.278. They are kept verbatim, and
    # labelled, because this panel documents what was planned at the time; the
    # figure would misinform if it silently showed corrected numbers as though that
    # had been the plan. Do not update these cells to the corrected values — retire
    # the panel or regenerate it from the reallocation once one exists.
    ax_bot.axis("off")
    cell_text = [
        ["Condition",        "Reps",    "Basis †",                  "Gate"],
        ["MPOB_058",         "4",       "MC-stable 0.922 †",        "ICP-MS pairing"],
        ["MPOB_008",         "3",       "Cleanest biology",         "Replication"],
        ["MPOB_019",         "2",       "MC-borderline 0.514 †",    "Confirm ranking"],
        ["MPOB_041/045/068", "1–2 ea.", "Odin kinetic winners",     "Carried forward"],
    ]
    row_h = 1.0 / len(cell_text)
    # Column anchors as a fraction of axes width
    col_x = [0.00, 0.30, 0.45, 0.78]
    for ri, row in enumerate(cell_text):
        y = 1.0 - (ri + 0.5) * row_h
        for ci, (text, x) in enumerate(zip(row, col_x)):
            weight = "bold" if ri == 0 else "normal"
            color = "black" if ri == 0 else "#222"
            ax_bot.text(x, y, text, transform=ax_bot.transAxes,
                        fontsize=7, weight=weight, color=color, va="center")
    ax_bot.axhline(y=1.0 - row_h, color="black", lw=0.8, xmin=0.0, xmax=1.0)
    ax_bot.set_title(
        "v16 anchor-set allocation — PROPOSED, ON HOLD\n"
        "† basis retracted: 0.922 / 0.514 are from the superseded 24 h-Biolog × 6 h-Nd "
        "frontier; MPOB_058 → 0.278 same-well.\n"
        "The deployed v16 protocol contains no anchor rows (70 IDs × 4 uniform reps).",
        loc="left", fontsize=7, pad=2)


def add_round_arrows(fig: plt.Figure, axes_left: plt.Axes,
                     axes_mid: plt.Axes, axes_right_top: plt.Axes) -> None:
    """Annotate the panel-to-panel transitions. Positions are in figure fractions
    and were tuned for the canonical 15.5×7.2 inch landscape layout."""
    # A → B label + arrow
    fig.text(0.345, 0.40,
             ("Modality switch:\n600 nm same-well OD\n+ calibrated Nd"
              if MC_SOURCE == "samewell" else
              "Modality switch:\nBiolog Odin 740 nm\n+ calibrated Nd"),
             ha="center", va="center", fontsize=7.5, style="italic",
             color="#444",
             bbox=dict(boxstyle="round,pad=0.3", facecolor="#f4f4f4",
                       edgecolor="#bbb", linewidth=0.6))
    axes_left.annotate("", xy=(0.371, 0.32), xytext=(0.319, 0.32),
                       xycoords="figure fraction",
                       arrowprops=dict(arrowstyle="->", lw=1.4, color="#444"))
    # B → C label + arrow
    fig.text(0.665, 0.40,
             "Sobol-guided:\nCo fixed (lowest Sₜ),\nNd added (XoxF probe),\n"
             "PQQ + methanol expanded",
             ha="center", va="center", fontsize=7.5, style="italic",
             color="#444",
             bbox=dict(boxstyle="round,pad=0.3", facecolor="#f4f4f4",
                       edgecolor="#bbb", linewidth=0.6))
    axes_mid.annotate("", xy=(0.691, 0.32), xytext=(0.639, 0.32),
                      xycoords="figure fraction",
                      arrowprops=dict(arrowstyle="->", lw=1.4, color="#444"))


def main() -> None:
    import argparse

    global MC, OUT, MC_SOURCE
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    ap.add_argument(
        "--mc-source", choices=sorted(MC_SOURCES), default="samewell",
        help="Which round-2 MC frontier panel B shows. 'published' is the RETRACTED "
             "24 h-Biolog x 6 h-Nd pairing, kept only to reproduce the old figure.",
    )
    ap.add_argument("--output-dir", type=Path, default=None,
                    help="Override the output directory (does not clobber the default).")
    ap.add_argument("--sobol-file", type=Path, default=SOBOL,
                    help="Read an existing Sobol table; defaults to the original analysis output.")
    args = ap.parse_args()
    MC = MC_SOURCES[args.mc_source]
    MC_SOURCE = args.mc_source
    if args.output_dir is not None:
        OUT = args.output_dir
    OUT.mkdir(parents=True, exist_ok=True)
    print(f"panel B source: {args.mc_source} -> {MC}")

    df_mc = load_mc_data()
    sobol = load_sobol(args.sobol_file)

    fig = plt.figure(figsize=(16.0, 7.6))
    gs = fig.add_gridspec(2, 3, height_ratios=[3, 1.1],
                          left=0.055, right=0.985, top=0.86, bottom=0.10,
                          wspace=0.38, hspace=0.70)
    ax_a = fig.add_subplot(gs[:, 0])           # Panel A spans both rows
    ax_b = fig.add_subplot(gs[:, 1])           # Panel B spans both rows
    ax_c_top = fig.add_subplot(gs[0, 2])
    ax_c_bot = fig.add_subplot(gs[1, 2])

    panel_a_round1(ax_a)
    panel_b_round2(ax_b, df_mc, sobol)
    panel_c_round3(ax_c_top, ax_c_bot)
    add_round_arrows(fig, ax_a, ax_b, ax_c_top)

    fig.suptitle("Supplementary Figure S3 — DBTL summary: "
                 "Round 1 → Round 2 → Round 3 (computational recommendation)",
                 fontsize=12, weight="bold", y=0.965, x=0.055, ha="left")
    fig.text(
        0.055, 0.915,
        "Panel B: growth and Nd from the same source culture and timepoints, split into two preparations (the 660 nm read is dye-processed, the 600 nm one is not) - NOT two reads of one physical well (arsenazo "
        "600 nm, t2). Membership frequencies are endpoint-dependent — exploratory."
        if args.mc_source == "samewell" else
        "Panel B: RETRACTED frontier (24 h Biolog 740 nm x 6 h arsenazo Nd, different "
        "plates and time bases). Shown for comparison only.",
        fontsize=7.5, style="italic", ha="left",
        color="#444444" if args.mc_source == "samewell" else "#a11",
    )

    for ext in ("png", "pdf"):
        out = OUT / f"figure_s3_dbtl_summary.{ext}"
        fig.savefig(out, dpi=180 if ext == "png" else None, bbox_inches="tight")
        print(f"wrote {out}")
    plt.close(fig)


if __name__ == "__main__":
    main()
