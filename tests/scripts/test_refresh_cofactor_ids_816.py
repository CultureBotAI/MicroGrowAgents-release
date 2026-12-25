"""#816: refresh legacy IDs without losing the original table or its provenance."""

import csv
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from scripts import validate_enhance_cofactors_metals as cofactors


def _write_table(path: Path, rows: list[dict[str, str]]) -> None:
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["cofactor_id", "chebi_id", "note"], delimiter="\t")
        writer.writeheader()
        writer.writerows(rows)


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def test_refresh_changes_only_ids_and_records_the_sources(tmp_path: Path):
    source, output = tmp_path / "old.tsv", tmp_path / "refreshed.tsv"
    rows = [
        {"cofactor_id": "molybdenum_cofactor", "chebi_id": "CHEBI:25374", "note": "retain\ttabs\nand µM"},
        {"cofactor_id": "iron_ion", "chebi_id": "CHEBI:18248", "note": "unchanged"},
    ]
    _write_table(source, rows)
    before = source.read_bytes()
    report = cofactors.refresh_chebi_ids(source, output)
    assert source.read_bytes() == before
    expected = [dict(row) for row in rows]
    expected[0]["chebi_id"] = "CHEBI:21437"
    assert _rows(output) == expected
    assert report["changes"] == [{"cofactor_id": "molybdenum_cofactor", "old_chebi_id": "CHEBI:25374", "new_chebi_id": "CHEBI:21437"}]
    assert report["input_sha256"] == hashlib.sha256(before).hexdigest()
    assert report["output_sha256"] == hashlib.sha256(output.read_bytes()).hexdigest()
    assert report["hierarchy_sha256"] == hashlib.sha256(Path(report["hierarchy_path"]).read_bytes()).hexdigest()
    assert json.loads(output.with_suffix(".tsv.provenance.json").read_text()) == report
    second = tmp_path / "again.tsv"
    repeated = cofactors.refresh_chebi_ids(output, second)
    assert repeated["changes"] == []
    assert second.read_bytes() == output.read_bytes()


@pytest.mark.parametrize("bad_input", ["unknown", "duplicate", "empty", "missing_column", "unterminated_quote"])
def test_invalid_tables_fail_before_any_output_is_written(tmp_path: Path, bad_input: str):
    source, output = tmp_path / "old.tsv", tmp_path / "refreshed.tsv"
    row = {"cofactor_id": "iron_ion", "chebi_id": "CHEBI:18248", "note": "original"}
    rows = [row]
    if bad_input == "unknown":
        row["cofactor_id"] = "unknown_cofactor"
    elif bad_input == "duplicate":
        rows.append(dict(row))
    elif bad_input == "empty":
        rows = []
    _write_table(source, rows)
    if bad_input == "missing_column":
        source.write_text("cofactor_id\tnote\niron_ion\toriginal\n")
    elif bad_input == "unterminated_quote":
        source.write_text('cofactor_id\tchebi_id\tnote\niron_ion\tCHEBI:18248\t"unterminated\n')
    before = source.read_bytes()
    with pytest.raises(ValueError):
        cofactors.refresh_chebi_ids(source, output)
    assert source.read_bytes() == before
    assert not output.exists() and not output.with_suffix(".tsv.provenance.json").exists()


@pytest.mark.parametrize("occupied", ["output", "report", "input"])
def test_refresh_never_overwrites_an_existing_file(tmp_path: Path, occupied: str):
    source, output = tmp_path / "old.tsv", tmp_path / "refreshed.tsv"
    _write_table(source, [{"cofactor_id": "iron_ion", "chebi_id": "CHEBI:18248", "note": "original"}])
    target = output if occupied == "output" else output.with_suffix(".tsv.provenance.json")
    if occupied == "input":
        output = target = source
    else:
        target.write_bytes(b"valuable existing file")
    before = target.read_bytes()
    with pytest.raises((ValueError, FileExistsError)):
        cofactors.refresh_chebi_ids(source, output)
    assert target.read_bytes() == before
    if occupied == "report":
        assert not output.exists()


def test_refresh_cli_uses_the_maintained_hierarchy_outside_the_repo(tmp_path: Path):
    source, output = tmp_path / "old.tsv", tmp_path / "refreshed.tsv"
    _write_table(source, [{"cofactor_id": "tungsten_ion", "chebi_id": "CHEBI:30154", "note": "original"}])
    result = subprocess.run(
        [sys.executable, str(Path(cofactors.__file__).resolve()), "--refresh-chebi-ids", str(source), str(output)],
        cwd=tmp_path, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    assert _rows(output)[0]["chebi_id"] == "CHEBI:27998"
    assert "1" in result.stdout and "updated" in result.stdout
