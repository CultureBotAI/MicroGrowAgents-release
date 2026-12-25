"""
Tests for response surface modeling of growth conditions.

Tests Gaussian Process, Polynomial, and Random Forest models
for predicting OD600 from ingredient concentrations.
"""

import pytest
import numpy as np
import pandas as pd
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.pipeline import Pipeline
from sklearn.ensemble import RandomForestRegressor


# Tiny synthetic datasets deliberately push GP hyperparameters to their bounds.
# The tests assert fitted models, finite predictions, uncertainty, and CV metrics;
# the boundary notice is expected here and must not be hidden suite-wide.
pytestmark = pytest.mark.filterwarnings(
    "ignore:The optimal value found .*:sklearn.exceptions.ConvergenceWarning"
)


# Sample test data (mimics replicate_statistics.tsv structure)
@pytest.fixture
def sample_experimental_data():
    """Create sample experimental data for testing."""
    np.random.seed(42)
    n_samples = 20

    data = {
        # Column names carry the _first suffix, matching replicate_statistics.tsv
        # (what scripts.model_growth_response.load_experimental_data reads).
        'condition_id': [f'MPOB_{i:03d}' for i in range(1, n_samples + 1)],
        'Total_Phosphate_mM_first': np.random.uniform(0.5, 50, n_samples),
        '(NH4)2SO4_mM_first': np.random.uniform(1, 100, n_samples),
        'CoCl2_first': np.random.uniform(0.0002, 0.1, n_samples),
        'Succinate_mM_first': np.random.uniform(0.4, 150, n_samples),
        'Methanol_mM_first': np.random.uniform(15, 1000, n_samples),
        'PQQ_first': np.random.uniform(0.0001, 0.005, n_samples),
        'max_OD600_norm': np.random.uniform(-0.1, 1.0, n_samples),
        'mean_CV': np.random.uniform(0.05, 0.3, n_samples),
        'n_replicates': [4] * n_samples,
    }

    return pd.DataFrame(data)


@pytest.fixture
def sample_data_file(sample_experimental_data, tmp_path):
    """Write sample data to temporary TSV file."""
    data_file = tmp_path / "test_data.tsv"
    sample_experimental_data.to_csv(data_file, sep='\t', index=False)
    return data_file


def test_load_experimental_data(sample_data_file):
    """Test loading experimental data from TSV file."""
    from scripts.model_growth_response import load_experimental_data

    X, y, feature_names, data = load_experimental_data(sample_data_file)

    # Check shapes
    assert X.shape[0] == 20  # 20 samples
    assert X.shape[1] == 6   # 6 variable ingredients
    assert y.shape[0] == 20  # 20 target values

    # Check feature names (loader returns the raw _first-suffixed column names)
    expected_features = [
        'Total_Phosphate_mM_first', '(NH4)2SO4_mM_first', 'CoCl2_first',
        'Succinate_mM_first', 'Methanol_mM_first', 'PQQ_first'
    ]
    assert feature_names == expected_features

    # Check data types
    assert isinstance(X, np.ndarray)
    assert isinstance(y, np.ndarray)
    assert isinstance(data, pd.DataFrame)

    # Check no NaN values
    assert not np.any(np.isnan(X))
    assert not np.any(np.isnan(y))


def test_fit_gaussian_process(sample_data_file):
    """Test Gaussian Process model fitting."""
    from scripts.model_growth_response import load_experimental_data, fit_gaussian_process

    X, y, feature_names, data = load_experimental_data(sample_data_file)

    # Fit GP model
    gp_model, cv_scores = fit_gaussian_process(X, y, n_cv_folds=3)

    # Check model type
    assert isinstance(gp_model, GaussianProcessRegressor)

    # Check model is fitted
    assert hasattr(gp_model, 'X_train_')
    assert hasattr(gp_model, 'y_train_')

    # Check CV scores
    assert isinstance(cv_scores, dict)
    assert 'r2' in cv_scores
    assert 'rmse' in cv_scores
    assert 'mae' in cv_scores

    # CV scores should be reasonable (not perfect, not terrible)
    assert -1.0 <= cv_scores['r2'] <= 1.0
    assert cv_scores['rmse'] >= 0
    assert cv_scores['mae'] >= 0

    # Test predictions
    y_pred = gp_model.predict(X)
    assert y_pred.shape == y.shape
    assert not np.any(np.isnan(y_pred))

    # Test prediction with uncertainty
    y_pred_with_std, y_std = gp_model.predict(X, return_std=True)
    assert y_pred_with_std.shape == y.shape
    assert y_std.shape == y.shape
    assert np.all(y_std >= 0)  # Standard deviation should be non-negative


