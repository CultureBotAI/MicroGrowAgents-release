"""
Tests for bioavailability predictions combining precipitation and chelation.

Tests integrated predictions of free (bioavailable) Nd³⁺ accounting for:
1. Precipitation as Nd(PO₄) (loss mechanism)
2. Over-chelation by citrate (binding mechanism)

Author: MicroGrowAgents Team
Date: 2026-03-18
"""

import pytest
from microgrowagents.chemistry.bioavailability import (
    BioavailabilityPredictor,
)


class TestBioavailabilityPredictor:
    """Test integrated bioavailability predictions."""

    def setup_method(self):
        """Initialize predictor for each test."""
        self.predictor = BioavailabilityPredictor()

    def test_v12_bioavailability(self):
        """
        Test V12 formulation (LOW precipitation risk).

        V12: 2 µM Nd, 45 mM PO₄, 45 µM citrate
        Citrate/Nd = 22.5:1 (high ratio)
        Expected: LOW precipitation, but significant chelation (~98% bound)
        """
        formulation = {
            "Neodymium": {"concentration": 2.0, "unit": "µM"},
            "K2HPO4": {"concentration": 45, "unit": "mM"},
            "Sodium_citrate": {"concentration": 45.0, "unit": "µM"},
            "pH": 7.0
        }

        result = self.predictor.predict_bioavailable_fraction(formulation)

        assert result["total_nd"] == pytest.approx(2.0, rel=0.01)
        # LOW precipitation risk, so minimal precipitation
        assert result["precipitated_nd"] < 0.1
        # High citrate ratio, so significant chelation
        assert result["chelated_nd"] > 1.8
        # Free Nd should be low (~2%)
        assert result["free_nd"] < 0.2
        # Main limiting factor is chelation, not precipitation
        assert result["limiting_factor"] == "chelation"

    def test_v10_bioavailability(self):
        """
        Test V10 formulation (MEDIUM precipitation risk).

        V10: 5.5 µM Nd, 25 mM PO₄, 45 µM citrate
        Citrate/Nd = 8.2:1 (marginal ratio)
        Expected: MEDIUM precipitation + moderate chelation
        """
        formulation = {
            "Neodymium": {"concentration": 5.5, "unit": "µM"},
            "K2HPO4": {"concentration": 25, "unit": "mM"},
            "Sodium_citrate": {"concentration": 45.0, "unit": "µM"},
            "pH": 7.0
        }

        result = self.predictor.predict_bioavailable_fraction(formulation)

        assert result["total_nd"] == pytest.approx(5.5, rel=0.01)
        # MEDIUM precipitation risk - some loss expected
        assert result["precipitated_nd"] > 0.1
        # Marginal citrate ratio - moderate chelation
        assert result["chelated_nd"] > 2.0
        # Bioavailable fraction should be reduced
        assert result["bioavailable_fraction"] < 0.5
        # Could be limited by either precipitation or chelation
        assert result["limiting_factor"] in ["precipitation", "chelation"]

    def test_20um_nd_high_risk(self):
        """
        Test NEW 20 µM Nd design (HIGH precipitation risk).

        20 µM Nd, 25 mM PO₄, 45 µM citrate
        Citrate/Nd = 2.25:1 (SEVERE under-chelation)
        Expected: HIGH precipitation, insufficient citrate protection
        """
        formulation = {
            "Neodymium": {"concentration": 20.0, "unit": "µM"},
            "K2HPO4": {"concentration": 25, "unit": "mM"},
            "Sodium_citrate": {"concentration": 45.0, "unit": "µM"},
            "pH": 7.0
        }

        result = self.predictor.predict_bioavailable_fraction(formulation)

        assert result["total_nd"] == pytest.approx(20.0, rel=0.01)
        # HIGH precipitation risk - significant loss
        assert result["precipitated_nd"] > 5.0
        # Bioavailable fraction should be very low
        assert result["bioavailable_fraction"] < 0.3
        # Limiting factor should be precipitation
        assert result["limiting_factor"] == "precipitation"

    def test_20um_nd_with_optimal_citrate(self):
        """
        Test 20 µM Nd with OPTIMAL citrate (300 µM).

        20 µM Nd, 25 mM PO₄, 300 µM citrate
        Citrate/Nd = 15:1 (OPTIMAL ratio)

        This test demonstrates the REAL TRADE-OFF:
        - 15:1 citrate/Nd prevents precipitation (goal achieved)
        - BUT 300 µM citrate strongly chelates Nd (binding factor ~300)
        - Result: <1% bioavailable (chelation dominates)

        This is the fundamental challenge: preventing precipitation requires
        high citrate, but high citrate over-chelates and reduces bioavailability.
        There's no "optimal" that maximizes both - must choose priorities.
        """
        formulation = {
            "Neodymium": {"concentration": 20.0, "unit": "µM"},
            "K2HPO4": {"concentration": 25, "unit": "mM"},
            "Sodium_citrate": {"concentration": 300.0, "unit": "µM"},
            "pH": 7.0
        }

        result = self.predictor.predict_bioavailable_fraction(formulation)

        # With 15:1 citrate/Nd, precipitation is reduced
        assert result["precipitated_nd"] < 8.0  # Better than 45 µM citrate (HIGH precip)

        # BUT bioavailability is VERY LOW due to strong chelation
        # Binding factor = 300 µM / 1 µM (Kd) = 300
        # Fraction free = 1/(1+300) ≈ 0.33%
        assert result["bioavailable_fraction"] < 0.01  # <1% free (over-chelation)

        # Main limiting factor is now CHELATION (not precipitation)
        assert result["limiting_factor"] == "chelation"

        # This demonstrates the precipitation-bioavailability trade-off:
        # Can prevent precipitation OR maintain bioavailability, but not both with citrate alone

    def test_bioavailability_normalizes_units(self):
        """Nd given in mM must produce same result as equivalent µM."""
        formulation_um = {
            "Neodymium": {"concentration": 5.5, "unit": "µM"},
            "K2HPO4": {"concentration": 25, "unit": "mM"},
            "Sodium_citrate": {"concentration": 45.0, "unit": "µM"},
            "pH": 7.0
        }
        formulation_mm = {
            "Neodymium": {"concentration": 0.0055, "unit": "mM"},
            "K2HPO4": {"concentration": 25, "unit": "mM"},
            "Sodium_citrate": {"concentration": 0.045, "unit": "mM"},
            "pH": 7.0
        }
        result_um = self.predictor.predict_bioavailable_fraction(formulation_um)
        result_mm = self.predictor.predict_bioavailable_fraction(formulation_mm)
        assert result_um["free_nd"] == pytest.approx(result_mm["free_nd"], rel=0.01)

    def test_bioavailability_rejects_missing_unit(self):
        """Missing unit on Nd must raise ValueError."""
        formulation = {
            "Neodymium": {"concentration": 5.5},
            "K2HPO4": {"concentration": 25, "unit": "mM"},
            "pH": 7.0
        }
        with pytest.raises(ValueError, match="unit"):
            self.predictor.predict_bioavailable_fraction(formulation)

    def test_generate_formulation_warnings_high_risk(self):
        """Test warning generation for high precipitation risk."""
        formulation = {
            "Neodymium": {"concentration": 20.0, "unit": "µM"},
            "K2HPO4": {"concentration": 25, "unit": "mM"},
            "Sodium_citrate": {"concentration": 45.0, "unit": "µM"},
            "pH": 7.0
        }

        warnings = self.predictor.generate_formulation_warnings(formulation)

        # Should generate warnings
        assert len(warnings) > 0
        # Should mention precipitation or citrate
        warnings_text = " ".join(warnings).lower()
        assert "precipitation" in warnings_text or "citrate" in warnings_text

    def test_generate_formulation_warnings_safe(self):
        """Test warning generation for safe formulation."""
        formulation = {
            "Neodymium": {"concentration": 2.0, "unit": "µM"},
            "K2HPO4": {"concentration": 45, "unit": "mM"},
            "Sodium_citrate": {"concentration": 45.0, "unit": "µM"},
            "pH": 7.0
        }

        warnings = self.predictor.generate_formulation_warnings(formulation)

        # May have warnings about chelation but not precipitation
        # Or no warnings at all for optimal formulation
        if len(warnings) > 0:
            warnings_text = " ".join(warnings).lower()
            assert "high" not in warnings_text or "severe" not in warnings_text

    def test_recommend_citrate_level(self):
        """Recommended citrate must not produce HIGH precipitation risk."""
        rec = self.predictor.recommend_citrate_level(5.5)
        assert rec["predicted_precip_risk"] != "HIGH"
        assert rec["predicted_bioavail_fraction"] > 0
        assert rec["candidates_tested"] > 0

    def test_recommend_citrate_level_self_consistent(self):
        """Recommended citrate must be consistent with the predictor's own assessment."""
        rec = self.predictor.recommend_citrate_level(20.0, phosphate_range=(15, 75))
        # Verify by running the predictor at the recommended point
        formulation = {
            "Neodymium": {"concentration": 20.0, "unit": "µM"},
            "K2HPO4": {"concentration": 75, "unit": "mM"},
            "Sodium_citrate": {"concentration": rec["optimal_citrate"], "unit": "µM"},
            "pH": 7.0,
        }
        result = self.predictor.predict_bioavailable_fraction(formulation)
        precip_risk = result.get("precipitation_risk", {}).get("risk_level", "UNKNOWN")
        # The recommendation should match what the predictor returns
        assert precip_risk == rec["predicted_precip_risk"]

    def test_recommend_phosphate_level(self):
        """
        Test phosphate recommendation given Nd and citrate.

        For 20 µM Nd with 300 µM citrate, should recommend safe PO₄ level.
        """
        result = self.predictor.recommend_phosphate_level(
            nd_target=20.0,
            citrate_range=(200, 400)
        )

        assert "max_phosphate" in result
        assert "rationale" in result

        # Max phosphate should be reasonable (not negative, not too high)
        assert 10 <= result["max_phosphate"] <= 75


