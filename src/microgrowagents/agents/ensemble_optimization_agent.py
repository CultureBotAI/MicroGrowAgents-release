"""
Ensemble Optimization Agent for Growth Conditions.

Combines multiple response surface models (GP, Polynomial, RF) into an ensemble
to make robust predictions and suggest next experimental conditions.

The ensemble approach:
1. Trains multiple models on experimental data
2. Combines predictions using weighted averaging based on model performance
3. Quantifies uncertainty across models (ensemble variance)
4. Uses ensemble predictions for multi-objective optimization
"""

from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple
import numpy as np
import pandas as pd
import pickle
from dataclasses import dataclass

from microgrowagents._optional import import_optional


@dataclass
class EnsembleOptimizationResult:
    """Results from ensemble optimization."""

    # Model performance
    model_scores: Dict[str, Dict[str, float]]  # {model_name: {metric: value}}
    best_model_name: str
    ensemble_weights: Dict[str, float]  # {model_name: weight}

    # Predictions
    ensemble_predictions: np.ndarray  # (n_samples,) ensemble mean
    prediction_uncertainty: np.ndarray  # (n_samples,) ensemble std
    individual_predictions: Dict[str, np.ndarray]  # {model_name: predictions}

    # Suggested experiments
    suggested_conditions: pd.DataFrame  # Next experimental round
    acquisition_scores: np.ndarray  # Scores for each suggestion
    optimization_strategy: str  # Strategy used
    n_suggestions: int

    # Metadata
    n_training_points: int
    feature_names: List[str]
    target_name: str

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'model_scores': self.model_scores,
            'best_model_name': self.best_model_name,
            'ensemble_weights': self.ensemble_weights,
            'n_suggestions': self.n_suggestions,
            'optimization_strategy': self.optimization_strategy,
            'n_training_points': self.n_training_points,
            'feature_names': self.feature_names,
            'target_name': self.target_name,
        }


