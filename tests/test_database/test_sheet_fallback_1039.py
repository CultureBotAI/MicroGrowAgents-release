"""Frozen sheet fallback preserves approved cells and existing local exports (#1039).

The fallback loads the sixteen frozen-bundle tabs plus the separately tracked
publications tab (bibliographic metadata only); publication full texts never load.
"""

import csv
import hashlib
import json
import shutil
from pathlib import Path

import duckdb
import pytest

from tests.test_database.test_private_build_1023 import (
    assert_no_candidate_residue,
    builder as _builder,
    complete_inputs as _complete_inputs,
)

# Reuse the real complete build fixture without replacing loader behavior.
builder = _builder
complete_inputs = _complete_inputs
ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = Path("provenance/prereg/evidence_v1")
PUBLICATIONS = Path("provenance/sheets_cmm")
PUBLICATIONS_TAB = "BER_CMM_Data_for_AI_publications_extended.tsv"
PUBLICATIONS_SHA256 = "7cd32fe60304f8a5f3c9ab15370e169d7df6ab67691d23a5f2cf31b5924df375"
PUBLICATIONS_COLUMNS = ["URL", "Title", "Journal", "Year", "Authors", "Download", "Source"]


def hashes(directory):
    return {str(path.relative_to(directory)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in directory.rglob("*") if path.is_file()}


def frozen_inputs(root):
    evidence = root / EVIDENCE
    evidence.mkdir(parents=True)
    shutil.copytree(ROOT / EVIDENCE / "sheets", evidence / "sheets")
    shutil.copy2(ROOT / EVIDENCE / "MANIFEST.json", evidence / "MANIFEST.json")
    shutil.copytree(ROOT / PUBLICATIONS, root / PUBLICATIONS)
    return evidence / "sheets"


def observe_without_export(builder, monkeypatch):
    seen = []
    real_run = builder.run_stage

    def observe(label, command, root):
        assert label != "sheet-export", "build must never refresh the live sheet"
        seen.append((label, list(command)))
        real_run(label, command, root)

    monkeypatch.setattr(builder, "run_stage", observe)
    return seen


def test_absent_local_export_loads_all_frozen_cells(complete_inputs, builder, monkeypatch):
    root = complete_inputs
    local = root / "data/sheets_cmm"
    local.rename(root / "retained-local-export")
    sheets = frozen_inputs(root)
    publications_tab = root / PUBLICATIONS / PUBLICATIONS_TAB
    before = hashes(root / EVIDENCE), hashes(root / PUBLICATIONS)
    seen = observe_without_export(builder, monkeypatch)
    database = builder.build_database(root)

    sources = {path.name: path for path in sheets.glob("*.tsv")}
    assert len(sources) == 16
    sources[PUBLICATIONS_TAB] = publications_tab
    with duckdb.connect(str(database), read_only=True) as conn:
        assert {row[0] for row in conn.execute("SELECT source_file FROM sheet_tables").fetchall()} == set(sources)
        total_rows = 0
        for name, path in sorted(sources.items()):
            with path.open(newline="") as stream:
                expected = list(csv.DictReader(stream, delimiter="\t"))
            table_id, = conn.execute("SELECT table_id FROM sheet_tables WHERE source_file = ?", [name]).fetchone()
            actual = [json.loads(row[0]) for row in conn.execute(
                "SELECT data_json FROM sheet_data WHERE table_id = ? ORDER BY row_id", [table_id]).fetchall()]
            # Failure reports only the file, never the frozen cell contents.
            def digest(rows):
                return hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()
            actual_digest = digest(actual)
            expected_digest = digest(expected)
            assert actual_digest == expected_digest, name
            total_rows += len(actual)
        assert total_rows == 1746
        # Production numbered rows by loading one directory in file-name order;
        # the tracked publications tab must keep its place between the bundle tabs.
        order = [row[0] for row in conn.execute("""SELECT t.source_file FROM sheet_data d
            JOIN sheet_tables t USING (table_id) GROUP BY 1 ORDER BY MIN(d.id)""").fetchall()]
        assert order == sorted(sources)
        assert conn.execute("SELECT MIN(id), MAX(id) FROM sheet_data").fetchone() == (1, 1746)
        assert conn.execute("SELECT COUNT(*) FROM sheet_publications").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM sheet_publication_references").fetchone()[0] == 0
        assert conn.execute("SELECT directory_path FROM sheet_collections").fetchone()[0] == str(sheets)
    command = next(command for label, command in seen if label == "sheets")
    assert str(sheets) in command
    assert command[command.index("--extra-tsv") + 1] == str(publications_tab)
    assert not local.exists()
    assert (hashes(root / EVIDENCE), hashes(root / PUBLICATIONS)) == before
    assert_no_candidate_residue(root)


def test_existing_local_export_without_manifest_is_preserved(complete_inputs, builder, monkeypatch):
    root = complete_inputs
    local = root / "data/sheets_cmm"
    (local / "EXPORT_MANIFEST.json").rename(local / "retained-manifest.json")
    before = hashes(local)
    seen = observe_without_export(builder, monkeypatch)
    database = builder.build_database(root)

    with duckdb.connect(str(database), read_only=True) as conn:
        assert conn.execute("SELECT COUNT(*) FROM sheet_tables").fetchone()[0] == 1
        payload, = conn.execute("SELECT data_json FROM sheet_data").fetchone()
        assert json.loads(payload) == {"chemical_id": "CHEBI:17234", "chemical_name": "glucose"}
    assert str(local) in next(command for label, command in seen if label == "sheets")
    assert hashes(local) == before
    assert not (local / "EXPORT_MANIFEST.json").exists()
    assert_no_candidate_residue(root)


@pytest.mark.parametrize("change", ["missing", "changed", "extra", "symlink", "publications",
                                   "publication-link", "missing-manifest", "invalid-manifest",
                                   "missing-pin", "duplicate-pin", "wrong-pin"])
def test_frozen_source_refuses_unapproved_or_unpinned_inputs(tmp_path, change):
    from microgrowagents.database.sheet_sources import frozen_cmm_sheets
    sheets = frozen_inputs(tmp_path)
    source = sheets / "BER_CMM_Data_for_AI_assays_extended.tsv"
    manifest = sheets.parent / "MANIFEST.json"
    if change == "missing":
        source.unlink()
    elif change == "changed":
        source.write_bytes(source.read_bytes() + b"\n")
    elif change == "extra":
        (sheets / "BER_CMM_Data_for_AI_publications_extended.tsv").write_text("id\nfixture\n")
    elif change == "symlink":
        saved = tmp_path / "retained.tsv"
        source.rename(saved)
        source.symlink_to(saved)
    elif change == "publications":
        (sheets / "publications").mkdir()
    elif change == "publication-link":
        (sheets / "publications").symlink_to(tmp_path / "missing-publications")
    elif change == "missing-manifest":
        manifest.unlink()
    elif change == "invalid-manifest":
        manifest.write_text("{}")
    else:
        data = json.loads(manifest.read_text())
        row = next(row for row in data["files"] if row["path"] == "sheets/" + source.name)
        if change == "missing-pin":
            data["files"].remove(row)
        elif change == "duplicate-pin":
            data["files"].append(dict(row))
        else:
            row["sha256"] = "0" * 64
        manifest.write_text(json.dumps(data))
    before = hashes(sheets.parent)
    with pytest.raises((ValueError, OSError)):
        frozen_cmm_sheets(tmp_path)
    assert hashes(sheets.parent) == before


def test_approved_fallback_matches_the_snapshot_allowlist(tmp_path):
    from microgrowagents.database.sheet_sources import frozen_cmm_sheets, tracked_publications_tab
    from scripts.build_database_snapshot import DISTRIBUTED_SHEET_FILES
    sheets = frozen_inputs(tmp_path)
    assert frozen_cmm_sheets(tmp_path) == sheets
    assert tracked_publications_tab(tmp_path) == tmp_path / PUBLICATIONS / PUBLICATIONS_TAB
    pins = json.loads((sheets.parent / "MANIFEST.json").read_text())["files"]
    expected = {Path(row["path"]).name for row in pins if row["path"].startswith("sheets/")}
    assert len(expected) == 16
    assert PUBLICATIONS_TAB not in expected
    assert list(DISTRIBUTED_SHEET_FILES) == sorted(expected | {PUBLICATIONS_TAB})


def test_tracked_publications_tab_is_the_pinned_local_export():
    """The tab is tracked byte-identically outside the frozen bundle, with its provenance."""
    tab = ROOT / PUBLICATIONS / PUBLICATIONS_TAB
    data = tab.read_bytes()
    assert hashlib.sha256(data).hexdigest() == PUBLICATIONS_SHA256
    with tab.open(newline="") as stream:
        rows = list(csv.reader(stream, delimiter="\t"))
    assert rows[0] == PUBLICATIONS_COLUMNS
    assert len(rows) - 1 == 93
    assert {len(row) for row in rows} == {len(PUBLICATIONS_COLUMNS)}
    record = json.loads((ROOT / PUBLICATIONS / "MANIFEST.json").read_text())
    assert record["files"] == [{"path": PUBLICATIONS_TAB, "sha256": PUBLICATIONS_SHA256,
                                "size_bytes": len(data), "rows": 93,
                                "columns": PUBLICATIONS_COLUMNS}]
    assert record["source"]["local_copy"] == "data/sheets_cmm/" + PUBLICATIONS_TAB
    assert record["source"]["local_copy_date"] == "2026-01-08"
    # The same bytes were recorded when the frozen bundle was built; neither file changes here.
    frozen = json.loads((ROOT / EVIDENCE / "MANIFEST.json").read_text())["files"]
    assert {"path": "literature.tsv", "sha256": PUBLICATIONS_SHA256, "size_bytes": len(data)} in frozen
    assert not any(row["path"].endswith(PUBLICATIONS_TAB) for row in frozen)
    sources = json.loads((ROOT / "provenance/prereg/evidence_sources_v1.json").read_text())["sources"]
    assert {"path": record["source"]["local_copy"], "sha256": PUBLICATIONS_SHA256} in sources
    tracked = {path.name for path in (ROOT / PUBLICATIONS).iterdir() if not path.name.startswith(".")}
    assert tracked == {PUBLICATIONS_TAB, "MANIFEST.json"}


@pytest.mark.parametrize("change", ["missing", "changed", "extra", "symlink", "publications",
                                   "publication-link", "missing-manifest", "invalid-manifest",
                                   "missing-pin", "duplicate-pin", "wrong-pin"])
def test_tracked_publications_tab_refuses_unapproved_or_unpinned_inputs(tmp_path, change):
    from microgrowagents.database.sheet_sources import tracked_publications_tab
    frozen_inputs(tmp_path)
    directory = tmp_path / PUBLICATIONS
    source = directory / PUBLICATIONS_TAB
    manifest = directory / "MANIFEST.json"
    if change == "missing":
        source.unlink()
    elif change == "changed":
        source.write_bytes(source.read_bytes() + b"\n")
    elif change == "extra":
        (directory / "BER_CMM_Data_for_AI_input_material_extended.tsv").write_text("id\nfixture\n")
    elif change == "symlink":
        saved = tmp_path / "retained.tsv"
        source.rename(saved)
        source.symlink_to(saved)
    elif change == "publications":
        (directory / "publications").mkdir()
        (directory / "publications/PMID_1.md").write_text("synthetic full text")
    elif change == "publication-link":
        (directory / "publications").symlink_to(tmp_path / "missing-publications")
    elif change == "missing-manifest":
        manifest.unlink()
    elif change == "invalid-manifest":
        manifest.write_text("{}")
    else:
        data = json.loads(manifest.read_text())
        row = data["files"][0]
        if change == "missing-pin":
            data["files"].remove(row)
        elif change == "duplicate-pin":
            data["files"].append(dict(row))
        else:
            row["sha256"] = "0" * 64
        manifest.write_text(json.dumps(data))
    before = hashes(directory)
    with pytest.raises((ValueError, OSError)):
        tracked_publications_tab(tmp_path)
    assert hashes(directory) == before


def _tiny_tab(path, header, *rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join("\t".join(row) for row in (header, *rows)) + "\n")


def test_loader_interleaves_extra_tabs_by_name_and_ignores_their_full_texts(tmp_path):
    """An extra tab keeps production's name-order numbering; its sibling texts never load."""
    from microgrowagents.database.schema import create_schema
    from microgrowagents.database.sheet_loader import SheetDataLoader

    sheets, extra = tmp_path / "bundle", tmp_path / "tracked"
    _tiny_tab(sheets / "BER_CMM_Data_for_AI_assays_extended.tsv", ["assay_id"], ["A1"], ["A2"])
    _tiny_tab(sheets / "BER_CMM_Data_for_AI_strains_extended.tsv", ["strain_id"], ["S1"])
    _tiny_tab(extra / PUBLICATIONS_TAB, PUBLICATIONS_COLUMNS[:2], ["https://doi.org/10.1/x", "T"])
    (extra / "publications").mkdir()
    (extra / "publications/PMID_1.md").write_text("synthetic publisher full text")
    database = tmp_path / "scratch.duckdb"
    with duckdb.connect(str(database)) as conn:
        create_schema(conn)
    loader = SheetDataLoader(database)
    result = loader.load_collection("cmm", sheets, extra_tsv_files=[extra / PUBLICATIONS_TAB])
    loader.close()
    assert result["success"] and result["tables_loaded"] == 3 and result["publications_loaded"] == 0
    with duckdb.connect(str(database), read_only=True) as conn:
        assert conn.execute("""SELECT t.table_name FROM sheet_data d JOIN sheet_tables t USING (table_id)
                               ORDER BY d.id""").fetchall() == [("assays",), ("assays",), ("publications",), ("strains",)]
        assert conn.execute("SELECT COUNT(*) FROM sheet_publications").fetchone() == (0,)


@pytest.mark.parametrize("problem", ["duplicate", "missing"])
def test_loader_refuses_ambiguous_or_missing_extra_tabs(tmp_path, problem):
    from microgrowagents.database.schema import create_schema
    from microgrowagents.database.sheet_loader import SheetDataLoader

    sheets = tmp_path / "bundle"
    _tiny_tab(sheets / "BER_CMM_Data_for_AI_assays_extended.tsv", ["assay_id"], ["A1"])
    extra = tmp_path / "tracked/BER_CMM_Data_for_AI_assays_extended.tsv"
    if problem == "duplicate":
        _tiny_tab(extra, ["assay_id"], ["other"])
    database = tmp_path / "scratch.duckdb"
    with duckdb.connect(str(database)) as conn:
        create_schema(conn)
    loader = SheetDataLoader(database)
    try:
        # A database that already holds the collection: the refusal must come before the
        # loader clears it, or a refused load would still erase the existing rows.
        loader.load_collection("cmm", sheets)
        before = loader.conn.execute("SELECT * FROM sheet_data ORDER BY id").fetchall()
        assert before
        with pytest.raises(ValueError):
            loader.load_collection("cmm", sheets, extra_tsv_files=[extra])
        assert loader.conn.execute("SELECT * FROM sheet_data ORDER BY id").fetchall() == before
    finally:
        loader.close()


@pytest.mark.parametrize("member", ["bundle", "publications"])
def test_changed_fallback_cannot_publish_a_database(complete_inputs, builder, monkeypatch, member):
    root = complete_inputs
    (root / "data/sheets_cmm").rename(root / "retained-local-export")
    sheets = frozen_inputs(root)
    source = (sheets / "BER_CMM_Data_for_AI_assays_extended.tsv" if member == "bundle"
              else root / PUBLICATIONS / PUBLICATIONS_TAB)
    source.write_bytes(source.read_bytes() + b"\n")
    before = hashes(root / EVIDENCE), hashes(root / PUBLICATIONS)
    observe_without_export(builder, monkeypatch)
    with pytest.raises(ValueError, match="pin"):
        builder.build_database(root)
    assert not (root / "data/processed/microgrow.duckdb").exists()
    assert not (root / "data/processed/microgrow.duckdb.wal").exists()
    assert (hashes(root / EVIDENCE), hashes(root / PUBLICATIONS)) == before
    assert_no_candidate_residue(root)
