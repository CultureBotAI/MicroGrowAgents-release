"""
Tests for AnalyzeLanthanideGenesSkill.
"""

import json
import pytest
from pathlib import Path

from microgrowagents.skills.simple import AnalyzeLanthanideGenesSkill


class TestAnalyzeLanthanideGenesSkill:
    """Test AnalyzeLanthanideGenesSkill functionality."""

    @pytest.fixture
    def skill(self):
        """Create AnalyzeLanthanideGenesSkill instance for testing."""
        return AnalyzeLanthanideGenesSkill(
            db_path=Path("data/processed/microgrow.duckdb")
        )

    @pytest.fixture
    def am1_organism(self):
        """M. extorquens AM1 genome ID."""
        return "SAMN31331780"

    def test_skill_initialization(self, skill):
        """Test skill initialization."""
        assert skill is not None
        assert skill.db_path is not None

    def test_skill_metadata(self, skill):
        """Test skill metadata is properly defined."""
        metadata = skill.get_metadata()

        assert metadata.name == "analyze-lanthanide-genes"
        assert metadata.description is not None
        assert metadata.category == "simple"
        assert metadata.requires_database is True
        assert metadata.requires_internet is False
        assert len(metadata.parameters) > 0
        assert len(metadata.examples) > 0

    def test_skill_parameters(self, skill):
        """Test skill parameters are defined."""
        metadata = skill.get_metadata()
        param_names = [p.name for p in metadata.parameters]

        # Required parameters
        assert "organism" in param_names

        # Optional parameters
        assert "categories" in param_names
        assert "min_confidence" in param_names
        assert "output_format" in param_names

    def test_execute_basic(self, skill, am1_organism):
        """Test basic skill execution."""
        result = skill.execute(
            organism=am1_organism,
            output_format="markdown"
        )

        assert result["success"]
        assert "data" in result
        assert "formatted_output" in result
        assert "metadata" in result

    def test_execute_with_categories(self, skill, am1_organism):
        """Test execution with specific categories."""
        result = skill.execute(
            organism=am1_organism,
            categories=["xoxf_methanol_dehydrogenase", "tonb_receptors"],
            output_format="markdown"
        )

        assert result["success"]
        data = result["data"]

        # Should only analyze requested categories
        assert "xoxf_methanol_dehydrogenase" in data["categories"]
        assert "tonb_receptors" in data["categories"]

    def test_execute_with_confidence_filter(self, skill, am1_organism):
        """Test execution with confidence filtering."""
        # Get all genes
        result_low = skill.execute(
            organism=am1_organism,
            min_confidence="LOW",
            output_format="json"
        )

        # Get only high confidence
        result_high = skill.execute(
            organism=am1_organism,
            min_confidence="HIGH",
            output_format="json"
        )

        assert result_low["success"]
        assert result_high["success"]

        low_total = result_low["data"]["summary"]["total_genes"]
        high_total = result_high["data"]["summary"]["total_genes"]

        # High confidence should have fewer genes
        assert high_total <= low_total

    def test_markdown_output_format(self, skill, am1_organism):
        """Test markdown output formatting."""
        result = skill.execute(
            organism=am1_organism,
            categories=["xoxf_methanol_dehydrogenase"],
            output_format="markdown"
        )

        assert result["success"]
        assert result["output_format"] == "markdown"

        markdown = result["formatted_output"]
        assert isinstance(markdown, str)

        # Check markdown structure
        assert "# Lanthanide Utilization Genes" in markdown
        assert "## Summary" in markdown
        assert "## Biological Interpretation" in markdown
        assert "| Locus Tag |" in markdown  # Table header

    def test_json_output_format(self, skill, am1_organism):
        """Test JSON output formatting."""
        result = skill.execute(
            organism=am1_organism,
            categories=["xoxf_methanol_dehydrogenase"],
            output_format="json"
        )

        assert result["success"]
        assert result["output_format"] == "json"

        json_str = result["formatted_output"]
        assert isinstance(json_str, str)

        # Should be valid JSON
        json_data = json.loads(json_str)
        assert "organism" in json_data
        assert "summary" in json_data
        assert "categories" in json_data

    def test_tsv_output_format(self, skill, am1_organism):
        """Test TSV output formatting."""
        result = skill.execute(
            organism=am1_organism,
            categories=["xoxf_methanol_dehydrogenase"],
            output_format="tsv"
        )

        assert result["success"]
        assert result["output_format"] == "tsv"

        tsv = result["formatted_output"]
        assert isinstance(tsv, str)

        # Check TSV structure
        lines = tsv.split("\n")
        assert len(lines) > 1  # Header + at least one data row

        # Check header
        header = lines[0]
        assert "Category" in header
        assert "Locus_Tag" in header
        assert "Gene_Symbol" in header
        assert "Product" in header
        assert "Confidence" in header

    def test_markdown_includes_interpretation(self, skill, am1_organism):
        """Test markdown output includes biological interpretation."""
        result = skill.execute(
            organism=am1_organism,
            output_format="markdown"
        )

        assert result["success"]
        markdown = result["formatted_output"]

        # Should include interpretation section
        assert "Biological Interpretation" in markdown
        assert "Lanthanide switch" in markdown or "methanol dehydrogenase" in markdown

    def test_markdown_includes_references(self, skill, am1_organism):
        """Test markdown output includes scientific references."""
        result = skill.execute(
            organism=am1_organism,
            output_format="markdown"
        )

        assert result["success"]
        markdown = result["formatted_output"]

        # Should include references section
        assert "## References" in markdown
        assert "Nakagawa" in markdown or "Good" in markdown or "Wehrmann" in markdown

    def test_xoxf_detection_in_output(self, skill, am1_organism):
        """Test that XoxF genes are detected and reported."""
        result = skill.execute(
            organism=am1_organism,
            categories=["xoxf_methanol_dehydrogenase"],
            output_format="markdown"
        )

        assert result["success"]

        # Check data
        xoxf_data = result["data"]["categories"]["xoxf_methanol_dehydrogenase"]
        assert xoxf_data["count"] >= 1

        # Check markdown mentions XoxF
        markdown = result["formatted_output"]
        assert "XoxF" in markdown or "xoxF" in markdown

    def test_summary_statistics_in_output(self, skill, am1_organism):
        """Test that summary statistics are included."""
        result = skill.execute(
            organism=am1_organism,
            output_format="markdown"
        )

        assert result["success"]
        markdown = result["formatted_output"]

        # Summary section should include statistics
        assert "Total Genes" in markdown
        assert "Categories Analyzed" in markdown
        assert "High Confidence" in markdown
        assert "Medium Confidence" in markdown
        assert "Low Confidence" in markdown

    def test_category_tables_in_markdown(self, skill, am1_organism):
        """Test that category tables are formatted properly."""
        result = skill.execute(
            organism=am1_organism,
            categories=["xoxf_methanol_dehydrogenase", "pqq_biosynthesis"],
            output_format="markdown"
        )

        assert result["success"]
        markdown = result["formatted_output"]

        # Should have category headers
        assert "## XoxF Methanol Dehydrogenase" in markdown or "## " in markdown
        assert "## PQQ Biosynthesis" in markdown or "biosynthesis" in markdown.lower()

    def test_invalid_organism_handling(self, skill):
        """Test handling of invalid organism."""
        result = skill.execute(
            organism="INVALID_ORG",
            output_format="markdown"
        )

        # Should fail gracefully
        assert not result["success"]
        assert "error" in result

    def test_metadata_in_result(self, skill, am1_organism):
        """Test that metadata is included in result."""
        result = skill.execute(
            organism=am1_organism,
            output_format="json"
        )

        assert result["success"]
        metadata = result["metadata"]

        assert metadata["skill"] == "analyze-lanthanide-genes"
        assert metadata["organism"] == am1_organism
        assert "query_params" in metadata

    def test_all_categories_analysis(self, skill, am1_organism):
        """Test analysis of all 8 categories."""
        result = skill.execute(
            organism=am1_organism,
            categories=None,  # All categories
            output_format="json"
        )

        assert result["success"]

        # Should find genes in multiple categories
        summary = result["data"]["summary"]
        assert summary["total_genes"] >= 50
        assert summary["total_categories"] == 8

    def test_output_format_default(self, skill, am1_organism):
        """Test default output format is markdown."""
        result = skill.execute(
            organism=am1_organism,
            categories=["xoxf_methanol_dehydrogenase"]
            # No output_format specified
        )

        assert result["success"]
        assert result["output_format"] == "markdown"
        assert isinstance(result["formatted_output"], str)

    def test_confidence_default(self, skill, am1_organism):
        """Test default confidence level is LOW."""
        result = skill.execute(
            organism=am1_organism,
            categories=["xoxf_methanol_dehydrogenase"]
            # No min_confidence specified
        )

        assert result["success"]
        # Should include all confidence levels
        summary = result["data"]["summary"]
        total_genes = summary["total_genes"]
        assert total_genes >= 1
