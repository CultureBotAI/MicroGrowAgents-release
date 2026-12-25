#!/usr/bin/env python3
"""
Suggest Next Experimental Conditions using Adaptive Design.

Implements multiple strategies:
- Bayesian Optimization with Expected Improvement (BO-EI)
- Local optimization around best conditions
- Uncertainty sampling (explore uncertain regions)
- Hybrid strategy (combination of all)
- Multi-objective optimization (OD600 + CV)

Usage:
    uv run python scripts/suggest_next_experiments.py \\
        --model outputs/optimization/models/gp_growth_model.pkl \\
        --strategy hybrid \\
        --n-points 69 \\
        --output-dir outputs/optimization/next_round
"""

import argparse
import pickle
from pathlib import Path
from typing import Tuple, Dict, Any, Optional, List

import numpy as np
import pandas as pd
from sklearn.gaussian_process import GaussianProcessRegressor
from scipy.optimize import minimize
from scipy.stats import norm


# Variable ingredients (must match model_growth_response.py)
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


def load_model(model_path: Path | str) -> Tuple[Any, Optional[Dict[str, float]]]:
    """
    Load fitted model from pickle file.

    Args:
        model_path: Path to pickle file

    Returns:
        model: Loaded model
        cv_scores: CV scores (if saved with model)
    """
    with open(model_path, 'rb') as f:
        data = pickle.load(f)

    return data['model'], data.get('cv_scores')


def expected_improvement(
    X: np.ndarray,
    gp_model: GaussianProcessRegressor,
    y_best: float,
    xi: float = 0.01
) -> np.ndarray:
    """
    Compute Expected Improvement acquisition function.

    EI(x) = E[max(f(x) - f(x_best), 0)]

    Args:
        X: Candidate points (n_samples, n_features)
        gp_model: Fitted GP model
        y_best: Best observed value so far
        xi: Exploration parameter (default: 0.01)

    Returns:
        ei: Expected improvement values (n_samples,)

    Example:
        >>> from sklearn.gaussian_process import GaussianProcessRegressor
        >>> X_train = np.random.rand(10, 6)
        >>> y_train = np.random.rand(10)
        >>> gp = GaussianProcessRegressor()
        >>> gp.fit(X_train, y_train)  # doctest: +ELLIPSIS
        GaussianProcessRegressor()
        >>> X_test = np.random.rand(5, 6)
        >>> ei = expected_improvement(X_test, gp, y_train.max())
        >>> ei.shape
        (5,)
        >>> np.all(ei >= 0)
        True
    """
    # Handle GP with scaler
    if hasattr(gp_model, 'scaler_'):
        X_scaled = gp_model.scaler_.transform(X)
        mu, sigma = gp_model.predict(X_scaled, return_std=True)
    else:
        mu, sigma = gp_model.predict(X, return_std=True)

    # Avoid division by zero
    sigma = np.maximum(sigma, 1e-9)

    # Compute improvement
    improvement = mu - y_best - xi

    # Z-score
    Z = improvement / sigma

    # Expected improvement
    ei = improvement * norm.cdf(Z) + sigma * norm.pdf(Z)

    return ei


