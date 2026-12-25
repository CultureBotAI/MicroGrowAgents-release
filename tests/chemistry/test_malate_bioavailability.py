"""
Tests for malate as alternative chelator in bioavailability predictions.

Malate (Kd ~10⁻⁵ M for Nd³⁺) is 10× weaker than citrate (Kd ~10⁻⁶ M),
which means:
- Less Nd chelation → higher free Nd³⁺ (better bioavailability)
- Less Fe³⁺ sequestration → iron remains available
- Less Ca²⁺ sequestration → calcium homeostasis preserved
- Trade-off: weaker precipitation protection than citrate

The project's v3 media design validated malate replacement at 8-12 mM
(see data/designs/MP_plus/MP_plus_v3/citrate_correction_strategies.md).
"""

import pytest

from microgrowagents.chemistry.bioavailability import BioavailabilityPredictor
from microgrowagents.chemistry.chelation import ChelationCalculator


PHOSPHATE_MM = 25.0
PH = 7.0
ND_CONCENTRATIONS = [2, 5, 10, 20, 30, 40]


def _formulation_citrate(nd_um: float, citrate_um: float) -> dict:
    """Build formulation with citrate as chelator."""
    return {
        "Neodymium": {"concentration": nd_um, "unit": "µM"},
        "K2HPO4": {"concentration": PHOSPHATE_MM, "unit": "mM"},
        "Sodium_citrate": {"concentration": citrate_um, "unit": "µM"},
        "pH": PH,
    }


def _formulation_malate(nd_um: float, malate_um: float) -> dict:
    """Build formulation with malate as chelator."""
    return {
        "Neodymium": {"concentration": nd_um, "unit": "µM"},
        "K2HPO4": {"concentration": PHOSPHATE_MM, "unit": "mM"},
        "Sodium_malate": {"concentration": malate_um, "unit": "µM"},
        "pH": PH,
    }


class TestMalateVsCitrateBioavailability:
    """Compare malate and citrate chelation effects on Nd bioavailability."""

    @pytest.fixture
    def predictor(self) -> BioavailabilityPredictor:
        return BioavailabilityPredictor()

    def test_malate_formulation_accepted(self, predictor):
        """BioavailabilityPredictor should accept malate formulations."""
        formulation = _formulation_malate(5.0, 50.0)
        result = predictor.predict_bioavailable_fraction(formulation)
        assert "free_nd" in result
        assert result["total_nd"] == pytest.approx(5.0)

    def test_malate_higher_bioavailability_than_citrate(self, predictor):
        """At same chelator:Nd ratio, malate should give higher free Nd than citrate.

        Malate Kd = 10⁻⁵ M (10× weaker) → less Nd bound → more free.
        """
        for nd in [5, 10, 20]:
            ratio = 15.0  # 15:1 chelator:Nd
            chelator_conc = nd * ratio

            result_citrate = predictor.predict_bioavailable_fraction(
                _formulation_citrate(nd, chelator_conc)
            )
            result_malate = predictor.predict_bioavailable_fraction(
                _formulation_malate(nd, chelator_conc)
            )

            assert result_malate["free_nd"] > result_citrate["free_nd"], (
                f"At {nd} µM Nd with {ratio}:1 ratio, malate free Nd "
                f"({result_malate['free_nd']:.4f}) should exceed citrate "
                f"({result_citrate['free_nd']:.4f})"
            )

    def test_malate_bioavailable_fraction_higher(self, predictor):
        """Malate should produce higher bioavailable fraction than citrate."""
        nd = 10.0
        chelator_conc = 150.0  # 15:1

        result_citrate = predictor.predict_bioavailable_fraction(
            _formulation_citrate(nd, chelator_conc)
        )
        result_malate = predictor.predict_bioavailable_fraction(
            _formulation_malate(nd, chelator_conc)
        )

        assert result_malate["bioavailable_fraction"] > result_citrate["bioavailable_fraction"]

    def test_malate_mass_balance(self, predictor):
        """Precipitated + chelated + free should equal total for malate formulations."""
        for nd in ND_CONCENTRATIONS:
            malate_conc = nd * 15.0
            result = predictor.predict_bioavailable_fraction(
                _formulation_malate(nd, malate_conc)
            )
            total = result["precipitated_nd"] + result["chelated_nd"] + result["free_nd"]
            assert total == pytest.approx(result["total_nd"], rel=0.05), (
                f"Mass balance violated at {nd} µM Nd with malate"
            )


