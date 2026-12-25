"""
Tests for chelation chemistry calculations.

Tests Kd-based free metal concentration calculations for citrate-Nd³⁺ systems.

Author: MicroGrowAgents Team
Date: 2026-03-18
"""

import pytest
from microgrowagents.chemistry.chelation import (
    ChelationCalculator,
    calculate_citrate_nd_ratio,
)


class TestChelationCalculator:
    """Test chelation calculator."""

    def setup_method(self):
        """Initialize calculator for each test."""
        self.calc = ChelationCalculator()

    def test_kd_database(self):
        """Test that Kd database contains citrate-Nd values."""
        kd_db = self.calc.get_kd_database()

        # Should have citrate-Nd³⁺
        assert "citrate" in kd_db
        assert "Nd3+" in kd_db["citrate"]
        assert kd_db["citrate"]["Nd3+"] == pytest.approx(1e-6, rel=0.1)

        # Should have other metals
        assert "Fe3+" in kd_db["citrate"]
        assert "Ca2+" in kd_db["citrate"]

    def test_calculate_free_metal_no_chelator(self):
        """
        Test free metal calculation with no chelator.

        All metal should be free.
        """
        result = self.calc.calculate_free_metal(
            total_metal=5.5,  # µM
            chelators={},
            metal="Nd3+"
        )

        assert result["free_metal"] == pytest.approx(5.5, rel=0.01)
        assert result["bound_metal"] == pytest.approx(0.0, abs=0.01)
        assert result["fraction_free"] == pytest.approx(1.0, rel=0.01)

    def test_calculate_free_metal_weak_chelation(self):
        """
        Test free metal with weak chelation.

        V12: 2 µM Nd, 45 µM citrate → citrate/Nd = 22.5:1
        Citrate Kd = 1e-6 M (1 µM), so at 45 µM citrate, significant binding occurs.
        Expected: Low fraction free (~2%) due to excess citrate

        Note: "Weak" refers to reversibility (vs EDTA), not lack of binding at µM concentrations.
        """
        result = self.calc.calculate_free_metal(
            total_metal=2.0,  # µM
            chelators={"citrate": 45.0},  # µM
            metal="Nd3+"
        )

        # At 45 µM citrate with Kd=1µM, binding factor = 45, so ~2% free
        assert result["fraction_free"] < 0.05  # Most is chelated
        assert result["free_metal"] < result["total_metal"]
        assert result["bound_metal"] > result["free_metal"]  # More bound than free
        assert result["citrate_nd_ratio"] == pytest.approx(22.5, rel=0.01)

    def test_calculate_free_metal_strong_chelation(self):
        """
        Test free metal with EDTA (strong chelator).

        EDTA has Kd ~10⁻¹⁸ M (much stronger than citrate).
        Expected: Very low fraction free.
        """
        result = self.calc.calculate_free_metal(
            total_metal=5.0,  # µM
            chelators={"EDTA": 10.0},  # µM
            metal="Nd3+"
        )

        # EDTA is very strong, expect <10% free
        assert result["fraction_free"] < 0.1
        assert result["bound_metal"] > result["free_metal"]

    def test_calculate_free_metal_multi_chelator(self):
        """
        Test competitive binding with multiple chelators.

        Citrate + malate (both weak chelators).
        """
        result = self.calc.calculate_free_metal(
            total_metal=5.0,  # µM
            chelators={"citrate": 50.0, "malate": 50.0},  # µM each
            metal="Nd3+"
        )

        # Combined chelation should reduce free metal more than single
        assert result["fraction_free"] < 1.0
        assert result["bound_metal"] > 0
        assert "dominant_chelator" in result

    def test_calculate_citrate_nd_ratio_v10(self):
        """
        Test citrate/Nd ratio for V10 formulation.

        V10: 5.5 µM Nd, 45 µM citrate
        Expected: 8.2:1 (MARGINAL)
        """
        ratio = calculate_citrate_nd_ratio(
            nd_conc=5.5,  # µM
            citrate_conc=45.0  # µM
        )

        assert ratio == pytest.approx(8.18, rel=0.05)

    def test_calculate_citrate_nd_ratio_v12(self):
        """
        Test citrate/Nd ratio for V12 formulation.

        V12: 2 µM Nd, 45 µM citrate
        Expected: 22.5:1 (GOOD)
        """
        ratio = calculate_citrate_nd_ratio(
            nd_conc=2.0,  # µM
            citrate_conc=45.0  # µM
        )

        assert ratio == pytest.approx(22.5, rel=0.01)

    def test_calculate_citrate_nd_ratio_new_20um(self):
        """
        Test citrate/Nd ratio for NEW 20 µM Nd design.

        20 µM Nd, 45 µM citrate
        Expected: 2.25:1 (SEVERE under-chelation)
        """
        ratio = calculate_citrate_nd_ratio(
            nd_conc=20.0,  # µM
            citrate_conc=45.0  # µM
        )

        assert ratio == pytest.approx(2.25, rel=0.01)

    def test_classify_citrate_nd_ratio(self):
        """Test classification of citrate/Nd ratios."""
        # <5:1 → SEVERE
        assert self.calc.classify_citrate_nd_ratio(2.0) == "SEVERE"

        # 5-10:1 → MARGINAL
        assert self.calc.classify_citrate_nd_ratio(8.0) == "MARGINAL"

        # 10-20:1 → OPTIMAL
        assert self.calc.classify_citrate_nd_ratio(15.0) == "OPTIMAL"

        # >20:1 → OVER_CHELATION
        assert self.calc.classify_citrate_nd_ratio(30.0) == "OVER_CHELATION"

    def test_recommend_citrate_for_nd(self):
        """
        Test citrate recommendation for target Nd concentration.

        For 20 µM Nd, should recommend 200-400 µM citrate (10-20:1 ratio).
        """
        result = self.calc.recommend_citrate_for_nd(
            nd_target=20.0  # µM
        )

        assert "min_citrate" in result
        assert "optimal_citrate" in result
        assert "max_citrate" in result

        # Optimal should be 10-20:1 ratio
        assert 200.0 <= result["optimal_citrate"] <= 400.0
        assert result["min_citrate"] < result["optimal_citrate"] < result["max_citrate"]

        # Rationale should mention precipitation + bioavailability trade-off
        assert "rationale" in result
        assert "precipitation" in result["rationale"].lower() or "bioavailability" in result["rationale"].lower()

    def test_malate_alternative(self):
        """
        Test malate as alternative chelator (weaker than citrate).

        Malate Kd ~10⁻⁵ M (10× weaker than citrate ~10⁻⁶ M).
        """
        kd_db = self.calc.get_kd_database()

        assert "malate" in kd_db
        assert "Nd3+" in kd_db["malate"]

        # Malate should be weaker than citrate
        malate_kd = kd_db["malate"]["Nd3+"]
        citrate_kd = kd_db["citrate"]["Nd3+"]
        assert malate_kd > citrate_kd  # Higher Kd = weaker binding


