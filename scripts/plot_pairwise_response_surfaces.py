"""Plot pairwise 2D response surfaces for all ingredient pairs.

For each of the C(6,2)=15 ingredient pairs, three contour-map panels are produced
side-by-side:
  1. OD600 (absolute maximum) — higher is better
  2. Nd_uM (absolute maximum) — lower is better (more Nd depleted from medium)
  3. Composite score = z(OD600) − z(Nd_uM) — higher is better on both objectives

Each panel uses thin-plate-spline RBF interpolation directly in 2D (projecting
each observation onto the two selected ingredient axes).  This avoids the
high-dimensional GP marginalization issues that arise with only 69 data points
in a 6-ingredient space, and shows the actual observed trends honestly.

Scatter overlay: observed conditions colored by observed response value.
"""

from __future__ import annotations

import argparse
import itertools
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
from matplotlib.colors import LinearSegmentedColormap
from pathlib import Path
from scipy.interpolate import RBFInterpolator

# ── paths ─────────────────────────────────────────────────────────────────────
OD600_TSV = Path(
    "outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis_absolute/"
    "v10_maxprooptblock_long__results_replicate_statistics_absolute.tsv"
)
ND_TSV = Path(
    "outputs/plate_designs_v10_maxprooptblock_long__results_asezuran_experimental_analysis_absolute/"
    "v10_maxprooptblock_long__results_asezuran_replicate_statistics_absolute.tsv"
)
OUT_DIR = Path(
    "outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis_absolute/"
    "response_surfaces"
)

# ── ingredient columns ────────────────────────────────────────────────────────
# Note: Order determines x/y axis assignment in pairwise plots (earlier = x-axis)
ING_COLS: list[str] = [
    "Total_Phosphate_mM_first",
    "(NH4)2SO4_mM_first",
    "CoCl2_first",
    "Methanol_mM_first",      # Moved before Succinate for x-axis placement
    "Succinate_mM_first",
    "PQQ_first",
]

ING_LABELS: dict[str, str] = {
    "Total_Phosphate_mM_first": "Phosphate (mM)",
    "(NH4)2SO4_mM_first":       "NH₄⁺ (mM)",
    "CoCl2_first":              "CoCl₂ (µM)",
    "Succinate_mM_first":       "Succinate (mM)",
    "Methanol_mM_first":        "Methanol (mM)",
    "PQQ_first":                "PQQ (nM)",
}

ING_TOKENS: dict[str, str] = {
    "Total_Phosphate_mM_first": "phosphate",
    "(NH4)2SO4_mM_first":       "nh4",
    "CoCl2_first":              "cocl2",
    "Succinate_mM_first":       "succinate",
    "Methanol_mM_first":        "methanol",
    "PQQ_first":                "pqq",
}

PAIRS: list[tuple[str, str]] = list(itertools.combinations(ING_COLS, 2))

GRID_N = 50  # contour grid resolution per axis (increased for finer detail)

# ── Optimized RBF parameters (from LOOCV cross-validation) ────────────────────
# Response-specific parameters optimized via scripts/optimize_rbf_parameters.py

# OD600 parameters (R²=0.151, RMSE=0.177)
OD600_SMOOTHING = 0.01      # Very light smoothing preserves local peaks
OD600_KERNEL = "quintic"     # Outperforms thin-plate-spline for growth data

# Nd_uM parameters - reduced smoothing to preserve local features
ND_SMOOTHING = 0.1           # Light smoothing to show actual trends
ND_KERNEL = "thin_plate_spline"  # Robust kernel for scattered data
# Note: Previous smoothing=2.0 was too high, obscured local patterns

# Custom colormap: blue to light gray for composite surface
BLUE_GRAY_CMAP = LinearSegmentedColormap.from_list(
    "blue_gray",
    ["#1f77b4", "#6baed6", "#c6dbef", "#e0e0e0"],  # dark blue → light blue → light gray
    N=256
)

