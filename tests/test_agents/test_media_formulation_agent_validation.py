"""
Tests for MediaFormulationAgent validation integration.

Tests that the CompetitiveInteractionValidator and ContradictionDetector
are properly integrated into the media formulation workflow.
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from microgrowagents.agents.media_formulation_agent import MediaFormulationAgent


# These tests use placeholders or injected agents; default caches stay temporary.
pytestmark = pytest.mark.usefixtures("isolated_working_directory")

class TestMediaFormulationAgentValidation:
    """Test suite for validator integration in MediaFormulationAgent."""

    @pytest.fixture
    def mock_evidence_service(self):
        """Create mock evidence service."""
        service = Mock()
        service.get_evidence = Mock(return_value=[])
        return service

    @pytest.fixture
    def agent(self, tmp_path, mock_evidence_service):
        """Create MediaFormulationAgent instance with mocked dependencies."""
        db_path = tmp_path / "test.db"

        # Mock all dependent agents to avoid database requirements
        with patch.multiple(
            'microgrowagents.agents.media_formulation_agent',
            KGReasoningAgent=MagicMock,
            GenMediaConcAgent=MagicMock,
            GenomeFunctionAgent=MagicMock,
            CofactorMediaAgent=MagicMock,
            MediaRoleAgent=MagicMock,
            ChemistryAgent=MagicMock,
            LiteratureAgent=MagicMock,
            SQLAgent=MagicMock,
            AlternateIngredientAgent=MagicMock,
            MediaPhCalculator=MagicMock,
        ):
            agent = MediaFormulationAgent(
                db_path=str(db_path),
                evidence_service=mock_evidence_service
            )
            return agent

    def test_validate_compatibility_integration(self, agent):
        """
        Test that _validate_compatibility now includes validator checks.

        This test verifies that the method signature is extended to accept
        organism and experimental_goal parameters.
        """
        concentrations = [
            {
                "ingredient": "Calcium chloride",
                "concentration": 50,
                "unit": "µM",
            }
        ]

        # New signature should accept organism and experimental_goal
        result = agent._validate_compatibility(
            concentrations=concentrations,
            organism="SAMN31331780",
            experimental_goal="lanthanide depletion"
        )

        assert isinstance(result, dict)
        assert "compatible" in result
        assert "issues" in result
        assert "validation_results" in result  # New field

    def test_calcium_lanthanide_rejection_in_agent(self, agent):
        """
        Test that calcium is rejected for lanthanide experiments.

        This is the v7/v10 error scenario integrated into the agent.
        """
        concentrations = [
            {
                "ingredient": "Calcium chloride",
                "concentration": 50,
                "unit": "µM",
            },
            {
                "ingredient": "Neodymium chloride",
                "concentration": 5,
                "unit": "µM",
            }
        ]

        result = agent._validate_compatibility(
            concentrations=concentrations,
            organism="SAMN31331780",
            experimental_goal="lanthanide depletion"
        )

        # Should not be compatible due to Ca-Ln competition
        assert not result["compatible"], "Calcium with lanthanides should fail validation"

        # Should have validation results
        assert "validation_results" in result
        validation = result["validation_results"]

        # Check that competitive interaction was detected
        assert "competitive_interactions" in validation
        assert not validation["competitive_interactions"]["passed"]

    def test_valid_formulation_passes(self, agent):
        """
        Test that valid formulations pass validation.
        """
        concentrations = [
            {
                "ingredient": "Neodymium chloride",
                "concentration": 5,
                "unit": "µM",
            },
            {
                "ingredient": "Magnesium sulfate",
                "concentration": 2,
                "unit": "mM",
            }
        ]

        result = agent._validate_compatibility(
            concentrations=concentrations,
            organism="SAMN31331780",
            experimental_goal="lanthanide depletion"
        )

        # Should be compatible
        assert result["compatible"], "Valid formulation should pass validation"

        # Should have validation results showing success
        validation = result["validation_results"]
        assert validation["competitive_interactions"]["passed"]

    def test_excluded_ingredients_detected(self, agent):
        """
        Test that excluded ingredients are detected when provided.
        """
        concentrations = [
            {
                "ingredient": "Calcium chloride",
                "concentration": 50,
                "unit": "µM",
            }
        ]

        result = agent._validate_compatibility(
            concentrations=concentrations,
            organism="SAMN31331780",
            experimental_goal="lanthanide depletion",
            excluded_ingredients=["CaCl2", "Calcium chloride"]
        )

        # Should fail due to excluded ingredient
        assert not result["compatible"]

        # Should have contradictions
        validation = result["validation_results"]
        assert "contradictions" in validation
        assert len(validation["contradictions"]) > 0

    def test_validation_results_structure(self, agent):
        """
        Test that validation results have expected structure.
        """
        concentrations = [
            {"ingredient": "Magnesium sulfate", "concentration": 2, "unit": "mM"}
        ]

        result = agent._validate_compatibility(
            concentrations=concentrations,
            organism="any",
            experimental_goal="general growth"
        )

        validation = result["validation_results"]

        # Check structure
        assert "competitive_interactions" in validation
        assert "contradictions" in validation
        assert "all_passed" in validation

        # Check competitive interactions structure
        ci = validation["competitive_interactions"]
        assert "passed" in ci
        assert "severity" in ci
        assert "message" in ci

    def test_backward_compatibility(self, agent):
        """
        Test that old code calling without new parameters still works.
        """
        concentrations = [
            {"ingredient": "Magnesium sulfate", "concentration": 2, "unit": "mM"}
        ]

        # Old signature (without organism/experimental_goal)
        result = agent._validate_compatibility(concentrations)

        # Should still work (validation skipped or uses defaults)
        assert isinstance(result, dict)
        assert "compatible" in result
        assert "issues" in result


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
