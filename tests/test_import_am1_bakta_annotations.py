"""Tests for import_am1_bakta_annotations.py's db-path override (#672).

Before this fix the script hardcoded its target database to
data/processed/microgrow.duckdb with no way to point it elsewhere. That meant
the AM1 genome (SAMN02604258, M. extorquens AM1, the manuscript's own study
organism) could only ever be loaded into production by hand -- a documented
rebuild (`just build-db`) has no path to it, so a fresh clone's genome tables
silently diverge from production's (discovered via the #435 rebuild-and-compare:
production has 58 genomes / 346,655 annotation rows, a fresh rebuild has 57 /
333,751, and the delta is exactly AM1's 12,904 rows). These tests cover the new
--db-path/--bakta-json overrides that make the script runnable against an
arbitrary database, which is what lets it be wired into `just build-db`.
"""

import json
import subprocess
import sys
from pathlib import Path

import duckdb

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "import_am1_bakta_annotations.py"

sys.path.insert(0, str(REPO_ROOT / "src"))
from microgrowagents.database.schema import create_schema  # noqa: E402


def _make_empty_db(path: Path) -> None:
    conn = duckdb.connect(str(path))
    create_schema(conn)
    conn.close()


def _write_bakta_json(path: Path, n_cds: int = 3) -> None:
    features = []
    for i in range(n_cds):
        features.append({
            "id": f"CDS_{i:05d}",
            "type": "cds",
            "sequence": "contig1",
            "start": 100 + i * 10,
            "stop": 109 + i * 10,
            "strand": "+",
            "locus": f"AM1_{i:05d}",
            "gene": None,
            "product": f"hypothetical protein {i}",
            "db_xrefs": [f"EC:1.1.1.{i}", "GO:0005575"],
        })
    path.write_text(json.dumps({"features": features}))


def test_db_path_override_writes_to_the_requested_database(tmp_path):
    db_path = tmp_path / "scratch.duckdb"
    bakta_json = tmp_path / "SAMN02604258.json"
    _make_empty_db(db_path)
    _write_bakta_json(bakta_json, n_cds=3)

    result = subprocess.run(
        [
            sys.executable, str(SCRIPT),
            "--db-path", str(db_path),
            "--bakta-json", str(bakta_json),
        ],
        cwd=REPO_ROOT, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr

    conn = duckdb.connect(str(db_path), read_only=True)
    n = conn.execute(
        "SELECT COUNT(*) FROM genome_annotations WHERE genome_id = 'SAMN02604258'"
    ).fetchone()[0]
    genome = conn.execute(
        "SELECT organism_name FROM genome_metadata WHERE genome_id = 'SAMN02604258'"
    ).fetchone()
    conn.close()

    assert n == 3
    assert genome == ("Methylorubrum extorquens AM1",)


def test_db_path_override_to_a_missing_file_errors_rather_than_falling_back(tmp_path):
    """A --db-path override that doesn't exist must fail loudly, never silently
    fall back to touching production (data/processed/microgrow.duckdb) -- the
    exact failure mode this fix closes (#672).
    """
    bakta_json = tmp_path / "SAMN02604258.json"
    _write_bakta_json(bakta_json, n_cds=1)

    result = subprocess.run(
        [
            sys.executable, str(SCRIPT),
            "--bakta-json", str(bakta_json),
            "--db-path", str(tmp_path / "does-not-exist.duckdb"),
        ],
        cwd=REPO_ROOT, capture_output=True, text=True,
    )
    assert result.returncode == 1
    assert "not found" in result.stdout.lower() or "not found" in result.stderr.lower()


def test_rerun_is_idempotent_not_additive(tmp_path):
    db_path = tmp_path / "scratch.duckdb"
    bakta_json = tmp_path / "SAMN02604258.json"
    _make_empty_db(db_path)
    _write_bakta_json(bakta_json, n_cds=2)

    for _ in range(2):
        result = subprocess.run(
            [
                sys.executable, str(SCRIPT),
                "--db-path", str(db_path),
                "--bakta-json", str(bakta_json),
            ],
            cwd=REPO_ROOT, capture_output=True, text=True,
        )
        assert result.returncode == 0, result.stderr

    conn = duckdb.connect(str(db_path), read_only=True)
    n = conn.execute(
        "SELECT COUNT(*) FROM genome_annotations WHERE genome_id = 'SAMN02604258'"
    ).fetchone()[0]
    conn.close()
    assert n == 2