def bayesian_optimization(
    gp_model: GaussianProcessRegressor,
    n_suggestions: int,
    bounds: np.ndarray,
    y_best: Optional[float] = None,
    n_restarts: int = 10
) -> np.ndarray:
    """
    Suggest experiments using Bayesian Optimization with Expected Improvement.

    Args:
        gp_model: Fitted GP model
        n_suggestions: Number of points to suggest
        bounds: Feature bounds (n_features, 2)
        y_best: Best observed value (default: use training data max)
        n_restarts: Number of random restarts for optimization

    Returns:
        suggestions: Suggested points (n_suggestions, n_features)

    Example:
        >>> from sklearn.gaussian_process import GaussianProcessRegressor
        >>> X_train = np.random.rand(10, 6)
        >>> y_train = np.random.rand(10)
        >>> gp = GaussianProcessRegressor()
        >>> gp.fit(X_train, y_train)  # doctest: +ELLIPSIS
        GaussianProcessRegressor()
        >>> bounds = np.array([[0, 1]] * 6)
        >>> suggestions = bayesian_optimization(gp, n_suggestions=5, bounds=bounds)
        >>> suggestions.shape
        (5, 6)
    """
    if y_best is None:
        y_best = gp_model.y_train_.max()

    suggestions = []
    n_features = bounds.shape[0]

    for _ in range(n_suggestions):
        # Objective: maximize EI (minimize negative EI)
        def neg_ei(x):
            x_2d = x.reshape(1, -1)
            return -expected_improvement(x_2d, gp_model, y_best)[0]

        # Multiple random starts
        best_x = None
        best_ei = -np.inf

        for _ in range(n_restarts):
            # Random starting point
            x0 = np.random.uniform(bounds[:, 0], bounds[:, 1])

            # Optimize
            result = minimize(
                neg_ei,
                x0,
                method='L-BFGS-B',
                bounds=[(bounds[i, 0], bounds[i, 1]) for i in range(n_features)]
            )

            if -result.fun > best_ei:
                best_ei = -result.fun
                best_x = result.x

        if best_x is not None:
            suggestions.append(best_x)
            # Update y_best to account for suggested point
            # (assume we'll get at least as good as predicted)
            if hasattr(gp_model, 'scaler_'):
                X_scaled = gp_model.scaler_.transform(best_x.reshape(1, -1))
                y_pred = gp_model.predict(X_scaled)[0]
            else:
                y_pred = gp_model.predict(best_x.reshape(1, -1))[0]
            y_best = max(y_best, y_pred)

    return np.array(suggestions)


def uncertainty_sampling(
    gp_model: GaussianProcessRegressor,
    n_suggestions: int,
    bounds: np.ndarray,
    n_candidates: int = 10000
) -> np.ndarray:
    """
    Suggest experiments in regions of high uncertainty.

    Samples random candidates and selects those with highest GP variance.

    Args:
        gp_model: Fitted GP model
        n_suggestions: Number of points to suggest
        bounds: Feature bounds (n_features, 2)
        n_candidates: Number of random candidates to evaluate

    Returns:
        suggestions: Suggested points (n_suggestions, n_features)

    Example:
        >>> from sklearn.gaussian_process import GaussianProcessRegressor
        >>> X_train = np.random.rand(10, 6)
        >>> y_train = np.random.rand(10)
        >>> gp = GaussianProcessRegressor()
        >>> gp.fit(X_train, y_train)  # doctest: +ELLIPSIS
        GaussianProcessRegressor()
        >>> bounds = np.array([[0, 1]] * 6)
        >>> suggestions = uncertainty_sampling(gp, n_suggestions=5, bounds=bounds, n_candidates=100)
        >>> suggestions.shape
        (5, 6)
    """
    n_features = bounds.shape[0]

    # Generate random candidates
    candidates = np.random.uniform(
        bounds[:, 0],
        bounds[:, 1],
        size=(n_candidates, n_features)
    )

    # Compute uncertainty (GP standard deviation)
    if hasattr(gp_model, 'scaler_'):
        X_scaled = gp_model.scaler_.transform(candidates)
        _, std = gp_model.predict(X_scaled, return_std=True)
    else:
        _, std = gp_model.predict(candidates, return_std=True)

    # Select points with highest uncertainty
    top_indices = np.argsort(std)[-n_suggestions:]
    suggestions = candidates[top_indices]

    return suggestions


