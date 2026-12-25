"""Deterministic literature/MediaDive baseline (Det-MD) for the MicroGrowAgents ablation.

Purpose
-------
Build a non-agentic baseline that selects the 6 design factors and concentration
ranges from MediaDive + MP-base + nothing else, then compare to MGA's actual
agentic choice. This script is referenced by the Patterns revision in
manuscript/MicroGrowAgents_v8/p3_det_md_ablation_design.md.

Two arms:
  - Det-MD-A: filter to media that the DuckDB documents as supporting a
    methylotroph organism (genus prefix match: Methylorubrum, Methylobacterium,
    Methylobacillus, Methylophilus, Methylopila, Methylocystis, Methylocella,
    Methylomonas, Methylococcus, Methylosinus, Methylocaldum, Methyloferula,
    Methylobacter, Methylomicrobium, Methylotenera). Primary arm.
  - Det-MD-B: filter to media that contain at least one C1 carbon source
    (methanol, formate, methylamine, formaldehyde). Robustness check.

Outputs (default --output-dir outputs/ablation_det_md_chemical_identity/; the archived
manuscript-reported run in outputs/ablation_det_md/ is never the default, see #718/#741):
  - RESULTS.json: M1-M5 metrics + selected factors + ranges per arm + git hash.
  - METRICS.json: the comparison metrics alone (no git hash) -- the bytewise replay target.
  - factor_det_md_A.json, factor_det_md_B.json: same shape as MGA's
    factors_v15_maxpro.json (so the existing MaxPro generator can be re-run on
    them if/when needed).
  - figure_s2_factor_ranges.{png,pdf}: per-factor concentration-range plot.

Pre-registration discipline
---------------------------
This script's output depends ONLY on:
  - data/raw/mediadive/... (frozen 2025-12-22)
  - data/processed/microgrow.duckdb (frozen 2026-06-19)
  - data/designs/MP_latinhypercube/factors_v15_maxpro.json (MGA's chosen factors)
  - data/processed/mp_medium_ingredient_properties_with_roles.csv (MGA's fixed list)
  - outputs/round2_mc_pareto/mc_pareto_membership.tsv (Round-2 outcomes)

The script's logic (genus list, fixed-ingredient exclusion rules, percentile
bounds, fallback rules) is intended to be locked via git tag `ablation-prereg-v1`
BEFORE the script is run; the commit hash is recorded in RESULTS.json so any
reader can verify the version that produced the numbers reported in the manuscript.

Usage
-----
    python scripts/ablation/det_md_baseline.py --output-dir outputs/ablation_det_md_chemical_identity
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import unicodedata
from pathlib import Path

import duckdb
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def normalize_ingredient_name(name: str) -> str:
    """Lowercase + strip unicode subscripts/hydration markers for filter matching."""
    s = str(name).lower()
    # Normalize unicode subscript digits (e.g. ₂ → 2)
    s = unicodedata.normalize("NFKD", s)
    s = s.replace("·", " ").replace("ᐧ", " ").replace("×", " x ").replace("\xa0", " ")
    # Collapse hydration like "x 7 h2o", "·7h2o", "(7h2o)"
    import re as _re
    s = _re.sub(r"\bx\s*\d+\s*h2o\b", "", s)
    s = _re.sub(r"\s+", " ", s).strip()
    return s

REPO_ROOT = Path(__file__).resolve().parents[2]

# Methylotroph genera. Locked list. Do NOT edit without re-tagging.
METHYLOTROPH_GENERA = [
    "Methylorubrum", "Methylobacterium", "Methylobacillus", "Methylophilus",
    "Methylopila", "Methylocystis", "Methylocella", "Methylomonas",
    "Methylococcus", "Methylosinus", "Methylocaldum", "Methyloferula",
    "Methylobacter", "Methylomicrobium", "Methylotenera",
]

# Ingredient names treated as fixed (MP-base trace metals, buffer, infrastructure).
# Excluded from variable-factor candidates. Substring match, case-insensitive.
FIXED_OR_INFRASTRUCTURE_PATTERNS = [
    "distilled water", "agar", "yeast extract",  # infrastructure / gelling
    "mgso4", "mgcl2", "feso4", "fecl3", "fe(", "fe ", "fe-",
    "znso4", "zncl2", "mncl2", "mnso4",
    "cacl2", "ca(no3)2",
    "h3bo3", "boric",
    "nicl2", "ni(",
    "na2moo4", "moo4", "molybdat",
    "cuso4", "cucl2",
    "na2seo3", "seo3",
    "na2wo4",
    "kcl",  # not in MP base proper, but a common trace; conservative
    "pipes", "hepes", "tris", "mops",  # buffers
    "edta",  # chelator
    "vitamin", "thiamine", "biotin", "pantothen", "pyridox", "riboflav", "cobalamin", "folate", "nicotin", "p-aminobenz", "lipoic",
    "trace element", "trace metal",  # bulk-trace columns when present
    "sodium citrate", "citrate",  # MP-base chelator/buffer
    "co2",  # gas
]

# C1 carbon sources for Det-MD-B robustness arm.
C1_PATTERNS = ["methanol", "formate", "methylamin", "formaldehyde"]

# Phosphate ingredient names (combined into a single Total_Phosphate factor).
PHOSPHATE_PATTERNS = ["kh2po4", "k2hpo4", "na2hpo4", "nah2po4", "h3po4"]


def is_fixed(name: str) -> bool:
    lo = normalize_ingredient_name(name)
    return any(p in lo for p in FIXED_OR_INFRASTRUCTURE_PATTERNS)


def is_phosphate(name: str) -> bool:
    lo = normalize_ingredient_name(name)
    return any(p in lo for p in PHOSPHATE_PATTERNS)


def fetch_methylotroph_media(conn: duckdb.DuckDBPyConnection) -> set[str]:
    pat = "|".join(METHYLOTROPH_GENERA)
    rows = conn.execute(f"""
        SELECT DISTINCT om.media_id
        FROM organism_media om
        JOIN organisms o ON o.id = om.organism_id
        WHERE regexp_matches(o.name, '^({pat}) ')
    """).fetchall()
    return {r[0] for r in rows}


def fetch_c1_media(conn: duckdb.DuckDBPyConnection) -> set[str]:
    pat = "|".join(C1_PATTERNS)
    rows = conn.execute(f"""
        SELECT DISTINCT mi.media_id
        FROM media_ingredients mi
        JOIN ingredients i ON i.id = mi.ingredient_id
        WHERE regexp_matches(LOWER(i.name), '({pat})')
    """).fetchall()
    return {r[0] for r in rows}


def fetch_ingredient_records(conn: duckdb.DuckDBPyConnection, media_ids: set[str]) -> pd.DataFrame:
    """Return media × ingredient rows with mmol_per_liter (when known)."""
    if not media_ids:
        return pd.DataFrame()
    placeholders = ",".join(f"'{m}'" for m in media_ids)
    return conn.execute(f"""
        SELECT mi.media_id, mi.ingredient_id, i.name AS ingredient_name,
               i.chebi_id, mi.amount, mi.unit,
               mi.grams_per_liter, mi.mmol_per_liter, mi.role
        FROM media_ingredients mi
        JOIN ingredients i ON i.id = mi.ingredient_id
        WHERE mi.media_id IN ({placeholders})
    """).fetch_df()


def rank_candidate_factors(df: pd.DataFrame, n_top: int = 6) -> list[dict]:
    """Bucket phosphate-source ingredients together; rank others by raw frequency.

    Concentration ranges are reported as g/L median/IQR within the dominant
    unit's records (mmol/L is unreliable in the source DuckDB because most
    ingredients lack real molecular_weight values; the few that have MW are
    populated with a sentinel 100.0 g/mol). Reviewers can map to mM externally
    using ingredient-specific MW from PubChem if a precise interval matters."""
    df = df.copy()
    df["bucket"] = df["ingredient_name"].apply(
        lambda n: "Total_Phosphate" if is_phosphate(str(n)) else str(n)
    )
    # Exclude fixed/infrastructure (keep the phosphate bucket)
    mask = df["bucket"].apply(lambda b: b == "Total_Phosphate" or not is_fixed(b))
    df = df[mask]
    counts = df.groupby("bucket")["media_id"].nunique().sort_values(ascending=False)
    top = []
    for bucket, n_media in counts.items():
        if len(top) >= n_top:
            break
        if n_media < 2:
            continue
        sub = df[df["bucket"] == bucket]
        # Pick dominant unit and report g/L stats inside it; otherwise raw amount
        gpl = sub["grams_per_liter"].dropna().astype(float)
        amount = sub.dropna(subset=["amount"]).copy()
        amount["amount_f"] = pd.to_numeric(amount["amount"], errors="coerce")
        amount = amount.dropna(subset=["amount_f"])
        if not gpl.empty:
            stats = {"unit": "g/L", "n": int(gpl.shape[0]),
                     "p25": float(gpl.quantile(0.25)),
                     "median": float(gpl.median()),
                     "p75": float(gpl.quantile(0.75))}
        elif not amount.empty:
            # Group by unit, pick most common
            unit_mode = amount["unit"].mode()
            unit = unit_mode.iloc[0] if not unit_mode.empty else None
            vals = amount[amount["unit"] == unit]["amount_f"]
            stats = {"unit": str(unit) if unit else "unspecified",
                     "n": int(vals.shape[0]),
                     "p25": float(vals.quantile(0.25)) if vals.shape[0] else None,
                     "median": float(vals.median()) if vals.shape[0] else None,
                     "p75": float(vals.quantile(0.75)) if vals.shape[0] else None}
        else:
            stats = {"unit": None, "n": 0, "p25": None, "median": None, "p75": None}
        top.append({"name": bucket, "n_media": int(n_media), "stats": stats})
    return top


def factor_jaccard(mga_factors: list[str], det_factors: list[str]) -> float:
    A, B = set(mga_factors), set(det_factors)
    if not (A | B):
        return float("nan")
    return len(A & B) / len(A | B)


def factor_canonical(name: str) -> str:
    """Canonicalize MGA + Det-MD factor names for comparison."""
    n = name.strip().lower()
    if "phosphate" in n or n.startswith("kh2po4") or n.startswith("k2hpo4") or "na2hpo4" in n:
        return "phosphate"
    if "(nh4)2so4" in n or "nh42so4" in n or "ammonium sulfate" in n:
        return "(NH4)2SO4"
    if "cocl2" in n or n.startswith("cocl"):
        return "CoCl2"
    if "succinate" in n or n == "sodium succinate":
        return "succinate"
    if "methanol" in n:
        return "methanol"
    if "pqq" in n or "pyrroloquin" in n:
        return "PQQ"
    if "glucose" in n:
        return "glucose"
    if "yeast extract" in n:
        return "yeast extract"
    if "peptone" in n:
        return "peptone"
    if "nh4cl" in n or "ammonium chloride" in n:
        return "NH4Cl"
    return n


#: Functional buckets for the SECONDARY comparison: "did both pipelines choose to vary
#: an ammonium source?" is a different question from "did they choose the same salt?",
#: and #718 found the two had been conflated by accident (NH4Cl canonicalized to
#: (NH4)2SO4). The primary metric is chemical identity; this reading is reported beside
#: it, with the bucket named, so a reader can see which question a number answers.
FUNCTIONAL_BUCKETS: dict[str, list[str]] = {
    "ammonium_source": ["(NH4)2SO4", "NH4Cl"],
}
_BUCKET_OF = {member: bucket for bucket, members in FUNCTIONAL_BUCKETS.items() for member in members}


def factor_functional_bucket(canonical_name: str) -> str:
    return _BUCKET_OF.get(canonical_name, canonical_name)


def compute_metrics(mga_factor_names: list[str], det_arm: dict) -> dict:
    det_names = [factor_canonical(f["name"]) for f in det_arm["factors"]]
    mga_names = [factor_canonical(f) for f in mga_factor_names]
    det_buckets = [factor_functional_bucket(n) for n in det_names]
    mga_buckets = [factor_functional_bucket(n) for n in mga_names]
    return {
        "M1_factor_jaccard": factor_jaccard(mga_names, det_names),
        "M2_contingency": {
            mga: (mga in det_names) for mga in mga_names
        },
        "det_only_factors": sorted(set(det_names) - set(mga_names)),
        "mga_only_factors": sorted(set(mga_names) - set(det_names)),
        "shared_factors": sorted(set(mga_names) & set(det_names)),
        "M1_functional_bucket_jaccard": factor_jaccard(mga_buckets, det_buckets),
        "shared_functional_buckets": sorted(set(mga_buckets) & set(det_buckets)),
        # #742: the bucket reading gets its own contingency so a reader taking that reading
        # has a table to go with the Jaccard. Keyed by the MGA factor, like M2_contingency,
        # so the two tables align row for row and two factors sharing a bucket cannot
        # collapse into one key (#801); the factor's bucket is recorded beside it.
        "M2_functional_bucket_contingency": {
            mga: (factor_functional_bucket(mga) in det_buckets) for mga in mga_names
        },
        "functional_bucket_of": {mga: factor_functional_bucket(mga) for mga in mga_names},
        "functional_buckets": FUNCTIONAL_BUCKETS,
    }


def winner_factor_coverage(
    det_arm: dict,
    mga_factor_names: list[str],
) -> dict:
    """Reduced M5: of MGA's 6 factors, which would Det-MD have varied at all?
    Since concentration ranges across MediaDive media are in heterogeneous units
    that cannot be reliably normalized (most ingredients lack real molecular_weight
    in the source DuckDB), we report factor-coverage rather than range-admissibility.
    Range comparison is reported descriptively on shared factors instead (see Table S4)."""
    det_canon = {factor_canonical(f["name"]) for f in det_arm["factors"]}
    det_buckets = {factor_functional_bucket(c) for c in det_canon}
    return {
        "mga_factors": mga_factor_names,
        "coverage": {f: (factor_canonical(f) in det_canon) for f in mga_factor_names},
        "n_covered_of_6": int(sum(1 for f in mga_factor_names if factor_canonical(f) in det_canon)),
        # #742: the same count under the named functional-bucket reading.
        "coverage_functional_bucket": {f: (factor_functional_bucket(factor_canonical(f)) in det_buckets) for f in mga_factor_names},
        "n_covered_of_6_functional_bucket": int(
            sum(1 for f in mga_factor_names if factor_functional_bucket(factor_canonical(f)) in det_buckets)
        ),
    }


def find_round2_design_table() -> Path | None:
    """The table carrying round 2's executed factor levels, for RESULTS.json metadata only.

    Round 2 executed the 2026-01-29 matrix (methanol bound 500 mM), not the round-1 v10
    matrix. This used to name design_matrix_v10_CORRECTED.csv, the round-1 matrix with
    Methanol and Succinate swapped (#1216). Nothing in this script reads the table.
    """
    p = (
        REPO_ROOT / "data" / "experimental" / "plate_designs_v10_maxprooptblock_long__round2_results"
        / "condition_design_outputs_merged.csv"
    )
    return p if p.exists() else None


def git_commit_hash() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, text=True
        ).strip()
    except Exception:
        return "unknown"


def git_is_clean() -> bool:
    try:
        out = subprocess.check_output(
            ["git", "status", "--porcelain"], cwd=REPO_ROOT, text=True
        )
        return out.strip() == ""
    except Exception:
        return False


def render_figure_s2(
    mga_factors_json: Path,
    arms: dict,
    out_dir: Path,
) -> None:
    """Factor SELECTION comparison across arms (Venn-like binary table).
    Range comparison was de-scoped because MediaDive concentrations live in
    heterogeneous units (g/L, ml, %(v/v), mM) and MW data is mostly a sentinel
    100.0 g/mol; mapping all to mM would manufacture precision that is not in
    the source data. The qualitative range overlap on shared factors is reported
    in RESULTS.json with explicit unit annotations."""
    with open(mga_factors_json) as fh:
        mga = json.load(fh)
    mga_names = [factor_canonical(f["name"]) for f in mga]
    arm_names = list(arms.keys())
    # Selection table: rows = MGA factors, columns = [MGA] + arm_names; values 0/1
    matrix = np.zeros((len(mga_names), 1 + len(arm_names)), dtype=int)
    matrix[:, 0] = 1  # MGA always selects its own
    for j, arm_name in enumerate(arm_names, start=1):
        det_canon = {factor_canonical(f["name"]) for f in arms[arm_name]["factors"]}
        for i, mga in enumerate(mga_names):
            matrix[i, j] = 1 if mga in det_canon else 0

    fig, ax = plt.subplots(figsize=(6, 0.6 * len(mga_names) + 1.5))
    ax.imshow(matrix, cmap="Blues", vmin=0, vmax=1, aspect="auto")
    ax.set_xticks(range(1 + len(arm_names)))
    ax.set_xticklabels(["MGA"] + arm_names, rotation=0)
    ax.set_yticks(range(len(mga_names)))
    ax.set_yticklabels(mga_names)
    for i in range(matrix.shape[0]):
        for j in range(matrix.shape[1]):
            v = matrix[i, j]
            ax.text(j, i, "yes" if v else "no",
                    ha="center", va="center",
                    color="white" if v else "black", fontsize=9)
    ax.set_title("Factor selection: MGA (agentic) vs Det-MD baselines\n"
                 "(Det-MD-A: methylotroph organism filter; Det-MD-B: C1 carbon source filter)",
                 fontsize=10)
    plt.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(out_dir / f"figure_s2_factor_selection.{ext}", dpi=160, bbox_inches="tight")
    plt.close(fig)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    # #741: never default into outputs/ablation_det_md/ -- that is the archived,
    # manuscript-reported run, and since #718 a bare invocation would replace its
    # Det-MD-B Jaccard 0.333 with 0.20. The replay commands pass --output-dir explicitly.
    parser.add_argument("--output-dir", type=Path,
                        default=REPO_ROOT / "outputs" / "ablation_det_md_chemical_identity")
    parser.add_argument("--duckdb-path", type=Path,
                        default=REPO_ROOT / "data" / "processed" / "microgrow.duckdb")
    parser.add_argument("--mga-factors", type=Path,
                        default=REPO_ROOT / "data" / "designs" / "MP_latinhypercube" / "factors_v15_maxpro.json")
    args = parser.parse_args()

    args.output_dir.mkdir(parents=True, exist_ok=True)
    conn = duckdb.connect(str(args.duckdb_path), read_only=True)

    # Stage 1: Det-MD factor selection (independent of Round-2 outcomes).
    print("=" * 60)
    print("Det-MD-A (methylotroph organism filter)")
    print("=" * 60)
    media_A = fetch_methylotroph_media(conn)
    print(f"  Methylotroph media count: {len(media_A)}")
    rec_A = fetch_ingredient_records(conn, media_A)
    factors_A = rank_candidate_factors(rec_A)
    for f in factors_A:
        s = f["stats"]
        print(f"  {f['name']:32}  n_media={f['n_media']:3d}  "
              f"unit={s['unit']}  p25={s['p25']}  median={s['median']}  p75={s['p75']}  (n={s['n']})")

    print()
    print("=" * 60)
    print("Det-MD-B (C1 carbon source filter)")
    print("=" * 60)
    media_B = fetch_c1_media(conn)
    print(f"  C1-substrate media count: {len(media_B)}")
    rec_B = fetch_ingredient_records(conn, media_B)
    factors_B = rank_candidate_factors(rec_B)
    for f in factors_B:
        s = f["stats"]
        print(f"  {f['name']:32}  n_media={f['n_media']:3d}  "
              f"unit={s['unit']}  p25={s['p25']}  median={s['median']}  p75={s['p75']}  (n={s['n']})")

    # Stage 2: metrics vs MGA
    with open(args.mga_factors) as fh:
        mga_factors_raw = json.load(fh)
    mga_factor_names = [f["name"] for f in mga_factors_raw]

    arms = {
        "Det-MD-A": {
            "filter": "methylotroph organism (organism_media join)",
            "media_count": len(media_A),
            "factors": factors_A,
        },
        "Det-MD-B": {
            "filter": "C1 carbon source present in media_ingredients",
            "media_count": len(media_B),
            "factors": factors_B,
        },
    }
    metrics = {arm_name: compute_metrics(mga_factor_names, arm) for arm_name, arm in arms.items()}
    print("\n=== Metrics ===")
    print(json.dumps(metrics, indent=2, default=str))

    # M5 (reduced): factor coverage (since concentration unit normalization is unreliable)
    for arm_name in list(arms.keys()):
        arms[arm_name]["winner_factor_coverage"] = winner_factor_coverage(arms[arm_name], mga_factor_names)
    design_table = find_round2_design_table()
    design_table_meta = {"design_table_path": str(design_table) if design_table else None}

    # Figure S2
    try:
        render_figure_s2(args.mga_factors, arms, args.output_dir)
    except Exception as e:
        print(f"WARN: figure render failed: {e}")

    # Frozen MGA-comparable factor_det_md_*.json (so MaxPro can be re-run later)
    for arm_name, arm in arms.items():
        slug = arm_name.replace("-", "_")
        comparable = [
            {"name": f["name"],
             "min": (f["stats"].get("p25") if f["stats"] else None) or 0.0,
             "max": (f["stats"].get("p75") if f["stats"] else None) or 0.0,
             "unit": (f["stats"].get("unit") if f["stats"] else None) or "unspecified"}
            for f in arm["factors"]
        ]
        with open(args.output_dir / f"factor_{slug}.json", "w") as fh:
            json.dump(comparable, fh, indent=2)

    # RESULTS.json
    out = {
        "schema_version": 2,
        "git_commit": git_commit_hash(),
        "git_clean": git_is_clean(),
        "n_methylotroph_genera": len(METHYLOTROPH_GENERA),
        "methylotroph_genera": METHYLOTROPH_GENERA,
        "mga_factors": mga_factor_names,
        "arms": arms,
        "metrics": metrics,
        "design_table_meta": design_table_meta,
        "ablation_notes": [
            "Concentration ranges in MediaDive are in heterogeneous units (g/L, ml, %(v/v), mM); the source DuckDB's molecular_weight column is mostly a sentinel 100.0 g/mol, so mmol/L conversion is unreliable. We report factor SELECTION as the primary metric; concentration ranges are descriptive only (per-arm dominant unit, p25/median/p75).",
            "Det-MD-A: methylotroph organism filter via organism_media join (15 genera; 3,116 organisms; 37 distinct media).",
            "Det-MD-B: C1 carbon source filter via media_ingredients (methanol|formate|methylamine|formaldehyde; 301 distinct media).",
            "Pre-registration: lock the methylotroph genus list, fixed-ingredient pattern list, and top-N cutoff via git tag (e.g. ablation-prereg-v1) BEFORE comparing to Round-2 outcomes; record commit hash in RESULTS.json.",
            "#718: M1_factor_jaccard compares factors by CHEMICAL IDENTITY (NH4Cl and (NH4)2SO4 are distinct). The pre-registered code canonicalized NH4Cl to (NH4)2SO4 by an ordering accident, which is why the archived outputs/ablation_det_md/RESULTS.json reports Det-MD-B at 3 shared / Jaccard 0.333; that number is reproduced here, deliberately and labelled, as M1_functional_bucket_jaccard with the ammonium_source bucket named in functional_buckets.",
        ],
    }
    with open(args.output_dir / "RESULTS.json", "w") as fh:
        json.dump(out, fh, indent=2, default=str)
    # Pure-data copy of the comparison metrics: RESULTS.json embeds the git commit and
    # so cannot be a bytewise replay target; this file can.
    with open(args.output_dir / "METRICS.json", "w") as fh:
        json.dump(metrics, fh, indent=2, sort_keys=True)
    print(f"\nWrote {args.output_dir / 'RESULTS.json'} and METRICS.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