# Custom colormap for Nd depletion: Dark Purple (high/worse) → Violet → White (low/better)
# High values (top): Dark purple - low Nd consumption (worse growth)
# Middle values: Violet - neutral (similar to control)
# Low values (bottom): White - high Nd consumption (better, lanthanide-dependent)
ND_DEPLETION_CMAP = LinearSegmentedColormap.from_list(
    "nd_depletion",
    [
        "#FFFFFF",  # White (low/better: negative values, high consumption)
        "#A855F7",  # Violet (middle)
        "#6B21A8",  # Dark purple (high/worse: positive values, low consumption)
    ],
    N=256
)


# ── data loading ──────────────────────────────────────────────────────────────

def load_data(timepoint: str = "t2") -> pd.DataFrame:
    """Load and merge OD600 and Nd_uM replicate statistics by Condition_ID.

    Default timepoint = t2 (6 h), canonical after the round-2 abiotic-correction
    analysis. Pass timepoint="t3" for the legacy round-1 endpoint.
    Filters out physically impossible Nd outliers BEFORE merge.
    """
    od_col = f"OD600_{timepoint}_absolute_mean"
    nd_col = f"Nd_uM_{timepoint}_absolute_mean"

    # Load data
    od = pd.read_csv(OD600_TSV, sep="\t")
    nd = pd.read_csv(ND_TSV,    sep="\t")

    # Select columns; fall back to OD600_* on the Nd file if postprocess didn't rename
    if nd_col not in nd.columns and f"OD600_{timepoint}_absolute_mean" in nd.columns:
        nd = nd.rename(columns={f"OD600_{timepoint}_absolute_mean": nd_col})
    od_cols = ["Condition_ID"] + ING_COLS + [od_col]
    nd_cols = ["Condition_ID", nd_col]

    od_subset = od[od_cols]
    nd_subset = nd[nd_cols]

    # Filter out physically impossible Nd outliers BEFORE merge
    # Starting Nd: ~2 µM in round 1, 15 µM in round 2 — round-1 dose is ~2 uM, confirmed by the bench 2026-08-03 (was recorded as 5.5 uM).
    # The +10 µM cutoff below predates that and is a coarse outlier guard only.
    n_before_filter = len(nd_subset)
    outliers = nd_subset[nd_subset[nd_col] > 10.0]

    if len(outliers) > 0:
        print(f"\n⚠️  Filtering {len(outliers)} outlier conditions (Nd > +10 µM) BEFORE merge:")
        for _, row in outliers.iterrows():
            print(f"    {row['Condition_ID']}: Nd = {row[nd_col]:.1f} µM")

    nd_subset = nd_subset[nd_subset[nd_col] <= 10.0]
    n_after_filter = len(nd_subset)

    if n_before_filter != n_after_filter:
        print(f"    Removed: {n_before_filter - n_after_filter} conditions")
        print(f"    Retained for merge: {n_after_filter} conditions\n")

    # Merge filtered datasets
    df = od_subset.merge(nd_subset, on="Condition_ID").dropna()

    # Validation: ensure merge preserved all expected conditions
    n_final = len(df)
    n_expected = len(nd_subset)  # After filtering, we expect all Nd conditions to match OD600

    if n_final != n_expected:
        print(f"⚠️  WARNING: Merge resulted in {n_final} conditions, expected {n_expected}")
        print("    Some Nd conditions may be missing from OD600 dataset\n")
    else:
        print(f"✓ Merge successful: {n_final} conditions retained\n")

    return df


# ── 2D RBF interpolation ──────────────────────────────────────────────────────

