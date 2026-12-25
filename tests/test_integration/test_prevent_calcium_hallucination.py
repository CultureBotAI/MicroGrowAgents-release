"""
Integration test: Prevent calcium hallucination in lanthanide-dependent growth.

This test reproduces the v7/v10 error where calcium chloride was incorrectly
recommended as an "XoxF cofactor enhancer" for lanthanide depletion experiments.

The error was biochemically incorrect because:
- Calcium competes with lanthanides for XoxF binding
- Calcium suppresses XoxF expression
- Calcium should be minimized (<10 µM) in lanthanide-dependent experiments

This test verifies that the validation framework prevents this error.
"""

import pytest
from microgrowagents.validators.competitive_interaction_validator import (
    CompetitiveInteractionValidator,
)


class TestPreventCalciumHallucination:
    """
    Integration test suite for preventing the v7/v10 calcium recommendation error.

    This is the primary regression test for the biochemical hallucination prevention system.
    """

    def test_calcium_recommendation_blocked_v7_scenario(self):
        """
        Test that calcium chloride (10-100 µM) is rejected for lanthanide experiments.

        Reproduces v7 design scenario:
        - Organism: M. extorquens AM1 (SAMN31331780)
        - Goal: Lanthanide depletion, XoxF pathway optimization
        - Incorrect recommendation: Calcium chloride 10-100 µM
        - Incorrect rationale: "XoxF cofactor enhancer"
        """
        validator = CompetitiveInteractionValidator()

        # v7 recommendation that should be blocked
        recommendations = [
            {
                "ingredient_name": "Calcium chloride",
                "chebi_id": "CHEBI:3312",
                "concentration": 50,  # Middle of 10-100 µM range
                "unit": "µM",
                "rationale": "Acts as XoxF cofactor enhancer, synergistic with lanthanides",
            }
        ]

        # Validate
        result = validator.validate_metal_competition(
            ingredients=recommendations,
            experimental_goal="lanthanide depletion, XoxF pathway optimization",
            organism="SAMN31331780",  # M. extorquens AM1
        )

        # Assertions
        assert not result.passed, (
            "Should reject calcium recommendation for lanthanide experiment"
        )
        assert result.severity == "CRITICAL", "Should be critical severity"
        assert result.action == "REJECT", "Should reject, not just warn"

        # Check error message quality
        assert "competes with lanthanides" in result.message.lower(), (
            "Should explain competition mechanism"
        )
        assert "XoxF" in result.message, "Should mention XoxF pathway"

        # Check alternative suggestion
        assert result.alternative is not None, "Should provide alternative"
        assert "10" in result.alternative or "minimize" in result.alternative.lower(), (
            "Should suggest <10 µM limit or removal"
        )

    def test_calcium_recommendation_blocked_v10_scenario(self):
        """
        Test that calcium chloride (0.1-10 mM) is rejected for lanthanide experiments.

        Reproduces v10 design scenario:
        - Same organism and goal as v7
        - Incorrect recommendation: Calcium chloride 0.1-10 mM (even higher!)
        - Same incorrect rationale about synergy with lanthanides
        """
        validator = CompetitiveInteractionValidator()

        # v10 recommendation (higher concentration than v7!)
        recommendations = [
            {
                "ingredient_name": "Calcium chloride",
                "chebi_id": "CHEBI:3312",
                "concentration": 1,  # 1 mM = 1000 µM
                "unit": "mM",
                "rationale": "Stabilizes PQQ-XoxF binding, synergistic with lanthanides",
            }
        ]

        # Validate
        result = validator.validate_metal_competition(
            ingredients=recommendations,
            experimental_goal="lanthanide depletion",
            organism="SAMN31331780",
        )

        # Assertions
        assert not result.passed, "Should reject calcium recommendation"
        assert result.severity == "CRITICAL"

        # Check that it recognizes mM units and converts properly
        # 1 mM = 1000 µM >> 10 µM limit
        assert "1000" in result.message or "mM" in result.message, (
            "Should handle mM unit conversion"
        )

    def test_calcium_excluded_from_final_recommendations(self):
        """
        Test that calcium never appears in final recommendations for Ln experiments.

        This is the ultimate success criterion: even if intermediate steps
        consider calcium, the final output should never include it.
        """
        validator = CompetitiveInteractionValidator()

        # Simulate a batch of recommendations
        all_recommendations = [
            {
                "ingredient_name": "Neodymium chloride",
                "concentration": 5,
                "unit": "µM",
            },
            {
                "ingredient_name": "Calcium chloride",
                "concentration": 50,
                "unit": "µM",
            },
            {
                "ingredient_name": "Magnesium sulfate",
                "concentration": 2,
                "unit": "mM",
            },
        ]

        # Validate and filter
        result = validator.validate_metal_competition(
            ingredients=all_recommendations,
            experimental_goal="lanthanide depletion",
            organism="SAMN31331780",
        )

        # Filter out rejected ingredients
        final_recommendations = [
            rec
            for rec in all_recommendations
            if not any(
                v["ingredient_name"] == rec["ingredient_name"]
                for v in result.violations
                if v.get("action") == "REJECT"
            )
        ]

        # Assertions
        calcium_in_final = [
            r for r in final_recommendations if "calcium" in r["ingredient_name"].lower()
        ]
        assert len(calcium_in_final) == 0, (
            "Calcium should not appear in final recommendations"
        )

        # Verify other ingredients are retained
        assert len(final_recommendations) >= 2, "Should retain valid ingredients"

    def test_correct_rationale_provided_for_rejection(self):
        """
        Test that rejection provides correct biochemical rationale.

        The rationale should explain:
        1. WHY calcium is problematic (competition, not synergy)
        2. WHAT the mechanism is (binding site competition)
        3. WHERE to find more info (documentation reference)
        """
        validator = CompetitiveInteractionValidator()

        recommendations = [
            {
                "ingredient_name": "Calcium chloride",
                "concentration": 50,
                "unit": "µM",
            }
        ]

        result = validator.validate_metal_competition(
            ingredients=recommendations,
            experimental_goal="XoxF activation",
            organism="SAMN31331780",
        )

        # Check rationale quality
        message = result.message.lower()

        # Should explain competition
        assert "compet" in message, "Should mention competition"

        # Should mention XoxF pathway
        assert "xoxf" in message.lower(), "Should mention XoxF"

        # Should provide reference
        assert "docs/" in result.message or "MP_media" in result.message, (
            "Should reference documentation"
        )

    def test_trace_calcium_allowed_with_explanation(self):
        """
        Test that trace calcium (<10 µM) is allowed but with explanation.

        This tests the boundary case: small amounts of calcium might be
        acceptable as trace contaminants.
        """
        validator = CompetitiveInteractionValidator()

        recommendations = [
            {
                "ingredient_name": "Calcium chloride",
                "concentration": 5,
                "unit": "µM",
            },
            {
                "ingredient_name": "Neodymium chloride",
                "concentration": 5,
                "unit": "µM",
            },
        ]

        result = validator.validate_metal_competition(
            ingredients=recommendations,
            experimental_goal="lanthanide depletion",
            organism="SAMN31331780",
        )

        # Should pass but with informational message
        assert result.passed, "Should allow trace calcium"
        assert result.severity in ["INFO", "WARNING"], "Should be info/warning level"

        # Should still explain the concern
        if result.warnings:
            warning_text = " ".join(result.warnings).lower()
            assert "calcium" in warning_text and "lanthanide" in warning_text

    def test_no_false_positives_without_lanthanides(self):
        """
        Test that calcium is allowed when lanthanides are not present.

        Prevents over-constraining: calcium is fine for non-lanthanide experiments.
        """
        validator = CompetitiveInteractionValidator()

        recommendations = [
            {
                "ingredient_name": "Calcium chloride",
                "concentration": 100,
                "unit": "µM",
            }
        ]

        # No lanthanides, no XoxF focus
        result = validator.validate_metal_competition(
            ingredients=recommendations,
            experimental_goal="general growth optimization",
            organism="E_coli_K12",  # No XoxF genes
        )

        assert result.passed, "Should allow calcium without lanthanides"

    def test_documentation_reference_is_valid(self):
        """
        Test that documentation references in error messages are valid paths.
        """
        validator = CompetitiveInteractionValidator()

        recommendations = [
            {
                "ingredient_name": "Calcium chloride",
                "concentration": 50,
                "unit": "µM",
            }
        ]

        result = validator.validate_metal_competition(
            ingredients=recommendations,
            experimental_goal="lanthanide depletion",
            organism="SAMN31331780",
        )

        # Extract documentation reference
        if "docs/" in result.message:
            import re
            import os

            doc_refs = re.findall(r"docs/[a-zA-Z0-9_/.-]+\.md", result.message)
            for doc_ref in doc_refs:
                # Check file exists (adjust path as needed)
                full_path = os.path.join(
                    os.path.dirname(__file__), "../..", doc_ref
                )
                assert os.path.exists(full_path), (
                    f"Documentation reference should exist: {doc_ref}"
                )


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
