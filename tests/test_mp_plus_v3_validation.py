"""
Test suite for MP_plus_v3 validation.

Ensures critical corrections from v2 are properly enforced:
1. Citrate over-chelation prevented (NO increases above 12 mM)
2. PQQ removal prevented (NEVER remove, maintain ≥0.5 μM)
3. Calcium exclusion enforced (all ingredients ≤3 μM Ca contribution)

Author: MicroGrowAgents Team
Date: 2026-01-25
"""

import pytest
import yaml
import csv
from pathlib import Path
import sys

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from microgrowagents.utils.kg_validation import KGValidationHelper


@pytest.fixture
def v3_output_dir():
    """MP_plus_v3 output directory."""
    return Path(__file__).parent.parent / "data/designs/MP_plus/MP_plus_v3"


@pytest.fixture
def baseline_formulation(v3_output_dir):
    """Load baseline formulation."""
    with open(v3_output_dir / "baseline_formulation.yaml") as f:
        return yaml.safe_load(f)


@pytest.fixture
def citrate_strategies(v3_output_dir):
    """Load citrate strategies."""
    with open(v3_output_dir / "citrate_correction_strategies.yaml") as f:
        return yaml.safe_load(f)["strategies"]


@pytest.fixture
def pqq_validation(v3_output_dir):
    """Load PQQ validation."""
    with open(v3_output_dir / "pqq_validation_report.yaml") as f:
        return yaml.safe_load(f)


@pytest.fixture
def recommendations(v3_output_dir):
    """Load recommendations CSV."""
    recs = []
    with open(v3_output_dir / "recommendations_summary_table.csv") as f:
        reader = csv.DictReader(f)
        for row in reader:
            recs.append(row)
    return recs


class TestCitrateCorrection:
    """Test citrate over-chelation prevention."""

    def test_citrate_increase_rejected(self):
        """Verify citrate increase is rejected by validation framework."""
        validator = KGValidationHelper()

        # Simulate v2 recommendation: INCREASE citrate to 15-25 mM
        validation = validator.validate_chelation_decision(
            ingredient="citrate",
            metal_ion="Nd³⁺",
            proposed_concentration=20,  # INCREASE from 12 mM baseline
            unit="mM",
            rationale="Increase citrate for metal buffering"  # v2 rationale
        )

        # Should be rejected
        assert validation["approved"] is False, "Citrate increase should be rejected"
        assert validation["requires_expert_review"] is True
        assert len(validation["concerns"]) > 0
        assert any("over-chelation" in str(c).lower() for c in validation["concerns"])

    def test_malate_replacement_approved(self, citrate_strategies):
        """Verify malate replacement strategy is approved."""
        # Find recommended strategy
        malate_strategy = [s for s in citrate_strategies if "Recommended" in s["name"]][0]

        # Check validation results
        validations = malate_strategy["validation"]
        assert len(validations) > 0, "Malate strategy should have validation results"

        # At least one concentration should be approved
        approved_count = sum(1 for v in validations if v["validation"]["approved"])
        assert approved_count > 0, "At least one malate concentration should be approved"

    def test_no_citrate_recommendations(self, recommendations):
        """Verify NO recommendations to increase citrate above 12 mM."""
        for rec in recommendations:
            ingredient = rec["Ingredient"].lower()

            # If it's citrate
            if "citrate" in ingredient or "citric" in ingredient:
                # Check concentration range
                conc_str = rec["Concentration_Range"]
                conc_parts = conc_str.split("-")

                if len(conc_parts) == 2:
                    max_conc = float(conc_parts[1])

                    # If unit is mM, max should be ≤12 (or should be malate replacement)
                    if rec["Unit"] == "mM" and "malate" not in ingredient.lower():
                        assert max_conc <= 12, f"Citrate should not exceed 12 mM, found {max_conc} mM"


