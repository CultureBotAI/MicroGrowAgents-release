"""Test FASTA extraction utilities."""

import pytest
from pathlib import Path
from unittest.mock import Mock, patch

from microgrowagents.utils.fasta_extraction import FastaExtractor, extract_genome_fasta


pytestmark = pytest.mark.usefixtures("isolated_working_directory")

# ==================================================================
# INITIALIZATION TESTS
# ==================================================================


def test_fasta_extractor_init_default():
    """Test FastaExtractor initialization with default paths."""
    extractor = FastaExtractor()
    assert extractor.db_path == Path("data/processed/microgrow.duckdb")
    assert extractor.cache_dir == Path("data/cache/gem_reconstructions/fasta")


def test_fasta_extractor_init_custom_paths(tmp_path):
    """Test FastaExtractor initialization with custom paths."""
    db_path = tmp_path / "test.duckdb"
    cache_dir = tmp_path / "cache"
    extractor = FastaExtractor(db_path, cache_dir)
    assert extractor.db_path == db_path
    assert extractor.cache_dir == cache_dir


def test_fasta_extractor_creates_cache_dir(tmp_path):
    """Test that cache directory is created on initialization."""
    cache_dir = tmp_path / "fasta_cache"
    assert not cache_dir.exists()
    FastaExtractor(cache_dir=cache_dir)
    assert cache_dir.exists()


# ==================================================================
# DATABASE QUERY TESTS (Mocked)
# ==================================================================


def test_get_genome_metadata_found():
    """Test getting genome metadata when genome exists."""
    extractor = FastaExtractor()

    mock_data = ("SAMN31331780", "Methylobacterium extorquens AM1", 5500000, 5200, 4800)
    mock_conn = Mock()
    mock_conn.execute.return_value.fetchone.return_value = mock_data
    mock_conn.__enter__ = Mock(return_value=mock_conn)
    mock_conn.__exit__ = Mock(return_value=False)

    with patch("duckdb.connect", return_value=mock_conn):
        metadata = extractor.get_genome_metadata("SAMN31331780")
        assert metadata is not None
        assert metadata["genome_id"] == "SAMN31331780"
        assert metadata["organism_name"] == "Methylobacterium extorquens AM1"
        assert metadata["assembly_size"] == 5500000
        assert metadata["gene_count"] == 5200
        assert metadata["cds_count"] == 4800


def test_get_genome_metadata_not_found():
    """Test getting genome metadata when genome doesn't exist."""
    extractor = FastaExtractor()

    mock_conn = Mock()
    mock_conn.execute.return_value.fetchone.return_value = None
    mock_conn.__enter__ = Mock(return_value=mock_conn)
    mock_conn.__exit__ = Mock(return_value=False)

    with patch("duckdb.connect", return_value=mock_conn):
        metadata = extractor.get_genome_metadata("NONEXISTENT")
        assert metadata is None


def test_get_gene_sequences():
    """Test getting CDS sequences for a genome."""
    extractor = FastaExtractor()

    mock_data = [
        ("gene001", "groEL", "chaperonin GroEL", "WP_001234567.1"),
        ("gene002", None, "hypothetical protein", "WP_002345678.1"),
        ("gene003", "dnaK", None, "WP_003456789.1"),
    ]
    mock_conn = Mock()
    mock_conn.execute.return_value.fetchall.return_value = mock_data
    mock_conn.__enter__ = Mock(return_value=mock_conn)
    mock_conn.__exit__ = Mock(return_value=False)

    with patch("duckdb.connect", return_value=mock_conn):
        genes = extractor.get_gene_sequences("SAMN31331780")
        assert len(genes) == 3
        assert genes[0][0] == "gene001"
        assert genes[0][1] == "groEL"
        # Second gene has no symbol, should use product
        assert genes[1][1] == "hypothetical protein"
        # Third gene has no product, should use symbol
        assert genes[2][1] == "dnaK"


# ==================================================================
# FASTA EXTRACTION TESTS
# ==================================================================


def test_extract_genome_fasta_uses_cached(tmp_path, capsys):
    """Test that cached FASTA file is reused."""
    cache_dir = tmp_path / "cache"
    cache_dir.mkdir()
    cached_file = cache_dir / "SAMN31331780.fna"
    cached_file.write_text(">gene1\nATCG\n")

    extractor = FastaExtractor(cache_dir=cache_dir)

    # Mock metadata to avoid database call
    mock_metadata = {
        "genome_id": "SAMN31331780",
        "organism_name": "Test organism",
        "assembly_size": 1000,
        "gene_count": 10,
        "cds_count": 8
    }

    with patch.object(extractor, "get_genome_metadata", return_value=mock_metadata):
        result = extractor.extract_genome_fasta("SAMN31331780")
        assert result == cached_file
        captured = capsys.readouterr()
        assert "Using cached FASTA" in captured.out


