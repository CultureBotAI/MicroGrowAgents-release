"""
Tests for analysis output validator.
"""

from pathlib import Path
import json

import pytest
import pandas as pd

from microgrowagents.utils.analysis_output_validator import (
    ExperimentalAnalysisValidator,
    OutputFileValidation,
    AnalysisOutputValidation,
)


class TestExperimentalAnalysisValidator:
    """Test suite for ExperimentalAnalysisValidator."""

    def test_extract_source_data_id(self):
        """Test source data ID extraction from path."""
        validator = ExperimentalAnalysisValidator()

        # Test extraction from full path
        path = Path("data/experimental/plate_designs_v10_maxprooptblock_long__results")
        source_id = validator.extract_source_data_id(path)
        assert source_id == "plate_designs_v10_maxprooptblock_long__results"

        # Test with just basename
        path = Path("plate_designs_v11_random")
        source_id = validator.extract_source_data_id(path)
        assert source_id == "plate_designs_v11_random"

    def test_generate_output_prefix(self):
        """Test output prefix generation from source data ID."""
        validator = ExperimentalAnalysisValidator()

        # Test standard case
        source_id = "plate_designs_v10_maxprooptblock_long__results"
        prefix = validator.generate_output_prefix(source_id)
        assert prefix == "v10_maxprooptblock_long__results_"

        # Test with already short ID
        source_id = "v11_random"
        prefix = validator.generate_output_prefix(source_id)
        assert prefix == "v11_random_"

        # Test prefix has trailing underscore
        source_id = "custom_experiment"
        prefix = validator.generate_output_prefix(source_id)
        assert prefix.endswith("_")

    def test_validate_file_tsv(self, tmp_path):
        """Test validation of TSV file."""
        validator = ExperimentalAnalysisValidator()

        # Create a test TSV file
        test_file = tmp_path / "test_data.tsv"
        df = pd.DataFrame({
            "col1": [1, 2, 3],
            "col2": [4, 5, 6]
        })
        df.to_csv(test_file, sep="\t", index=False)

        # Validate
        result = validator._validate_file(test_file, "TSV", expected=True)

        assert result.exists
        assert result.validation_passed
        assert result.n_rows == 3
        assert result.n_columns == 2
        assert result.file_size_bytes > 0
        assert result.checksum_md5 is not None

    def test_validate_file_missing(self, tmp_path):
        """Test validation of missing file."""
        validator = ExperimentalAnalysisValidator()

        # Non-existent file
        test_file = tmp_path / "missing.tsv"

        # Required file
        result = validator._validate_file(test_file, "TSV", expected=True)
        assert not result.exists
        assert not result.validation_passed
        assert "missing" in result.validation_message.lower()

        # Optional file
        result = validator._validate_file(test_file, "TSV", expected=False)
        assert not result.exists
        assert result.validation_passed  # OK since optional
        assert "not found" in result.validation_message.lower()

    def test_validate_statistical_outputs_minimal(self, tmp_path):
        """Test validation of minimal statistical outputs."""
        validator = ExperimentalAnalysisValidator()

        # Create minimal required files
        output_dir = tmp_path / "experimental_analysis"
        output_dir.mkdir()

        # Required files — named with the source-id prefix the validator expects.
        prefix = validator.generate_output_prefix("test_experiment")
        (output_dir / f"{prefix}processed_data_raw.tsv").write_text("col1\tcol2\n1\t2\n")
        (output_dir / f"{prefix}replicate_statistics.tsv").write_text("cond\tod\nA\t0.5\n")

        # Validate
        result = validator.validate_statistical_outputs(
            output_dir,
            source_data_id="test_experiment",
            require_normalized=False,
            require_controls=False,
        )

        assert result.overall_passed
        assert result.n_missing == 0
        assert "test_experiment" in result.analysis_id

    def test_validate_statistical_outputs_missing(self, tmp_path):
        """Test validation with missing required files."""
        validator = ExperimentalAnalysisValidator()

        # Create output directory but no files
        output_dir = tmp_path / "experimental_analysis"
        output_dir.mkdir()

        # Validate
        result = validator.validate_statistical_outputs(
            output_dir,
            source_data_id="test_experiment",
            require_normalized=False,
            require_controls=False,
        )

        assert not result.overall_passed
        assert result.n_missing > 0

    def test_validate_clustering_outputs_with_prefix(self, tmp_path):
        """Test validation of clustering outputs with proper prefixing."""
        validator = ExperimentalAnalysisValidator()

        source_id = "plate_designs_v10_maxprooptblock_long__results"
        prefix = validator.generate_output_prefix(source_id)

        # Create output directory
        output_dir = tmp_path / "clustering"
        output_dir.mkdir()

        # Create properly prefixed files
        (output_dir / f"{prefix}clustered_heatmap_growth.pdf").write_text("mock pdf")
        (output_dir / f"{prefix}clustered_heatmap_growth.png").write_text("mock png")
        (output_dir / f"{prefix}cluster_assignments_growth.csv").write_text("cluster,id\n1,A\n")

        # Validate
        result = validator.validate_clustering_outputs(
            output_dir,
            source_data_id=source_id,
            feature_type="growth",
            require_summary=False,
        )

        assert result.overall_passed
        assert result.n_missing == 0
        assert prefix.rstrip("_") in result.analysis_id

    def test_validate_output_prefix(self, tmp_path):
        """Test prefix validation helper method."""
        validator = ExperimentalAnalysisValidator()

        # Create output directory with mixed files
        output_dir = tmp_path / "outputs"
        output_dir.mkdir()

        prefix = "v10_test_"

        # Properly prefixed files
        (output_dir / f"{prefix}heatmap.pdf").write_text("mock")
        (output_dir / f"{prefix}clusters.csv").write_text("mock")

        # Non-prefixed file (wrong)
        (output_dir / "wrong_name.pdf").write_text("mock")

        # Test validation
        valid, errors = validator.validate_output_prefix(
            output_dir,
            expected_prefix=prefix,
            file_patterns=["*.pdf", "*.csv"],
        )

        assert not valid  # Should fail because of wrong_name.pdf
        assert len(errors) == 1
        assert "wrong_name.pdf" in errors[0]

    def test_export_validation_report_json(self, tmp_path):
        """Test exporting validation report as JSON."""
        validator = ExperimentalAnalysisValidator()

        # Create mock validation result
        output_dir = tmp_path / "test_output"
        output_dir.mkdir()

        validation = AnalysisOutputValidation(
            analysis_id="test_analysis",
            output_directory=output_dir,
            validation_timestamp="2026-02-10T12:00:00",
        )
        validation.n_expected = 3
        validation.n_found = 2
        validation.n_missing = 1
        validation.overall_passed = False

        # Export as JSON
        report_file = tmp_path / "validation_report.json"
        validator.export_validation_report(
            validation,
            report_file,
            format="json",
        )

        assert report_file.exists()

        # Verify JSON content
        with open(report_file) as f:
            report = json.load(f)

        assert report["analysis_id"] == "test_analysis"
        assert report["overall_passed"] is False
        assert report["n_missing"] == 1

    def test_export_validation_report_markdown(self, tmp_path):
        """Test exporting validation report as Markdown."""
        validator = ExperimentalAnalysisValidator()

        # Create mock validation result
        output_dir = tmp_path / "test_output"
        output_dir.mkdir()

        validation = AnalysisOutputValidation(
            analysis_id="test_analysis",
            output_directory=output_dir,
            validation_timestamp="2026-02-10T12:00:00",
        )
        validation.validation_summary = "Test Summary\nAll checks passed"
        validation.overall_passed = True

        # Add a file validation
        file_val = OutputFileValidation(
            file_path=Path("test.tsv"),
            file_type="TSV",
            expected=True,
            exists=True,
            validation_passed=True,
        )
        validation.files_validated.append(file_val)

        # Export as Markdown
        report_file = tmp_path / "validation_report.md"
        validator.export_validation_report(
            validation,
            report_file,
            format="markdown",
        )

        assert report_file.exists()

        # Verify Markdown content
        content = report_file.read_text()
        assert "Test Summary" in content
        assert "test.tsv" in content
        assert "✅" in content  # Check mark for passed

    def test_validate_all_analysis_outputs(self, tmp_path):
        """Test validation of all analysis output types."""
        validator = ExperimentalAnalysisValidator()

        base_dir = tmp_path / "outputs"
        base_dir.mkdir()

        source_id = "test_experiment"
        prefix = validator.generate_output_prefix(source_id)

        # Create statistical outputs (all required files, with the source prefix)
        stat_dir = base_dir / "experimental_analysis"
        stat_dir.mkdir()
        (stat_dir / f"{prefix}processed_data_raw.tsv").write_text("col\n1\n")
        (stat_dir / f"{prefix}replicate_statistics.tsv").write_text("col\n1\n")
        (stat_dir / f"{prefix}processed_data_normalized.tsv").write_text("col\n1\n")
        (stat_dir / f"{prefix}control_statistics.tsv").write_text("col\n1\n")

        # Create clustering outputs (with prefix)
        cluster_dir = base_dir / "experimental_analysis_clustering"
        cluster_dir.mkdir()
        (cluster_dir / f"{prefix}clustered_heatmap_growth.pdf").write_text("mock")
        (cluster_dir / f"{prefix}clustered_heatmap_growth.png").write_text("mock")
        (cluster_dir / f"{prefix}cluster_assignments_growth.csv").write_text("cluster\n1\n")
        (cluster_dir / "CLUSTERING_ANALYSIS_SUMMARY.md").write_text("# Summary\nTest")

        # Validate all
        results = validator.validate_all_analysis_outputs(
            base_dir,
            source_data_id=source_id,
        )

        assert "statistical" in results
        assert "clustering_growth" in results
        assert results["statistical"].overall_passed
        assert results["clustering_growth"].overall_passed


def test_integration_with_real_data():
    """
    Integration test using real experimental data structure.

    This test verifies the validator works with the actual file structure
    from the MicroGrowAgents pipeline.
    """
    # This test is marked as integration and would run against actual outputs
    pytest.skip("Integration test - run manually against real data")

    validator = ExperimentalAnalysisValidator()

    # Real data path
    data_dir = Path("data/experimental/plate_designs_v10_maxprooptblock_long__results")
    source_id = validator.extract_source_data_id(data_dir)

    # Validate real outputs
    results = validator.validate_all_analysis_outputs(
        Path("outputs"),
        source_data_id=source_id,
    )

    # Check results
    for analysis_type, result in results.items():
        print(f"\n{analysis_type}:")
        print(result.validation_summary)

        if not result.overall_passed:
            print("\nMissing files:")
            for f in result.files_validated:
                if f.expected and not f.exists:
                    print(f"  - {f.file_path}")