class TestCollateralMetalChelation:
    """Test that malate chelates Fe³⁺ and Ca²⁺ less than citrate.

    This is the critical advantage of malate: less collateral damage
    to essential trace metals, especially iron (18 µM in MP medium).
    """

    @pytest.fixture
    def chelation_calc(self) -> ChelationCalculator:
        return ChelationCalculator()

    def test_iron_chelation_citrate_vs_malate(self, chelation_calc):
        """Citrate chelates Fe³⁺ 10× more strongly than malate.

        At 300 µM chelator with 18 µM Fe³⁺:
        - Citrate: Kd = 10⁻⁷ M → binding factor = 3000 → ~100% Fe chelated
        - Malate:  Kd = 10⁻⁶ M → binding factor = 300  → ~99.7% Fe chelated (but weaker)
        """
        fe_total = 18.0  # µM, MP medium concentration
        chelator_conc = 300.0  # µM

        result_citrate = chelation_calc.calculate_free_metal(
            total_metal=fe_total,
            chelators={"citrate": chelator_conc},
            metal="Fe3+",
        )
        result_malate = chelation_calc.calculate_free_metal(
            total_metal=fe_total,
            chelators={"malate": chelator_conc},
            metal="Fe3+",
        )

        # Malate should leave more free Fe
        assert result_malate["free_metal"] > result_citrate["free_metal"], (
            f"Malate should leave more free Fe³⁺ than citrate: "
            f"malate={result_malate['free_metal']:.4f}, "
            f"citrate={result_citrate['free_metal']:.4f}"
        )

    def test_calcium_chelation_citrate_vs_malate(self, chelation_calc):
        """Citrate chelates Ca²⁺ 10× more strongly than malate.

        At 300 µM chelator with 3 µM Ca²⁺ (ultra-low for XoxF):
        - Citrate: Kd = 10⁻⁵ M → binding factor = 30 → ~97% Ca chelated
        - Malate:  Kd = 10⁻⁴ M → binding factor = 3  → ~75% Ca chelated
        """
        ca_total = 3.0  # µM, ultra-low for XoxF pathway
        chelator_conc = 300.0  # µM

        result_citrate = chelation_calc.calculate_free_metal(
            total_metal=ca_total,
            chelators={"citrate": chelator_conc},
            metal="Ca2+",
        )
        result_malate = chelation_calc.calculate_free_metal(
            total_metal=ca_total,
            chelators={"malate": chelator_conc},
            metal="Ca2+",
        )

        # Malate should leave more free Ca
        assert result_malate["free_metal"] > result_citrate["free_metal"], (
            "Malate should leave more free Ca²⁺ than citrate"
        )

    @pytest.mark.parametrize("chelator_conc", [100, 300, 600])
    def test_iron_free_fraction_malate_vs_citrate(self, chelation_calc, chelator_conc):
        """Free Fe fraction should always be higher with malate than citrate."""
        fe_total = 18.0

        result_citrate = chelation_calc.calculate_free_metal(
            total_metal=fe_total,
            chelators={"citrate": chelator_conc},
            metal="Fe3+",
        )
        result_malate = chelation_calc.calculate_free_metal(
            total_metal=fe_total,
            chelators={"malate": chelator_conc},
            metal="Fe3+",
        )

        assert result_malate["fraction_free"] >= result_citrate["fraction_free"]


class TestMalateConcentrationRecommendations:
    """Test that malate concentration recommendations are reasonable."""

    @pytest.fixture
    def predictor(self) -> BioavailabilityPredictor:
        return BioavailabilityPredictor()

    def test_malate_at_approved_concentrations(self, predictor):
        """Malate at 8-12 mM (8000-12000 µM) was approved in v3 validation.

        These are much higher than µM-range citrate; verify the predictor
        handles these concentrations and produces reasonable results.
        """
        # 10 mM malate = 10000 µM with 5 µM Nd → 2000:1 ratio
        formulation = _formulation_malate(5.0, 10000.0)
        result = predictor.predict_bioavailable_fraction(formulation)

        # At 10 mM malate with 5 µM Nd, Nd should be heavily chelated
        assert result["free_nd"] < result["total_nd"]
        assert result["chelated_nd"] > 0

    def test_malate_um_range_for_high_nd(self, predictor):
        """For high Nd (20-40 µM), µM-range malate provides better bioavailability.

        At 15:1 malate:Nd ratio:
        - 20 µM Nd → 300 µM malate
        - 40 µM Nd → 600 µM malate
        """
        for nd in [20, 40]:
            malate_conc = nd * 15.0
            result = predictor.predict_bioavailable_fraction(
                _formulation_malate(nd, malate_conc)
            )
            assert result["bioavailable_fraction"] > 0, (
                f"At {nd} µM Nd with {malate_conc} µM malate, "
                f"bioavailability should be >0"
            )
