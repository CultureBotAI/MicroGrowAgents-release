"""Tests for GenomeDataLoader and the load_genomes CLI (#437 F9, part of #20).

genome_annotations (680,406 rows in production — the tables the lanthanide-genes
and transporter analyses query) was loaded by code no documented command
invoked: ``scripts/load_genomes.py`` existed but hardcoded its paths, appeared
in no justfile recipe and no GETTING_STARTED step, so a fresh clone's
``just build-db`` produced KG + media tables and silently no genome tables —
the fourth instance of the #434 undocumented-loader class.

The NCBI lookup is cache-only in these tests (a prepopulated cache file, no
network): CI must not depend on eutils, and the loader's documented behaviour
on lookup failure is graceful degradation, which one test pins.
"""

import json
import subprocess
import sys
from pathlib import Path

import duckdb
import pytest

from microgrowagents.database.genome_loader import GenomeDataLoader
from microgrowagents.database.schema import create_schema
from microgrowagents.services.ncbi_lookup import NCBILookupService

REPO_ROOT = Path(__file__).resolve().parents[2]

#: Two real annotation lines (trimmed from SAMN00114986.bakta.gff3) under a
#: Bakta header — enough for the parser to yield metadata + CDS features.
_GFF3 = """\
##gff-version 3
# Annotated with Bakta
# Software: v1.9.4
# Database: v5.1, full
##sequence-region SAMNTEST0001.contig00001 1 132893
SAMNTEST0001.contig00001\tBakta\tregion\t1\t132893\t.\t+\t.\tID=SAMNTEST0001.contig00001;Name=SAMNTEST0001.contig00001
SAMNTEST0001.contig00001\tPyrodigal\tCDS\t55\t2037\t.\t-\t0\tID=TEST_00005;Name=PAS domain;locus_tag=TEST_00005;product=PAS domain;gene=pAS
SAMNTEST0001.contig00001\tPyrodigal\tCDS\t2397\t3188\t.\t+\t0\tID=TEST_00015;Name=Putative hemolysin;locus_tag=TEST_00015;product=Putative hemolysin;Dbxref=KEGG:K22310
"""


@pytest.fixture
def gff3_dir(tmp_path: Path) -> Path:
    d = tmp_path / "gff3"
    d.mkdir()
    (d / "SAMNTEST0001.bakta.gff3").write_text(_GFF3)
    return d


@pytest.fixture
def cache_file(tmp_path: Path) -> Path:
    f = tmp_path / "biosample_cache.json"
    f.write_text(json.dumps({
        "SAMNTEST0001": {
            "organism_name": "Methylobacterium testii",
            "taxid": "999999",
            "strain": "T1",
            "error": None,
        }
    }))
    return f


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    db = tmp_path / "test.duckdb"
    conn = duckdb.connect(str(db))
    create_schema(conn)
    conn.close()
    return db


def _loader(db_path: Path, cache_file: Path) -> GenomeDataLoader:
    loader = GenomeDataLoader(db_path=db_path)
    # Cache-only NCBI service: every id the fixtures use is prepopulated,
    # so lookup_biosample never leaves the cache and never touches eutils.
    loader.ncbi = NCBILookupService(cache_file=cache_file)
    return loader


def test_load_single_genome_populates_both_tables(db_path, gff3_dir, cache_file):
    loader = _loader(db_path, cache_file)
    genome_id = loader.load_single_genome(gff3_dir / "SAMNTEST0001.bakta.gff3")
    assert genome_id == "SAMNTEST0001"
    meta = loader.conn.execute(
        "SELECT organism_id, organism_name, annotation_tool FROM genome_metadata"
    ).fetchall()
    assert meta == [("NCBITaxon:999999", "Methylobacterium testii", "Bakta")]
    n = loader.conn.execute("SELECT COUNT(*) FROM genome_annotations").fetchone()[0]
    assert n >= 2, "both CDS features must land"
    loader.close()


def test_load_all_genomes_reports_stats(db_path, gff3_dir, cache_file):
    loader = _loader(db_path, cache_file)
    stats = loader.load_all_genomes(gff3_dir=gff3_dir)
    assert stats["genomes_processed"] == 1
    assert stats["genomes_successful"] == 1
    assert stats["genomes_failed"] == 0
    assert stats["total_features"] >= 2
    loader.close()


def test_bulk_load_rejects_filename_identity_collisions_before_mutation(db_path, gff3_dir, cache_file):
    (gff3_dir / "SAMNTEST0001.different.gff3").write_text(_GFF3)
    loader = _loader(db_path, cache_file)
    try:
        with pytest.raises(ValueError, match="collision"):
            loader.load_all_genomes(gff3_dir)
        assert loader.conn.execute("SELECT COUNT(*) FROM genome_annotations").fetchone()[0] == 0
        assert loader.conn.execute("SELECT COUNT(*) FROM genome_metadata").fetchone()[0] == 0
    finally:
        loader.close()


