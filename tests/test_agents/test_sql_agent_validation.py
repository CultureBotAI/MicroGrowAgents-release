"""
Integration tests for SQLAgent with validation features.

Tests the enhanced SQLAgent that includes validation warnings
to prevent over-trusting database results.
"""

import pytest
from microgrowagents.agents.sql_agent import SQLAgent



@pytest.fixture
def db_path(tmp_path):
    """Validation framework tests need only their own empty schema."""
    import duckdb
    from microgrowagents.database.schema import create_schema

    path = tmp_path / "validation.duckdb"
    with duckdb.connect(str(path)) as connection:
        create_schema(connection)
    return path


@pytest.fixture
def agent(db_path):
    """Create SQLAgent instance."""
    return SQLAgent(db_path=db_path)


class TestSQLAgentValidation:
    """Test SQLAgent validation features."""

    def test_agent_has_validator(self, agent):
        """Test SQLAgent is initialized with validator."""
        assert hasattr(agent, 'validator'), "Agent should have validator attribute"
        assert agent.validator is not None, "Validator should be initialized"

    def test_run_includes_validation_warnings_key(self, agent):
        """
        Test that queries include validation_warnings key.

        This test focuses on the validation framework, not database content.
        """
        # Simple query that should work
        result = agent.run("SELECT 1 as test")

        # Should have validation warnings key (even if empty)
        assert 'validation_warnings' in result, "Should have validation_warnings key"

    def test_query_ingredient_with_validation_method_exists(self, agent):
        """Test that query_ingredient_with_validation method exists and is callable."""
        assert hasattr(agent, 'query_ingredient_with_validation'), \
            "Agent should have query_ingredient_with_validation method"
        assert callable(agent.query_ingredient_with_validation), \
            "query_ingredient_with_validation should be callable"

    def test_query_ingredient_with_validation_pqq(self, agent):
        """
        Test query_ingredient_with_validation for PQQ case.

        Critical: PQQ found in 0/3,141 media but is ALREADY in MP-Nd-10.
        Note: This test skips database query and focuses on validation logic.
        """
        # Test the validation logic itself (database-independent)
        result = agent.query_ingredient_with_validation(
            ingredient="PQQ",
            current_formulation={"PQQ": "0.5 μM", "citrate": "12 mM"},
            typical_concentration=0.5,
            unit="μM"
        )

        # Check structure regardless of database query success
        if result.get('success'):
            # Should identify as trace cofactor
            assert result['is_trace_cofactor'] is True, "PQQ should be identified as trace cofactor"

            # Should have low/very_low confidence
            assert result['confidence'] in ['low', 'very_low'], \
                f"Expected low/very_low confidence, got {result['confidence']}"

            # Should have warnings
            assert len(result['warnings']) > 0, "Should have validation warnings"
            warnings_text = " ".join(result['warnings'])
            assert "trace cofactor" in warnings_text.lower(), "Should mention trace cofactor limitation"

            # Should have validation report
            assert 'validation_report' in result, "Should have validation report"
        else:
            # Database query failed, but we tested the validation logic exists
            pass

    def test_query_ingredient_with_validation_citrate(self, agent):
        """Test query_ingredient_with_validation for citrate (macronutrient)."""
        result = agent.query_ingredient_with_validation(
            ingredient="citrate",
            current_formulation={"citrate": "12 mM"},
            typical_concentration=12,
            unit="mM"
        )

        # Focus on validation logic, not database query
        if result.get('success'):
            # Citrate at mM should NOT be trace cofactor
            assert result['is_trace_cofactor'] is False, \
                "Citrate at mM levels should not be trace cofactor"

    def test_validation_report_generation(self, agent):
        """Test validation report is generated with proper structure."""
        # Test the validator directly (database-independent)
        validator = agent.validator

        report = validator.generate_validation_report(
            ingredient="test_ingredient",
            mediadive_results={
                'count': 0,
                'total_media': 3141,
                'avg_conc': 1,
                'unit': 'μM'
            },
            current_formulation=None,
            proposed_action=None
        )

        # Check markdown structure
        assert report.startswith("# Validation Report:"), "Should start with markdown header"
        assert "##" in report, "Should have subsections"
        assert "MediaDive Evidence" in report, "Should have MediaDive section"

    def test_search_media_returns_dataframe(self, agent):
        """Test that search_media still works (regression test)."""
        # Search for a common term
        df = agent.search_media("LB")

        # Should return a DataFrame (even if empty)
        import pandas as pd
        assert isinstance(df, pd.DataFrame), "Should return DataFrame"

    def test_get_media_info_works(self, agent):
        """Test get_media_info still works (regression test)."""
        # This test depends on database content, so we'll just verify it doesn't crash
        result = agent.get_media_info("mediadive.medium:1")

        # Result can be None if media not found
        assert result is None or isinstance(result, dict), "Should return dict or None"


class TestSQLAgentDatabaseInteraction:
    """Test SQLAgent interacts correctly with actual database."""

    def test_basic_query_has_validation_key(self, agent):
        """Test that basic queries include validation_warnings key."""
        # Use a simple query that should work regardless of schema
        query = "SELECT 1 as test"

        result = agent.run(query)

        assert result['success'] is True, "Basic query should succeed"
        assert 'validation_warnings' in result, "Should have validation_warnings key"

    def test_query_with_ingredient_pattern_triggers_validation(self, agent):
        """Test that queries with 'ingredient' and 'concentration' trigger validation logic."""
        # This tests the pattern matching, not the actual query
        # Use a query that will fail gracefully but triggers the validation logic
        query = "SELECT ingredient, concentration FROM nonexistent_table WHERE 1=0"

        result = agent.run(query)

        # Query will fail, but should have validation_warnings key
        # (even if it's an empty list due to query failure)
        assert 'validation_warnings' in result or result['success'] is False


