"""
Tests for precipitation chemistry calculations.

Tests Nd(PO₄) precipitation risk based on Ksp and ion activity product (Q).

Author: MicroGrowAgents Team
Date: 2026-03-18
"""

import pytest
from microgrowagents.chemistry.precipitation import (
    PrecipitationCalculator,
    calculate_q_over_ksp,
    classify_risk_level,
)


class TestPrecipitationCalculator:
    """Test precipitation calculator."""

    def setup_method(self):
        """Initialize calculator for each test."""
        self.calc = PrecipitationCalculator()

    def test_ksp_database(self):
        """Test that Ksp database contains lanthanide phosphate values."""
        ksp_db = self.calc.get_ksp_database()

        # Should have Nd(PO4)
        assert "Nd(PO4)" in ksp_db
        assert ksp_db["Nd(PO4)"] == pytest.approx(1e-25, rel=1e-2)

        # Should have other lanthanides (estimated)
        assert "Dy(PO4)" in ksp_db
        assert "Pr(PO4)" in ksp_db

    def test_calculate_saturation_state_safe(self):
        """
        Test saturation state for safe (no precipitation) conditions.

        V12 baseline: 2 µM Nd, 45 mM phosphate, 45 µM citrate
        Citrate/Nd = 22.5:1 (good protection)
        Expected: Risk score < 0.2 (LOW risk)
        """
        result = self.calc.calculate_saturation_state(
            nd_conc=2.0,  # µM
            po4_conc=45.0,  # mM
            ph=7.0,
            ionic_strength=0.15,
            citrate_conc=45.0  # µM
        )

        assert result["Q_over_Ksp"] < 0.2  # Empirical LOW threshold
        assert result["risk_level"] == "LOW"
        assert result["predicted_precipitation"] is False
        assert result["citrate_nd_ratio"] == pytest.approx(22.5, rel=0.01)

    def test_calculate_saturation_state_marginal(self):
        """
        Test saturation state for marginal conditions.

        V10 baseline: 5.5 µM Nd, 25 mM phosphate, 45 µM citrate
        Citrate/Nd = 8.2:1 (marginal protection)
        Expected: 0.2 ≤ Risk score < 1.0 (MEDIUM risk)
        """
        result = self.calc.calculate_saturation_state(
            nd_conc=5.5,  # µM
            po4_conc=25.0,  # mM
            ph=7.0,
            ionic_strength=0.15,
            citrate_conc=45.0  # µM
        )

        # Marginal precipitation risk
        assert 0.2 <= result["Q_over_Ksp"] < 1.0
        assert result["risk_level"] == "MEDIUM"
        assert result["citrate_nd_ratio"] == pytest.approx(8.18, rel=0.1)

    def test_calculate_saturation_state_high_risk(self):
        """
        Test saturation state for high precipitation risk.

        NEW 20 µM Nd design: 20 µM Nd, 25 mM phosphate, 45 µM citrate
        Citrate/Nd = 2.25:1 (insufficient protection)
        Expected: Risk score ≥ 1.0 (HIGH risk)
        """
        result = self.calc.calculate_saturation_state(
            nd_conc=20.0,  # µM
            po4_conc=25.0,  # mM
            ph=7.0,
            ionic_strength=0.15,
            citrate_conc=45.0  # µM
        )

        # High precipitation risk expected
        assert result["Q_over_Ksp"] >= 1.0
        assert result["risk_level"] == "HIGH"
        assert result["predicted_precipitation"] is True
        assert result["citrate_nd_ratio"] == pytest.approx(2.25, rel=0.01)

    def test_ph_effect_on_precipitation(self):
        """
        Test pH effect on precipitation risk.

        Lower pH shifts PO₄³⁻ → HPO₄²⁻ → H₂PO₄⁻, reducing precipitation.
        """
        # High pH (7.4) - more PO₄³⁻
        result_high_ph = self.calc.calculate_saturation_state(
            nd_conc=10.0,
            po4_conc=25.0,
            ph=7.4,  # Higher pH
            ionic_strength=0.15,
            citrate_conc=100.0
        )

        # Low pH (6.6) - less PO₄³⁻
        result_low_ph = self.calc.calculate_saturation_state(
            nd_conc=10.0,
            po4_conc=25.0,
            ph=6.6,  # Lower pH
            ionic_strength=0.15,
            citrate_conc=100.0
        )

        # Lower pH should have lower precipitation risk
        assert result_low_ph["Q_over_Ksp"] < result_high_ph["Q_over_Ksp"]

    def test_ionic_strength_correction(self):
        """
        Test that calculations work with different ionic strengths.

        Note: Current empirical model doesn't strongly depend on ionic strength
        (effects are smaller than empirical factors), but parameter is accepted.
        """
        # Low ionic strength
        result_low_is = self.calc.calculate_saturation_state(
            nd_conc=5.0,
            po4_conc=25.0,
            ph=7.0,
            ionic_strength=0.05,  # Low
            citrate_conc=50.0
        )

        # High ionic strength
        result_high_is = self.calc.calculate_saturation_state(
            nd_conc=5.0,
            po4_conc=25.0,
            ph=7.0,
            ionic_strength=0.30,  # High
            citrate_conc=50.0
        )

        # Both should be calculable and give valid risk levels
        assert result_low_is["risk_level"] in ["LOW", "MEDIUM", "HIGH"]
        assert result_high_is["risk_level"] in ["LOW", "MEDIUM", "HIGH"]
        # Empirical model should give similar results (ionic strength is secondary)
        assert abs(result_low_is["Q"] - result_high_is["Q"]) < 0.5

    def test_predict_precipitation_risk_v10(self):
        """Pin the V10 reference point so the constants cannot be re-fit silently.

        REWRITTEN 2026-08-03 (#150). This test asserted only
        ``result["risk_level"] in ["LOW", "MEDIUM", "HIGH"]`` — true of every possible
        return, so it could not fail. That hid a real defect: the formulation OMITTED
        citrate, and citrate is the dominant term. As written it scored **HIGH** (Q=1.925,
        ratio 0.0), not the MEDIUM its own docstring claimed for V10, because V10 carries
        45 µM citrate. A test that cannot fail did not merely miss the bug; it recorded the
        wrong formulation under the right name for as long as it existed.

        What this now pins, and why it is worth pinning: these constants feed
        ``scripts/analyze_round2_precipitation_risk.py``, whose output is a manuscript
        readout pinned by sha256 with a BYTEWISE-VERIFIED replay. Any change to the
        normalisers or ratio thresholds must fail here rather than surface as a diff in a
        frozen artifact.

        This asserts ARITHMETIC, not a physical fact. The 5.5 µM input is unsourced and the
        bench confirmed round 1 ran at ~2 µM (question C2); see ``precipitation.py`` for why
        re-anchoring to 2 µM would invert the model rather than repair it. Issue #150 is open
        on whether the model should be retired outright.
        """
        formulation = {
            "Neodymium": {"concentration": 5.5, "unit": "µM"},
            "K2HPO4": {"concentration": 25, "unit": "mM"},
            "Sodium_citrate": {"concentration": 45.0, "unit": "µM"},
            "pH": 7.0,
            "ionic_strength": 0.15
        }

        result = self.calc.predict_precipitation_risk(formulation)

        assert result["risk_level"] == "MEDIUM"
        assert result["Q_over_Ksp"] == pytest.approx(0.375, abs=1e-6)
        assert result["details"]["citrate_nd_ratio"] == pytest.approx(45.0 / 5.5)
        assert "warnings" in result
        assert "recommendations" in result

    def test_v10_and_v12_reference_points_are_not_separable_at_2um(self):
        """The reason #150 cannot be closed by editing ``5.5`` to ``2``.

        V10 and V12 both carry 45 µM citrate. At 2 µM Nd they therefore share an identical
        22.5:1 citrate/Nd ratio and differ only in phosphate — where V10 is LOWER (25 vs
        45 mM). So re-anchoring V10 to the bench's ~2 µM makes the model rank V10, the
        condition documented as precipitating MORE, as the safer of the two.

        This is a guard on the argument, not on the model: if someone later changes the
        constants so that re-anchoring no longer inverts the ordering, this test fails and
        the reasoning recorded in ``precipitation.py`` needs revisiting.

        FIXED 2026-08-03 (#154). A first version of this test asserted that the two
        citrate/Nd ratios were equal — but it passed identical ``nd_conc`` and
        ``citrate_conc`` to both calls, so that was ``45/2 == 45/2``, true of any
        implementation including a broken one. It was the same tautology this file's V10
        test was just rewritten to remove. Every assertion below can fail.
        """
        v10_anchored = self.calc.calculate_saturation_state(
            nd_conc=5.5, po4_conc=25.0, ph=7.0, citrate_conc=45.0
        )
        v10_at_2 = self.calc.calculate_saturation_state(
            nd_conc=2.0, po4_conc=25.0, ph=7.0, citrate_conc=45.0
        )
        v12 = self.calc.calculate_saturation_state(
            nd_conc=2.0, po4_conc=45.0, ph=7.0, citrate_conc=45.0
        )

        # At the anchored 5.5 µM the citrate term is what separates V10 from V12, and it
        # puts them in different protection regimes. This is the discrimination that the
        # whole reference set depends on, and it is not true by construction.
        assert v10_anchored["citrate_factor"] > v12["citrate_factor"]
        assert v10_anchored["Q"] > v12["Q"], (
            "V10 as anchored is no longer scored riskier than V12 — the reference points "
            "in precipitation.py no longer reproduce their stated risk levels"
        )

        # Dropped to 2 µM, V10 crosses into V12's regime: the citrate term stops
        # discriminating and phosphate decides, where V10 is LOWER. Hence the inversion.
        assert v10_at_2["citrate_factor"] < v10_anchored["citrate_factor"]
        assert v10_at_2["Q"] < v12["Q"], (
            "re-anchoring V10 to 2 µM no longer inverts it against V12 — the rationale in "
            "precipitation.py for not making that edit may no longer hold (#150)"
        )

    def test_predict_precipitation_risk_v12(self):
        """
        Test precipitation risk for V12 formulation (lower Nd).

        V12: 2 µM Nd, ~45 mM phosphate, 45 µM citrate, pH 7.0
        Expected: LOW risk
        """
        formulation = {
            "Neodymium": {"concentration": 2.0, "unit": "µM"},
            "K2HPO4": {"concentration": 45, "unit": "mM"},
            "Sodium_citrate": {"concentration": 45.0, "unit": "µM"},
            "pH": 7.0,
            "ionic_strength": 0.15
        }

        result = self.calc.predict_precipitation_risk(formulation)

        assert result["risk_level"] == "LOW"
        assert len(result["warnings"]) == 0

    def test_predict_precipitation_risk_20um_nd(self):
        """
        Test precipitation risk for NEW 20 µM Nd design.

        20 µM Nd + 25 mM phosphate + 45 µM citrate = SEVERE risk
        Expected: HIGH risk, recommendations to increase citrate
        """
        formulation = {
            "Neodymium": {"concentration": 20.0, "unit": "µM"},
            "K2HPO4": {"concentration": 25, "unit": "mM"},
            "Sodium_citrate": {"concentration": 45.6, "unit": "µM"},
            "pH": 7.0,
            "ionic_strength": 0.15
        }

        result = self.calc.predict_precipitation_risk(formulation)

        # Should predict HIGH or MEDIUM risk
        assert result["risk_level"] in ["MEDIUM", "HIGH"]

        # Should have recommendations
        assert len(result["recommendations"]) > 0

        # Should suggest citrate increase or pH reduction
        recommendations_text = " ".join(result["recommendations"]).lower()
        assert "citrate" in recommendations_text or "ph" in recommendations_text

    def test_predict_precipitation_risk_normalizes_units(self):
        """Nd given in mM must be converted to µM before risk calculation."""
        formulation_um = {
            "Neodymium": {"concentration": 5.5, "unit": "µM"},
            "K2HPO4": {"concentration": 25, "unit": "mM"},
            "pH": 7.0
        }
        formulation_mm = {
            "Neodymium": {"concentration": 0.0055, "unit": "mM"},
            "K2HPO4": {"concentration": 25, "unit": "mM"},
            "pH": 7.0
        }
        result_um = self.calc.predict_precipitation_risk(formulation_um)
        result_mm = self.calc.predict_precipitation_risk(formulation_mm)
        assert result_um["risk_level"] == result_mm["risk_level"]
        assert result_um["Q_over_Ksp"] == pytest.approx(result_mm["Q_over_Ksp"], rel=0.01)

    def test_predict_precipitation_risk_rejects_missing_unit(self):
        """Missing unit field must raise ValueError."""
        formulation = {
            "Neodymium": {"concentration": 5.5},  # no unit
            "K2HPO4": {"concentration": 25, "unit": "mM"},
            "pH": 7.0
        }
        with pytest.raises(ValueError, match="unit"):
            self.calc.predict_precipitation_risk(formulation)


