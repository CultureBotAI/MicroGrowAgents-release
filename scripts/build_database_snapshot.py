"""Build a clean prebuilt-DB snapshot from a FROZEN COPY of production (DuckDB 1.4.3).

The source is attached READ_ONLY; the destination must not exist. The destination is a brand-new
file into which excluded tables' rows are never written, so no residue of them can sit in free
blocks (DROP/DELETE + CHECKPOINT/VACUUM on a copy leaves the bytes behind -- demonstrated on a
toy DB in this audit).

    uv run python scripts/build_database_snapshot.py SOURCE SNAPSHOT TEMPDIR
"""

from __future__ import annotations

import argparse
import hashlib
import os
import stat
import tempfile
import time
from pathlib import Path

import duckdb

from microgrowagents.database.sheet_sources import DISTRIBUTED_SHEET_FILES

# This publication distributes one audited state, not arbitrary future database contents.
FROZEN_SOURCE_SHA256 = "6e174600d34ef15c68f7c8ef68ec6e7eb3f661ff606dddae77967edb9707c763"

#: Tables whose SCHEMA is kept (created empty, with constraints/indexes/defaults) but whose ROWS
#: are not copied. The approved sheet tabs (DISTRIBUTED_SHEET_FILES: the sixteen frozen-bundle
#: tabs plus the publications tab's bibliographic metadata) are copied separately below.
EXCLUDE_ROWS: dict[str, str] = {
    # publication full texts loaded from data/sheets_cmm/publications/ (publisher PDFs as markdown)
    "sheet_publications": "BER-CMM publication corpus (#508 follow-up)",
    "sheet_publication_references": "derived from sheet_publications",
    # runtime agent write-path (#74): maintainer/test session logs incl. absolute local paths
    "provenance_sessions": "runtime write-path (#74)",
    "provenance_events": "runtime write-path (#74)",
    "provenance_tool_calls": "runtime write-path (#74)",
    "provenance_decisions": "runtime write-path (#74)",
    "provenance_transformations": "runtime write-path (#74)",
    "provenance_entity_links": "runtime write-path (#74)",
    # agent output caches, not build products (verify_db_tables.py OPTIONAL)
    "media_recommendations": "MediaMatchAgent output; rows written by test runs",
    "hybrid_growth_predictions": "GrowthCodon pipeline output",
    "grodon_predictions": "held-back CUB agent cache (#58); cached all-zero prediction",
}

KEEP_ROWS = frozenset({
    "chemical_properties", "gapmind_pathway_steps", "gapmind_results",
    "genome_annotations", "genome_metadata", "ingredient_effects", "ingredients",
    "kegg_cofactor_pathways", "kg_edges", "kg_hierarchies", "kg_nodes",
    "kg_predicate_index", "media", "media_ingredients", "mediadive_media",
    "organism_media", "organisms",
})

SHEET_TABLES = frozenset({"sheet_collections", "sheet_tables", "sheet_data"})


def sql_literal(value: str) -> str:
    """Quote a DuckDB string literal, including paths containing apostrophes."""
    return "'" + value.replace("'", "''") + "'"


def source_rows(table: str, database: str = "src") -> str:
    """Select all retained rows or exactly the approved sheet subset."""
    if table not in KEEP_ROWS | SHEET_TABLES:
        raise ValueError(f"Table is not approved for distribution: {table}")
    if database not in {"src", "dst"}:
        raise ValueError("Unsupported database alias")
    query = f'SELECT * FROM {database}.main."{table}"'
    names = ", ".join(sql_literal(name) for name in DISTRIBUTED_SHEET_FILES)
    selection = f"{database}.main.sheet_tables WHERE source_file IN ({names})"
    if table == "sheet_tables":
        query += f" WHERE source_file IN ({names})"
    elif table == "sheet_data":
        query += f" WHERE table_id IN (SELECT table_id FROM {selection})"
    elif table == "sheet_collections":
        query += f" WHERE collection_id IN (SELECT collection_id FROM {selection})"
    return query


def require_source_hash(source: str, expected: str = FROZEN_SOURCE_SHA256) -> None:
    """Refuse unreviewed source bytes, including changes to schema metadata."""
    digest = hashlib.sha256()
    with Path(source).open("rb") as stream:
        for chunk in iter(lambda: stream.read(8 << 20), b""):
            digest.update(chunk)
    if digest.hexdigest() != expected:
        raise ValueError("Source SHA256 does not match the approved frozen database")


def main(src: str, dst: str, tmp: str) -> None:
    """Build only from the approved production fingerprint; the CLI has no override."""
    build_snapshot(src, dst, tmp, expected_source_sha256=FROZEN_SOURCE_SHA256)


def _require_new_target(target: Path) -> None:
    if any(path.exists() or path.is_symlink() for path in (target, Path(str(target) + ".wal"))):
        raise SystemExit(f"refusing: {target} already exists -- the snapshot must be a NEW file")


def build_snapshot(src: str, dst: str, tmp: str, *, expected_source_sha256: str) -> None:
    """Build a new snapshot from an explicitly fingerprinted, read-only frozen file."""
    target = Path(dst)
    _require_new_target(target)
    source = Path(src)
    if (not source.is_file() or source.is_symlink()
            or source.stat().st_mode & (stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH)
            or Path(src + ".wal").exists() or Path(src + ".wal").is_symlink()):
        raise SystemExit("refusing: source must be a read-only frozen file without a WAL")
    if duckdb.__version__ != "1.4.3":
        raise SystemExit("refusing: snapshot publication requires locked DuckDB 1.4.3")
    require_source_hash(src, expected_source_sha256)
    _require_new_target(target)
    t0 = time.time()
    # Never attach the final path: another process may create it during hashing
    # or copying. Build privately on the same filesystem and publish exclusively.
    with tempfile.TemporaryDirectory(prefix=".snapshot-build-", dir=target.parent) as directory:
        staged = Path(directory) / "snapshot.duckdb"
        with duckdb.connect(":memory:", config={"temp_directory": tmp, "preserve_insertion_order": True}) as con:
            _copy_snapshot(con, src, str(staged), t0)
        _require_new_target(target)
        os.link(staged, target)
    print(f"done in {time.time()-t0:.0f}s -> {dst}")


