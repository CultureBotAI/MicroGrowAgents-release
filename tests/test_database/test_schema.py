"""Test database schema creation."""

import duckdb
import pytest

from microgrowagents.database.schema import create_schema, drop_schema


@pytest.fixture
def test_db(tmp_path):
    """Create test database."""
    db_path = tmp_path / "test.duckdb"
    conn = duckdb.connect(str(db_path))
    yield conn
    conn.close()


def test_create_schema(test_db):
    """Test schema creation."""
    create_schema(test_db)

    # Check that all tables exist
    tables = test_db.execute(
        "SELECT table_name FROM information_schema.tables WHERE table_schema = 'main'"
    ).fetchall()

    table_names = [t[0] for t in tables]

    expected_tables = [
        "media",
        "ingredients",
        "media_ingredients",
        "organisms",
        "organism_media",
        "chemical_properties",
        "ingredient_effects",
    ]

    for table in expected_tables:
        assert table in table_names, f"Table {table} not created"


def test_drop_schema(test_db):
    """Test schema dropping."""
    create_schema(test_db)
    drop_schema(test_db)

    # Check that tables are dropped
    tables = test_db.execute(
        "SELECT table_name FROM information_schema.tables WHERE table_schema = 'main'"
    ).fetchall()

    assert len(tables) == 0, "Tables should be dropped"


def test_schema_indexes(test_db):
    """Test that indexes are created."""
    create_schema(test_db)

    # Check for indexes (DuckDB exposes these via duckdb_indexes(), not
    # information_schema.indexes which it doesn't implement).
    indexes = test_db.execute(
        "SELECT index_name FROM duckdb_indexes() WHERE schema_name = 'main'"
    ).fetchall()

    index_names = [i[0] for i in indexes]

    expected_indexes = [
        "idx_media_name",
        "idx_ingredient_name",
        "idx_media_ing_media",
        "idx_media_ing_ingredient",
    ]

    for index in expected_indexes:
        assert (
            index in index_names
        ), f"Index {index} not created"


