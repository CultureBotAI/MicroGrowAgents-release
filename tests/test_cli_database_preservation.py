"""The public loader preserves retained databases and WAL paths (#1024)."""

from pathlib import Path

from click.testing import CliRunner
import duckdb
import pytest

from microgrowagents.cli import cli


@pytest.fixture
def raw_inputs(tmp_path: Path) -> Path:
    """Small real KG inputs make an accidental load succeed, not fail incidentally."""
    raw = tmp_path / "raw"
    kg = raw / "kg_microbe_core"
    kg.mkdir(parents=True)
    (kg / "merged-kg_nodes.tsv").write_text(
        "id\tcategory\tname\n"
        "CHEBI:17234\tbiolink:ChemicalSubstance\tglucose\n"
        "NCBITaxon:1\tbiolink:OrganismTaxon\troot\n"
    )
    (kg / "merged-kg_edges.tsv").write_text(
        "subject\tpredicate\tobject\n"
        "NCBITaxon:1\tbiolink:subclass_of\tNCBITaxon:1\n"
    )
    (raw / "compound_mappings_strict_final.tsv").write_text(
        "original\tmapped\tchebi_id\tbase_molecular_weight\thydration_state\t"
        "base_chebi_id\thydrated_molecular_weight\n"
        "glucose\tCHEBI:17234\tCHEBI:17234\t180.16\tanhydrous\tCHEBI:17234\t180.16\n"
    )
    return raw


def _snapshot(root: Path) -> dict[str, tuple[str, bytes | str]]:
    """Include files, symlinks, and empty directories without following links."""
    result: dict[str, tuple[str, bytes | str]] = {}
    for path in root.rglob("*"):
        relative = path.relative_to(root).as_posix()
        if path.is_symlink():
            result[relative] = ("symlink", str(path.readlink()))
        elif path.is_file():
            result[relative] = ("file", path.read_bytes())
        elif path.is_dir():
            result[relative] = ("directory", "")
    return result


def _retained_database(path: Path) -> None:
    with duckdb.connect(str(path)) as conn:
        conn.execute("CREATE TABLE retained AS SELECT 42 AS value")


@pytest.mark.parametrize("force", [False, True])
@pytest.mark.parametrize("kind", [
    "database", "wal", "database-symlink", "dangling-database-symlink",
    "wal-symlink", "dangling-wal-symlink",
])
def test_load_data_refuses_existing_paths_without_mutation(
    tmp_path: Path, raw_inputs: Path, kind: str, force: bool,
) -> None:
    database = tmp_path / "microgrow.duckdb"
    wal = database.with_suffix(".duckdb.wal")
    if kind == "database":
        _retained_database(database)
    elif kind == "wal":
        wal.write_bytes(b"retained transactions")
    else:
        protected = wal if "wal" in kind else database
        target = tmp_path / "retained-target"
        if not kind.startswith("dangling"):
            if "wal" in kind:
                target.write_bytes(b"retained transactions")
            else:
                _retained_database(target)
        protected.symlink_to(target)
    before = _snapshot(tmp_path)

    args = ["load-data", "--data-dir", str(raw_inputs), "--db-path", str(database)]
    if force:
        args.append("--force")
    result = CliRunner().invoke(cli, args)

    assert _snapshot(tmp_path) == before
    assert result.exit_code == 1, result.output
    assert "already exists" in result.output
    assert "just verify-db" in result.output
    assert "Keep the backup" in result.output


@pytest.mark.parametrize("force", [False, True])
def test_load_data_still_builds_a_fresh_database(
    tmp_path: Path, raw_inputs: Path, force: bool,
) -> None:
    database = tmp_path / "fresh.duckdb"
    args = ["load-data", "--data-dir", str(raw_inputs), "--db-path", str(database)]
    if force:
        args.append("--force")
    result = CliRunner().invoke(cli, args)

    assert result.exit_code == 0, result.output
    with duckdb.connect(str(database), read_only=True) as conn:
        assert conn.execute("SELECT COUNT(*) FROM organisms").fetchone() == (1,)
        assert conn.execute("SELECT COUNT(*) FROM ingredients").fetchone() == (1,)
    assert not database.with_suffix(".duckdb.wal").exists()