class TestEdgeCases:
    """Test edge cases and error handling."""

    def setup_method(self):
        """Initialize predictor for each test."""
        self.predictor = BioavailabilityPredictor()

    def test_zero_neodymium(self):
        """Test with zero Nd concentration."""
        formulation = {
            "Neodymium": {"concentration": 0.0, "unit": "µM"},
            "K2HPO4": {"concentration": 25, "unit": "mM"},
            "Sodium_citrate": {"concentration": 45.0, "unit": "µM"},
            "pH": 7.0
        }

        result = self.predictor.predict_bioavailable_fraction(formulation)

        assert result["total_nd"] == 0.0
        assert result["free_nd"] == 0.0
        assert result["bioavailable_fraction"] == 0.0
        assert result["limiting_factor"] == "none"

    def test_no_citrate(self):
        """
        Test with no citrate (no chelation).

        Should be limited only by precipitation.
        """
        formulation = {
            "Neodymium": {"concentration": 10.0, "unit": "µM"},
            "K2HPO4": {"concentration": 25, "unit": "mM"},
            "pH": 7.0
        }

        result = self.predictor.predict_bioavailable_fraction(formulation)

        # No chelation, so limiting factor should be precipitation (if any)
        assert result["chelated_nd"] == 0.0
        assert result["limiting_factor"] in ["precipitation", "none"]

    def test_very_low_nd(self):
        """Test with very low Nd (0.1 µM)."""
        formulation = {
            "Neodymium": {"concentration": 0.1, "unit": "µM"},
            "K2HPO4": {"concentration": 25, "unit": "mM"},
            "Sodium_citrate": {"concentration": 10.0, "unit": "µM"},
            "pH": 7.0
        }

        result = self.predictor.predict_bioavailable_fraction(formulation)

        # Very low Nd should have low precipitation risk
        assert result["precipitated_nd"] < 0.05
        # Should be mostly affected by chelation if any
        assert result["limiting_factor"] in ["chelation", "none"]

    def test_dysprosium_only_formulation(self):
        """Dysprosium-only formulation must produce a valid bioavailability result."""
        formulation = {
            "Dysprosium": {"concentration": 5.0, "unit": "µM"},
            "K2HPO4": {"concentration": 25, "unit": "mM"},
            "Sodium_citrate": {"concentration": 45.0, "unit": "µM"},
            "pH": 7.0
        }
        result = self.predictor.predict_bioavailable_fraction(formulation)
        assert result["total_nd"] == pytest.approx(5.0, rel=0.01)
        assert result["free_nd"] > 0
        assert result["bioavailable_fraction"] > 0

    def test_no_lanthanide_returns_zero(self):
        """Formulation without any lanthanide returns zero bioavailability."""
        formulation = {
            "K2HPO4": {"concentration": 25, "unit": "mM"},
            "pH": 7.0
        }
        result = self.predictor.predict_bioavailable_fraction(formulation)
        assert result["total_nd"] == 0.0
        assert result["limiting_factor"] == "none"


