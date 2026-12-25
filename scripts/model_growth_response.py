#!/usr/bin/env python3
"""
Response Surface Modeling for Growth Conditions.

Fits surrogate models (Gaussian Process, Polynomial, Random Forest) to predict
OD600 from ingredient concentrations based on experimental data.

Usage:
    uv run python scripts/model_growth_response.py \\
        outputs/experimental_analysis/replicate_statistics.tsv \\
        --output-dir outputs/optimization/models
"""

import argparse
import pickle
from pathlib import Path
from typing import Tuple, Dict, Any, Optional, List

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import RBF, WhiteKernel, ConstantKernel
from sklearn.preprocessing import StandardScaler, PolynomialFeatures
from sklearn.linear_model import Ridge
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import cross_val_score, KFold
from sklearn.pipeline import Pipeline
from sklearn.metrics import r2_score, mean_squared_error, mean_absolute_error


# Variable ingredients (6 factors)
# Note: replicate_statistics.tsv uses _first suffix
VARIABLE_INGREDIENTS = [
    'Total_Phosphate_mM_first',
    '(NH4)2SO4_mM_first',
    'CoCl2_first',
    'Succinate_mM_first',
    'Methanol_mM_first',
    'PQQ_first'
]

# Clean names for display (without _first suffix)
VARIABLE_INGREDIENTS_CLEAN = [
    'Total_Phosphate_mM',
    '(NH4)2SO4_mM',
    'CoCl2',
    'Succinate_mM',
    'Methanol_mM',
    'PQQ'
]


def load_experimental_data(
    data_file: Path | str
) -> Tuple[np.ndarray, np.ndarray, List[str], pd.DataFrame]:
    """
    Load experimental data from TSV file.

    Args:
        data_file: Path to replicate_statistics.tsv

    Returns:
        X: Feature matrix (n_samples, n_features)
        y: Target vector (n_samples,) - max_OD600_norm
        feature_names: List of feature names
        data: Full DataFrame

    Example:
        >>> X, y, names, df = load_experimental_data("replicate_statistics.tsv")
        >>> X.shape
        (69, 6)
        >>> len(names)
        6
    """
    data = pd.read_csv(data_file, sep='\t')

    # Extract features (ingredient concentrations)
    X = data[VARIABLE_INGREDIENTS].values

    # Extract target (normalized OD600)
    y = data['max_OD600_norm'].values

    return X, y, VARIABLE_INGREDIENTS, data


def get_default_gp_kernel() -> Any:
    """
    Get default Gaussian Process kernel.

    Uses RBF (Radial Basis Function) kernel with white noise.
    This allows for smooth, non-linear relationships with measurement noise.

    Returns:
        kernel: sklearn GP kernel

    Example:
        >>> kernel = get_default_gp_kernel()
        >>> kernel  # doctest: +ELLIPSIS
        1**2 * RBF... + WhiteKernel...
    """
    # Constant kernel for overall amplitude
    # RBF kernel for smooth non-linear relationships (one length scale per dimension)
    # White kernel for measurement noise
    kernel = (
        ConstantKernel(1.0, constant_value_bounds=(0.1, 10.0)) *
        RBF(length_scale=[1.0] * len(VARIABLE_INGREDIENTS), length_scale_bounds=(0.1, 10.0)) +
        WhiteKernel(noise_level=0.1, noise_level_bounds=(1e-5, 1.0))
    )

    return kernel