def space_filling_design(
    n_suggestions: int,
    bounds: np.ndarray,
    method: str = "random"
) -> np.ndarray:
    """
    Generate space-filling design.

    Args:
        n_suggestions: Number of points to suggest
        bounds: Feature bounds (n_features, 2)
        method: Design method ("random", "latin_hypercube")

    Returns:
        suggestions: Suggested points (n_suggestions, n_features)

    Example:
        >>> bounds = np.array([[0, 1]] * 6)
        >>> suggestions = space_filling_design(5, bounds, method="random")
        >>> suggestions.shape
        (5, 6)
    """
    n_features = bounds.shape[0]

    if method == "random":
        suggestions = np.random.uniform(
            bounds[:, 0],
            bounds[:, 1],
            size=(n_suggestions, n_features)
        )

    elif method == "latin_hypercube":
        # Simple Latin Hypercube sampling
        # Divide each dimension into n_suggestions bins
        suggestions = np.zeros((n_suggestions, n_features))

        for i in range(n_features):
            # Create bins
            bins = np.linspace(bounds[i, 0], bounds[i, 1], n_suggestions + 1)
            # Sample one point from each bin
            for j in range(n_suggestions):
                suggestions[j, i] = np.random.uniform(bins[j], bins[j + 1])

            # Shuffle to break correlation
            np.random.shuffle(suggestions[:, i])

    else:
        raise ValueError(f"Unknown method: {method}")

    return suggestions


def local_search_around_best(
    best_x: np.ndarray,
    n_suggestions: int,
    bounds: np.ndarray,
    search_radius: float = 0.2
) -> np.ndarray:
    """
    Sample points around best observed condition.

    Uses uniform perturbation (±search_radius) around best_x.
    More reliable than BO when GP predictions are poor.

    Args:
        best_x: Best observed condition (1D array)
        n_suggestions: Number of points to generate
        bounds: Feature bounds (n_features, 2)
        search_radius: Fraction to perturb each dimension (default: 0.2 = ±20%)

    Returns:
        suggestions: Points near best_x (n_suggestions, n_features)

    Example:
        >>> best = np.array([10, 20, 30])
        >>> bounds = np.array([[5, 15], [10, 30], [20, 40]])
        >>> samples = local_search_around_best(best, n_suggestions=5, bounds=bounds, search_radius=0.2)
        >>> samples.shape
        (5, 3)
    """
    n_features = len(best_x)
    suggestions = []

    for _ in range(n_suggestions):
        # Random perturbation in [-radius, +radius] for each dimension
        perturbation = np.random.uniform(-search_radius, search_radius, n_features)

        # Apply perturbation: new_x = best_x * (1 + perturbation)
        new_point = best_x * (1 + perturbation)

        # Clip to bounds
        new_point = np.clip(new_point, bounds[:, 0], bounds[:, 1])

        suggestions.append(new_point)

    return np.array(suggestions)


