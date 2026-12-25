"""
Tests for CompetitiveInteractionValidator.

Following TDD: Write tests first, then implement validator.
"""

import pytest
from microgrowagents.validators.competitive_interaction_validator import (
    CompetitiveInteractionValidator,
)


class TestCompetitiveInteractionValidator:
    """Test suite for competitive interaction validation."""

    @pytest.fixture
    def validator(self):
        """Create validator instance."""
        return CompetitiveInteractionValidator()

    def test_calcium_lanthanide_conflict_critical(self, validator):
        """
        Test that calcium > 10 µM is rejected when lanthanides are present.

        This is the v7/v10 calcium hallucination scenario.
        """
        ingredients = [
            {
                "ingredient_name": "Calcium chloride",
                "chebi_id": "CHEBI:3312",
                "concentration": 50,
                "unit": "µM",
            },
            {
                "ingredient_name": "Neodymium chloride",
                "chebi_id": "CHEBI:53429",
                "concentration": 5,
                "unit": "µM",
            },
        ]

        result = validator.validate_metal_competition(
            ingredients=ingredients,
            experimental_goal="lanthanide depletion, XoxF pathway optimization",
            organism="SAMN31331780",  # M. extorquens AM1
        )

        assert not result.passed, "Should reject calcium with lanthanides"
        assert result.severity == "CRITICAL"
        assert "competes with lanthanides" in result.message.lower()
        assert result.action == "REJECT"
        assert result.alternative is not None

    def test_calcium_allowed_without_lanthanides(self, validator):
        """Test that calcium is allowed when no lanthanide pathway is active."""
        ingredients = [
            {
                "ingredient_name": "Calcium chloride",
                "chebi_id": "CHEBI:3312",
                "concentration": 50,
                "unit": "µM",
            }
        ]

        result = validator.validate_metal_competition(
            ingredients=ingredients,
            experimental_goal="general growth",
            organism="E_coli_K12",  # No XoxF genes
        )

        assert result.passed, "Should allow calcium without lanthanides"
        assert result.severity == "INFO"

    def test_low_calcium_allowed_with_lanthanides(self, validator):
        """Test that calcium < 10 µM is allowed with lanthanides (trace amount)."""
        ingredients = [
            {
                "ingredient_name": "Calcium chloride",
                "chebi_id": "CHEBI:3312",
                "concentration": 5,
                "unit": "µM",
            },
            {
                "ingredient_name": "Neodymium chloride",
                "chebi_id": "CHEBI:53429",
                "concentration": 5,
                "unit": "µM",
            },
        ]

        result = validator.validate_metal_competition(
            ingredients=ingredients,
            experimental_goal="lanthanide depletion",
            organism="SAMN31331780",
        )

        assert result.passed, "Should allow calcium < 10 µM with lanthanides"

    def test_citrate_lanthanide_overchelation_warning(self, validator):
        """Test that high citrate concentration with lanthanides triggers warning."""
        result = validator.validate_chelation_balance(
            chelators=[("Sodium citrate", 10.0)],  # mM
            metals=[("Neodymium", 0.005)],  # mM
        )

        assert not result.passed, "Should warn about over-chelation"
        assert result.severity in ["WARNING", "CRITICAL"]
        assert "chelat" in result.message.lower()

    def test_pathway_exclusion_enforcement_xoxF(self, validator):
        """Test that calcium is excluded for XoxF pathway organisms."""
        ingredients = [
            {
                "ingredient_name": "Calcium chloride",
                "chebi_id": "CHEBI:3312",
                "concentration": 100,
                "unit": "µM",
            }
        ]

        result = validator.validate_pathway_exclusions(
            ingredients=ingredients,
            organism="SAMN31331780",  # Has XoxF genes
            experimental_goal="XoxF activation",
        )

        assert not result.passed, "Should reject calcium for XoxF pathway"
        assert result.severity == "CRITICAL"
        assert "XoxF" in result.message

    def test_pathway_exclusion_enforcement_mxaF(self, validator):
        """Test that lanthanides are excluded for MxaF-only organisms."""
        ingredients = [
            {
                "ingredient_name": "Neodymium chloride",
                "chebi_id": "CHEBI:53429",
                "concentration": 5,
                "unit": "µM",
            }
        ]

        result = validator.validate_pathway_exclusions(
            ingredients=ingredients,
            organism="organism_without_xoxF",
            experimental_goal="calcium-dependent methanol oxidation",
        )

        assert not result.passed, "Should reject lanthanides for MxaF pathway"
        assert result.severity == "WARNING"  # Less critical than Ca with Ln
        assert "MxaF" in result.message or "calcium-dependent" in result.message.lower()

    def test_iron_zinc_competition_warning(self, validator):
        """Test that high Fe with low Zn triggers warning."""
        ingredients = [
            {
                "ingredient_name": "Ferrous sulfate",
                "chebi_id": "CHEBI:75832",
                "concentration": 100,
                "unit": "µM",
            },
            {
                "ingredient_name": "Zinc sulfate",
                "chebi_id": "CHEBI:35176",
                "concentration": 0.5,
                "unit": "µM",
            },
        ]

        result = validator.validate_metal_competition(
            ingredients=ingredients,
            experimental_goal="general growth",
            organism="any",
        )

        # Should warn about potential zinc deficiency
        warnings = [w for w in result.warnings if "zinc" in w.lower()]
        assert len(warnings) > 0, "Should warn about zinc deficiency"

    def test_multiple_violations_all_reported(self, validator):
        """Test that multiple violations are all reported."""
        ingredients = [
            {
                "ingredient_name": "Calcium chloride",
                "chebi_id": "CHEBI:3312",
                "concentration": 100,
                "unit": "µM",
            },
            {
                "ingredient_name": "Neodymium chloride",
                "chebi_id": "CHEBI:53429",
                "concentration": 5,
                "unit": "µM",
            },
            {
                "ingredient_name": "Sodium citrate",
                "chebi_id": "CHEBI:53258",
                "concentration": 20,
                "unit": "mM",
            },
        ]

        result = validator.validate_metal_competition(
            ingredients=ingredients,
            experimental_goal="lanthanide depletion",
            organism="SAMN31331780",
        )

        assert not result.passed
        # Should report both Ca-Ln conflict AND citrate over-chelation
        assert len(result.violations) >= 2

    def test_validation_result_structure(self, validator):
        """Test that ValidationResult has expected structure."""
        ingredients = [
            {
                "ingredient_name": "Calcium chloride",
                "chebi_id": "CHEBI:3312",
                "concentration": 50,
                "unit": "µM",
            }
        ]

        result = validator.validate_metal_competition(
            ingredients=ingredients,
            experimental_goal="lanthanide depletion",
            organism="SAMN31331780",
        )

        # Check ValidationResult structure
        assert hasattr(result, "passed")
        assert hasattr(result, "severity")
        assert hasattr(result, "message")
        assert hasattr(result, "violations")
        assert hasattr(result, "warnings")
        assert hasattr(result, "action")
        assert hasattr(result, "alternative")

        # Check violation structure
        if result.violations:
            v = result.violations[0]
            assert "type" in v
            assert "message" in v
            assert "severity" in v


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