def fit_gaussian_process(
    X: np.ndarray,
    y: np.ndarray,
    kernel: Optional[Any] = None,
    n_cv_folds: int = 10,
    random_state: int = 42
) -> Tuple[GaussianProcessRegressor, Dict[str, float]]:
    """
    Fit Gaussian Process regression model.

    Args:
        X: Feature matrix (n_samples, n_features)
        y: Target vector (n_samples,)
        kernel: GP kernel (default: RBF + WhiteKernel)
        n_cv_folds: Number of cross-validation folds
        random_state: Random seed

    Returns:
        model: Fitted GP model
        cv_scores: Dict with 'r2', 'rmse', 'mae' from CV

    Example:
        >>> X = np.random.rand(20, 6)
        >>> y = np.random.rand(20)
        >>> model, scores = fit_gaussian_process(X, y, n_cv_folds=3)
        >>> 'r2' in scores and 'rmse' in scores
        True
        >>> model.predict(X[:5]).shape
        (5,)
    """
    if kernel is None:
        kernel = get_default_gp_kernel()

    # Standardize features for better GP performance
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    # Create GP model
    gp = GaussianProcessRegressor(
        kernel=kernel,
        n_restarts_optimizer=10,  # Multiple restarts for hyperparameter optimization
        random_state=random_state,
        normalize_y=True,  # Also standardize target
    )

    # Perform cross-validation
    kf = KFold(n_splits=n_cv_folds, shuffle=True, random_state=random_state)

    # R² score
    r2_scores = cross_val_score(gp, X_scaled, y, cv=kf, scoring='r2')

    # RMSE (as negative MSE, then convert)
    neg_mse_scores = cross_val_score(gp, X_scaled, y, cv=kf, scoring='neg_mean_squared_error')
    rmse_scores = np.sqrt(-neg_mse_scores)

    # MAE
    neg_mae_scores = cross_val_score(gp, X_scaled, y, cv=kf, scoring='neg_mean_absolute_error')
    mae_scores = -neg_mae_scores

    cv_scores = {
        'r2': float(np.mean(r2_scores)),
        'r2_std': float(np.std(r2_scores)),
        'rmse': float(np.mean(rmse_scores)),
        'rmse_std': float(np.std(rmse_scores)),
        'mae': float(np.mean(mae_scores)),
        'mae_std': float(np.std(mae_scores)),
    }

    # Fit on full dataset
    gp.fit(X_scaled, y)

    # Store scaler with model for later use
    gp.scaler_ = scaler

    return gp, cv_scores


def fit_polynomial_response(
    X: np.ndarray,
    y: np.ndarray,
    degree: int = 2,
    n_cv_folds: int = 10,
    random_state: int = 42
) -> Tuple[Pipeline, Dict[str, float]]:
    """
    Fit polynomial response surface model.

    Uses second-order polynomial with Ridge regularization to prevent overfitting.

    Args:
        X: Feature matrix (n_samples, n_features)
        y: Target vector (n_samples,)
        degree: Polynomial degree (default: 2 for quadratic)
        n_cv_folds: Number of cross-validation folds
        random_state: Random seed

    Returns:
        model: Fitted pipeline (StandardScaler -> PolynomialFeatures -> Ridge)
        cv_scores: Dict with 'r2', 'rmse', 'mae' from CV

    Example:
        >>> X = np.random.rand(20, 6)
        >>> y = np.random.rand(20)
        >>> model, scores = fit_polynomial_response(X, y, degree=2, n_cv_folds=3)
        >>> model.predict(X[:5]).shape
        (5,)
    """
    # Create pipeline: scale -> polynomial features -> ridge regression
    pipeline = Pipeline([
        ('scaler', StandardScaler()),
        ('poly', PolynomialFeatures(degree=degree, include_bias=True)),
        ('ridge', Ridge(alpha=1.0))  # Regularization to prevent overfitting
    ])

    # Cross-validation
    kf = KFold(n_splits=n_cv_folds, shuffle=True, random_state=random_state)

    r2_scores = cross_val_score(pipeline, X, y, cv=kf, scoring='r2')
    neg_mse_scores = cross_val_score(pipeline, X, y, cv=kf, scoring='neg_mean_squared_error')
    rmse_scores = np.sqrt(-neg_mse_scores)
    neg_mae_scores = cross_val_score(pipeline, X, y, cv=kf, scoring='neg_mean_absolute_error')
    mae_scores = -neg_mae_scores

    cv_scores = {
        'r2': float(np.mean(r2_scores)),
        'r2_std': float(np.std(r2_scores)),
        'rmse': float(np.mean(rmse_scores)),
        'rmse_std': float(np.std(rmse_scores)),
        'mae': float(np.mean(mae_scores)),
        'mae_std': float(np.std(mae_scores)),
    }

    # Fit on full dataset
    pipeline.fit(X, y)

    return pipeline, cv_scores