def _copy_snapshot(con: duckdb.DuckDBPyConnection, src: str, dst: str, t0: float) -> None:
    con.execute(f"ATTACH {sql_literal(src)} AS src (READ_ONLY)")
    q = lambda s, p=None: con.execute(s, p).fetchall()  # noqa: E731

    unexpected_schema_objects = q("""
        SELECT 'schema', schema_name FROM duckdb_schemas()
          WHERE database_name='src' AND schema_name <> 'main'
        UNION ALL
        SELECT 'view', view_name FROM duckdb_views()
          WHERE database_name='src' AND NOT internal
        UNION ALL
        SELECT 'macro', function_name FROM duckdb_functions()
          WHERE database_name='src' AND function_type IN ('macro', 'table_macro') AND NOT internal
    """)
    if unexpected_schema_objects:
        raise ValueError("Source contains unreviewed schema objects")

    src_tables = [r[0] for r in q(
        "SELECT table_name FROM duckdb_tables() WHERE database_name='src' AND NOT internal ORDER BY 1")]
    unknown = sorted(set(EXCLUDE_ROWS) - set(src_tables))
    if unknown:
        raise SystemExit(f"EXCLUDE_ROWS names tables absent from the source: {unknown}")
    unapproved = sorted(set(src_tables) - (KEEP_ROWS | SHEET_TABLES | set(EXCLUDE_ROWS)))
    if unapproved:
        raise SystemExit(f"refusing: source has tables not reviewed for distribution: {unapproved}")
    con.execute(f"ATTACH {sql_literal(dst)} AS dst")

    # 1. schema only: tables (+PK/FK/NOT NULL/DEFAULT), sequences (current values), indexes
    con.execute("COPY FROM DATABASE src TO dst (SCHEMA)")
    con.execute("USE dst")
    print(f"schema copied ({time.time()-t0:.0f}s)", flush=True)

    # 1b. sequences that number EMPTIED tables would otherwise carry production's counters. DuckDB
    #     cannot reset a sequence a column DEFAULT depends on, so drop the (empty) table, recreate
    #     the sequence at START 1 exactly as schema.py does, and recreate table + indexes from the
    #     source DDL. None of these tables is an FK parent.
    seq_cols = q("""SELECT table_name, regexp_extract(column_default, 'nextval\\(''([^'']+)''\\)', 1)
                    FROM duckdb_columns() WHERE database_name='dst' AND column_default LIKE 'nextval(%'""")
    for t, seq in seq_cols:
        if t not in EXCLUDE_ROWS:
            continue
        ddl = q("SELECT sql FROM duckdb_tables() WHERE database_name='src' AND table_name=?", [t])[0][0]
        tidx = [r[0] for r in q("SELECT sql FROM duckdb_indexes() WHERE database_name='src' AND table_name=?", [t])]
        con.execute(f'DROP TABLE dst.main."{t}"')
        con.execute(f'DROP SEQUENCE dst.main."{seq}"')
        con.execute(f'CREATE SEQUENCE "{seq}" START 1')
        con.execute(ddl)
        for s in tidx:
            con.execute(s)
        print(f"  reset {seq} -> START 1 (recreated empty {t})", flush=True)

    # 2. drop secondary (non-constraint) indexes; rebuilt in bulk after the load (faster than
    #    incremental ART maintenance). PK/FK constraint indexes stay and are checked on insert.
    idx_sql = q("SELECT index_name, sql FROM duckdb_indexes() WHERE database_name='dst' ORDER BY 1")
    for name, _ in idx_sql:
        con.execute(f'DROP INDEX "{name}"')

    # 3. rows for the kept tables, FK parents first
    fk = q("""SELECT table_name, referenced_table FROM duckdb_constraints()
              WHERE database_name='src' AND constraint_type='FOREIGN KEY'""")
    order: list[str] = []
    pending = set(src_tables)
    while pending:
        ready = sorted(t for t in pending
                       if all(p not in pending or p == t for c, p in fk if c == t))
        if not ready:
            raise SystemExit(f"FK cycle among {sorted(pending)}")
        order += ready
        pending -= set(ready)
    for t in order:
        if t in EXCLUDE_ROWS:
            continue
        t1 = time.time()
        con.execute(f'INSERT INTO dst.main."{t}" {source_rows(t)}')
        n = q(f'SELECT COUNT(*) FROM dst.main."{t}"')[0][0]
        print(f"  {t:<30}{n:>12,} rows ({time.time()-t1:.0f}s)", flush=True)

    # 4. rebuild the secondary indexes with their original DDL
    for name, sql in idx_sql:
        t1 = time.time()
        con.execute(sql)
        print(f"  index {name} ({time.time()-t1:.0f}s)", flush=True)

    con.execute("CHECKPOINT dst")
    con.execute("USE memory")
    con.execute("DETACH dst")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("snapshot")
    parser.add_argument("temporary_directory")
    args = parser.parse_args()
    main(args.source, args.snapshot, args.temporary_directory)
