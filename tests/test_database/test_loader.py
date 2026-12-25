"""Test data loader."""

import pytest
import pandas as pd

from microgrowagents.database.loader import DataLoader
from microgrowagents.database.schema import create_schema


@pytest.fixture
def test_data_dir(tmp_path):
    """Create test data directory with sample files."""
    data_dir = tmp_path / "data"
    data_dir.mkdir()

    # Create sample compound mappings TSV
    compound_data = pd.DataFrame(
        {
            "original": ["glucose", "NaCl", "KCl"],
            "mapped": ["CHEBI:17234", "CHEBI:26710", "CHEBI:32588"],
            "chebi_id": ["CHEBI:17234", "CHEBI:26710", "CHEBI:32588"],
            "base_molecular_weight": [180.16, 58.44, 74.55],
            "hydration_state": ["anhydrous", "anhydrous", "anhydrous"],
            "base_chebi_id": ["CHEBI:17234", "CHEBI:26710", "CHEBI:32588"],
            "hydrated_molecular_weight": [180.16, 58.44, 74.55],
        }
    )
    compound_data.to_csv(data_dir / "compound_mappings_strict_final.tsv", sep="\t", index=False)

    # Create sample MP medium CSV
    mp_data = pd.DataFrame(
        {
            "Ingredient": ["glucose", "NaCl"],
            "ChEBI_ID": ["CHEBI:17234", "CHEBI:26710"],
            "Concentration": [10.0, 5.0],
            "Unit": ["g/L", "g/L"],
        }
    )
    mp_data.to_csv(data_dir / "mp_medium_ingredient_properties.csv", index=False)

    return data_dir


@pytest.fixture
def test_db_path(tmp_path):
    """Create test database path."""
    return tmp_path / "test.duckdb"


def test_data_loader_init(test_db_path):
    """Test DataLoader initialization."""
    loader = DataLoader(test_db_path)
    assert test_db_path.exists()
    loader.close()


def test_load_compound_mappings(test_data_dir, test_db_path):
    """Test loading compound mappings."""
    loader = DataLoader(test_db_path)
    # _load_compound_mappings is a private helper that load_all() calls *after*
    # create_schema(); establish that precondition when calling it directly.
    create_schema(loader.conn)
    loader._load_compound_mappings(test_data_dir)

    # Check that ingredients were loaded
    result = loader.conn.execute("SELECT COUNT(*) FROM ingredients").fetchone()
    assert result[0] == 3, "Should load 3 ingredients"

    # Check specific ingredient
    glucose = loader.conn.execute("SELECT * FROM ingredients WHERE name = 'glucose'").fetchone()
    assert glucose is not None, "Glucose should be loaded"

    loader.close()


def test_load_all(test_data_dir, test_db_path):
    """Test loading all data sources."""
    loader = DataLoader(test_db_path)

    # This will only load the files that exist (compound mappings and MP
    # medium) — a deliberate partial load, so KG inputs are declared optional.
    loader.load_all(test_data_dir, require_kg=False)

    # Check that tables have data
    ing_count = loader.conn.execute("SELECT COUNT(*) FROM ingredients").fetchone()[0]
    assert ing_count > 0, "Ingredients table should have data"

    loader.close()


def test_missing_kg_inputs_raise_by_default(test_data_dir, test_db_path):
    """#437/F4: a fresh clone that skipped `just download` must fail LOUDLY,
    not exit 0 with empty kg tables — the defect the fixed build chain exists
    to prevent. Partial loads opt out explicitly (require_kg=False above)."""
    import pytest
    from microgrowagents.database.loader import DataLoader

    loader = DataLoader(test_db_path)
    with pytest.raises(FileNotFoundError, match="KG inputs missing"):
        loader.load_all(test_data_dir)
    loader.close()


