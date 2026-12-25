"""`just build-db` must end with a verdict, not an exit-0 shrug (#443 DONE-WHEN 3).

The recurring defect class: a loader exists, populates a table the analyses
query, and no documented command runs it — so a fresh clone gets a silently
partial database and every entry point reports success over missing tables.
The verifier is the loud back-stop: after a build, every REQUIRED table must
exist and be non-empty, and the optional tiers are reported by name with the
loader + input that would populate them, never gated.
"""

from __future__ import annotations

import sys
from pathlib import Path

import duckdb
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from verify_db_tables import (  # noqa: E402
    OPTIONAL_TABLES,
    REQUIRED_TABLES,
    verify_tables,
)
from microgrowagents.database.schema import create_schema  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture()
def full_db(tmp_path):
    """A schema-complete DB with one row in every required table."""
    db = tmp_path / "t.duckdb"
    conn = duckdb.connect(str(db))
    create_schema(conn)
    for table in REQUIRED_TABLES:
        cols = conn.execute(
            "SELECT column_name, data_type FROM information_schema.columns "
            "WHERE table_name = ? ORDER BY ordinal_position",
            [table],
        ).fetchall()
        assert cols, f"schema does not define required table {table}"
        names = ", ".join(f'"{c}"' for c, _ in cols)

        def literal(dtype: str) -> str:
            if "TIMESTAMP" in dtype or "DATE" in dtype:
                return "now()"
            if "BOOLEAN" in dtype:
                return "true"
            if any(k in dtype for k in ("INT", "DOUBLE", "FLOAT", "DECIMAL")):
                return "1"
            return "'x'"

        values = ", ".join(literal(t) for _, t in cols)
        conn.execute(f'INSERT INTO "{table}" ({names}) VALUES ({values})')
    conn.close()
    return db


def test_passes_when_every_required_table_is_populated(full_db):
    report = verify_tables(full_db)
    assert report.ok, report.render()


def test_fails_loudly_on_an_empty_required_table(full_db):
    conn = duckdb.connect(str(full_db))
    conn.execute(f'DELETE FROM "{REQUIRED_TABLES[0]}"')
    conn.close()
    report = verify_tables(full_db)
    assert not report.ok
    assert REQUIRED_TABLES[0] in report.render()


def test_fails_loudly_on_a_missing_required_table(full_db):
    conn = duckdb.connect(str(full_db))
    conn.execute(f'DROP TABLE "{REQUIRED_TABLES[-1]}"')
    conn.close()
    report = verify_tables(full_db)
    assert not report.ok
    assert REQUIRED_TABLES[-1] in report.render()


def test_an_empty_optional_table_does_not_fail_but_is_named(full_db):
    """Optional tiers report by name — silent absence is the defect class."""
    report = verify_tables(full_db)
    assert report.ok
    rendered = report.render()
    for table in OPTIONAL_TABLES:
        assert table in rendered, f"optional table {table} not reported"


def test_every_required_table_exists_in_the_schema():
    """The spec must not drift from schema.py — a renamed table should fail
    HERE, not as a false 'missing table' verdict on someone's fresh build."""
    conn = duckdb.connect(":memory:")
    create_schema(conn)
    tables = {
        t for (t,) in conn.execute(
            "SELECT table_name FROM information_schema.tables"
        ).fetchall()
    }
    conn.close()
    # REQUIRED only: optional tables may be created by their own migration
    # scripts or exist solely in the legacy production DB — the verifier
    # reports those as MISSING without gating. This test found one of each
    # kind on first run (mediadive_media: populated in production, created by
    # nothing in the tree).
    missing = [t for t in REQUIRED_TABLES if t not in tables]
    assert not missing, f"spec names tables the schema does not create: {missing}"


def test_optional_tables_carry_their_loader_and_input():
    """DONE-WHEN 1 (#443): 'documented as optional WITH its required input
    named' — the how-to-populate note is part of the contract, not garnish."""
    for table, note in OPTIONAL_TABLES.items():
        assert note and len(note) > 10, f"{table}: no loader/input documented"