class TestIntegration:
    """Test integration between precipitation and chelation modules."""

    def setup_method(self):
        """Initialize predictor for each test."""
        self.predictor = BioavailabilityPredictor()

    def test_precipitation_calculator_integration(self):
        """Test that precipitation calculator is properly integrated."""
        assert self.predictor.precipitation_calc is not None

        # Test that we can call precipitation methods
        result = self.predictor.precipitation_calc.calculate_saturation_state(
            nd_conc=5.0,
            po4_conc=25.0,
            ph=7.0,
            citrate_conc=50.0
        )
        assert "risk_level" in result

    def test_chelation_calculator_integration(self):
        """Test that chelation calculator is properly integrated."""
        assert self.predictor.chelation_calc is not None

        # Test that we can call chelation methods
        result = self.predictor.chelation_calc.calculate_free_metal(
            total_metal=5.0,
            chelators={"citrate": 50.0},
            metal="Nd3+"
        )
        assert "fraction_free" in result

    def test_combined_prediction_consistency(self):
        """
        Test that combined prediction is consistent.

        precipitated_nd + chelated_nd + free_nd should ≈ total_nd
        """
        formulation = {
            "Neodymium": {"concentration": 10.0, "unit": "µM"},
            "K2HPO4": {"concentration": 25, "unit": "mM"},
            "Sodium_citrate": {"concentration": 100.0, "unit": "µM"},
            "pH": 7.0
        }

        result = self.predictor.predict_bioavailable_fraction(formulation)

        # Mass balance check (allow some tolerance for rounding)
        total_accounted = (
            result["precipitated_nd"] +
            result["chelated_nd"] +
            result["free_nd"]
        )
        assert total_accounted == pytest.approx(result["total_nd"], rel=0.1)
