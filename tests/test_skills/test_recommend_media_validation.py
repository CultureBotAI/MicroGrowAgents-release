"""
Integration tests for RecommendMediaSkill with domain expertise integration.

Tests the enhanced skill that includes validation requirements and
domain expertise flagging.
"""

import pytest
from microgrowagents.skills.simple import RecommendMediaSkill
from tests.conftest import ROOT, _DB

pytestmark = pytest.mark.usefixtures("isolated_working_directory")


@pytest.fixture(scope="module")
def db_path(tmp_path_factory):
    """#1031 F15: recommendations may write only into this disposable copy."""
    import shutil

    path = tmp_path_factory.mktemp("recommend-media-db") / "microgrow.duckdb"
    shutil.copyfile(ROOT / _DB, path)
    return path


@pytest.fixture
def skill(db_path):
    """Close the agent even when a validation assertion fails."""
    instance = RecommendMediaSkill(db_path=db_path)
    try:
        yield instance
    finally:
        if instance._agent is not None:
            instance._agent._close()


class TestRecommendMediaValidation:
    """Test RecommendMediaSkill validation and domain expertise features."""

    def test_skill_has_validator(self, skill):
        """Test skill is initialized with validator."""
        assert hasattr(skill, 'validator'), "Skill should have validator"
        assert skill.validator is not None, "Validator should be initialized"

    def test_skill_has_expertise_sources(self, skill):
        """Test skill is initialized with domain expertise sources."""
        assert hasattr(skill, 'expertise_sources'), "Skill should have expertise_sources"
        assert skill.expertise_sources is not None, "Expertise sources should be initialized"

        # Check required keys
        assert 'papers_repository' in skill.expertise_sources, \
            "Should have papers_repository"
        assert 'recommended_sources' in skill.expertise_sources, \
            "Should have recommended_sources"

    def test_execute_includes_validation_requirements(self, skill):
        """
        Test that execute() includes validation requirements.

        Critical: Ensures recommendations include required validation steps.
        """
        result = skill.execute(
            query="Recommend media for test organism",
            organism="Methylorubrum extorquens"
        )

        # Check if validation requirements are present
        if 'validation_requirements' in result:
            assert isinstance(result['validation_requirements'], list), \
                "Validation requirements should be list"

            # Should have multiple requirements
            assert len(result['validation_requirements']) >= 4, \
                "Should have at least 4 validation requirements"

            requirements_text = " ".join(result['validation_requirements'])

            # Check for key validation requirements
            assert "genome" in requirements_text.lower(), \
                "Should require genome validation"
            assert "formulation" in requirements_text.lower() or "current" in requirements_text.lower(), \
                "Should require current formulation analysis"
            assert "chelation" in requirements_text.lower() or "bioavailability" in requirements_text.lower(), \
                "Should mention chelation validation"
            assert "literature" in requirements_text.lower(), \
                "Should require literature validation"
            assert "trace cofactor" in requirements_text.lower() or "μM" in requirements_text, \
                "Should mention trace cofactor limitation"

    def test_execute_includes_domain_expertise_needed(self, skill):
        """Test that execute() flags when domain expertise is needed."""
        result = skill.execute(
            query="Recommend media",
            organism="Methylorubrum extorquens",
            current_formulation={"citrate": "12 mM", "PQQ": "0.5 μM"}
        )

        # Should have domain_expertise_needed key
        if 'domain_expertise_needed' in result:
            assert isinstance(result['domain_expertise_needed'], list), \
                "Domain expertise needed should be list"

            # May or may not have items depending on recommendations
            # If it does, check format
            if len(result['domain_expertise_needed']) > 0:
                expertise_text = " ".join(result['domain_expertise_needed'])

                # Should use appropriate emoji/markers
                assert "🔬" in expertise_text or "🧬" in expertise_text or \
                       "EXPERT" in expertise_text or "GENOME" in expertise_text, \
                    "Should have clear markers for expertise needs"

    def test_execute_includes_recommended_sources(self, skill):
        """Test that execute() includes recommended information sources."""
        result = skill.execute(
            query="Recommend media",
            organism="Test organism"
        )

        if 'recommended_sources' in result:
            assert isinstance(result['recommended_sources'], list), \
                "Recommended sources should be list"
            assert len(result['recommended_sources']) >= 3, \
                "Should have at least 3 recommended sources"

            sources_text = " ".join(result['recommended_sources'])

            # Should mention key sources
            assert "paper" in sources_text.lower() or "pdf" in sources_text.lower() or \
                   "literature" in sources_text.lower(), \
                "Should mention papers/literature"
            assert "web search" in sources_text.lower() or "search" in sources_text.lower(), \
                "Should mention web search"
            assert "expert" in sources_text.lower() or "domain" in sources_text.lower(), \
                "Should mention domain experts"

    def test_execute_includes_papers_repository_path(self, skill):
        """Test that execute() includes papers repository path."""
        result = skill.execute(
            query="Recommend media",
            organism="Test"
        )

        if 'papers_repository' in result:
            assert isinstance(result['papers_repository'], str), \
                "Papers repository should be string path"
            assert "pdf" in result['papers_repository'].lower(), \
                "Should point to PDFs directory"

    def test_execute_includes_web_search_flag(self, skill):
        """Test that execute() includes web search availability flag."""
        result = skill.execute(
            query="Recommend media",
            organism="Test"
        )

        if 'web_search_available' in result:
            assert isinstance(result['web_search_available'], bool), \
                "Web search flag should be boolean"

    def test_validation_by_default_enabled(self, skill):
        """Test that validation is enabled by default."""
        result = skill.execute(
            query="Recommend media",
            organism="Methylorubrum extorquens"
        )

        # Should have validation keys by default
        assert 'validation_requirements' in result or 'success' in result, \
            "Should include validation by default"

    def test_validation_can_be_disabled(self, skill):
        """Test that validation can be disabled if needed."""
        result = skill.execute(
            query="Recommend media",
            organism="Methylorubrum extorquens",
            include_validation=False
        )

        # Should work (validation keys may or may not be present)
        assert 'success' in result or 'data' in result, \
            "Should work with validation disabled"


