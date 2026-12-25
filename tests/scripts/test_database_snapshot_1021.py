"""Publish only approved sheet tabs while preserving the frozen graph (#1021).

The approved tabs are the sixteen frozen-bundle tabs plus the publications tab's
bibliographic metadata; publication full texts and their references stay excluded.
"""

import hashlib
import os
import shutil
from pathlib import Path

import duckdb
import pytest

from scripts import build_database_snapshot as snapshot

ROOT = Path(__file__).resolve().parents[2]
PUBLICATIONS_TAB = "BER_CMM_Data_for_AI_publications_extended.tsv"


@pytest.fixture(autouse=True)
def _script_imports(monkeypatch: pytest.MonkeyPatch) -> None:
    """Mirror direct script invocation while restoring the import path after each test."""
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts"))


def _source(path: Path) -> list[str]:
    """Build real, tiny tables with retained and excluded rows and a sheet foreign key."""
    files = sorted(p.name for p in (ROOT / "provenance/prereg/evidence_v1/sheets").glob("*.tsv"))
    assert len(files) == 16
    files = sorted([*files, PUBLICATIONS_TAB])
    with duckdb.connect(str(path)) as conn:
        for name in snapshot.EXCLUDE_ROWS:
            if name.startswith("sheet_"):
                continue
            conn.execute(f'CREATE TABLE "{name}" (id INTEGER PRIMARY KEY, value VARCHAR)')
            conn.execute(f'INSERT INTO "{name}" VALUES (1, ?)', ["private runtime record"])
        conn.execute("CREATE TABLE kg_edges (id INTEGER PRIMARY KEY, value VARCHAR)")
        conn.execute("INSERT INTO kg_edges VALUES (1, 'frozen edge'), (2, 'second frozen edge')")
        conn.execute("CREATE INDEX kg_edge_value ON kg_edges(value)")
        conn.execute("CREATE TABLE sheet_collections (collection_id VARCHAR PRIMARY KEY, value VARCHAR)")
        # Production has no collection-registration rows; do not fabricate one.
        conn.execute("CREATE TABLE sheet_tables (table_id VARCHAR PRIMARY KEY, collection_id VARCHAR, source_file VARCHAR)")
        conn.execute("CREATE SEQUENCE sheet_data_seq START 1")
        conn.execute("CREATE TABLE sheet_data (id INTEGER DEFAULT nextval('sheet_data_seq'), table_id VARCHAR REFERENCES sheet_tables(table_id), value VARCHAR)")
        conn.execute("CREATE SEQUENCE sheet_publications_seq START 1")
        conn.execute("CREATE TABLE sheet_publications (id INTEGER DEFAULT nextval('sheet_publications_seq'), value VARCHAR)")
        conn.execute("CREATE TABLE sheet_publication_references (id INTEGER, value VARCHAR)")
        for index, filename in enumerate(files):
            conn.execute("INSERT INTO sheet_tables VALUES (?, 'cmm', ?)", [str(index), filename])
            conn.execute("INSERT INTO sheet_data (table_id,value) VALUES (?, ?)", [str(index), f"retained cell {index}"])
        # A tab the review did not approve, and the publisher full texts it must not carry.
        conn.execute("INSERT INTO sheet_tables VALUES ('unapproved', 'cmm', 'BER_CMM_Data_for_AI_input_material_extended.tsv')")
        conn.execute("INSERT INTO sheet_data (table_id,value) VALUES ('unapproved', 'excluded unapproved tab')")
        conn.execute("INSERT INTO sheet_publications (value) VALUES ('excluded publisher full text')")
        conn.execute("INSERT INTO sheet_publication_references VALUES (1, 'excluded publication relation')")
    path.chmod(0o444)
    return files


def _build(source: Path, target: Path, temporary_directory: Path) -> None:
    """Give the reusable helper a reviewed synthetic fixture's exact fingerprint."""
    snapshot.build_snapshot(str(source), str(target), str(temporary_directory),
                            expected_source_sha256=hashlib.sha256(source.read_bytes()).hexdigest())


