"""
Skill for optimizing growth conditions using ensemble modeling.

This skill orchestrates the complete optimization workflow:
1. Train multiple response surface models (GP, Polynomial, Random Forest)
2. Combine them into an ensemble with weighted predictions
3. Use ensemble to suggest next experimental round
4. Generate design files compatible with existing infrastructure
"""

from pathlib import Path
from typing import Dict, Any, Optional


def optimize_growth_conditions(
    experimental_data_path: str = "outputs/experimental_analysis/replicate_statistics.tsv",
    source_data_id: Optional[str] = None,
    output_dir: str = "outputs/optimization",
    strategy: str = "hybrid",
    n_suggestions: int = 69,
    weighting_method: str = "r2",
    train_models: bool = True
) -> Dict[str, Any]:
    """
    Optimize growth conditions using ensemble modeling.

    This function:
    1. Trains (or loads) multiple response surface models on experimental data
    2. Creates an ensemble with performance-weighted predictions
    3. Suggests next experimental conditions using Bayesian optimization
    4. Exports v12 design files for wet-lab implementation

    Args:
        experimental_data_path: Path to replicate_statistics.tsv with experimental results.
            If source_data_id is provided, this can be just the directory path.
        source_data_id: Source experimental data ID for file prefixing.
            If provided, will look for {source_data_id}_replicate_statistics.tsv
        output_dir: Directory for all outputs (models, suggestions, figures)
        strategy: Optimization strategy:
            - "hybrid" (recommended): 70% BO-EI + 15% uncertainty + 15% space-filling
              (Aggressive exploitation around best conditions)
            - "BO": Pure Bayesian optimization with Expected Improvement
            - "uncertainty": Sample high-uncertainty regions
            - "space_filling": Latin hypercube design
        n_suggestions: Number of experimental conditions to suggest (default: 69)
        weighting_method: How to weight ensemble models:
            - "r2": Weight by R² score (better models get higher weight)
            - "rmse": Weight by inverse RMSE
            - "uniform": Equal weights
        train_models: If True, train models from scratch; if False, load existing

    Returns:
        result: Dictionary containing:
            - status: "success" or "error"
            - output_dir: Path to output directory
            - suggestions_file: Path to CSV with suggested experiments
            - ensemble_performance: Dict with R², RMSE, MAE
            - model_weights: Dict with ensemble weights per model
            - n_suggestions: Number of conditions suggested

    Example:
        >>> # Run optimization on experimental data
        >>> result = optimize_growth_conditions(
        ...     experimental_data_path="outputs/experimental_analysis/replicate_statistics.tsv",
        ...     strategy="hybrid",
        ...     n_suggestions=69
        ... )  # doctest: +SKIP
        >>> result['status']  # doctest: +SKIP
        'success'
        >>> result['n_suggestions']  # doctest: +SKIP
        69

    Workflow:
        1. **Model Training**: Fits Gaussian Process, Polynomial (deg=2), and
           Random Forest models on experimental data (69 conditions × 6 ingredients)

        2. **Ensemble Weighting**: Computes performance-based weights using
           cross-validation R² scores

        3. **Ensemble Prediction**: Combines model predictions with weighted
           averaging; uncertainty = variance across models

        4. **Experiment Suggestion**: Uses GP model for acquisition function
           (Expected Improvement) but evaluates with full ensemble

        5. **Design Export**: Generates v12 design files compatible with
           MaxPro infrastructure and pipetting protocols

    Output Files:
        - models/gp_growth_model.pkl: Gaussian Process model
        - models/polynomial_growth_model.pkl: Polynomial model
        - models/rf_growth_model.pkl: Random Forest model
        - models/model_comparison.tsv: Performance comparison
        - next_experiments_v12_ensemble.csv: Suggested conditions
        - ensemble_optimization_result.pkl: Complete result object

    Performance Expectations:
        - Ensemble R² typically 0.7-0.9 on held-out data
        - GP provides best uncertainty quantification
        - Polynomial is most interpretable
        - RF is most robust to outliers
        - Ensemble reduces overfitting and improves generalization

    Next Steps After Running:
        1. Review suggested conditions in next_experiments_v12_ensemble.csv
        2. Check top candidates by predicted_OD600 and ensemble_uncertainty
        3. Generate pipetting protocols using existing infrastructure
        4. Run v12 experimental round
        5. Update model with new data and iterate

    Notes:
        - Requires at least 20 experimental conditions for reliable modeling
        - Works with negative OD600 values (baseline-subtracted)
        - Handles missing values via interpolation
        - Respects chemical constraints (osmolarity, C:N ratio)
    """
    from microgrowagents.agents.ensemble_optimization_agent import (
        EnsembleOptimizationAgent
    )
    from microgrowagents.utils.analysis_output_validator import (
        ExperimentalAnalysisValidator
    )

    # Handle source_data_id and construct proper file path
    data_path = Path(experimental_data_path)

    if source_data_id is not None:
        # Generate prefix from source_data_id
        validator = ExperimentalAnalysisValidator()
        prefix = validator.generate_output_prefix(source_data_id)

        # If experimental_data_path is a directory, construct full path with prefix
        if data_path.is_dir():
            data_path = data_path / f"{prefix}replicate_statistics.tsv"
        # If it's a file path without prefix, try adding prefix
        elif not data_path.name.startswith(prefix):
            data_path = data_path.parent / f"{prefix}{data_path.name}"

    # Verify file exists
    if not data_path.exists():
        # Try without prefix as fallback
        fallback_path = Path(experimental_data_path)
        if fallback_path.exists():
            data_path = fallback_path
        else:
            raise FileNotFoundError(
                f"Experimental data file not found: {data_path}\n"
                f"Also tried: {fallback_path}"
            )

    # Create agent
    agent = EnsembleOptimizationAgent(verbose=True)

    # Execute optimization
    result = agent.execute(
        experimental_data_path=str(data_path),
        output_dir=output_dir,
        strategy=strategy,
        n_suggestions=n_suggestions,
        weighting_method=weighting_method,
        train_models=train_models
    )

    # Add source_data_id to result for traceability
    result['source_data_id'] = source_data_id

    return result