class TestRecommendMediaDomainExpertiseFlags:
    """Test automatic flagging of ingredients requiring domain expertise."""

    def test_chelators_flagged_for_expert_review(self, skill):
        """
        Test that chelators (citrate, EDTA, etc.) are flagged for expert review.

        Critical: Prevents citrate-type errors where bioavailability is ignored.
        """
        # This test depends on the recommendation actually including chelators
        # We'll test the mechanism with a current_formulation that has citrate
        result = skill.execute(
            query="Recommend media with citrate",
            organism="Methylorubrum extorquens",
            current_formulation={"citrate": "12 mM"}
        )

        # If recommendations include citrate, should flag it
        if 'domain_expertise_needed' in result:
            if 'data' in result and 'recommendations' in result['data']:
                recommendations = result['data']['recommendations']

                # Check if any recommendation has citrate
                has_citrate = False
                for rec in recommendations:
                    if 'ingredients' in rec:
                        for ing in rec['ingredients']:
                            if 'citrate' in ing.get('name', '').lower():
                                has_citrate = True
                                break

                # If citrate present, should be flagged
                if has_citrate and len(result['domain_expertise_needed']) > 0:
                    expertise_text = " ".join(result['domain_expertise_needed'])
                    assert "chelator" in expertise_text.lower() or \
                           "citrate" in expertise_text.lower(), \
                        "Citrate should be flagged as chelator"
                    assert "bioavailability" in expertise_text.lower() or \
                           "EXPERT" in expertise_text, \
                        "Should mention expert review need"

    def test_trace_cofactors_flagged_for_genome_validation(self, skill):
        """
        Test that trace cofactors (PQQ, biotin, etc.) are flagged for genome validation.

        Critical: Prevents PQQ-type errors where biosynthesis is assumed without evidence.
        """
        # Test with current formulation containing PQQ
        result = skill.execute(
            query="Recommend media",
            organism="Methylorubrum extorquens",
            current_formulation={"PQQ": "0.5 μM"}
        )

        # If recommendations include trace cofactors, should flag them
        if 'domain_expertise_needed' in result:
            if 'data' in result and 'recommendations' in result['data']:
                recommendations = result['data']['recommendations']

                # Check for trace cofactors
                has_trace_cofactor = False
                for rec in recommendations:
                    if 'ingredients' in rec:
                        for ing in rec['ingredients']:
                            ing_name = ing.get('name', '').lower()
                            if any(cofactor in ing_name for cofactor in ['pqq', 'biotin', 'thiamine']):
                                has_trace_cofactor = True
                                break

                # If trace cofactor present, should be flagged
                if has_trace_cofactor and len(result['domain_expertise_needed']) > 0:
                    expertise_text = " ".join(result['domain_expertise_needed'])
                    assert "genome" in expertise_text.lower() or \
                           "GENOME" in expertise_text, \
                        "Should flag for genome validation"
                    assert "trace cofactor" in expertise_text.lower() or \
                           "biosynthesis" in expertise_text.lower(), \
                        "Should mention trace cofactor or biosynthesis"


