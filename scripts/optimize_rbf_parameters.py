"""Optimize 2D-RBF interpolation parameters using cross-validation.

Systematically tests different smoothing values and kernel functions to find
the optimal configuration for response surface interpolation.

Methods:
1. Leave-One-Out Cross-Validation (LOOCV)
2. K-Fold Cross-Validation
3. Grid search over smoothing × kernel combinations

Evaluation metrics:
- RMSE (Root Mean Square Error)
- MAE (Mean Absolute Error)
- R² (coefficient of determination)
- Max absolute error
"""

from __future__ import annotations

import argparse
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path
from scipy.interpolate import RBFInterpolator
from sklearn.model_selection import KFold
from typing import Tuple, List
import itertools

# ── Data paths ────────────────────────────────────────────────────────────────
OD600_TSV = Path(
    "outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis_absolute/"
    "v10_maxprooptblock_long__results_replicate_statistics_absolute.tsv"
)
ND_TSV = Path(
    "outputs/plate_designs_v10_maxprooptblock_long__results_asezuran_experimental_analysis_absolute/"
    "v10_maxprooptblock_long__results_asezuran_replicate_statistics_absolute.tsv"
)

# ── Ingredient columns ────────────────────────────────────────────────────────
ING_COLS: list[str] = [
    "Total_Phosphate_mM_first",
    "(NH4)2SO4_mM_first",
    "CoCl2_first",
    "Methanol_mM_first",
    "Succinate_mM_first",
    "PQQ_first",
]

# ── Parameter search space ────────────────────────────────────────────────────
SMOOTHING_VALUES = [0.0, 0.01, 0.05, 0.1, 0.2, 0.5, 1.0, 2.0, 5.0, 10.0]
KERNELS = [
    "thin_plate_spline",  # Default, works well for smooth surfaces
    "cubic",              # Local features
    "quintic",            # Smoother than cubic
    "multiquadric",       # Good for scattered data
    "linear",             # Simplest
]


# ── Data loading ──────────────────────────────────────────────────────────────

