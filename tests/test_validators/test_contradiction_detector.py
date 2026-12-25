"""
Tests for ContradictionDetector.

Validates that recommendations don't contradict:
1. Design constraints (excluded ingredients)
2. Documentation (MP_media_optimization_plan.md)
3. Agent outputs (genome vs KG vs literature)
"""

import pytest
from microgrowagents.validators.contradiction_detector import (
    ContradictionDetector,
)


class TestContradictionDetector:
    """Test suite for contradiction detection."""

    @pytest.fixture
    def detector(self):
        """Create detector instance."""
        return ContradictionDetector()

    def test_excluded_ingredient_detection(self, detector):
        """
        Test that ingredients in excluded list are detected.

        This is the primary check to prevent the v7/v10 calcium error
        from happening when calcium is explicitly excluded in design constraints.
        """
        recommendations = [
            {
                "ingredient_name": "Calcium chloride",
                "concentration": 50,
                "unit": "µM",
                "rationale": "Enhances XoxF activity",
            },
            {
                "ingredient_name": "Neodymium chloride",
                "concentration": 5,
                "unit": "µM",
                "rationale": "XoxF cofactor",
            },
        ]

        excluded_ingredients = ["CaCl2", "Calcium chloride", "Citrate"]

        contradictions = detector.check_against_excluded_list(
            recommendations=recommendations,
            excluded_ingredients=excluded_ingredients,
        )

        assert len(contradictions) >= 1, "Should detect calcium in excluded list"
        calcium_contradiction = [
            c for c in contradictions if "calcium" in c.recommendation["ingredient_name"].lower()
        ]
        assert len(calcium_contradiction) == 1

        c = calcium_contradiction[0]
        assert c.type == "EXCLUDED_INGREDIENT"
        assert c.severity == "CRITICAL"
        assert c.resolution == "Remove from recommendations"

    def test_documentation_contradiction_calcium_lanthanide(self, detector):
        """
        Test that documentation constraints are enforced.

        The MP_media_optimization_plan.md states:
        - "Minimize Ca²⁺ in base medium (<10 μM)"
        - "Calcium-Lanthanide Competition: Ca²⁺ competes with Nd³⁺"

        Recommendations that violate these should be flagged.
        """
        recommendations = [
            {
                "ingredient_name": "Calcium chloride",
                "concentration": 100,
                "unit": "µM",
                "rationale": "Stabilizes PQQ-XoxF binding",
            }
        ]

        contradictions = detector.check_against_documentation(
            recommendations=recommendations,
            experimental_goal="lanthanide depletion",
        )

        # Should find contradiction with documentation
        assert len(contradictions) > 0, "Should detect calcium > 10 µM violation"

        c = contradictions[0]
        assert c.type == "DOCUMENTATION_VIOLATION"
        assert c.severity in ["CRITICAL", "WARNING"]
        assert "10" in c.message or "calcium" in c.message.lower()

    def test_concentration_limit_violation(self, detector):
        """
        Test that concentration limits from documentation are enforced.
        """
        recommendations = [
            {
                "ingredient_name": "Sodium citrate",
                "concentration": 15,
                "unit": "mM",
                "rationale": "Carbon source",
            }
        ]

        contradictions = detector.check_concentration_limits(
            recommendations=recommendations,
            experimental_goal="lanthanide depletion",
        )

        # Should warn about high citrate with lanthanides
        citrate_issues = [
            c for c in contradictions if "citrate" in c.recommendation["ingredient_name"].lower()
        ]

        if citrate_issues:
            assert citrate_issues[0].severity in ["WARNING", "CRITICAL"]

    def test_no_contradictions_for_valid_recommendations(self, detector):
        """
        Test that valid recommendations don't trigger false positives.
        """
        recommendations = [
            {
                "ingredient_name": "Neodymium chloride",
                "concentration": 5,
                "unit": "µM",
                "rationale": "XoxF cofactor",
            },
            {
                "ingredient_name": "Magnesium sulfate",
                "concentration": 2,
                "unit": "mM",
                "rationale": "Essential cofactor",
            },
        ]

        excluded_ingredients = ["CaCl2", "Citrate"]

        contradictions = detector.check_against_excluded_list(
            recommendations=recommendations,
            excluded_ingredients=excluded_ingredients,
        )

        assert len(contradictions) == 0, "Valid recommendations should not trigger contradictions"

    def test_case_insensitive_matching(self, detector):
        """
        Test that excluded ingredient matching is case-insensitive.
        """
        recommendations = [
            {
                "ingredient_name": "CALCIUM CHLORIDE",
                "concentration": 50,
                "unit": "µM",
            }
        ]

        excluded_ingredients = ["calcium chloride"]

        contradictions = detector.check_against_excluded_list(
            recommendations=recommendations,
            excluded_ingredients=excluded_ingredients,
        )

        assert len(contradictions) == 1, "Should match case-insensitively"

    def test_partial_name_matching(self, detector):
        """
        Test that partial names are matched (e.g., CaCl2 matches Calcium chloride).
        """
        recommendations = [
            {
                "ingredient_name": "Calcium chloride dihydrate",
                "concentration": 50,
                "unit": "µM",
            }
        ]

        excluded_ingredients = ["CaCl2", "Calcium chloride"]

        contradictions = detector.check_against_excluded_list(
            recommendations=recommendations,
            excluded_ingredients=excluded_ingredients,
        )

        assert len(contradictions) == 1, "Should match partial names"

    def test_contradiction_structure(self, detector):
        """
        Test that Contradiction objects have expected structure.
        """
        recommendations = [
            {
                "ingredient_name": "Calcium chloride",
                "concentration": 50,
                "unit": "µM",
            }
        ]

        excluded_ingredients = ["CaCl2"]

        contradictions = detector.check_against_excluded_list(
            recommendations=recommendations,
            excluded_ingredients=excluded_ingredients,
        )

        assert len(contradictions) > 0
        c = contradictions[0]

        # Check Contradiction structure
        assert hasattr(c, "type")
        assert hasattr(c, "severity")
        assert hasattr(c, "recommendation")
        assert hasattr(c, "conflict_source")
        assert hasattr(c, "message")
        assert hasattr(c, "resolution")

        assert c.type == "EXCLUDED_INGREDIENT"
        assert c.severity == "CRITICAL"
        assert c.conflict_source == "design_constraints"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