class TestPQQValidation:
    """Test PQQ removal prevention."""

    def test_pqq_removal_prevented(self):
        """Verify PQQ removal requires genome validation and is rejected without it."""
        validator = KGValidationHelper()

        # Simulate v2 recommendation: REMOVE PQQ (based on MediaDive absence)
        validation = validator.validate_biosynthesis_claim(
            ingredient="PQQ",
            mediadive_count=0,  # v2 rationale: 0/3,141 media
            genome_query_performed=False  # v2 error: didn't query genome
        )

        # Should be invalid without genome validation
        assert validation["claim_valid"] is False
        assert validation["genome_validated"] is False
        assert len(validation["required_actions"]) > 0
        assert any("genome" in str(a).lower() for a in validation["required_actions"])

    def test_pqq_in_recommendations(self, recommendations):
        """Verify PQQ is in recommendations and NOT removed."""
        pqq_recs = [r for r in recommendations if "PQQ" in r["Ingredient"] or "pyrroloquinoline" in r["Ingredient"].lower()]

        assert len(pqq_recs) > 0, "PQQ should be in recommendations"

        pqq_rec = pqq_recs[0]

        # Check concentration is ≥0.5 μM
        conc_str = pqq_rec["Concentration_Range"]
        conc_parts = conc_str.split("-")
        min_conc = float(conc_parts[0])

        assert min_conc >= 0.5, f"PQQ minimum concentration should be ≥0.5 μM, found {min_conc} μM"
        assert pqq_rec["Unit"] == "μM"

    def test_pqq_validation_status(self, pqq_validation):
        """Verify PQQ validation report recommends MAINTAIN or INCREASE."""
        recommendation = pqq_validation["recommendation"]

        assert "action" in recommendation
        action = recommendation["action"]
        assert "MAINTAIN" in action or "INCREASE" in action
        assert "REMOVE" not in action

        # Check minimum concentration
        conc_rec = recommendation["concentration_recommendation"]
        assert conc_rec["minimum"] >= 0.5


class TestCalciumExclusion:
    """Test calcium exclusion enforcement."""

    def test_calcium_exclusion_filter(self, baseline_formulation):
        """Verify calcium exclusion filter works correctly."""
        # Mock recommendations with varying Ca contributions
        mock_recs = [
            {"ingredient_name": "Low Ca Ingredient", "calcium_contribution_um": 2.0},
            {"ingredient_name": "High Ca Ingredient", "calcium_contribution_um": 5.0},
            {"ingredient_name": "No Ca Ingredient", "calcium_contribution_um": 0.0},
        ]

        # Filter with 3 μM threshold
        from scripts.generate_mp_plus_v3_recommendations import apply_exclusion_filters

        filtered = apply_exclusion_filters(
            mock_recs,
            exclude_calcium=True,
            calcium_threshold_um=3.0
        )

        # Should have excluded the high Ca ingredient
        assert len(filtered) == 2
        assert all(r["calcium_contribution_um"] <= 3.0 for r in filtered)

    def test_no_high_calcium_ingredients(self, recommendations):
        """Verify no recommendations have Ca > 3 μM."""
        # Note: Current recommendations don't include calcium_contribution_um field
        # This is a placeholder test for when Ca analysis is added

        # Check that no calcium salts are recommended
        for rec in recommendations:
            ingredient = rec["Ingredient"].lower()

            # Common calcium salts
            calcium_salts = ["calcium chloride", "calcium sulfate", "calcium phosphate",
                           "calcium acetate", "calcium gluconate"]

            for salt in calcium_salts:
                assert salt not in ingredient, f"Calcium salt {salt} should be excluded: {rec['Ingredient']}"


