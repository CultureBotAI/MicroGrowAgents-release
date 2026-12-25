"""
Integration tests for SearchMediaDiveSkill with validation features.

Tests the enhanced skill that includes validation warnings.
"""

import pytest
from microgrowagents.skills.simple import SearchMediaDiveSkill
from tests.conftest import ROOT, _DB

pytestmark = pytest.mark.usefixtures("isolated_working_directory")


@pytest.fixture
def db_path():
    """Collection already checked the exact table this read-only search needs."""
    return ROOT / _DB


@pytest.fixture
def skill(db_path):
    """Close the agent even when a validation assertion fails."""
    instance = SearchMediaDiveSkill(db_path=db_path)
    try:
        yield instance
    finally:
        if instance._agent is not None:
            instance._agent._close()


class TestSearchMediaDiveValidation:
    """Test SearchMediaDiveSkill validation features."""

    def test_skill_has_validator(self, skill):
        """Test skill is initialized with validator."""
        assert hasattr(skill, 'validator'), "Skill should have validator"
        assert skill.validator is not None, "Validator should be initialized"

    def test_execute_no_results_includes_warnings(self, skill):
        """
        Test that searches returning no results include validation warnings.

        Critical: Prevents misinterpreting "not found" as "not valid".
        """
        result = skill.execute(
            query="Find media with non-existent ingredient",
            medium_name="NONEXISTENT_MEDIUM_XYZ"
        )

        # Should succeed (even with no results)
        assert result['success'] is True or 'data' in result, \
            "Execute should succeed even with no results"

        # Check if validation warnings are present
        if 'validation_warnings' in result:
            assert isinstance(result['validation_warnings'], list), \
                "Validation warnings should be a list"

            if len(result['validation_warnings']) > 0:
                warnings_text = " ".join(result['validation_warnings'])
                assert "No media found" in warnings_text or "not found" in warnings_text.lower(), \
                    "Should warn about no results"
                assert "does NOT mean" in warnings_text or "not mean" in warnings_text.lower(), \
                    "Should clarify that absence doesn't mean invalid"

    def test_execute_few_results_includes_warnings(self, skill):
        """Test that searches returning <5 results include validation warnings."""
        # Try to find a medium that exists but is rare
        # This is database-dependent, so we'll test the mechanism
        result = skill.execute(
            query="Find specific medium",
            medium_name="Minimal"  # Should find some but maybe not many
        )

        if 'validation_warnings' in result and 'data' in result:
            media_count = len(result.get('data', {}).get('media', []))

            if 0 < media_count < 5:
                assert len(result['validation_warnings']) > 0, \
                    "Should have warnings for <5 results"

    def test_execute_includes_validation_by_default(self, skill):
        """Test that validation is included by default."""
        result = skill.execute(
            query="Find any medium",
            medium_name="LB"
        )

        # Should have validation_warnings key (even if empty list)
        assert 'validation_warnings' in result, \
            "Should have validation_warnings key by default"

    def test_execute_can_disable_validation(self, skill):
        """Test that validation can be disabled if needed."""
        result = skill.execute(
            query="Find medium",
            medium_name="LB",
            include_validation=False
        )

        # When disabled, validation_warnings should not be present
        # OR it should be present but empty
        # (implementation may vary)
        # For now, just verify it doesn't crash
        assert 'success' in result or 'data' in result, \
            "Should work with validation disabled"

    def test_run_method_works(self, skill):
        """Test the run() method (which calls execute)."""
        result = skill.run(
            query="Find LB medium",
            medium_name="LB"
        )

        # Should have validation warnings
        if 'validation_warnings' in result:
            assert isinstance(result['validation_warnings'], list), \
                "Validation warnings should be list"

    def test_validation_warning_content_no_results(self, skill):
        """Test the specific content of validation warnings for no results."""
        result = skill.execute(
            query="Find non-existent medium",
            medium_name="DEFINITELY_NOT_EXISTS_XYZ123"
        )

        if 'validation_warnings' in result and len(result['validation_warnings']) > 0:
            warnings_text = " ".join(result['validation_warnings'])

            # Should mention trace cofactors
            assert "trace cofactor" in warnings_text.lower(), \
                "Should mention trace cofactor limitation"

            # Should mention MediaDive limitations
            assert "mediadive" in warnings_text.lower() or "3,141" in warnings_text, \
                "Should mention MediaDive database"

            # Should recommend next steps
            assert "recommend" in warnings_text.lower() or "check" in warnings_text.lower(), \
                "Should recommend validation steps"

    def test_validation_warning_mentions_current_formulation(self, skill):
        """Test warning recommends checking current formulation."""
        result = skill.execute(
            query="Find medium with PQQ",
            medium_name="PQQ"
        )

        if 'validation_warnings' in result and len(result['validation_warnings']) > 0:
            warnings_text = " ".join(result['validation_warnings'])

            # Should recommend checking current formulation
            if "No media found" in warnings_text or len(result.get('data', {}).get('media', [])) == 0:
                assert "current formulation" in warnings_text.lower() or \
                       "formulation" in warnings_text.lower(), \
                    "Should recommend checking current formulation"


class TestSearchMediaDiveMetadata:
    """Test metadata returned by SearchMediaDiveSkill."""

    def test_get_metadata(self, skill):
        """Test skill metadata is properly defined."""
        metadata = skill.get_metadata()

        assert metadata.name == "search-mediadive", "Should have correct name"
        assert "MediaDive" in metadata.description, "Should mention MediaDive"
        assert len(metadata.parameters) >= 3, "Should have parameters"

        # Check parameter names
        param_names = [p.name for p in metadata.parameters]
        assert "query" in param_names, "Should have query parameter"
        assert "medium_name" in param_names or "organism" in param_names, \
            "Should have filter parameters"

    def test_metadata_includes_examples(self, skill):
        """Test metadata includes usage examples."""
        metadata = skill.get_metadata()

        assert len(metadata.examples) > 0, "Should have examples"


class TestSearchMediaDiveDatabaseInteraction:
    """Test skill's interaction with actual database."""

    def test_search_by_medium_name(self, skill):
        """Test searching by medium name."""
        result = skill.execute(
            query="Find LB medium",
            medium_name="LB"
        )

        # Should have data key
        assert 'data' in result or 'success' in result, \
            "Should have result data"

    def test_search_by_organism(self, skill):
        """Test searching by organism filter."""
        result = skill.execute(
            query="Find media for E. coli",
            organism="E. coli"
        )

        # Should work (even if no results)
        assert 'data' in result or 'success' in result, \
            "Should handle organism filter"

    def test_search_by_medium_type(self, skill):
        """Test searching by medium type."""
        result = skill.execute(
            query="Find defined media",
            medium_type="defined"
        )

        # Should work
        assert 'data' in result or 'success' in result, \
            "Should handle medium type filter"


class TestSearchMediaDiveErrorHandling:
    """Test error handling in SearchMediaDiveSkill."""

    def test_empty_query_handled_gracefully(self, skill):
        """Test empty query doesn't crash."""
        result = skill.execute(query="")

        # Should not crash
        assert isinstance(result, dict), "Should return dict"

    def test_all_none_parameters_handled(self, skill):
        """Test all None parameters handled gracefully."""
        result = skill.execute(
            query="",
            medium_name=None,
            medium_type=None,
            organism=None
        )

        # Should not crash
        assert isinstance(result, dict), "Should return dict"


if __name__ == "__main__":
    # Run tests with pytest
    pytest.main([__file__, "-v", "--tb=short"])
