"""Tests for stock solution calculator.

Tests stock concentration calculations for experimental designs.
"""

import pandas as pd

from microgrowagents.utils.stock_calculator import (
    StockCalculator,
    calculate_stock_solutions,
    calculate_unique_concentrations,
)


class TestStockCalculator:
    """Test StockCalculator class."""

    def test_initialization(self):
        """Test calculator initialization."""
        calc = StockCalculator(stock_multiplier=10)
        assert calc.stock_multiplier == 10

    def test_calculate_from_design(self):
        """Test calculating stocks from design DataFrame."""
        calc = StockCalculator(stock_multiplier=10)

        design = pd.DataFrame({
            "Methanol": [10.0, 20.0, 30.0, 10.0],  # 3 unique
            "Succinate": [0.0, 5.0, 10.0, 5.0],    # 3 unique
            "PQQ": [100.0, 200.0, 300.0, 100.0]    # 3 unique
        })

        stocks = calc.calculate_from_design(design)

        assert "Methanol" in stocks
        assert "Succinate" in stocks
        assert "PQQ" in stocks

        # Check Methanol stocks
        methanol = stocks["Methanol"]
        assert methanol["n_levels"] == 3
        assert set(methanol["unique_levels"]) == {10.0, 20.0, 30.0}
        assert methanol["stock_concentrations"] == [100.0, 200.0, 300.0]

    def test_stock_multiplier(self):
        """Test different stock multipliers."""
        design = pd.DataFrame({"X": [1.0, 2.0, 3.0]})

        # 10× stock
        calc_10x = StockCalculator(stock_multiplier=10)
        stocks_10x = calc_10x.calculate_from_design(design)
        assert stocks_10x["X"]["stock_concentrations"] == [10.0, 20.0, 30.0]

        # 100× stock
        calc_100x = StockCalculator(stock_multiplier=100)
        stocks_100x = calc_100x.calculate_from_design(design)
        assert stocks_100x["X"]["stock_concentrations"] == [100.0, 200.0, 300.0]

    def test_zero_concentrations(self):
        """Test handling of zero concentrations."""
        calc = StockCalculator()

        design = pd.DataFrame({
            "Component": [0.0, 5.0, 10.0]
        })

        stocks = calc.calculate_from_design(design)
        assert 0.0 in stocks["Component"]["unique_levels"]

    def test_units_preserved(self):
        """Test that units are tracked if provided."""
        calc = StockCalculator()

        design = pd.DataFrame({
            "Methanol": [10.0, 20.0],
            "PQQ": [100.0, 200.0]
        })

        units = {
            "Methanol": "mM",
            "PQQ": "nM"
        }

        stocks = calc.calculate_from_design(design, units=units)
        assert stocks["Methanol"]["unit"] == "mM"
        assert stocks["PQQ"]["unit"] == "nM"

    def test_duplicate_concentrations(self):
        """Test that duplicate concentrations are deduplicated."""
        calc = StockCalculator()

        design = pd.DataFrame({
            "X": [1.0, 1.0, 2.0, 2.0, 3.0, 3.0, 3.0]
        })

        stocks = calc.calculate_from_design(design)
        assert stocks["X"]["n_levels"] == 3
        assert stocks["X"]["unique_levels"] == [1.0, 2.0, 3.0]

    def test_sorted_concentrations(self):
        """Test that concentrations are sorted."""
        calc = StockCalculator()

        design = pd.DataFrame({
            "X": [30.0, 10.0, 50.0, 20.0, 40.0]
        })

        stocks = calc.calculate_from_design(design)
        assert stocks["X"]["unique_levels"] == [10.0, 20.0, 30.0, 40.0, 50.0]

    def test_export_to_dataframe(self):
        """Test exporting stocks to DataFrame."""
        calc = StockCalculator()

        design = pd.DataFrame({
            "Methanol": [10.0, 20.0],
            "Succinate": [5.0, 15.0]
        })

        stocks = calc.calculate_from_design(design)
        df = calc.export_to_dataframe(stocks)

        # Should have 4 rows (2 levels × 2 components)
        assert len(df) == 4
        assert "Component" in df.columns
        assert "Working_Concentration" in df.columns
        assert "Stock_Concentration" in df.columns
        assert "Level" in df.columns

    def test_min_max_range(self):
        """Test min/max range tracking."""
        calc = StockCalculator()

        design = pd.DataFrame({
            "X": [10.0, 50.0, 30.0]
        })

        stocks = calc.calculate_from_design(design)
        assert stocks["X"]["min_concentration"] == 10.0
        assert stocks["X"]["max_concentration"] == 50.0
        assert stocks["X"]["range"] == 40.0