def test_extract_genome_fasta_force_reextract(tmp_path, monkeypatch):
    """Test force re-extraction even with cached file."""
    # extract_genome_fasta probes ``data/genomes/<id>/`` (relative to CWD) for a
    # real Bakta FASTA and returns early if found. chdir to an empty tmp so that
    # probe deterministically misses and the placeholder fallback is exercised,
    # independent of whether real genome data is present locally.
    monkeypatch.chdir(tmp_path)
    cache_dir = tmp_path / "cache"
    cache_dir.mkdir()
    cached_file = cache_dir / "SAMN31331780.fna"
    cached_file.write_text(">old_gene\nATCG\n")

    extractor = FastaExtractor(cache_dir=cache_dir)

    mock_metadata = {
        "genome_id": "SAMN31331780",
        "organism_name": "Test organism",
        "assembly_size": 1000,
        "gene_count": 10,
        "cds_count": 8
    }
    mock_genes = [("gene1", "protein1"), ("gene2", "protein2")]

    with patch.object(extractor, "get_genome_metadata", return_value=mock_metadata):
        with patch.object(extractor, "get_gene_sequences", return_value=mock_genes):
            result = extractor.extract_genome_fasta("SAMN31331780", force=True)
            assert result == cached_file
            # File should be overwritten
            content = cached_file.read_text()
            assert "# Genome: SAMN31331780" in content


def test_extract_genome_fasta_not_found():
    """Test extraction when genome is not in database."""
    extractor = FastaExtractor()

    with patch.object(extractor, "get_genome_metadata", return_value=None):
        with pytest.raises(FileNotFoundError) as exc_info:
            extractor.extract_genome_fasta("NONEXISTENT")
        assert "Genome NONEXISTENT not found" in str(exc_info.value)


def test_extract_genome_fasta_creates_placeholder(tmp_path, capsys, monkeypatch):
    """Test that placeholder file is created when real FASTA unavailable."""
    # See test_extract_genome_fasta_force_reextract: chdir so the real-FASTA
    # probe at ``data/genomes/<id>/`` misses and the placeholder path runs.
    monkeypatch.chdir(tmp_path)
    cache_dir = tmp_path / "cache"
    cache_dir.mkdir()

    extractor = FastaExtractor(cache_dir=cache_dir)

    mock_metadata = {
        "genome_id": "SAMN31331780",
        "organism_name": "Test organism",
        "assembly_size": 1000,
        "gene_count": 10,
        "cds_count": 8
    }
    mock_genes = [("gene1", "protein1"), ("gene2", "protein2")]

    with patch.object(extractor, "get_genome_metadata", return_value=mock_metadata):
        with patch.object(extractor, "get_gene_sequences", return_value=mock_genes):
            result = extractor.extract_genome_fasta("SAMN31331780")
            assert result.exists()
            content = result.read_text()
            assert "# Genome: SAMN31331780" in content
            assert "placeholder" in content.lower()

            captured = capsys.readouterr()
            assert "placeholder" in captured.out.lower()


# ==================================================================
# GFF LOCATION TESTS
# ==================================================================


def test_get_genome_gff_not_found():
    """Test getting GFF when directory doesn't exist."""
    extractor = FastaExtractor()
    gff_path = extractor.get_genome_gff("NONEXISTENT_GENOME")
    assert gff_path is None


def test_get_genome_gff_found(tmp_path):
    """Test getting GFF when file exists."""
    # Skip complex Path mocking for Phase 1
    # This will be tested in integration tests
    pytest.skip("Skipping complex Path mocking test for Phase 1")


# ==================================================================
# LIST GENOMES TESTS
# ==================================================================


def test_list_available_genomes_empty():
    """Test listing genomes when database is empty."""
    extractor = FastaExtractor()

    mock_conn = Mock()
    mock_conn.execute.return_value.fetchall.return_value = []
    mock_conn.__enter__ = Mock(return_value=mock_conn)
    mock_conn.__exit__ = Mock(return_value=False)

    with patch("duckdb.connect", return_value=mock_conn):
        genomes = extractor.list_available_genomes()
        assert genomes == []


def test_list_available_genomes_with_data():
    """Test listing genomes with mock data."""
    extractor = FastaExtractor()

    mock_data = [
        ("SAMN31331780", "Methylobacterium extorquens AM1", 5500000, 5200, 4800),
        ("SAMN00114986", "Escherichia coli K-12", 4600000, 4300, 4000),
    ]
    mock_conn = Mock()
    mock_conn.execute.return_value.fetchall.return_value = mock_data
    mock_conn.__enter__ = Mock(return_value=mock_conn)
    mock_conn.__exit__ = Mock(return_value=False)

    with patch("duckdb.connect", return_value=mock_conn):
        genomes = extractor.list_available_genomes()
        assert len(genomes) == 2
        assert genomes[0]["genome_id"] == "SAMN31331780"
        assert genomes[1]["genome_id"] == "SAMN00114986"


# ==================================================================
# CONVENIENCE FUNCTION TEST
# ==================================================================


def test_extract_genome_fasta_convenience_function():
    """Test convenience function."""
    mock_metadata = {
        "genome_id": "SAMN31331780",
        "organism_name": "Test",
        "assembly_size": 1000,
        "gene_count": 10,
        "cds_count": 8
    }
    mock_genes = [("gene1", "protein1")]

    with patch.object(FastaExtractor, "get_genome_metadata", return_value=mock_metadata):
        with patch.object(FastaExtractor, "get_gene_sequences", return_value=mock_genes):
            result = extract_genome_fasta("SAMN31331780")
            assert isinstance(result, Path)