class TestEvidenceHierarchy:
    """Test corrected evidence hierarchy."""

    def test_domain_expertise_highest_weight(self, pqq_validation):
        """Verify domain expertise has highest weight in evidence hierarchy."""
        hierarchy = pqq_validation["recommendation"]["evidence_hierarchy"]

        # Check weights
        domain_weight = hierarchy["tier_1_domain_expertise"]["weight"]
        formulation_weight = hierarchy["tier_2_current_formulation"]["weight"]
        genome_weight = hierarchy["tier_3_genome"]["weight"]
        mediadive_weight = hierarchy["tier_6_mediadive"]["weight"]

        assert domain_weight > formulation_weight
        assert formulation_weight > genome_weight
        assert genome_weight > mediadive_weight
        assert mediadive_weight == 0  # MediaDive absence has zero weight

    def test_mediadive_absence_not_significant_for_trace(self):
        """Verify MediaDive absence is not significant for trace cofactors."""
        validator = KGValidationHelper()

        # PQQ at μM level
        validation = validator.validate_ingredient_absence(
            ingredient="PQQ",
            mediadive_count=0,
            total_media=3317,
            typical_concentration=0.5,
            unit="μM"
        )

        # Should not be significant
        assert validation["is_significant"] is False
        assert validation["is_trace_cofactor"] is True
        assert validation["confidence"] in ["very_low", "low"]


class TestRecommendationQuality:
    """Test overall recommendation quality."""

    def test_high_priority_recommendations_present(self, recommendations):
        """Verify HIGH priority recommendations are present."""
        high_priority = [r for r in recommendations if r["Priority"] == "HIGH"]

        assert len(high_priority) >= 3, "Should have at least 3 HIGH priority recommendations"

        # Check expected high priority ingredients
        high_priority_names = [r["Ingredient"] for r in high_priority]

        # Malate (citrate replacement)
        assert any("malate" in name.lower() for name in high_priority_names), "Malate should be HIGH priority"

        # PQQ
        assert any("pqq" in name.lower() or "pyrroloquinoline" in name.lower() for name in high_priority_names), "PQQ should be HIGH priority"

    def test_all_recommendations_have_rationale(self, recommendations):
        """Verify all recommendations have rationale."""
        for rec in recommendations:
            assert rec["Rationale"], f"{rec['Ingredient']} missing rationale"
            assert len(rec["Rationale"]) > 10, f"{rec['Ingredient']} rationale too short"

    def test_all_recommendations_have_evidence(self, recommendations):
        """Verify all recommendations have evidence sources."""
        for rec in recommendations:
            assert rec["Evidence_Sources"], f"{rec['Ingredient']} missing evidence sources"
            assert len(rec["Evidence_Sources"]) > 0, f"{rec['Ingredient']} has no evidence"

    def test_concentration_ranges_valid(self, recommendations):
        """Verify all concentration ranges are valid."""
        for rec in recommendations:
            conc_str = rec["Concentration_Range"]

            # Should have format "min-max" or single value
            if "-" in conc_str:
                parts = conc_str.split("-")
                assert len(parts) == 2, f"Invalid concentration range: {conc_str}"

                min_val = float(parts[0])
                max_val = float(parts[1])

                assert min_val > 0, f"Min concentration should be > 0: {conc_str}"
                assert max_val >= min_val, f"Max should be >= min: {conc_str}"


class TestV2ErrorCorrections:
    """Test that v2 errors are corrected in v3."""

    def test_v2_error_1_corrected(self, citrate_strategies):
        """v2 Error 1: Citrate increase → v3 Correction: Malate replacement."""
        # Find recommended strategy
        recommended = [s for s in citrate_strategies if "Recommended" in s["name"]]
        assert len(recommended) > 0, "Should have recommended strategy"

        strategy = recommended[0]

        # Should be malate replacement
        assert strategy["action"] == "replace"
        assert "malate" in strategy["name"].lower()

    def test_v2_error_2_corrected(self, pqq_validation):
        """v2 Error 2: PQQ removal → v3 Correction: PQQ maintained/increased."""
        error_prevention = pqq_validation["recommendation"]["v2_error_prevention"]

        assert "REMOVE PQQ" in error_prevention["v2_recommendation"]
        assert "MAINTAIN/INCREASE PQQ" in error_prevention["v3_correction"]

    def test_validation_checkpoints_used(self, pqq_validation):
        """Verify validation checkpoints were used to prevent errors."""
        recommendation = pqq_validation["recommendation"]

        # Should have validation status
        assert "validation_status" in recommendation
        assert "APPROVED" in recommendation["validation_status"]


# Run tests
if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
