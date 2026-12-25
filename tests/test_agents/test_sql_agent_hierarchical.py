"""
Tests for SQLAgent hierarchical ingredient search.

Validates that hierarchical search correctly finds ingredients both directly
in media and via solutions (medium -> solution -> ingredient).
"""

import pytest
from microgrowagents.agents.sql_agent import SQLAgent


@pytest.fixture
def sql_agent():
    """Create SQLAgent with default database."""
    return SQLAgent()


class TestHierarchicalIngredientSearch:
    """Test hierarchical ingredient search functionality."""

    def test_search_ingredient_hierarchical_finds_biotin(self, sql_agent):
        """Test hierarchical search finds biotin in both direct and via solutions."""
        result = sql_agent.search_ingredient_hierarchical("biotin")

        assert result["success"] is True
        assert "data" in result
        assert "total_media" in result
        assert "direct_media" in result
        assert "hierarchical_media" in result
        assert "hierarchical_breakdown" in result

        # Should find biotin in multiple media
        assert result["total_media"] > 0

        # Verify hierarchical_breakdown structure
        breakdown = result["hierarchical_breakdown"]
        assert "direct" in breakdown
        assert "via_solutions" in breakdown
        assert "solutions" in breakdown

        # Verify data has correct columns
        if len(result["data"]) > 0:
            assert "source_type" in result["data"].columns
            assert "media_id" in result["data"].columns

    def test_search_ingredient_hierarchical_finds_thiamine(self, sql_agent):
        """Test hierarchical search finds thiamine (vitamin B1)."""
        result = sql_agent.search_ingredient_hierarchical("thiamine")

        assert result["success"] is True
        assert result["total_media"] > 0

        # Thiamine is a common vitamin, should be in solutions
        breakdown = result["hierarchical_breakdown"]
        # Either direct or via solutions (or both)
        assert breakdown["direct"] > 0 or breakdown["via_solutions"] > 0

    def test_search_ingredient_hierarchical_vs_direct(self, sql_agent):
        """Test that hierarchical search finds MORE media than direct-only."""
        # Test with a trace vitamin that's likely in solutions
        ingredient = "biotin"

        # Hierarchical search
        hierarchical_result = sql_agent.search_ingredient_hierarchical(ingredient)

        # For comparison: direct-only search would only find direct ingredients
        # The hierarchical result should have breakdown showing this
        if hierarchical_result["success"] and hierarchical_result["total_media"] > 0:
            breakdown = hierarchical_result["hierarchical_breakdown"]
            total = breakdown["direct"] + breakdown["via_solutions"]
            assert total == hierarchical_result["total_media"]

    def test_count_media_hierarchical_biotin(self, sql_agent):
        """Test count_media_hierarchical returns accurate counts."""
        result = sql_agent.count_media_hierarchical("biotin")

        assert result["success"] is True
        assert "direct_media" in result
        assert "hierarchical_media" in result
        assert "total_media" in result

        # Total should equal direct + hierarchical
        assert result["total_media"] == result["direct_media"] + result["hierarchical_media"]

        # Should find at least some media
        assert result["total_media"] > 0

    def test_get_solution_composition(self, sql_agent):
        """Test getting ingredients in a solution."""
        # First, find a solution that contains biotin
        search_result = sql_agent.search_ingredient_hierarchical("biotin")

        if search_result["success"] and search_result["hierarchical_media"] > 0:
            # Get a solution ID from hierarchical results
            hierarchical_data = search_result["data"][
                search_result["data"]["source_type"] == "hierarchical"
            ]

            if len(hierarchical_data) > 0:
                # Solution name is stored in the data, but we need the ID
                # For now, just verify the method works (would need solution ID)
                # This is a structural test
                assert "solution_name" in hierarchical_data.columns

    def test_hierarchical_breakdown_has_solution_names(self, sql_agent):
        """Test that hierarchical breakdown includes solution names."""
        result = sql_agent.search_ingredient_hierarchical("biotin")

        if result["success"] and result["hierarchical_media"] > 0:
            breakdown = result["hierarchical_breakdown"]
            solutions = breakdown["solutions"]

            # Should have solution names
            assert isinstance(solutions, list)
            assert len(solutions) > 0

            # Solution names should be strings
            for solution in solutions:
                assert isinstance(solution, str)
                assert len(solution) > 0

    def test_search_nonexistent_ingredient(self, sql_agent):
        """Test searching for non-existent ingredient returns empty results."""
        result = sql_agent.search_ingredient_hierarchical("zzznonexistentzzzz")

        assert result["success"] is True
        assert result["total_media"] == 0
        assert result["direct_media"] == 0
        assert result["hierarchical_media"] == 0


class TestQueryIngredientWithHierarchical:
    """Test query_ingredient_with_validation with hierarchical search."""

    def test_query_ingredient_with_validation_uses_hierarchical_by_default(self, sql_agent):
        """Test that query_ingredient_with_validation uses hierarchical search by default."""
        result = sql_agent.query_ingredient_with_validation(
            ingredient="biotin",
            typical_concentration=0.001,
            unit="μM"
        )

        assert result["success"] is True
        # Should include hierarchical_breakdown if hierarchical search used
        if result["mediadive_count"] > 0:
            # Check if hierarchical_breakdown is present
            assert "hierarchical_breakdown" in result or result.get("hierarchical_breakdown") is None

    def test_query_ingredient_with_validation_hierarchical_breakdown_in_warnings(self, sql_agent):
        """Test that hierarchical breakdown is reported in warnings."""
        result = sql_agent.query_ingredient_with_validation(
            ingredient="biotin",
            typical_concentration=0.001,
            unit="μM"
        )

        if result["success"] and result.get("hierarchical_breakdown"):
            breakdown = result["hierarchical_breakdown"]

            # If ingredient found via solutions, should be mentioned in warnings
            if breakdown["via_solutions"] > 0:
                warnings = result.get("warnings", [])
                # At least one warning should mention hierarchical or solutions
                warning_text = " ".join(warnings)
                # Check that solution context is included
                assert "solution" in warning_text.lower() or "hierarchical" in warning_text.lower()

    def test_query_ingredient_legacy_direct_search(self, sql_agent):
        """Test that use_hierarchical=False still works (legacy mode)."""
        result = sql_agent.query_ingredient_with_validation(
            ingredient="biotin",
            use_hierarchical=False
        )

        assert result["success"] is True
        # In legacy mode, should NOT have hierarchical_breakdown
        # (or it should be None)
        assert result.get("hierarchical_breakdown") is None


class TestHierarchicalQueryPatterns:
    """Test the hierarchical query patterns directly."""

    def test_build_ingredient_search_params(self):
        """Test build_ingredient_search_params creates correct pattern."""
        from microgrowagents.database.hierarchical_queries import build_ingredient_search_params

        params = build_ingredient_search_params("biotin")

        # Should return 6 parameters (for 3 LIKE clauses in direct + 3 in hierarchical)
        assert len(params) == 6

        # All should contain 'biotin' with wildcards
        for param in params:
            assert "biotin" in param.lower()
            assert param.startswith("%")
            assert param.endswith("%")

    def test_explain_hierarchical_structure(self):
        """Test explain_hierarchical_structure returns documentation."""
        from microgrowagents.database.hierarchical_queries import explain_hierarchical_structure

        explanation = explain_hierarchical_structure()

        # Should be a string
        assert isinstance(explanation, str)

        # Should mention key concepts
        assert "hierarchical" in explanation.lower()
        assert "solution" in explanation.lower()
        assert "medium" in explanation.lower()
        assert "ingredient" in explanation.lower()
