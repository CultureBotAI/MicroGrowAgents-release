"""
Tests for DatabaseHandler.
"""

import tempfile
from pathlib import Path
from microgrowagents.skills.db_handler import DatabaseHandler


class TestDatabaseHandler:
    """Tests for DatabaseHandler."""

    def test_init_default_path(self):
        """Test initialization with default path."""
        handler = DatabaseHandler()
        assert handler.db_path == "data/processed/microgrow.duckdb"

    def test_init_custom_path(self):
        """Test initialization with custom path."""
        custom_path = "/tmp/test.duckdb"
        handler = DatabaseHandler(db_path=custom_path)
        assert handler.db_path == custom_path

    def test_validate_missing_database(self):
        """Test validation with missing database."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = f"{tmpdir}/test.duckdb"
            handler = DatabaseHandler(db_path=db_path)

            # Validation should fail (no data to initialize from)
            result = handler.validate()
            # Result depends on whether data/raw/ exists
            assert isinstance(result, bool)

    def test_get_connection_creates_db(self):
        """Test that get_connection creates database file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = f"{tmpdir}/test.duckdb"
            handler = DatabaseHandler(db_path=db_path)

            conn = handler.get_connection()
            assert conn is not None

            # Database file should exist
            assert Path(db_path).exists()

            handler.close()

    def test_get_connection_reuses_connection(self):
        """Test that get_connection reuses existing connection."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = f"{tmpdir}/test.duckdb"
            handler = DatabaseHandler(db_path=db_path)

            conn1 = handler.get_connection()
            conn2 = handler.get_connection()

            assert conn1 is conn2

            handler.close()

    def test_close(self):
        """Test closing connection."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = f"{tmpdir}/test.duckdb"
            handler = DatabaseHandler(db_path=db_path)

            handler.get_connection()
            assert handler._connection is not None

            handler.close()
            assert handler._connection is None

    def test_required_tables_defined(self):
        """Test that required tables are defined."""
        assert len(DatabaseHandler.REQUIRED_TABLES) > 0
        assert "kg_nodes" in DatabaseHandler.REQUIRED_TABLES
        assert "kg_edges" in DatabaseHandler.REQUIRED_TABLES
        assert "media" in DatabaseHandler.REQUIRED_TABLES


class TestValidatorDoesNotWrite:
    """#443 instance 5: _initialize_database was a second, independent KG
    writer — positional COPY from data/raw/ (not data/raw/kg_microbe_core/),
    unchunked, failures swallowed to False, partial DBs left behind. A
    VALIDATOR must not write; the one build path is `just build-db`."""

    def test_validate_missing_db_does_not_create_or_write(self, tmp_path, monkeypatch, capsys):
        import pandas as pd

        # Plant decoy TSVs at the path the old writer COPYed from: if any
        # writer survives, it now has data to load and the assertions catch it.
        monkeypatch.chdir(tmp_path)
        raw = tmp_path / "data" / "raw"
        raw.mkdir(parents=True)
        pd.DataFrame({"id": ["A"], "category": ["c"], "name": ["n"]}).to_csv(
            raw / "merged-kg_nodes.tsv", sep="\t", index=False)
        pd.DataFrame({"subject": ["A"], "predicate": ["p"], "object": ["A"]}).to_csv(
            raw / "merged-kg_edges.tsv", sep="\t", index=False)

        db_path = tmp_path / "db" / "test.duckdb"
        handler = DatabaseHandler(db_path=str(db_path))
        result = handler.validate()
        handler.close()

        assert result is False, "a missing DB must fail validation, not be built"
        assert not db_path.exists(), "the validator wrote a database (#443 inst. 5)"
        out = capsys.readouterr().out
        assert "just build-db" in out, "the failure must direct to the one build path"
        # #973: downloading already installs the prebuilt database.
        assert "just verify-db" in out
        assert "microgrow.duckdb.wal" in out
        # #1021: the refreshed snapshot must pass all required-table checks.
        assert "expected FAIL" not in out
        assert "2026-05-13" not in out
        assert "move" in out and "aside" in out
        assert "then `just build-db`" not in out

    def test_validate_partial_db_does_not_write(self, tmp_path, monkeypatch, capsys):
        """A DB missing required tables used to trigger the same auto-write."""
        import duckdb as _duckdb

        monkeypatch.chdir(tmp_path)
        db_path = tmp_path / "partial.duckdb"
        conn = _duckdb.connect(str(db_path))
        conn.execute("CREATE TABLE unrelated (x INTEGER)")
        conn.close()
        before = db_path.stat().st_size

        handler = DatabaseHandler(db_path=str(db_path))
        result = handler.validate()
        handler.close()

        assert result is False
        assert "just build-db" in capsys.readouterr().out
        assert db_path.stat().st_size == before, "validator mutated a partial DB"
