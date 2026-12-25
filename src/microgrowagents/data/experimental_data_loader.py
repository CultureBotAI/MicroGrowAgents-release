#!/usr/bin/env python3
"""Unified data loading pipeline for experimental measurements.

This module provides a consistent interface for loading, filtering, and merging
experimental data from multiple sources (OD600, Nd_uM, etc.).

Features:
- Consistent outlier filtering before merge
- Data validation and quality checks
- Standardized output format
- Detailed logging of data processing steps

Usage:
    from microgrowagents.data.experimental_data_loader import ExperimentalDataLoader

    # Load and merge OD600 + Nd data
    loader = ExperimentalDataLoader(
        od600_file="outputs/.../replicate_statistics_absolute.tsv",
        nd_file="outputs/.../replicate_statistics_nd_absolute.tsv",
        mode="absolute"
    )
    df = loader.load_and_merge()

    # Access metadata
    print(f"Conditions: {loader.n_conditions}")
    print(f"Outliers removed: {loader.n_outliers_removed}")
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional, Dict, List
import pandas as pd


class ExperimentalDataLoader:
    """Unified loader for experimental measurement data.

    This class handles loading, filtering, and merging of experimental data
    from multiple sources with consistent preprocessing and validation.

    Parameters
    ----------
    od600_file : Path
        Path to OD600 replicate statistics TSV file
    nd_file : Path, optional
        Path to Nd replicate statistics TSV file
    mode : str, default="absolute"
        Analysis mode: "absolute" or "relative"
    nd_outlier_threshold : float, default=10.0
        Maximum Nd value (µM) before considering measurement an outlier
    verbose : bool, default=True
        Print logging messages during data loading

    Attributes
    ----------
    n_conditions : int
        Number of conditions in merged dataset
    n_outliers_removed : int
        Number of outlier conditions filtered out
    outlier_conditions : List[str]
        List of Condition_IDs that were filtered as outliers
    data : pd.DataFrame
        Merged and validated dataset
    """

    def __init__(
        self,
        od600_file: Path,
        nd_file: Optional[Path] = None,
        mode: str = "absolute",
        nd_outlier_threshold: float = 10.0,
        verbose: bool = True,
    ):
        """Initialize data loader."""
        self.od600_file = Path(od600_file)
        self.nd_file = Path(nd_file) if nd_file else None
        self.mode = mode
        self.nd_outlier_threshold = nd_outlier_threshold
        self.verbose = verbose

        # Metadata
        self.n_conditions: int = 0
        self.n_outliers_removed: int = 0
        self.outlier_conditions: List[str] = []
        self.data: Optional[pd.DataFrame] = None

        # Column name templates
        self._od600_col = self._get_measurement_column("OD600")
        self._nd_col = self._get_measurement_column("Nd_uM") if nd_file else None

    def _get_measurement_column(self, measurement: str) -> str:
        """Get the measurement column name based on mode.

        Parameters
        ----------
        measurement : str
            Measurement type (e.g., "OD600", "Nd_uM")

        Returns
        -------
        str
            Column name for the measurement
        """
        if self.mode == "absolute":
            return f"{measurement}_t3_absolute_mean"
        elif self.mode == "relative":
            return f"{measurement}_t3_fold_change_mean"
        else:
            raise ValueError(f"Unknown mode: {self.mode}")

    def load_od600_data(
        self,
        ingredient_cols: Optional[List[str]] = None
    ) -> pd.DataFrame:
        """Load OD600 data.

        Parameters
        ----------
        ingredient_cols : List[str], optional
            List of ingredient column names to include. If None, auto-detect.

        Returns
        -------
        pd.DataFrame
            OD600 data with Condition_ID, ingredients, and OD600 measurement
        """
        if not self.od600_file.exists():
            raise FileNotFoundError(f"OD600 file not found: {self.od600_file}")

        df = pd.read_csv(self.od600_file, sep="\t")

        # Auto-detect ingredient columns if not provided
        if ingredient_cols is None:
            ingredient_cols = [
                col for col in df.columns
                if col.endswith("_first") or col.endswith("_mM_first")
            ]

        # Select columns
        select_cols = ["Condition_ID"] + ingredient_cols + [self._od600_col]
        missing = [col for col in select_cols if col not in df.columns]
        if missing:
            raise ValueError(
                f"Missing columns in OD600 file: {missing}. "
                f"Available: {list(df.columns)}"
            )

        return df[select_cols].copy()

    def load_nd_data(self) -> pd.DataFrame:
        """Load Nd data.

        Returns
        -------
        pd.DataFrame
            Nd data with Condition_ID and Nd measurement
        """
        if self.nd_file is None:
            raise ValueError("No Nd file specified")

        if not self.nd_file.exists():
            raise FileNotFoundError(f"Nd file not found: {self.nd_file}")

        df = pd.read_csv(self.nd_file, sep="\t")

        # Select columns
        select_cols = ["Condition_ID", self._nd_col]
        missing = [col for col in select_cols if col not in df.columns]
        if missing:
            raise ValueError(
                f"Missing columns in Nd file: {missing}. "
                f"Available: {list(df.columns)}"
            )

        return df[select_cols].copy()

    def filter_nd_outliers(self, nd_df: pd.DataFrame) -> pd.DataFrame:
        """Filter Nd outliers based on threshold.

        Parameters
        ----------
        nd_df : pd.DataFrame
            Nd data with Condition_ID and Nd measurement column

        Returns
        -------
        pd.DataFrame
            Filtered Nd data with outliers removed
        """
        n_before = len(nd_df)
        outliers = nd_df[nd_df[self._nd_col] > self.nd_outlier_threshold]

        if len(outliers) > 0:
            self.outlier_conditions = outliers["Condition_ID"].tolist()
            self.n_outliers_removed = len(outliers)

            if self.verbose:
                print(
                    f"\n⚠️  Filtering {len(outliers)} outlier conditions "
                    f"(Nd > +{self.nd_outlier_threshold} µM) BEFORE merge:"
                )
                for _, row in outliers.iterrows():
                    nd_val = row[self._nd_col]
                    print(f"    {row['Condition_ID']}: Nd = {nd_val:.1f} µM")

        nd_filtered = nd_df[nd_df[self._nd_col] <= self.nd_outlier_threshold].copy()
        n_after = len(nd_filtered)

        if self.verbose and n_before != n_after:
            print(f"    Removed: {n_before - n_after} conditions")
            print(f"    Retained for merge: {n_after} conditions\n")

        return nd_filtered

    def merge_datasets(
        self,
        od_df: pd.DataFrame,
        nd_df: pd.DataFrame
    ) -> pd.DataFrame:
        """Merge OD600 and Nd datasets.

        Parameters
        ----------
        od_df : pd.DataFrame
            OD600 data
        nd_df : pd.DataFrame
            Nd data (already filtered)

        Returns
        -------
        pd.DataFrame
            Merged dataset
        """
        merged = od_df.merge(nd_df, on="Condition_ID").dropna()

        # Validation: check if merge preserved expected conditions
        n_final = len(merged)
        n_expected = len(nd_df)

        if n_final != n_expected:
            if self.verbose:
                print(
                    f"⚠️  WARNING: Merge resulted in {n_final} conditions, "
                    f"expected {n_expected}"
                )
                print("    Some Nd conditions may be missing from OD600 dataset\n")
        else:
            if self.verbose:
                print(f"✓ Merge successful: {n_final} conditions retained\n")

        self.n_conditions = n_final
        return merged

    def load_and_merge(
        self,
        ingredient_cols: Optional[List[str]] = None
    ) -> pd.DataFrame:
        """Load and merge all datasets with consistent preprocessing.

        Parameters
        ----------
        ingredient_cols : List[str], optional
            List of ingredient column names to include. If None, auto-detect.

        Returns
        -------
        pd.DataFrame
            Merged and validated dataset
        """
        # Load OD600
        if self.verbose:
            print(f"Loading OD600 data from: {self.od600_file.name}")
        od_df = self.load_od600_data(ingredient_cols)

        # If no Nd file, return OD600 only
        if self.nd_file is None:
            self.n_conditions = len(od_df)
            self.data = od_df
            if self.verbose:
                print(f"✓ Loaded {self.n_conditions} conditions (OD600 only)\n")
            return od_df

        # Load Nd
        if self.verbose:
            print(f"Loading Nd data from: {self.nd_file.name}")
        nd_df = self.load_nd_data()

        # Filter Nd outliers BEFORE merge
        nd_filtered = self.filter_nd_outliers(nd_df)

        # Merge
        merged = self.merge_datasets(od_df, nd_filtered)

        self.data = merged
        return merged

    def get_metadata(self) -> Dict[str, Any]:
        """Get metadata about the loaded data.

        Returns
        -------
        dict
            Metadata including file paths, condition counts, outliers, etc.
        """
        return {
            "od600_file": str(self.od600_file),
            "nd_file": str(self.nd_file) if self.nd_file else None,
            "mode": self.mode,
            "n_conditions": self.n_conditions,
            "n_outliers_removed": self.n_outliers_removed,
            "outlier_conditions": self.outlier_conditions,
            "nd_outlier_threshold": self.nd_outlier_threshold,
            "columns": list(self.data.columns) if self.data is not None else [],
        }

    def validate_data(self) -> bool:
        """Validate loaded data quality.

        Returns
        -------
        bool
            True if data passes validation, False otherwise
        """
        if self.data is None:
            print("✗ No data loaded")
            return False

        # Check for missing values
        missing = self.data.isnull().sum()
        if missing.any():
            print("✗ Missing values detected:")
            print(missing[missing > 0])
            return False

        # Check for duplicate Condition_IDs
        duplicates = self.data["Condition_ID"].duplicated()
        if duplicates.any():
            dup_ids = self.data.loc[duplicates, "Condition_ID"].tolist()
            print(f"✗ Duplicate Condition_IDs: {dup_ids}")
            return False

        # Check measurement ranges
        if self._od600_col in self.data.columns:
            od_min = self.data[self._od600_col].min()
            od_max = self.data[self._od600_col].max()
            if od_min < 0 or od_max > 3.0:
                print(
                    f"⚠️  WARNING: OD600 range unusual: "
                    f"{od_min:.2f} to {od_max:.2f}"
                )

        if self._nd_col and self._nd_col in self.data.columns:
            nd_max = self.data[self._nd_col].max()
            if nd_max > self.nd_outlier_threshold:
                print(
                    f"✗ Nd outliers still present after filtering: "
                    f"max = {nd_max:.2f} µM"
                )
                return False

        if self.verbose:
            print("✓ Data validation passed")

        return True
