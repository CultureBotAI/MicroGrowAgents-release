#!/usr/bin/env python3
"""Validate experimental data merges for consistency and quality.

This script performs automated validation checks on merged experimental datasets
to ensure data integrity, consistent condition sets, and proper outlier filtering.

Usage:
    # Validate v10 experimental data
    python scripts/validate_data_merge.py \\
        --od600 outputs/.../replicate_statistics_absolute.tsv \\
        --nd outputs/.../replicate_statistics_nd_absolute.tsv \\
        --mode absolute

    # Run validation with custom thresholds
    python scripts/validate_data_merge.py \\
        --od600 <OD600_FILE> \\
        --nd <ND_FILE> \\
        --nd-threshold 10.0 \\
        --expected-conditions 69
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List, Tuple
import pandas as pd


class DataMergeValidator:
    """Validator for experimental data merges.

    Performs comprehensive validation checks on OD600 and Nd datasets
    including condition consistency, outlier detection, and data quality.
    """

    def __init__(
        self,
        od600_file: Path,
        nd_file: Path,
        mode: str = "absolute",
        nd_threshold: float = 10.0,
        expected_conditions: int = 69,
    ):
        """Initialize validator.

        Parameters
        ----------
        od600_file : Path
            Path to OD600 replicate statistics file
        nd_file : Path
            Path to Nd replicate statistics file
        mode : str, default="absolute"
            Analysis mode: "absolute" or "relative"
        nd_threshold : float, default=10.0
            Maximum Nd value (µM) before considering outlier
        expected_conditions : int, default=69
            Expected number of conditions in original design
        """
        self.od600_file = Path(od600_file)
        self.nd_file = Path(nd_file)
        self.mode = mode
        self.nd_threshold = nd_threshold
        self.expected_conditions = expected_conditions

        # Results
        self.checks_passed: List[str] = []
        self.checks_failed: List[str] = []
        self.warnings: List[str] = []

    def _get_measurement_col(self, measurement: str) -> str:
        """Get measurement column name based on mode."""
        if self.mode == "absolute":
            return f"{measurement}_t3_absolute_mean"
        elif self.mode == "relative":
            return f"{measurement}_t3_fold_change_mean"
        else:
            raise ValueError(f"Unknown mode: {self.mode}")

    def check_files_exist(self) -> bool:
        """Check if input files exist."""
        if not self.od600_file.exists():
            self.checks_failed.append(f"OD600 file not found: {self.od600_file}")
            return False

        if not self.nd_file.exists():
            self.checks_failed.append(f"Nd file not found: {self.nd_file}")
            return False

        self.checks_passed.append("✓ All input files exist")
        return True

    def check_condition_counts(
        self,
        od_df: pd.DataFrame,
        nd_df: pd.DataFrame
    ) -> bool:
        """Check condition counts match expectations."""
        od_count = len(od_df)
        nd_count = len(nd_df)

        # Check OD600 count
        if od_count != self.expected_conditions:
            self.warnings.append(
                f"⚠️  OD600 has {od_count} conditions, expected {self.expected_conditions}"
            )

        # Check Nd count
        if nd_count != self.expected_conditions:
            self.warnings.append(
                f"⚠️  Nd has {nd_count} conditions, expected {self.expected_conditions}"
            )

        # Check if counts match each other
        if od_count != nd_count:
            self.warnings.append(
                f"⚠️  Condition count mismatch: OD600={od_count}, Nd={nd_count}"
            )

        self.checks_passed.append(
            f"✓ Condition counts: OD600={od_count}, Nd={nd_count}"
        )
        return True

    def check_condition_id_consistency(
        self,
        od_df: pd.DataFrame,
        nd_df: pd.DataFrame
    ) -> bool:
        """Check Condition_ID consistency between datasets."""
        od_ids = set(od_df["Condition_ID"])
        nd_ids = set(nd_df["Condition_ID"])

        # Check for conditions in OD600 but not in Nd
        od_only = od_ids - nd_ids
        if od_only:
            self.warnings.append(
                f"⚠️  {len(od_only)} conditions in OD600 but not in Nd: {sorted(od_only)}"
            )

        # Check for conditions in Nd but not in OD600
        nd_only = nd_ids - od_ids
        if nd_only:
            self.warnings.append(
                f"⚠️  {len(nd_only)} conditions in Nd but not in OD600: {sorted(nd_only)}"
            )

        # Check overlap
        overlap = od_ids & nd_ids
        overlap_pct = len(overlap) / max(len(od_ids), len(nd_ids)) * 100

        self.checks_passed.append(
            f"✓ Condition ID overlap: {len(overlap)}/{max(len(od_ids), len(nd_ids))} "
            f"({overlap_pct:.1f}%)"
        )

        return len(od_only) == 0 and len(nd_only) == 0

    def check_nd_outliers(self, nd_df: pd.DataFrame) -> Tuple[bool, List[str]]:
        """Check for Nd outliers above threshold.

        Returns
        -------
        Tuple[bool, List[str]]
            (has_outliers, outlier_condition_ids)
        """
        nd_col = self._get_measurement_col("Nd_uM")
        outliers = nd_df[nd_df[nd_col] > self.nd_threshold]

        outlier_ids = []
        if len(outliers) > 0:
            outlier_ids = outliers["Condition_ID"].tolist()
            self.warnings.append(
                f"⚠️  {len(outliers)} Nd outliers detected (> {self.nd_threshold} µM):"
            )
            for _, row in outliers.iterrows():
                nd_val = row[nd_col]
                self.warnings.append(f"    {row['Condition_ID']}: Nd = {nd_val:.2f} µM")

            return True, outlier_ids
        else:
            self.checks_passed.append(
                f"✓ No Nd outliers detected (threshold: {self.nd_threshold} µM)"
            )
            return False, []

    def check_measurement_ranges(
        self,
        od_df: pd.DataFrame,
        nd_df: pd.DataFrame
    ) -> bool:
        """Check if measurement values are in expected ranges."""
        # Check OD600 range
        od_col = self._get_measurement_col("OD600")
        od_min = od_df[od_col].min()
        od_max = od_df[od_col].max()
        od_mean = od_df[od_col].mean()

        if od_min < 0:
            self.checks_failed.append(
                f"✗ Negative OD600 values detected: min = {od_min:.3f}"
            )

        if od_max > 3.0:
            self.warnings.append(
                f"⚠️  Very high OD600 detected: max = {od_max:.3f}"
            )

        self.checks_passed.append(
            f"✓ OD600 range: {od_min:.3f} to {od_max:.3f} (mean: {od_mean:.3f})"
        )

        # Check Nd range
        nd_col = self._get_measurement_col("Nd_uM")
        nd_min = nd_df[nd_col].min()
        nd_max = nd_df[nd_col].max()
        nd_mean = nd_df[nd_col].mean()

        self.checks_passed.append(
            f"✓ Nd range: {nd_min:.2f} to {nd_max:.2f} µM (mean: {nd_mean:.2f})"
        )

        return True

    def check_missing_values(
        self,
        od_df: pd.DataFrame,
        nd_df: pd.DataFrame
    ) -> bool:
        """Check for missing values in critical columns.

        Note: Missing CV (coefficient of variation) values are expected when
        there are no replicates and are not considered failures.
        """
        # Define critical columns (exclude CV and other optional columns)
        critical_cols = ["Condition_ID"]

        # Check OD600 - only critical columns
        od_missing = od_df[critical_cols].isnull().sum()
        if od_missing.any():
            self.checks_failed.append(
                f"✗ Missing values in OD600 critical columns:\n{od_missing[od_missing > 0]}"
            )
            return False

        # Check Nd - only critical columns
        nd_missing = nd_df[critical_cols].isnull().sum()
        if nd_missing.any():
            self.checks_failed.append(
                f"✗ Missing values in Nd critical columns:\n{nd_missing[nd_missing > 0]}"
            )
            return False

        # Check if measurement columns have missing values
        od_col = self._get_measurement_col("OD600")
        nd_col = self._get_measurement_col("Nd_uM")

        if od_col in od_df.columns and od_df[od_col].isnull().any():
            self.checks_failed.append(
                f"✗ Missing values in OD600 measurement column: {od_col}"
            )
            return False

        if nd_col in nd_df.columns and nd_df[nd_col].isnull().any():
            self.checks_failed.append(
                f"✗ Missing values in Nd measurement column: {nd_col}"
            )
            return False

        # Report optional missing values as info (not failure)
        od_optional_missing = od_df.isnull().sum()
        od_optional_missing = od_optional_missing[
            (od_optional_missing > 0) & (~od_optional_missing.index.isin(critical_cols + [od_col]))
        ]
        if len(od_optional_missing) > 0:
            self.warnings.append(
                f"⚠️  Optional columns with missing values in OD600 (e.g., CV): {len(od_optional_missing)} columns"
            )

        nd_optional_missing = nd_df.isnull().sum()
        nd_optional_missing = nd_optional_missing[
            (nd_optional_missing > 0) & (~nd_optional_missing.index.isin(critical_cols + [nd_col]))
        ]
        if len(nd_optional_missing) > 0:
            self.warnings.append(
                f"⚠️  Optional columns with missing values in Nd (e.g., CV): {len(nd_optional_missing)} columns"
            )

        self.checks_passed.append("✓ No missing values in critical columns")
        return True

    def check_duplicates(
        self,
        od_df: pd.DataFrame,
        nd_df: pd.DataFrame
    ) -> bool:
        """Check for duplicate Condition_IDs."""
        # Check OD600
        od_dupes = od_df["Condition_ID"].duplicated()
        if od_dupes.any():
            dup_ids = od_df.loc[od_dupes, "Condition_ID"].tolist()
            self.checks_failed.append(
                f"✗ Duplicate Condition_IDs in OD600 data: {dup_ids}"
            )
            return False

        # Check Nd
        nd_dupes = nd_df["Condition_ID"].duplicated()
        if nd_dupes.any():
            dup_ids = nd_df.loc[nd_dupes, "Condition_ID"].tolist()
            self.checks_failed.append(
                f"✗ Duplicate Condition_IDs in Nd data: {dup_ids}"
            )
            return False

        self.checks_passed.append("✓ No duplicate Condition_IDs detected")
        return True

    def validate(self) -> bool:
        """Run all validation checks.

        Returns
        -------
        bool
            True if all critical checks pass, False otherwise
        """
        print("=" * 80)
        print("DATA MERGE VALIDATION")
        print("=" * 80)
        print()
        print(f"OD600 file: {self.od600_file}")
        print(f"Nd file: {self.nd_file}")
        print(f"Mode: {self.mode}")
        print(f"Nd outlier threshold: {self.nd_threshold} µM")
        print(f"Expected conditions: {self.expected_conditions}")
        print()

        # Check 1: Files exist
        if not self.check_files_exist():
            self.print_results()
            return False

        # Load data
        print("Loading data...")
        od_df = pd.read_csv(self.od600_file, sep="\t")
        nd_df = pd.read_csv(self.nd_file, sep="\t")
        print(f"  OD600: {len(od_df)} conditions")
        print(f"  Nd: {len(nd_df)} conditions")
        print()

        # Run checks
        print("Running validation checks...\n")

        self.check_condition_counts(od_df, nd_df)
        self.check_condition_id_consistency(od_df, nd_df)
        self.check_nd_outliers(nd_df)
        self.check_measurement_ranges(od_df, nd_df)
        self.check_missing_values(od_df, nd_df)
        self.check_duplicates(od_df, nd_df)

        # Print results
        self.print_results()

        return len(self.checks_failed) == 0

    def print_results(self) -> None:
        """Print validation results."""
        print()
        print("=" * 80)
        print("VALIDATION RESULTS")
        print("=" * 80)
        print()

        # Print passed checks
        if self.checks_passed:
            print("PASSED CHECKS:")
            for msg in self.checks_passed:
                print(f"  {msg}")
            print()

        # Print warnings
        if self.warnings:
            print("WARNINGS:")
            for msg in self.warnings:
                print(f"  {msg}")
            print()

        # Print failed checks
        if self.checks_failed:
            print("FAILED CHECKS:")
            for msg in self.checks_failed:
                print(f"  {msg}")
            print()

        # Summary
        total_checks = len(self.checks_passed) + len(self.checks_failed)
        print(f"Summary: {len(self.checks_passed)}/{total_checks} checks passed")

        if len(self.checks_failed) == 0:
            print("\n✓ VALIDATION PASSED")
        else:
            print("\n✗ VALIDATION FAILED")

        print("=" * 80)


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Validate experimental data merges for consistency and quality"
    )
    parser.add_argument(
        "--od600",
        type=Path,
        required=True,
        help="Path to OD600 replicate statistics TSV file"
    )
    parser.add_argument(
        "--nd",
        type=Path,
        required=True,
        help="Path to Nd replicate statistics TSV file"
    )
    parser.add_argument(
        "--mode",
        type=str,
        default="absolute",
        choices=["absolute", "relative"],
        help="Analysis mode (default: absolute)"
    )
    parser.add_argument(
        "--nd-threshold",
        type=float,
        default=10.0,
        help="Nd outlier threshold in µM (default: 10.0)"
    )
    parser.add_argument(
        "--expected-conditions",
        type=int,
        default=69,
        help="Expected number of conditions in design (default: 69)"
    )

    args = parser.parse_args()

    # Run validation
    validator = DataMergeValidator(
        od600_file=args.od600,
        nd_file=args.nd,
        mode=args.mode,
        nd_threshold=args.nd_threshold,
        expected_conditions=args.expected_conditions,
    )

    success = validator.validate()

    # Exit with appropriate code
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
