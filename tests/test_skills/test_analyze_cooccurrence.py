"""
Tests for AnalyzeCooccurrenceSkill.

Tests skill wrapper for ingredient co-occurrence analysis.
"""

import pytest
from microgrowagents.skills.simple import AnalyzeCooccurrenceSkill


class TestAnalyzeCooccurrenceSkill:
    """Test co-occurrence analysis skill."""

    @pytest.fixture
    def skill(self):
        """Create skill instance for testing."""
        return AnalyzeCooccurrenceSkill()

    def test_skill_initialization(self, skill):
        """Test skill initializes correctly."""
        assert skill is not None
        assert skill.db_path.exists()

    def test_get_metadata(self, skill):
        """Test skill metadata."""
        metadata = skill.get_metadata()

        assert metadata.name == "analyze-ingredient-cooccurrence"
        assert metadata.version == "1.0.0"
        assert len(metadata.parameters) > 0
        assert len(metadata.examples) > 0

    def test_run_with_ingredients(self, skill):
        """Test skill execution with ingredient list."""
        result = skill.execute(
            query="Find ingredients that co-occur with glucose",
            ingredients=["glucose"],
            top_n=5
        )

        # Should succeed
        assert result["success"] is True
        assert "data" in result
        assert "formatted" in result

        # Data should be list of association results
        assert isinstance(result["data"], list)
        assert len(result["data"]) > 0

    def test_run_with_formulation(self, skill):
        """Test skill execution with formulation."""
        formulation = {
            "glucose": "10 g/L",
            "NH4Cl": "1 g/L",
            "K2HPO4": "0.5 g/L"
        }

        result = skill.execute(
            query="Analyze formulation co-occurrence",
            formulation=formulation
        )

        # Should succeed
        assert result["success"] is True
        assert "data" in result
        assert "formatted" in result

        # Data should be formulation analysis
        assert "ingredient_count" in result["data"]
        assert result["data"]["ingredient_count"] == 3

    def test_run_with_validate_pair(self, skill):
        """Test skill execution with pair validation."""
        result = skill.execute(
            query="Validate glucose and NH4Cl pair",
            validate_pair=("glucose", "NH4Cl"),
            formulation={"glucose": "10 g/L"}
        )

        # Should succeed
        assert result["success"] is True
        assert "data" in result

        # Data should be validation result
        assert "supported" in result["data"]
        assert "co_occurrence" in result["data"]

    def test_run_with_json_output(self, skill):
        """Test skill execution with JSON output format."""
        result = skill.execute(
            query="Find PQQ associations",
            ingredients=["PQQ"],
            top_n=3,
            output_format="json"
        )

        # Should succeed
        assert result["success"] is True
        assert "formatted" in result

        # Formatted output should be valid JSON
        import json
        try:
            json.loads(result["formatted"])
        except json.JSONDecodeError:
            pytest.fail("Formatted output is not valid JSON")

    def test_run_with_markdown_output(self, skill):
        """Test skill execution with markdown output format."""
        result = skill.execute(
            query="Find glucose associations",
            ingredients=["glucose"],
            top_n=3,
            output_format="markdown"
        )

        # Should succeed
        assert result["success"] is True
        assert "formatted" in result

        # Formatted output should be string with markdown
        assert isinstance(result["formatted"], str)
        assert "#" in result["formatted"]  # Markdown headers

    def test_run_with_min_tfidf_filter(self, skill):
        """Test skill execution with TF-IDF filter."""
        result = skill.execute(
            query="Find high-confidence associations for glucose",
            ingredients=["glucose"],
            top_n=10,
            min_tfidf=0.5  # High threshold
        )

        # Should succeed
        assert result["success"] is True
        assert "data" in result

        # All associations should have TF-IDF >= 0.5
        for assoc_result in result["data"]:
            for assoc in assoc_result["associations"]:
                assert assoc["tfidf_score"] >= 0.5

    def test_run_with_nonexistent_ingredient(self, skill):
        """Test skill execution with ingredient that doesn't exist."""
        result = skill.execute(
            query="Find associations for nonexistent ingredient",
            ingredients=["nonexistent_ingredient_xyz"],
            top_n=5
        )

        # Should succeed but return empty results
        assert result["success"] is True
        assert len(result["data"]) > 0
        assert len(result["data"][0]["associations"]) == 0

    def test_run_no_parameters(self, skill):
        """Test skill execution with no parameters (matrix mode)."""
        result = skill.execute(
            query="Show top co-occurrence pairs",
            top_n=10
        )

        # Should succeed
        assert result["success"] is True
        assert "data" in result

        # Data should be list of pairs
        assert isinstance(result["data"], list)
        assert len(result["data"]) <= 10

    def test_formatted_output_validation_result(self, skill):
        """Test formatted output for validation result."""
        result = skill.execute(
            query="Validate glucose and NH4Cl",
            validate_pair=("glucose", "NH4Cl"),
            output_format="markdown"
        )

        formatted = result["formatted"]

        # Should have key sections
        assert "Ingredient Pair Validation" in formatted
        assert "Supported" in formatted
        assert "Co-occurrence" in formatted
        assert "TF-IDF Score" in formatted

    def test_formatted_output_formulation_analysis(self, skill):
        """Test formatted output for formulation analysis."""
        formulation = {
            "glucose": "10 g/L",
            "NH4Cl": "1 g/L"
        }

        result = skill.execute(
            query="Analyze formulation",
            formulation=formulation,
            output_format="markdown"
        )

        formatted = result["formatted"]

        # Should have key sections
        assert "Formulation Co-occurrence Analysis" in formatted
        assert "Ingredient Count" in formatted
        assert "Formulation Score" in formatted
        assert "Pairwise Associations" in formatted

    def test_formatted_output_associations(self, skill):
        """Test formatted output for associations."""
        result = skill.execute(
            query="Find PQQ associations",
            ingredients=["PQQ"],
            top_n=5,
            output_format="markdown"
        )

        formatted = result["formatted"]

        # Should have key sections
        assert "Ingredient Co-occurrence Associations" in formatted
        assert "PQQ" in formatted or "pqq" in formatted.lower()