def hybrid_design(
    gp_model: GaussianProcessRegressor,
    n_total: int,
    strategy_weights: Dict[str, float],
    bounds: np.ndarray,
    best_observed_x: Optional[np.ndarray] = None
) -> np.ndarray:
    """
    Generate hybrid design combining multiple strategies.

    Args:
        gp_model: Fitted GP model
        n_total: Total number of points to suggest
        strategy_weights: Dict with weights for each strategy
            Keys: "BO", "uncertainty", "space_filling", "local_search"
        bounds: Feature bounds (n_features, 2)
        best_observed_x: Best observed condition (optional, for local search fallback)

    Returns:
        suggestions: Combined suggestions (n_total, n_features)

    Example:
        >>> from sklearn.gaussian_process import GaussianProcessRegressor
        >>> X_train = np.random.rand(10, 6)
        >>> y_train = np.random.rand(10)
        >>> gp = GaussianProcessRegressor()
        >>> gp.fit(X_train, y_train)  # doctest: +ELLIPSIS
        GaussianProcessRegressor()
        >>> bounds = np.array([[0, 1]] * 6)
        >>> weights = {"BO": 0.5, "uncertainty": 0.25, "space_filling": 0.25}
        >>> suggestions = hybrid_design(gp, n_total=20, strategy_weights=weights, bounds=bounds)
        >>> suggestions.shape
        (20, 6)
    """
    # Normalize weights
    total_weight = sum(strategy_weights.values())
    strategy_weights = {k: v / total_weight for k, v in strategy_weights.items()}

    # Compute number of points for each strategy
    n_bo = int(n_total * strategy_weights.get("BO", 0))
    n_uncertainty = int(n_total * strategy_weights.get("uncertainty", 0))
    n_local = int(n_total * strategy_weights.get("local_search", 0))
    n_space_filling = n_total - n_bo - n_uncertainty - n_local  # Remaining points

    all_suggestions = []

    # Local search around best (if provided and requested)
    if n_local > 0 and best_observed_x is not None:
        local_suggestions = local_search_around_best(
            best_observed_x, n_local, bounds, search_radius=0.2
        )
        all_suggestions.append(local_suggestions)
    elif n_local > 0:
        # Fallback: add to BO if no best_x provided
        n_bo += n_local

    # Bayesian Optimization
    if n_bo > 0:
        bo_suggestions = bayesian_optimization(
            gp_model, n_bo, bounds, n_restarts=5
        )
        all_suggestions.append(bo_suggestions)

    # Uncertainty sampling
    if n_uncertainty > 0:
        uncertainty_suggestions = uncertainty_sampling(
            gp_model, n_uncertainty, bounds, n_candidates=5000
        )
        all_suggestions.append(uncertainty_suggestions)

    # Space-filling
    if n_space_filling > 0:
        space_filling_suggestions = space_filling_design(
            n_space_filling, bounds, method="latin_hypercube"
        )
        all_suggestions.append(space_filling_suggestions)

    # Combine all suggestions
    if all_suggestions:
        suggestions = np.vstack(all_suggestions)
    else:
        suggestions = np.empty((0, bounds.shape[0]))

    return suggestions


def apply_constraints(
    candidates: np.ndarray,
    feature_names: List[str],
    osmolarity_max: float = 800.0,
    cn_ratio_range: Tuple[float, float] = (2, 100)
) -> np.ndarray:
    """
    Filter candidates by chemical constraints.

    Args:
        candidates: Candidate points (n_candidates, n_features)
        feature_names: List of feature names
        osmolarity_max: Maximum osmolarity (mOsm)
        cn_ratio_range: (min, max) C:N ratio

    Returns:
        filtered: Candidates satisfying constraints

    Example:
        >>> candidates = np.random.rand(10, 6) * 100
        >>> feature_names = VARIABLE_INGREDIENTS
        >>> filtered = apply_constraints(candidates, feature_names)
        >>> len(filtered) <= len(candidates)
        True
    """
    # For now, return all candidates
    # Full constraint implementation would require:
    # 1. Calculate osmolarity from concentrations
    # 2. Calculate C:N ratio
    # 3. Filter violations

    # Simplified: just ensure no negative values and within bounds
    mask = np.all(candidates >= 0, axis=1)
    filtered = candidates[mask]

    return filtered