def _kg_tsvs(dirpath):
    """Minimal but real-shaped KG-Microbe TSV pair (required columns only)."""
    nodes = pd.DataFrame({
        "id": ["CHEBI:17234", "NCBITaxon:1"],
        "category": ["biolink:ChemicalSubstance", "biolink:OrganismTaxon"],
        "name": ["glucose", "root"],
    })
    edges = pd.DataFrame({
        "subject": ["NCBITaxon:1"],
        "predicate": ["biolink:subclass_of"],
        "object": ["NCBITaxon:1"],
    })
    dirpath.mkdir(parents=True, exist_ok=True)
    nodes.to_csv(dirpath / "merged-kg_nodes.tsv", sep="\t", index=False)
    edges.to_csv(dirpath / "merged-kg_edges.tsv", sep="\t", index=False)


@pytest.mark.parametrize("force", [False, True])
def test_fresh_build_preserves_existing_database(tmp_path, force):
    """#973: a downloaded database must be rejected before any schema changes."""
    import duckdb
    from microgrowagents.database.loader import load_data

    database = tmp_path / "prebuilt.duckdb"
    with duckdb.connect(str(database)) as conn:
        conn.execute("CREATE TABLE retained AS SELECT 42 AS value")
    original = database.read_bytes()

    with pytest.raises(FileExistsError, match="already exists") as caught:
        load_data(db_path=str(database), force=force, require_new=True)

    message = str(caught.value)
    assert f"{len(original)} bytes" in message
    assert "1 table" in message
    assert "partial build" in message and "test stub" in message
    assert "just verify-db" in message and ".wal" in message
    assert "use it directly" not in message
    assert database.read_bytes() == original


def test_fresh_build_rejects_dangling_database_symlink(tmp_path):
    """#973: an absent symlink target is not permission to write elsewhere."""
    from microgrowagents.database.loader import load_data

    target = tmp_path / "retained-location.duckdb"
    database = tmp_path / "linked.duckdb"
    database.symlink_to(target)

    with pytest.raises(FileExistsError, match="already exists"):
        load_data(db_path=str(database), require_new=True)

    assert database.is_symlink()
    assert not target.exists()



def test_fresh_build_preserves_stray_wal(tmp_path):
    """#1030 F3: a leftover WAL is retained even when its database was moved."""
    from microgrowagents.database.loader import load_data

    database = tmp_path / "microgrow.duckdb"
    wal = tmp_path / "microgrow.duckdb.wal"
    original = b"retained uncheckpointed transactions"
    wal.write_bytes(original)

    with pytest.raises(FileExistsError, match="microgrow.duckdb.wal"):
        load_data(db_path=str(database), require_new=True)

    assert not database.exists()
    assert wal.read_bytes() == original


def test_fresh_build_preserves_dangling_wal_symlink(tmp_path):
    """#1030 F3: a missing WAL target does not permit following its link."""
    from microgrowagents.database.loader import load_data

    database = tmp_path / "microgrow.duckdb"
    wal = tmp_path / "microgrow.duckdb.wal"
    target = tmp_path / "retained.wal"
    wal.symlink_to(target)

    with pytest.raises(FileExistsError, match="microgrow.duckdb.wal"):
        load_data(db_path=str(database), require_new=True)

    assert wal.is_symlink()
    assert not database.exists() and not target.exists()


def test_fresh_build_preserves_crashed_writers_committed_wal(tmp_path):
    """#1030 F3: refusing a rebuild keeps the backup's committed WAL rows."""
    import os
    import subprocess
    import sys
    import duckdb
    from microgrowagents.database.loader import load_data

    database = tmp_path / "microgrow.duckdb"
    subprocess.run(
        [sys.executable, "-c", "\n".join([
            "import duckdb, os, sys",
            "conn = duckdb.connect(sys.argv[1])",
            "conn.execute('CREATE TABLE retained AS SELECT 1 AS value')",
            "conn.execute('CHECKPOINT')",
            "conn.execute('INSERT INTO retained VALUES (2)')",
            "os._exit(0)",
        ]), str(database)],
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
        check=True,
    )
    wal = tmp_path / "microgrow.duckdb.wal"
    original_wal = wal.read_bytes()
    backup = tmp_path / "backup.duckdb"
    database.rename(backup)
    original_backup = backup.read_bytes()

    with pytest.raises(FileExistsError, match="microgrow.duckdb.wal"):
        load_data(db_path=str(database), require_new=True)

    assert not database.exists()
    assert wal.read_bytes() == original_wal
    assert backup.read_bytes() == original_backup
    wal.rename(tmp_path / "backup.duckdb.wal")
    with duckdb.connect(str(backup), read_only=True) as conn:
        assert conn.execute("SELECT value FROM retained ORDER BY value").fetchall() == [(1,), (2,)]


