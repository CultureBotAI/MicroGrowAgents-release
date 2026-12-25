"""
Tests for output validation schema.

Tests that the validation module correctly:
1. Detects complete analysis outputs
2. Detects missing files
3. Detects unexpected files
4. Validates dual analysis outputs
5. Validates directory naming patterns
"""

import tempfile
from pathlib import Path
import pytest

from microgrowagents.validation import (
    validate_analysis_outputs,
    validate_clustering_outputs,
    validate_dual_analysis_outputs,
    EXPECTED_ANALYSIS_FILES,
    EXPECTED_CLUSTERING_FILES,
)
from microgrowagents.validation.output_schema import extract_file_prefix


def create_analysis_files(directory: Path, file_prefix: str, mode: str):
    """Helper to create all expected analysis files."""
    for pattern in EXPECTED_ANALYSIS_FILES[mode]:
        filename = pattern.format(prefix=file_prefix)
        (directory / filename).touch()


def create_clustering_files(directory: Path, file_prefix: str, mode: str):
    """Helper to create all expected clustering files."""
    for pattern in EXPECTED_CLUSTERING_FILES[mode]:
        filename = pattern.format(prefix=file_prefix)
        (directory / filename).touch()


def test_extract_file_prefix_with_plate_designs():
    """Test file prefix extraction removes 'plate_designs_' prefix."""
    prefix = extract_file_prefix(
        Path("outputs/plate_designs_v10_results_experimental_analysis_absolute"),
        "plate_designs_v10_results"
    )
    assert prefix == "v10_results"


def test_extract_file_prefix_without_plate_designs():
    """Test file prefix extraction preserves non-plate_designs prefixes."""
    prefix = extract_file_prefix(
        Path("outputs/test_data_experimental_analysis_absolute"),
        "test_data"
    )
    assert prefix == "test_data"


