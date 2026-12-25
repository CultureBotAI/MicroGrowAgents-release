"""The data gates must skip what needs a resource, not whole directories (#215).

WHY THIS EXISTS. `_GATES` used to map five DIRECTORY prefixes — `tests/test_agents/`,
`tests/test_skills/`, `tests/skills/`, `tests/integration/`, `tests/agents/` — to the
DuckDB sentinel. So in CI, where the database is absent, every module under them skipped
because of WHERE IT LIVED rather than what it needed.

Measured 2026-08-05 by hiding the database and disabling the gate: of the 59 modules under
those prefixes, **931 tests passed** and failures appeared in only **13**. So 46 modules —
schema review, the skill framework, the parallel executor, LinkML validation, MaxPro
design — were skipped in CI while being perfectly runnable there. Green CI meant less than
it appeared to.

These tests pin the shape of the fix, not the exact membership: the list will change as
modules come and go, but a broad directory gate on the database must not come back.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.conftest import _GATES, _DB

REPO = Path(__file__).resolve().parents[1]

#: Prefixes that must never again be gated wholesale on the database.
_BROAD = (
    "tests/test_agents/",
    "tests/test_skills/",
    "tests/skills/",
    "tests/integration/",
    "tests/agents/",
)


def test_no_directory_is_gated_wholesale_on_the_database() -> None:
    """A directory prefix gated on the DB skips modules that never touch it."""
    offenders = [substr for substr, sentinel in _GATES if sentinel == _DB and substr in _BROAD]
    assert not offenders, (
        f"these directory prefixes are gated on the database: {offenders}. "
        "That skips every module beneath them, including ones that never open it — "
        "931 such tests were measured passing without the database. Gate the specific "
        "modules that need it instead."
    )


def test_database_gates_name_modules_not_directories() -> None:
    """Every DB gate must identify a module, so its necessity is checkable.

    A gate naming a directory cannot be justified or refuted — you cannot ask "does this
    directory need the database?" and get an answer. A gate naming a module can be tested
    by hiding the resource and running it, which is how the 13 real ones were found.
    """
    vague = [
        substr
        for substr, sentinel in _GATES
        if sentinel == _DB and substr.endswith("/")
    ]
    assert not vague, f"database gates that name a directory rather than a module: {vague}"


@pytest.mark.parametrize("substr,sentinel", _GATES)
def test_every_gate_matches_something_that_exists(substr: str, sentinel: str) -> None:
    """A gate whose path matches nothing is inert and silently protects nothing.

    Same failure as a stale `--ignore` entry (#216): nothing errors, the gate simply
    stops applying, and the only symptom is a test that starts running — or failing — in
    an environment nobody expected.
    """
    matches = [
        p
        for p in REPO.joinpath("tests").rglob("test_*.py")
        if substr in str(p.relative_to(REPO)).replace("\\", "/")
    ]
    assert matches, (
        f"gate {substr!r} (sentinel {sentinel}) matches no test module. "
        "It was probably renamed; the gate is now inert."
    )


def test_database_gate_does_not_create_a_missing_database(tmp_path: Path) -> None:
    """#983: checking availability must not create the sentinel it checks."""
    from tests import conftest

    database = tmp_path / "missing.duckdb"
    reason = conftest.database_skip_reason(database, ("genome_metadata",))
    assert reason is not None and str(database) in reason
    assert not database.exists()


def test_analogy_fixture_module_is_collected_without_embedding_cache(tmp_path: Path) -> None:
    """#1111: one ambient-path case must not suppress the synthetic NPZ cases."""
    from tests import conftest

    cache = tmp_path / "data/cache/embeddings/combined_ingredients.npz"
    assert not cache.exists()
    module = tmp_path / "tests/test_agents/test_analogy_reasoning_agent.py"
    assert conftest.item_data_skip_reason(str(module), tmp_path) is None
    assert not cache.exists()


def test_database_gate_rejects_a_real_empty_stub(tmp_path: Path) -> None:
    """#983: file existence cannot stand in for the tables a test consumes."""
    import duckdb
    from tests import conftest

    database = tmp_path / "stub.duckdb"
    duckdb.connect(str(database)).close()
    original = database.read_bytes()
    reason = conftest.database_skip_reason(database, ("genome_metadata", "genome_annotations"))
    assert reason is not None
    assert "genome_metadata" in reason and "genome_annotations" in reason
    assert database.read_bytes() == original


def test_database_gate_checks_only_the_requested_tables(tmp_path: Path) -> None:
    """#983: a minimal usable database need not have unrelated capabilities."""
    import duckdb
    from tests import conftest

    database = tmp_path / "partial.duckdb"
    with duckdb.connect(str(database)) as conn:
        conn.execute("CREATE TABLE genome_metadata AS SELECT 'genome' AS genome_id")
    original = database.read_bytes()
    assert conftest.database_skip_reason(database, ("genome_metadata",)) is None
    reason = conftest.database_skip_reason(database, ("genome_metadata", "genome_annotations"))
    assert reason is not None and "genome_annotations" in reason
    assert database.read_bytes() == original


def test_database_gate_reports_unreadable_file(tmp_path: Path) -> None:
    """#1031: a partial download must not abort unrelated test collection."""
    from tests import conftest

    database = tmp_path / "zero.duckdb"
    database.touch()
    reason = conftest.database_skip_reason(database, ("genome_metadata",))
    assert reason is not None and str(database) in reason
    assert "unreadable" in reason and "IOException" in reason
    assert database.read_bytes() == b""


def test_database_gate_reports_another_process_lock(tmp_path: Path) -> None:
    """#1031: a real writer lock becomes a local skip, never INTERNALERROR."""
    import subprocess
    import sys
    from tests import conftest

    database = tmp_path / "locked.duckdb"
    writer = subprocess.Popen(
        [sys.executable, "-c",
         "import duckdb,sys; c=duckdb.connect(sys.argv[1]); "
         "print('locked', flush=True); sys.stdin.read(); c.close()", str(database)],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    try:
        assert writer.stdout is not None
        assert writer.stdout.readline().strip() == "locked"
        reason = conftest.database_skip_reason(database, ("genome_metadata",))
        assert reason is not None and str(database) in reason
        assert "unreadable" in reason and "lock" in reason.lower()
    finally:
        writer.communicate(timeout=10)
    assert writer.returncode == 0


def test_schema_only_database_skips_every_data_dependent_module(tmp_path: Path) -> None:
    """#1031: table creation alone does not mean source data was loaded."""
    import duckdb
    from microgrowagents.database.schema import create_schema
    from tests import conftest

    database = tmp_path / "schema.duckdb"
    with duckdb.connect(str(database)) as connection:
        create_schema(connection)
    for module, tables in conftest._DATABASE_TABLES.items():
        if tables == ("provenance_sessions",):
            # Runtime tables may legitimately start empty.
            continue
        reason = conftest.database_skip_reason(database, tables)
        assert reason is not None, module
        assert "empty" in reason or "missing" in reason, (module, reason)
    assert conftest.database_skip_reason(database, ("provenance_sessions",)) is None


def test_collection_hook_rejects_stub_at_supplied_root(tmp_path: Path, monkeypatch) -> None:
    """#983/#1031: reverting the hook to file existence must fail this test."""
    import duckdb
    from tests import conftest

    database = tmp_path / conftest._DB
    database.parent.mkdir(parents=True)
    duckdb.connect(str(database)).close()
    monkeypatch.setattr(conftest, "ROOT", tmp_path)

    class CollectedItem:
        fspath = tmp_path / "tests/test_genome_integration.py"

        def __init__(self):
            self.markers = []

        def add_marker(self, marker):
            self.markers.append(marker)

    item = CollectedItem()
    conftest.pytest_collection_modifyitems(None, [item])
    assert len(item.markers) == 1
    assert "missing" in item.markers[0].kwargs["reason"]
    reason = conftest.item_data_skip_reason(str(item.fspath), tmp_path)
    assert reason == item.markers[0].kwargs["reason"]


def test_database_gate_configuration_is_complete() -> None:
    """#1031: adding a gate must never leave a silent missing requirement."""
    from tests import conftest

    assert set(conftest._DATABASE_TABLES) == {
        module for module, sentinel in conftest._GATES if sentinel == conftest._DB
    }


def test_database_gate_reports_missing_configuration(tmp_path: Path, monkeypatch) -> None:
    """#1031: configuration mistakes should name the missing module entry."""
    from tests import conftest

    module = "tests/test_genome_integration"
    monkeypatch.delitem(conftest._DATABASE_TABLES, module)
    with pytest.raises(ValueError, match="_DATABASE_TABLES.*test_genome_integration"):
        conftest.item_data_skip_reason(module + ".py", tmp_path)


@pytest.mark.parametrize("module", [
    "tests/test_agents/test_media_formulation_agent_validation.py",
    "tests/test_reconcile_agent.py",
    "tests/test_reconcile_agent_predictions.py",
])
def test_fixture_only_modules_run_without_a_database(tmp_path: Path, module: str) -> None:
    """#1031 F19: placeholder and mocked consumers must run in a fresh clone."""
    from tests import conftest

    assert conftest.item_data_skip_reason(str(tmp_path / module), tmp_path) is None
    assert not (tmp_path / conftest._DB).exists()


@pytest.mark.parametrize("module,tables", [
    (
        "tests/test_agents/test_ingredient_cooccurrence_agent.py",
        ("ingredients", "media_ingredients", "kg_nodes", "kg_edges"),
    ),
    (
        "tests/test_skills/test_analyze_cooccurrence.py",
        ("ingredients", "media_ingredients", "kg_nodes", "kg_edges"),
    ),
    (
        "tests/test_agents/test_media_formulation_agent.py",
        ("ingredients", "media_ingredients", "kg_nodes", "kg_edges"),
    ),
    (
        "tests/test_agents/test_transporter_agent.py",
        ("genome_annotations",),
    ),
    (
        "tests/test_genome_integration.py",
        ("genome_metadata", "genome_annotations"),
    ),
    (
        "tests/test_utils/test_kg_validation_with_evidence.py",
        ("genome_metadata", "genome_annotations"),
    ),
])
def test_gate_accepts_only_the_consumers_required_tables(
    tmp_path: Path, module: str, tables: tuple[str, ...],
) -> None:
    """#1031 F19: unrelated media catalogs or graph tables cannot suppress coverage."""
    import duckdb
    from tests import conftest

    database = tmp_path / conftest._DB
    database.parent.mkdir(parents=True)
    with duckdb.connect(str(database)) as connection:
        for table in tables:
            connection.execute(f'CREATE TABLE "{table}" AS SELECT 1 AS fixture_row')
    assert conftest.item_data_skip_reason(str(tmp_path / module), tmp_path) is None


def test_recommendation_gate_requires_organism_lookup(tmp_path: Path) -> None:
    """#1031 F20: recommendation lookup fails even when graph and MediaDive exist."""
    import duckdb
    from tests import conftest

    database = tmp_path / conftest._DB
    database.parent.mkdir(parents=True)
    with duckdb.connect(str(database)) as connection:
        for table in ("kg_nodes", "kg_edges", "mediadive_media"):
            connection.execute(f'CREATE TABLE "{table}" AS SELECT 1 AS fixture_row')
    module = str(tmp_path / "tests/test_skills/test_recommend_media_validation.py")
    reason = conftest.item_data_skip_reason(module, tmp_path)
    assert reason is not None and "missing" in reason and "genome_metadata" in reason
    with duckdb.connect(str(database)) as connection:
        connection.execute('CREATE TABLE genome_metadata AS SELECT 1 AS fixture_row')
    assert conftest.item_data_skip_reason(module, tmp_path) is None
