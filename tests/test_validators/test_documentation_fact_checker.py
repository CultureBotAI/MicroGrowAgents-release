"""
Tests for DocumentationFactChecker.

Validates that mechanism claims in recommendations match documentation.
"""

import pytest
from microgrowagents.validators.documentation_fact_checker import (
    DocumentationFactChecker,
    FactCheckResult,
)


class TestDocumentationFactChecker:
    """Test suite for documentation fact checking."""

    @pytest.fixture
    def fact_checker(self):
        """Create fact checker instance."""
        return DocumentationFactChecker()

    def test_correct_mechanism_passes(self, fact_checker):
        """
        Test that correct mechanism claims pass validation.
        """
        claim = "Lanthanides are required for XoxF-dependent methanol oxidation"
        ingredient = "Neodymium chloride"

        result = fact_checker.check_mechanism_claim(
            claim=claim,
            ingredient=ingredient
        )

        assert result.is_valid, "Correct mechanism should pass"
        assert result.confidence in ["high", "medium"]

    def test_calcium_synergy_contradiction(self, fact_checker):
        """
        Test that the v7/v10 calcium synergy claim is detected as false.

        The incorrect claim: "Calcium acts synergistically with lanthanides"
        The truth: Calcium competes with lanthanides for binding sites
        """
        claim = "Calcium acts synergistically with lanthanides for XoxF binding"
        ingredient = "Calcium chloride"

        result = fact_checker.check_mechanism_claim(
            claim=claim,
            ingredient=ingredient
        )

        assert not result.is_valid, "False synergy claim should be detected"
        assert result.contradicts_documentation
        assert "competes" in result.correct_mechanism.lower() or "compete" in result.correct_mechanism.lower()

    def test_calcium_stabilizes_pqq_xoxf_contradiction(self, fact_checker):
        """
        Test that claim of calcium stabilizing PQQ-XoxF is detected as false.

        The incorrect claim: "Calcium stabilizes PQQ-XoxF binding"
        The truth: Lanthanides stabilize PQQ-XoxF, calcium competes
        """
        claim = "Calcium stabilizes PQQ-XoxF binding"
        ingredient = "Calcium chloride"

        result = fact_checker.check_mechanism_claim(
            claim=claim,
            ingredient=ingredient
        )

        assert not result.is_valid, "False stabilization claim should be detected"
        assert result.contradicts_documentation

    def test_provides_documentation_reference(self, fact_checker):
        """
        Test that fact check results include documentation references.
        """
        claim = "Calcium competes with lanthanides for XoxF binding"
        ingredient = "Calcium"

        result = fact_checker.check_mechanism_claim(
            claim=claim,
            ingredient=ingredient
        )

        assert result.doc_reference is not None, "Should provide documentation reference"
        assert isinstance(result.doc_reference, str)
        assert len(result.doc_reference) > 0

    def test_synergy_claim_validation(self, fact_checker):
        """
        Test general synergy claim validation.
        """
        # True synergy
        valid_result = fact_checker.check_synergy_claim(
            ingredient_a="Magnesium",
            ingredient_b="Phosphate",
            claim="Magnesium and phosphate work together in many enzymatic reactions"
        )

        # False synergy (Ca + Ln)
        invalid_result = fact_checker.check_synergy_claim(
            ingredient_a="Calcium",
            ingredient_b="Neodymium",
            claim="Calcium and neodymium work synergistically"
        )

        # Valid synergy should pass or be unknown
        assert valid_result.is_valid or valid_result.confidence == "unknown"

        # Invalid Ca-Ln synergy should fail
        assert not invalid_result.is_valid

    def test_unknown_claim_handling(self, fact_checker):
        """
        Test that unknown/undocumented claims are handled appropriately.
        """
        claim = "Ingredient X enhances completely unknown pathway Y"
        ingredient = "Unknown ingredient"

        result = fact_checker.check_mechanism_claim(
            claim=claim,
            ingredient=ingredient
        )

        # Should not crash, should return unknown/low confidence
        assert isinstance(result, FactCheckResult)
        assert result.confidence in ["unknown", "low"]

    def test_fact_check_result_structure(self, fact_checker):
        """
        Test that FactCheckResult has expected structure.
        """
        claim = "Test claim"
        ingredient = "Test ingredient"

        result = fact_checker.check_mechanism_claim(
            claim=claim,
            ingredient=ingredient
        )

        # Check structure
        assert hasattr(result, "is_valid")
        assert hasattr(result, "confidence")
        assert hasattr(result, "contradicts_documentation")
        assert hasattr(result, "correct_mechanism")
        assert hasattr(result, "doc_reference")
        assert hasattr(result, "claim")
        assert hasattr(result, "ingredient")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