def test_validate_analysis_outputs_complete_absolute():
    """Test validation succeeds for complete absolute analysis outputs."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create analysis directory with source_data_id in name
        source_data_id = "plate_designs_test_v1_results"
        analysis_dir = Path(tmpdir) / f"{source_data_id}_experimental_analysis_absolute"
        analysis_dir.mkdir()

        # Create all expected files
        file_prefix = "test_v1_results"
        create_analysis_files(analysis_dir, file_prefix, "absolute")

        # Validate
        result = validate_analysis_outputs(analysis_dir, mode="absolute")

        assert result.valid
        assert len(result.expected_files) == len(EXPECTED_ANALYSIS_FILES["absolute"])
        assert len(result.found_files) == len(EXPECTED_ANALYSIS_FILES["absolute"])
        assert len(result.missing_files) == 0
        assert len(result.unexpected_files) == 0


def test_validate_analysis_outputs_complete_relative():
    """Test validation succeeds for complete relative analysis outputs."""
    with tempfile.TemporaryDirectory() as tmpdir:
        source_data_id = "plate_designs_test_v2_results"
        analysis_dir = Path(tmpdir) / f"{source_data_id}_experimental_analysis_relative"
        analysis_dir.mkdir()

        file_prefix = "test_v2_results"
        create_analysis_files(analysis_dir, file_prefix, "relative")

        result = validate_analysis_outputs(analysis_dir, mode="relative")

        assert result.valid
        assert len(result.expected_files) == len(EXPECTED_ANALYSIS_FILES["absolute"])
        assert len(result.found_files) == len(EXPECTED_ANALYSIS_FILES["absolute"])
        assert len(result.missing_files) == 0


def test_validate_analysis_outputs_missing_files():
    """Test validation detects missing files."""
    with tempfile.TemporaryDirectory() as tmpdir:
        source_data_id = "plate_designs_test_v3_results"
        analysis_dir = Path(tmpdir) / f"{source_data_id}_experimental_analysis_absolute"
        analysis_dir.mkdir()

        file_prefix = "test_v3_results"

        # Create only half the files
        total = len(EXPECTED_ANALYSIS_FILES["absolute"])
        half = total // 2
        for pattern in EXPECTED_ANALYSIS_FILES["absolute"][:half]:
            filename = pattern.format(prefix=file_prefix)
            (analysis_dir / filename).touch()

        result = validate_analysis_outputs(analysis_dir, mode="absolute")

        assert not result.valid
        assert len(result.found_files) == half
        assert len(result.missing_files) == total - half


def test_validate_analysis_outputs_unexpected_files():
    """Test validation detects unexpected files."""
    with tempfile.TemporaryDirectory() as tmpdir:
        source_data_id = "plate_designs_test_v4_results"
        analysis_dir = Path(tmpdir) / f"{source_data_id}_experimental_analysis_absolute"
        analysis_dir.mkdir()

        file_prefix = "test_v4_results"
        create_analysis_files(analysis_dir, file_prefix, "absolute")

        # Add unexpected files
        (analysis_dir / "unexpected_file.txt").touch()
        (analysis_dir / "debug_output.log").touch()

        result = validate_analysis_outputs(analysis_dir, mode="absolute")

        # Still valid (all expected files present), but unexpected files noted
        assert result.valid
        assert len(result.unexpected_files) == 2
        assert "unexpected_file.txt" in result.unexpected_files
        assert "debug_output.log" in result.unexpected_files


def test_validate_clustering_outputs_complete():
    """Test validation succeeds for complete clustering outputs."""
    with tempfile.TemporaryDirectory() as tmpdir:
        source_data_id = "plate_designs_test_v5_results"
        clustering_dir = Path(tmpdir) / f"{source_data_id}_experimental_analysis_clustering_absolute"
        clustering_dir.mkdir()

        file_prefix = "test_v5_results"
        create_clustering_files(clustering_dir, file_prefix, "absolute")

        result = validate_clustering_outputs(clustering_dir, mode="absolute")

        assert result.valid
        assert len(result.expected_files) == 5
        assert len(result.found_files) == 5
        assert len(result.missing_files) == 0


def test_validate_clustering_outputs_missing_files():
    """Test clustering validation detects missing files."""
    with tempfile.TemporaryDirectory() as tmpdir:
        source_data_id = "plate_designs_test_v6_results"
        clustering_dir = Path(tmpdir) / f"{source_data_id}_experimental_analysis_clustering_relative"
        clustering_dir.mkdir()

        file_prefix = "test_v6_results"

        # Create only 2 of 5 files
        for pattern in EXPECTED_CLUSTERING_FILES["relative"][:2]:
            filename = pattern.format(prefix=file_prefix)
            (clustering_dir / filename).touch()

        result = validate_clustering_outputs(clustering_dir, mode="relative")

        assert not result.valid
        assert len(result.found_files) == 2
        assert len(result.missing_files) == 3


def test_validate_dual_analysis_outputs_complete():
    """Test dual analysis validation with all four directories complete."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir_path = Path(tmpdir)
        source_data_id = "plate_designs_dual_test_results"
        file_prefix = "dual_test_results"

        # Create all four directories
        abs_analysis = tmpdir_path / f"{source_data_id}_experimental_analysis_absolute"
        abs_clustering = tmpdir_path / f"{source_data_id}_experimental_analysis_clustering_absolute"
        rel_analysis = tmpdir_path / f"{source_data_id}_experimental_analysis_relative"
        rel_clustering = tmpdir_path / f"{source_data_id}_experimental_analysis_clustering_relative"

        for d in [abs_analysis, abs_clustering, rel_analysis, rel_clustering]:
            d.mkdir()

        # Create all expected files
        create_analysis_files(abs_analysis, file_prefix, "absolute")
        create_clustering_files(abs_clustering, file_prefix, "absolute")
        create_analysis_files(rel_analysis, file_prefix, "relative")
        create_clustering_files(rel_clustering, file_prefix, "relative")

        # Validate
        results = validate_dual_analysis_outputs(tmpdir_path, source_data_id)

        assert len(results) == 4
        assert all(r.valid for r in results.values())

        assert "analysis_absolute" in results
        assert "clustering_absolute" in results
        assert "analysis_relative" in results
        assert "clustering_relative" in results

        # Check file counts (sourced from the LinkML schema)
        n_abs = len(EXPECTED_ANALYSIS_FILES["absolute"])
        n_rel = len(EXPECTED_ANALYSIS_FILES["relative"])
        n_clust_abs = len(EXPECTED_CLUSTERING_FILES["absolute"])
        n_clust_rel = len(EXPECTED_CLUSTERING_FILES["relative"])
        assert len(results["analysis_absolute"].expected_files) == n_abs
        assert len(results["clustering_absolute"].expected_files) == n_clust_abs
        assert len(results["analysis_relative"].expected_files) == n_rel
        assert len(results["clustering_relative"].expected_files) == n_clust_rel


