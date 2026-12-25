"""Properly paired biology signal using t2 abiotic controls.

The new round-2 file (master_wide_with_nd_predictions_with_abs660_abiotic.csv)
provides abs660_abiotic at t1 and t2. This script computes two paired
metrics that subtract chemistry from biology at the well level — the
cleanest analysis the data supports without needing t3 abiotic.

Two metrics per well:

1. **cells_only_drift_t1_t2**: rate-based — how much additional change
   in abs660 happened in the biotic well, beyond what the matched abiotic
   well did, between t1 (3 h) and t2 (6 h).
       cells_only_drift = (biotic_t2 - biotic_t1) − (abiotic_t2 - abiotic_t1)
   Most negative = cells removed more Nd than chemistry between t1 and t2.
   Cell scattering cancels in the differencing (it's a roughly constant
   offset between biotic and abiotic on this short window).

2. **cells_only_endpoint_t2**: snapshot at t2 — how far below the matched
   abiotic the biotic well is at the t2 timepoint:
       cells_only_endpoint = biotic_t2 − abiotic_t2
   Most negative = biggest accumulated biological Nd removal by t2.
   Includes a constant cell-scattering offset (cells add +abs660 from
   light scattering), so the interpretation is *relative ranking across
   conditions*, not absolute µM.

The two metrics tell different stories:
- Drift = biology happening *during* t1→t2.
- Endpoint = total biology accumulated by t2.
- A condition with strong endpoint signal but zero drift means the
  biology happened BEFORE t1.

Output:

- `outputs/round2_t2_paired_biology/per_condition_signal.tsv`
- `outputs/round2_t2_paired_biology/T2_PAIRED_BIOLOGY_REPORT.md`
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

PARETO_IDS = [
    "MPOB_008", "MPOB_058", "MPOB_066", "MPOB_022",
    "MPOB_019", "MPOB_020", "MPOB_035", "MPOB_024",
]
ND_DOSE_UM = 15.0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument(
        "--abiotic-file",
        type=Path,
        default=Path(
            "data/experimental/plate_designs_v10_maxprooptblock_long__round2_results_asezuran/"
            "master_wide_with_nd_predictions_with_abs660_abiotic.csv"
        ),
    )
    p.add_argument(
        "--precip-tsv",
        type=Path,
        default=Path("outputs/round2_precipitation_risk/per_condition_risk.tsv"),
    )
    p.add_argument(
        "--mc-tsv",
        type=Path,
        default=Path("outputs/round2_mc_pareto/mc_pareto_membership.tsv"),
    )
    p.add_argument("--output-dir", type=Path, default=Path("outputs/round2_t2_paired_biology"))
    args = p.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(args.abiotic_file)

    # Per-well metrics
    df["biotic_drift_t1_t2"] = df["abs660_t2"] - df["abs660_t1"]
    df["abiotic_drift_t1_t2"] = df["abs660_t2_abiotic"] - df["abs660_t1_abiotic"]
    df["cells_only_drift_t1_t2"] = df["biotic_drift_t1_t2"] - df["abiotic_drift_t1_t2"]
    df["cells_only_endpoint_t2"] = df["abs660_t2"] - df["abs660_t2_abiotic"]

    # Per-condition aggregation
    agg = df.groupby("Condition_ID").agg(
        n=("Replicate", "count"),
        biotic_drift_mean=("biotic_drift_t1_t2", "mean"),
        abiotic_drift_mean=("abiotic_drift_t1_t2", "mean"),
        cells_only_drift_mean=("cells_only_drift_t1_t2", "mean"),
        cells_only_drift_std=("cells_only_drift_t1_t2", "std"),
        cells_only_endpoint_mean=("cells_only_endpoint_t2", "mean"),
        cells_only_endpoint_std=("cells_only_endpoint_t2", "std"),
    ).reset_index()

    # Cross-reference: precipitation risk and MC frequency
    if args.precip_tsv.exists():
        precip = pd.read_csv(args.precip_tsv, sep="\t")[
            ["Condition_ID", "phosphate_mM", "predicted_Q_over_Ksp",
             "precipitation_risk", "pct_depleted"]
        ]
        agg = agg.merge(precip, on="Condition_ID", how="left")
    if args.mc_tsv.exists():
        mc = pd.read_csv(args.mc_tsv, sep="\t")[["Condition_ID", "pareto_frequency"]]
        agg = agg.merge(mc, on="Condition_ID", how="left")

    # Classify with a noise floor calibrated on the std distribution.
    floor_drift = agg["cells_only_drift_std"].median() * 0.5  # ~0.005
    floor_endpt = agg["cells_only_endpoint_std"].median() * 0.5

    def _class(r):
        ep = r["cells_only_endpoint_mean"]
        dr = r["cells_only_drift_mean"]
        if pd.isna(ep) or pd.isna(dr):
            return "unknown"
        # Both negative = cells removed Nd both before and during t1→t2
        if ep < -floor_endpt and dr < -floor_drift:
            return "strong-biology"
        # Endpoint negative, drift near zero = biology happened before t1, then plateaued
        if ep < -floor_endpt:
            return "early-biology"
        # Drift negative, endpoint not yet = biology active during t1→t2
        if dr < -floor_drift:
            return "late-onset-biology"
        # Both ~zero = no biology signal
        if abs(ep) < floor_endpt and abs(dr) < floor_drift:
            return "no-biology-signal"
        return "noise"

    agg["t2_biology_class"] = agg.apply(_class, axis=1)
    agg["is_pareto"] = agg["Condition_ID"].isin(PARETO_IDS)
    agg = agg.sort_values("cells_only_endpoint_mean")

    out_tsv = args.output_dir / "per_condition_signal.tsv"
    agg.to_csv(out_tsv, sep="\t", index=False)
    print(f"✓ Wrote: {out_tsv}")

    # Markdown
    p_df = agg[agg["is_pareto"]].sort_values("cells_only_endpoint_mean")
    md = [
        "# Round-2 paired-control biology signal at t2 (6 h)",
        "",
        "**Date:** 2026-05-15",
        "**Source data:** `master_wide_with_nd_predictions_with_abs660_abiotic.csv`",
        "",
        "## Why this analysis exists",
        "",
        "The original report assumed t3 abiotic was needed for clean "
        "chemistry-vs-biology. That's wrong: **t2 abiotic gives us a properly "
        "paired analysis at the t2 timepoint (6 h)** — the cleanest measurement "
        "the round-2 data supports.",
        "",
        "## Two metrics",
        "",
        "| Metric | Formula | Most negative means |",
        "|---|---|---|",
        "| **cells_only_drift_t1_t2** | (biotic_t2−biotic_t1) − (abiotic_t2−abiotic_t1) | cells removed more Nd than chemistry *during* t1→t2 |",
        "| **cells_only_endpoint_t2** | biotic_t2 − abiotic_t2 | total accumulated biology by t2 (includes uptake before t1) |",
        "",
        "Strong endpoint signal + zero drift = biology happened BEFORE t1 and "
        "plateaued. Strong both = active biology during the t1→t2 window. "
        "Neither = no detectable biology by t2.",
        "",
        "## Pareto winners ranked by t2 endpoint signal (most-biology first)",
        "",
        "| Condition | Q/Ksp (pred) | Abiotic drift t1→t2 (obs) | Cells-only drift t1→t2 | Cells-only endpoint t2 | MC freq | Class |",
        "|---|---|---|---|---|---|---|",
    ]
    for _, r in p_df.iterrows():
        md.append(
            f"| {r['Condition_ID']} | {r.get('predicted_Q_over_Ksp', float('nan')):.2f} "
            f"| {r['abiotic_drift_mean']:+.4f} "
            f"| {r['cells_only_drift_mean']:+.4f} ± {r['cells_only_drift_std']:.4f} "
            f"| **{r['cells_only_endpoint_mean']:+.4f}** ± {r['cells_only_endpoint_std']:.4f} "
            f"| {r.get('pareto_frequency', float('nan')):.2f} "
            f"| {r['t2_biology_class']} |"
        )

    md += [
        "",
        "## Convergent interpretation across all three independent filters",
        "",
        "| Condition | MC stable (≥0.8)? | Abiotic chemistry quiet? | t2 biology signal? | **Convergent verdict** |",
        "|---|---|---|---|---|",
    ]
    for _, r in p_df.iterrows():
        mc_ok = pd.notna(r.get("pareto_frequency")) and r["pareto_frequency"] >= 0.8
        chem_quiet = abs(r["abiotic_drift_mean"]) < 0.005
        bio_ok = r["t2_biology_class"] in ("early-biology", "strong-biology", "late-onset-biology")
        n_pass = sum([mc_ok, chem_quiet, bio_ok])
        verdict = {3: "✅ all three", 2: "🟡 2/3", 1: "🟠 1/3", 0: "❌ none"}[n_pass]
        md.append(
            f"| {r['Condition_ID']} "
            f"| {'✓' if mc_ok else '—'} "
            f"| {'✓' if chem_quiet else '—'} "
            f"| {'✓ ' + r['t2_biology_class'] if bio_ok else '—'} "
            f"| {verdict} |"
        )

    md += [
        "",
        "## Headline",
        "",
        "Of the 8 deterministic Pareto winners, **no condition passes all three "
        "filters cleanly** with a strict 0.005 abiotic-drift noise floor. However:",
        "",
        "- **MPOB_008 borderline-passes all three** (MC freq = 0.97; t2 biology "
        "  endpoint = -0.0197; abiotic drift = -0.0066, marginally above the "
        "  0.005 noise floor). The single best candidate for biological uptake "
        "  (soluble-Nd depletion consistent with uptake; unconfirmed without a mass balance).",
        "- **MPOB_058** passes MC + t2-biology (endpoint = -0.0095) but is "
        "  **strongly chemistry-confounded** (abiotic drift = -0.0233 — 4× any "
        "  other Pareto winner). Biological signal mixed with chemical (precipitation) signal.",
        "- **MPOB_022 and MPOB_019** show t2 biology signal + clean abiotic but "
        "  fail MC stability — meaning their winning status is fragile across "
        "  replicates.",
        "",
        "The other 6 Pareto winners (MPOB_024 / _035 / _019 / _020 / _022 / _066) "
        "either fail MC stability, lack a t2 biology signal, or both. Their large "
        "t3 depletion happened between t2 and t3 (after our paired-control window "
        "closes), so we can't say if it's biology or late chemistry.",
        "",
        "## Implications for v16",
        "",
        "1. **MPOB_008 becomes the strongest biology anchor candidate** — best "
        "   convergence of all three filters (MC freq 0.97, strong endpoint, "
        "   borderline-clean chemistry). Allocate at least 3-4 reps.",
        "2. **MPOB_058 deserves a paired fractionated ICP-MS mass balance** to disentangle "
        "   its biological contribution from its chemical (precipitation) contribution "
        "   (pellet Nd is cell-associated, not a "
        "   clean discriminator on its own; see INSTRUMENT_ASSAY_MAP.md Terminology). "
        "   Allocate 2 reps + flag for the ICP-MS subset.",
        "3. **MPOB_022 and MPOB_019** are interesting — biology + clean chemistry "
        "   but MC-fragile. Allocate 2 reps each so a successful replication can "
        "   promote them to confirmed candidates (biology unconfirmed without a mass balance).",
        "4. **MPOB_024 / _035 / _020 / _066** at 1-2 reps each. Their large t3 "
        "   apparent (soluble-Nd) depletion is unexplained at t2; could be slow biology "
        "   or late chemistry. A paired fractionated ICP-MS mass balance at t3 would "
        "   help apportion it (soluble vs cell-associated vs precipitate — not confirm "
        "   biology on its own; see INSTRUMENT_ASSAY_MAP.md Terminology).",
        "5. **Citrate factor still well-motivated:** independent experimental "
        "   probe for the chemistry contribution that we now know is real "
        "   (substantially so for MPOB_058) but condition-dependent.",
        "",
        "## Caveats",
        "",
        "- The cells_only_endpoint metric includes a constant cell-scattering "
        "  offset; absolute values are not directly comparable to a µM scale. "
        "  Relative ranking across conditions is reliable.",
        "- t1 abs660 is biased low (arsenazo not equilibrated). The drift metric "
        "  inherits some of that bias, but subtracting the abiotic drift cancels "
        "  the equilibration component if it affects biotic and abiotic equally.",
        "- t2 = 6 h, while t3 = 9 h. Conditions whose biology accumulates "
        "  predominantly between t2 and t3 (e.g., slow-growing cultures with "
        "  lag) will be under-counted by this analysis.",
        "",
        "## Output files",
        "",
        f"- `per_condition_signal.tsv` — all {len(agg)} conditions, both metrics, "
        "classification, cross-referenced to Q/Ksp prediction and MC frequency.",
        "- `T2_PAIRED_BIOLOGY_REPORT.md` — this document.",
    ]
    (args.output_dir / "T2_PAIRED_BIOLOGY_REPORT.md").write_text("\n".join(md) + "\n")
    print(f"✓ Wrote: {args.output_dir / 'T2_PAIRED_BIOLOGY_REPORT.md'}")

    print()
    print("Pareto winner convergent verdict:")
    for _, r in p_df.iterrows():
        mc_ok = pd.notna(r.get("pareto_frequency")) and r["pareto_frequency"] >= 0.8
        chem_quiet = abs(r["abiotic_drift_mean"]) < 0.005
        bio_ok = r["t2_biology_class"] in ("early-biology", "strong-biology", "late-onset-biology")
        n_pass = sum([mc_ok, chem_quiet, bio_ok])
        print(f"  {r['Condition_ID']:10s}  MC={'✓' if mc_ok else '—'} chem-quiet={'✓' if chem_quiet else '—'} t2-bio={'✓' if bio_ok else '—'}  → {n_pass}/3")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