def fit_random_forest(
    X: np.ndarray,
    y: np.ndarray,
    n_estimators: int = 100,
    n_cv_folds: int = 10,
    random_state: int = 42
) -> Tuple[RandomForestRegressor, Dict[str, float]]:
    """
    Fit Random Forest regression model.

    Args:
        X: Feature matrix (n_samples, n_features)
        y: Target vector (n_samples,)
        n_estimators: Number of trees
        n_cv_folds: Number of cross-validation folds
        random_state: Random seed

    Returns:
        model: Fitted RF model
        cv_scores: Dict with 'r2', 'rmse', 'mae' from CV

    Example:
        >>> X = np.random.rand(20, 6)
        >>> y = np.random.rand(20)
        >>> model, scores = fit_random_forest(X, y, n_estimators=50, n_cv_folds=3)
        >>> model.predict(X[:5]).shape
        (5,)
        >>> len(model.feature_importances_)
        6
    """
    rf = RandomForestRegressor(
        n_estimators=n_estimators,
        max_depth=None,  # Grow trees fully
        min_samples_split=2,
        min_samples_leaf=1,
        random_state=random_state,
        n_jobs=-1  # Use all CPU cores
    )

    # Cross-validation
    kf = KFold(n_splits=n_cv_folds, shuffle=True, random_state=random_state)

    r2_scores = cross_val_score(rf, X, y, cv=kf, scoring='r2')
    neg_mse_scores = cross_val_score(rf, X, y, cv=kf, scoring='neg_mean_squared_error')
    rmse_scores = np.sqrt(-neg_mse_scores)
    neg_mae_scores = cross_val_score(rf, X, y, cv=kf, scoring='neg_mean_absolute_error')
    mae_scores = -neg_mae_scores

    cv_scores = {
        'r2': float(np.mean(r2_scores)),
        'r2_std': float(np.std(r2_scores)),
        'rmse': float(np.mean(rmse_scores)),
        'rmse_std': float(np.std(rmse_scores)),
        'mae': float(np.mean(mae_scores)),
        'mae_std': float(np.std(mae_scores)),
    }

    # Fit on full dataset
    rf.fit(X, y)

    return rf, cv_scores


def compare_models(
    models: Dict[str, Any],
    X_test: np.ndarray,
    y_test: np.ndarray
) -> pd.DataFrame:
    """
    Compare multiple models on test set.

    Args:
        models: Dict mapping model names to fitted models
        X_test: Test features
        y_test: Test targets

    Returns:
        comparison_df: DataFrame with model performance metrics

    Example:
        >>> from sklearn.linear_model import LinearRegression
        >>> X = np.random.rand(20, 6)
        >>> y = np.random.rand(20)
        >>> model = LinearRegression().fit(X, y)
        >>> df = compare_models({'Linear': model}, X, y)
        >>> 'R²' in df.columns
        True
    """
    results = []

    for name, model in models.items():
        # Handle GP with scaler
        if isinstance(model, GaussianProcessRegressor):
            if hasattr(model, 'scaler_'):
                X_test_scaled = model.scaler_.transform(X_test)
                y_pred = model.predict(X_test_scaled)
            else:
                y_pred = model.predict(X_test)
        else:
            y_pred = model.predict(X_test)

        r2 = r2_score(y_test, y_pred)
        rmse = np.sqrt(mean_squared_error(y_test, y_pred))
        mae = mean_absolute_error(y_test, y_pred)

        results.append({
            'Model': name,
            'R²': r2,
            'RMSE': rmse,
            'MAE': mae
        })

    return pd.DataFrame(results).set_index('Model')