def test_validate_dual_analysis_outputs_partial():
    """Test dual analysis validation with only some directories present."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir_path = Path(tmpdir)
        source_data_id = "plate_designs_partial_test_results"
        file_prefix = "partial_test_results"

        # Create only absolute directories
        abs_analysis = tmpdir_path / f"{source_data_id}_experimental_analysis_absolute"
        abs_clustering = tmpdir_path / f"{source_data_id}_experimental_analysis_clustering_absolute"

        for d in [abs_analysis, abs_clustering]:
            d.mkdir()

        create_analysis_files(abs_analysis, file_prefix, "absolute")
        create_clustering_files(abs_clustering, file_prefix, "absolute")

        # Validate
        results = validate_dual_analysis_outputs(tmpdir_path, source_data_id)

        # Should only validate the directories that exist
        assert len(results) == 2
        assert "analysis_absolute" in results
        assert "clustering_absolute" in results
        assert "analysis_relative" not in results
        assert "clustering_relative" not in results


def test_validate_analysis_invalid_mode():
    """Test validation raises error for invalid mode."""
    with tempfile.TemporaryDirectory() as tmpdir:
        analysis_dir = Path(tmpdir) / "test_experimental_analysis_invalid"
        analysis_dir.mkdir()

        with pytest.raises(ValueError, match="Invalid mode"):
            validate_analysis_outputs(analysis_dir, mode="invalid")


def test_validate_analysis_directory_not_found():
    """Test validation raises error for non-existent directory."""
    with pytest.raises(FileNotFoundError):
        validate_analysis_outputs(Path("/nonexistent/dir"), mode="absolute")


def test_validate_analysis_auto_detect_source_id():
    """Test validation auto-detects source_data_id from directory name."""
    with tempfile.TemporaryDirectory() as tmpdir:
        source_data_id = "plate_designs_autodetect_results"
        analysis_dir = Path(tmpdir) / f"{source_data_id}_experimental_analysis_absolute"
        analysis_dir.mkdir()

        file_prefix = "autodetect_results"
        create_analysis_files(analysis_dir, file_prefix, "absolute")

        # Don't pass source_data_id - should auto-detect
        result = validate_analysis_outputs(analysis_dir, mode="absolute")

        assert result.valid
        assert len(result.expected_files) == len(EXPECTED_ANALYSIS_FILES["absolute"])


def test_validate_with_v10_naming():
    """Test validation with realistic v10 directory naming."""
    with tempfile.TemporaryDirectory() as tmpdir:
        source_data_id = "plate_designs_v10_maxprooptblock_long__results"
        analysis_dir = Path(tmpdir) / f"{source_data_id}_experimental_analysis_absolute"
        analysis_dir.mkdir()

        file_prefix = "v10_maxprooptblock_long__results"
        create_analysis_files(analysis_dir, file_prefix, "absolute")

        result = validate_analysis_outputs(analysis_dir, mode="absolute")

        assert result.valid
        assert "v10_maxprooptblock_long__results" in result.expected_files[0]


def test_validation_result_string_representation():
    """Test ValidationResult string formatting."""
    with tempfile.TemporaryDirectory() as tmpdir:
        source_data_id = "test_results"
        analysis_dir = Path(tmpdir) / f"{source_data_id}_experimental_analysis_absolute"
        analysis_dir.mkdir()

        # Create incomplete outputs
        file_prefix = "test_results"
        for pattern in EXPECTED_ANALYSIS_FILES["absolute"][:5]:
            filename = pattern.format(prefix=file_prefix)
            (analysis_dir / filename).touch()

        result = validate_analysis_outputs(analysis_dir, mode="absolute")

        result_str = str(result)

        # Check string contains key information
        n_total = len(EXPECTED_ANALYSIS_FILES["absolute"])
        assert "INVALID" in result_str
        assert "absolute mode" in result_str
        assert "Missing" in result_str
        assert f"Expected: {n_total} files" in result_str
        assert "Found:    5 files" in result_str