class TestFreeMetalCalculations:
    """Test detailed free metal calculations."""

    def setup_method(self):
        """Initialize calculator for each test."""
        self.calc = ChelationCalculator()

    def test_free_metal_with_excess_chelator(self):
        """
        Test with large excess of chelator.

        1000:1 chelator/metal ratio.
        At 1000 µM citrate with Kd=1µM, binding factor = 1000, so ~0.1% free.
        """
        result = self.calc.calculate_free_metal(
            total_metal=1.0,  # µM
            chelators={"citrate": 1000.0},  # µM
            metal="Nd3+"
        )

        # With 1000× excess over Kd, nearly all is chelated
        assert result["fraction_free"] < 0.01  # <1% free
        assert result["bound_metal"] > 0.99  # >99% bound

    def test_chelator_saturation(self):
        """
        Test chelator saturation calculation.

        If total metal >> chelator, chelator should be saturated.
        """
        result = self.calc.calculate_free_metal(
            total_metal=100.0,  # µM
            chelators={"citrate": 10.0},  # µM (10:1 metal/chelator)
            metal="Nd3+"
        )

        # Chelator saturation should be high
        assert "chelator_saturation" in result
        assert result["chelator_saturation"]["citrate"] > 0.5

    def test_dominant_chelator_identification(self):
        """
        Test identification of dominant chelator.

        EDTA should dominate over citrate.
        """
        result = self.calc.calculate_free_metal(
            total_metal=5.0,  # µM
            chelators={
                "citrate": 50.0,  # µM (weak)
                "EDTA": 1.0  # µM (strong)
            },
            metal="Nd3+"
        )

        # EDTA should be dominant despite lower concentration
        assert result["dominant_chelator"] == "EDTA"


class TestEdgeCases:
    """Test edge cases and error handling."""

    def setup_method(self):
        """Initialize calculator for each test."""
        self.calc = ChelationCalculator()

    def test_zero_metal(self):
        """Test with zero metal concentration."""
        result = self.calc.calculate_free_metal(
            total_metal=0.0,
            chelators={"citrate": 50.0},
            metal="Nd3+"
        )

        assert result["free_metal"] == 0.0
        assert result["bound_metal"] == 0.0
        assert result["fraction_free"] == 0.0

    def test_unknown_metal(self):
        """Test with metal not in database."""
        result = self.calc.calculate_free_metal(
            total_metal=5.0,
            chelators={"citrate": 50.0},
            metal="Unknown"
        )

        # Should handle gracefully (assume no binding or use default)
        assert "error" in result or result["fraction_free"] == 1.0

    def test_unknown_chelator(self):
        """Test with chelator not in database."""
        result = self.calc.calculate_free_metal(
            total_metal=5.0,
            chelators={"unknown_chelator": 50.0},
            metal="Nd3+"
        )

        # Should handle gracefully (skip unknown chelator)
        assert result["free_metal"] <= 5.0

    def test_zero_citrate_ratio(self):
        """Test citrate/Nd ratio with zero Nd."""
        ratio = calculate_citrate_nd_ratio(
            nd_conc=0.0,
            citrate_conc=50.0
        )

        # Should return infinity or very large number
        assert ratio == float('inf') or ratio > 1e6
