"""Verify a publication snapshot read-only against its frozen source (#1021).

Run ``uv run python scripts/verify_database_snapshot.py SOURCE SNAPSHOT TEMPDIR``.
The comparison includes exact multisets of rows, the seventeen approved sheet tabs
(sixteen frozen-bundle tabs plus the publications tab's metadata), empty private and
publication full-text tables, schema parity and the frozen graph/annotation
invariants. It also loads the seventeen tracked TSVs with ``scripts/load_sheets.py``
into a scratch database under TEMPDIR and requires the source's exact sheet rows,
row order and cells.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

import duckdb

from microgrowagents.database.sheet_sources import frozen_cmm_sheets, tracked_publications_tab

from build_database_snapshot import (
    DISTRIBUTED_SHEET_FILES,
    EXCLUDE_ROWS,
    KEEP_ROWS,
    SHEET_TABLES,
    require_source_hash,
    source_rows,
    sql_literal,
)

REPO_ROOT = Path(__file__).resolve().parents[1]

EXPECTED = {
    "kg_edges": 5_173_205,
    "kg_nodes": 1_509_463,
    "kg_hierarchies": 18_361_356,
    "genome_annotations": 340_353,
    "genome_metadata": 58,
}


def _identifier(value: str) -> str:
    return '"' + value.replace('"', '""') + '"'


def _query(conn: duckdb.DuckDBPyConnection, sql: str) -> list[tuple[Any, ...]]:
    return conn.execute(sql).fetchall()


def _checks() -> tuple[list[str], Callable[[bool, str], None]]:
    failures: list[str] = []

    def check(ok: bool, label: str) -> None:
        print(("PASS " if ok else "FAIL ") + label, flush=True)
        if not ok:
            failures.append(label)

    return failures, check


def _catalog(conn: duckdb.DuckDBPyConnection, database: str) -> dict[str, list[tuple[Any, ...]]]:
    if database not in {"src", "dst"}:
        raise ValueError("Unsupported database alias")
    queries = {
        "tables": "SELECT table_name FROM duckdb_tables() WHERE database_name=? ORDER BY 1",
        "columns": """SELECT table_name, column_index, column_name, data_type, column_default, is_nullable
                      FROM duckdb_columns() WHERE database_name=? ORDER BY 1, 2""",
        "constraints": """SELECT table_name, constraint_type, constraint_text FROM duckdb_constraints()
                          WHERE database_name=? ORDER BY ALL""",
        "indexes": """SELECT table_name, index_name, sql FROM duckdb_indexes()
                      WHERE database_name=? ORDER BY 1, 2""",
        "sequences": """SELECT sequence_name, min_value, max_value, increment_by, cycle
                        FROM duckdb_sequences() WHERE database_name=? ORDER BY 1""",
        "views": "SELECT view_name FROM duckdb_views() WHERE database_name=? AND NOT internal ORDER BY 1",
        "macros": """SELECT function_name FROM duckdb_functions() WHERE database_name=?
                     AND function_type IN ('macro','table_macro') AND NOT internal ORDER BY 1""",
    }
    return {key: conn.execute(sql, [database]).fetchall() for key, sql in queries.items()}


def verify_rows(conn: duckdb.DuckDBPyConnection) -> list[str]:
    """Check exact retained rows, all seventeen sheet tabs, and empty private tables."""
    failures, check = _checks()
    source_tables = {row[0] for row in _query(
        conn, "SELECT table_name FROM duckdb_tables() WHERE database_name='src'"
    )}
    target_tables = {row[0] for row in _query(
        conn, "SELECT table_name FROM duckdb_tables() WHERE database_name='dst'"
    )}
    check(source_tables == target_tables, "source and snapshot table sets match")
    approved = KEEP_ROWS | SHEET_TABLES | set(EXCLUDE_ROWS)
    check(source_tables <= approved, "source has no unreviewed tables")
    for table in sorted(source_tables & target_tables & approved):
        target = f"SELECT * FROM dst.main.{_identifier(table)}"
        count = _query(conn, f"SELECT COUNT(*) FROM ({target})")[0][0]
        if table in EXCLUDE_ROWS:
            check(count == 0, f"excluded table {table} is empty (has {count:,} rows)")
            continue
        source = source_rows(table)
        # EXCEPT ALL retains duplicate multiplicities and compares original column values.
        # Counts and hash fingerprints alone cannot prove exact row equality.
        missing = _query(conn, f"SELECT COUNT(*) FROM (({source}) EXCEPT ALL ({target}))")[0][0]
        extra = _query(conn, f"SELECT COUNT(*) FROM (({target}) EXCEPT ALL ({source}))")[0][0]
        check(missing == extra == 0,
              f"{table}: {count:,} rows; exact comparison ({missing:,} missing, {extra:,} extra)")
    for database, tables in (("src", source_tables), ("dst", target_tables)):
        if "sheet_tables" not in tables:
            check(False, f"{database} has sheet_tables")
            continue
        filenames = {row[0] for row in _query(conn, f"SELECT source_file FROM {database}.main.sheet_tables")}
        check(set(DISTRIBUTED_SHEET_FILES) <= filenames,
              f"{database} contains all {len(DISTRIBUTED_SHEET_FILES)} approved sheet tabs")
        if database == "dst":
            check(filenames == set(DISTRIBUTED_SHEET_FILES), "snapshot has no other sheet tabs")
    return failures


#: Loader-produced columns compared with the source; ``loaded_at`` records the load time.
_SHEET_TABLE_COLUMNS = "table_id, collection_id, table_name, source_file, row_count, column_count, columns_json"
_SHEET_DATA_COLUMNS = "id, table_id, row_id, entity_id, entity_name, entity_type, data_json, searchable_text"


#: Where the digest of the frozen production database's distributed sheet rows is recorded.
SHEET_MANIFEST = Path("provenance/sheets_cmm/MANIFEST.json")


def sheet_digest(conn: duckdb.DuckDBPyConnection, database: str) -> dict[str, dict[str, Any]]:
    """Canonical sha256 of an attached database's distributed sheet rows, in id order.

    Each row of the compared columns is serialized as one compact JSON array per line, so
    the digest changes when any compared cell, the row order or the row count changes.
    """
    names = ", ".join(sql_literal(name) for name in DISTRIBUTED_SHEET_FILES)
    out: dict[str, dict[str, Any]] = {}
    for label, columns, order in (("sheet_tables", _SHEET_TABLE_COLUMNS, "table_id"),
                                  ("sheet_data", _SHEET_DATA_COLUMNS, "id")):
        tables = f"{database}.main.sheet_tables WHERE source_file IN ({names})"
        where = (f"source_file IN ({names})" if label == "sheet_tables"
                 else f"table_id IN (SELECT table_id FROM {tables})")
        rows = _query(conn, f"SELECT {columns} FROM {database}.main.{label} WHERE {where} ORDER BY {order}")
        digest = hashlib.sha256()
        for row in rows:
            digest.update(json.dumps(list(row), ensure_ascii=False, separators=(",", ":"), default=str).encode())
            digest.update(b"\n")
        out[label] = {"rows": len(rows), "sha256": digest.hexdigest()}
    return out


def recorded_production_digest(root: Path) -> dict[str, dict[str, Any]]:
    """The digest of the frozen production sheet rows recorded in the tracked sheet manifest."""
    record: dict[str, dict[str, Any]] = json.loads((root / SHEET_MANIFEST).read_text())["production_sheet_digest"]
    return {label: record[label] for label in ("sheet_tables", "sheet_data")}


def verify_tracked_sheet_load(conn: duckdb.DuckDBPyConnection, root: Path, temporary_directory: str) -> list[str]:
    """Load the seventeen tracked TSVs into scratch and require the source's exact sheet rows.

    The scratch database lives in a private directory under ``temporary_directory``
    and is removed afterwards. Failures report counts and positions, never cells.
    """
    failures, check = _checks()
    sheets, publications_tab = frozen_cmm_sheets(root), tracked_publications_tab(root)
    with tempfile.TemporaryDirectory(prefix="tracked-sheets-", dir=temporary_directory) as directory:
        scratch = Path(directory) / "tracked.duckdb"
        subprocess.run([sys.executable, str(REPO_ROOT / "scripts/load_sheets.py"),
                        "--collection-id", "cmm", "--sheets-dir", str(sheets),
                        "--extra-tsv", str(publications_tab), "--database", str(scratch)],
                       check=True, capture_output=True)
        conn.execute(f"ATTACH {sql_literal(str(scratch))} AS tracked (READ_ONLY)")
        try:
            names = ", ".join(sql_literal(name) for name in DISTRIBUTED_SHEET_FILES)
            for label, columns, table, order in (
                ("sheet_tables", _SHEET_TABLE_COLUMNS, "sheet_tables", "table_id"),
                ("sheet_data", _SHEET_DATA_COLUMNS, "sheet_data", "id"),
            ):
                rows = {}
                for database in ("src", "tracked"):
                    tables = f"{database}.main.sheet_tables WHERE source_file IN ({names})"
                    where = (f"source_file IN ({names})" if table == "sheet_tables"
                             else f"table_id IN (SELECT table_id FROM {tables})")
                    rows[database] = _query(conn, f"SELECT {columns} FROM {database}.main.{table} "
                                                  f"WHERE {where} ORDER BY {order}")
                source, loaded = rows["src"], rows["tracked"]
                differing = sum(a != b for a, b in zip(source, loaded)) + abs(len(source) - len(loaded))
                check(differing == 0, f"tracked TSV load reproduces source {label}: {len(loaded):,} rows "
                                      f"vs {len(source):,}; {differing:,} positions differ")
            # The recorded production digest lets CI catch loader drift without the 4.7 GB source.
            check(sheet_digest(conn, "tracked") == recorded_production_digest(root),
                  "tracked TSV load matches the recorded production sheet digest")
            tabs = _query(conn, f"SELECT COUNT(*) FROM tracked.main.sheet_tables WHERE source_file IN ({names})")[0][0]
            check(tabs == len(DISTRIBUTED_SHEET_FILES), f"tracked TSV load has all {len(DISTRIBUTED_SHEET_FILES)} tabs")
            # The source's own full-text rows are excluded by the builder and checked by verify_rows.
            for table in ("sheet_publications", "sheet_publication_references"):
                count = _query(conn, f"SELECT COUNT(*) FROM tracked.main.{table}")[0][0]
                check(count == 0, f"tracked TSV load has no {table} rows (has {count:,})")
        finally:
            conn.execute("DETACH tracked")
    return failures


def _verify_invariants(conn: duckdb.DuckDBPyConnection) -> list[str]:
    failures, check = _checks()
    for table, expected in EXPECTED.items():
        actual = _query(conn, f"SELECT COUNT(*) FROM dst.main.{_identifier(table)}")[0][0]
        check(actual == expected, f"{table} = {expected:,} (got {actual:,})")
    total, with_ec, with_go = _query(conn, """
        SELECT COUNT(*), COUNT(*) FILTER (WHERE ec_numbers IS NOT NULL AND ec_numbers != ''),
               COUNT(*) FILTER (WHERE go_terms IS NOT NULL AND go_terms != '')
        FROM dst.genome_annotations WHERE feature_type='CDS'
    """)[0]
    check(total == 311_793 and with_ec > total * 0.1 and with_go > total * 0.1,
          f"annotation coverage: CDS={total:,}, EC={with_ec:,}, GO={with_go:,}")
    am1 = _query(conn, """SELECT COUNT(*) FROM dst.genome_annotations
                       WHERE genome_id='SAMN02604258' AND feature_type='cds'""")[0][0]
    check(am1 == 6_484, f"AM1 lowercase cds rows = 6,484 (got {am1:,})")
    columns = [row[0] for row in _query(conn, """SELECT column_name FROM duckdb_columns()
        WHERE database_name='dst' AND table_name='genome_annotations' AND column_name <> 'id'
        ORDER BY column_index""")]
    duplicates = _query(conn, f"SELECT COUNT(*) - COUNT(DISTINCT ({', '.join(map(_identifier, columns))})) "
                             "FROM dst.genome_annotations")[0][0]
    check(duplicates == 0, f"no duplicate genome feature rows (got {duplicates:,})")
    multiplicity = _query(conn, """SELECT MAX(n) FROM (
        SELECT genome_id, locus_tag, COUNT(*) n FROM dst.genome_annotations
        WHERE lower(feature_type)='cds' AND coalesce(locus_tag, '') <> '' GROUP BY ALL)
    """)[0][0]
    check(multiplicity == 1, f"CDS locus tag multiplicity = 1 (got {multiplicity})")
    depth_one, edges = _query(conn, """SELECT
        (SELECT COUNT(*) FROM dst.kg_hierarchies WHERE path_length=1),
        (SELECT COUNT(*) FROM dst.kg_edges WHERE predicate='biolink:subclass_of')""")[0]
    check(depth_one == edges, f"depth-1 hierarchy rows equal subclass edges ({depth_one:,}/{edges:,})")
    sequences = dict(_query(conn, """SELECT sequence_name, start_value FROM duckdb_sequences()
                                     WHERE database_name='dst'"""))
    defaults = _query(conn, """SELECT table_name, column_name,
        regexp_extract(column_default, 'nextval\\(''([^'']+)''\\)', 1)
        FROM duckdb_columns() WHERE database_name='dst' AND column_default LIKE 'nextval(%'""")
    for table, column, sequence in defaults:
        if table in EXCLUDE_ROWS:
            check(sequences.get(sequence) == 1, f"excluded sequence {sequence} starts at 1")
        else:
            maximum = _query(conn, f"SELECT MAX({_identifier(column)}) FROM dst.main.{_identifier(table)}")[0][0]
            check(sequence in sequences and (maximum is None or sequences[sequence] > maximum),
                  f"retained sequence {sequence} continues after its rows")
    return failures


def _verify_indexes(conn: duckdb.DuckDBPyConnection) -> list[str]:
    failures, check = _checks()
    probes = 0
    for table, index, sql in _catalog(conn, "dst")["indexes"]:
        if table in EXCLUDE_ROWS:
            continue
        column = sql.split("(", 1)[1].split(",")[0].split(")")[0].strip().strip('"')
        types = conn.execute("""SELECT data_type FROM duckdb_columns()
            WHERE database_name='dst' AND table_name=? AND column_name=?""", [table, column]).fetchall()
        if types != [("VARCHAR",)]:
            continue
        target = f"dst.main.{_identifier(table)}"
        quoted = _identifier(column)
        keys = _query(conn, f"SELECT {quoted} FROM {target} WHERE {quoted} IS NOT NULL USING SAMPLE 5 ROWS (reservoir, 1021)")
        for (key,) in keys:
            probes += 1
            indexed = conn.execute(f"SELECT COUNT(*) FROM {target} WHERE {quoted} = ?", [key]).fetchone()
            scanned = conn.execute(f"SELECT COUNT(*) FROM {target} WHERE {quoted} || '' = ?", [key]).fetchone()
            check(indexed == scanned, f"index {index} equality count matches forced scan, probe {probes}")
    check(probes > 0, f"index lookups exercised ({probes} probes)")
    return failures


def verify_snapshot(source: str, snapshot: str, temporary_directory: str, root: Path = REPO_ROOT) -> list[str]:
    """Run all publication checks without writing to either attached database."""
    if duckdb.__version__ != "1.4.3":
        raise ValueError("Snapshot publication requires locked DuckDB 1.4.3")
    require_source_hash(source)
    failures, check = _checks()
    with duckdb.connect(":memory:", config={"temp_directory": temporary_directory}) as conn:
        conn.execute(f"ATTACH {sql_literal(source)} AS src (READ_ONLY)")
        conn.execute(f"ATTACH {sql_literal(snapshot)} AS dst (READ_ONLY)")
        before, after = _catalog(conn, "src"), _catalog(conn, "dst")
        for key in before:
            check(before[key] == after[key], f"catalog parity: {key}")
        expected_tables = KEEP_ROWS | SHEET_TABLES | set(EXCLUDE_ROWS)
        check({row[0] for row in before["tables"]} == expected_tables, "all 31 reviewed source tables present")
        if failures:
            return failures
        failures.extend(verify_rows(conn))
        failures.extend(verify_tracked_sheet_load(conn, root, temporary_directory))
        failures.extend(_verify_invariants(conn))
        failures.extend(_verify_indexes(conn))
        print("INFO storage:", _query(conn, "SELECT * FROM pragma_database_size() WHERE database_name='dst'"))
    return failures


def main() -> int:
    """Exit unsuccessfully if any snapshot publication check fails."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("snapshot")
    parser.add_argument("temporary_directory")
    args = parser.parse_args()
    failures = verify_snapshot(args.source, args.snapshot, args.temporary_directory)
    print("RESULT:", f"{len(failures)} checks failed" if failures else "ALL CHECKS PASSED")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
