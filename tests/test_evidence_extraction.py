"""Unit tests for evidence extraction components."""

import pytest
from pathlib import Path

from microgrowagents.services.doi_mapping_service import DOIMappingService
from microgrowagents.services.taxonomy_validator import TaxonomyValidator
from microgrowagents.extractors.organism_extractor import OrganismExtractor
from microgrowagents.extractors.evidence_snippet_extractor import EvidenceSnippetExtractor


@pytest.fixture(scope="module")
def taxonomy_files():
    """#985: any complete source can validate names; empty fallback remains #1027."""
    root = Path(__file__).resolve().parents[1] / "data" / "taxonomy"
    sources = TaxonomyValidator.SOURCE_FILES.values()
    if any(all((root / name).is_file() for name in names) for names in sources):
        return
    missing = [str(root / name) for names in sources for name in names
               if not (root / name).is_file()]
    pytest.skip("requires a complete taxonomy source; missing files: " + ", ".join(missing)
                + "; silent-empty fallback tracked in #1027")


@pytest.fixture(scope="module")
def organism_extractor():
    """Share one taxonomy load across the organism extraction tests (#1032)."""
    return OrganismExtractor()


@pytest.fixture(scope="module")
def paper_corpus():
    """Gate on raw Markdown presence so parser regressions remain failures."""
    root = Path(__file__).resolve().parents[1]
    if not (any((root / "data/pdfs").glob("*.md"))
            or any((root / "data/abstracts").glob("*.md"))):
        pytest.skip("requires paper markdown files in data/pdfs or data/abstracts")


class TestDOIMappingService:
    """Tests for DOI mapping service."""

    def test_normalize_doi(self):
        """Test DOI normalization."""
        mapper = DOIMappingService(
            pdf_dir=Path("data/pdfs"),
            abstract_dir=Path("data/abstracts")
        )

        # Test with full URL
        assert mapper.normalize_doi("https://doi.org/10.1021/bi00866a011") == "10.1021/bi00866a011"

        # Test with http
        assert mapper.normalize_doi("http://doi.org/10.1021/bi00866a011") == "10.1021/bi00866a011"

        # Test already normalized
        assert mapper.normalize_doi("10.1021/bi00866a011") == "10.1021/bi00866a011"

    def test_doi_to_filename(self):
        """Test DOI to filename conversion."""
        mapper = DOIMappingService(
            pdf_dir=Path("data/pdfs"),
            abstract_dir=Path("data/abstracts")
        )

        result = mapper.doi_to_filename("10.1021/bi00866a011")
        assert result == "10.1021_bi00866a011.md"

    def test_get_statistics(self):
        """Test statistics calculation."""
        mapper = DOIMappingService(
            pdf_dir=Path("data/pdfs"),
            abstract_dir=Path("data/abstracts")
        )

        stats = mapper.get_statistics()

        assert "total" in stats
        assert "pdf" in stats
        assert "abstract" in stats
        assert isinstance(stats["total"], int)
        assert stats["total"] >= 0


@pytest.mark.usefixtures("taxonomy_files")
class TestOrganismExtractor:
    """Tests for organism extractor."""

    def test_extract_scientific_name(self, organism_extractor):
        """Test extraction of full scientific name."""
        extractor = organism_extractor

        text = "Growth of Escherichia coli at 37°C was measured."
        result = extractor.extract_with_regex(text)

        assert len(result.organisms) > 0
        assert "Escherichia coli" in result.organisms
        assert result.confidence > 0.8

    def test_extract_abbreviated_name(self, organism_extractor):
        """Test extraction of abbreviated organism name."""
        extractor = organism_extractor

        text = "E. coli and B. subtilis were tested."
        result = extractor.extract_with_regex(text)

        assert len(result.organisms) >= 2
        # Should find at least the abbreviated forms
        assert result.confidence > 0.0

    def test_extract_with_strain(self, organism_extractor):
        """Test extraction of organism with strain."""
        extractor = organism_extractor

        text = "E. coli K-12 was used as the model organism."
        result = extractor.extract_with_regex(text)

        assert len(result.organisms) > 0
        assert result.confidence > 0.8

    def test_is_valid_organism(self, organism_extractor):
        """Test organism validation."""
        extractor = organism_extractor

        # Valid organisms
        assert extractor._is_valid_organism("Escherichia coli")
        assert extractor._is_valid_organism("E. coli")
        assert extractor._is_valid_organism("Bacillus subtilis")

        # Invalid (false positives)
        assert not extractor._is_valid_organism("The first")
        assert not extractor._is_valid_organism("In this")
        assert not extractor._is_valid_organism("AB")  # Too short

    def test_extract_from_title(self, organism_extractor):
        """Test title extraction with lower confidence."""
        extractor = organism_extractor

        title = "# Phosphate transport in E. coli"
        result = extractor.extract_from_title(title)

        if result.organisms:
            assert result.confidence == 0.7  # Lower confidence for title-only

    def test_infer_organism_single_mention(self, organism_extractor):
        """Test organism inference from context."""
        extractor = organism_extractor

        text = """
        # Study of E. coli Growth

        Abstract: We studied E. coli under various conditions.

        Methods: E. coli was grown at 37°C...
        """

        result = extractor.infer_organism_from_context(text)

        # Should find E. coli since it's mentioned throughout
        assert len(result.organisms) > 0
        assert result.confidence > 0.7


