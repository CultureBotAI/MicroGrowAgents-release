#!/usr/bin/env python3
"""Detect and repair indexes whose equality lookups disagree with a table scan (#509).

THE FAULT
---------
On the production database, ``SELECT count(*) FROM sheet_data WHERE table_id = 'cmm_assays'``
returned **0** while the same predicate forced to a scan returned **17**. The stored strings
are identical -- only the index-served path failed. Every sheet-query skill filtering on such
a column had been silently returning empty over 1,746 real rows, and it defeated a
collection-scoped DELETE (matched nothing, so a reload doubled the table).

Silent is the operative word: a wrong index does not raise, it under-reports. Nothing in the
stack distinguishes "no rows match" from "the index cannot find the rows that match".

WHAT THIS DOES
--------------
Enumerates indexes from ``duckdb_indexes()`` -- live, never a hardcoded list, so an index
added to the schema is covered the day it exists. For each single-column VARCHAR index it
samples real values and compares the count from an index-eligible predicate against the same
count forced to a scan with ``col || '' = ?``. Disagreement is the fault.

``--repair`` drops and re-creates the affected indexes, taking each definition from
``duckdb_indexes().sql`` so a repair cannot desync from the schema. No table data is read,
written or deleted; only index objects are replaced.

WHY IT IS SEPARATE FROM THE LOADER
----------------------------------
``sheet_loader.py`` already drops and re-creates these indexes around every load (#510), so
a full ``just build-db`` self-heals this. But that reloads the data to fix an index, needs
the source sheets, and rewrites rows that were never wrong. This repairs in place and, more
importantly, ``--check`` gives the fault a name so it can be *detected* rather than waited
for.

USAGE
-----
    python scripts/repair_sheet_indexes.py --check            # read-only; exit 1 on fault
    python scripts/repair_sheet_indexes.py --repair           # drop + recreate the bad ones
    python scripts/repair_sheet_indexes.py --check --all-tables

Read-only by default. ``--repair`` is the only mode that opens the database for writing.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

DEFAULT_DB = Path("data/processed/microgrow.duckdb")

#: Indexes on these tables are checked by default. #509 probed five columns on the sheet
#: tables and found all five faulty; the core tables were probed and were sound. Restricting
#: the default keeps the check quick -- a forced scan of kg_edges is not free -- while
#: --all-tables widens it when that is what you want.
DEFAULT_TABLE_PREFIX = "sheet"

#: Values sampled per index to test it. One is enough to expose a wholly broken index; a few
#: guard against a value that happens to be absent from the index but present in the table.
SAMPLE_SIZE = 3


def index_columns(expressions) -> list[str]:
    """Column names from duckdb_indexes().expressions.

    The catalogue returns this as a STRING that merely looks like a list --
    ``'[table_id, entity_type]'`` -- not as a Python list. Iterating it directly yields
    single characters, none of which match a column name, so every index silently
    classifies as "not a single-column VARCHAR index" and the check reports a clean
    database with zero candidates. That is exactly the failure this tool exists to catch,
    so it is parsed here and tested.
    """
    if expressions is None:
        return []
    if isinstance(expressions, (list, tuple)):
        parts = [str(e) for e in expressions]
    else:
        parts = str(expressions).strip().lstrip("[").rstrip("]").split(",")
    return [p.strip().strip('"').strip("'") for p in parts if p.strip()]


def indexes(con, all_tables: bool) -> tuple[list[dict], list[tuple[str, str]]]:
    """(testable indexes, [(index_name, why it was skipped)]), read live from the catalogue.

    Skipped indexes are RETURNED rather than dropped on the floor. This tool's own first
    bug was silently finding nothing; an index it declines to test is not an index it has
    cleared, and a clean report that hides them overstates what was checked.
    """
    rows = con.execute(
        "SELECT index_name, table_name, expressions, sql FROM duckdb_indexes() "
        "ORDER BY table_name, index_name"
    ).fetchall()
    types = {
        (t, c): d
        for t, c, d in con.execute(
            "SELECT table_name, column_name, data_type FROM duckdb_columns()"
        ).fetchall()
    }
    out: list[dict] = []
    skipped: list[tuple[str, str]] = []
    for name, table, expressions, sql in rows:
        if not all_tables and not table.startswith(DEFAULT_TABLE_PREFIX):
            continue
        columns = index_columns(expressions)
        # A composite index is exercised through its LEADING column: an equality on that
        # column alone is index-eligible, which is the path that failed. One sound on its
        # leading column but broken on the pair would not be caught -- filed as a follow-up.
        if not columns:
            skipped.append((name, "no parsable columns"))
            continue
        column = columns[0]
        kind = types.get((table, column))
        if kind != "VARCHAR":
            # The scan is forced with `col || ''`, a string operation, so anything else is
            # out of scope -- and has to say so rather than vanish.
            skipped.append((name, f"leading column is {kind}, not VARCHAR"))
            continue
        out.append({"name": name, "table": table, "column": column, "columns": columns, "sql": sql})
    return out, skipped


def disagrees(
    con, table: str, column: str, sample_size: int = SAMPLE_SIZE
) -> tuple[list[tuple[str, int, int]], int]:
    """(disagreeing samples, number of values actually tested).

    The count matters: a table with no rows yields no samples, so every index on it
    "agrees" trivially. Reporting that as `ok` would claim evidence this check never
    gathered -- sheet_publication_references and sheet_collections are both empty today.
    """
    samples = con.execute(
        f'SELECT DISTINCT "{column}" FROM "{table}" '
        f'WHERE "{column}" IS NOT NULL LIMIT {sample_size}'
    ).fetchall()
    bad = []
    for (value,) in samples:
        indexed = con.execute(
            f'SELECT count(*) FROM "{table}" WHERE "{column}" = ?', [value]
        ).fetchone()[0]
        # `|| ''` is not a no-op to the planner: it makes the predicate non-sargable, so the
        # index cannot serve it and the answer comes from the data itself.
        scanned = con.execute(
            f'SELECT count(*) FROM "{table}" WHERE "{column}" || \'\' = ?', [value]
        ).fetchone()[0]
        if indexed != scanned:
            bad.append((str(value), indexed, scanned))
    return bad, len(samples)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db-path", type=Path, default=DEFAULT_DB)
    ap.add_argument("--check", action="store_true", help="read-only; exit 1 on any fault")
    ap.add_argument("--repair", action="store_true", help="drop and re-create faulty indexes")
    ap.add_argument("--all-tables", action="store_true", help="not just the sheet_* tables")
    ap.add_argument(
        "--sample-size",
        type=int,
        default=SAMPLE_SIZE,
        help=f"distinct values probed per index (default {SAMPLE_SIZE}). Sampling can show "
        "an index IS broken; it cannot show one is whole.",
    )
    ap.add_argument(
        "--only",
        action="append",
        metavar="INDEX_NAME",
        help="restrict to this index (repeatable); lets a production repair be canaried "
        "on one index and verified before the rest",
    )
    args = ap.parse_args(argv)

    if not args.db_path.exists():
        print(f"database not found: {args.db_path}")
        return 0 if not args.check else 1

    import duckdb

    con = duckdb.connect(str(args.db_path), read_only=not args.repair)
    try:
        candidates, skipped = indexes(con, args.all_tables)
        if args.only:
            wanted = set(args.only)
            unknown = wanted - {c["name"] for c in candidates}
            if unknown:
                print(f"no such index in scope: {', '.join(sorted(unknown))}")
                return 2
            candidates = [c for c in candidates if c["name"] in wanted]
        scope = "all tables" if args.all_tables else f"{DEFAULT_TABLE_PREFIX}* tables"
        print(f"{args.db_path} — {len(candidates)} testable index(es) on {scope}")
        for name, why in skipped:
            print(f"  skipped   {name}: {why}")

        faulty, untested = [], []
        for idx in candidates:
            bad, tested = disagrees(con, idx["table"], idx["column"], args.sample_size)
            mark = "FAULTY" if bad else ("untested" if tested == 0 else "ok")
            print(f"  {mark:9s} {idx['table']}.{idx['column']:24s} {idx['name']}")
            for value, indexed, scanned in bad:
                print(f"            {value[:80]!r}: index={indexed} scan={scanned}")
            if bad:
                faulty.append(idx)
            elif tested == 0:
                untested.append(idx)

        if untested:
            print(
                f"\n{len(untested)} index(es) NOT exercised — their table has no rows: "
                + ", ".join(i["name"] for i in untested)
            )

        if not faulty:
            print("\n✓ every index with rows to test agrees with a table scan.")
            return 0

        print(f"\n{len(faulty)} faulty index(es): " + ", ".join(i["name"] for i in faulty))
        if not args.repair:
            print("Re-run with --repair to drop and re-create them.")
            return 1 if args.check else 0

        for idx in faulty:
            if not idx["sql"]:
                print(f"  SKIP {idx['name']}: no definition in duckdb_indexes(); cannot recreate")
                continue
            # Definition captured BEFORE the drop: recreating from the catalogue means a
            # repair cannot restore a stale shape, and a failure here leaves the index
            # missing rather than wrong -- which is loud instead of silent.
            con.execute(f'DROP INDEX IF EXISTS "{idx["name"]}"')
            con.execute(idx["sql"])
            print(f"  rebuilt {idx['name']}")

        remaining = [
            i for i in faulty if disagrees(con, i["table"], i["column"], args.sample_size)[0]
        ]
        if remaining:
            print("\n✗ still faulty after rebuild: " + ", ".join(i["name"] for i in remaining))
            return 1
        print("\n✓ rebuilt and verified: index and scan now agree.")
        return 0
    finally:
        con.close()


if __name__ == "__main__":
    sys.exit(main())
