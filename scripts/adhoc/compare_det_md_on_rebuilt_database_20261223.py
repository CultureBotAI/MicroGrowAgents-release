#!/usr/bin/env python3
"""Run the Det-MD baseline read-only on two databases and record what a complete KG load changes.

Purpose: the frozen database was loaded in part (gap:kg_edges_production_load_loss). This script
says whether the Det-MD ablation gives the same output on a database with a complete KG-Microbe
load. It runs the maintained script (``scripts/ablation/det_md_baseline.py``) once per database,
each time into its own new folder under --out, with the tracked copy of the design file, and
compares the two factor files and the metrics file with the archived ones under
``outputs/ablation_det_md`` and ``outputs/ablation_det_md_chemical_identity``. It counts the rows
of the tables the script reads and of the graph tables in each database. For each KG-Microbe
snapshot it also counts the ``biolink:has_part`` edges and hashes their sorted subject-object
pairs, so that two snapshots with the same edges show the same hash.

The loader fills ``media_ingredients`` in three steps: one row per ``has_part`` edge, the rows
of the concentration table, and the rows of the MP template. The script counts the rows of each
step in each database and accounts for the concentration rows that the frozen database lacks
(#2341). To say which of the differences changes the Det-MD outputs, it then builds a scratch
database under --out with the frozen database's copies of the four tables the baseline reads,
adds one ``media_ingredients`` row for each ``has_part`` edge the frozen load lacks and nothing
else, and runs the baseline on it (the attribution run).

It opens both databases read-only, writes only under --out (which must be outside ``outputs/``
and ``data/``, and must not exist) and, when asked, the tracked record. It calls no model and no
network, and it changes no database and no archived result.

Inputs: --data-root (a checkout that holds the databases, the snapshots' edge files and the
        archived outputs; default: this repository), --frozen and --rebuilt (database paths under
        the data root), --snapshot LABEL=PATH (repeatable; edge files under the data root),
        --mga-factors (default: the tracked copy of the design file), --out (a new folder).
Output: <out>/frozen/, <out>/rebuilt/ and <out>/frozen_with_complete_has_part/ (the baseline
        script's own files), <out>/frozen_with_complete_has_part.duckdb (the scratch database),
        <out>/comparison.json, and with --record the same JSON at that path
        (provenance/reproduction/det_md_on_complete_kg_load_2026-12-23.json).
Serves: #2337 (the gap record's correction), #2338 (owner decision 1 of 2026-12-23), #2341
        (the rows by source and the attribution run), #435, #437.
Date: 2026-12-23.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from typing import Any

SCRIPT = "scripts/ablation/det_md_baseline.py"
DESIGN_FILE = "provenance/ablation_prereg_v1/factors_v15_maxpro.json"
RECORD = "provenance/reproduction/det_md_on_complete_kg_load_2026-12-23.json"
DATABASES = {
    "frozen": "data/processed/microgrow.duckdb",
    "rebuilt": "data/processed/microgrow_rebuild_20260902.duckdb",
}
SNAPSHOTS = {
    "ent:kg_microbe_0124": "data/raw/kg_microbe_core/historical/merged-kg_edges.tsv",
    "ent:kg_microbe_0131": "data/raw/kg_microbe_core/merged-kg_edges.tsv",
}
TABLES = (
    "kg_nodes", "kg_edges", "kg_hierarchies", "media", "ingredients",
    "media_ingredients", "organisms", "organism_media",
)
COMPARED = (
    ("factor_Det_MD_A.json", "outputs/ablation_det_md/factor_Det_MD_A.json"),
    ("factor_Det_MD_B.json", "outputs/ablation_det_md/factor_Det_MD_B.json"),
    ("METRICS.json", "outputs/ablation_det_md_chemical_identity/METRICS.json"),
)
STATISTICS = ("n", "p25", "median", "p75")
#: The tables the baseline script reads; the scratch database of the attribution run holds only these.
BASELINE_TABLES = ("organisms", "organism_media", "ingredients", "media_ingredients")
#: The loader's three steps that write ``media_ingredients``.
SOURCES = ("has_part_edges", "concentration_table", "mp_template")
VALUE_COLUMNS = ("media_id", "ingredient_id", "amount", "unit", "grams_per_liter", "mmol_per_liter", "role")
#: Where the loader numbers concentration rows from: since #437, and in the build of the frozen database.
CONCENTRATION_ROWS_FROM = 10_000_000
CONCENTRATION_ROWS_FROM_BEFORE_437 = 100_000
#: The numbers of the rows the attribution run adds, above every number the loader gives.
ADDED_ROWS_FROM = 20_000_000
ATTRIBUTION = "frozen_with_complete_has_part"
HEADER: dict[str, Any] = {
    "record": "The Det-MD baseline on a database with a complete KG-Microbe load, compared with the frozen database",
    "date": "2026-12-23",
    "issues": ["#2337", "#2341", "#435", "#437"],
    "decision": {
        "issue": "#2338",
        "decided": "2026-12-23",
        "by": "owner",
        "text": (
            "The frozen database stays the database of record. No database is rebuilt or replaced and "
            "no reported value changes. This record states what a complete load changes in the Det-MD outputs."
        ),
    },
    "method": (
        "scripts/adhoc/compare_det_md_on_rebuilt_database_20261223.py runs the baseline script once on each "
        "database, opened read-only, into a new folder outside the repository, with the tracked copy of the "
        "design file, and compares the two factor files and the metrics file with the archived ones. "
        "The loader fills media_ingredients in three steps (one row per biolink:has_part edge, the rows of "
        "the concentration table, the rows of the MP template); the script counts the rows of each step "
        "(media_ingredients_by_source) and accounts for the concentration rows the frozen database lacks "
        "(concentration_rows). For the attribution it builds a scratch database in that folder with the "
        "frozen database's copies of the four tables the baseline reads, adds one media_ingredients row for "
        "each has_part edge the frozen load lacks and nothing else, and runs the baseline on it (attribution)."
    ),
    "database_notes": {
        "frozen": (
            "The database of record, loaded in part from ent:kg_microbe_0124 "
            "(gap:kg_edges_production_load_loss). Its loader numbered concentration rows from 100,000, "
            "among the numbers of other rows of the table (#437). Not distributed; see docs/DATABASE_SNAPSHOT.md."
        ),
        "rebuilt": (
            "A scratch database built on 2026-09-02 with the documented build chain from ent:kg_microbe_0131, "
            "the snapshot the chain uses now (#435). Kept on the development machine; not distributed."
        ),
    },
    "limits": [
        "No database was built from ent:kg_microbe_0124, the snapshot the frozen database was loaded from. "
        "The two snapshots hold the same biolink:has_part edges (has_part_edges_in_snapshots); their other "
        "edges and their nodes differ, and so do the organisms and organism_media tables of the two databases, "
        "which the first arm reads.",
        "The scratch database of the attribution run holds four tables. It is not a database of record and "
        "not a rebuild, and it stays in the run's folder outside the repository.",
        "Neither database is distributed, so a reader of the release cannot repeat the two runs.",
        "The archived Det-MD outputs are those of the frozen database and are not replaced.",
    ],
}


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def table_counts(database: Path) -> dict[str, int]:
    """Row counts of the tables the baseline reads and of the graph tables, read-only."""
    import duckdb  # lazy: only this helper needs it

    connection = duckdb.connect(str(database), read_only=True)

    def count(query: str, parameters: list[str] | None = None) -> int:
        row = connection.execute(query, parameters or []).fetchone()
        if row is None:
            raise RuntimeError(f"no row from: {query}")
        return int(row[0])

    try:
        counts = {table: count(f"select count(*) from {table}") for table in TABLES}
        for predicate in ("biolink:has_part", "METPO:2000517"):
            counts[f"kg_edges {predicate}"] = count("select count(*) from kg_edges where predicate = ?", [predicate])
    finally:
        connection.close()
    return counts


def _quoted(path: Path) -> str:
    return "'" + str(path).replace("'", "''") + "'"


def _attached(frozen: Path, rebuilt: Path, target: Path | None = None) -> Any:
    """A connection with both databases attached read-only, as ``f`` and ``r``."""
    import duckdb  # lazy: only the database helpers need it

    connection = duckdb.connect(str(target) if target is not None else ":memory:")
    connection.execute(f"attach {_quoted(frozen)} as f (read_only)")
    connection.execute(f"attach {_quoted(rebuilt)} as r (read_only)")
    return connection


def _by_source(schema: str) -> str:
    """Each ``media_ingredients`` row of a schema with the loader step that wrote it.

    A template row has a role. An edge row has no value and its medium and ingredient are the
    two ends of a ``biolink:has_part`` edge. Every other row comes from the concentration table.
    """
    return f"""
        select m.*, case
            when m.role is not null then 'mp_template'
            when m.amount is null and m.unit is null and m.grams_per_liter is null and m.mmol_per_liter is null
                 and exists (select 1 from {schema}.kg_edges e where e.predicate = 'biolink:has_part'
                             and e.subject = m.media_id and e.object = m.ingredient_id) then 'has_part_edges'
            else 'concentration_table' end as source
        from {schema}.media_ingredients m"""


def media_ingredient_sources(database: Path) -> dict[str, int]:
    """Rows of ``media_ingredients`` by the loader step that wrote them, read-only (#2341)."""
    import duckdb  # lazy: only the database helpers need it

    connection = duckdb.connect(str(database), read_only=True)
    try:
        counts = dict(connection.execute(f"select source, count(*) from ({_by_source('main')}) group by 1").fetchall())
    finally:
        connection.close()
    return {source: int(counts.get(source, 0)) for source in SOURCES}


def missing_concentration_rows(frozen: Path, rebuilt: Path) -> dict[str, Any]:
    """Account for the concentration rows of the rebuilt database that the frozen one lacks (#2341).

    The rebuilt database numbers concentration rows from 10,000,000 and the frozen one from
    100,000, in the same order, so a row's number in the one gives its number in the other. A
    row missing from the frozen database is sorted by what holds its number there.
    """
    shift = CONCENTRATION_ROWS_FROM - CONCENTRATION_ROWS_FROM_BEFORE_437
    same = " and ".join(f"f.{column} is not distinct from r.{column}" for column in VALUE_COLUMNS)
    connection = _attached(frozen, rebuilt)
    try:
        connection.execute(f"create temp table fs as {_by_source('f')}")
        connection.execute(f"create temp table rs as {_by_source('r')}")
        holders = dict(connection.execute(f"""
            select case when f.id is null then 'no_row'
                        when f.source = 'concentration_table' and {same} then 'same'
                        when f.source = 'mp_template' then 'mp_template_row'
                        when f.source = 'has_part_edges' then 'has_part_edge_row'
                        else 'another_row' end, count(*)
            from rs r left join fs f on f.id = r.id - {shift}
            where r.source = 'concentration_table' group by 1""").fetchall())
        only = connection.execute(f"""
            select count(*) from fs f left join rs r on r.id = f.id + {shift}
            where f.source = 'concentration_table'
              and not coalesce(r.source = 'concentration_table' and {same}, false)""").fetchone()
    finally:
        connection.close()
    taken = {key: int(holders.get(key, 0)) for key in ("has_part_edge_row", "mp_template_row", "another_row", "no_row")}
    return {
        "in_rebuilt": int(sum(holders.values())),
        "same_in_frozen": int(holders.get("same", 0)),
        "missing_from_frozen": sum(taken.values()),
        "number_taken_in_frozen_by": taken,
        "in_frozen_only": int(only[0]) if only else 0,
    }


def frozen_with_complete_has_part(frozen: Path, rebuilt: Path, target: Path) -> dict[str, Any]:
    """Write a scratch database: the frozen tables the baseline reads, plus the missing edge rows (#2341).

    ``media_ingredients`` gets one row for each ``biolink:has_part`` edge that the rebuilt
    database holds and the frozen one lacks, as the loader writes an edge row: no value, no role.
    No other row is added and no row of the frozen tables is changed.
    """
    if target.exists():
        raise SystemExit(f"{target} exists already")
    connection = _attached(frozen, rebuilt, target)
    try:
        for table in BASELINE_TABLES:
            connection.execute(f"create table {table} as select * from f.{table}")
        connection.execute(f"""
            insert into media_ingredients (id, media_id, ingredient_id)
            select {ADDED_ROWS_FROM} - 1 + row_number() over (order by subject, object), subject, object
            from (select subject, object from r.kg_edges where predicate = 'biolink:has_part'
                  except
                  select subject, object from f.kg_edges where predicate = 'biolink:has_part')""")
        added, rows = connection.execute(
            f"select count(*) filter (where id >= {ADDED_ROWS_FROM}), count(*) from media_ingredients"
        ).fetchall()[0]
    finally:
        connection.close()
    return {"tables": list(BASELINE_TABLES), "has_part_rows_added": int(added), "media_ingredients_rows": int(rows)}


def has_part_edges(edges_tsv: Path) -> dict[str, Any]:
    """Count a snapshot's ``biolink:has_part`` edges and hash their sorted subject-object pairs.

    A row ends at a line feed only: the edge files carry a carriage return inside some rows.
    """
    pairs: set[tuple[bytes, bytes]] = set()
    edge_rows = has_part_rows = 0
    with edges_tsv.open("rb") as handle:
        header = handle.readline().rstrip(b"\r\n").split(b"\t")
        subject, predicate, target = (header.index(name) for name in (b"subject", b"predicate", b"object"))
        for line in handle:
            edge_rows += 1
            cells = line.rstrip(b"\n").split(b"\t")
            if len(cells) > max(subject, predicate, target) and cells[predicate] == b"biolink:has_part":
                has_part_rows += 1
                pairs.add((cells[subject], cells[target]))
    listing = b"\n".join(b"\t".join(pair) for pair in sorted(pairs))
    return {"edge_rows": edge_rows, "has_part_rows": has_part_rows, "distinct_pairs": len(pairs),
            "pairs_sha256": hashlib.sha256(listing).hexdigest()}


def arm_summary(results: dict[str, Any]) -> dict[str, Any]:
    """Each arm's entry count and, per factor, the entries that hold it and its value statistics."""
    summary = {}
    for arm, body in results["arms"].items():
        summary[arm] = {
            "media_count": body.get("media_count"),
            "factors": [
                {"name": factor["name"], "n_media": factor.get("n_media"),
                 **{key: (factor.get("stats") or {}).get(key) for key in STATISTICS}}
                for factor in body["factors"]
            ],
        }
    return summary


def differences(frozen: dict[str, Any], rebuilt: dict[str, Any]) -> dict[str, Any]:
    """Say, per arm, whether the two databases agree and, where they do not, in what."""
    report: dict[str, Any] = {}
    for arm in sorted(frozen):
        first, second = frozen[arm], rebuilt[arm]
        if first == second:
            report[arm] = {"equal": True}
            continue
        one = {factor["name"]: factor for factor in first["factors"]}
        two = {factor["name"]: factor for factor in second["factors"]}
        shared = [name for name in one if name in two]
        report[arm] = {
            "equal": False,
            "media_count": {"frozen": first["media_count"], "rebuilt": second["media_count"]},
            "factor_order": {"frozen": list(one), "rebuilt": list(two)},
            "same_factors": set(one) == set(two),
            "n_media": {name: {"frozen": one[name]["n_media"], "rebuilt": two[name]["n_media"]} for name in shared},
            "value_statistics_equal": all(
                one[name][key] == two[name][key] for name in shared for key in STATISTICS
            ),
        }
    return report


def _snapshot(text: str) -> tuple[str, str]:
    label, _, path = text.partition("=")
    if not label or not path:
        raise argparse.ArgumentTypeError("a snapshot is given as LABEL=PATH")
    return label, path


def _run_baseline(repository: Path, database: Path, design: str, out: Path, label: str) -> dict[str, Any]:
    """Run the baseline script on one database into ``out/label`` and return its results."""
    target = out / label
    done = subprocess.run(
        [sys.executable, str(repository / SCRIPT), "--duckdb-path", str(database),
         "--mga-factors", str(repository / design), "--output-dir", str(target)],
        cwd=repository, capture_output=True, text=True, check=False,
    )
    (out / f"{label}.log").write_text(done.stdout + done.stderr, encoding="utf-8")
    if done.returncode != 0:
        raise SystemExit(f"the run on the {label} database failed; see {out / (label + '.log')}")
    results: dict[str, Any] = json.loads((target / "RESULTS.json").read_text(encoding="utf-8"))
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--repository", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--data-root", type=Path, help="default: the repository")
    parser.add_argument("--frozen", default=DATABASES["frozen"])
    parser.add_argument("--rebuilt", default=DATABASES["rebuilt"])
    parser.add_argument("--snapshot", type=_snapshot, action="append",
                        help="LABEL=PATH of an edge file; default: the two pinned snapshots")
    parser.add_argument("--mga-factors", default=DESIGN_FILE)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--record", type=Path, help="also write the comparison here")
    args = parser.parse_args(argv)

    repository = args.repository.resolve()
    data_root = (args.data_root or repository).resolve()
    out = args.out.resolve()
    for root in dict.fromkeys((repository, data_root)):
        for protected in (root / "outputs", root / "data"):
            if out == protected or protected in out.parents:
                raise SystemExit(f"--out must not be under {protected}")
    if out.exists():
        raise SystemExit(f"--out exists already: {out}")
    databases = {"frozen": args.frozen, "rebuilt": args.rebuilt}
    for label, relative in databases.items():
        if Path(str(data_root / relative) + ".wal").exists():
            raise SystemExit(f"a WAL is present beside the {label} database; not opening it")
    out.mkdir(parents=True)

    report: dict[str, Any] = {
        **HEADER,
        "script": SCRIPT,
        "script_sha256": sha256_of(repository / SCRIPT),
        "design_file": {"path": args.mga_factors, "sha256": sha256_of(repository / args.mga_factors)},
        "databases": {},
        "outputs": {},
    }
    for label, relative in databases.items():
        database = data_root / relative
        target = out / label
        results = _run_baseline(repository, database, args.mga_factors, out, label)
        report["databases"][label] = {
            "path": relative,
            "bytes": database.stat().st_size,
            "sha256": sha256_of(database),
            "rows": table_counts(database),
            "media_ingredients_by_source": media_ingredient_sources(database),
            "arms": arm_summary(results),
        }
        report["outputs"][label] = {}
        for name, archived in COMPARED:
            produced = sha256_of(target / name)
            report["outputs"][label][name] = {
                "sha256": produced,
                "archived": archived,
                "equals_archived": produced == sha256_of(data_root / archived),
            }
    report["outputs_equal_between_databases"] = {
        name: report["outputs"]["frozen"][name]["sha256"] == report["outputs"]["rebuilt"][name]["sha256"]
        for name, _ in COMPARED
    }
    report["differences"] = differences(report["databases"]["frozen"]["arms"], report["databases"]["rebuilt"]["arms"])
    frozen_database, rebuilt_database = (data_root / databases[label] for label in ("frozen", "rebuilt"))
    report["concentration_rows"] = {
        "what": (
            "The concentration rows of the rebuilt database, by whether the frozen database holds the same row "
            "under its own number. The loader of the frozen build numbered these rows from 100,000, and "
            "INSERT OR IGNORE dropped a row whose number another row held; the loader has numbered them from "
            "10,000,000 since #437."
        ),
        **missing_concentration_rows(frozen_database, rebuilt_database),
    }
    scratch = frozen_with_complete_has_part(frozen_database, rebuilt_database, out / f"{ATTRIBUTION}.duckdb")
    results = _run_baseline(repository, out / f"{ATTRIBUTION}.duckdb", args.mga_factors, out, ATTRIBUTION)
    digests = {name: sha256_of(out / ATTRIBUTION / name) for name, _ in COMPARED}
    report["attribution"] = {
        "what": (
            "The baseline on a scratch database: the frozen database's copies of the tables the baseline "
            "reads, plus one media_ingredients row for each biolink:has_part edge that the rebuilt database "
            "holds and the frozen one lacks. No concentration row is added, and organisms and organism_media "
            "are the frozen database's."
        ),
        **scratch,
        "arms": arm_summary(results),
        "outputs": {
            name: {
                "sha256": digest,
                "equals_complete_load": digest == report["outputs"]["rebuilt"][name]["sha256"],
                "equals_archived": digest == report["outputs"]["frozen"][name]["sha256"],
            }
            for name, digest in digests.items()
        },
        "missing_has_part_rows_alone_give_the_complete_load_outputs": all(
            digest == report["outputs"]["rebuilt"][name]["sha256"] for name, digest in digests.items()
        ),
    }
    report["has_part_edges_in_snapshots"] = {
        label: {"path": relative, **has_part_edges(data_root / relative)}
        for label, relative in (args.snapshot or list(SNAPSHOTS.items()))
    }
    text = json.dumps(report, indent=2) + "\n"
    (out / "comparison.json").write_text(text, encoding="utf-8")
    if args.record is not None:
        args.record.parent.mkdir(parents=True, exist_ok=True)
        args.record.write_text(text, encoding="utf-8")
    print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