def test_snapshot_keeps_the_17_approved_tabs_but_no_publication_full_texts(tmp_path: Path) -> None:
    """The new snapshot retains source cells, the publications tab and graph rows without private rows."""
    source = tmp_path / "frozen.duckdb"
    files = _source(source)
    assert len(files) == 17 and PUBLICATIONS_TAB in files
    original = hashlib.sha256(source.read_bytes()).hexdigest()
    target = tmp_path / "new.duckdb"
    _build(source, target, tmp_path / "spill")
    assert hashlib.sha256(source.read_bytes()).hexdigest() == original
    with duckdb.connect(str(target), read_only=True) as conn:
        assert conn.execute("SELECT source_file FROM sheet_tables ORDER BY source_file").fetchall() == [(name,) for name in files]
        assert conn.execute("SELECT COUNT(*) FROM sheet_data").fetchone() == (17,)
        assert conn.execute("""SELECT d.id, d.value FROM sheet_data d JOIN sheet_tables t USING (table_id)
                               WHERE t.source_file = ?""", [PUBLICATIONS_TAB]).fetchall() == [
            (files.index(PUBLICATIONS_TAB) + 1, f"retained cell {files.index(PUBLICATIONS_TAB)}")]
        assert conn.execute("SELECT COUNT(*) FROM sheet_collections").fetchone() == (0,)
        assert conn.execute("SELECT * FROM kg_edges ORDER BY id").fetchall() == [(1, "frozen edge"), (2, "second frozen edge")]
        for name in snapshot.EXCLUDE_ROWS:
            assert conn.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone() == (0,)
        assert {"sheet_publications", "sheet_publication_references"} <= set(snapshot.EXCLUDE_ROWS)
        assert conn.execute("SELECT start_value FROM duckdb_sequences() WHERE sequence_name='sheet_publications_seq'").fetchone() == (1,)


@pytest.mark.parametrize("obstacle", ["target", "target_link", "wal", "wal_link"])
def test_snapshot_refuses_every_existing_target_state(tmp_path: Path, obstacle: str) -> None:
    """Refusal must not follow dangling links or discard retained WAL bytes."""
    source = tmp_path / "frozen.duckdb"
    _source(source)
    target = tmp_path / "new.duckdb"
    blocked = target if obstacle.startswith("target") else Path(str(target) + ".wal")
    if obstacle.endswith("link"):
        blocked.symlink_to(tmp_path / "retained-missing")
    else:
        blocked.write_bytes(b"retained")
    with pytest.raises(SystemExit, match="refusing"):
        _build(source, target, tmp_path / "spill")
    if obstacle.endswith("link"):
        assert blocked.is_symlink() and not blocked.exists()
    else:
        assert blocked.read_bytes() == b"retained"


def test_snapshot_requires_a_read_only_frozen_source(tmp_path: Path) -> None:
    """A writable source is not the frozen copy required for publication."""
    source = tmp_path / "mutable.duckdb"
    _source(source)
    source.chmod(0o644)
    with pytest.raises(SystemExit, match="frozen"):
        _build(source, tmp_path / "new.duckdb", tmp_path / "spill")
    assert not (tmp_path / "new.duckdb").exists()