class TestLegacyParentSessionFkMigration:
    """#628: a database built before #74 removed the self-referential FK on
    provenance_sessions.parent_session_id still carries that constraint --
    CREATE TABLE IF NOT EXISTS never alters an existing table. Nested agent
    calls persist CHILD-first (the inner end_session() runs before the
    outer session's own row exists), which the legacy constraint forbids,
    so every nested call on such a database hits a foreign key violation on
    its very first INSERT INTO provenance_sessions.
    """

    def _create_legacy_schema(self, conn):
        """Build the provenance tables exactly as they existed before #74,
        self-referential FK included, without touching current schema.py
        (which must no longer be able to produce this constraint)."""
        conn.execute(
            """
            CREATE TABLE provenance_sessions (
                session_id VARCHAR PRIMARY KEY,
                agent_type VARCHAR NOT NULL,
                agent_version VARCHAR,
                query TEXT NOT NULL,
                kwargs JSON,
                user_context JSON,
                start_time TIMESTAMP NOT NULL,
                end_time TIMESTAMP,
                duration_ms INTEGER,
                success BOOLEAN,
                result_summary JSON,
                error_message TEXT,
                python_version VARCHAR,
                dependencies JSON,
                db_path VARCHAR,
                parent_session_id VARCHAR REFERENCES provenance_sessions(session_id),
                depth INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE provenance_events (
                event_id VARCHAR PRIMARY KEY,
                session_id VARCHAR NOT NULL REFERENCES provenance_sessions(session_id),
                event_type VARCHAR NOT NULL,
                event_name VARCHAR NOT NULL,
                timestamp TIMESTAMP NOT NULL,
                sequence_number INTEGER NOT NULL,
                details JSON NOT NULL,
                duration_ms INTEGER,
                related_event_id VARCHAR
            )
            """
        )
        conn.execute("CREATE INDEX idx_prov_sessions_agent ON provenance_sessions(agent_type)")
        conn.execute("CREATE INDEX idx_prov_events_session ON provenance_events(session_id)")

    def test_detects_the_legacy_constraint(self, test_db):
        from microgrowagents.database.schema import _has_legacy_parent_session_fk

        self._create_legacy_schema(test_db)
        assert _has_legacy_parent_session_fk(test_db) is True

    def test_fresh_schema_has_no_legacy_constraint(self, test_db):
        from microgrowagents.database.schema import _has_legacy_parent_session_fk

        create_schema(test_db)
        assert _has_legacy_parent_session_fk(test_db) is False

    def test_migration_preserves_data_and_removes_the_constraint(self, test_db):
        from microgrowagents.database.schema import _has_legacy_parent_session_fk

        self._create_legacy_schema(test_db)
        test_db.execute(
            "INSERT INTO provenance_sessions VALUES "
            "('s1', 'TestAgent', NULL, 'q', NULL, NULL, "
            " '2026-01-01 00:00:00', NULL, NULL, NULL, NULL, NULL, "
            " NULL, NULL, NULL, NULL, 0, CURRENT_TIMESTAMP)"
        )
        test_db.execute(
            "INSERT INTO provenance_events VALUES "
            "('e1', 's1', 'lifecycle', 'agent_start', '2026-01-01 00:00:00', 1, '{}', NULL, NULL)"
        )

        create_schema(test_db)  # must migrate, not raise

        assert _has_legacy_parent_session_fk(test_db) is False
        sessions = test_db.execute("SELECT session_id FROM provenance_sessions").fetchall()
        events = test_db.execute("SELECT event_id, session_id FROM provenance_events").fetchall()
        assert sessions == [("s1",)]
        assert events == [("e1", "s1")]

    def test_migration_is_idempotent(self, test_db):
        self._create_legacy_schema(test_db)
        test_db.execute(
            "INSERT INTO provenance_sessions VALUES "
            "('s1', 'TestAgent', NULL, 'q', NULL, NULL, "
            " '2026-01-01 00:00:00', NULL, NULL, NULL, NULL, NULL, "
            " NULL, NULL, NULL, NULL, 0, CURRENT_TIMESTAMP)"
        )

        create_schema(test_db)
        create_schema(test_db)  # second run must not duplicate or fail

        sessions = test_db.execute("SELECT COUNT(*) FROM provenance_sessions").fetchone()[0]
        assert sessions == 1

    def test_nested_session_persists_without_fk_violation_on_legacy_db(self, tmp_path):
        """End-to-end reproduction of #628's actual symptom: on an
        unmigrated database, ending a session whose parent hasn't ended yet
        (exactly what a nested agent call does) violates the legacy FK on
        its very first INSERT. After create_schema() migrates the database,
        the same sequence must succeed."""
        import duckdb as duckdb_module

        from microgrowagents.provenance.tracker import ProvenanceTracker

        db_path = tmp_path / "legacy.duckdb"
        conn = duckdb_module.connect(str(db_path))
        self._create_legacy_schema(conn)
        conn.close()

        tracker = ProvenanceTracker(
            db_path=db_path, manifest_dir=tmp_path / "manifests", enable_file_based=False
        )
        tracker.start_session("Outer", "outer query", {})
        with pytest.raises(Exception):
            tracker.start_session("Inner", "inner query", {})
            tracker.end_session(success=True)  # inner ends before outer -- the FK violation

        # Migrate, then the identical nested sequence must succeed.
        conn = duckdb_module.connect(str(db_path))
        create_schema(conn)
        conn.close()

        tracker2 = ProvenanceTracker(
            db_path=db_path, manifest_dir=tmp_path / "manifests2", enable_file_based=False
        )
        tracker2.start_session("Outer", "outer query", {})
        tracker2.start_session("Inner", "inner query", {})
        tracker2.end_session(success=True)  # must not raise
        tracker2.end_session(success=True)