# CLI interface for direct execution
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Optimize growth conditions using ensemble modeling"
    )
    parser.add_argument(
        "--data",
        type=str,
        default="outputs/experimental_analysis/replicate_statistics.tsv",
        help="Path to experimental data (directory or file)"
    )
    parser.add_argument(
        "--source-data-id",
        type=str,
        default=None,
        help="Source experimental data ID for prefixed file naming"
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default="outputs/optimization",
        help="Output directory"
    )
    parser.add_argument(
        "--strategy",
        type=str,
        default="hybrid",
        choices=["hybrid", "BO", "uncertainty", "space_filling"],
        help="Optimization strategy"
    )
    parser.add_argument(
        "--n-suggestions",
        type=int,
        default=69,
        help="Number of experiments to suggest"
    )
    parser.add_argument(
        "--weighting-method",
        type=str,
        default="r2",
        choices=["r2", "rmse", "uniform"],
        help="Ensemble weighting method"
    )
    parser.add_argument(
        "--no-train",
        action="store_true",
        help="Load existing models instead of training"
    )

    args = parser.parse_args()

    result = optimize_growth_conditions(
        experimental_data_path=args.data,
        source_data_id=args.source_data_id,
        output_dir=args.output_dir,
        strategy=args.strategy,
        n_suggestions=args.n_suggestions,
        weighting_method=args.weighting_method,
        train_models=not args.no_train
    )

    if result['status'] == 'success':
        print("\n✅ Optimization complete!")
        print(f"📁 Results: {result['output_dir']}")
        print(f"📄 Suggestions: {result['suggestions_file']}")
        print("\n📊 Ensemble Performance:")
        for metric, value in result['ensemble_performance'].items():
            print(f"  {metric.upper()}: {value:.3f}")
        print("\n⚖️  Model Weights:")
        for model, weight in result['model_weights'].items():
            print(f"  {model}: {weight:.3f}")
    else:
        print(f"\n❌ Error: {result.get('message', 'Unknown error')}")
        exit(1)
