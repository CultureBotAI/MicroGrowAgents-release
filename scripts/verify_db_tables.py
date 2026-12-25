#!/usr/bin/env python3
"""Per-table verdict on a built database — the loud back-stop for #443.

The recurring defect class this closes (DONE-WHEN 3): a loader exists,
populates a table the analyses query, and no documented command runs it —
so a fresh clone gets a silently *partial* database, and every entry point
reports success over the missing tables. Six instances accumulated before
the class got a check.

Two tiers, and the tier IS the contract:

- REQUIRED — populated by the documented ``just build-db`` chain
  (DataLoader -> KGLoader -> load_genomes.py) from inputs `just download`
  delivers. Empty or missing after a build = **exit 1**, naming the table.
- OPTIONAL — populated by a documented command outside the standard chain,
  by runtime write-paths, or legacy-only (present in production, no current
  creator). Reported by name *with the loader and input that would populate
  them* (DONE-WHEN 1), never gated; they may be entirely absent on a fresh
  build, since several are created by their own migration scripts.

Usage::

    just verify-db                       # production default
    uv run python scripts/verify_db_tables.py --database path/to.duckdb
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field
from pathlib import Path

import duckdb

#: Dependency order matters only for test fixtures that insert rows; the
#: verifier itself only counts. Every name is asserted against schema.py by
#: tests/test_verify_db_tables.py so the spec cannot drift from the schema.
REQUIRED_TABLES: tuple[str, ...] = (
    # DataLoader (media/organism tables from the KG + MediaDive)
    "media",
    "ingredients",
    "media_ingredients",
    "organisms",
    "organism_media",
    # KGLoader (#434 / PR #436)
    "kg_nodes",
    "kg_edges",
    "kg_hierarchies",
    "kg_predicate_index",
    # scripts/load_genomes.py (#437 F9)
    "genome_metadata",
    "genome_annotations",
)

#: table -> how it gets populated (the note is part of the contract).
OPTIONAL_TABLES: dict[str, str] = {
    # Builds preserve an existing local export or load the 16 pinned tracked
    # TSVs plus the tracked publications tab metadata via load_sheets.py (#1039).
    # These remain optional for partial/legacy databases; the fallback does not
    # include publication full texts or references.
    "sheet_collections": "load_sheets.py; local export or tracked fallback (evidence_v1/sheets + sheets_cmm) (#1039)",
    "sheet_tables": "load_sheets.py; local export or tracked fallback (evidence_v1/sheets + sheets_cmm) (#1039)",
    "sheet_data": "load_sheets.py; local export or tracked fallback (evidence_v1/sheets + sheets_cmm) (#1039)",
    "sheet_publications": (
        "load_sheets.py, only when data/sheets_<collection>/publications/ markdown "
        "exists; publisher full texts remain local-only and are excluded from the "
        "tracked fallback and published snapshot (#508 follow-up)"
    ),
    "sheet_publication_references": (
        "load_sheets.py, derived from sheet_publications cross-references"
    ),
    "mediadive_media": (
        "LEGACY — populated in production (2,606 rows) but no loader or schema "
        "in the current tree creates it; a fresh build cannot produce it (#443)"
    ),
    "gapmind_results": (
        "no loader exists — `just setup-gapmind` installs the tool only; table "
        "created by scripts/schema/migrate_add_gapmind_tables.py (#443)"
    ),
    "gapmind_pathway_steps": (
        "no loader exists — `just setup-gapmind` installs the tool only; table "
        "created by scripts/schema/migrate_add_gapmind_tables.py (#443)"
    ),
    "provenance_sessions": "runtime agent write-path (#74), not a build step",
    "provenance_events": "runtime agent write-path (#74), not a build step",
    "provenance_tool_calls": "runtime agent write-path (#74), not a build step",
    "provenance_decisions": "runtime agent write-path (#74), not a build step",
    "provenance_transformations": "runtime agent write-path (#74), not a build step",
    "provenance_entity_links": "runtime agent write-path (#74), not a build step",
    "chemical_properties": "DataLoader ChEBI enrichment, needs the ChEBI OWL cache",
    "ingredient_effects": "curated seed data via DataLoader when present",
    "kegg_cofactor_pathways": "curated seed data via DataLoader when present",
    "grodon_predictions": "held-back CUB agent (#58); table created by scripts/schema/migrate_add_growthcodon_tables.py",
    "hybrid_growth_predictions": "growth-prediction pipeline output, not a build step",
    "media_recommendations": "recommendation pipeline output, not a build step",
}


@dataclass
class Report:
    database: Path
    required: dict[str, int | None] = field(default_factory=dict)  # None = missing
    optional: dict[str, int | None] = field(default_factory=dict)

    @property
    def failures(self) -> list[str]:
        return [t for t, n in self.required.items() if not n]

    @property
    def ok(self) -> bool:
        return not self.failures

    def render(self) -> str:
        lines = [f"table verification for {self.database}", "", "REQUIRED:"]
        for table, n in self.required.items():
            mark = "OK " if n else "FAIL"
            shown = "MISSING" if n is None else f"{n:,} rows"
            lines.append(f"  {mark}  {table:<32} {shown}")
        lines.append("")
        lines.append("OPTIONAL (reported, never gated):")
        for table, n in self.optional.items():
            shown = "MISSING" if n is None else f"{n:,} rows"
            lines.append(f"  --   {table:<32} {shown}   [{OPTIONAL_TABLES[table]}]")
        lines.append("")
        if self.ok:
            lines.append(f"OK: all {len(self.required)} required tables populated")
        else:
            lines.append(
                f"FAIL: {len(self.failures)} required table(s) empty or missing "
                f"after the build: {', '.join(self.failures)} — a fresh clone "
                "querying these gets silently partial answers (#443)"
            )
        return "\n".join(lines)


def _one(conn: duckdb.DuckDBPyConnection, sql: str, params: list | None = None) -> int:
    row = conn.execute(sql, params).fetchone()
    assert row is not None  # COUNT(*) always yields one row
    return int(row[0])


def _count(conn: duckdb.DuckDBPyConnection, table: str) -> int | None:
    exists = _one(
        conn,
        "SELECT count(*) FROM information_schema.tables WHERE table_name = ?",
        [table],
    )
    if not exists:
        return None
    return _one(conn, f'SELECT count(*) FROM "{table}"')


def verify_tables(database: Path) -> Report:
    """Count every specced table; empty/missing REQUIRED tables are failures."""
    report = Report(database=database)
    conn = duckdb.connect(str(database), read_only=True)
    try:
        for table in REQUIRED_TABLES:
            report.required[table] = _count(conn, table)
        for table in OPTIONAL_TABLES:
            report.optional[table] = _count(conn, table)
    finally:
        conn.close()
    return report


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument(
        "--database",
        type=Path,
        default=Path("data/processed/microgrow.duckdb"),
    )
    args = p.parse_args(argv)
    if not args.database.exists():
        print(f"FAIL: database does not exist: {args.database}")
        return 1
    report = verify_tables(args.database)
    print(report.render())
    return 0 if report.ok else 1


if __name__ == "__main__":
    sys.exit(main())