@pytest.mark.parametrize("obstacle", ["database", "wal", "dangling_link"])
def test_snapshot_preserves_destinations_created_during_source_hashing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, obstacle: str,
) -> None:
    """A concurrent destination must never receive the snapshot schema or rows."""
    source = tmp_path / "frozen.duckdb"
    _source(source)
    target = tmp_path / "new.duckdb"
    blocked = Path(str(target) + ".wal") if obstacle == "wal" else target
    original_hash = snapshot.require_source_hash
    retained: list[bytes] = []

    def create_concurrent_destination(path: str, expected: str) -> None:
        original_hash(path, expected)
        if obstacle == "database":
            with duckdb.connect(str(blocked)) as conn:
                conn.execute("CREATE TABLE retained_local_data AS SELECT 42 AS value")
        elif obstacle == "wal":
            blocked.write_bytes(b"retained concurrent WAL")
        else:
            blocked.symlink_to(tmp_path / "retained-missing")
        if not blocked.is_symlink():
            retained.append(blocked.read_bytes())

    monkeypatch.setattr(snapshot, "require_source_hash", create_concurrent_destination)
    with pytest.raises((FileExistsError, SystemExit)):
        _build(source, target, tmp_path / "spill")
    if obstacle == "dangling_link":
        assert blocked.is_symlink() and not blocked.exists()
        assert not (tmp_path / "retained-missing").exists()
    else:
        assert blocked.read_bytes() == retained[0]
    if obstacle == "wal":
        assert not target.exists()
    assert not list(tmp_path.glob(".snapshot-build-*"))


def test_snapshot_publication_is_exclusive_even_after_the_last_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A file appearing at final publication must keep its exact original bytes."""
    source = tmp_path / "frozen.duckdb"
    _source(source)
    target = tmp_path / "new.duckdb"
    real_link = os.link

    def concurrent_publish(staged: Path, destination: Path) -> None:
        destination.write_bytes(b"retained concurrent destination")
        real_link(staged, destination)

    monkeypatch.setattr(os, "link", concurrent_publish)
    with pytest.raises(FileExistsError):
        _build(source, target, tmp_path / "spill")
    assert target.read_bytes() == b"retained concurrent destination"
    assert not list(tmp_path.glob(".snapshot-build-*"))


@pytest.mark.parametrize("alteration", ["none", "changed_cell", "publication_full_text", "publication_reference",
                                        "missing_publications_tab", "unapproved_tab", "runtime_row", "missing_tab"])
def test_snapshot_verifier_checks_filtered_rows_and_exclusions(tmp_path: Path, alteration: str) -> None:
    """Real retained cells, including the publications tab, must match; excluded rows must fail."""
    from scripts.verify_database_snapshot import verify_rows

    source = tmp_path / "frozen.duckdb"
    _source(source)
    target = tmp_path / "new.duckdb"
    _build(source, target, tmp_path / "spill")
    with duckdb.connect(str(target)) as conn:
        if alteration == "changed_cell":
            conn.execute("UPDATE sheet_data SET value = 'changed' WHERE table_id = '0'")
        elif alteration == "publication_full_text":
            conn.execute("INSERT INTO sheet_publications (value) VALUES ('publisher material')")
        elif alteration == "publication_reference":
            conn.execute("INSERT INTO sheet_publication_references VALUES (1, 'publication relation')")
        elif alteration == "missing_publications_tab":
            conn.execute("""DELETE FROM sheet_data WHERE table_id IN
                            (SELECT table_id FROM sheet_tables WHERE source_file = ?)""", [PUBLICATIONS_TAB])
            conn.execute("DELETE FROM sheet_tables WHERE source_file = ?", [PUBLICATIONS_TAB])
        elif alteration == "unapproved_tab":
            conn.execute("INSERT INTO sheet_tables VALUES ('leak', 'cmm', 'BER_CMM_Data_for_AI_input_material_extended.tsv')")
            conn.execute("INSERT INTO sheet_data (table_id,value) VALUES ('leak', 'unapproved material')")
        elif alteration == "runtime_row":
            conn.execute("INSERT INTO provenance_sessions VALUES (2, 'private session')")
        elif alteration == "missing_tab":
            conn.execute("UPDATE sheet_tables SET source_file = 'unexpected.tsv' WHERE table_id = '0'")
    before = hashlib.sha256(target.read_bytes()).hexdigest()
    with duckdb.connect(":memory:") as conn:
        conn.execute(f"ATTACH {snapshot.sql_literal(str(source))} AS src (READ_ONLY)")
        conn.execute(f"ATTACH {snapshot.sql_literal(str(target))} AS dst (READ_ONLY)")
        failures = verify_rows(conn)
    assert (not failures) is (alteration == "none")
    assert hashlib.sha256(target.read_bytes()).hexdigest() == before


def _tracked_load(database: Path) -> None:
    """Load the seventeen tracked TSVs exactly as the fallback build does."""
    from microgrowagents.database.schema import create_schema
    from microgrowagents.database.sheet_loader import SheetDataLoader
    from microgrowagents.database.sheet_sources import frozen_cmm_sheets, tracked_publications_tab

    with duckdb.connect(str(database)) as conn:
        create_schema(conn)
    loader = SheetDataLoader(database)
    loader.load_collection("cmm", frozen_cmm_sheets(ROOT), extra_tsv_files=[tracked_publications_tab(ROOT)])
    loader.close()


@pytest.mark.parametrize("alteration", ["none", "changed_cell", "reordered", "missing_publications_tab",
                                        "source_full_text", "sheet_tables_only"])
def test_tracked_tsv_load_must_reproduce_source_sheet_rows(tmp_path: Path, alteration: str) -> None:
    """Loading the tracked TSVs with load_sheets.py must give the source's rows, order and cells."""
    from scripts.verify_database_snapshot import verify_tracked_sheet_load

    source = tmp_path / "frozen.duckdb"
    _tracked_load(source)
    with duckdb.connect(str(source)) as conn:
        assert conn.execute("SELECT COUNT(*) FROM sheet_data").fetchone() == (1746,)
        if alteration == "changed_cell":
            conn.execute("UPDATE sheet_data SET data_json = data_json || ' ' WHERE id = 700")
        elif alteration == "reordered":
            conn.execute("UPDATE sheet_data SET id = CASE id WHEN 1 THEN 2 WHEN 2 THEN 1 END WHERE id IN (1, 2)")
        elif alteration == "missing_publications_tab":
            conn.execute("DELETE FROM sheet_data WHERE table_id = 'cmm_publications'")
        elif alteration == "sheet_tables_only":
            # Only the tab metadata changes; every sheet_data row is untouched.
            conn.execute("UPDATE sheet_tables SET row_count = row_count + 1 WHERE table_id = 'cmm_publications'")
        elif alteration == "source_full_text":
            # Production holds full-text rows; the builder drops them, so they are not sheet rows.
            conn.execute("""INSERT INTO sheet_publications (collection_id, file_name, full_text)
                            VALUES ('cmm', 'PMID_1.md', 'synthetic full text')""")
    spill = tmp_path / "spill"
    spill.mkdir()
    with duckdb.connect(":memory:") as conn:
        conn.execute(f"ATTACH {snapshot.sql_literal(str(source))} AS src (READ_ONLY)")
        failures = verify_tracked_sheet_load(conn, ROOT, str(spill))
    assert (not failures) is (alteration in {"none", "source_full_text"})
    assert not list(spill.iterdir())