def interpolate_2d(
    sx: np.ndarray,
    sy: np.ndarray,
    sz: np.ndarray,
    grid_n: int = GRID_N,
    smoothing: float = OD600_SMOOTHING,
    kernel: str = OD600_KERNEL,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """RBF interpolation onto a regular 2-D grid with configurable kernel.

    Coordinates are unit-normalised before fitting so x and y axes
    contribute equally regardless of their physical scale.

    Parameters
    ----------
    sx, sy : observed ingredient values (1-D arrays of length n)
    sz     : observed response values (1-D array of length n)
    grid_n : number of grid points per axis
    smoothing : RBF smoothing parameter (>0 → smooth, does not interpolate exactly)
    kernel : RBF kernel function (e.g., "quintic", "thin_plate_spline", "multiquadric")

    Returns
    -------
    XX, YY : meshgrid arrays, shape (grid_n, grid_n)
    ZZ     : interpolated response surface, shape (grid_n, grid_n)
    """
    x_min, x_max = float(sx.min()), float(sx.max())
    y_min, y_max = float(sy.min()), float(sy.max())
    x_range = x_max - x_min or 1.0
    y_range = y_max - y_min or 1.0

    # Unit-normalised training coordinates
    pts = np.column_stack([
        (sx - x_min) / x_range,
        (sy - y_min) / y_range,
    ])

    # Prediction grid (unit space → then back-transform for axes)
    xx = np.linspace(x_min, x_max, grid_n)
    yy = np.linspace(y_min, y_max, grid_n)
    XX, YY = np.meshgrid(xx, yy)
    xi = np.column_stack([
        (XX.ravel() - x_min) / x_range,
        (YY.ravel() - y_min) / y_range,
    ])

    rbf = RBFInterpolator(pts, sz, smoothing=smoothing, kernel=kernel)
    ZZ = rbf(xi).reshape(XX.shape)
    return XX, YY, ZZ


# ── single panel ──────────────────────────────────────────────────────────────

def draw_panel(
    ax: plt.Axes,
    XX: np.ndarray,
    YY: np.ndarray,
    ZZ: np.ndarray,
    sx: np.ndarray,
    sy: np.ndarray,
    sz: np.ndarray,
    x_label: str,
    y_label: str,
    title: str,
    cmap: str,
    direction_label: str,
    vmin: float | None = None,
    vmax: float | None = None,
    surface_cmap: str | None = None,
    better_position: str | None = None,
    mark_negative_values: bool = False,
) -> None:
    """Draw one filled-contour response-surface panel with scatter overlay.

    Parameters
    ----------
    surface_cmap : str, optional
        Colormap for the surface (contourf). If None, uses `cmap` for both
        surface and scatter points. If provided, surface uses `surface_cmap`
        while scatter points use `cmap`.
    better_position : str, optional
        Position for "Better" label: "top" or "bottom" (placed on colorbar).
        If None, no "Better" label is added.
    mark_negative_values : bool, optional
        If True, add yellow stars to mark points with negative values (sz < 0).
        Useful for highlighting high Nd consumption (lanthanide-dependent growth).
    """
    # Create explicit normalization to ensure colorbar matches all data
    norm = mcolors.Normalize(vmin=vmin, vmax=vmax)

    # Use separate colormap for surface if provided
    surf_cmap = surface_cmap if surface_cmap is not None else cmap

    ax.contourf(XX, YY, ZZ, levels=16, cmap=surf_cmap, alpha=0.88, norm=norm)
    ax.contour(XX, YY, ZZ, levels=8, colors="white", alpha=0.30, linewidths=0.5)

    # Adaptive edge colors based on actual color luminance
    # Get the colormap and normalize data values
    sz_norm = (sz - norm.vmin) / (norm.vmax - norm.vmin)

    # Get actual RGB colors for each point from the colormap
    cmap_obj = plt.colormaps.get_cmap(cmap)
    colors_rgb = cmap_obj(sz_norm)

    # Calculate perceptual luminance (ITU-R BT.709)
    # L = 0.2126*R + 0.7152*G + 0.0722*B
    luminance = 0.2126 * colors_rgb[:, 0] + 0.7152 * colors_rgb[:, 1] + 0.0722 * colors_rgb[:, 2]

    # Light colors (high luminance) → black border
    # Dark colors (low luminance) → white border
    # Threshold at 0.5 luminance
    edge_colors = np.where(
        luminance > 0.5,
        "black",   # Black border for light-colored points
        "white"    # White border for dark-colored points
    )

    # Plot circles for all points, or only non-negative if marking negative values
    if mark_negative_values:
        non_negative_mask = sz >= 0
        ax.scatter(
            sx[non_negative_mask], sy[non_negative_mask],
            c=sz[non_negative_mask], cmap=cmap,
            edgecolors=edge_colors[non_negative_mask], linewidths=0.8,
            s=60, zorder=5, norm=norm,
        )
    else:
        ax.scatter(
            sx, sy, c=sz, cmap=cmap, edgecolors=edge_colors, linewidths=0.8,
            s=60, zorder=5, norm=norm,
        )

    # Add stars for negative values (high Nd consumption) with colormap color
    if mark_negative_values:
        negative_mask = sz < 0
        if negative_mask.any():
            # Get colormap colors for negative points
            cmap_obj = plt.colormaps.get_cmap(cmap)
            sz_negative = sz[negative_mask]
            sz_norm_negative = (sz_negative - norm.vmin) / (norm.vmax - norm.vmin)
            colors_negative = cmap_obj(sz_norm_negative)

            ax.scatter(
                sx[negative_mask], sy[negative_mask],
                marker="*", s=200, c=colors_negative,
                edgecolors="black", linewidths=0.8, zorder=10, alpha=0.9,
            )

    ax.set_xlabel(x_label, fontsize=10)
    ax.set_ylabel(y_label, fontsize=10)
    ax.set_title(title, fontsize=11, fontweight="bold", pad=6)
    ax.text(
        0.97, 0.03, direction_label, transform=ax.transAxes,
        ha="right", va="bottom", fontsize=8.5, color="white",
        bbox=dict(boxstyle="round,pad=0.25", facecolor="#333333", alpha=0.75),
    )

    # Create colorbar from ScalarMappable to ensure it shows full vmin/vmax range
    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
    sm.set_array([])
    cb = plt.colorbar(sm, ax=ax, fraction=0.046, pad=0.04)
    cb.ax.yaxis.set_major_formatter(
        plt.matplotlib.ticker.FormatStrFormatter("%.2f")
    )

    # Add "Better" label aligned with left edge of colorbar, small space above/below
    if better_position == "top":
        cb.ax.text(
            0.0, 1.04, "Better ↑", transform=cb.ax.transAxes,
            ha="left", va="bottom", fontsize=10, fontweight="bold",
            color="#2E7D32", bbox=dict(boxstyle="round,pad=0.4", facecolor="white",
                                        edgecolor="#2E7D32", linewidth=1.5, alpha=0.95)
        )
    elif better_position == "bottom":
        cb.ax.text(
            0.0, -0.04, "Better ↓", transform=cb.ax.transAxes,
            ha="left", va="top", fontsize=10, fontweight="bold",
            color="#2E7D32", bbox=dict(boxstyle="round,pad=0.4", facecolor="white",
                                        edgecolor="#2E7D32", linewidth=1.5, alpha=0.95)
        )
        # Add star symbol to right of colorbar at midpoint of (min, 0) interval
        if mark_negative_values:
            # Calculate position: midpoint between vmin and 0
            star_value = (vmin + 0) / 2
            # Normalize to [0, 1] range of colorbar
            star_pos_norm = (star_value - vmin) / (vmax - vmin)
            # Get color from colormap at this position
            cmap_obj = plt.colormaps.get_cmap(cmap)
            star_color = cmap_obj(star_pos_norm)

            cb.ax.scatter(
                [1.15], [star_pos_norm], marker="*", s=300, c=[star_color],
                edgecolors="black", linewidths=0.8, zorder=20,
                transform=cb.ax.transAxes, clip_on=False
            )


# ── main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    """Generate all pairwise response-surface figures."""
    parser = argparse.ArgumentParser(
        description="Plot pairwise 2D response surfaces for all ingredient pairs."
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=OUT_DIR,
        metavar="DIR",
        help=(
            "Output directory for generated figures "
            f"(default: {OUT_DIR})"
        ),
    )
    # Use module-level constants as defaults but allow overriding from CLI.
    global OD600_TSV, ND_TSV
    parser.add_argument(
        "--od-tsv", type=Path, default=OD600_TSV,
        help="replicate_statistics_absolute.tsv with OD600 columns",
    )
    parser.add_argument(
        "--nd-tsv", type=Path, default=ND_TSV,
        help="replicate_statistics_absolute.tsv with Nd_uM columns",
    )
    parser.add_argument(
        "--endpoint-timepoint", choices=["t1", "t2", "t3"], default="t2",
        help="Endpoint timepoint to use. Default t2 (canonical after the "
             "round-2 abiotic-correction analysis).",
    )
    args = parser.parse_args()
    out_dir: Path = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    # Override the module-level paths so load_data() picks them up. Cheap hack
    # but avoids a wider refactor of the existing round-1-targeted constants.
    OD600_TSV = args.od_tsv
    ND_TSV = args.nd_tsv
    tp = args.endpoint_timepoint

    df = load_data(timepoint=tp)
    print(f"Loaded {len(df)} conditions at endpoint={tp}.")

    y_od   = df[f"OD600_{tp}_absolute_mean"].values
    y_nd   = df[f"Nd_uM_{tp}_absolute_mean"].values

    # z-score parameters for composite
    mu_od,  sig_od  = float(y_od.mean()),  float(y_od.std())
    mu_nd,  sig_nd  = float(y_nd.mean()),  float(y_nd.std())
    y_comp = (y_od - mu_od) / sig_od - (y_nd - mu_nd) / sig_nd

    for x_col, y_col in PAIRS:
        x_label = ING_LABELS[x_col]
        y_label = ING_LABELS[y_col]
        token   = f"pairwise_{ING_TOKENS[x_col]}_vs_{ING_TOKENS[y_col]}"
        print(f"  {token}")

        sx = df[x_col].values
        sy = df[y_col].values

        # RBF surfaces with optimized parameters
        XX, YY, ZZ_od = interpolate_2d(
            sx, sy, y_od,
            smoothing=OD600_SMOOTHING,
            kernel=OD600_KERNEL
        )
        _, _, ZZ_nd = interpolate_2d(
            sx, sy, y_nd,
            smoothing=ND_SMOOTHING,
            kernel=ND_KERNEL
        )

        # Composite surface: derive from predicted OD600 and Nd_uM surfaces
        # (not from interpolating composite observations directly)
        ZZ_comp = (ZZ_od - mu_od) / sig_od - (ZZ_nd - mu_nd) / sig_nd

        # Composite symmetric colour limits
        comp_abs = max(float(np.abs(ZZ_comp).max()), float(np.abs(y_comp).max()))
        comp_lim = comp_abs * 1.05

        fig, axes = plt.subplots(1, 3, figsize=(15.5, 4.8))
        fig.suptitle(
            f"Response Surfaces — {x_label}  ×  {y_label}"
            "    (2-D RBF interpolation of observed data)",
            fontsize=12, fontweight="bold", y=1.02,
        )

        draw_panel(
            axes[0], XX, YY, ZZ_od, sx, sy, y_od,
            x_label, y_label,
            "OD600 at 30h (growth)",
            "viridis", "↑ higher = better",
            vmin=float(y_od.min()), vmax=float(y_od.max()),
            better_position="top",
        )
        draw_panel(
            axes[1], XX, YY, ZZ_nd, sx, sy, y_nd,
            x_label, y_label,
            "Nd Depletion at 30h (µM, vs baseline media)",
            ND_DEPLETION_CMAP, "↓ lower = more depletion",
            vmin=float(y_nd.min()), vmax=float(y_nd.max()),
            better_position="bottom",
            mark_negative_values=True,
        )
        draw_panel(
            axes[2], XX, YY, ZZ_comp, sx, sy, y_comp,
            x_label, y_label,
            "Composite score\nz(OD600) − z(ΔNd_uM)",
            "RdYlGn", "↑ higher = better on both",
            vmin=-comp_lim, vmax=comp_lim,
            better_position="top",
        )

        # Call tight_layout to establish final layout
        fig.tight_layout()
        for ext in ("pdf", "png"):
            path = out_dir / f"{token}.{ext}"
            fig.savefig(path, bbox_inches="tight", dpi=150)
            print(f"    Saved: {path}")
        plt.close(fig)

    print("Done.")


if __name__ == "__main__":
    main()
