"""Round-2 2D response-surface trio (OD600, Nd depletion, combined) — round-1 style.

2D filled-contour surfaces: x = ingredient, y = ingredient, colour = response.
At the canonical t2 (6 h) endpoint:

  1. OD600 growth          — viridis  (blue -> yellow), higher = better
  2. Nd depletion          — Purples  (white -> purple), higher depletion = better
  3. Combined composite    — RdYlGn   (red -> yellow -> green), higher = better
                             composite = z(OD600) - z(Nd_remaining)   [round-1 formula]
                             Both axes come from the arsenazo plate at 6 h (600 nm
                             biomass, 660 nm Nd). They are NOT two reads of one
                             well: per the collaborator's Q2d answer the 660 nm
                             read follows sample processing and dye addition and
                             the 600 nm read does not, so the correct claim is
                             same source culture, same timepoint, split into two
                             preparations. That is still what makes the pairing
                             valid. Joining the Biolog 740 nm file to arsenazo Nd
                             is the retracted cross-plate pairing and must not be
                             reintroduced.

Plot axes = the two ingredients most correlated with each response; surface is an
RBF interpolation over those two factors, with the measured conditions overlaid
as scatter points coloured by the same scale.

Round-2 specifics: initial Nd dose = 15 µM (round-1 was ~2 µM, confirmed by the bench
2026-08-03; this line previously said 5.5 µM); endpoint = t2
(t1 and t2 both have paired abiotic controls; t2 chosen because t1 is unequilibrated —
corrected 2026-08-03). Nd depletion = 15 - Nd_remaining_t2.

Usage:
    .venv/bin/python scripts/plot_round2_surfaces.py
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path
from scipy.interpolate import RBFInterpolator

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from microgrowagents.analysis.columns import find_column  # noqa: E402

plt.rcParams["svg.fonttype"] = "none"

REPO = Path(__file__).resolve().parent.parent
# the arsenazo plate's OWN 600 nm read, not the Biolog 740 nm file. Corrected 2026-07-29.
#
# This pointed at the Biolog growth output while ND_TSV points at the arsenazo plate — so
# every surface joined 24 h Biolog biomass to 6 h arsenazo Nd, on two plates with two time
# bases. That is the exact cross-plate pairing the project RETRACTED (see
# mod:r2_growth_740's comparability_note and gap:r2_retracted_frontier_still_live_in_artifacts).
#
# Worse, it was masked: after the Abs740 rename this script died with a bare KeyError, and
# the first repair resolved the column correctly and left the retracted JOIN in place —
# converting a crash into a successfully-generated retracted composite. A review caught
# that the repair had made the problem quieter rather than smaller.
OD_TSV = REPO / (
    "outputs/plate_designs_v10_maxprooptblock_long__round2_results_asezuran_samewell_od600"
    "_experimental_analysis_absolute/"
    "v10_maxprooptblock_long__round2_results_asezuran_samewell_od600"
    "_replicate_statistics_absolute.tsv"
)
ND_TSV = REPO / ("outputs/plate_designs_v10_maxprooptblock_long__round2_results_asezuran_"
                 "experimental_analysis_absolute/"
                 "v10_maxprooptblock_long__round2_results_asezuran_replicate_statistics_absolute.tsv")
OUT_DIR = REPO / ("outputs/plate_designs_v10_maxprooptblock_long__round2_results_"
                  "experimental_analysis_absolute/response_surfaces")

ND_DOSE_UM = 15.0
#: Internal handle only — never rendered. Every string the figure shows comes from
#: _panels(), which is therefore the only place a label can be wrong. An earlier version
#: kept an AXIS_LABEL constant here that nothing read, and a test asserted on it: the
#: figure could have said anything and the test would still have passed.
OD_COL = "biomass_t2_absolute_mean"
ND_REMAIN_COL = "Nd_uM_t2_absolute_mean"

ING_COLS = ["Total_Phosphate_mM_first", "(NH4)2SO4_mM_first", "CoCl2_first",
            "Succinate_mM_first", "Methanol_mM_first", "PQQ_first"]
ING_LABELS = {
    "Total_Phosphate_mM_first": "Phosphate (mM)", "(NH4)2SO4_mM_first": "NH₄⁺ (mM)",
    "CoCl2_first": "CoCl₂ (µM)", "Succinate_mM_first": "Succinate (mM)",
    "Methanol_mM_first": "Methanol (mM)", "PQQ_first": "PQQ (nM)",
}


def load_data() -> pd.DataFrame:
    od = pd.read_csv(OD_TSV, sep="\t")
    nd = pd.read_csv(ND_TSV, sep="\t")
    # Resolve by quantity, not by column name: the round-2 outputs were renamed on
    # 2026-07-29 (issue #84) so that the wavelength lives in declared metadata, which
    # broke this script with a bare KeyError until the resolver was wired in here.
    #
    # "biomass_600", NOT "biomass_740". These two frames are joined per Condition_ID, so
    # they must be the same culture at the same time. The Biolog growth file's t2 is 24 h on
    # a different plate from the arsenazo Nd read's 6 h; joining them produced a figure
    # that composited two experiments. OD_TSV therefore points at the arsenazo plate's own
    # 600 nm read — same culture, same timepoint, split preparations (the 660 nm read is
    # dye-processed, the 600 nm one is not). Changing either back reintroduces that.
    od_col = find_column(od, "biomass_600", "t2_absolute_mean")
    nd_col = find_column(nd, "nd_remaining", "t2_absolute_mean")
    df = od[["Condition_ID", *ING_COLS, od_col]].merge(
        nd[["Condition_ID", nd_col]], on="Condition_ID", how="inner")
    df = df.rename(columns={od_col: OD_COL, nd_col: ND_REMAIN_COL})
    df = df.dropna(subset=[OD_COL, ND_REMAIN_COL])
    df["nd_depletion"] = ND_DOSE_UM - df[ND_REMAIN_COL]
    return df


def select_plot_axes(df: pd.DataFrame, response: str) -> tuple[str, str]:
    corrs = {c: abs(df[c].corr(df[response])) for c in ING_COLS}
    top = sorted(corrs, key=corrs.get, reverse=True)[:2]
    return top[0], top[1]


def interpolate_grid(df, x_col, y_col, z, grid_n=80, smoothing=5.0):
    x, y = df[x_col].to_numpy(float), df[y_col].to_numpy(float)
    mx, sx = x.mean(), x.std() or 1.0
    my, sy = y.mean(), y.std() or 1.0
    rbf = RBFInterpolator(np.column_stack([(x - mx) / sx, (y - my) / sy]), z,
                          smoothing=smoothing, kernel="thin_plate_spline")
    gx = np.linspace(x.min(), x.max(), grid_n)
    gy = np.linspace(y.min(), y.max(), grid_n)
    XX, YY = np.meshgrid(gx, gy)
    ZZ = rbf(np.column_stack([(XX.ravel() - mx) / sx, (YY.ravel() - my) / sy])).reshape(XX.shape)
    return XX, YY, ZZ


def _draw(fig, ax, df, response, cmap, clabel, title, subtitle, title_fs=12, axes=None):
    """Draw one 2D filled-contour surface (x, y, colour=response) onto ax.

    axes: optional (x_col, y_col) to force fixed plot axes; otherwise the two
    ingredients most correlated with the response are chosen.
    """
    x_col, y_col = axes if axes else select_plot_axes(df, response)
    z = df[response].to_numpy(float)
    XX, YY, ZZ = interpolate_grid(df, x_col, y_col, z)
    cf = ax.contourf(XX, YY, ZZ, levels=18, cmap=cmap, alpha=0.95)
    ax.scatter(df[x_col], df[y_col], c=z, cmap=cmap, s=42,
               edgecolors="k", linewidths=0.6, zorder=3)
    ax.set_xlabel(ING_LABELS[x_col], fontsize=11)
    ax.set_ylabel(ING_LABELS[y_col], fontsize=11)
    ax.set_title(f"{title}\n{subtitle}", fontsize=title_fs)
    fig.colorbar(cf, ax=ax, shrink=0.9, pad=0.02, label=clabel)
    return x_col, y_col


def _panels():
    return [
        (OD_COL, "viridis", "OD600, 600 nm @ 6 h", "Growth", "Higher = more biomass"),
        ("nd_depletion", "Purples", "Nd depleted (µM, t2)", "Nd depletion",
         "Higher = more Nd uptake (15 µM dose)"),
        ("composite", "RdYlGn",
         "z(OD600 600 nm) − z(Nd remaining 660 nm)", "Combined",
         "Same culture & timepoint, split preparations — higher = growth + Nd uptake"),
    ]


def _save(fig, stem: Path):
    for ext in ("pdf", "png"):
        fig.savefig(stem.with_suffix(f".{ext}"), dpi=150, bbox_inches="tight",
                    metadata=({"Date": None} if ext == "pdf" else None))
    plt.close(fig)


def plot_surface(df, response, cmap, clabel, title, subtitle, stem: Path, axes=None):
    fig, ax = plt.subplots(figsize=(7.5, 6))
    xc, yc = _draw(fig, ax, df, response, cmap, clabel, title, subtitle, axes=axes)
    fig.tight_layout()
    _save(fig, stem)
    print(f"  wrote {stem.name}.(pdf,png)  axes={ING_LABELS[xc]} x {ING_LABELS[yc]}")


def plot_trio(df, stem: Path, axes=None):
    """Three round-2 2D surfaces arranged horizontally (1x3)."""
    fig, ax_arr = plt.subplots(1, 3, figsize=(20, 6))
    note = f" ({ING_LABELS[axes[0]]} × {ING_LABELS[axes[1]]})" if axes else ""
    fig.suptitle(f"Round-2 response surfaces (t2): growth, Nd depletion, combined{note}",
                 fontsize=14, y=1.0)
    for ax, (resp, cmap, clab, title, sub) in zip(ax_arr, _panels()):
        _draw(fig, ax, df, resp, cmap, clab, title, sub, title_fs=11, axes=axes)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    _save(fig, stem)
    print(f"  wrote {stem.name}.(pdf,png)  [horizontal 1x3 composite]")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    df = load_data()
    print(f"Loaded {len(df)} conditions (t2 endpoint, Nd dose {ND_DOSE_UM} µM)")

    od = df[OD_COL].to_numpy(float)
    ndr = df[ND_REMAIN_COL].to_numpy(float)
    df["composite"] = (od - od.mean()) / (od.std() or 1.0) - (ndr - ndr.mean()) / (ndr.std() or 1.0)

    names = {OD_COL: "od600", "nd_depletion": "nd_depletion", "composite": "composite"}

    def generate_set(suffix: str, axes):
        sfx = f"_{suffix}" if suffix else ""
        for resp, cmap, clab, title, sub in _panels():
            plot_surface(df, resp, cmap, clab, f"Round-2 {title} Response Surface", sub,
                         OUT_DIR / f"surface_2d_{names[resp]}_t2{sfx}", axes=axes)
        plot_trio(df, OUT_DIR / f"surface_2d_trio_t2{sfx}", axes=axes)

    # (suffix, axes) — None axes = data-driven (top-2 correlated ingredients per panel)
    sets = [
        ("",          None),
        ("meoh_succ", ("Methanol_mM_first", "Succinate_mM_first")),    # round-1 parity
        ("phos_succ", ("Total_Phosphate_mM_first", "Succinate_mM_first")),  # data-driven top pick
        ("phos_nh4",  ("Total_Phosphate_mM_first", "(NH4)2SO4_mM_first")),  # macronutrient landscape
    ]
    for suffix, axes in sets:
        label = "data-driven axes" if not suffix else suffix
        print(f"\n[{label}]")
        generate_set(suffix, axes)
    print("Done.")


if __name__ == "__main__":
    main()