def test_unknown_biosample_degrades_gracefully(db_path, gff3_dir, tmp_path):
    """A cache miss must not sink the load: the id is cached as not-found by a
    stubbed lookup and the features still land, organism fields NULL — the
    documented offline/fresh-clone behaviour."""
    loader = GenomeDataLoader(db_path=db_path)
    empty_cache = tmp_path / "empty_cache.json"
    empty_cache.write_text("{}")
    loader.ncbi = NCBILookupService(cache_file=empty_cache)
    # No network in tests: stand in for the eutils round-trip with its
    # documented not-found result shape.
    loader.ncbi.lookup_biosample = lambda samn_id: {  # type: ignore[method-assign]
        "organism_name": None, "taxid": None, "strain": None,
        "error": "BioSample ID not found in NCBI",
    }
    loader.load_single_genome(gff3_dir / "SAMNTEST0001.bakta.gff3")
    row = loader.conn.execute(
        "SELECT organism_id, organism_name FROM genome_metadata"
    ).fetchone()
    assert row == (None, None)
    n = loader.conn.execute("SELECT COUNT(*) FROM genome_annotations").fetchone()[0]
    assert n >= 2
    loader.close()


def test_reload_is_idempotent(db_path, gff3_dir, cache_file):
    """Re-loading a genome must replace, not append (#445).

    _batch_insert_features used INSERT OR IGNORE, but the only key is the
    auto-sequence id, so OR IGNORE never ignored anything: every re-run
    appended wholesale. This is not hypothetical — production carried a
    historical double-load of all 57 CMM genomes (667,502 rows = 2 x the
    333,751 a single parse yields) before today's stray runs tripled parts
    of it. Same file loaded twice must yield the single-parse row count.
    """
    loader = _loader(db_path, cache_file)
    loader.load_single_genome(gff3_dir / "SAMNTEST0001.bakta.gff3")
    first = loader.conn.execute("SELECT COUNT(*) FROM genome_annotations").fetchone()[0]
    loader.load_single_genome(gff3_dir / "SAMNTEST0001.bakta.gff3")
    second = loader.conn.execute("SELECT COUNT(*) FROM genome_annotations").fetchone()[0]
    assert second == first, f"re-load appended: {first} -> {second}"
    meta = loader.conn.execute("SELECT COUNT(*) FROM genome_metadata").fetchone()[0]
    assert meta == 1
    loader.close()


def test_failed_reload_keeps_existing_rows(db_path, gff3_dir, cache_file):
    """The replace must be atomic: a re-load that dies mid-insert may not
    take the previously loaded rows down with it (PR #450 review)."""
    loader = _loader(db_path, cache_file)
    loader.load_single_genome(gff3_dir / "SAMNTEST0001.bakta.gff3")
    before = loader.conn.execute("SELECT COUNT(*) FROM genome_annotations").fetchone()[0]

    def boom(genome_id, features, batch_size=50000):
        raise RuntimeError("simulated mid-insert failure")

    loader._batch_insert_features = boom  # type: ignore[method-assign]
    with pytest.raises(RuntimeError):
        loader.load_single_genome(gff3_dir / "SAMNTEST0001.bakta.gff3")
    after = loader.conn.execute("SELECT COUNT(*) FROM genome_annotations").fetchone()[0]
    assert after == before, "a failed re-load deleted rows without replacing them"
    loader.close()


def test_cli_accepts_explicit_paths(db_path, gff3_dir, cache_file):
    """The CLI hardcoded db/gff3 paths — unusable against any other DB and
    untestable. It must accept --db-path/--gff3-dir/--cache-file and exit 0."""
    result = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "load_genomes.py"),
         "--db-path", str(db_path), "--gff3-dir", str(gff3_dir),
         "--cache-file", str(cache_file)],
        capture_output=True, text=True, timeout=120,
    )
    assert result.returncode == 0, result.stderr
    conn = duckdb.connect(str(db_path), read_only=True)
    assert conn.execute("SELECT COUNT(*) FROM genome_annotations").fetchone()[0] >= 2
    conn.close()


def test_cli_missing_gff3_dir_fails_loudly(db_path, tmp_path, cache_file):
    result = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "load_genomes.py"),
         "--db-path", str(db_path), "--gff3-dir", str(tmp_path / "nope"),
         "--cache-file", str(cache_file)],
        capture_output=True, text=True, timeout=60,
    )
    assert result.returncode != 0
