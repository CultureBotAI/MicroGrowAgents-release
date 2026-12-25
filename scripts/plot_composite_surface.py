"""Plot 3D response surface for composite score: z(OD600) - z(Nd_uM).

This creates a joint multi-objective surface showing the composite score
computed as the difference between z-scored growth (OD600) and z-scored
neodymium remaining (Nd_uM). Higher composite scores indicate better
performance on both objectives (higher growth + more Nd uptake).
"""

from __future__ import annotations

import argparse
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path
from scipy.interpolate import RBFInterpolator


# ── Default paths ─────────────────────────────────────────────────────────────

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

ING_COLS: list[str] = [
    "Total_Phosphate_mM_first",
    "(NH4)2SO4_mM_first",
    "CoCl2_first",
    "Succinate_mM_first",
    "Methanol_mM_first",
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


# ── Helper functions ──────────────────────────────────────────────────────────

def select_plot_axes(df: pd.DataFrame, response_col: str) -> tuple[str, str]:
    """Select 2 ingredients with highest absolute correlation to response."""
    corrs = {}
    for col in ING_COLS:
        r = df[col].corr(df[response_col])
        if pd.isna(r):
            r = 0.0
        corrs[col] = abs(r)

    sorted_cols = sorted(corrs.items(), key=lambda x: x[1], reverse=True)
    return sorted_cols[0][0], sorted_cols[1][0]


def load_data() -> pd.DataFrame:
    """Load and merge OD600 and Nd_uM data.

    Filters out physically impossible Nd outliers BEFORE merge to ensure
    consistent condition sets.
    """
    # Load data
    od = pd.read_csv(OD600_TSV, sep="\t")
    nd = pd.read_csv(ND_TSV, sep="\t")

    # Select columns
    od_cols = ["Condition_ID"] + ING_COLS + ["max_OD600_absolute"]
    nd_cols = ["Condition_ID", "max_Nd_uM_absolute"]

    od_subset = od[od_cols]
    nd_subset = nd[nd_cols]

    # Filter out physically impossible Nd outliers BEFORE merge
    # Starting Nd: ~2 µM in round 1, 15 µM in round 2 — round-1 dose is ~2 uM, confirmed by the bench 2026-08-03 (was recorded as 5.5 uM).
    # The +10 µM cutoff below predates that and is a coarse outlier guard only.
    nd_subset = nd_subset[nd_subset["max_Nd_uM_absolute"] <= 10.0]

    # Merge filtered datasets
    df = od_subset.merge(nd_subset, on="Condition_ID").dropna()

    return df


def interpolate_3d(
    df: pd.DataFrame,
    x_col: str,
    y_col: str,
    z_vals: np.ndarray,
    grid_n: int = 30,
    smoothing: float = 5.0,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """RBF interpolation in 2D ingredient space."""
    sx = df[x_col].values.astype(float)
    sy = df[y_col].values.astype(float)

    x_min, x_max = float(sx.min()), float(sx.max())
    y_min, y_max = float(sy.min()), float(sy.max())
    x_range = x_max - x_min or 1.0
    y_range = y_max - y_min or 1.0

    # Unit-normalize
    pts = np.column_stack([
        (sx - x_min) / x_range,
        (sy - y_min) / y_range,
    ])

    # Grid
    xx = np.linspace(x_min, x_max, grid_n)
    yy = np.linspace(y_min, y_max, grid_n)
    XX, YY = np.meshgrid(xx, yy)
    xi = np.column_stack([
        (XX.ravel() - x_min) / x_range,
        (YY.ravel() - y_min) / y_range,
    ])

    rbf = RBFInterpolator(pts, z_vals, smoothing=smoothing, kernel="thin_plate_spline")
    ZZ = rbf(xi).reshape(XX.shape)
    return XX, YY, ZZ


# ── Main plotting ─────────────────────────────────────────────────────────────

def plot_composite_3d(
    df: pd.DataFrame,
    x_col: str,
    y_col: str,
    composite: np.ndarray,
    output_path: Path,
) -> None:
    """Generate 3D surface plot for composite score."""
    XX, YY, ZZ = interpolate_3d(df, x_col, y_col, composite, grid_n=30, smoothing=5.0)

    fig = plt.figure(figsize=(10, 8))
    ax = fig.add_subplot(111, projection='3d')

    # Surface
    surf = ax.plot_surface(
        XX, YY, ZZ,
        cmap='RdYlGn',
        alpha=0.85,
        edgecolor='none',
        antialiased=True,
    )

    # Scatter observed points with adaptive edge colors
    # Normalize composite values to [0, 1]
    comp_min, comp_max = float(composite.min()), float(composite.max())
    comp_norm = (composite - comp_min) / (comp_max - comp_min) if comp_max > comp_min else np.zeros_like(composite)
    # Dark gray edges for light colors (middle range), white for dark colors (extremes)
    edge_colors = np.where(
        (comp_norm > 0.3) & (comp_norm < 0.7),
        "#333333",  # dark gray for middle range
        "white"     # white for extremes
    )

    ax.scatter(
        df[x_col].values,
        df[y_col].values,
        composite,
        c=composite,
        cmap='RdYlGn',
        s=40,
        edgecolors=edge_colors,
        linewidths=0.5,
        zorder=10,
        alpha=0.9,
    )

    ax.set_xlabel(ING_LABELS[x_col], fontsize=11, labelpad=8)
    ax.set_ylabel(ING_LABELS[y_col], fontsize=11, labelpad=8)
    ax.set_zlabel("Composite Score\nz(OD600) − z(Nd_uM)", fontsize=11, labelpad=10)
    ax.set_title(
        "Composite Multi-Objective Response Surface\n"
        "Higher = Better Growth + More Nd Uptake",
        fontsize=12,
        fontweight='bold',
        pad=15,
    )

    # Colorbar
    cbar = fig.colorbar(surf, ax=ax, shrink=0.5, aspect=10, pad=0.1)
    cbar.set_label("Composite Score", fontsize=10)

    # View angle
    ax.view_init(elev=25, azim=45)

    plt.tight_layout()
    return fig


def main() -> None:
    """Generate composite score 3D surface plots."""
    parser = argparse.ArgumentParser(
        description="Plot 3D response surface for composite score z(OD600) - z(Nd_uM)"
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=OUT_DIR,
        metavar="DIR",
        help=f"Output directory (default: {OUT_DIR})",
    )
    args = parser.parse_args()
    out_dir: Path = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    # Load data
    print("Loading data...")
    df = load_data()
    print(f"  Loaded {len(df)} conditions")

    # Compute composite score
    y_od = df["max_OD600_absolute"].values
    y_nd = df["max_Nd_uM_absolute"].values

    mu_od, sig_od = float(y_od.mean()), float(y_od.std())
    mu_nd, sig_nd = float(y_nd.mean()), float(y_nd.std())

    composite = (y_od - mu_od) / sig_od - (y_nd - mu_nd) / sig_nd

    print(f"  Composite score range: [{composite.min():.2f}, {composite.max():.2f}]")

    # Select axes
    df_temp = df.copy()
    df_temp["composite"] = composite
    x_col, y_col = select_plot_axes(df_temp, "composite")
    print(f"  Selected axes: {ING_LABELS[x_col]} × {ING_LABELS[y_col]}")

    # Generate plot
    print("\nGenerating 3D surface plot...")
    output_stem = out_dir / "surface_3d_composite_absolute"

    fig = plot_composite_3d(df, x_col, y_col, composite, output_stem)

    for ext in ("pdf", "png"):
        path = output_stem.with_suffix(f".{ext}")
        fig.savefig(path, bbox_inches="tight", dpi=150)
        print(f"  Saved: {path}")

    plt.close(fig)
    print("Done.")


if __name__ == "__main__":
    main()