def save_model(
    model: Any,
    output_path: Path | str,
    cv_scores: Optional[Dict[str, float]] = None
) -> None:
    """
    Save fitted model to pickle file.

    Args:
        model: Fitted model
        output_path: Path to save pickle file
        cv_scores: Optional CV scores to save with model

    Example:
        >>> import tempfile
        >>> from sklearn.linear_model import LinearRegression
        >>> model = LinearRegression()
        >>> X = np.random.rand(10, 6)
        >>> y = np.random.rand(10)
        >>> model.fit(X, y)  # doctest: +ELLIPSIS
        LinearRegression()
        >>> with tempfile.NamedTemporaryFile(suffix='.pkl') as f:
        ...     save_model(model, f.name, {'r2': 0.8})
        ...     _ = load_model(f.name)
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, 'wb') as f:
        pickle.dump({'model': model, 'cv_scores': cv_scores}, f)


def load_model(
    model_path: Path | str
) -> Tuple[Any, Optional[Dict[str, float]]]:
    """
    Load fitted model from pickle file.

    Args:
        model_path: Path to pickle file

    Returns:
        model: Loaded model
        cv_scores: CV scores (if saved with model)

    Example:
        >>> import tempfile
        >>> from sklearn.linear_model import LinearRegression
        >>> model = LinearRegression()
        >>> X = np.random.rand(10, 6)
        >>> y = np.random.rand(10)
        >>> model.fit(X, y)  # doctest: +ELLIPSIS
        LinearRegression()
        >>> with tempfile.NamedTemporaryFile(suffix='.pkl') as f:
        ...     save_model(model, f.name)
        ...     loaded, _ = load_model(f.name)
        ...     type(loaded).__name__
        'LinearRegression'
    """
    with open(model_path, 'rb') as f:
        data = pickle.load(f)

    return data['model'], data.get('cv_scores')


def plot_response_surface(
    model: Any,
    X: np.ndarray,
    feature_names: List[str],
    ingredient_pair: Tuple[int, int],
    output_file: Path | str,
    n_grid: int = 50
) -> None:
    """
    Plot 2D response surface for a pair of ingredients.

    Fixes other ingredients at their median values.

    Args:
        model: Fitted model
        X: Feature matrix (to determine ranges)
        feature_names: List of feature names
        ingredient_pair: Tuple of (feature_idx1, feature_idx2)
        output_file: Path to save plot
        n_grid: Grid resolution
    """
    idx1, idx2 = ingredient_pair
    name1, name2 = feature_names[idx1], feature_names[idx2]

    # Create grid
    x1_range = np.linspace(X[:, idx1].min(), X[:, idx1].max(), n_grid)
    x2_range = np.linspace(X[:, idx2].min(), X[:, idx2].max(), n_grid)
    X1_grid, X2_grid = np.meshgrid(x1_range, x2_range)

    # Fix other features at median
    X_pred = np.tile(np.median(X, axis=0), (n_grid * n_grid, 1))
    X_pred[:, idx1] = X1_grid.ravel()
    X_pred[:, idx2] = X2_grid.ravel()

    # Predict
    if isinstance(model, GaussianProcessRegressor) and hasattr(model, 'scaler_'):
        X_pred_scaled = model.scaler_.transform(X_pred)
        Z = model.predict(X_pred_scaled).reshape(n_grid, n_grid)
    else:
        Z = model.predict(X_pred).reshape(n_grid, n_grid)

    # Plot
    fig, ax = plt.subplots(figsize=(8, 6))
    contour = ax.contourf(X1_grid, X2_grid, Z, levels=20, cmap='viridis')
    plt.colorbar(contour, ax=ax, label='Predicted OD600')

    ax.set_xlabel(name1)
    ax.set_ylabel(name2)
    ax.set_title(f'Response Surface: {name1} vs {name2}')

    # Add experimental points
    ax.scatter(X[:, idx1], X[:, idx2], c='red', s=20, alpha=0.6, edgecolors='white')

    plt.tight_layout()
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    plt.close()


def plot_predicted_vs_actual(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    model_name: str,
    metrics: Dict[str, float],
    output_file: Path | str
) -> None:
    """
    Plot predicted vs actual values with 1:1 line.

    Args:
        y_true: True target values
        y_pred: Predicted values
        model_name: Name of model
        metrics: Dict with R², RMSE, MAE
        output_file: Path to save plot
    """
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))

    # Scatter plot
    ax1.scatter(y_true, y_pred, alpha=0.6, edgecolors='black', linewidth=0.5)
    ax1.plot([y_true.min(), y_true.max()], [y_true.min(), y_true.max()],
             'r--', lw=2, label='Perfect prediction')

    ax1.set_xlabel('Actual OD600 (normalized)')
    ax1.set_ylabel('Predicted OD600 (normalized)')
    ax1.set_title(f'{model_name}')
    ax1.legend()
    ax1.grid(True, alpha=0.3)

    # Add metrics text
    textstr = f"R² = {metrics['r2']:.3f}\nRMSE = {metrics['rmse']:.3f}\nMAE = {metrics['mae']:.3f}"
    ax1.text(0.05, 0.95, textstr, transform=ax1.transAxes,
             verticalalignment='top', bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))

    # Residual histogram
    residuals = y_true - y_pred
    ax2.hist(residuals, bins=20, edgecolor='black', alpha=0.7)
    ax2.axvline(0, color='red', linestyle='--', linewidth=2)
    ax2.set_xlabel('Residuals')
    ax2.set_ylabel('Frequency')
    ax2.set_title('Residual Distribution')
    ax2.grid(True, alpha=0.3)

    plt.tight_layout()
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    plt.close()


def main(
    data_file: str,
    output_dir: str = "outputs/optimization/models"
) -> None:
    """
    Main function to fit all models and generate outputs.

    Args:
        data_file: Path to experimental data TSV
        output_dir: Directory to save outputs
    """
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    print(f"Loading experimental data from {data_file}...")
    X, y, feature_names, data = load_experimental_data(data_file)
    print(f"  Loaded {X.shape[0]} conditions with {X.shape[1]} variable ingredients")
    print(f"  Target range: [{y.min():.3f}, {y.max():.3f}]")
    print()

    # Fit Gaussian Process
    print("Fitting Gaussian Process model...")
    gp_model, gp_scores = fit_gaussian_process(X, y, n_cv_folds=10)
    print(f"  ✓ GP fitted (R² = {gp_scores['r2']:.3f} ± {gp_scores['r2_std']:.3f}, "
          f"RMSE = {gp_scores['rmse']:.3f} ± {gp_scores['rmse_std']:.3f})")

    # Fit Polynomial
    print("Fitting Polynomial Response Surface (degree=2)...")
    poly_model, poly_scores = fit_polynomial_response(X, y, degree=2, n_cv_folds=10)
    print(f"  ✓ Polynomial fitted (R² = {poly_scores['r2']:.3f} ± {poly_scores['r2_std']:.3f}, "
          f"RMSE = {poly_scores['rmse']:.3f} ± {poly_scores['rmse_std']:.3f})")

    # Fit Random Forest
    print("Fitting Random Forest model...")
    rf_model, rf_scores = fit_random_forest(X, y, n_estimators=100, n_cv_folds=10)
    print(f"  ✓ RF fitted (R² = {rf_scores['r2']:.3f} ± {rf_scores['r2_std']:.3f}, "
          f"RMSE = {rf_scores['rmse']:.3f} ± {rf_scores['rmse_std']:.3f})")
    print()

    # Save models
    print("Saving models...")
    save_model(gp_model, output_path / "gp_growth_model.pkl", gp_scores)
    save_model(poly_model, output_path / "polynomial_growth_model.pkl", poly_scores)
    save_model(rf_model, output_path / "rf_growth_model.pkl", rf_scores)
    print(f"  ✓ Models saved to {output_path}/")
    print()

    # Compare models
    print("Comparing models on training set...")
    models = {
        'Gaussian Process': gp_model,
        'Polynomial (deg=2)': poly_model,
        'Random Forest': rf_model
    }
    comparison_df = compare_models(models, X, y)
    comparison_df.to_csv(output_path / "model_comparison.tsv", sep='\t')
    print(comparison_df)
    print()

    # Plot predicted vs actual for each model
    print("Generating diagnostic plots...")
    scores_map = {
        'Gaussian Process': gp_scores,
        'Polynomial (deg=2)': poly_scores,
        'Random Forest': rf_scores
    }

    for name, model in models.items():
        if isinstance(model, GaussianProcessRegressor) and hasattr(model, 'scaler_'):
            X_scaled = model.scaler_.transform(X)
            y_pred = model.predict(X_scaled)
        else:
            y_pred = model.predict(X)

        # Use cross-validation scores for plot
        plot_metrics = scores_map[name]

        # Create safe filename
        plot_name = name.replace(' ', '_').replace('(', '').replace(')', '').replace('=', '')
        output_file = output_path / f"predicted_vs_actual_{plot_name}.pdf"
        plot_predicted_vs_actual(y, y_pred, name, plot_metrics, output_file)

    print(f"  ✓ Diagnostic plots saved to {output_path}/")
    print()
    print("✅ Response surface modeling complete!")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Fit response surface models to growth data"
    )
    parser.add_argument(
        "data_file",
        type=str,
        help="Path to experimental data (replicate_statistics.tsv)"
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default="outputs/optimization/models",
        help="Output directory for models and plots"
    )

    args = parser.parse_args()
    main(args.data_file, args.output_dir)