def load_data() -> pd.DataFrame:
    """Load and merge OD600 and Nd_uM replicate statistics.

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
    # The +10 µM cutoff below predates that and is retained only as a coarse
    # outlier guard; it is not derived from either dose.
    nd_subset = nd_subset[nd_subset["max_Nd_uM_absolute"] <= 10.0]

    # Merge filtered datasets
    df = od_subset.merge(nd_subset, on="Condition_ID").dropna()

    return df


# ── Cross-validation ──────────────────────────────────────────────────────────

def normalize_coordinates(
    x: np.ndarray, y: np.ndarray
) -> Tuple[np.ndarray, float, float, float, float]:
    """Normalize x and y to unit range [0, 1]."""
    x_min, x_max = float(x.min()), float(x.max())
    y_min, y_max = float(y.min()), float(y.max())
    x_range = x_max - x_min or 1.0
    y_range = y_max - y_min or 1.0

    x_norm = (x - x_min) / x_range
    y_norm = (y - y_min) / y_range

    return x_norm, y_norm, x_min, x_max, y_min, y_max


def rbf_predict_2d(
    x_train: np.ndarray,
    y_train: np.ndarray,
    z_train: np.ndarray,
    x_test: np.ndarray,
    y_test: np.ndarray,
    smoothing: float,
    kernel: str,
) -> np.ndarray:
    """Train 2D-RBF and predict on test points."""
    # Normalize coordinates
    x_train_norm, y_train_norm, x_min, x_max, y_min, y_max = normalize_coordinates(
        x_train, y_train
    )
    x_test_norm = (x_test - x_min) / ((x_max - x_min) or 1.0)
    y_test_norm = (y_test - y_min) / ((y_max - y_min) or 1.0)

    # Train
    pts_train = np.column_stack([x_train_norm, y_train_norm])
    pts_test = np.column_stack([x_test_norm, y_test_norm])

    rbf = RBFInterpolator(pts_train, z_train, smoothing=smoothing, kernel=kernel)
    z_pred = rbf(pts_test)

    return z_pred


def loocv_score(
    x: np.ndarray,
    y: np.ndarray,
    z: np.ndarray,
    smoothing: float,
    kernel: str,
) -> Tuple[float, float, float, float]:
    """Leave-One-Out Cross-Validation score.

    Returns:
        RMSE, MAE, R², Max absolute error
    """
    n = len(x)
    predictions = np.zeros(n)
    failures = 0

    for i in range(n):
        # Leave one out
        mask = np.ones(n, dtype=bool)
        mask[i] = False

        x_train, y_train, z_train = x[mask], y[mask], z[mask]
        x_test, y_test = x[~mask], y[~mask]

        # Predict
        try:
            z_pred = rbf_predict_2d(x_train, y_train, z_train, x_test, y_test, smoothing, kernel)
            predictions[i] = z_pred[0]
        except Exception:
            failures += 1
            predictions[i] = z_train.mean()

    # Reject configurations that failed on any fold
    if failures > 0:
        return (float("inf"), float("inf"), float("-inf"), float("inf"))

    # Calculate metrics
    residuals = z - predictions
    rmse = float(np.sqrt(np.mean(residuals**2)))
    mae = float(np.mean(np.abs(residuals)))

    # R²
    ss_res = np.sum(residuals**2)
    ss_tot = np.sum((z - z.mean())**2)
    r2 = float(1 - (ss_res / ss_tot)) if ss_tot > 0 else 0.0

    max_error = float(np.max(np.abs(residuals)))

    return rmse, mae, r2, max_error


def kfold_score(
    x: np.ndarray,
    y: np.ndarray,
    z: np.ndarray,
    smoothing: float,
    kernel: str,
    k: int = 5,
) -> Tuple[float, float, float, float]:
    """K-Fold Cross-Validation score.

    Returns:
        RMSE, MAE, R², Max absolute error
    """
    kf = KFold(n_splits=k, shuffle=True, random_state=42)
    predictions = np.zeros(len(x))
    failures = 0

    for train_idx, test_idx in kf.split(x):
        x_train, y_train, z_train = x[train_idx], y[train_idx], z[train_idx]
        x_test, y_test = x[test_idx], y[test_idx]

        try:
            z_pred = rbf_predict_2d(x_train, y_train, z_train, x_test, y_test, smoothing, kernel)
            predictions[test_idx] = z_pred
        except Exception:
            failures += 1
            predictions[test_idx] = z_train.mean()

    # Reject configurations that failed on any fold
    if failures > 0:
        return (float("inf"), float("inf"), float("-inf"), float("inf"))

    residuals = z - predictions
    rmse = float(np.sqrt(np.mean(residuals**2)))
    mae = float(np.mean(np.abs(residuals)))

    ss_res = np.sum(residuals**2)
    ss_tot = np.sum((z - z.mean())**2)
    r2 = float(1 - (ss_res / ss_tot)) if ss_tot > 0 else 0.0

    max_error = float(np.max(np.abs(residuals)))

    return rmse, mae, r2, max_error


# ── Grid search ───────────────────────────────────────────────────────────────

def grid_search(
    x: np.ndarray,
    y: np.ndarray,
    z: np.ndarray,
    smoothing_values: List[float],
    kernels: List[str],
    cv_method: str = "loocv",
    k_folds: int = 5,
) -> pd.DataFrame:
    """Grid search over smoothing × kernel combinations.

    Args:
        x, y: 2D coordinates
        z: Response values
        smoothing_values: List of smoothing parameters to try
        kernels: List of kernel functions to try
        cv_method: "loocv" or "kfold"
        k_folds: Number of folds for k-fold CV

    Returns:
        DataFrame with results sorted by RMSE
    """
    results = []

    total = len(smoothing_values) * len(kernels)
    count = 0

    for smoothing, kernel in itertools.product(smoothing_values, kernels):
        count += 1
        print(f"  [{count}/{total}] Testing smoothing={smoothing}, kernel={kernel}")

        try:
            if cv_method == "loocv":
                rmse, mae, r2, max_err = loocv_score(x, y, z, smoothing, kernel)
            else:
                rmse, mae, r2, max_err = kfold_score(x, y, z, smoothing, kernel, k_folds)

            results.append({
                "smoothing": smoothing,
                "kernel": kernel,
                "rmse": rmse,
                "mae": mae,
                "r2": r2,
                "max_error": max_err,
            })
        except Exception as e:
            print(f"    ⚠️  Failed: {e}")

    df = pd.DataFrame(results)
    return df.sort_values("rmse")


# ── Visualization ─────────────────────────────────────────────────────────────

def plot_optimization_results(
    results: pd.DataFrame,
    response_name: str,
    output_dir: Path,
):
    """Plot grid search results."""
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    fig.suptitle(f"RBF Parameter Optimization — {response_name}", fontsize=14, fontweight="bold")

    # Plot 1: RMSE vs Smoothing (by kernel)
    ax = axes[0, 0]
    for kernel in results["kernel"].unique():
        data = results[results["kernel"] == kernel]
        ax.plot(data["smoothing"], data["rmse"], marker="o", label=kernel)
    ax.set_xlabel("Smoothing")
    ax.set_ylabel("RMSE (lower is better)")
    ax.set_xscale("log")
    ax.set_title("RMSE vs Smoothing")
    ax.legend(fontsize=8)
    ax.grid(True, alpha=0.3)

    # Plot 2: R² vs Smoothing (by kernel)
    ax = axes[0, 1]
    for kernel in results["kernel"].unique():
        data = results[results["kernel"] == kernel]
        ax.plot(data["smoothing"], data["r2"], marker="o", label=kernel)
    ax.set_xlabel("Smoothing")
    ax.set_ylabel("R² (higher is better)")
    ax.set_xscale("log")
    ax.set_title("R² vs Smoothing")
    ax.legend(fontsize=8)
    ax.grid(True, alpha=0.3)

    # Plot 3: MAE vs Smoothing (by kernel)
    ax = axes[1, 0]
    for kernel in results["kernel"].unique():
        data = results[results["kernel"] == kernel]
        ax.plot(data["smoothing"], data["mae"], marker="o", label=kernel)
    ax.set_xlabel("Smoothing")
    ax.set_ylabel("MAE (lower is better)")
    ax.set_xscale("log")
    ax.set_title("Mean Absolute Error vs Smoothing")
    ax.legend(fontsize=8)
    ax.grid(True, alpha=0.3)

    # Plot 4: Max Error vs Smoothing (by kernel)
    ax = axes[1, 1]
    for kernel in results["kernel"].unique():
        data = results[results["kernel"] == kernel]
        ax.plot(data["smoothing"], data["max_error"], marker="o", label=kernel)
    ax.set_xlabel("Smoothing")
    ax.set_ylabel("Max Absolute Error (lower is better)")
    ax.set_xscale("log")
    ax.set_title("Maximum Error vs Smoothing")
    ax.legend(fontsize=8)
    ax.grid(True, alpha=0.3)

    plt.tight_layout()

    for ext in ["pdf", "png"]:
        path = output_dir / f"rbf_optimization_{response_name}.{ext}"
        fig.savefig(path, bbox_inches="tight", dpi=150)
        print(f"  Saved: {path}")

    plt.close(fig)


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Optimize 2D-RBF interpolation parameters using cross-validation"
    )
    parser.add_argument(
        "--ingredient-pair",
        type=str,
        default="Methanol_mM_first,Succinate_mM_first",
        help="Comma-separated ingredient pair (e.g., 'Methanol_mM_first,Succinate_mM_first')",
    )
    parser.add_argument(
        "--response",
        type=str,
        default="OD600",
        choices=["OD600", "Nd_uM", "both"],
        help="Response variable to optimize",
    )
    parser.add_argument(
        "--cv-method",
        type=str,
        default="loocv",
        choices=["loocv", "kfold"],
        help="Cross-validation method",
    )
    parser.add_argument(
        "--k-folds",
        type=int,
        default=5,
        help="Number of folds for k-fold CV",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("outputs/plate_designs_v10_maxprooptblock_long__results_rbf_optimization"),
        help="Output directory (should include data source prefix for traceability)",
    )

    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    # Load data
    print("Loading data...")
    df = load_data()
    print(f"  Loaded {len(df)} conditions")

    # Parse ingredient pair
    ing_cols = args.ingredient_pair.split(",")
    if len(ing_cols) != 2 or not all(c in ING_COLS for c in ing_cols):
        raise ValueError(f"Invalid ingredient pair: {args.ingredient_pair}")

    x = df[ing_cols[0]].values
    y = df[ing_cols[1]].values

    print(f"\nIngredient pair: {ing_cols[0]} × {ing_cols[1]}")
    print(f"CV method: {args.cv_method}")

    # Optimize for each response
    responses = ["OD600", "Nd_uM"] if args.response == "both" else [args.response]

    for resp in responses:
        print(f"\n{'=' * 80}")
        print(f"Optimizing for {resp}")
        print("=" * 80)

        if resp == "OD600":
            z = df["max_OD600_absolute"].values
        else:
            z = df["max_Nd_uM_absolute"].values

        # Grid search
        print("\nRunning grid search...")
        results = grid_search(
            x, y, z,
            SMOOTHING_VALUES,
            KERNELS,
            cv_method=args.cv_method,
            k_folds=args.k_folds,
        )

        # Save results
        results_file = args.output_dir / f"rbf_optimization_{resp}.tsv"
        results.to_csv(results_file, sep="\t", index=False)
        print(f"\n  Saved: {results_file}")

        # Display top 10
        print("\n  Top 10 configurations (by RMSE):")
        print(results.head(10).to_string(index=False))

        # Best configuration
        best = results.iloc[0]
        print("\n  🏆 BEST CONFIGURATION:")
        print(f"      Smoothing: {best['smoothing']}")
        print(f"      Kernel: {best['kernel']}")
        print(f"      RMSE: {best['rmse']:.4f}")
        print(f"      MAE: {best['mae']:.4f}")
        print(f"      R²: {best['r2']:.4f}")
        print(f"      Max Error: {best['max_error']:.4f}")

        # Plot results
        print("\n  Generating plots...")
        plot_optimization_results(results, resp, args.output_dir)

    print(f"\n{'=' * 80}")
    print("✓ Optimization complete")
    print(f"  Results: {args.output_dir}")
    print("=" * 80)


if __name__ == "__main__":
    main()