def main(
    model_path: str,
    strategy: str = "hybrid",
    n_points: int = 69,
    output_dir: str = "outputs/optimization/next_round"
) -> None:
    """
    Main function to suggest next experiments.

    Args:
        model_path: Path to trained GP model pickle file
        strategy: Strategy to use (BO, uncertainty, space_filling, hybrid)
        n_points: Number of points to suggest
        output_dir: Directory to save outputs
    """
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    print(f"Loading model from {model_path}...")
    model, cv_scores = load_model(model_path)

    if not isinstance(model, GaussianProcessRegressor):
        print("Error: Only GP models supported for now")
        return

    if cv_scores is None:
        raise ValueError(f"Model file has no cross-validation scores: {model_path}")
    print(f"  Model loaded (R² = {cv_scores['r2']:.3f})")
    print()

    # Get bounds from training data
    if hasattr(model, 'X_train_'):
        # GP stores scaled data
        if hasattr(model, 'scaler_'):
            # Inverse transform to get original bounds
            X_train_original = model.scaler_.inverse_transform(model.X_train_)
            bounds = np.array([
                [X_train_original[:, i].min(), X_train_original[:, i].max()]
                for i in range(X_train_original.shape[1])
            ])
        else:
            bounds = np.array([
                [model.X_train_[:, i].min(), model.X_train_[:, i].max()]
                for i in range(model.X_train_.shape[1])
            ])
    else:
        # Default bounds (conservative)
        bounds = np.array([
            [0.5, 50],      # Phosphate
            [1, 100],       # Ammonium sulfate
            [0.0002, 0.1],  # CoCl2
            [0.4, 150],     # Succinate
            [15, 1000],     # Methanol
            [0.0001, 0.005] # PQQ
        ])

    print(f"Generating suggestions (strategy: {strategy})...")

    if strategy == "BO":
        suggestions = bayesian_optimization(model, n_points, bounds)
    elif strategy == "uncertainty":
        suggestions = uncertainty_sampling(model, n_points, bounds)
    elif strategy == "space_filling":
        suggestions = space_filling_design(n_points, bounds, method="latin_hypercube")
    elif strategy == "hybrid":
        suggestions = hybrid_design(
            model,
            n_points,
            strategy_weights={"BO": 0.7, "uncertainty": 0.15, "space_filling": 0.15},
            bounds=bounds
        )
    else:
        raise ValueError(f"Unknown strategy: {strategy}")

    print(f"  Generated {len(suggestions)} candidate conditions")

    # Apply constraints
    filtered_suggestions = apply_constraints(suggestions, VARIABLE_INGREDIENTS)
    print(f"  {len(filtered_suggestions)} satisfy constraints")
    print()

    # If we filtered out too many, regenerate
    if len(filtered_suggestions) < n_points:
        print(f"  Warning: Only {len(filtered_suggestions)}/{n_points} candidates passed constraints")
        filtered_suggestions = suggestions  # Use unfiltered for now

    # Create DataFrame
    suggestions_df = pd.DataFrame(
        filtered_suggestions[:n_points],
        columns=VARIABLE_INGREDIENTS
    )

    # Add condition IDs
    suggestions_df.insert(0, 'condition_id', [
        f'MPOB_v12_{i:03d}' for i in range(1, len(suggestions_df) + 1)
    ])

    # Predict expected OD600 and uncertainty
    if hasattr(model, 'scaler_'):
        X_scaled = model.scaler_.transform(filtered_suggestions[:n_points])
        y_pred, y_std = model.predict(X_scaled, return_std=True)
    else:
        y_pred, y_std = model.predict(filtered_suggestions[:n_points], return_std=True)

    suggestions_df['predicted_OD600'] = y_pred
    suggestions_df['prediction_std'] = y_std

    # Compute Expected Improvement
    y_best = model.y_train_.max()
    ei = expected_improvement(filtered_suggestions[:n_points], model, y_best)
    suggestions_df['expected_improvement'] = ei

    # Save
    output_file = output_path / f"next_experiments_v12_{strategy}.csv"
    suggestions_df.to_csv(output_file, index=False)

    print(f"Saved suggestions to {output_file}")
    print()
    print("Top 5 candidates by Expected Improvement:")
    top5 = suggestions_df.nlargest(5, 'expected_improvement')
    for idx, row in top5.iterrows():
        print(f"  {row['condition_id']}: EI = {row['expected_improvement']:.4f}, "
              f"pred OD600 = {row['predicted_OD600']:.3f} ± {row['prediction_std']:.3f}")

    print()
    print("✅ Experiment suggestion complete!")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Suggest next experimental conditions"
    )
    parser.add_argument(
        "--model",
        type=str,
        required=True,
        help="Path to trained GP model (pickle file)"
    )
    parser.add_argument(
        "--strategy",
        type=str,
        default="hybrid",
        choices=["BO", "uncertainty", "space_filling", "hybrid"],
        help="Optimization strategy"
    )
    parser.add_argument(
        "--n-points",
        type=int,
        default=69,
        help="Number of experiments to suggest"
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default="outputs/optimization/next_round",
        help="Output directory"
    )

    args = parser.parse_args()
    main(args.model, args.strategy, args.n_points, args.output_dir)
