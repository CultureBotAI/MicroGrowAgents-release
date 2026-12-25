"""
Tests for bioavailability table generation used in the toxicity report update.

Validates that BioavailabilityPredictor produces correct structure and
expected trends for Nd concentrations at fixed 45.6 µM citrate (the
concentration used in our media exploration) and optimized citrate scenarios.

The key insight: at fixed 45.6 µM citrate, precipitation risk increases
dramatically as Nd concentration rises, because the citrate:Nd ratio drops
below the protective threshold of 10:1.
"""

import pytest

from microgrowagents.chemistry.bioavailability import BioavailabilityPredictor
from microgrowagents.chemistry.chelation import ChelationCalculator


# Standard conditions matching our media exploration
FIXED_CITRATE_UM = 45.6
PHOSPHATE_MM = 25.0
PH = 7.0

# Nd concentrations to test (µM)
ND_CONCENTRATIONS = [2, 5, 10, 20, 30, 40, 50, 75]


def _make_formulation(nd_um: float, citrate_um: float) -> dict:
    """Build a formulation dict for the BioavailabilityPredictor."""
    return {
        "Neodymium": {"concentration": nd_um, "unit": "µM"},
        "K2HPO4": {"concentration": PHOSPHATE_MM, "unit": "mM"},
        "Sodium_citrate": {"concentration": citrate_um, "unit": "µM"},
        "pH": PH,
    }


class TestFixedCitrateScenario:
    """Test bioavailability predictions at fixed 45.6 µM citrate."""

    @pytest.fixture
    def predictor(self) -> BioavailabilityPredictor:
        return BioavailabilityPredictor()

    @pytest.fixture
    def fixed_citrate_results(self, predictor):
        """Compute results for all Nd concentrations at fixed citrate."""
        results = {}
        for nd in ND_CONCENTRATIONS:
            formulation = _make_formulation(nd, FIXED_CITRATE_UM)
            results[nd] = predictor.predict_bioavailable_fraction(formulation)
        return results

    def test_result_structure(self, predictor):
        """Each result must contain the expected keys."""
        formulation = _make_formulation(5.0, FIXED_CITRATE_UM)
        result = predictor.predict_bioavailable_fraction(formulation)

        required_keys = [
            "total_nd",
            "precipitated_nd",
            "chelated_nd",
            "free_nd",
            "bioavailable_fraction",
            "limiting_factor",
            "precipitation_risk",
        ]
        for key in required_keys:
            assert key in result, f"Missing key: {key}"

    def test_total_nd_matches_input(self, fixed_citrate_results):
        """Total Nd in result should match the input concentration."""
        for nd, result in fixed_citrate_results.items():
            assert result["total_nd"] == pytest.approx(nd, rel=0.01)

    def test_mass_balance(self, fixed_citrate_results):
        """Precipitated + chelated + free should equal total (approximately)."""
        for nd, result in fixed_citrate_results.items():
            total = result["precipitated_nd"] + result["chelated_nd"] + result["free_nd"]
            assert total == pytest.approx(result["total_nd"], rel=0.05), (
                f"Mass balance violated at {nd} µM Nd: "
                f"precip={result['precipitated_nd']:.2f} + "
                f"chelated={result['chelated_nd']:.2f} + "
                f"free={result['free_nd']:.2f} = {total:.2f} "
                f"!= total={result['total_nd']:.2f}"
            )

    def test_low_nd_has_low_precipitation_risk(self, fixed_citrate_results):
        """At 2 µM Nd with 45.6 µM citrate (22.8:1 ratio), risk should be LOW."""
        result = fixed_citrate_results[2]
        risk = result["precipitation_risk"]["risk_level"]
        assert risk == "LOW", (
            f"Expected LOW precipitation risk at 2 µM Nd "
            f"(citrate:Nd = 22.8:1), got {risk}"
        )

    def test_high_nd_has_high_precipitation_risk(self, fixed_citrate_results):
        """At 20+ µM Nd with 45.6 µM citrate (<2.3:1 ratio), risk should be HIGH."""
        for nd in [20, 30, 40, 50, 75]:
            result = fixed_citrate_results[nd]
            risk = result["precipitation_risk"]["risk_level"]
            assert risk == "HIGH", (
                f"Expected HIGH precipitation risk at {nd} µM Nd "
                f"(citrate:Nd = {FIXED_CITRATE_UM/nd:.1f}:1), got {risk}"
            )

    def test_precipitation_risk_increases_with_nd(self, fixed_citrate_results):
        """Q/Ksp should increase monotonically as Nd increases."""
        q_values = []
        for nd in ND_CONCENTRATIONS:
            q = fixed_citrate_results[nd]["precipitation_risk"]["Q_over_Ksp"]
            q_values.append(q)

        for i in range(1, len(q_values)):
            assert q_values[i] >= q_values[i - 1], (
                f"Q/Ksp should increase: at {ND_CONCENTRATIONS[i]} µM "
                f"({q_values[i]:.3f}) < at {ND_CONCENTRATIONS[i-1]} µM "
                f"({q_values[i-1]:.3f})"
            )

    def test_bioavailable_fraction_decreases_with_nd(self, fixed_citrate_results):
        """Bioavailable fraction should generally decrease as Nd increases at fixed citrate."""
        fractions = [
            fixed_citrate_results[nd]["bioavailable_fraction"]
            for nd in ND_CONCENTRATIONS
        ]
        # The overall trend should be decreasing (first > last)
        assert fractions[0] > fractions[-1], (
            f"Bioavailable fraction should decrease overall: "
            f"at 2 µM = {fractions[0]:.4f}, at 75 µM = {fractions[-1]:.4f}"
        )

    def test_free_nd_is_small_fraction_at_high_nd(self, fixed_citrate_results):
        """At 40+ µM Nd with fixed 45.6 µM citrate, free Nd should be <10% of total."""
        for nd in [40, 50, 75]:
            result = fixed_citrate_results[nd]
            fraction = result["bioavailable_fraction"]
            assert fraction < 0.10, (
                f"At {nd} µM Nd with 45.6 µM citrate, bioavailable fraction "
                f"should be <10%, got {fraction*100:.1f}%"
            )