class TestEvidenceSnippetExtractor:
    """Tests for evidence snippet extractor."""

    def test_extract_with_value_and_organism(self):
        """Test snippet extraction with both value and organism."""
        extractor = EvidenceSnippetExtractor()

        text = "Growth of E. coli at 0.1 mM phosphate was observed in minimal medium."
        result = extractor.extract(
            text=text,
            property_value="0.1 mM",
            organism="E. coli"
        )

        assert result.contains_value
        assert result.contains_organism
        assert "0.1 mM" in result.snippet
        assert "E. coli" in result.snippet
        assert len(result.snippet) <= 200

    def test_extract_with_value_only(self):
        """Test snippet extraction with value but no organism."""
        extractor = EvidenceSnippetExtractor()

        text = "The solubility at 25°C was determined to be 100 mM in aqueous solution."
        result = extractor.extract(
            text=text,
            property_value="100 mM"
        )

        assert result.contains_value
        assert "100 mM" in result.snippet
        assert len(result.snippet) <= 200

    def test_truncate_long_snippet(self):
        """Test truncation of long snippets."""
        extractor = EvidenceSnippetExtractor()

        long_text = "This is a very long sentence about the growth of E. coli at various concentrations. " * 20
        long_text += " The concentration of 0.1 mM was found to be optimal. " + "More text. " * 50

        result = extractor._truncate_snippet(long_text, "0.1 mM", "E. coli")

        assert len(result) <= 200
        assert "0.1 mM" in result  # Value preserved
        assert "..." in result  # Ellipsis added

    def test_get_abbreviation(self):
        """Test organism name abbreviation."""
        extractor = EvidenceSnippetExtractor()

        assert extractor._get_abbreviation("Escherichia coli") == "E. coli"
        assert extractor._get_abbreviation("Bacillus subtilis") == "B. subtilis"
        assert extractor._get_abbreviation("E. coli") == "E. coli"

    def test_find_sentences_with_value(self):
        """Test finding sentences containing value."""
        extractor = EvidenceSnippetExtractor()

        text = "First sentence. Second sentence has 0.1 mM phosphate. Third sentence."
        sentences = extractor._find_sentences_with_value(text, "0.1 mM")

        assert len(sentences) > 0
        assert any("0.1 mM" in s for s in sentences)

    def test_get_property_keywords(self):
        """Test property keyword mapping."""
        extractor = EvidenceSnippetExtractor()

        toxicity_keywords = extractor._get_property_keywords("Toxicity")
        assert "toxic" in toxicity_keywords
        assert "toxicity" in toxicity_keywords

        solubility_keywords = extractor._get_property_keywords("Solubility")
        assert "soluble" in solubility_keywords


@pytest.mark.usefixtures("paper_corpus")
class TestIntegration:
    """Integration tests for complete workflow."""

    def test_doi_mapper_with_real_files(self):
        """Test DOI mapping with actual markdown files."""
        mapper = DOIMappingService(
            pdf_dir=Path("data/pdfs"),
            abstract_dir=Path("data/abstracts")
        )

        stats = mapper.get_statistics()

        # Should have some files
        assert stats["total"] > 0
        print(f"\nFound {stats['total']} markdown files:")
        print(f"  PDFs: {stats['pdf']}")
        print(f"  Abstracts: {stats['abstract']}")


class TestFixtureIntegration:
    """Deterministic DOI, Markdown, and taxonomy integration with local fixtures (#1028)."""

    def test_extract_organisms_from_fixture_markdown(self, tmp_path, monkeypatch):
        from microgrowagents.extractors import organism_extractor as extraction

        taxonomy = tmp_path / "taxonomy"
        taxonomy.mkdir()
        (taxonomy / "ncbitaxon_nodes.tsv").write_text(
            "id\tcategory\tname\n"
            "NCBITaxon:1\tbiolink:OrganismTaxon\tEscherichia coli\n"
            "NCBITaxon:2\tbiolink:OrganismTaxon\tBacillus subtilis\n"
        )
        validator = TaxonomyValidator(data_dir=taxonomy)
        assert validator.valid_species == {"Escherichia coli", "Bacillus subtilis"}
        monkeypatch.setattr(extraction, "TaxonomyValidator", lambda: validator)
        pdfs = tmp_path / "pdfs"
        pdfs.mkdir()
        document = pdfs / "10.5555_fixture.md"
        document.write_text(
            "# Synthetic extraction fixture\n\n"
            "Escherichia coli and Bacillus subtilis were named in this local fixture.\n"
        )
        original = document.read_bytes()
        mapper = DOIMappingService(pdf_dir=pdfs, abstract_dir=tmp_path / "abstracts")
        assert mapper.get_available_dois() == {"10.5555/fixture": (document, "pdf")}
        markdown, source = mapper.resolve_markdown("https://doi.org/10.5555/fixture")
        assert (markdown, source) == (document, "pdf")
        extractor = OrganismExtractor()
        assert extractor.taxonomy_validator is validator
        result = extractor.extract_with_regex(document.read_text())
        assert result.organisms == ["Bacillus subtilis", "Escherichia coli"]
        assert result.confidence == 0.9
        assert result.method == "regex"
        assert document.read_bytes() == original


# Run tests with pytest
if __name__ == "__main__":
    pytest.main([__file__, "-v"])
