"""Evidence freezes must be independently checkable and preserve literal identifiers (#728)."""

from __future__ import annotations

import csv
import sys
from pathlib import Path

import duckdb
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "prereg"))
import export_mediadive_evidence as export  # noqa: E402

from microgrowagents.analysis.agentic_evidence import freeze_files, verify_bundle  # noqa: E402


def test_freeze_detects_changed_added_and_escaping_files(tmp_path):
    source = tmp_path / "input.csv"
    source.write_text("compound,value\nPQQ,1\n")
    bundle = tmp_path / "bundle"
    freeze_files({"measurements.csv": source}, bundle)
    assert verify_bundle(bundle) == []
    (bundle / "measurements.csv").write_text("compound,value\nPQQ,0\n")
    assert any("checksum" in problem for problem in verify_bundle(bundle))
    (bundle / "extra.csv").write_text("unregistered evidence")
    assert any("unregistered" in problem for problem in verify_bundle(bundle))
    with pytest.raises(FileExistsError):
        freeze_files({"measurements.csv": source}, bundle)
    with pytest.raises(ValueError, match="relative"):
        freeze_files({"../answer.csv": source}, tmp_path / "unsafe")


def test_export_to_temporary_directory_handles_quotes_and_is_repeatable(tmp_path):
    db = tmp_path / "evidence.duckdb"
    with duckdb.connect(str(db)) as connection:
        connection.execute("CREATE TABLE organisms (id VARCHAR, name VARCHAR)")
        connection.execute("CREATE TABLE organism_media (organism_id VARCHAR, media_id VARCHAR)")
        connection.execute("CREATE TABLE ingredients (id VARCHAR, name VARCHAR, chebi_id VARCHAR)")
        connection.execute(
            "CREATE TABLE media (id VARCHAR, name VARCHAR, medium_type VARCHAR, ph_min DOUBLE, ph_max DOUBLE, source VARCHAR, reference VARCHAR)"
        )
        connection.execute(
            "CREATE TABLE media_ingredients (media_id VARCHAR, ingredient_id VARCHAR, amount DOUBLE, unit VARCHAR, grams_per_liter DOUBLE, mmol_per_liter DOUBLE, role VARCHAR)"
        )
        connection.execute("INSERT INTO organisms VALUES ('o', 'Methylorubrum extorquens AM1')")
        connection.execute("INSERT INTO organism_media VALUES ('o', ?)", ["medium'1"])
        connection.execute(
            "INSERT INTO media VALUES (?, 'minimal', 'defined', 6, 7, 'fixture', '')", ["medium'1"]
        )
        connection.execute("INSERT INTO ingredients VALUES ('i', 'methanol', 'CHEBI:17790')")
        connection.execute(
            "INSERT INTO media_ingredients VALUES (?, 'i', 1, 'g/L', 1, NULL, 'carbon')",
            ["medium'1"],
        )
    first = tmp_path / "first"
    second = tmp_path / "second"
    a = export.build(first, db_path=db)
    b = export.build(second, db_path=db)
    assert a == b
    assert a["arms"]["methylotroph"]["n_media"] == 1
    for path in first.glob("*.csv"):
        assert path.read_bytes() == (second / path.name).read_bytes()
    with (first / "mediadive_methylotroph_media.csv").open() as stream:
        assert list(csv.DictReader(stream))[0]["media_id"] == "medium'1"