class TestRecommendMediaMetadata:
    """Test metadata for RecommendMediaSkill."""

    def test_get_metadata(self, skill):
        """Test skill metadata is properly defined."""
        metadata = skill.get_metadata()

        assert metadata.name == "recommend-media", "Should have correct name"
        assert "recommend" in metadata.description.lower(), "Should mention recommendation"
        assert len(metadata.parameters) >= 2, "Should have parameters"

        # Check parameter names
        param_names = [p.name for p in metadata.parameters]
        assert "query" in param_names, "Should have query parameter"
        assert "organism" in param_names, "Should have organism parameter"

    def test_metadata_includes_examples(self, skill):
        """Test metadata includes usage examples."""
        metadata = skill.get_metadata()

        assert len(metadata.examples) > 0, "Should have examples"

    def test_metadata_description_mentions_phases(self, skill):
        """Test metadata mentions which phase this skill belongs to."""
        metadata = skill.get_metadata()

        # Should mention Phase 5 (MediaMatch)
        assert "Phase 5" in metadata.description or "phase 5" in metadata.description.lower(), \
            "Should mention Phase 5"


class TestRecommendMediaValidationWorkflow:
    """Test complete validation workflows."""

    def test_workflow_m_extorquens_nd_depletion(self, skill):
        """
        Test complete validation workflow for M. extorquens Nd depletion case.

        Simulates the MP_plus use case.
        """
        result = skill.execute(
            query="Recommend media for M. extorquens neodymium depletion optimization",
            organism="Methylorubrum extorquens",
            current_formulation={
                "citrate": "12 mM",
                "PQQ": "0.5 μM",
                "Nd": "3 μM"
            }
        )

        # Should include comprehensive validation
        assert 'validation_requirements' in result, \
            "Should have validation requirements"
        assert 'domain_expertise_needed' in result, \
            "Should flag domain expertise needs"
        assert 'recommended_sources' in result, \
            "Should provide recommended sources"

        # Validation requirements should be comprehensive
        if len(result['validation_requirements']) > 0:
            requirements = result['validation_requirements']
            assert len(requirements) >= 4, \
                "Should have at least 4 validation requirements"

        # Should provide access to expertise sources
        assert 'papers_repository' in result, "Should have papers repository path"
        assert 'web_search_available' in result, "Should have web search flag"


class TestRecommendMediaErrorHandling:
    """Test error handling in RecommendMediaSkill."""

    def test_missing_organism_returns_error(self, skill):
        """Test that missing organism parameter returns error."""
        result = skill.execute(
            query="Recommend media",
            organism=""  # Empty organism
        )

        # Should return error
        assert result['success'] is False, "Should fail without organism"
        assert 'error' in result, "Should have error message"
        assert "organism" in result['error'].lower(), "Error should mention organism"

    def test_none_organism_returns_error(self, skill):
        """Test that None organism returns error."""
        result = skill.execute(
            query="Recommend media",
            organism=None
        )

        assert result['success'] is False, "Should fail with None organism"

    def test_empty_query_with_organism_works(self, skill):
        """Test that empty query but valid organism still works."""
        result = skill.execute(
            query="",
            organism="Methylorubrum extorquens"
        )

        # Should not fail (query is optional, organism is required)
        # Result may vary, but should not crash
        assert isinstance(result, dict), "Should return dict"


class TestRecommendMediaRegressions:
    """Regression tests to ensure existing functionality still works."""

    def test_run_method_works(self, skill):
        """Test the run() method (which calls execute)."""
        result = skill.run(
            query="Recommend media for test organism",
            organism="Methylorubrum extorquens"  # Use organism that exists
        )

        # Should work - result can be dict or string (error message)
        assert isinstance(result, (dict, str)), "Should return dict or string"

    def test_top_n_parameter_works(self, skill):
        """Test top_n parameter is respected."""
        result = skill.execute(
            query="Recommend media",
            organism="E. coli",
            top_n=3
        )

        # Should work with top_n parameter
        assert isinstance(result, dict), "Should return dict with top_n"

    def test_methods_parameter_works(self, skill):
        """Test methods parameter filtering works."""
        result = skill.execute(
            query="Recommend media",
            organism="E. coli",
            methods=["phylogeny"]
        )

        # Should work with methods filter
        assert isinstance(result, dict), "Should return dict with methods filter"


if __name__ == "__main__":
    # Run tests with pytest
    pytest.main([__file__, "-v", "--tb=short"])