def test_verify_snapshot_runs_the_tracked_tsv_load_comparison(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The publication entry point must report a tracked-TSV drift, not only the helper."""
    from scripts import verify_database_snapshot as verifier

    source = tmp_path / "frozen.duckdb"
    _source(source)
    target = tmp_path / "new.duckdb"
    _build(source, target, tmp_path / "spill")
    spill = tmp_path / "verify-spill"
    spill.mkdir()
    # The tiny fixture stands in for production: skip its fingerprint and table roster only.
    monkeypatch.setattr(verifier, "require_source_hash", lambda path: None)
    monkeypatch.setattr(verifier, "KEEP_ROWS", frozenset({"kg_edges"}))
    calls: list[tuple[object, ...]] = []

    def stage(name: str) -> object:
        def run(conn: duckdb.DuckDBPyConnection, *args: object) -> list[str]:
            # Each stage receives the connection with the source attached read-only.
            assert conn.execute("SELECT COUNT(*) FROM src.main.sheet_tables").fetchone() == (18,)
            calls.append((name, *args))
            return [f"sentinel {name}"]
        return run

    for name in ("verify_rows", "verify_tracked_sheet_load", "_verify_invariants", "_verify_indexes"):
        monkeypatch.setattr(verifier, name, stage(name))
    failures = verifier.verify_snapshot(str(source), str(target), str(spill), root=ROOT)
    assert ("verify_tracked_sheet_load", ROOT, str(spill)) in calls
    assert "sentinel verify_tracked_sheet_load" in failures
    assert failures == [f"sentinel {call[0]}" for call in calls]


def test_snapshot_rejects_unreviewed_source_table_before_creating_target(tmp_path: Path) -> None:
    """A later table cannot silently become public through this snapshot script."""
    source = tmp_path / "frozen.duckdb"
    _source(source)
    source.chmod(0o644)
    with duckdb.connect(str(source)) as conn:
        conn.execute("CREATE TABLE later_private_table (value VARCHAR)")
    source.chmod(0o444)
    target = tmp_path / "new.duckdb"
    with pytest.raises(SystemExit, match="not reviewed"):
        _build(source, target, tmp_path / "spill")
    assert not target.exists()


def test_residue_scan_allows_sheet_cells_but_fails_on_publication_marker(tmp_path: Path) -> None:
    """Publication markers are detected across blocks without rejecting approved sheets."""
    from scripts.scan_database_snapshot_residue import main, scan

    target = tmp_path / "candidate.duckdb"
    target.write_bytes(b"BER_CMM_Data_for_AI cmm_assays detection_limit")
    assert main(str(target)) == 0
    marker = b"1-s2.0-S0021925817494166"
    target.write_bytes(b"abc" + marker + b"def" + marker)
    assert scan(target, chunk_size=7)[marker] == 2
    assert main(str(target)) == 1


def test_residue_scan_passes_publications_tab_metadata_but_catches_full_text(tmp_path: Path) -> None:
    """Titles, DOIs and URLs from the approved tab never trip a marker; a full-text row still does."""
    from scripts.scan_database_snapshot_residue import MARKERS, main, scan

    tab = (ROOT / "provenance/sheets_cmm" / PUBLICATIONS_TAB).read_bytes()
    assert not any(marker in tab for marker in MARKERS)
    from microgrowagents.database.schema import create_schema

    loaded = tmp_path / "tracked.duckdb"
    _tracked_load(loaded)
    # Copy only the rows the snapshot distributes; the loader's collection row records a local path.
    database = tmp_path / "metadata.duckdb"
    with duckdb.connect(str(database)) as conn:
        create_schema(conn)
        conn.execute(f"ATTACH {snapshot.sql_literal(str(loaded))} AS tracked (READ_ONLY)")
        for table in ("sheet_tables", "sheet_data"):
            conn.execute(f"INSERT INTO main.{table} SELECT * FROM tracked.main.{table}")
        assert conn.execute("SELECT COUNT(*) FROM sheet_data WHERE table_id = 'cmm_publications'").fetchone() == (93,)
    assert main(str(database)) == 0
    leaked = tmp_path / "leaked.duckdb"
    shutil.copyfile(database, leaked)
    with duckdb.connect(str(leaked)) as conn:
        # Synthetic stand-in for one excluded publisher full text, named as the local corpus names it.
        conn.execute("""INSERT INTO sheet_publications (collection_id, file_name, publication_id, full_text)
                        VALUES ('cmm', 'PMID_24816778.md', 'pmid:24816778', 'synthetic body text')""")
        conn.execute("CHECKPOINT")
    assert scan(leaked)[b"PMID_24816778"] >= 1
    assert main(str(leaked)) == 1


def test_publication_entry_points_require_the_fixed_production_hash(tmp_path: Path) -> None:
    """An unreviewed source cannot substitute new metadata or scientific rows (#1055)."""
    from scripts.verify_database_snapshot import verify_snapshot

    source = tmp_path / "frozen.duckdb"
    _source(source)
    target = tmp_path / "new.duckdb"
    with pytest.raises(ValueError, match="SHA256"):
        snapshot.main(str(source), str(target), str(tmp_path / "spill"))
    with pytest.raises(ValueError, match="SHA256"):
        verify_snapshot(str(source), str(target), str(tmp_path / "spill"))
    assert not target.exists()


@pytest.mark.parametrize("ddl", [
    "CREATE VIEW private_view AS SELECT 'synthetic private marker' AS value",
    "CREATE MACRO private_macro() AS 'synthetic private marker'",
    "CREATE SCHEMA private_schema",
])
def test_snapshot_rejects_unreviewed_schema_objects(tmp_path: Path, ddl: str) -> None:
    """COPY SCHEMA must not leak view, macro, or extra-schema metadata (#1055)."""
    source = tmp_path / "frozen.duckdb"
    _source(source)
    source.chmod(0o644)
    with duckdb.connect(str(source)) as conn:
        conn.execute(ddl)
    source.chmod(0o444)
    target = tmp_path / "new.duckdb"
    with pytest.raises(ValueError, match="schema objects"):
        _build(source, target, tmp_path / "spill")
    assert not target.exists()


def test_catalog_parity_rejects_changed_sequence_behavior(tmp_path: Path) -> None:
    """Matching sequence names must not hide a different increment or cycling rule (#1055)."""
    from scripts.verify_database_snapshot import _catalog

    source = tmp_path / "frozen.duckdb"
    _source(source)
    target = tmp_path / "new.duckdb"
    _build(source, target, tmp_path / "spill")
    with duckdb.connect(str(target)) as conn:
        conn.execute("DROP TABLE sheet_publications")
        conn.execute("DROP SEQUENCE sheet_publications_seq")
        conn.execute("CREATE SEQUENCE sheet_publications_seq START 1 INCREMENT 2 MAXVALUE 100 CYCLE")
        conn.execute("CREATE TABLE sheet_publications (id INTEGER DEFAULT nextval('sheet_publications_seq'), value VARCHAR)")
    with duckdb.connect(":memory:") as conn:
        conn.execute(f"ATTACH {snapshot.sql_literal(str(source))} AS src (READ_ONLY)")
        conn.execute(f"ATTACH {snapshot.sql_literal(str(target))} AS dst (READ_ONLY)")
        assert _catalog(conn, "src")["sequences"] != _catalog(conn, "dst")["sequences"]


def test_tracked_tsv_load_matches_the_recorded_production_digest(tmp_path: Path) -> None:
    """CI cannot open the 4.7 GB frozen production database, so its distributed sheet rows are
    recorded as a digest; the fallback load from the tracked TSVs must reproduce it exactly."""
    from scripts.verify_database_snapshot import recorded_production_digest, sheet_digest

    database = tmp_path / "tracked.duckdb"
    _tracked_load(database)
    with duckdb.connect(":memory:") as conn:
        conn.execute(f"ATTACH {snapshot.sql_literal(str(database))} AS tracked (READ_ONLY)")
        digest = sheet_digest(conn, "tracked")
    assert digest == recorded_production_digest(ROOT)
    assert digest["sheet_data"]["rows"] == 1746 and digest["sheet_tables"]["rows"] == 17


def test_sheet_digest_changes_with_any_compared_cell(tmp_path: Path) -> None:
    from scripts.verify_database_snapshot import sheet_digest

    database = tmp_path / "tracked.duckdb"
    _tracked_load(database)
    with duckdb.connect(":memory:") as conn:
        conn.execute(f"ATTACH {snapshot.sql_literal(str(database))} AS tracked")
        before = sheet_digest(conn, "tracked")
        conn.execute("UPDATE tracked.main.sheet_data SET searchable_text = searchable_text || 'x' WHERE id = 5")
        after = sheet_digest(conn, "tracked")
    assert before["sheet_tables"] == after["sheet_tables"]
    assert before["sheet_data"]["sha256"] != after["sheet_data"]["sha256"]
