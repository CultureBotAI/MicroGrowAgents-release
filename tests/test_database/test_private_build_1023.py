"""Private build/publication lifecycle using real minimal inputs (#1023)."""

import hashlib
import json
import os
import subprocess
import shutil
from pathlib import Path

import duckdb
import pytest

from tests.file_preservation import unchanged_fields

ROOT = Path(__file__).resolve().parents[2]


def minimal_inputs(root: Path) -> None:
    """Write tiny, real-shaped KG sources and their disposable source pins."""
    kg = root / "data/raw/kg_microbe_core"
    kg.mkdir(parents=True)
    (kg / "merged-kg_nodes.tsv").write_text(
        "id\tcategory\tname\n"
        "CHEBI:17234\tbiolink:ChemicalSubstance\tglucose\n"
        "NCBITaxon:1\tbiolink:OrganismTaxon\troot\n"
        "NCBITaxon:999999\tbiolink:OrganismTaxon\tfixture species\n"
        "mediadive.medium:1\tbiolink:ChemicalMixture\tfixture medium\n"
    )
    (kg / "merged-kg_edges.tsv").write_text(
        "subject\tpredicate\tobject\n"
        "NCBITaxon:999999\tbiolink:subclass_of\tNCBITaxon:1\n"
        "mediadive.medium:1\tbiolink:has_part\tCHEBI:17234\n"
        "NCBITaxon:999999\tMETPO:2000517\tmediadive.medium:1\n"
    )
    (root / "data/raw/compound_mappings_strict_final.tsv").write_text(
        "original\tmapped\tchebi_id\tbase_molecular_weight\thydration_state\tbase_chebi_id\thydrated_molecular_weight\n"
        "glucose\tCHEBI:17234\tCHEBI:17234\t180.16\tanhydrous\tCHEBI:17234\t180.16\n"
    )
    (root / "scripts").mkdir()
    shutil.copy2(ROOT / "scripts/hash_kg_artifacts.py", root / "scripts/hash_kg_artifacts.py")
    checksums = {
        str(path.relative_to(root)): {"sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        for path in kg.iterdir()
    }
    (root / "kg_artifacts_manifest.json").write_text(json.dumps({"checksums": checksums}))


def test_real_recipe_failure_does_not_publish_partial_database(tmp_path):
    minimal_inputs(tmp_path)
    # A real KG pin failure follows the first loader, which already created a
    # partial public DB in the old recipe. No loader or subprocess is mocked.
    manifest = tmp_path / "kg_artifacts_manifest.json"
    data = json.loads(manifest.read_text())
    for entry in data["checksums"].values():
        entry["sha256"] = "0" * 64
    manifest.write_text(json.dumps(data))
    result = subprocess.run(
        ["just", "--justfile", str(ROOT / "justfile"),
         "--working-directory", str(tmp_path), "build-db"],
        env={**os.environ, "UV_PROJECT": str(ROOT), "UV_NO_SYNC": "1",
             "PYTHONPATH": str(ROOT / "src"), "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True, text=True, check=False,
    )
    assert result.returncode != 0, result.stdout + result.stderr
    assert "Data loading complete" in result.stdout, result.stdout + result.stderr
    assert "DRIFT" in result.stdout, result.stdout + result.stderr
    assert not (tmp_path / "data/processed/microgrow.duckdb").exists()
    assert not (tmp_path / "data/processed/microgrow.duckdb.wal").exists()


@pytest.fixture
def builder():
    from scripts import build_database
    return build_database


@pytest.fixture
def complete_inputs(tmp_path, monkeypatch):
    minimal_inputs(tmp_path)
    gff = tmp_path / "data/processed/bakta_cmm"
    gff.mkdir(parents=True)
    (gff / "SAMNTEST0001.bakta.gff3").write_text(
        "##gff-version 3\n# Annotated with Bakta\n# Software: v1.9.4\n"
        "##sequence-region SAMNTEST0001.contig1 1 1000\n"
        "SAMNTEST0001.contig1\tBakta\tCDS\t1\t100\t.\t+\t0\t"
        "ID=FIXTURE_1;Name=fixture;locus_tag=FIXTURE_1;product=fixture protein\n"
    )
    (tmp_path / "data/processed/biosample_cache.json").write_text(json.dumps({
        "SAMNTEST0001": {"organism_name": "fixture species", "taxid": "999999", "strain": "T1", "error": None}
    }))
    am1 = tmp_path / "data/processed/bakta_annotations/SAMN02604258"
    am1.mkdir(parents=True)
    (am1 / "SAMN02604258.json").write_text(json.dumps({"features": [{
        "id": "CDS_1", "type": "cds", "sequence": "contig1", "start": 1,
        "stop": 99, "strand": "+", "locus": "FIXTURE_AM1", "gene": None,
        "product": "fixture protein", "db_xrefs": []
    }]}))
    sheets = tmp_path / "data/sheets_cmm"
    sheets.mkdir()
    (sheets / "EXPORT_MANIFEST.json").write_text("{}")
    (sheets / "BER_CMM_Data_for_AI_chemicals_extended.tsv").write_text(
        "chemical_id\tchemical_name\nCHEBI:17234\tglucose\n"
    )
    hooks = tmp_path / "hooks"
    hooks.mkdir()
    marker = tmp_path / "network-attempt"
    (hooks / "sitecustomize.py").write_text(
        "import socket\nfrom pathlib import Path\n"
        f"def forbidden(*args, **kwargs):\n    Path({str(marker)!r}).touch()\n"
        "    raise AssertionError('network forbidden in private-build fixture')\n"
        "socket.getaddrinfo = forbidden\nsocket.socket.connect = forbidden\n"
    )
    monkeypatch.setenv("PYTHONPATH", str(hooks) + os.pathsep + os.environ.get("PYTHONPATH", ""))
    yield tmp_path
    assert not marker.exists(), "a build fixture attempted network access"


def assert_no_candidate_residue(root):
    assert not list((root / "data/processed").glob(".microgrow-build-*"))


def test_all_real_stages_share_one_private_candidate(complete_inputs, builder, monkeypatch):
    root = complete_inputs
    final = root / "data/processed/microgrow.duckdb"
    real_run = builder.run_stage
    seen = []

    def observe(label, command, input_root):
        assert not final.exists(), f"public database appeared before {label}"
        seen.append((label, list(command)))
        real_run(label, command, input_root)

    monkeypatch.setattr(builder, "run_stage", observe)
    builder.build_database(root)
    assert [label for label, _ in seen] == ["media", "kg-pins", "kg", "genomes", "am1", "sheets", "verify"]
    candidates = {
        arg for label, command in seen if label != "kg-pins"
        for arg in command if ".microgrow-build-" in arg and arg.endswith(".duckdb")
    }
    assert len(candidates) == 1
    candidate = candidates.pop()
    for label, command in seen:
        if label != "kg-pins":
            assert candidate in command, label
            assert str(final) not in command, label
    from scripts.verify_db_tables import verify_tables
    assert verify_tables(final).ok
    with duckdb.connect(str(final), read_only=True) as conn:
        assert conn.execute("SELECT count(*) FROM sheet_data").fetchone()[0] == 1
        assert conn.execute("SELECT count(*) FROM genome_annotations WHERE genome_id='SAMN02604258'").fetchone()[0] == 1
    assert not Path(str(final) + ".wal").exists()
    assert_no_candidate_residue(root)


@pytest.mark.parametrize("stage", ["kg", "genomes", "am1", "sheets", "verify"])
def test_mid_stage_failure_stops_without_publication(complete_inputs, builder, monkeypatch, stage):
    root = complete_inputs
    real_run = builder.run_stage
    seen = []

    def fail(label, command, input_root):
        seen.append(label)
        if label == stage:
            raise subprocess.CalledProcessError(73, command)
        real_run(label, command, input_root)

    monkeypatch.setattr(builder, "run_stage", fail)
    with pytest.raises(subprocess.CalledProcessError) as error:
        builder.build_database(root)
    assert error.value.returncode == 73
    assert seen[-1] == stage
    assert not (root / "data/processed/microgrow.duckdb").exists()
    assert not (root / "data/processed/microgrow.duckdb.wal").exists()
    assert_no_candidate_residue(root)


@pytest.mark.parametrize("kind", ["database", "wal", "database-link", "wal-link"])
def test_initial_destination_guard_precedes_every_stage(tmp_path, builder, monkeypatch, kind):
    parent = tmp_path / "data/processed"
    parent.mkdir(parents=True)
    target = parent / ("microgrow.duckdb.wal" if kind.startswith("wal") else "microgrow.duckdb")
    if kind.endswith("link"):
        target.symlink_to(tmp_path / "missing")
    else:
        target.write_bytes(b"retained")
    def forbidden(*args):
        pytest.fail("a loader ran before the destination guard")
    monkeypatch.setattr(builder, "run_stage", forbidden)
    with pytest.raises(FileExistsError, match="already exists"):
        builder.build_database(tmp_path)
    assert target.is_symlink() if kind.endswith("link") else target.read_bytes() == b"retained"
    assert list(parent.iterdir()) == [target]


@pytest.mark.parametrize("kind", ["database", "wal", "database-link", "wal-link"])
def test_destination_created_between_stages_survives(complete_inputs, builder, monkeypatch, kind):
    root = complete_inputs
    final = root / "data/processed/microgrow.duckdb"
    target = Path(str(final) + ".wal") if kind.startswith("wal") else final
    real_run = builder.run_stage

    def race(label, command, input_root):
        real_run(label, command, input_root)
        if label == "media":
            if kind.endswith("link"):
                target.symlink_to(root / "missing-target")
            else:
                target.write_bytes(b"concurrent owner")

    monkeypatch.setattr(builder, "run_stage", race)
    with pytest.raises(FileExistsError, match="already exists"):
        builder.build_database(root)
    assert target.is_symlink() if kind.endswith("link") else target.read_bytes() == b"concurrent owner"
    assert_no_candidate_residue(root)


def test_exclusive_publication_preserves_last_moment_destination(complete_inputs, builder, monkeypatch):
    root = complete_inputs
    final = root / "data/processed/microgrow.duckdb"
    real_link = os.link
    def race(source, destination):
        final.write_bytes(b"concurrent publication")
        real_link(source, destination)
    monkeypatch.setattr(builder.os, "link", race)
    with pytest.raises(FileExistsError):
        builder.build_database(root)
    assert final.read_bytes() == b"concurrent publication"
    assert_no_candidate_residue(root)


@pytest.mark.parametrize("damage", ["empty", "missing", "wal"])
def test_invalid_candidate_is_never_published(complete_inputs, builder, monkeypatch, damage):
    root = complete_inputs
    real_run = builder.run_stage
    def corrupt(label, command, input_root):
        real_run(label, command, input_root)
        if label == "sheets":
            candidate = Path(command[command.index("--database") + 1])
            if damage == "wal":
                Path(str(candidate) + ".wal").write_bytes(b"unclosed writer")
            else:
                with duckdb.connect(str(candidate)) as conn:
                    conn.execute("DELETE FROM genome_annotations" if damage == "empty" else "DROP TABLE genome_annotations")
    monkeypatch.setattr(builder, "run_stage", corrupt)
    with pytest.raises((subprocess.CalledProcessError, ValueError)):
        builder.build_database(root)
    assert not (root / "data/processed/microgrow.duckdb").exists()
    assert_no_candidate_residue(root)


def test_optional_am1_skip_preserves_frozen_sheet_fallback(complete_inputs, builder, monkeypatch):
    """AM1 remains optional while absent local sheets use the approved fallback (#1039)."""
    root = complete_inputs
    (root / "data/processed/bakta_annotations/SAMN02604258/SAMN02604258.json").unlink()
    shutil.rmtree(root / "data/sheets_cmm")
    evidence = Path("provenance/prereg/evidence_v1")
    shutil.copytree(ROOT / evidence / "sheets", root / evidence / "sheets")
    shutil.copy2(ROOT / evidence / "MANIFEST.json", root / evidence / "MANIFEST.json")
    shutil.copytree(ROOT / "provenance/sheets_cmm", root / "provenance/sheets_cmm")
    real_run = builder.run_stage
    seen = []
    def observe(label, command, input_root):
        seen.append(label)
        assert label != "sheet-export", "build must not refresh the live source"
        real_run(label, command, input_root)
    monkeypatch.setattr(builder, "run_stage", observe)
    builder.build_database(root)
    assert seen == ["media", "kg-pins", "kg", "genomes", "sheets", "verify"]
    from scripts.verify_db_tables import verify_tables
    database = root / "data/processed/microgrow.duckdb"
    assert verify_tables(database).ok
    with duckdb.connect(str(database), read_only=True) as conn:
        assert conn.execute("SELECT COUNT(*) FROM genome_annotations WHERE genome_id='SAMN02604258'").fetchone()[0] == 0
        # Sixteen frozen-bundle tabs plus the tracked publications tab; no full texts.
        assert conn.execute("SELECT COUNT(*) FROM sheet_tables").fetchone()[0] == 17
        assert conn.execute("SELECT COUNT(*) FROM sheet_data").fetchone()[0] == 1746
        assert conn.execute("SELECT COUNT(*) FROM sheet_publications").fetchone()[0] == 0
    assert not (root / "data/sheets_cmm").exists()
    assert_no_candidate_residue(root)


@pytest.mark.parametrize("kind", ["regular", "symlink"])
def test_wal_created_at_final_link_refuses_publication(complete_inputs, builder, monkeypatch, kind):
    """An unaware writer cannot create a WAL across the publication barrier (#1098)."""
    root = complete_inputs
    final = root / "data/processed/microgrow.duckdb"
    wal = Path(str(final) + ".wal")
    real_link = builder.os.link

    def intervening_writer(source, destination):
        if kind == "regular":
            wal.write_bytes(b"foreign WAL")
        else:
            wal.symlink_to(root / "foreign-missing")
        real_link(source, destination)

    monkeypatch.setattr(builder.os, "link", intervening_writer)
    with pytest.raises(OSError):
        builder.build_database(root)
    assert not final.exists()
    # A successful reservation prevents the foreign creation; an existing foreign
    # entry is instead preserved, never silently removed during failure cleanup.
    if wal.is_symlink():
        assert wal.readlink() == root / "foreign-missing"
    elif wal.exists():
        assert wal.read_bytes() == b"foreign WAL"
    assert_no_candidate_residue(root)


@pytest.fixture
def publication_paths(tmp_path):
    """Real closed DuckDB for publication-only failure boundaries."""
    candidate = tmp_path / "candidate.duckdb"
    with duckdb.connect(str(candidate)) as connection:
        connection.execute("CREATE TABLE fixture AS SELECT 7 AS sentinel")
    target = tmp_path / "new.duckdb"
    return candidate, target, Path(str(target) + ".wal")


@pytest.mark.parametrize("kind", ["regular", "symlink", "directory"])
def test_publication_reservation_preserves_preexisting_wal(publication_paths, builder, kind):
    candidate, target, wal = publication_paths
    original = candidate.read_bytes()
    if kind == "regular":
        wal.write_bytes(b"foreign WAL")
    elif kind == "symlink":
        wal.symlink_to("missing-foreign")
    else:
        wal.mkdir()
        (wal / "owned-elsewhere").write_bytes(b"foreign content")
    before = unchanged_fields(wal.lstat())
    with pytest.raises(FileExistsError):
        builder._publish_candidate(candidate, target)
    assert not target.exists()
    assert candidate.read_bytes() == original
    assert unchanged_fields(wal.lstat()) == before
    if kind == "regular":
        assert wal.read_bytes() == b"foreign WAL"
    elif kind == "symlink":
        assert wal.readlink() == Path("missing-foreign")
    else:
        assert (wal / "owned-elsewhere").read_bytes() == b"foreign content"


@pytest.mark.parametrize("change", ["file", "symlink", "directory", "contents"])
def test_changed_wal_reservation_fails_and_preserves_foreign_entry(publication_paths, builder, monkeypatch, change):
    candidate, target, wal = publication_paths
    real_link = builder.os.link

    def change_reservation(source, destination):
        assert wal.is_dir() and not wal.is_symlink()
        if change == "contents":
            (wal / "foreign").write_bytes(b"preserved")
        else:
            wal.rmdir()
            if change == "file":
                wal.write_bytes(b"preserved")
            elif change == "symlink":
                wal.symlink_to("foreign-missing")
            else:
                wal.mkdir()
                (wal / "foreign").write_bytes(b"preserved")
        real_link(source, destination)

    monkeypatch.setattr(builder.os, "link", change_reservation)
    with pytest.raises(FileExistsError, match="reservation changed"):
        builder._publish_candidate(candidate, target)
    # Publication may have succeeded before a cleanup failure. Retain the closed
    # database for inspection instead of deleting a potentially opened path.
    assert target.read_bytes() == candidate.read_bytes()
    if change == "file":
        assert wal.read_bytes() == b"preserved"
    elif change == "symlink":
        assert wal.readlink() == Path("foreign-missing")
    else:
        assert (wal / "foreign").read_bytes() == b"preserved"


def test_publication_link_failure_removes_only_unchanged_reservation(publication_paths, builder):
    candidate, target, wal = publication_paths
    target.write_bytes(b"foreign database")
    with pytest.raises(FileExistsError):
        builder._publish_candidate(candidate, target)
    assert target.read_bytes() == b"foreign database"
    assert not wal.exists()


@pytest.mark.parametrize("link_fails", [False, True])
def test_reservation_cleanup_failure_never_reports_success(publication_paths, builder, monkeypatch, capsys, link_fails):
    candidate, target, wal = publication_paths
    real_rmdir = Path.rmdir

    def fail_release(path):
        if path == wal:
            raise PermissionError("reservation release blocked")
        real_rmdir(path)

    monkeypatch.setattr(Path, "rmdir", fail_release)
    if link_fails:
        target.write_bytes(b"foreign database")
        with pytest.raises(FileExistsError):
            builder._publish_candidate(candidate, target)
        assert target.read_bytes() == b"foreign database"
        assert "WAL reservation cleanup failed" in capsys.readouterr().err
    else:
        with pytest.raises(PermissionError, match="release blocked"):
            builder._publish_candidate(candidate, target)
        assert target.read_bytes() == candidate.read_bytes()
    assert wal.is_dir() and list(wal.iterdir()) == []


def test_successful_publication_releases_reservation(publication_paths, builder):
    candidate, target, wal = publication_paths
    builder._publish_candidate(candidate, target)
    assert target.read_bytes() == candidate.read_bytes()
    assert not wal.exists() and not wal.is_symlink()
    with duckdb.connect(str(target), read_only=True) as connection:
        assert connection.execute("SELECT sentinel FROM fixture").fetchone() == (7,)