def test_fresh_build_describes_empty_stub_without_modifying_it(tmp_path):
    """#1030 F4: refusal identifies an empty database without recommending its use."""
    import duckdb
    from microgrowagents.database.loader import load_data

    database = tmp_path / "microgrow.duckdb"
    duckdb.connect(str(database)).close()
    original = database.read_bytes()

    with pytest.raises(FileExistsError) as caught:
        load_data(db_path=str(database), require_new=True)

    assert f"{len(original)} bytes" in str(caught.value)
    assert "0 tables" in str(caught.value)
    assert "test stub" in str(caught.value)
    assert database.read_bytes() == original


def test_fresh_build_refuses_unreadable_database_with_size_only(tmp_path):
    """#1030 F4: failed read-only inspection never masks the preservation guard."""
    from microgrowagents.database.loader import load_data

    database = tmp_path / "microgrow.duckdb"
    original = b"not a DuckDB database"
    database.write_bytes(original)

    with pytest.raises(FileExistsError) as caught:
        load_data(db_path=str(database), require_new=True)

    assert f"{len(original)} bytes" in str(caught.value)
    assert "tables" not in str(caught.value)
    assert database.read_bytes() == original

def test_fresh_build_loads_a_new_database(test_data_dir, test_db_path):
    """#973: the safety guard still permits a real build from minimal raw inputs."""
    import duckdb
    from microgrowagents.database.loader import load_data

    _kg_tsvs(test_data_dir / "kg_microbe_core")
    load_data(data_dir=str(test_data_dir), db_path=str(test_db_path), require_new=True)

    with duckdb.connect(str(test_db_path), read_only=True) as conn:
        assert conn.execute("SELECT COUNT(*) FROM ingredients").fetchone()[0] == 3
        assert conn.execute("SELECT COUNT(*) FROM organisms").fetchone()[0] == 1


