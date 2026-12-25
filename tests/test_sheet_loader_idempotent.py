"""Reloading a sheet collection must replace it, not append to it (#443 inst. 6).

`load_sheets.py` was never in the documented build chain. Chaining it into
`just build-db` makes rebuilds routine, and the loader used plain INSERT for
`sheet_data` / `sheet_publications` / `sheet_publication_references` — so a
second build would double every row. Production already shows the sibling
defect: 1,746 sheet_data rows with `sheet_collections` empty (rows nobody can
attribute — the #435 state).
"""

from __future__ import annotations

from pathlib import Path

import duckdb
import pytest

from microgrowagents.database.schema import create_schema
from microgrowagents.database.sheet_loader import SheetDataLoader


@pytest.fixture()
def sheets_dir(tmp_path: Path) -> Path:
    d = tmp_path / "sheets_test"
    d.mkdir()
    (d / "BER_TEST_Data_for_AI_chemicals_extended.tsv").write_text(
        "chemical_id\tchemical_name\tnotes\n"
        "CHEBI:1\tPQQ\tcofactor\n"
        "CHEBI:2\tNd\tlanthanide\n"
    )
    pubs = d / "publications"
    pubs.mkdir()
    (pubs / "PMID_1234567.md").write_text("# A paper\n\nBody text about PQQ.\n")
    return d


@pytest.fixture()
def db_path(tmp_path: Path) -> Path:
    db = tmp_path / "t.duckdb"
    conn = duckdb.connect(str(db))
    create_schema(conn)
    conn.close()
    return db


def _counts(db: Path) -> dict[str, int]:
    conn = duckdb.connect(str(db), read_only=True)
    try:
        return {
            t: conn.execute(f"SELECT count(*) FROM {t}").fetchall()[0][0]
            for t in (
                "sheet_collections",
                "sheet_tables",
                "sheet_data",
                "sheet_publications",
                "sheet_publication_references",
            )
        }
    finally:
        conn.close()


def test_loading_twice_leaves_the_same_rows_as_loading_once(sheets_dir, db_path):
    loader = SheetDataLoader(str(db_path))
    first = loader.load_collection("test", sheets_dir)
    assert first["success"], first
    loader.close()
    once = _counts(db_path)
    assert once["sheet_data"] == 2
    assert once["sheet_collections"] == 1

    loader = SheetDataLoader(str(db_path))
    second = loader.load_collection("test", sheets_dir)
    assert second["success"], second
    loader.close()
    assert _counts(db_path) == once, (
        "a reload appended instead of replacing — every `just build-db` rerun "
        "would double the sheet tables"
    )


def test_reload_reflects_the_current_source_not_the_union(sheets_dir, db_path):
    """A row removed from the source TSV must be gone after a reload."""
    loader = SheetDataLoader(str(db_path))
    loader.load_collection("test", sheets_dir)

    tsv = sheets_dir / "BER_TEST_Data_for_AI_chemicals_extended.tsv"
    tsv.write_text("chemical_id\tchemical_name\tnotes\nCHEBI:1\tPQQ\tcofactor\n")
    loader.load_collection("test", sheets_dir)
    loader.close()

    assert _counts(db_path)["sheet_data"] == 1


def test_reload_scopes_to_its_own_collection(sheets_dir, tmp_path, db_path):
    """Reloading collection A must not touch collection B's rows."""
    other_dir = tmp_path / "sheets_other"
    other_dir.mkdir()
    (other_dir / "BER_OTHER_Data_for_AI_strains_extended.tsv").write_text(
        "strain_id\tstrain_name\nS1\tAM1\n"
    )
    loader = SheetDataLoader(str(db_path))
    loader.load_collection("test", sheets_dir)
    loader.load_collection("other", other_dir)
    loader.close()
    before = _counts(db_path)

    loader = SheetDataLoader(str(db_path))
    loader.load_collection("test", sheets_dir)
    loader.close()
    assert _counts(db_path) == before


def test_load_preserves_the_sheet_indexes(sheets_dir, db_path):
    """#509: the loader drops the sheet indexes to make its clear scan-safe
    (production's are corrupt) and must recreate every one afterwards."""
    conn = duckdb.connect(str(db_path))
    before = {
        r[0] for r in conn.execute(
            "SELECT index_name FROM duckdb_indexes() WHERE table_name LIKE 'sheet_%'"
        ).fetchall()
    }
    conn.close()
    assert before, "schema created no sheet indexes — fixture broken"

    loader = SheetDataLoader(str(db_path))
    loader.load_collection("test", sheets_dir)
    loader.close()

    conn = duckdb.connect(str(db_path), read_only=True)
    after = {
        r[0] for r in conn.execute(
            "SELECT index_name FROM duckdb_indexes() WHERE table_name LIKE 'sheet_%'"
        ).fetchall()
    }
    # Index-served equality must actually work post-load (the #509 symptom
    # was an index that exists but finds nothing).
    via_index = conn.execute(
        "SELECT count(*) FROM sheet_data WHERE table_id = 'test_chemicals'"
    ).fetchone()[0]
    conn.close()
    assert after == before, f"indexes lost in load: {sorted(before - after)}"
    assert via_index == 2


def test_a_mid_load_crash_does_not_strand_the_db_index_less(sheets_dir, db_path, monkeypatch):
    """#510 review: index recreation must survive a raise between drop and load."""
    loader = SheetDataLoader(str(db_path))

    def boom(*a, **k):
        raise RuntimeError("malformed TSV")

    monkeypatch.setattr(loader, "_load_tsv_table", boom)
    with pytest.raises(RuntimeError):
        loader.load_collection("test", sheets_dir)
    loader.close()

    conn = duckdb.connect(str(db_path), read_only=True)
    n = conn.execute(
        "SELECT count(*) FROM duckdb_indexes() WHERE table_name LIKE 'sheet_%'"
    ).fetchone()[0]
    conn.close()
    assert n > 0, "crash stranded the DB with no sheet indexes"