def test_fit_polynomial_response(sample_data_file):
    """Test polynomial response surface fitting."""
    from scripts.model_growth_response import load_experimental_data, fit_polynomial_response

    X, y, feature_names, data = load_experimental_data(sample_data_file)

    # Fit polynomial model (degree 2)
    poly_model, cv_scores = fit_polynomial_response(X, y, degree=2, n_cv_folds=3)

    # Check model type
    assert isinstance(poly_model, Pipeline)

    # Check CV scores
    assert isinstance(cv_scores, dict)
    assert 'r2' in cv_scores
    assert 'rmse' in cv_scores
    assert 'mae' in cv_scores

    # Test predictions
    y_pred = poly_model.predict(X)
    assert y_pred.shape == y.shape
    assert not np.any(np.isnan(y_pred))


def test_fit_random_forest(sample_data_file):
    """Test Random Forest model fitting."""
    from scripts.model_growth_response import load_experimental_data, fit_random_forest

    X, y, feature_names, data = load_experimental_data(sample_data_file)

    # Fit RF model
    rf_model, cv_scores = fit_random_forest(X, y, n_cv_folds=3)

    # Check model type
    assert isinstance(rf_model, RandomForestRegressor)

    # Check CV scores
    assert isinstance(cv_scores, dict)
    assert 'r2' in cv_scores
    assert 'rmse' in cv_scores
    assert 'mae' in cv_scores

    # Test predictions
    y_pred = rf_model.predict(X)
    assert y_pred.shape == y.shape
    assert not np.any(np.isnan(y_pred))

    # Check feature importances
    assert hasattr(rf_model, 'feature_importances_')
    assert len(rf_model.feature_importances_) == X.shape[1]
    assert np.all(rf_model.feature_importances_ >= 0)
    assert np.abs(np.sum(rf_model.feature_importances_) - 1.0) < 1e-6  # Should sum to 1


def test_compare_models(sample_data_file):
    """Test model comparison function."""
    from scripts.model_growth_response import (
        load_experimental_data,
        fit_gaussian_process,
        fit_polynomial_response,
        fit_random_forest,
        compare_models
    )

    X, y, feature_names, data = load_experimental_data(sample_data_file)

    # Split into train/test
    from sklearn.model_selection import train_test_split
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.3, random_state=42
    )

    # Fit models
    gp_model, _ = fit_gaussian_process(X_train, y_train, n_cv_folds=3)
    poly_model, _ = fit_polynomial_response(X_train, y_train, degree=2, n_cv_folds=3)
    rf_model, _ = fit_random_forest(X_train, y_train, n_cv_folds=3)

    models = {
        'Gaussian Process': gp_model,
        'Polynomial (deg=2)': poly_model,
        'Random Forest': rf_model
    }

    # Compare models
    comparison_df = compare_models(models, X_test, y_test)

    # Check output structure
    assert isinstance(comparison_df, pd.DataFrame)
    assert len(comparison_df) == 3  # 3 models
    assert 'R²' in comparison_df.columns
    assert 'RMSE' in comparison_df.columns
    assert 'MAE' in comparison_df.columns

    # Check all metrics are present
    assert comparison_df.notna().all().all()


def test_save_and_load_model(sample_data_file, tmp_path):
    """Test model persistence (save and load)."""
    from scripts.model_growth_response import (
        load_experimental_data,
        fit_gaussian_process,
        save_model,
        load_model
    )

    X, y, feature_names, data = load_experimental_data(sample_data_file)

    # Fit model
    gp_model, cv_scores = fit_gaussian_process(X, y, n_cv_folds=3)

    # Save model
    model_path = tmp_path / "test_gp_model.pkl"
    save_model(gp_model, model_path, cv_scores)

    # Check file exists
    assert model_path.exists()

    # Load model
    loaded_model, loaded_scores = load_model(model_path)

    # Check loaded model works
    assert isinstance(loaded_model, GaussianProcessRegressor)
    y_pred_original = gp_model.predict(X)
    y_pred_loaded = loaded_model.predict(X)
    np.testing.assert_array_almost_equal(y_pred_original, y_pred_loaded)

    # Check CV scores preserved
    assert loaded_scores == cv_scores