class TestHelperFunctions:
    """Test helper functions for precipitation calculations."""

    def test_calculate_q_over_ksp(self):
        """Test Q/Ksp calculation for 1:1 stoichiometry (LnPO₄)."""
        # For LnPO₄: Ksp = [Ln³⁺][PO₄³⁻], units M²
        q_over_ksp = calculate_q_over_ksp(
            nd_conc=1e-6,  # M
            po4_conc=1e-3,  # M
            ksp=1e-9,  # M² (for demonstration)
            nd_stoich=1,
            po4_stoich=1
        )

        # Q = [Nd³⁺]¹ × [PO₄³⁻]¹ = 1e-6 * 1e-3 = 1e-9
        # Q/Ksp = 1e-9 / 1e-9 = 1.0
        assert q_over_ksp == pytest.approx(1.0, rel=0.01)

    def test_classify_risk_level(self):
        """Test risk classification with empirical thresholds."""
        assert classify_risk_level(0.05) == "LOW"  # V12-like
        assert classify_risk_level(0.4) == "MEDIUM"  # V10-like
        assert classify_risk_level(2.0) == "HIGH"  # V13 20µM-like

    def test_classify_risk_level_boundaries(self):
        """Test risk classification boundaries (empirical)."""
        # risk_score < 0.2 → LOW
        assert classify_risk_level(0.19) == "LOW"

        # 0.2 ≤ risk_score < 1.0 → MEDIUM
        assert classify_risk_level(0.2) == "MEDIUM"
        assert classify_risk_level(0.99) == "MEDIUM"

        # risk_score ≥ 1.0 → HIGH
        assert classify_risk_level(1.0) == "HIGH"
        assert classify_risk_level(10.0) == "HIGH"


