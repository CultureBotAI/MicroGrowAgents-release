"""Rerun arm B of the deterministic baseline on media only, without the stock solutions and template.

Purpose: post-hoc check of what the 152 other entries change. The selection functions are the maintained
         ones; only the set of entries going in differs. The archived results are not touched. Arm A is
         recorded too, so that the factor-selection drawing can be redrawn without the database.
Inputs:  --data-root: a checkout that holds data/processed/microgrow.duckdb (not distributed). Read only.
Outputs: provenance/reproduction/det_md_b_media_only_2026-12-03.json (must not exist)
Serves:  the release records (PR #1904). Date: 2026-12-03.
Usage:   uv run --extra analysis python scripts/adhoc/record_det_md_b_media_only_20261203.py --data-root DIR
"""

from __future__ import annotations

import argparse
import hashlib
import json
import statistics
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts/ablation"))

OUTPUT = REPO / "provenance/reproduction/det_md_b_media_only_2026-12-03.json"
DATABASE = "data/processed/microgrow.duckdb"
REFERENCE = "provenance/prereg/reference_v1.json"
DRAWING = "provenance/sensitivity/det_md_factor_selection_chemical_identity.png"


def sha256(path: Path) -> str:
    """SHA-256 of a file, read in pieces because the database is several GB."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while piece := handle.read(1 << 20):
            digest.update(piece)
    return digest.hexdigest()


def cobalt_rows(connection: Any, entries: set[str]) -> dict[str, int]:
    """Media that give CoCl2 in g/L, and how many of them also add a trace, mineral or metal mix by volume."""
    listed = ",".join(f"'{entry}'" for entry in sorted(entries))
    join = f"FROM media_ingredients mi JOIN ingredients i ON i.id = mi.ingredient_id WHERE mi.media_id IN ({listed}) AND "
    cobalt = {row[0] for row in connection.execute(
        f"SELECT mi.media_id {join} lower(i.name) LIKE 'cocl2%' AND mi.grams_per_liter IS NOT NULL").fetchall()}
    stock = {row[0] for row in connection.execute(
        f"SELECT mi.media_id {join} mi.unit = 'ml' AND regexp_matches(lower(i.name), 'trace|mineral|metal')").fetchall()}
    return {"media_with_an_amount": len(cobalt), "of_these_also_adding_a_trace_mix_by_volume": len(cobalt & stock)}


def sodium_chloride_rows(connection: Any, entries: set[str]) -> dict[str, Any]:
    """How many media list NaCl twice with one amount at exactly 1 g/L, and the median without those amounts."""
    listed = ",".join(f"'{entry}'" for entry in sorted(entries))
    amounts: dict[str, list[float]] = {}
    for entry, grams in connection.execute(
            "SELECT mi.media_id, mi.grams_per_liter FROM media_ingredients mi JOIN ingredients i ON i.id = mi.ingredient_id "
            f"WHERE mi.media_id IN ({listed}) AND lower(i.name) = 'nacl' AND mi.grams_per_liter IS NOT NULL").fetchall():
        amounts.setdefault(entry, []).append(float(grams))
    kept = [value for values in amounts.values() for value in values if len(values) == 1 or value != 1.0]
    return {"media_with_an_amount": len(amounts), "listing_it_twice": sum(len(values) > 1 for values in amounts.values()),
            "of_these_with_one_amount_of_1_g_per_L": sum(len(values) > 1 and 1.0 in values for values in amounts.values()),
            "median_g_per_L": statistics.median(value for values in amounts.values() for value in values),
            "median_without_those_amounts_g_per_L": statistics.median(kept)}


def without_trace_mix_cobalt(records: Any) -> Any:
    """The ingredient records without CoCl2 in media that also add a trace, mineral or metal mix by volume."""
    names = records.ingredient_name.str.lower()
    mixes = set(records.media_id[(records.unit == "ml") & names.str.contains("trace|mineral|metal")])
    return records[~(names.str.startswith("cocl2") & records.media_id.isin(mixes))]


def record(data_root: Path) -> dict[str, Any]:
    """The selection on all entries and on media only, then without Tris-name matches or CoCl2 from trace mixes."""
    import det_md_baseline as det_md
    import duckdb

    historical = json.loads((REPO / REFERENCE).read_text(encoding="utf-8"))["historical_factors"]
    carbon = "|".join(det_md.C1_PATTERNS)
    with duckdb.connect(str(data_root / DATABASE), read_only=True) as connection:
        organisms = det_md.fetch_methylotroph_media(connection)
        every = det_md.fetch_c1_media(connection)
        tris = {row[0] for row in connection.execute(
            "SELECT mi.media_id FROM media_ingredients mi JOIN ingredients i ON i.id = mi.ingredient_id "
            f"WHERE regexp_matches(lower(i.name), '({carbon})') GROUP BY mi.media_id "
            "HAVING bool_and(lower(i.name) LIKE 'trishydroxymethyl%')").fetchall()}
        media = {entry for entry in every if entry.startswith("mediadive.medium:")}
        inputs = {"arm_a": organisms, "arm_b_as_published": every, "arm_b_media_only": media,
                  "arm_b_media_only_without_tris_name_matches": media - tris}
        cobalt = {"arm_a": cobalt_rows(connection, organisms), "arm_b_media_only": cobalt_rows(connection, media)}
        salt = {"arm_a": sodium_chloride_rows(connection, organisms), "arm_b_media_only": sodium_chloride_rows(connection, media)}
        ingredients = {name: (entries, det_md.fetch_ingredient_records(connection, entries)) for name, entries in inputs.items()}
        for name in ("arm_a", "arm_b_media_only"):
            ingredients[f"{name}_without_cocl2_from_trace_mixes"] = (inputs[name], without_trace_mix_cobalt(ingredients[name][1]))
        runs: dict[str, Any] = {}
        for name, (entries, records) in ingredients.items():
            factors = sorted(det_md.rank_candidate_factors(records),
                             key=lambda factor: (-factor["n_media"], factor["name"]))
            metrics = det_md.compute_metrics(historical, {"factors": factors})
            runs[name] = {
                "entries": len(entries),
                "factors": [{"name": f["name"], "entries": f["n_media"], **f["stats"]} for f in factors],
                "overlap_by_chemical_identity": {"shared": metrics["shared_factors"], "jaccard": metrics["M1_factor_jaccard"]},
                "overlap_with_ammonium_grouped": {"shared": metrics["shared_functional_buckets"],
                                                  "jaccard": metrics["M1_functional_bucket_jaccard"]},
            }
    return {
        "schema_version": 1,
        "record_date": "2026-12-03",
        "generator": "scripts/adhoc/record_det_md_b_media_only_20261203.py",
        "status": "post hoc: the archived results are unchanged",
        "selection_code": "scripts/ablation/det_md_baseline.py",
        "source": {"path": DATABASE, "sha256": sha256(data_root / DATABASE),
                   "availability": "not distributed; see docs/DATABASE_SNAPSHOT.md"},
        "historical_selection": historical,
        "drawing": {"path": DRAWING, "sha256": sha256(REPO / DRAWING), "drawn_by": "render_figure_s2 in the selection code",
                    "shows": "arm_a and arm_b_as_published, by chemical identity"},
        "units": "p25, median and p75 of each factor's recorded amounts, in the unit given",
        "stock_solution_amounts": {
            "note": "The database lists the ingredients of a stock solution inside each medium at the stock's own concentration. "
                    "Nearly all CoCl2 amounts are of that kind, and so are the 1 g/L amounts in arm B media that list NaCl twice: all "
                    "those media also add a trace mix. The CoCl2 ranges, and arm B's NaCl range, are therefore not concentrations in the "
                    "medium. CoCl2 is selected only because of these amounts: see the runs without CoCl2 from trace mixes. In arm B, "
                    "Thiamin then takes its place. It comes mostly from vitamin mixes, and without it NaHCO3 is next, as published.",
            "cocl2": cobalt, "nacl": salt},
        "runs": runs,
    }


def main() -> None:
    """Write the record; refuse to replace one that exists."""
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--data-root", type=Path, default=REPO)
    result = record(ap.parse_args().data_root)
    with OUTPUT.open("x", encoding="utf-8") as handle:
        handle.write(json.dumps(result, indent=2) + "\n")
    print(f"wrote {OUTPUT.relative_to(REPO)}")


if __name__ == "__main__":
    main()
