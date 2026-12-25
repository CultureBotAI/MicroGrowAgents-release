"""Export the MediaDive evidence subsets of bundle E to tracked CSV files.

Why an export and not a checksum of the database
------------------------------------------------
`scripts/ablation/det_md_baseline.py` reads MediaDive out of
`data/processed/microgrow.duckdb`, and its docstring calls that file "frozen
2026-06-19". Nothing enforces that: the database is rebuildable (`just build-db`),
the test session builds it, it appears in no checksum manifest, and
`act:r2_det_md_ablation` records it as a replay *obstacle* rather than as a pinned
entity (#565). A pre-registration cannot inherit the word "frozen" from a docstring.

So the frozen artifact is the *export*, not the database. This script runs the two
pre-registered Det-MD filters verbatim -- the same SQL, the same 15-genus list, the
same C1 pattern. The local staging export is under `data/exports/` (ignored).
`freeze_evidence.py` copies its CSVs into the tracked `provenance/prereg/evidence_v1`
inventory. A rebuilt database cannot silently replace that frozen inventory.

Determinism: every query carries an explicit ORDER BY over its key columns, so the
byte output depends on the database contents and not on scan order.

Usage
-----
    uv run python scripts/prereg/export_mediadive_evidence.py
    uv run python scripts/prereg/export_mediadive_evidence.py --check
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts" / "ablation"))

DB_PATH = REPO_ROOT / "data" / "processed" / "microgrow.duckdb"
OUT_DIR = REPO_ROOT / "data" / "exports" / "evidence_bundle_agentic_v1"


def _media_query(genera: list[str]) -> str:
    pat = "|".join(genera)
    return f"""
        SELECT DISTINCT om.media_id
        FROM organism_media om
        JOIN organisms o ON o.id = om.organism_id
        WHERE regexp_matches(o.name, '^({pat}) ')
        ORDER BY om.media_id
    """


def _c1_query(patterns: list[str]) -> str:
    pat = "|".join(patterns)
    return f"""
        SELECT DISTINCT mi.media_id
        FROM media_ingredients mi
        JOIN ingredients i ON i.id = mi.ingredient_id
        WHERE regexp_matches(LOWER(i.name), '({pat})')
        ORDER BY mi.media_id
    """


def _ingredients_query(media_ids: list[str]) -> str:
    quoted = ",".join("?" for _ in media_ids) or "NULL"
    return f"""
        SELECT mi.media_id, mi.ingredient_id, i.name AS ingredient_name,
               i.chebi_id, mi.amount, mi.unit,
               mi.grams_per_liter, mi.mmol_per_liter, mi.role
        FROM media_ingredients mi
        JOIN ingredients i ON i.id = mi.ingredient_id
        WHERE mi.media_id IN ({quoted})
        ORDER BY mi.media_id, mi.ingredient_id, i.name, i.chebi_id,
                 mi.amount, mi.unit, mi.grams_per_liter, mi.mmol_per_liter, mi.role
    """


def _media_rows_query(media_ids: list[str]) -> str:
    quoted = ",".join("?" for _ in media_ids) or "NULL"
    return f"""
        SELECT m.id AS media_id, m.name, m.medium_type, m.ph_min, m.ph_max, m.source, m.reference
        FROM media m
        WHERE m.id IN ({quoted})
        ORDER BY m.id
    """


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build(out_dir: Path, *, db_path: Path = DB_PATH) -> dict:
    """Run both filters and write the four CSVs plus an export record."""
    import duckdb  # imported here so --check on a machine without the DB still reports cleanly
    from det_md_baseline import C1_PATTERNS, METHYLOTROPH_GENERA

    if not db_path.exists():
        raise FileNotFoundError(f"MediaDive DuckDB not present at {db_path}")

    out_dir.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(db_path), read_only=True)
    try:
        record: dict = {"arms": {}, "queries": {}}
        for arm, media_sql in (
            ("methylotroph", _media_query(METHYLOTROPH_GENERA)),
            ("c1", _c1_query(C1_PATTERNS)),
        ):
            media_ids = [r[0] for r in con.execute(media_sql).fetchall()]
            media_df = con.execute(_media_rows_query(media_ids), media_ids).fetch_df()
            ing_df = con.execute(_ingredients_query(media_ids), media_ids).fetch_df()
            media_path = out_dir / f"mediadive_{arm}_media.csv"
            ing_path = out_dir / f"mediadive_{arm}_ingredients.csv"
            media_df.to_csv(media_path, index=False, lineterminator="\n")
            ing_df.to_csv(ing_path, index=False, lineterminator="\n")
            record["arms"][arm] = {
                "n_media": len(media_ids),
                "n_ingredient_rows": int(ing_df.shape[0]),
                "media_csv": media_path.name,
                "ingredients_csv": ing_path.name,
                "media_csv_sha256": sha256_of(media_path),
                "ingredients_csv_sha256": sha256_of(ing_path),
            }
            record["queries"][arm] = " ".join(media_sql.split())
        record["source_database"] = {
            "path": str(db_path.relative_to(REPO_ROOT))
            if db_path.is_relative_to(REPO_ROOT)
            else db_path.name,
            "size_bytes": db_path.stat().st_size,
            "note": (
                "Source of the export, NOT a frozen component of bundle E. The database is "
                "rebuildable and is recorded as a replay obstacle rather than a pinned entity "
                "(#565); the tracked CSVs above are what the arms of #728 receive."
            ),
        }
        record["methylotroph_genera"] = METHYLOTROPH_GENERA
        record["c1_patterns"] = C1_PATTERNS
        record["filters_imported_from"] = "scripts/ablation/det_md_baseline.py"
        return record
    finally:
        con.close()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out-dir", type=Path, default=OUT_DIR)
    ap.add_argument(
        "--check",
        action="store_true",
        help="Re-export to a temporary directory and fail if the tracked CSVs differ.",
    )
    args = ap.parse_args(argv)

    if args.check:
        import tempfile

        if not DB_PATH.exists():
            # Environment-aware, like the agent-inventory check (#793): the database is
            # local-only, so CI cannot re-derive the export. Absence is reported, not failed.
            print(
                "SKIP: MediaDive DuckDB absent; the tracked export cannot be re-derived here. "
                "Run this check on a machine holding data/processed/microgrow.duckdb."
            )
            return 0
        with tempfile.TemporaryDirectory() as tmp:
            fresh = build(Path(tmp))
            problems = []
            for arm, got in fresh["arms"].items():
                for key in ("media_csv", "ingredients_csv"):
                    tracked = args.out_dir / Path(got[key]).name
                    if not tracked.exists():
                        problems.append(f"{tracked} missing from the tracked export")
                        continue
                    if sha256_of(tracked) != got[f"{key}_sha256"]:
                        problems.append(
                            f"{tracked} differs from a fresh export of the same filters"
                        )
            if problems:
                for p in problems:
                    print(f"DRIFT: {p}")
                print(
                    "\nThe tracked evidence export no longer matches what the pre-registered "
                    "filters produce against the current database. Do NOT silently re-export: "
                    "the arms of #728 were given the tracked bytes. Record what changed."
                )
                return 1
            print("OK: tracked MediaDive evidence export matches a fresh run of the same filters")
            return 0

    record = build(args.out_dir)
    record_path = args.out_dir / "EXPORT_RECORD.json"
    with open(record_path, "w") as fh:
        json.dump(record, fh, indent=2, sort_keys=True)
        fh.write("\n")
    for arm, info in record["arms"].items():
        print(
            f"{arm:14} media={info['n_media']:4d}  ingredient_rows={info['n_ingredient_rows']:6d}"
        )
    print(f"Wrote {record_path.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