def test_plot_response_surface(sample_data_file, tmp_path):
    """Test response surface plotting."""
    from scripts.model_growth_response import (
        load_experimental_data,
        fit_gaussian_process,
        plot_response_surface
    )

    X, y, feature_names, data = load_experimental_data(sample_data_file)
    gp_model, _ = fit_gaussian_process(X, y, n_cv_folds=3)

    # Plot response surface for first two ingredients
    output_file = tmp_path / "test_response_surface.pdf"
    plot_response_surface(
        gp_model,
        X,
        feature_names,
        ingredient_pair=(0, 1),  # First two features
        output_file=output_file
    )

    # Check file created
    assert output_file.exists()
    assert output_file.stat().st_size > 0


def test_plot_predicted_vs_actual(sample_data_file, tmp_path):
    """Test predicted vs actual scatter plot."""
    from scripts.model_growth_response import (
        load_experimental_data,
        fit_gaussian_process,
        plot_predicted_vs_actual
    )

    X, y, feature_names, data = load_experimental_data(sample_data_file)
    gp_model, cv_scores = fit_gaussian_process(X, y, n_cv_folds=3)

    # Make predictions
    y_pred = gp_model.predict(X)

    # Plot
    output_file = tmp_path / "test_predicted_vs_actual.pdf"
    plot_predicted_vs_actual(
        y_true=y,
        y_pred=y_pred,
        model_name="Gaussian Process",
        metrics=cv_scores,
        output_file=output_file
    )

    # Check file created
    assert output_file.exists()
    assert output_file.stat().st_size > 0


def test_end_to_end_workflow(sample_data_file, tmp_path):
    """Test complete modeling workflow."""
    from scripts.model_growth_response import main

    # Run main function
    output_dir = tmp_path / "models"
    output_dir.mkdir()

    main(
        data_file=str(sample_data_file),
        output_dir=str(output_dir)
    )

    # Check all expected outputs exist
    assert (output_dir / "gp_growth_model.pkl").exists()
    assert (output_dir / "polynomial_growth_model.pkl").exists()
    assert (output_dir / "rf_growth_model.pkl").exists()
    assert (output_dir / "model_comparison.tsv").exists()
    assert (output_dir / "predicted_vs_actual_Gaussian_Process.pdf").exists()
    assert (output_dir / "predicted_vs_actual_Polynomial_deg2.pdf").exists()
    assert (output_dir / "predicted_vs_actual_Random_Forest.pdf").exists()


def test_gaussian_process_kernel():
    """Test GP kernel configuration."""
    from scripts.model_growth_response import get_default_gp_kernel
    from sklearn.gaussian_process.kernels import Kernel

    kernel = get_default_gp_kernel()

    # Check it's a valid kernel
    assert isinstance(kernel, Kernel)

    # Should have hyperparameters
    assert len(kernel.theta) > 0


def test_cross_validation_with_small_sample():
    """Test cross-validation handles small datasets properly."""
    from scripts.model_growth_response import fit_gaussian_process

    # Very small dataset (10 points)
    np.random.seed(42)
    X_small = np.random.rand(10, 6)
    y_small = np.random.rand(10)

    # Should still work with fewer folds
    gp_model, cv_scores = fit_gaussian_process(X_small, y_small, n_cv_folds=3)

    assert gp_model is not None
    assert cv_scores is not None


def test_handling_negative_od_values(sample_data_file):
    """Test models handle negative OD600 values (baseline subtracted)."""
    from scripts.model_growth_response import load_experimental_data, fit_gaussian_process

    X, y, feature_names, data = load_experimental_data(sample_data_file)

    # Some OD values should be negative (from fixture)
    assert np.any(y < 0)

    # Model should still fit
    gp_model, cv_scores = fit_gaussian_process(X, y, n_cv_folds=3)

    # Predictions can also be negative
    y_pred = gp_model.predict(X)
    # Just check no errors occurred
    assert y_pred.shape == y.shape