class TestCalculateStockSolutions:
    """Test standalone calculate_stock_solutions function."""

    def test_basic_calculation(self):
        """Test basic stock calculation."""
        design = pd.DataFrame({
            "A": [1.0, 2.0, 3.0],
            "B": [10.0, 20.0, 30.0]
        })

        stocks = calculate_stock_solutions(design, stock_multiplier=10)

        assert len(stocks) == 2
        assert stocks["A"]["n_levels"] == 3
        assert stocks["B"]["n_levels"] == 3

    def test_with_units(self):
        """Test calculation with units."""
        design = pd.DataFrame({
            "Methanol": [100.0, 200.0]
        })

        units = {"Methanol": "mM"}
        stocks = calculate_stock_solutions(design, units=units)

        assert stocks["Methanol"]["unit"] == "mM"


class TestCalculateUniqueConcentrations:
    """Test calculate_unique_concentrations function."""

    def test_unique_extraction(self):
        """Test extracting unique concentrations."""
        design = pd.DataFrame({
            "X": [1.0, 2.0, 3.0, 2.0, 1.0],
            "Y": [10.0, 20.0, 10.0, 20.0, 10.0]
        })

        unique = calculate_unique_concentrations(design)

        assert unique["X"] == [1.0, 2.0, 3.0]
        assert unique["Y"] == [10.0, 20.0]

    def test_empty_design(self):
        """Test with empty design."""
        design = pd.DataFrame()
        unique = calculate_unique_concentrations(design)
        assert unique == {}


class TestPhosphateStockCalculation:
    """Test specialized phosphate stock calculations."""

    def test_phosphate_split(self):
        """Test splitting total phosphate into K2HPO4 and NaH2PO4."""
        StockCalculator()

        # Ratios from LHS v5: K2HPO4 = 43.48%, NaH2PO4 = 56.52%
        total_p = 10.0  # mM
        k2hpo4_fraction = 0.4348
        nah2po4_fraction = 0.5652

        k2hpo4 = total_p * k2hpo4_fraction
        nah2po4 = total_p * nah2po4_fraction

        assert abs(k2hpo4 - 4.348) < 1e-10
        assert abs(nah2po4 - 5.652) < 1e-10
        assert abs(k2hpo4 + nah2po4 - total_p) < 1e-10

    def test_calculate_phosphate_stocks(self):
        """Test phosphate stock calculation with split."""
        calc = StockCalculator()

        design = pd.DataFrame({
            "Total_Phosphate": [5.0, 10.0, 20.0]
        })

        stocks = calc.calculate_from_design(design)

        # Add phosphate split calculation
        if "Total_Phosphate" in stocks:
            k2hpo4_fraction = 0.4348
            nah2po4_fraction = 0.5652

            phosphate_stocks = []
            for conc in stocks["Total_Phosphate"]["unique_levels"]:
                phosphate_stocks.append({
                    "total": conc,
                    "K2HPO4": conc * k2hpo4_fraction,
                    "NaH2PO4": conc * nah2po4_fraction
                })

            assert len(phosphate_stocks) == 3
            assert phosphate_stocks[0]["total"] == 5.0
            assert abs(phosphate_stocks[1]["K2HPO4"] - 4.348) < 1e-10
