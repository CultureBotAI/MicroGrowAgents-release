"""Isolation regressions required by organism-scoped project execution."""

from importlib.metadata import version
from pathlib import Path

import duckdb
import pytest

from microgrowagents.agents.genome_function_agent import GenomeFunctionAgent
from microgrowagents.database.schema import create_schema
from microgrowagents.provenance.tracker import ProvenanceTracker
from microgrowagents.skills.core.genome.analyze_genome import AnalyzeGenomeSkill


@pytest.fixture
def genomes(tmp_path: Path) -> Path:
    path = tmp_path / "genomes.duckdb"
    with duckdb.connect(str(path)) as conn:
        create_schema(conn)
        for genome_id, name in (
            ("SAMN000001", "Example bacterium"),
            ("SAMEA000002", "Example bacterium"),
            ("SAMD000003", "Distinct bacterium"),
            ("local.v2", "Local bacterium"),
        ):
            conn.execute(
                "INSERT INTO genome_metadata (genome_id, organism_name) VALUES (?, ?)",
                [genome_id, name],
            )
            conn.execute(
                "INSERT INTO genome_annotations "
                "(genome_id, feature_id, feature_type, ec_numbers) VALUES (?, ?, 'CDS', ?)",
                [genome_id, genome_id + "_gene", "1.1.1.1"],
            )
    return path


@pytest.mark.parametrize("genome_id", ["SAMN000001", "SAMEA000002", "SAMD000003", "local.v2"])
def test_exact_genome_identity_limits_rows(genomes: Path, genome_id: str) -> None:
    result = GenomeFunctionAgent(genomes).execute(
        "find enzymes", organism=genome_id, ec_number="1.1.1.1",
    )
    assert result["success"], result
    assert [row["genome_id"] for row in result["data"]["enzymes"]] == [genome_id]


@pytest.mark.parametrize("name", ["not present", "SAMNmissing", "Example bacterium", "%"])
def test_unresolved_or_ambiguous_genome_never_broadens_query(genomes: Path, name: str) -> None:
    result = GenomeFunctionAgent(genomes).execute(
        "find enzymes", organism=name, ec_number="1.1.1.1",
    )
    assert not result["success"], "Unresolved identity must not return cross-genome results"
    assert "data" not in result


def test_skill_preflight_uses_selected_database(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    valid = tmp_path / "case_a.duckdb"
    with duckdb.connect(str(valid)) as conn:
        create_schema(conn)
    skill = AnalyzeGenomeSkill(db_path=valid)
    assert skill._validate_database()
    assert Path(skill._db_handler.db_path).resolve() == valid.resolve()
    skill._db_handler.close()
    missing = AnalyzeGenomeSkill(db_path=tmp_path / "case_b.duckdb")
    assert not missing._validate_database()
    assert not (tmp_path / "case_b.duckdb").exists()
    assert not (tmp_path / "data").exists()


def test_strict_provenance_captures_installed_dependencies(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("MGA_STRICT_FAILURES", "1")
    db = tmp_path / "case.duckdb"
    with duckdb.connect(str(db)) as conn:
        create_schema(conn)
    tracker = ProvenanceTracker(db, tmp_path / "manifests", enable_file_based=False)
    session = tracker.start_session("IsolationTest", "capture environment", {})
    tracker.end_session(success=True)
    with duckdb.connect(str(db), read_only=True) as conn:
        record = conn.execute(
            "SELECT dependencies, success FROM provenance_sessions WHERE session_id = ?",
            [session],
        ).fetchone()
    import json
    assert record is not None and record[1] is True
    assert json.loads(record[0])["duckdb"] == version("duckdb")
    assert (tmp_path / "manifests" / f"{session}.json").is_file()