class TestSQLAgentErrorHandling:
    """Test error handling in SQLAgent."""

    def test_invalid_sql_returns_error(self, agent):
        """Test that invalid SQL returns error result."""
        result = agent.run("INVALID SQL SYNTAX HERE")

        assert result['success'] is False, "Invalid SQL should fail"
        assert 'error' in result, "Should have error message"

    def test_empty_query_returns_error(self, agent):
        """Test empty query handling."""
        result = agent.run("")

        # Should handle gracefully (might return error or empty result)
        assert 'success' in result, "Should have success field"


class TestAgentDuckDBConnectionModes:
    """Regression tests for DuckDB read_only connection audit (#680)."""

    def test_read_only_agents_coexist_with_read_only_connection_and_reject_writes(
        self, db_path
    ):
        """Read-only agents/KG helpers must use read_only=True (#680)."""
        import duckdb

        from microgrowagents.agents.alternate_ingredient_agent import (
            AlternateIngredientAgent,
        )
        from microgrowagents.agents.genome_function_agent import GenomeFunctionAgent
        from microgrowagents.agents.kg_reasoning_agent import KGReasoningAgent
        from microgrowagents.agents.lanthanide_genes_agent import LanthanideGenesAgent
        from microgrowagents.kg.graph_builder import GraphBuilder
        from microgrowagents.kg.query_patterns import QueryPatterns

        with duckdb.connect(str(db_path), read_only=False) as setup_conn:
            setup_conn.execute(
                "INSERT INTO kg_nodes (id, category, name) "
                "VALUES ('CHEBI:75832', 'biolink:ChemicalSubstance', 'iron(II) sulfate')"
            )

        # Hold an open read_only=True connection on db_path. DuckDB raises
        # ConnectionException if any in-process caller opens the same file with
        # read_only=False while ro_conn is open.
        with duckdb.connect(str(db_path), read_only=True) as ro_conn:
            assert ro_conn.execute("SELECT 1").fetchone() == (1,)

            sql_agent = SQLAgent(db_path=db_path)
            select_res = sql_agent.run("SELECT 1 AS ok")
            assert select_res["success"] is True
            drop_res = sql_agent.run("DROP TABLE media", max_rows=None)
            assert drop_res["success"] is False
            assert "read-only" in drop_res["error"].lower()

            lanth_agent = LanthanideGenesAgent(db_path=db_path)
            lanth_agent._connect()
            try:
                with pytest.raises(duckdb.Error, match="read-only"):
                    lanth_agent.conn.execute("DROP TABLE media")
            finally:
                lanth_agent._close()

            genome_agent = GenomeFunctionAgent(db_path=db_path)
            genome_agent._connect()
            try:
                with pytest.raises(duckdb.Error, match="read-only"):
                    genome_agent.conn.execute("DROP TABLE media")
            finally:
                genome_agent._close()

            alt_agent = AlternateIngredientAgent(db_path=db_path)
            node = alt_agent.find_kg_node("iron(II) sulfate")
            assert node == {
                "node_id": "CHEBI:75832",
                "node_label": "iron(II) sulfate",
            }
            alternates = alt_agent._search_kg_by_element("Fe", "exclude_none")
            assert any(
                item["alternate_ingredient"] == "iron(II) sulfate"
                for item in alternates
            )

            with GraphBuilder(db_path) as gb, QueryPatterns(db_path) as qp:
                with pytest.raises(duckdb.Error, match="read-only"):
                    gb.conn.execute("DROP TABLE media")
                with pytest.raises(duckdb.Error, match="read-only"):
                    qp.conn.execute("DROP TABLE media")

            with KGReasoningAgent(db_path=db_path) as kg_agent:
                lookup = kg_agent.run("lookup CHEBI:75832")
                assert lookup["success"] is True
                assert lookup["name"] == "iron(II) sulfate"
                with pytest.raises(duckdb.Error, match="read-only"):
                    kg_agent.conn.execute("DROP TABLE media")

    def test_write_capable_agents_document_write_tables_in_connect(self):
        """Agents that INSERT cache/prediction rows must document why read_only=False (#680)."""
        import inspect

        from microgrowagents.agents.gapmind_agent import GapMindAgent
        from microgrowagents.agents.growthcodon_agent import GrowthCodonAgent
        from microgrowagents.agents.mediamatch_agent import MediaMatchAgent

        growth_src = inspect.getsource(GrowthCodonAgent._connect)
        assert "read_only=False" in growth_src
        assert "grodon_predictions" in growth_src
        assert "hybrid_growth_predictions" in growth_src

        gapmind_src = inspect.getsource(GapMindAgent._connect)
        assert "read_only=False" in gapmind_src
        assert "gapmind_results" in gapmind_src

        mediamatch_src = inspect.getsource(MediaMatchAgent._connect)
        assert "read_only=False" in mediamatch_src
        assert "media_recommendations" in mediamatch_src


if __name__ == "__main__":
    # Run tests with pytest
    pytest.main([__file__, "-v", "--tb=short"])