def test_build_db_recipe_preserves_downloaded_database(tmp_path):
    """#973: exercise the documented command without touching a checkout's data."""
    import os
    from pathlib import Path
    import subprocess
    import shutil
    import duckdb

    root = Path(__file__).resolve().parents[2]
    for tool in ("just", "uv"):
        if shutil.which(tool) is None:
            pytest.skip(f"the build-db recipe regression requires {tool} on PATH")
    if not (root / ".venv/pyvenv.cfg").is_file() and not os.environ.get("UV_PROJECT_ENVIRONMENT"):
        pytest.skip("the build-db recipe regression requires an existing project environment")
    database = tmp_path / "data/processed/microgrow.duckdb"
    database.parent.mkdir(parents=True)
    with duckdb.connect(str(database)) as conn:
        conn.execute("CREATE TABLE retained AS SELECT 42 AS value")
    original = database.read_bytes()
    result = subprocess.run(
        ["just", "--justfile", str(root / "justfile"),
         "--working-directory", str(tmp_path), "build-db"],
        env={**os.environ, "UV_PROJECT": str(root), "UV_NO_SYNC": "1",
             "PYTHONPATH": str(root / "src"), "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True, text=True, check=False,
    )

    assert result.returncode != 0
    assert "already exists" in result.stderr
    assert database.read_bytes() == original


def test_kgloader_standalone_creates_schema(tmp_path):
    """#437/F6: KGLoader on a brand-new DB must create the tables it loads
    into, not die on 'Table kg_nodes does not exist' — it is documented as a
    standalone entry point, and the build chain's second link should not
    depend on the first having run."""
    from microgrowagents.kg.loader import KGLoader

    _kg_tsvs(tmp_path / "kg")
    loader = KGLoader(tmp_path / "fresh.duckdb")
    loader.load_kg_microbe(
        tmp_path / "kg" / "merged-kg_nodes.tsv",
        tmp_path / "kg" / "merged-kg_edges.tsv",
        build_hierarchies=False,
    )
    n = loader.conn.execute("SELECT COUNT(*) FROM kg_nodes").fetchone()[0]
    assert n == 2
    loader.close()


def test_transform_stub_does_not_claim_success(test_data_dir, test_db_path, capsys):
    """#437/F7: _load_mediadive_transform is a stub — it extracts (or falls
    through) and loads NOTHING. It must say so instead of printing an
    unconditional success banner."""
    (test_data_dir / "mediadive_transform").mkdir()
    (test_data_dir / "mediadive_transform" / "nodes.tsv").write_text("id\n")
    loader = DataLoader(test_db_path)
    loader._load_mediadive_transform(test_data_dir)
    out = capsys.readouterr().out
    assert "✓ MediaDive transform loaded" not in out, "false success banner"
    assert "not implemented" in out.lower() or "nothing loaded" in out.lower()
    loader.close()


def test_edges_missing_with_nodes_present_raises(test_data_dir, test_db_path):
    """#437/F8: an extracted dir with nodes but no edges skipped tarball
    recovery AND passed with a warn — half a KG at exit 0. Under require_kg
    the asymmetric state must fail as loudly as the fully-missing one."""
    kg_dir = test_data_dir / "kg_microbe_core"
    kg_dir.mkdir()
    pd.DataFrame({
        "id": ["CHEBI:17234"], "category": ["biolink:ChemicalSubstance"],
        "name": ["glucose"],
    }).to_csv(kg_dir / "merged-kg_nodes.tsv", sep="\t", index=False)

    loader = DataLoader(test_db_path)
    with pytest.raises(FileNotFoundError, match="edges"):
        loader._load_kg_microbe_core(test_data_dir, require_kg=True)
    loader.close()


def test_kg_nodes_load_in_chunks(test_db_path, tmp_path, monkeypatch):
    """#437/F5: the tarball fall-through read the 1.03 GB edges TSV (and the
    0.5 GB nodes TSV) unchunked — a RAM spike KGLoader's own reader avoids.
    Chunked reading must be functionally identical: rows landing across a
    chunk boundary all arrive."""
    import microgrowagents.database.loader as loader_mod

    monkeypatch.setattr(loader_mod, "KG_CHUNK_SIZE", 2)
    nodes = pd.DataFrame({
        "id": [f"mediadive.medium:{i}" for i in range(5)],
        "category": ["biolink:ChemicalMixture"] * 5,
        "name": [f"medium {i}" for i in range(5)],
    })
    f = tmp_path / "merged-kg_nodes.tsv"
    nodes.to_csv(f, sep="\t", index=False)

    loader = DataLoader(test_db_path)
    create_schema(loader.conn)
    loader._load_kg_nodes(f)
    n = loader.conn.execute("SELECT COUNT(*) FROM media").fetchone()[0]
    assert n == 5, "rows across chunk boundaries must all land"
    loader.close()


def test_kg_edges_load_in_chunks_with_unique_ids(test_db_path, tmp_path, monkeypatch):
    """#437/F5 for edges — and the id=idx+1 scheme must stay collision-free
    across chunks (the pandas chunk iterator keeps the global row index)."""
    import microgrowagents.database.loader as loader_mod

    monkeypatch.setattr(loader_mod, "KG_CHUNK_SIZE", 2)
    edges = pd.DataFrame({
        "subject": [f"mediadive.medium:{i}" for i in range(5)],
        "predicate": ["biolink:has_part"] * 5,
        "object": [f"CHEBI:{i}" for i in range(5)],
    })
    f = tmp_path / "merged-kg_edges.tsv"
    edges.to_csv(f, sep="\t", index=False)

    loader = DataLoader(test_db_path)
    create_schema(loader.conn)
    loader._load_kg_edges(f)
    n, ids = loader.conn.execute(
        "SELECT COUNT(*), COUNT(DISTINCT id) FROM media_ingredients"
    ).fetchone()
    assert (n, ids) == (5, 5), f"expected 5 unique rows, got n={n} distinct={ids}"
    loader.close()