class EnsembleOptimizationAgent:
    """
    Agent that combines multiple models for robust growth optimization.

    This agent implements an ensemble approach where predictions from
    Gaussian Process, Polynomial, and Random Forest models are combined
    to provide more robust predictions and uncertainty estimates.

    Ensemble prediction: weighted average of individual models
    Ensemble uncertainty: variance across model predictions

    Example:
        >>> agent = EnsembleOptimizationAgent()
        >>> result = agent.execute(
        ...     experimental_data_path="outputs/experimental_analysis/replicate_statistics.tsv",
        ...     output_dir="outputs/optimization",
        ...     strategy="hybrid",
        ...     n_suggestions=69
        ... )
        >>> result['status']
        'success'
        >>> 'ensemble_predictions' in result
        True
    """

    def __init__(self, verbose: bool = True):
        """
        Initialize the agent.

        Args:
            verbose: Whether to print progress messages
        """
        self.verbose = verbose
        self.models: Dict[str, Any] = {}
        self.model_scores: Dict[str, Dict[str, float]] = {}
        self.ensemble_weights: Dict[str, float] = {}

    def _log(self, message: str) -> None:
        """Print message if verbose mode enabled."""
        if self.verbose:
            print(message)

    def load_models(
        self,
        model_dir: Path | str
    ) -> None:
        """
        Load trained models from directory.

        Args:
            model_dir: Directory containing model pickle files
        """
        model_dir = Path(model_dir)

        # Load GP model
        gp_path = model_dir / "gp_growth_model.pkl"
        if gp_path.exists():
            with open(gp_path, 'rb') as f:
                data = pickle.load(f)
                self.models['GP'] = data['model']
                self.model_scores['GP'] = data.get('cv_scores', {})

        # Load Polynomial model
        poly_path = model_dir / "polynomial_growth_model.pkl"
        if poly_path.exists():
            with open(poly_path, 'rb') as f:
                data = pickle.load(f)
                self.models['Polynomial'] = data['model']
                self.model_scores['Polynomial'] = data.get('cv_scores', {})

        # Load Random Forest model
        rf_path = model_dir / "rf_growth_model.pkl"
        if rf_path.exists():
            with open(rf_path, 'rb') as f:
                data = pickle.load(f)
                self.models['RF'] = data['model']
                self.model_scores['RF'] = data.get('cv_scores', {})

        self._log(f"Loaded {len(self.models)} models: {list(self.models.keys())}")

    def compute_ensemble_weights(
        self,
        method: str = "r2"
    ) -> Dict[str, float]:
        """
        Compute ensemble weights based on model performance.

        Args:
            method: Weighting method ("r2", "rmse", "uniform")

        Returns:
            weights: Dictionary of normalized weights

        Example:
            >>> agent = EnsembleOptimizationAgent(verbose=False)
            >>> agent.model_scores = {
            ...     'GP': {'r2': 0.8, 'rmse': 0.1},
            ...     'RF': {'r2': 0.7, 'rmse': 0.15}
            ... }
            >>> weights = agent.compute_ensemble_weights(method="uniform")
            >>> abs(sum(weights.values()) - 1.0) < 1e-6
            True
        """
        if method == "uniform":
            # Equal weights
            n = len(self.models)
            weights = {name: 1.0 / n for name in self.models.keys()}

        elif method == "r2":
            # Weight by R² score (higher is better)
            r2_scores = {
                name: scores.get('r2', 0.0)
                for name, scores in self.model_scores.items()
            }

            # Ensure non-negative
            min_r2 = min(r2_scores.values())
            if min_r2 < 0:
                r2_scores = {name: score - min_r2 + 0.1
                             for name, score in r2_scores.items()}

            total = sum(r2_scores.values())
            if total > 0:
                weights = {name: score / total for name, score in r2_scores.items()}
            else:
                # Fallback to uniform if all scores are 0
                n = len(self.models)
                weights = {name: 1.0 / n for name in self.models.keys()}

        elif method == "rmse":
            # Weight by inverse RMSE (lower RMSE = higher weight)
            rmse_scores = {
                name: scores.get('rmse', 1.0)
                for name, scores in self.model_scores.items()
            }

            inv_rmse = {name: 1.0 / (score + 1e-6) for name, score in rmse_scores.items()}
            total = sum(inv_rmse.values())
            weights = {name: score / total for name, score in inv_rmse.items()}

        else:
            raise ValueError(f"Unknown weighting method: {method}")

        self.ensemble_weights = weights
        return weights

    def predict_ensemble(
        self,
        X: np.ndarray,
        return_uncertainty: bool = True
    ) -> Tuple[np.ndarray, Optional[np.ndarray], Dict[str, np.ndarray]]:
        """
        Make ensemble predictions.

        Args:
            X: Feature matrix (n_samples, n_features)
            return_uncertainty: Whether to return ensemble uncertainty

        Returns:
            ensemble_pred: Weighted average predictions
            ensemble_std: Standard deviation across models (if return_uncertainty)
            individual_preds: Dictionary of individual model predictions

        Example:
            >>> agent = EnsembleOptimizationAgent(verbose=False)
            >>> from sklearn.linear_model import LinearRegression
            >>> X_train = np.random.rand(20, 6)
            >>> y_train = np.random.rand(20)
            >>> agent.models = {
            ...     'model1': LinearRegression().fit(X_train, y_train),
            ...     'model2': LinearRegression().fit(X_train, y_train)
            ... }
            >>> agent.ensemble_weights = {'model1': 0.5, 'model2': 0.5}
            >>> X_test = np.random.rand(5, 6)
            >>> pred, std, individual = agent.predict_ensemble(X_test)
            >>> pred.shape
            (5,)
            >>> std.shape
            (5,)
        """
        gaussian_process = import_optional("sklearn.gaussian_process", "analysis")
        gaussian_process_regressor = gaussian_process.GaussianProcessRegressor

        if not self.ensemble_weights:
            self.compute_ensemble_weights()

        individual_preds = {}

        # Get predictions from each model
        for name, model in self.models.items():
            # Handle GP with scaler
            if isinstance(model, gaussian_process_regressor):
                if hasattr(model, 'scaler_'):
                    X_scaled = model.scaler_.transform(X)
                    pred = model.predict(X_scaled)
                else:
                    pred = model.predict(X)
            else:
                pred = model.predict(X)

            individual_preds[name] = pred

        # Compute weighted average
        ensemble_pred = np.zeros(X.shape[0])
        for name, pred in individual_preds.items():
            weight = self.ensemble_weights.get(name, 0.0)
            ensemble_pred += weight * pred

        # Compute ensemble uncertainty (variance across models)
        ensemble_std = None
        if return_uncertainty:
            # Stack predictions and compute std
            pred_array = np.array([pred for pred in individual_preds.values()])
            ensemble_std = np.std(pred_array, axis=0)

        return ensemble_pred, ensemble_std, individual_preds

    def execute(
        self,
        experimental_data_path: str,
        output_dir: str = "outputs/optimization",
        strategy: str = "hybrid",
        n_suggestions: int = 69,
        weighting_method: str = "r2",
        train_models: bool = True
    ) -> Dict[str, Any]:
        """
        Execute full ensemble optimization workflow.

        Args:
            experimental_data_path: Path to replicate_statistics.tsv
            output_dir: Directory for outputs
            strategy: Optimization strategy (hybrid, BO, local, uncertainty)
            n_suggestions: Number of experimental conditions to suggest
            weighting_method: Method for ensemble weighting (r2, rmse, uniform)
            train_models: Whether to train models (True) or load existing (False)

        Returns:
            result: Dictionary with status, paths, and metrics

        Example:
            >>> # This would require actual experimental data
            >>> # agent = EnsembleOptimizationAgent()
            >>> # result = agent.execute("path/to/data.tsv")
            >>> # assert result['status'] == 'success'
            pass
        """
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        self._log("=" * 60)
        self._log("ENSEMBLE OPTIMIZATION AGENT")
        self._log("=" * 60)
        self._log(f"Experimental data: {experimental_data_path}")
        self._log(f"Output directory: {output_dir}")
        self._log(f"Strategy: {strategy}")
        self._log(f"Number of suggestions: {n_suggestions}")
        self._log("")

        # Step 1: Train or load models
        if train_models:
            self._log("Step 1: Training response surface models...")
            from scripts.model_growth_response import main as train_models_main

            models_dir = output_path / "models"
            train_models_main(
                data_file=experimental_data_path,
                output_dir=str(models_dir)
            )
            self.load_models(models_dir)
        else:
            self._log("Step 1: Loading pre-trained models...")
            models_dir = output_path / "models"
            self.load_models(models_dir)

        self._log("")

        # Step 2: Compute ensemble weights
        self._log(f"Step 2: Computing ensemble weights (method: {weighting_method})...")
        self.compute_ensemble_weights(method=weighting_method)

        self._log("  Model weights:")
        for name, weight in self.ensemble_weights.items():
            r2 = self.model_scores[name].get('r2', 0.0)
            self._log(f"    {name}: {weight:.3f} (R² = {r2:.3f})")
        self._log("")

        # Step 3: Make ensemble predictions on training data
        self._log("Step 3: Making ensemble predictions...")
        from scripts.model_growth_response import load_experimental_data

        X, y, feature_names, data = load_experimental_data(experimental_data_path)

        ensemble_pred, ensemble_std, individual_preds = self.predict_ensemble(
            X, return_uncertainty=True
        )
        if ensemble_std is None:
            raise RuntimeError("Ensemble uncertainty was requested but not calculated")

        # Evaluate ensemble performance
        from sklearn.metrics import r2_score, mean_squared_error, mean_absolute_error

        ensemble_r2 = r2_score(y, ensemble_pred)
        ensemble_rmse = np.sqrt(mean_squared_error(y, ensemble_pred))
        ensemble_mae = mean_absolute_error(y, ensemble_pred)

        self._log("  Ensemble performance:")
        self._log(f"    R² = {ensemble_r2:.3f}")
        self._log(f"    RMSE = {ensemble_rmse:.3f}")
        self._log(f"    MAE = {ensemble_mae:.3f}")
        self._log("")

        # Step 4: Suggest next experiments using best model (GP) for acquisition function
        # but ensemble for evaluation
        self._log(f"Step 4: Suggesting next experiments (strategy: {strategy})...")

        # Import suggestion functions
        from scripts.suggest_next_experiments import (
            hybrid_design,
            apply_constraints
        )

        # Use GP model for acquisition function (has uncertainty quantification)
        gp_model = self.models.get('GP')

        if gp_model is None:
            return {
                'status': 'error',
                'message': 'GP model required for experiment suggestion'
            }

        # Get ingredient bounds from data
        bounds = np.array([
            [X[:, i].min(), X[:, i].max()]
            for i in range(X.shape[1])
        ])

        # Find best observed condition (by actual OD600, not predictions!)
        best_idx = np.argmax(y)
        best_observed_x = X[best_idx]
        best_observed_y = y[best_idx]
        best_condition_id = data.iloc[best_idx]['Condition_ID']

        self._log(f"  Best observed condition: {best_condition_id} (OD600 = {best_observed_y:.4f})")
        self._log("")

        # Generate suggestions using hybrid strategy
        # NOTE: Use local_search instead of BO because GP severely underpredicts (R² = -1.8)
        if strategy == "hybrid":
            suggested_X = hybrid_design(
                gp_model=gp_model,
                n_total=n_suggestions,
                strategy_weights={
                    "local_search": 0.70,  # Direct perturbation around best (replaces BO)
                    "uncertainty": 0.15,
                    "space_filling": 0.15
                },
                bounds=bounds,
                best_observed_x=best_observed_x
            )
        else:
            # For other strategies, import and use appropriate function
            self._log(f"  Warning: Strategy '{strategy}' not fully implemented, using hybrid")
            suggested_X = hybrid_design(
                gp_model=gp_model,
                n_total=n_suggestions,
                strategy_weights={"BO": 0.5, "uncertainty": 0.25, "space_filling": 0.25},
                bounds=bounds
            )

        # Apply constraints
        suggested_X = apply_constraints(
            candidates=suggested_X,
            feature_names=feature_names,
            osmolarity_max=800.0,
            cn_ratio_range=(2, 100)
        )

        self._log(f"  Generated {len(suggested_X)} candidate conditions")
        self._log("")

        # Step 5: Evaluate suggestions with ensemble
        self._log("Step 5: Evaluating suggestions with ensemble...")

        suggested_pred, suggested_std, _ = self.predict_ensemble(
            suggested_X, return_uncertainty=True
        )

        # Create suggestions DataFrame
        suggestions_df = pd.DataFrame(
            suggested_X,
            columns=feature_names
        )
        suggestions_df['predicted_OD600'] = suggested_pred
        suggestions_df['ensemble_uncertainty'] = suggested_std
        suggestions_df['condition_id'] = [
            f'MPOB_v12_{i:03d}' for i in range(1, len(suggestions_df) + 1)
        ]

        # Reorder columns
        suggestions_df = suggestions_df[
            ['condition_id'] + feature_names +
            ['predicted_OD600', 'ensemble_uncertainty']
        ]

        # Save suggestions
        suggestions_path = output_path / "next_experiments_v12_ensemble.csv"
        suggestions_df.to_csv(suggestions_path, index=False)

        self._log(f"  Saved suggestions to {suggestions_path}")
        self._log("  Top 5 candidates by predicted OD600:")
        top5 = suggestions_df.nlargest(5, 'predicted_OD600')
        for idx, row in top5.iterrows():
            self._log(f"    {row['condition_id']}: OD600 = {row['predicted_OD600']:.3f} ± {row['ensemble_uncertainty']:.3f}")
        self._log("")

        # Create result object
        result_obj = EnsembleOptimizationResult(
            model_scores=self.model_scores,
            best_model_name=max(self.model_scores.items(),
                                 key=lambda x: x[1].get('r2', 0))[0],
            ensemble_weights=self.ensemble_weights,
            ensemble_predictions=ensemble_pred,
            prediction_uncertainty=ensemble_std,
            individual_predictions=individual_preds,
            suggested_conditions=suggestions_df,
            acquisition_scores=suggested_pred,  # Using predicted OD600 as acquisition
            optimization_strategy=strategy,
            n_suggestions=n_suggestions,
            n_training_points=X.shape[0],
            feature_names=feature_names,
            target_name='max_OD600_norm'
        )

        # Save result object
        result_path = output_path / "ensemble_optimization_result.pkl"
        with open(result_path, 'wb') as f:
            pickle.dump(result_obj, f)

        self._log("=" * 60)
        self._log("✅ ENSEMBLE OPTIMIZATION COMPLETE")
        self._log("=" * 60)
        self._log("")

        return {
            'status': 'success',
            'output_dir': str(output_path),
            'models_dir': str(output_path / "models"),
            'suggestions_file': str(suggestions_path),
            'result_file': str(result_path),
            'ensemble_performance': {
                'r2': float(ensemble_r2),
                'rmse': float(ensemble_rmse),
                'mae': float(ensemble_mae)
            },
            'n_suggestions': n_suggestions,
            'strategy': strategy,
            'model_weights': self.ensemble_weights,
            'result_object': result_obj
        }


# Example usage
if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python -m microgrowagents.agents.ensemble_optimization_agent <data_file>")
        sys.exit(1)

    agent = EnsembleOptimizationAgent(verbose=True)
    result = agent.execute(
        experimental_data_path=sys.argv[1],
        output_dir="outputs/optimization",
        strategy="hybrid",
        n_suggestions=69
    )

    if result['status'] == 'success':
        print(f"\nResults saved to: {result['output_dir']}")
    else:
        print(f"\nError: {result.get('message', 'Unknown error')}")
        sys.exit(1)
