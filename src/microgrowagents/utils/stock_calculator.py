"""Stock solution calculator for experimental designs.

Calculates stock solution concentrations from experimental designs,
compatible with existing LHS output formats.

Author: MicroGrowAgents Team
"""

from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd


class StockCalculator:
    """
    Calculator for stock solution concentrations.

    Calculates unique concentration levels and stock concentrations
    for each component in an experimental design.

    Attributes:
        stock_multiplier: Stock concentration multiplier (default: 10×)

    Examples:
        >>> calc = StockCalculator(stock_multiplier=10)
        >>> design = pd.DataFrame({"Methanol": [10.0, 20.0, 30.0]})
        >>> stocks = calc.calculate_from_design(design)
        >>> stocks["Methanol"]["n_levels"]
        3
        >>> stocks["Methanol"]["stock_concentrations"]
        [100.0, 200.0, 300.0]
    """

    def __init__(self, stock_multiplier: int = 10):
        """
        Initialize StockCalculator.

        Args:
            stock_multiplier: Concentration multiplier for stocks (default: 10×)
        """
        self.stock_multiplier = stock_multiplier

    def calculate_from_design(
        self,
        design: pd.DataFrame,
        units: Optional[Dict[str, str]] = None
    ) -> Dict[str, Dict[str, Any]]:
        """
        Calculate stock solutions from design DataFrame.

        Args:
            design: Design matrix with component concentrations
            units: Optional dictionary mapping component names to units

        Returns:
            Dictionary mapping component names to stock information

        Examples:
            >>> calc = StockCalculator()
            >>> design = pd.DataFrame({
            ...     "Methanol": [10.0, 20.0, 10.0],
            ...     "PQQ": [100.0, 200.0, 300.0]
            ... })
            >>> stocks = calc.calculate_from_design(design)
            >>> stocks["Methanol"]["n_levels"]
            2
            >>> sorted(stocks["Methanol"]["unique_levels"])
            [10.0, 20.0]
        """
        stocks = {}

        for component in design.columns:
            # Get unique concentrations (sorted)
            unique_concs = sorted(set(design[component].values))

            # Calculate stock concentrations
            stock_concs = [c * self.stock_multiplier for c in unique_concs]

            # Build stock info
            stock_info = {
                "unique_levels": unique_concs,
                "n_levels": len(unique_concs),
                "stock_concentrations": stock_concs,
                "min_concentration": min(unique_concs),
                "max_concentration": max(unique_concs),
                "range": max(unique_concs) - min(unique_concs)
            }

            # Add unit if provided
            if units and component in units:
                stock_info["unit"] = units[component]

            stocks[component] = stock_info

        return stocks

    def export_to_dataframe(
        self,
        stocks: Dict[str, Dict[str, Any]]
    ) -> pd.DataFrame:
        """
        Export stock information to DataFrame.

        Args:
            stocks: Dictionary of stock information

        Returns:
            DataFrame with stock solution details

        Examples:
            >>> calc = StockCalculator()
            >>> design = pd.DataFrame({"X": [1.0, 2.0]})
            >>> stocks = calc.calculate_from_design(design)
            >>> df = calc.export_to_dataframe(stocks)
            >>> len(df)
            2
            >>> "Component" in df.columns
            True
        """
        rows = []

        for component, info in stocks.items():
            for level_idx, (working_conc, stock_conc) in enumerate(
                zip(info["unique_levels"], info["stock_concentrations"])
            ):
                row = {
                    "Component": component,
                    "Level": level_idx + 1,
                    "Working_Concentration": working_conc,
                    "Stock_Concentration": stock_conc
                }

                # Add unit if present
                if "unit" in info:
                    row["Unit"] = info["unit"]

                rows.append(row)

        return pd.DataFrame(rows)

    def calculate_phosphate_stocks(
        self,
        total_phosphate_levels: List[float],
        k2hpo4_fraction: float = 0.4348,
        nah2po4_fraction: float = 0.5652
    ) -> List[Dict[str, float]]:
        """
        Calculate individual phosphate stocks from total phosphate.

        Uses fixed ratio approach from LHS v5:
        - K2HPO4 = 43.48% of total
        - NaH2PO4 = 56.52% of total

        Args:
            total_phosphate_levels: List of total phosphate concentrations
            k2hpo4_fraction: Fraction of K2HPO4 (default: 0.4348)
            nah2po4_fraction: Fraction of NaH2PO4 (default: 0.5652)

        Returns:
            List of dictionaries with split concentrations

        Examples:
            >>> calc = StockCalculator()
            >>> levels = [10.0, 20.0]
            >>> stocks = calc.calculate_phosphate_stocks(levels)
            >>> len(stocks)
            2
            >>> abs(stocks[0]["K2HPO4"] - 4.348) < 0.001
            True
        """
        phosphate_stocks = []

        for total_conc in total_phosphate_levels:
            k2hpo4_conc = total_conc * k2hpo4_fraction
            nah2po4_conc = total_conc * nah2po4_fraction

            phosphate_stocks.append({
                "total": total_conc,
                "K2HPO4": k2hpo4_conc,
                "NaH2PO4": nah2po4_conc,
                "stock_10x_total": total_conc * self.stock_multiplier,
                "stock_10x_K2HPO4": k2hpo4_conc * self.stock_multiplier,
                "stock_10x_NaH2PO4": nah2po4_conc * self.stock_multiplier
            })

        return phosphate_stocks


