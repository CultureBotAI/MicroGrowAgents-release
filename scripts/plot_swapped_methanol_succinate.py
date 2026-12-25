"""Generate Methanol vs Succinate response surface plot with SWAPPED columns.

This script creates the same visualizations as plot_pairwise_response_surfaces.py
but uses swapped Methanol/Succinate columns to test biological hypothesis.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path
from scipy.interpolate import RBFInterpolator
from matplotlib.colors import LinearSegmentedColormap

# ── Data paths ────────────────────────────────────────────────────────────────
SWAPPED_DATA = Path(
    "outputs/plate_designs_v10_maxprooptblock_long__results_asezuran_experimental_analysis_absolute/"
    "response_surfaces_SWAPPED/swapped_data.tsv"
)

OUTPUT_DIR = Path(
    "outputs/plate_designs_v10_maxprooptblock_long__results_asezuran_experimental_analysis_absolute/"
    "response_surfaces_SWAPPED"
)

# ── RBF Parameters (optimized) ────────────────────────────────────────────────
OD600_SMOOTHING = 0.01
OD600_KERNEL = "quintic"
ND_SMOOTHING = 0.1
ND_KERNEL = "thin_plate_spline"

# ── Custom Nd depletion colormap ──────────────────────────────────────────────
ND_DEPLETION_CMAP = LinearSegmentedColormap.from_list(
    "nd_depletion",
    [
        "#FFFFFF",  # White (low/better: negative values, high consumption)
        "#A855F7",  # Violet (middle)
        "#6B21A8",  # Dark purple (high/worse: positive values, low consumption)
    ],
    N=256
)


def load_data() -> pd.DataFrame:
    """Load swapped Methanol/Succinate data."""
    df = pd.read_csv(SWAPPED_DATA, sep="\t")
    return df


def normalize_coordinates(
    x: np.ndarray, y: np.ndarray
) -> tuple[np.ndarray, np.ndarray, float, float, float, float]:
    """Normalize x and y to unit range [0, 1]."""
    x_min, x_max = float(x.min()), float(x.max())
    y_min, y_max = float(y.min()), float(y.max())
    x_range = x_max - x_min or 1.0
    y_range = y_max - y_min or 1.0

    x_norm = (x - x_min) / x_range
    y_norm = (y - y_min) / y_range

    return x_norm, y_norm, x_min, x_max, y_min, y_max


def fit_rbf_2d(
    x: np.ndarray,
    y: np.ndarray,
    z: np.ndarray,
    smoothing: float,
    kernel: str,
) -> tuple[RBFInterpolator, float, float, float, float]:
    """Fit 2D-RBF model and return interpolator + normalization params."""
    x_norm, y_norm, x_min, x_max, y_min, y_max = normalize_coordinates(x, y)
    pts = np.column_stack([x_norm, y_norm])
    rbf = RBFInterpolator(pts, z, smoothing=smoothing, kernel=kernel)
    return rbf, x_min, x_max, y_min, y_max


def draw_panel(
    ax: plt.Axes,
    x_data: np.ndarray,
    y_data: np.ndarray,
    z_data: np.ndarray,
    x_label: str,
    y_label: str,
    title: str,
    cmap: str | LinearSegmentedColormap,
    smoothing: float,
    kernel: str,
    better_position: str | None = None,
    mark_negative_values: bool = False,
) -> None:
    """Draw a single panel with scatter + RBF surface.

    Parameters
    ----------
    mark_negative_values : bool, optional
        If True, add yellow stars to mark points with negative values (z_data < 0).
    """
    # Fit RBF
    rbf, x_min, x_max, y_min, y_max = fit_rbf_2d(x_data, y_data, z_data, smoothing, kernel)

    # Create grid
    x_range = x_max - x_min or 1.0
    y_range = y_max - y_min or 1.0
    xi = np.linspace(x_min, x_max, 100)
    yi = np.linspace(y_min, y_max, 100)
    Xi, Yi = np.meshgrid(xi, yi)

    # Normalize grid
    Xi_norm = (Xi - x_min) / x_range
    Yi_norm = (Yi - y_min) / y_range
    grid_pts = np.column_stack([Xi_norm.ravel(), Yi_norm.ravel()])

    # Predict
    Zi = rbf(grid_pts).reshape(Xi.shape)

    # Plot surface
    ax.contourf(Xi, Yi, Zi, levels=20, cmap=cmap, alpha=0.8)

    # Create normalization for colorbar (needed early for star colors)
    from matplotlib.cm import ScalarMappable
    from matplotlib.colors import Normalize

    norm = Normalize(vmin=z_data.min(), vmax=z_data.max())

    # Overlay scatter - circles for all points, or only non-negative if marking negative values
    if mark_negative_values:
        non_negative_mask = z_data >= 0
        ax.scatter(
            x_data[non_negative_mask],
            y_data[non_negative_mask],
            c=z_data[non_negative_mask],
            cmap=cmap,
            s=100,
            edgecolor="black",
            linewidth=0.8,
            zorder=10,
            alpha=0.9,
        )
    else:
        ax.scatter(
            x_data,
            y_data,
            c=z_data,
            cmap=cmap,
            s=100,
            edgecolor="black",
            linewidth=0.8,
            zorder=10,
            alpha=0.9,
        )

    # Add stars for negative values (high Nd consumption) with colormap color
    if mark_negative_values:
        negative_mask = z_data < 0
        if negative_mask.any():
            # Get colormap colors for negative points
            if isinstance(cmap, str):
                cmap_obj = plt.colormaps.get_cmap(cmap)
            else:
                cmap_obj = cmap
            z_negative = z_data[negative_mask]
            z_norm_negative = (z_negative - norm.vmin) / (norm.vmax - norm.vmin)
            colors_negative = cmap_obj(z_norm_negative)

            ax.scatter(
                x_data[negative_mask], y_data[negative_mask],
                marker="*", s=200, c=colors_negative,
                edgecolors="black", linewidths=0.8, zorder=15, alpha=0.9,
            )

    # Labels and title
    ax.set_xlabel(x_label, fontsize=12, fontweight="bold")
    ax.set_ylabel(y_label, fontsize=12, fontweight="bold")
    ax.set_title(title, fontsize=13, fontweight="bold", pad=10)
    ax.grid(True, alpha=0.3, linestyle="--", linewidth=0.5)

    # Colorbar
    sm = ScalarMappable(cmap=cmap, norm=norm)
    sm.set_array([])
    cb = plt.colorbar(sm, ax=ax, fraction=0.046, pad=0.04)

    # Add "Better" label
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
            star_value = (z_data.min() + 0) / 2
            vmin_val = z_data.min()
            vmax_val = z_data.max()
            # Normalize to [0, 1] range of colorbar
            star_pos_norm = (star_value - vmin_val) / (vmax_val - vmin_val)
            # Get color from colormap at this position
            if isinstance(cmap, str):
                cmap_obj = plt.colormaps.get_cmap(cmap)
            else:
                cmap_obj = cmap
            star_color = cmap_obj(star_pos_norm)

            cb.ax.scatter(
                [1.15], [star_pos_norm], marker="*", s=300, c=[star_color],
                edgecolors="black", linewidths=0.8, zorder=20,
                transform=cb.ax.transAxes, clip_on=False
            )


def main():
    """Generate swapped Methanol vs Succinate plot."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print("\n" + "=" * 80)
    print("Generating SWAPPED Methanol vs Succinate Response Surface")
    print("=" * 80)

    # Load swapped data
    df = load_data()
    print(f"\nLoaded {len(df)} conditions from swapped dataset")

    # Extract Methanol (now in Succinate column) and Succinate (now in Methanol column)
    x_methanol = df["Methanol_mM_first"].values
    y_succinate = df["Succinate_mM_first"].values
    z_od600 = df["OD600_t3_absolute_mean"].values
    z_nd = df["Nd_uM_t3_absolute_mean"].values

    # Compute composite score
    z_od600_norm = (z_od600 - z_od600.mean()) / z_od600.std()
    z_nd_norm = (z_nd - z_nd.mean()) / z_nd.std()
    z_composite = z_od600_norm - z_nd_norm

    # Create figure
    fig, axes = plt.subplots(1, 3, figsize=(20, 6))
    fig.suptitle(
        "Methanol vs Succinate Response Surface",
        fontsize=16,
        fontweight="bold",
        y=0.98,
    )

    # Panel 1: OD600
    draw_panel(
        axes[0],
        x_methanol,
        y_succinate,
        z_od600,
        "Methanol (mM)",
        "Succinate (mM)",
        "OD600 at 30h (growth)",
        "viridis",
        OD600_SMOOTHING,
        OD600_KERNEL,
        better_position="top",
    )

    # Panel 2: Nd depletion
    draw_panel(
        axes[1],
        x_methanol,
        y_succinate,
        z_nd,
        "Methanol (mM)",
        "Succinate (mM)",
        "Nd Depletion at 30h (µM, vs baseline media)",
        ND_DEPLETION_CMAP,
        ND_SMOOTHING,
        ND_KERNEL,
        better_position="bottom",
        mark_negative_values=True,
    )

    # Panel 3: Composite
    draw_panel(
        axes[2],
        x_methanol,
        y_succinate,
        z_composite,
        "Methanol (mM)",
        "Succinate (mM)",
        "Composite score\nz(OD600) − z(ΔNd_uM)",
        "RdYlGn",
        OD600_SMOOTHING,
        OD600_KERNEL,
        better_position="top",
    )

    plt.tight_layout()

    # Save
    for ext in ["pdf", "png"]:
        out_path = OUTPUT_DIR / f"Methanol_vs_Succinate_SWAPPED.{ext}"
        fig.savefig(out_path, bbox_inches="tight", dpi=150)
        print(f"  Saved: {out_path}")

    plt.close(fig)

    print("\n" + "=" * 80)
    print("✓ SWAPPED plot generation complete")
    print("=" * 80)


if __name__ == "__main__":
    main()
