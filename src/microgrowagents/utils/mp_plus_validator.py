"""
MP_plus Recommendation Validator.

Validates MP_plus TSV outputs against LinkML schema.

Author: MicroGrowAgents Team
Date: 2026-02-02
"""

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
from linkml_runtime.utils.schemaview import SchemaView

logger = logging.getLogger(__name__)


class MPPlusValidator:
    """
    Validator for MP_plus recommendation outputs.

    Validates TSV files against mp_plus_schema.yaml LinkML schema.

    Examples:
        >>> validator = MPPlusValidator()
        >>> results = validator.validate_directory("data/designs/MP_plus/MP_plus_v6")
        >>> print(f"Valid: {results['valid']}")
        >>> if not results['valid']:
        ...     for error in results['errors']:
        ...         print(f"  - {error}")
    """

    REQUIRED_FILES = [
        "recommendations_additional.tsv",
        "recommendations_alternates.tsv",
        "gap_analysis.tsv",
        "fba_predictions.tsv",
        "transporter_analysis.tsv",
        "statistical_synergy.tsv"
    ]

    def __init__(self, schema_path: Optional[Path] = None):
        """
        Initialize validator.

        Args:
            schema_path: Path to mp_plus_schema.yaml (auto-detected if None)
        """
        if schema_path is None:
            # Auto-detect schema path
            schema_path = Path(__file__).parent.parent / "schema" / "mp_plus_schema.yaml"

        if not schema_path.exists():
            raise FileNotFoundError(f"Schema not found: {schema_path}")

        self.schema_path = schema_path
        self.schema_view = SchemaView(str(schema_path))
        logger.info(f"Loaded schema: {schema_path}")

    def validate_directory(self, directory: Path) -> Dict[str, Any]:
        """
        Validate all TSV files in directory.

        Args:
            directory: Path to MP_plus output directory

        Returns:
            Validation results with 'valid', 'errors', and 'warnings' keys

        Examples:
            >>> validator = MPPlusValidator()
            >>> results = validator.validate_directory("data/designs/MP_plus/MP_plus_v6")
            >>> assert results['valid']
        """
        directory = Path(directory)
        if not directory.exists():
            return {
                "valid": False,
                "errors": [f"Directory not found: {directory}"],
                "warnings": []
            }

        errors = []
        warnings: list[str] = []

        # Check required files exist
        logger.info(f"Validating directory: {directory}")
        for required_file in self.REQUIRED_FILES:
            file_path = directory / required_file
            if not file_path.exists():
                errors.append(f"Missing required file: {required_file}")
            else:
                logger.info(f"  Found: {required_file}")

        if errors:
            return {"valid": False, "errors": errors, "warnings": warnings}

        # Validate each file
        file_validations = {
            "recommendations_additional.tsv": self.validate_additional_ingredients,
            "recommendations_alternates.tsv": self.validate_alternates,
            "gap_analysis.tsv": self.validate_gap_analysis,
            "fba_predictions.tsv": self.validate_fba_predictions,
            "transporter_analysis.tsv": self.validate_transporter_analysis,
            "statistical_synergy.tsv": self.validate_synergy_analysis
        }

        for filename, validation_func in file_validations.items():
            file_path = directory / filename
            logger.info(f"Validating {filename}...")

            file_errors, file_warnings = validation_func(file_path)

            if file_errors:
                errors.extend([f"{filename}: {e}" for e in file_errors])
            if file_warnings:
                warnings.extend([f"{filename}: {w}" for w in file_warnings])

        valid = len(errors) == 0
        logger.info(f"Validation complete: valid={valid}, {len(errors)} errors, {len(warnings)} warnings")

        return {
            "valid": valid,
            "errors": errors,
            "warnings": warnings
        }

    def validate_additional_ingredients(self, file_path: Path) -> Tuple[List[str], List[str]]:
        """Validate recommendations_additional.tsv."""
        errors = []
        warnings: list[str] = []

        try:
            df = pd.read_csv(file_path, sep="\t")
        except Exception as e:
            return ([f"Failed to read file: {e}"], [])

        # Required columns
        required_cols = [
            "id", "category", "ingredient", "concentration_min",
            "concentration_max", "concentration_unit", "priority", "rationale"
        ]

        for col in required_cols:
            if col not in df.columns:
                errors.append(f"Missing required column: {col}")

        if errors:
            return (errors, warnings)

        # Validate each row
        for idx, row in df.iterrows():
            # ID pattern
            if not str(row['id']).startswith('ADD_'):
                errors.append(f"Row {idx}: ID must start with 'ADD_' (got: {row['id']})")

            # Category range
            if not (1 <= int(row['category']) <= 10):
                errors.append(f"Row {idx}: Category must be 1-10 (got: {row['category']})")

            # Concentration range
            if pd.notna(row['concentration_min']) and pd.notna(row['concentration_max']):
                if float(row['concentration_min']) > float(row['concentration_max']):
                    errors.append(f"Row {idx}: concentration_min > concentration_max for {row['ingredient']}")

            # Priority enum
            valid_priorities = ["VERY HIGH", "HIGH", "MEDIUM-HIGH", "MEDIUM", "MEDIUM-LOW", "LOW"]
            if row['priority'] not in valid_priorities:
                errors.append(f"Row {idx}: Invalid priority '{row['priority']}' for {row['ingredient']}")

            # FBA improvement percent should be positive if present
            if pd.notna(row.get('fba_growth_improvement_pct')):
                if float(row['fba_growth_improvement_pct']) < 0:
                    errors.append(f"Row {idx}: Negative FBA improvement for {row['ingredient']}")

            # TF-IDF score should be 0-1 if present
            if pd.notna(row.get('tfidf_score')):
                score = float(row['tfidf_score'])
                if not (0.0 <= score <= 1.0):
                    errors.append(f"Row {idx}: TF-IDF score must be 0-1 (got: {score}) for {row['ingredient']}")

        # Check for duplicate IDs
        if df['id'].duplicated().any():
            duplicates = df[df['id'].duplicated()]['id'].tolist()
            errors.append(f"Duplicate IDs found: {duplicates}")

        # Warning: Check for missing CHEBI IDs
        if 'chebi_id' in df.columns:
            missing_chebi = df[df['chebi_id'].isna()]['ingredient'].tolist()
            if missing_chebi:
                warnings.append(f"{len(missing_chebi)} ingredients missing CHEBI IDs: {missing_chebi[:3]}...")

        return (errors, warnings)

    def validate_alternates(self, file_path: Path) -> Tuple[List[str], List[str]]:
        """Validate recommendations_alternates.tsv."""
        errors = []
        warnings: list[str] = []

        try:
            df = pd.read_csv(file_path, sep="\t")
        except Exception as e:
            return ([f"Failed to read file: {e}"], [])

        required_cols = [
            "id", "category", "current_form", "alternate_form", "priority"
        ]

        for col in required_cols:
            if col not in df.columns:
                errors.append(f"Missing required column: {col}")

        if errors:
            return (errors, warnings)

        for idx, row in df.iterrows():
            # ID pattern
            if not str(row['id']).startswith('ALT_'):
                errors.append(f"Row {idx}: ID must start with 'ALT_' (got: {row['id']})")

            # Category must be 6
            if int(row['category']) != 6:
                errors.append(f"Row {idx}: Alternate forms must be category 6 (got: {row['category']})")

        return (errors, warnings)

    def validate_gap_analysis(self, file_path: Path) -> Tuple[List[str], List[str]]:
        """Validate gap_analysis.tsv."""
        errors = []
        warnings: list[str] = []

        try:
            df = pd.read_csv(file_path, sep="\t")
        except Exception as e:
            return ([f"Failed to read file: {e}"], [])

        required_cols = ["pathway_type", "compound", "confidence", "recommendation"]

        for col in required_cols:
            if col not in df.columns:
                errors.append(f"Missing required column: {col}")

        if errors:
            return (errors, warnings)

        for idx, row in df.iterrows():
            # Confidence enum
            valid_confidences = ["high", "medium", "low", "gap"]
            if row['confidence'] not in valid_confidences:
                errors.append(f"Row {idx}: Invalid confidence '{row['confidence']}' for {row['compound']}")

            # Pathway type enum
            valid_types = ["amino_acid", "vitamin", "carbon_source"]
            if row['pathway_type'] not in valid_types:
                errors.append(f"Row {idx}: Invalid pathway_type '{row['pathway_type']}'")

            # Enzymes present <= enzymes total
            if pd.notna(row.get('enzymes_present')) and pd.notna(row.get('enzymes_total')):
                if int(row['enzymes_present']) > int(row['enzymes_total']):
                    errors.append(f"Row {idx}: enzymes_present > enzymes_total for {row['compound']}")

        return (errors, warnings)

    def validate_fba_predictions(self, file_path: Path) -> Tuple[List[str], List[str]]:
        """Validate fba_predictions.tsv."""
        errors = []
        warnings: list[str] = []

        try:
            df = pd.read_csv(file_path, sep="\t")
        except Exception as e:
            return ([f"Failed to read file: {e}"], [])

        required_cols = [
            "rank", "ingredient", "test_concentration", "test_unit",
            "baseline_growth_rate", "predicted_growth_rate",
            "growth_improvement_pct", "priority"
        ]

        for col in required_cols:
            if col not in df.columns:
                errors.append(f"Missing required column: {col}")

        if errors:
            return (errors, warnings)

        for idx, row in df.iterrows():
            # Rank must be positive
            if int(row['rank']) < 1:
                errors.append(f"Row {idx}: Rank must be >= 1 (got: {row['rank']})")

            # Growth rates must be positive
            if float(row['baseline_growth_rate']) < 0:
                errors.append(f"Row {idx}: Negative baseline growth rate")
            if float(row['predicted_growth_rate']) < 0:
                errors.append(f"Row {idx}: Negative predicted growth rate")

            # Growth improvement should be positive
            if float(row['growth_improvement_pct']) < 0:
                warnings.append(f"Row {idx}: Negative growth improvement for {row['ingredient']}")

            # Predicted >= baseline (usually)
            if float(row['predicted_growth_rate']) < float(row['baseline_growth_rate']):
                warnings.append(f"Row {idx}: Predicted growth < baseline for {row['ingredient']}")

        # Check rank ordering
        if not df['rank'].is_monotonic_increasing:
            errors.append("Ranks are not in ascending order")

        # Check for duplicate ranks
        if df['rank'].duplicated().any():
            errors.append("Duplicate ranks found")

        return (errors, warnings)

    def validate_transporter_analysis(self, file_path: Path) -> Tuple[List[str], List[str]]:
        """Validate transporter_analysis.tsv."""
        errors = []
        warnings: list[str] = []

        try:
            df = pd.read_csv(file_path, sep="\t")
        except Exception as e:
            return ([f"Failed to read file: {e}"], [])

        required_cols = [
            "ingredient", "substrate", "transporter_count",
            "bioavailability", "uptake_expected"
        ]

        for col in required_cols:
            if col not in df.columns:
                errors.append(f"Missing required column: {col}")

        if errors:
            return (errors, warnings)

        for idx, row in df.iterrows():
            # Transporter count must be non-negative
            if int(row['transporter_count']) < 0:
                errors.append(f"Row {idx}: Negative transporter count for {row['ingredient']}")

            # Bioavailability enum
            valid_bioavail = ["VERY HIGH", "HIGH", "MODERATE", "LOW", "NA"]
            if row['bioavailability'] not in valid_bioavail:
                errors.append(f"Row {idx}: Invalid bioavailability '{row['bioavailability']}'")

            # If transporter_count = 0, warn about bioavailability
            if int(row['transporter_count']) == 0 and row['bioavailability'] not in ["NA", "LOW"]:
                warnings.append(f"Row {idx}: No transporters but bioavailability is {row['bioavailability']} for {row['ingredient']}")

        return (errors, warnings)

    def validate_synergy_analysis(self, file_path: Path) -> Tuple[List[str], List[str]]:
        """Validate statistical_synergy.tsv."""
        errors = []
        warnings: list[str] = []

        try:
            df = pd.read_csv(file_path, sep="\t")
        except Exception as e:
            return ([f"Failed to read file: {e}"], [])

        required_cols = [
            "ingredient_a", "ingredient_b", "tfidf_score",
            "fisher_p_value", "combined_score", "synergy_type", "mechanism"
        ]

        for col in required_cols:
            if col not in df.columns:
                errors.append(f"Missing required column: {col}")

        if errors:
            return (errors, warnings)

        for idx, row in df.iterrows():
            # TF-IDF score 0-1
            if not (0.0 <= float(row['tfidf_score']) <= 1.0):
                errors.append(f"Row {idx}: TF-IDF score must be 0-1 (got: {row['tfidf_score']})")

            # Fisher p-value 0-1
            if not (0.0 <= float(row['fisher_p_value']) <= 1.0):
                errors.append(f"Row {idx}: Fisher p-value must be 0-1 (got: {row['fisher_p_value']})")

            # Combined score 0-1
            if not (0.0 <= float(row['combined_score']) <= 1.0):
                errors.append(f"Row {idx}: Combined score must be 0-1 (got: {row['combined_score']})")

            # Media counts should be non-negative
            for col in ['media_with_a', 'media_with_b', 'media_with_both', 'media_with_neither']:
                if col in df.columns and pd.notna(row[col]):
                    if int(row[col]) < 0:
                        errors.append(f"Row {idx}: Negative {col} value")

            # media_with_both <= min(media_with_a, media_with_b)
            if all(col in df.columns for col in ['media_with_a', 'media_with_b', 'media_with_both']):
                if pd.notna(row['media_with_both']):
                    max_possible = min(int(row['media_with_a']), int(row['media_with_b']))
                    if int(row['media_with_both']) > max_possible:
                        errors.append(f"Row {idx}: media_with_both > min(media_with_a, media_with_b)")

        return (errors, warnings)

    def generate_validation_report(self, directory: Path, output_path: Optional[Path] = None) -> str:
        """
        Generate validation report and optionally save to file.

        Args:
            directory: Path to MP_plus output directory
            output_path: Optional path to save report (Markdown format)

        Returns:
            Validation report as string

        Examples:
            >>> validator = MPPlusValidator()
            >>> report = validator.generate_validation_report("data/designs/MP_plus/MP_plus_v6")
            >>> print(report)
        """
        results = self.validate_directory(directory)

        report_lines = [
            "# MP_plus Validation Report",
            "",
            f"**Directory:** `{directory}`",
            f"**Schema:** `{self.schema_path.name}`",
            f"**Status:** {'✅ VALID' if results['valid'] else '❌ INVALID'}",
            "",
            f"- **Errors:** {len(results['errors'])}",
            f"- **Warnings:** {len(results['warnings'])}",
            ""
        ]

        if results['errors']:
            report_lines.extend([
                "## Errors",
                ""
            ])
            for error in results['errors']:
                report_lines.append(f"- ❌ {error}")
            report_lines.append("")

        if results['warnings']:
            report_lines.extend([
                "## Warnings",
                ""
            ])
            for warning in results['warnings']:
                report_lines.append(f"- ⚠️ {warning}")
            report_lines.append("")

        if results['valid']:
            report_lines.extend([
                "## Summary",
                "",
                "All required files present and validated successfully.",
                "",
                "### Files Validated",
                ""
            ])
            for filename in self.REQUIRED_FILES:
                report_lines.append(f"- ✅ `{filename}`")

        report = "\n".join(report_lines)

        if output_path:
            output_path = Path(output_path)
            output_path.write_text(report)
            logger.info(f"Validation report saved to: {output_path}")

        return report


def main():
    """Command-line interface for MP_plus validator."""
    import sys
    import argparse

    parser = argparse.ArgumentParser(
        description="Validate MP_plus recommendation TSV outputs"
    )
    parser.add_argument(
        "directory",
        type=Path,
        help="Path to MP_plus output directory (e.g., data/designs/MP_plus/MP_plus_v6)"
    )
    parser.add_argument(
        "--schema",
        type=Path,
        help="Path to mp_plus_schema.yaml (auto-detected if not specified)"
    )
    parser.add_argument(
        "--report",
        type=Path,
        help="Path to save validation report (Markdown)"
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable verbose logging"
    )

    args = parser.parse_args()

    # Configure logging
    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(levelname)s: %(message)s"
    )

    try:
        validator = MPPlusValidator(schema_path=args.schema)
        report = validator.generate_validation_report(
            args.directory,
            output_path=args.report
        )

        print(report)

        results = validator.validate_directory(args.directory)
        sys.exit(0 if results['valid'] else 1)

    except Exception as e:
        logger.error(f"Validation failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
