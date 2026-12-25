"""
Validation utilities for experimental analysis outputs.

Validates that analysis pipelines produce all expected outputs
conforming to the experimental_analysis_schema.yaml specification.
"""

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd


@dataclass
class OutputFileValidation:
    """Validation result for a single output file."""

    file_path: Path
    file_type: str
    expected: bool = True
    exists: bool = False
    file_size_bytes: Optional[int] = None
    n_rows: Optional[int] = None
    n_columns: Optional[int] = None
    checksum_md5: Optional[str] = None
    validation_passed: bool = False
    validation_message: str = ""


@dataclass
class AnalysisOutputValidation:
    """Validation results for complete analysis output."""

    analysis_id: str
    output_directory: Path
    validation_timestamp: str
    files_validated: List[OutputFileValidation] = field(default_factory=list)
    n_expected: int = 0
    n_found: int = 0
    n_missing: int = 0
    overall_passed: bool = False
    validation_summary: str = ""


class ExperimentalAnalysisValidator:
    """
    Validates experimental analysis outputs against schema expectations.

    Examples:
        >>> validator = ExperimentalAnalysisValidator()
        >>> source_data_id = validator.extract_source_data_id(
        ...     Path("data/experimental/plate_designs_v10_maxprooptblock_long__results")
        ... )
        >>> assert source_data_id == "plate_designs_v10_maxprooptblock_long__results"
        >>> result = validator.validate_statistical_outputs(
        ...     output_dir=Path("outputs/experimental_analysis"),
        ...     source_data_id=source_data_id
        ... )
        >>> assert result.overall_passed
        >>> assert result.n_missing == 0
    """

    def __init__(self):
        """Initialize validator."""
        self.required_extensions = {
            "TSV": [".tsv"],
            "CSV": [".csv"],
            "JSON": [".json"],
            "YAML": [".yaml", ".yml"],
            "MARKDOWN": [".md"],
            "TXT": [".txt"],
            "PKL": [".pkl"],
            "PDF": [".pdf"],
            "PNG": [".png"],
            "SVG": [".svg"],
        }

    @staticmethod
    def extract_source_data_id(data_path: Path) -> str:
        """
        Extract source data ID from experimental data path.

        The source data ID is the basename of the data directory,
        used to trace analysis outputs back to their source.

        Args:
            data_path: Path to experimental data directory

        Returns:
            Source data ID (basename of path)

        Examples:
            >>> validator = ExperimentalAnalysisValidator()
            >>> validator.extract_source_data_id(
            ...     Path("data/experimental/plate_designs_v10_maxprooptblock_long__results")
            ... )
            'plate_designs_v10_maxprooptblock_long__results'
        """
        return Path(data_path).name

    @staticmethod
    def generate_output_prefix(source_data_id: str) -> str:
        """
        Generate output file prefix from source data ID.

        Converts source data ID into a shorter prefix for output files.
        Removes 'plate_designs_' prefix and keeps version/design info.

        Args:
            source_data_id: Source data identifier

        Returns:
            Output file prefix

        Examples:
            >>> validator = ExperimentalAnalysisValidator()
            >>> validator.generate_output_prefix(
            ...     "plate_designs_v10_maxprooptblock_long__results"
            ... )
            'v10_maxprooptblock_long__results_'
        """
        # Remove 'plate_designs_' prefix if present
        prefix = source_data_id.replace("plate_designs_", "")
        # Ensure trailing underscore
        if not prefix.endswith("_"):
            prefix += "_"
        return prefix

    def validate_statistical_outputs(
        self,
        output_dir: Path,
        source_data_id: Optional[str] = None,
        require_normalized: bool = True,
        require_controls: bool = True,
    ) -> AnalysisOutputValidation:
        """
        Validate outputs from statistical processing (analyze_plate_replicates.py).

        Args:
            output_dir: Directory containing statistical analysis outputs
            source_data_id: Source data identifier for output labeling
            require_normalized: Whether normalized data file is required
            require_controls: Whether control statistics file is required

        Returns:
            Validation result object
        """
        output_dir = Path(output_dir)

        # Extract source data ID if not provided (from output directory name)
        if source_data_id is None:
            # Try to infer from directory name
            source_data_id = output_dir.name.replace("experimental_analysis_", "").replace("experimental_analysis", "unknown")

        # Generate expected file prefix
        output_prefix = self.generate_output_prefix(source_data_id)

        validation = AnalysisOutputValidation(
            analysis_id=f"statistical_{source_data_id}",
            output_directory=output_dir,
            validation_timestamp=pd.Timestamp.now().isoformat(),
        )

        # Required files (with prefix)
        required_files = [
            (f"{output_prefix}processed_data_raw.tsv", "TSV"),
            (f"{output_prefix}replicate_statistics.tsv", "TSV"),
        ]

        if require_normalized:
            required_files.append((f"{output_prefix}processed_data_normalized.tsv", "TSV"))

        if require_controls:
            required_files.append((f"{output_prefix}control_statistics.tsv", "TSV"))

        # Validate each required file
        for filename, file_type in required_files:
            file_result = self._validate_file(
                file_path=output_dir / filename,
                file_type=file_type,
                expected=True,
            )
            validation.files_validated.append(file_result)

        # Expected visualization outputs (optional but should exist if pipeline ran, with prefix)
        optional_visualizations = [
            (f"{output_prefix}growth_curves.pdf", "PDF"),
            (f"{output_prefix}growth_curves.png", "PNG"),
            (f"{output_prefix}dose_response_curves.pdf", "PDF"),
            (f"{output_prefix}dose_response_curves.png", "PNG"),
            (f"{output_prefix}heatmaps.pdf", "PDF"),
            (f"{output_prefix}heatmaps.png", "PNG"),
            (f"{output_prefix}replicate_variability.pdf", "PDF"),
            (f"{output_prefix}replicate_variability.png", "PNG"),
            (f"{output_prefix}pca_ingredient_space.pdf", "PDF"),
            (f"{output_prefix}pca_ingredient_space.png", "PNG"),
            (f"{output_prefix}summary_statistics.pdf", "PDF"),
            (f"{output_prefix}summary_statistics.png", "PNG"),
        ]

        for filename, file_type in optional_visualizations:
            file_result = self._validate_file(
                file_path=output_dir / filename,
                file_type=file_type,
                expected=False,  # Optional
            )
            validation.files_validated.append(file_result)

        # Calculate summary statistics
        validation.n_expected = sum(1 for f in validation.files_validated if f.expected)
        validation.n_found = sum(1 for f in validation.files_validated if f.exists)
        validation.n_missing = sum(
            1 for f in validation.files_validated if f.expected and not f.exists
        )

        validation.overall_passed = validation.n_missing == 0
        validation.validation_summary = self._generate_summary(validation)

        return validation

    def validate_clustering_outputs(
        self,
        output_dir: Path,
        source_data_id: Optional[str] = None,
        feature_type: str = "growth",
        require_summary: bool = True,
    ) -> AnalysisOutputValidation:
        """
        Validate outputs from hierarchical clustering (cluster_heatmap_replicates.py).

        Args:
            output_dir: Directory containing clustering outputs
            source_data_id: Source data identifier for output labeling
            feature_type: Feature type used ("growth", "ingredients", "combined")
            require_summary: Whether summary markdown is required

        Returns:
            Validation result object
        """
        output_dir = Path(output_dir)

        # Extract source data ID if not provided
        if source_data_id is None:
            source_data_id = output_dir.name.replace("experimental_analysis_clustering_", "").replace("clustering", "unknown")

        # Generate expected file prefix
        output_prefix = self.generate_output_prefix(source_data_id)

        validation = AnalysisOutputValidation(
            analysis_id=f"clustering_{feature_type}_{source_data_id}",
            output_directory=output_dir,
            validation_timestamp=pd.Timestamp.now().isoformat(),
        )

        # Required files (with prefix)
        required_files = [
            (f"{output_prefix}clustered_heatmap_{feature_type}.pdf", "PDF"),
            (f"{output_prefix}clustered_heatmap_{feature_type}.png", "PNG"),
            (f"{output_prefix}cluster_assignments_{feature_type}.csv", "CSV"),
        ]


        # Optional but recommended files (with prefix)
        optional_files = [
            (f"{output_prefix}cluster_summary_{feature_type}.pdf", "PDF"),
            (f"{output_prefix}cluster_descriptions_{feature_type}.txt", "TXT"),
        ]

        if require_summary:
            # Summary file doesn't get prefixed (it's cross-feature-type)
            required_files.append(("CLUSTERING_ANALYSIS_SUMMARY.md", "MARKDOWN"))

        # Validate required files
        for filename, file_type in required_files:
            file_result = self._validate_file(
                file_path=output_dir / filename,
                file_type=file_type,
                expected=True,
            )
            validation.files_validated.append(file_result)

        # Validate optional files
        for filename, file_type in optional_files:
            file_result = self._validate_file(
                file_path=output_dir / filename,
                file_type=file_type,
                expected=False,
            )
            validation.files_validated.append(file_result)

        # Calculate summary
        validation.n_expected = sum(1 for f in validation.files_validated if f.expected)
        validation.n_found = sum(1 for f in validation.files_validated if f.exists)
        validation.n_missing = sum(
            1 for f in validation.files_validated if f.expected and not f.exists
        )

        validation.overall_passed = validation.n_missing == 0
        validation.validation_summary = self._generate_summary(validation)

        return validation

    def validate_optimization_outputs(
        self,
        output_dir: Path,
        source_data_id: Optional[str] = None,
        require_models: bool = True,
        require_next_experiments: bool = True,
    ) -> AnalysisOutputValidation:
        """
        Validate outputs from optimization pipeline.

        Args:
            output_dir: Root optimization output directory
            source_data_id: Source data identifier for output labeling
            require_models: Whether model files are required
            require_next_experiments: Whether next experiment suggestions required

        Returns:
            Validation result object
        """
        output_dir = Path(output_dir)

        # Extract source data ID if not provided
        if source_data_id is None:
            source_data_id = output_dir.name.replace("optimization_", "").replace("optimization", "unknown")

        validation = AnalysisOutputValidation(
            analysis_id=f"optimization_{source_data_id}",
            output_directory=output_dir,
            validation_timestamp=pd.Timestamp.now().isoformat(),
        )

        required_files = []

        # Model files
        if require_models:
            required_files.extend(
                [
                    ("models/gp_growth_model.pkl", "PKL"),
                    ("models/polynomial_growth_model.pkl", "PKL"),
                    ("models/rf_growth_model.pkl", "PKL"),
                    ("models/model_comparison.tsv", "TSV"),
                ]
            )

        # Next experiments
        if require_next_experiments:
            required_files.extend(
                [
                    ("next_round/next_experiments_v12.csv", "CSV"),
                    ("next_round/design_rationale.md", "MARKDOWN"),
                ]
            )

        # Optional analysis files
        optional_files = [
            ("effects/main_effects.pdf", "PDF"),
            ("effects/anova_results.tsv", "TSV"),
            ("effects/sensitivity_indices.tsv", "TSV"),
            ("next_round/acquisition_scores.tsv", "TSV"),
            ("next_round/pareto_solutions.tsv", "TSV"),
            ("figures/predicted_vs_actual.pdf", "PDF"),
            ("figures/response_surfaces/", "DIR"),
            ("figures/acquisition_landscape.pdf", "PDF"),
            ("figures/pareto_front_analysis.pdf", "PDF"),
        ]

        # Validate required files
        for filename, file_type in required_files:
            file_result = self._validate_file(
                file_path=output_dir / filename,
                file_type=file_type,
                expected=True,
            )
            validation.files_validated.append(file_result)

        # Validate optional files
        for filename, file_type in optional_files:
            if file_type == "DIR":
                # Check directory exists
                dir_path = output_dir / filename
                file_result = OutputFileValidation(
                    file_path=dir_path,
                    file_type="DIR",
                    expected=False,
                    exists=dir_path.exists() and dir_path.is_dir(),
                )
                file_result.validation_passed = True  # Optional
            else:
                file_result = self._validate_file(
                    file_path=output_dir / filename,
                    file_type=file_type,
                    expected=False,
                )
            validation.files_validated.append(file_result)

        # Calculate summary
        validation.n_expected = sum(1 for f in validation.files_validated if f.expected)
        validation.n_found = sum(1 for f in validation.files_validated if f.exists)
        validation.n_missing = sum(
            1 for f in validation.files_validated if f.expected and not f.exists
        )

        validation.overall_passed = validation.n_missing == 0
        validation.validation_summary = self._generate_summary(validation)

        return validation

    def validate_all_analysis_outputs(
        self,
        base_output_dir: Path,
        source_data_id: Optional[str] = None,
        experimental_subdir: str = "experimental_analysis",
        clustering_subdir: str = "experimental_analysis_clustering",
        optimization_subdir: str = "optimization",
    ) -> Dict[str, AnalysisOutputValidation]:
        """
        Validate all analysis outputs (statistical, clustering, optimization).

        Args:
            base_output_dir: Base outputs directory
            source_data_id: Source data identifier from experimental data path
            experimental_subdir: Subdirectory for experimental analysis
            clustering_subdir: Subdirectory for clustering results
            optimization_subdir: Subdirectory for optimization results

        Returns:
            Dictionary mapping analysis type to validation results

        Examples:
            >>> validator = ExperimentalAnalysisValidator()
            >>> source_id = "plate_designs_v10_maxprooptblock_long__results"
            >>> results = validator.validate_all_analysis_outputs(
            ...     base_output_dir=Path("outputs"),
            ...     source_data_id=source_id
            ... )
            >>> assert "statistical" in results
            >>> assert results["statistical"].overall_passed
        """
        base_output_dir = Path(base_output_dir)

        results = {}

        # Validate statistical outputs
        stat_dir = base_output_dir / experimental_subdir
        if stat_dir.exists():
            results["statistical"] = self.validate_statistical_outputs(
                stat_dir, source_data_id=source_data_id
            )

        # Validate clustering outputs
        cluster_dir = base_output_dir / clustering_subdir
        if cluster_dir.exists():
            # Check for all three feature types
            for feature_type in ["growth", "ingredients", "combined"]:
                key = f"clustering_{feature_type}"
                results[key] = self.validate_clustering_outputs(
                    cluster_dir,
                    source_data_id=source_data_id,
                    feature_type=feature_type,
                    require_summary=(feature_type == "growth"),
                )

        # Validate optimization outputs
        opt_dir = base_output_dir / optimization_subdir
        if opt_dir.exists():
            results["optimization"] = self.validate_optimization_outputs(
                opt_dir, source_data_id=source_data_id
            )

        return results

    def _validate_file(
        self,
        file_path: Path,
        file_type: str,
        expected: bool,
    ) -> OutputFileValidation:
        """
        Validate a single output file.

        Args:
            file_path: Path to file
            file_type: Expected file type (TSV, CSV, PDF, etc.)
            expected: Whether file is required

        Returns:
            Validation result for file
        """
        file_path = Path(file_path)
        result = OutputFileValidation(
            file_path=file_path,
            file_type=file_type,
            expected=expected,
        )

        # Check existence
        result.exists = file_path.exists()

        if not result.exists:
            if expected:
                result.validation_message = f"Required file missing: {file_path.name}"
                result.validation_passed = False
            else:
                result.validation_message = f"Optional file not found: {file_path.name}"
                result.validation_passed = True  # OK if optional
            return result

        # File exists - validate further
        try:
            result.file_size_bytes = file_path.stat().st_size

            # Check extension matches file type
            expected_exts = self.required_extensions.get(file_type, [])
            if expected_exts and file_path.suffix.lower() not in expected_exts:
                result.validation_message = (
                    f"Extension mismatch: expected one of {expected_exts}, got {file_path.suffix}"
                )
                result.validation_passed = False
                return result

            # For tabular files, check row/column counts
            if file_type in ["TSV", "CSV"]:
                result.n_rows, result.n_columns = self._get_table_dimensions(
                    file_path, file_type
                )

            # Calculate checksum
            result.checksum_md5 = self._calculate_md5(file_path)

            result.validation_message = f"Valid {file_type} file ({result.file_size_bytes} bytes)"
            result.validation_passed = True

        except Exception as e:
            result.validation_message = f"Error validating file: {str(e)}"
            result.validation_passed = False

        return result

    def _get_table_dimensions(self, file_path: Path, file_type: str) -> Tuple[int, int]:
        """Get row and column counts for tabular files."""
        if file_type == "TSV":
            df = pd.read_csv(file_path, sep="\t", nrows=1)
            n_cols = len(df.columns)
            # Count rows without loading entire file
            with open(file_path) as f:
                n_rows = sum(1 for _ in f) - 1  # Subtract header
        elif file_type == "CSV":
            df = pd.read_csv(file_path, nrows=1)
            n_cols = len(df.columns)
            with open(file_path) as f:
                n_rows = sum(1 for _ in f) - 1
        else:
            raise ValueError(f"Unsupported tabular file type: {file_type}")

        return n_rows, n_cols

    def _calculate_md5(self, file_path: Path) -> str:
        """Calculate MD5 checksum of file."""
        hash_md5 = hashlib.md5()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()

    def validate_output_prefix(
        self,
        output_dir: Path,
        expected_prefix: str,
        file_patterns: List[str],
    ) -> Tuple[bool, List[str]]:
        """
        Validate that output files use the expected prefix.

        Args:
            output_dir: Directory containing output files
            expected_prefix: Expected file prefix (e.g., 'v10_maxprooptblock_long__results_')
            file_patterns: List of glob patterns to check (e.g., ['*.pdf', '*.png'])

        Returns:
            Tuple of (all_valid: bool, misnamed_files: List[str])

        Examples:
            >>> validator = ExperimentalAnalysisValidator()
            >>> prefix = validator.generate_output_prefix(
            ...     "plate_designs_v10_maxprooptblock_long__results"
            ... )
            >>> valid, errors = validator.validate_output_prefix(
            ...     Path("outputs/clustering"),
            ...     prefix,
            ...     ["clustered_heatmap_*.pdf"]
            ... )
            >>> assert valid or len(errors) > 0
        """
        output_dir = Path(output_dir)
        misnamed_files = []

        for pattern in file_patterns:
            for file_path in output_dir.glob(pattern):
                # Check if filename starts with expected prefix
                if not file_path.name.startswith(expected_prefix):
                    misnamed_files.append(
                        f"{file_path.name} (expected prefix: {expected_prefix})"
                    )

        return len(misnamed_files) == 0, misnamed_files

    def _generate_summary(self, validation: AnalysisOutputValidation) -> str:
        """Generate human-readable validation summary."""
        lines = [
            f"Analysis Output Validation: {validation.analysis_id}",
            f"Output Directory: {validation.output_directory}",
            f"Timestamp: {validation.validation_timestamp}",
            "",
            "Files Summary:",
            f"  Expected: {validation.n_expected}",
            f"  Found: {validation.n_found}",
            f"  Missing: {validation.n_missing}",
            "",
        ]

        if validation.n_missing > 0:
            lines.append("Missing Required Files:")
            for f in validation.files_validated:
                if f.expected and not f.exists:
                    lines.append(f"  ❌ {f.file_path.name}")
            lines.append("")

        if validation.overall_passed:
            lines.append("✅ Validation PASSED - All required files present")
        else:
            lines.append("❌ Validation FAILED - Missing required files")

        return "\n".join(lines)

    def export_validation_report(
        self,
        validation: AnalysisOutputValidation,
        output_file: Path,
        format: str = "json",
    ) -> None:
        """
        Export validation results to file.

        Args:
            validation: Validation results
            output_file: Output file path
            format: Output format ("json", "yaml", "markdown")
        """
        output_file = Path(output_file)

        if format == "json":
            # Convert to dict
            report = {
                "analysis_id": validation.analysis_id,
                "output_directory": str(validation.output_directory),
                "validation_timestamp": validation.validation_timestamp,
                "overall_passed": validation.overall_passed,
                "n_expected": validation.n_expected,
                "n_found": validation.n_found,
                "n_missing": validation.n_missing,
                "files": [
                    {
                        "file_path": str(f.file_path),
                        "file_type": f.file_type,
                        "expected": f.expected,
                        "exists": f.exists,
                        "file_size_bytes": f.file_size_bytes,
                        "n_rows": f.n_rows,
                        "n_columns": f.n_columns,
                        "checksum_md5": f.checksum_md5,
                        "validation_passed": f.validation_passed,
                        "validation_message": f.validation_message,
                    }
                    for f in validation.files_validated
                ],
            }

            with open(output_file, "w") as f:
                json.dump(report, f, indent=2)

        elif format == "markdown":
            with open(output_file, "w") as f:
                f.write(validation.validation_summary)
                f.write("\n\n## Detailed File Listing\n\n")
                f.write("| File | Type | Expected | Exists | Size (bytes) | Status |\n")
                f.write("|------|------|----------|--------|--------------|--------|\n")
                for file_val in validation.files_validated:
                    status = "✅" if file_val.validation_passed else "❌"
                    exists = "✅" if file_val.exists else "❌"
                    expected = "Yes" if file_val.expected else "No"
                    size = str(file_val.file_size_bytes) if file_val.file_size_bytes else "-"
                    f.write(
                        f"| {file_val.file_path.name} | {file_val.file_type} | "
                        f"{expected} | {exists} | {size} | {status} |\n"
                    )

        else:
            raise ValueError(f"Unsupported format: {format}")