class TestOptimizedCitrateScenario:
    """Test bioavailability with citrate optimized to 10:1 ratio per Nd level."""

    @pytest.fixture
    def predictor(self) -> BioavailabilityPredictor:
        return BioavailabilityPredictor()

    def test_10_to_1_ratio_reduces_precipitation_risk(self, predictor):
        """At 10:1 citrate:Nd ratio, precipitation risk should be lower than at fixed 45.6 µM."""
        for nd in [10, 20, 30, 40]:
            citrate_optimized = nd * 10.0  # 10:1 ratio
            formulation_optimized = _make_formulation(nd, citrate_optimized)
            formulation_fixed = _make_formulation(nd, FIXED_CITRATE_UM)

            result_opt = predictor.predict_bioavailable_fraction(formulation_optimized)
            result_fix = predictor.predict_bioavailable_fraction(formulation_fixed)

            q_opt = result_opt["precipitation_risk"]["Q_over_Ksp"]
            q_fix = result_fix["precipitation_risk"]["Q_over_Ksp"]

            assert q_opt <= q_fix, (
                f"At {nd} µM Nd, 10:1 citrate ratio should have lower or equal "
                f"precipitation risk than fixed 45.6 µM citrate: "
                f"Q_opt={q_opt:.3f} vs Q_fix={q_fix:.3f}"
            )

    def test_citrate_recommendation_structure(self, predictor):
        """recommend_citrate_level should return expected structure."""
        rec = predictor.recommend_citrate_level(20.0)

        assert "min_citrate" in rec
        assert "optimal_citrate" in rec
        assert "max_citrate" in rec
        assert "predicted_precip_risk" in rec
        assert "predicted_bioavail_fraction" in rec
        assert "candidates_tested" in rec
        assert rec["candidates_tested"] > 0
        assert rec["predicted_precip_risk"] != "HIGH"

    def test_citrate_scales_with_nd(self, predictor):
        """Recommended citrate should scale proportionally with Nd target."""
        rec_10 = predictor.recommend_citrate_level(10.0)
        rec_20 = predictor.recommend_citrate_level(20.0)

        # Optimal citrate for 20 µM should be ~2× that for 10 µM
        ratio = rec_20["optimal_citrate"] / rec_10["optimal_citrate"]
        assert 1.5 < ratio < 2.5, (
            f"Citrate recommendation should roughly double when Nd doubles: "
            f"ratio = {ratio:.2f}"
        )


class TestChelationRatioClassification:
    """Test that citrate:Nd ratio classifications are correct."""

    @pytest.fixture
    def chelation_calc(self) -> ChelationCalculator:
        return ChelationCalculator()

    @pytest.mark.parametrize(
        "ratio, expected",
        [
            (2.3, "SEVERE"),      # 20 µM Nd / 45.6 µM citrate
            (4.6, "SEVERE"),      # 10 µM Nd / 45.6 µM citrate
            (8.2, "MARGINAL"),    # 5.5 µM Nd / 45.6 µM citrate (V10)
            (15.0, "OPTIMAL"),    # Balanced ratio
            (22.8, "OVER_CHELATION"),  # 2 µM Nd / 45.6 µM citrate (V12)
        ],
    )
    def test_ratio_classification(self, chelation_calc, ratio, expected):
        """Citrate:Nd ratio classification matches experimental observations."""
        result = chelation_calc.classify_citrate_nd_ratio(ratio)
        assert result == expected, (
            f"Ratio {ratio}:1 should be {expected}, got {result}"
        )
