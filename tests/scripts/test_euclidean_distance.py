"""Tests for Euclidean distance exploratory analysis."""

import pytest
import pandas as pd
import numpy as np


def test_compute_distance_matrix():
    """Test that Euclidean distance matrix is computed correctly."""
    # Create simple test data
    df = pd.DataFrame({
        'Condition_ID': ['C1', 'C2', 'C3'],
        'A': [0.0, 1.0, 2.0],
        'B': [0.0, 0.0, 0.0],
    })

    # Expected: distance(C1,C2)=1, distance(C1,C3)=2, distance(C2,C3)=1
    from scripts.analyze_euclidean_distance import compute_distance_matrix
    dist_matrix = compute_distance_matrix(df, ['A', 'B'], standardize=False)

    assert dist_matrix.shape == (3, 3)
    assert np.isclose(dist_matrix.loc['C1', 'C2'], 1.0)
    assert np.isclose(dist_matrix.loc['C1', 'C3'], 2.0)
    assert np.isclose(dist_matrix.loc['C2', 'C3'], 1.0)
    assert np.all(np.diag(dist_matrix.values) == 0)  # diagonal is zero


def test_find_nearest_neighbors():
    """Test k-nearest neighbors identification."""
    dist_matrix = pd.DataFrame(
        [[0.0, 1.0, 5.0],
         [1.0, 0.0, 4.0],
         [5.0, 4.0, 0.0]],
        index=['C1', 'C2', 'C3'],
        columns=['C1', 'C2', 'C3']
    )

    from scripts.analyze_euclidean_distance import find_nearest_neighbors
    neighbors = find_nearest_neighbors(dist_matrix, k=1)

    assert neighbors.loc[neighbors['Condition_ID'] == 'C1', 'nearest_neighbor_1'].values[0] == 'C2'
    assert neighbors.loc[neighbors['Condition_ID'] == 'C2', 'nearest_neighbor_1'].values[0] == 'C1'
    assert neighbors.loc[neighbors['Condition_ID'] == 'C3', 'nearest_neighbor_1'].values[0] == 'C2'


def test_standardized_distances():
    """Test that standardization affects distances correctly."""
    df = pd.DataFrame({
        'Condition_ID': ['C1', 'C2'],
        'A': [0.0, 100.0],  # large range
        'B': [0.0, 1.0],    # small range
    })

    from scripts.analyze_euclidean_distance import compute_distance_matrix

    # Raw distance dominated by A
    raw_dist = compute_distance_matrix(df, ['A', 'B'], standardize=False)
    # Standardized distance gives equal weight
    std_dist = compute_distance_matrix(df, ['A', 'B'], standardize=True)

    # Distances should differ after standardization
    assert std_dist.loc['C1', 'C2'] != raw_dist.loc['C1', 'C2']
    # Raw distance is dominated by A (~100), standardized is ~2*sqrt(2)
    assert raw_dist.loc['C1', 'C2'] > std_dist.loc['C1', 'C2']


def test_distance_summary_statistics():
    """Test summary statistics computation."""
    dist_matrix = pd.DataFrame(
        [[0.0, 1.0, 2.0],
         [1.0, 0.0, 3.0],
         [2.0, 3.0, 0.0]],
        index=['C1', 'C2', 'C3'],
        columns=['C1', 'C2', 'C3']
    )

    from scripts.analyze_euclidean_distance import compute_distance_summary
    summary = compute_distance_summary(dist_matrix)

    assert 'mean_distance' in summary.columns
    assert 'median_distance' in summary.columns
    assert 'std_distance' in summary.columns
    # Mean of [1,2] for C1 = 1.5
    assert np.isclose(summary.loc[summary['Condition_ID'] == 'C1', 'mean_distance'].values[0], 1.5)


def test_get_measurement_cols():
    """Test mode-aware column selection."""
    from scripts.analyze_euclidean_distance import get_measurement_cols

    abs_cols = get_measurement_cols("absolute")
    assert len(abs_cols) == 3
    assert all("absolute" in col for col in abs_cols)
    assert all("OD600" in col for col in abs_cols)  # Default to OD600

    rel_cols = get_measurement_cols("relative")
    assert len(rel_cols) == 3
    assert all("fold_change" in col for col in rel_cols)

    # Test auto-detection with Nd_uM data
    nd_df = pd.DataFrame({
        'Condition_ID': ['C1'],
        'Nd_uM_t1_absolute_mean': [1.0],
        'Nd_uM_t2_absolute_mean': [2.0],
        'Nd_uM_t3_absolute_mean': [3.0],
    })
    nd_cols = get_measurement_cols("absolute", df=nd_df)
    assert len(nd_cols) == 3
    assert all("Nd_uM" in col for col in nd_cols)

    with pytest.raises(ValueError):
        get_measurement_cols("invalid")


def test_compute_distance_matrix_with_condition_id():
    """Test that distance matrix handles Condition_ID column correctly."""
    df = pd.DataFrame({
        'Condition_ID': ['MPOB_001', 'MPOB_002', 'MPOB_003'],
        'feature1': [0.0, 1.0, 2.0],
        'feature2': [0.0, 0.0, 1.0],
    })

    from scripts.analyze_euclidean_distance import compute_distance_matrix
    dist_matrix = compute_distance_matrix(df, ['feature1', 'feature2'], standardize=False)

    # Check index and columns are Condition_IDs
    assert list(dist_matrix.index) == ['MPOB_001', 'MPOB_002', 'MPOB_003']
    assert list(dist_matrix.columns) == ['MPOB_001', 'MPOB_002', 'MPOB_003']


def test_nearest_neighbors_multiple_k():
    """Test k-nearest neighbors with k > 1."""
    dist_matrix = pd.DataFrame(
        [[0.0, 1.0, 2.0, 5.0],
         [1.0, 0.0, 3.0, 4.0],
         [2.0, 3.0, 0.0, 6.0],
         [5.0, 4.0, 6.0, 0.0]],
        index=['C1', 'C2', 'C3', 'C4'],
        columns=['C1', 'C2', 'C3', 'C4']
    )

    from scripts.analyze_euclidean_distance import find_nearest_neighbors
    neighbors = find_nearest_neighbors(dist_matrix, k=2)

    # C1's nearest neighbors should be C2 (dist=1) and C3 (dist=2)
    c1_row = neighbors.loc[neighbors['Condition_ID'] == 'C1']
    assert c1_row['nearest_neighbor_1'].values[0] == 'C2'
    assert c1_row['nearest_neighbor_2'].values[0] == 'C3'
    assert np.isclose(c1_row['distance_1'].values[0], 1.0)
    assert np.isclose(c1_row['distance_2'].values[0], 2.0)
