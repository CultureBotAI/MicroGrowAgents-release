"""Index-vs-scan agreement, and the repair (#509).

On production, `WHERE table_id = 'cmm_assays'` returned 0 against 17 real rows while the
same predicate forced to a scan returned 17. The fault is silent by nature -- a wrong index
under-reports, it does not raise -- so the property that matters is that the detector
notices, and notices for the right reason. The first draft of this tool reported a clean
database with zero candidates because it misparsed the catalogue, which is the failure mode
worth pinning hardest.
"""

from __future__ import annotations

import duckdb
import pytest

from scripts import repair_sheet_indexes as repair


class TestIndexColumns:
    """duckdb_indexes().expressions is a STRING that merely looks like a list."""

    def test_the_catalogue_string_form_is_parsed(self):
        assert repair.index_columns("[table_id, entity_type]") == ["table_id", "entity_type"]
        assert repair.index_columns("[entity_id]") == ["entity_id"]

    def test_iterating_the_string_would_have_yielded_characters(self):
        """The bug this replaced: `[str(e) for e in expressions]` over a str.

        Every index then classified as 'not a single-column VARCHAR index', the scan
        reported zero candidates, and a corrupt database looked clean.
        """
        parsed = repair.index_columns("[table_id]")
        assert parsed == ["table_id"]
        assert parsed != list("[table_id]")

    def test_quoted_identifiers_lose_their_quotes(self):
        assert repair.index_columns('["name", "object"]') == ["name", "object"]

    def test_a_real_list_still_works(self):
        assert repair.index_columns(["a", "b"]) == ["a", "b"]

    def test_empty_and_none_are_not_columns(self):
        assert repair.index_columns(None) == []
        assert repair.index_columns("[]") == []


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "t.duckdb"
    con = duckdb.connect(str(path))
    con.execute("CREATE TABLE sheet_data(table_id VARCHAR, n INTEGER)")
    con.execute("INSERT INTO sheet_data VALUES ('cmm_assays', 1), ('cmm_assays', 2), ('other', 3)")
    con.execute("CREATE INDEX idx_sheet_data_table ON sheet_data(table_id)")
    con.execute("CREATE TABLE sheet_empty(entity_id VARCHAR)")
    con.execute("CREATE INDEX idx_sheet_empty_entity ON sheet_empty(entity_id)")
    con.close()
    return path


def test_a_healthy_database_passes_and_finds_its_indexes(db, capsys):
    assert repair.main(["--check", "--db-path", str(db)]) == 0
    out = capsys.readouterr().out
    assert "idx_sheet_data_table" in out, "the catalogue parse must actually find indexes"
    assert "FAULTY" not in out


def test_an_index_on_an_empty_table_is_untested_not_ok(db, capsys):
    """A table with no rows yields no samples, so 'agrees' would claim unearned evidence."""
    repair.main(["--check", "--db-path", str(db)])
    out = capsys.readouterr().out
    assert "untested" in out
    assert "idx_sheet_empty_entity" in out
    assert "NOT exercised" in out


def test_only_restricts_scope(db, capsys):
    assert repair.main(["--check", "--db-path", str(db), "--only", "idx_sheet_data_table"]) == 0
    out = capsys.readouterr().out
    assert "idx_sheet_data_table" in out
    assert "idx_sheet_empty_entity" not in out


def test_only_with_an_unknown_index_is_an_error_not_a_silent_pass(db, capsys):
    """Canarying a production repair on a mistyped name must not report success."""
    assert repair.main(["--check", "--db-path", str(db), "--only", "nope"]) == 2
    assert "no such index in scope" in capsys.readouterr().out


def test_a_missing_database_fails_the_check_rather_than_passing_it(tmp_path):
    absent = tmp_path / "gone.duckdb"
    assert repair.main(["--check", "--db-path", str(absent)]) == 1


def test_a_fault_fails_check_and_repair_rebuilds_it(db, monkeypatch, capsys):
    """The real corruption cannot be synthesised, so the fault is injected at the probe."""
    calls = {"n": 0}
    real = repair.disagrees

    def flaky(con, table, column, sample_size=repair.SAMPLE_SIZE):
        calls["n"] += 1
        if calls["n"] == 1:  # first look: broken
            return [("cmm_assays", 0, 2)], 1
        return real(con, table, column, sample_size)  # after the rebuild: whatever is true

    monkeypatch.setattr(repair, "disagrees", flaky)
    assert repair.main(["--check", "--db-path", str(db), "--only", "idx_sheet_data_table"]) == 1
    assert "FAULTY" in capsys.readouterr().out

    calls["n"] = 0
    assert repair.main(["--repair", "--db-path", str(db), "--only", "idx_sheet_data_table"]) == 0
    out = capsys.readouterr().out
    assert "rebuilt idx_sheet_data_table" in out
    assert "index and scan now agree" in out

    # The rebuild must leave the index present, not merely dropped.
    con = duckdb.connect(str(db), read_only=True)
    try:
        names = [r[0] for r in con.execute("SELECT index_name FROM duckdb_indexes()").fetchall()]
        assert "idx_sheet_data_table" in names
        assert con.execute("SELECT count(*) FROM sheet_data").fetchone()[0] == 3
    finally:
        con.close()


def test_an_index_this_tool_cannot_test_is_reported_not_hidden(tmp_path, capsys):
    """An index out of scope is not an index that was cleared.

    The tool's own first bug was silently finding nothing. Anything it declines to test
    has to appear in the output, or a clean report overstates what was checked.
    """
    path = tmp_path / "typed.duckdb"
    con = duckdb.connect(str(path))
    con.execute("CREATE TABLE sheet_num(n INTEGER)")
    con.execute("CREATE INDEX idx_sheet_num_n ON sheet_num(n)")
    con.close()
    assert repair.main(["--check", "--db-path", str(path)]) == 0
    out = capsys.readouterr().out
    assert "skipped" in out
    assert "idx_sheet_num_n" in out
    assert "not VARCHAR" in out


def test_sample_size_is_adjustable(db, capsys):
    assert repair.main(["--check", "--db-path", str(db), "--sample-size", "1"]) == 0


def test_check_is_read_only(db):
    """--check must never open the database for writing."""
    opened = {}
    real_connect = duckdb.connect

    def spy(path, *a, **kw):
        opened["read_only"] = kw.get("read_only")
        return real_connect(path, *a, **kw)

    duckdb.connect = spy
    try:
        repair.main(["--check", "--db-path", str(db)])
    finally:
        duckdb.connect = real_connect
    assert opened["read_only"] is True