class TestEdgeCases:
    """Test edge cases and error handling."""

    def setup_method(self):
        """Initialize calculator for each test."""
        self.calc = PrecipitationCalculator()

    def test_zero_neodymium(self):
        """Test with zero Nd concentration."""
        result = self.calc.calculate_saturation_state(
            nd_conc=0.0,
            po4_conc=25.0,
            ph=7.0,
            ionic_strength=0.15
        )

        assert result["Q_over_Ksp"] == 0.0
        assert result["risk_level"] == "LOW"
        assert result["predicted_precipitation"] is False

    def test_zero_phosphate(self):
        """Test with zero phosphate concentration."""
        result = self.calc.calculate_saturation_state(
            nd_conc=5.0,
            po4_conc=0.0,
            ph=7.0,
            ionic_strength=0.15
        )

        assert result["Q_over_Ksp"] == 0.0
        assert result["risk_level"] == "LOW"
        assert result["predicted_precipitation"] is False

    def test_extreme_ph(self):
        """Test with extreme pH values."""
        # Very acidic (pH 4) - minimal PO₄³⁻
        result_acidic = self.calc.calculate_saturation_state(
            nd_conc=10.0,
            po4_conc=25.0,
            ph=4.0,
            ionic_strength=0.15,
            citrate_conc=100.0
        )
        # At pH 4, risk should be very low due to low PO₄³⁻
        assert result_acidic["Q_over_Ksp"] < 1.0

        # Very basic (pH 10) - more PO₄³⁻
        result_basic = self.calc.calculate_saturation_state(
            nd_conc=10.0,
            po4_conc=25.0,
            ph=10.0,
            ionic_strength=0.15,
            citrate_conc=100.0
        )
        # Should have higher risk than acidic
        assert result_basic["Q_over_Ksp"] > result_acidic["Q_over_Ksp"]

    def test_missing_formulation_keys(self):
        """Test handling of incomplete formulation dict."""
        formulation = {
            "Neodymium": {"concentration": 5.0, "unit": "µM"}
            # Missing phosphate, pH, ionic_strength
        }

        # Should use defaults or raise informative error
        result = self.calc.predict_precipitation_risk(formulation)
        # Should still return a result (with defaults)
        assert "risk_level" in result