def calculate_stock_solutions(
    design: pd.DataFrame,
    stock_multiplier: int = 10,
    units: Optional[Dict[str, str]] = None
) -> Dict[str, Dict[str, Any]]:
    """
    Calculate stock solutions from design (convenience function).

    Args:
        design: Design matrix with component concentrations
        stock_multiplier: Stock concentration multiplier
        units: Optional units for each component

    Returns:
        Dictionary mapping component names to stock information

    Examples:
        >>> design = pd.DataFrame({"X": [1.0, 2.0, 3.0]})
        >>> stocks = calculate_stock_solutions(design, stock_multiplier=10)
        >>> stocks["X"]["n_levels"]
        3
        >>> stocks["X"]["stock_concentrations"]
        [10.0, 20.0, 30.0]
    """
    calc = StockCalculator(stock_multiplier=stock_multiplier)
    return calc.calculate_from_design(design, units=units)


def calculate_unique_concentrations(
    design: pd.DataFrame
) -> Dict[str, List[float]]:
    """
    Extract unique concentrations for each component.

    Args:
        design: Design matrix

    Returns:
        Dictionary mapping component names to sorted unique concentrations

    Examples:
        >>> design = pd.DataFrame({
        ...     "A": [1.0, 2.0, 1.0, 3.0],
        ...     "B": [10.0, 20.0, 10.0, 20.0]
        ... })
        >>> unique = calculate_unique_concentrations(design)
        >>> unique["A"]
        [1.0, 2.0, 3.0]
        >>> unique["B"]
        [10.0, 20.0]
    """
    unique_concs = {}

    for component in design.columns:
        unique_concs[component] = sorted(set(design[component].values))

    return unique_concs


def export_stock_solutions_tsv(
    stocks: Dict[str, Dict[str, Any]],
    output_path: Path,
    exclude_components: Optional[List[str]] = None
):
    """
    Export stock solutions to TSV file.

    Args:
        stocks: Dictionary of stock information
        output_path: Output file path
        exclude_components: Components to exclude (e.g., ["Total_Phosphate"])

    Examples:
        >>> # design = pd.DataFrame({"X": [1.0, 2.0]})
        >>> # stocks = calculate_stock_solutions(design)
        >>> # export_stock_solutions_tsv(stocks, Path("stocks.tsv"))
    """
    if exclude_components is None:
        exclude_components = []

    rows = []

    for component, info in stocks.items():
        if component in exclude_components:
            continue

        for level_idx, (working_conc, stock_conc) in enumerate(
            zip(info["unique_levels"], info["stock_concentrations"])
        ):
            row = {
                "Component": component,
                "Level": level_idx + 1,
                "Working_Concentration": working_conc,
                "Stock_10x_Concentration": stock_conc,
            }

            if "unit" in info:
                row["Unit"] = info["unit"]

            rows.append(row)

    df = pd.DataFrame(rows)
    df.to_csv(output_path, sep='\t', index=False)


def export_phosphate_stock_recipe(
    phosphate_stocks: List[Dict[str, float]],
    output_path: Path
):
    """
    Export phosphate stock recipes to TSV file.

    Args:
        phosphate_stocks: List of phosphate stock dictionaries
        output_path: Output file path

    Examples:
        >>> # calc = StockCalculator()
        >>> # stocks = calc.calculate_phosphate_stocks([10.0, 20.0])
        >>> # export_phosphate_stock_recipe(stocks, Path("phosphate.tsv"))
    """
    rows = []

    for level_idx, stock in enumerate(phosphate_stocks):
        rows.append({
            "Level": level_idx + 1,
            "Total_Phosphate_mM": stock["total"],
            "K2HPO4_mM": stock["K2HPO4"],
            "NaH2PO4_mM": stock["NaH2PO4"],
            "Stock_10x_Total_mM": stock["stock_10x_total"],
            "Stock_10x_K2HPO4_mM": stock["stock_10x_K2HPO4"],
            "Stock_10x_NaH2PO4_mM": stock["stock_10x_NaH2PO4"]
        })

    df = pd.DataFrame(rows)
    df.to_csv(output_path, sep='\t', index=False)
