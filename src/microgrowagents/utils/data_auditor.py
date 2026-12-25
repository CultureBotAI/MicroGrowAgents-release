"""Statistical data audit capabilities.

Provides schema validation, statistics, and outlier detection for data files.
"""

from pathlib import Path
from typing import Any, Dict, List

import pandas as pd


class DataAuditor:
    """Statistical data audit capabilities.

    Examples:
        >>> from tempfile import NamedTemporaryFile
        >>> with NamedTemporaryFile(mode='w', suffix='.tsv', delete=False) as f:
        ...     _ = f.write("col1\\tcol2\\n1\\t2\\n3\\t4\\n")
        ...     temp_path = Path(f.name)
        >>> auditor = DataAuditor()
        >>> auditor.validate_data_schema(temp_path, ["col1", "col2"])
        True
        >>> temp_path.unlink()
    """

    def validate_data_schema(
        self, data_path: Path, expected_columns: List[str]
    ) -> bool:
        """Validate TSV/CSV schema against expected columns.

        Args:
            data_path: Path to TSV or CSV file
            expected_columns: List of expected column names

        Returns:
            True if schema matches, False otherwise

        Examples:
            >>> from tempfile import NamedTemporaryFile
            >>> with NamedTemporaryFile(mode='w', suffix='.tsv', delete=False) as f:
            ...     _ = f.write("a\\tb\\tc\\n1\\t2\\t3\\n")
            ...     temp_path = Path(f.name)
            >>> auditor = DataAuditor()
            >>> auditor.validate_data_schema(temp_path, ["a", "b", "c"])
            True
            >>> auditor.validate_data_schema(temp_path, ["a", "b", "d"])
            False
            >>> temp_path.unlink()
        """
        if not data_path.exists():
            return False

        # Determine separator
        sep = "\t" if data_path.suffix == ".tsv" else ","

        df = pd.read_csv(data_path, sep=sep, nrows=0)
        actual_columns = df.columns.tolist()

        return set(expected_columns) == set(actual_columns)

    def compute_statistics(self, data_path: Path) -> Dict[str, float]:
        """Compute summary statistics for numeric columns.

        Args:
            data_path: Path to TSV or CSV file

        Returns:
            Dictionary with statistics (mean, std, min, max, etc.)

        Examples:
            >>> from tempfile import NamedTemporaryFile
            >>> with NamedTemporaryFile(mode='w', suffix='.tsv', delete=False) as f:
            ...     _ = f.write("value\\n1.0\\n2.0\\n3.0\\n4.0\\n5.0\\n")
            ...     temp_path = Path(f.name)
            >>> auditor = DataAuditor()
            >>> stats = auditor.compute_statistics(temp_path)
            >>> abs(stats["mean"] - 3.0) < 0.01
            True
            >>> temp_path.unlink()
        """
        sep = "\t" if data_path.suffix == ".tsv" else ","

        df = pd.read_csv(data_path, sep=sep)

        # Get numeric columns only
        numeric_df = df.select_dtypes(include=["number"])

        if numeric_df.empty:
            return {}

        stats = {
            "mean": float(numeric_df.mean().mean()),
            "std": float(numeric_df.std().mean()),
            "min": float(numeric_df.min().min()),
            "max": float(numeric_df.max().max()),
            "median": float(numeric_df.median().median()),
        }

        return stats

    def compare_distributions(
        self, data_v1: Path, data_v2: Path, columns: List[str]
    ) -> Dict[str, float]:
        """Statistical distribution comparison between two datasets.

        Args:
            data_v1: Path to first dataset
            data_v2: Path to second dataset
            columns: Columns to compare

        Returns:
            Dictionary with comparison metrics

        Note:
            This is a placeholder for future statistical testing integration.
            Currently returns empty dict.
        """
        # TODO: Implement KS test, correlation, drift score
        return {}

    def detect_outliers(
        self, data_path: Path, method: str = "iqr"
    ) -> List[Dict[str, Any]]:
        """Detect outliers in data using IQR method.

        Args:
            data_path: Path to TSV or CSV file
            method: Outlier detection method (currently only "iqr" supported)

        Returns:
            List of outlier records with row index and values

        Examples:
            >>> from tempfile import NamedTemporaryFile
            >>> with NamedTemporaryFile(mode='w', suffix='.tsv', delete=False) as f:
            ...     _ = f.write("value\\n1.0\\n2.0\\n3.0\\n100.0\\n")
            ...     temp_path = Path(f.name)
            >>> auditor = DataAuditor()
            >>> outliers = auditor.detect_outliers(temp_path)
            >>> len(outliers) > 0
            True
            >>> temp_path.unlink()
        """
        sep = "\t" if data_path.suffix == ".tsv" else ","

        df = pd.read_csv(data_path, sep=sep)
        numeric_df = df.select_dtypes(include=["number"])

        if numeric_df.empty:
            return []

        outliers = []

        if method == "iqr":
            for col in numeric_df.columns:
                Q1 = numeric_df[col].quantile(0.25)
                Q3 = numeric_df[col].quantile(0.75)
                IQR = Q3 - Q1

                lower_bound = Q1 - 1.5 * IQR
                upper_bound = Q3 + 1.5 * IQR

                # Find outlier rows
                outlier_mask = (numeric_df[col] < lower_bound) | (
                    numeric_df[col] > upper_bound
                )

                for idx in df[outlier_mask].index:
                    outliers.append(
                        {
                            "row": int(idx),
                            "column": col,
                            "value": float(df.loc[idx, col]),
                            "lower_bound": float(lower_bound),
                            "upper_bound": float(upper_bound),
                        }
                    )

        return outliers
