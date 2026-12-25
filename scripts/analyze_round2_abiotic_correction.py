"""Test the precipitation hypothesis against observed abiotic-control data.

The collaborator's update of the round-2 Nd file
(``master_wide_with_nd_predictions_with_abs660_abiotic.csv``) added two
abiotic abs660 columns — one for t1, one for t2 (no t3). Each abiotic
reading is the same-position well on a matched cell-free plate with the
SAME MEDIA. This is the ground-truth signal for **chemistry-only Nd
removal** in each condition's medium.

This script:

1. Joins the original predicted-Nd file with the new abiotic-controlled
   file on (Plate, Well).
2. Computes per-condition:
   - Observed abiotic drift  = abs660_abiotic_t2 − abs660_abiotic_t1
     (negative = chemistry-only Nd removal between t1 and t2)
   - Biotic - abiotic at t2  = abs660_biotic_t2 − abs660_abiotic_t2
     (negative = cells removed more Nd than chemistry alone;
      positive = cell scattering exceeds biology contribution)
3. Cross-checks against the precipitation-model prediction
   (``outputs/round2_precipitation_risk/per_condition_risk.tsv``) and
   the original predicted Nd remaining at t3.
4. Re-classifies the 8 Pareto winners using the observed abiotic data
   as ground truth instead of the predicted Q/Ksp model.

Caveats baked into the result:

- **No t3 abiotic** in the upstream file. We can only compare biotic and
  abiotic at t1 and t2. (Project-wide t2 was adopted as the canonical
  endpoint on 2026-05-15 partly because of this constraint — the t1+t2
  paired data is the most rigorous chemistry-vs-biology analysis the
  round-2 dataset supports.)
- t1 abs660 is biased low for both biotic and abiotic by the same
  equilibration kinetics; the difference should partially cancel that
  systematic.
- Biotic abs660 includes cell scattering (~+0.01 OD at typical biomass);
  abiotic doesn't. The biotic - abiotic difference therefore has a
  positive scattering offset on top of the biology contribution.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

PARETO_IDS = [
    "MPOB_008", "MPOB_058", "MPOB_066", "MPOB_022",
    "MPOB_019", "MPOB_020", "MPOB_035", "MPOB_024",
]


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument(
        "--old",
        type=Path,
        default=Path(
            "data/experimental/plate_designs_v10_maxprooptblock_long__round2_results_asezuran/"
            "master_wide_with_nd_predictions.csv"
        ),
    )
    p.add_argument(
        "--new",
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
    p.add_argument("--output-dir", type=Path, default=Path("outputs/round2_abiotic_correction"))
    args = p.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    old = pd.read_csv(args.old)
    new = pd.read_csv(args.new)

    # The old file carries the row-B Nd calibration standards (Nd_*.uM) and
    # the predicted Nd values; drop standards for biology analysis.
    old_samples = old[~old["Condition_ID"].astype(str).str.match(r"^Nd_[\d.]+uM$")].copy()

    # Join on (Plate, Well) so each sample well has both the predicted Nd
    # and the abiotic abs660 from the new file.
    merged = old_samples.merge(
        new[["Plate", "Well", "abs660_t1_abiotic", "abs660_t2_abiotic"]],
        on=["Plate", "Well"],
        how="inner",
        validate="one_to_one",
    )

    # Per-well diagnostics
    merged["abiotic_drift_t1_t2"] = merged["abs660_t2_abiotic"] - merged["abs660_t1_abiotic"]
    merged["biotic_minus_abiotic_t2"] = merged["abs660_t2"] - merged["abs660_t2_abiotic"]
    # Cell-scattering proxy: at t2, OD600_biotic - OD600_abiotic is the cells-only
    # turbidity. We can use this to roughly correct biotic abs660 for scattering,
    # but a clean correction would require a fluorophore-free reference; we report
    # the unsubtracted Δ660 and let the reader interpret.

    # Per-condition aggregation
    agg = merged.groupby("Condition_ID").agg(
        n=("Replicate", "count"),
        abiotic_drift_t1_t2_mean=("abiotic_drift_t1_t2", "mean"),
        abiotic_drift_t1_t2_std=("abiotic_drift_t1_t2", "std"),
        biotic_minus_abiotic_t2_mean=("biotic_minus_abiotic_t2", "mean"),
        biotic_minus_abiotic_t2_std=("biotic_minus_abiotic_t2", "std"),
        abs660_abiotic_t1_mean=("abs660_t1_abiotic", "mean"),
        abs660_abiotic_t2_mean=("abs660_t2_abiotic", "mean"),
        Nd_uM_remaining_t3_mean=("Nd_uM_remaining_t3", "mean"),
        Nd_uM_remaining_t3_std=("Nd_uM_remaining_t3", "std"),
    ).reset_index()

    # Join in the precipitation predictions
    if args.precip_tsv.exists():
        precip = pd.read_csv(args.precip_tsv, sep="\t")[
            ["Condition_ID", "phosphate_mM", "predicted_Q_over_Ksp",
             "precipitation_risk", "pct_depleted"]
        ]
        agg = agg.merge(precip, on="Condition_ID", how="left")

    # Re-classify based on the observed abiotic drift (NOT the predicted Q/Ksp).
    # A condition is "chemistry-dominated" if the abiotic plate alone shows
    # substantial Nd removal between t1 and t2 (abiotic_drift_t1_t2 << 0).
    # Threshold: |abiotic_drift| > 0.005 absorbance units (~ a ~5% change against
    # the typical ~0.07 baseline) is non-trivial chemistry.
    def _observed_class(r):
        d = r["abiotic_drift_t1_t2_mean"]
        if pd.isna(d):
            return "unknown"
        if d < -0.01:
            return "observed-HIGH-chemistry"
        if d < -0.005:
            return "observed-MEDIUM-chemistry"
        if d > 0.005:
            return "observed-equilibration-artifact"  # abiotic abs660 INCREASED — t1 read too low
        return "observed-stable"

    agg["observed_abiotic_classification"] = agg.apply(_observed_class, axis=1)
    agg["is_pareto"] = agg["Condition_ID"].isin(PARETO_IDS)

    agg = agg.sort_values("abiotic_drift_t1_t2_mean")  # most-chemistry first
    out_tsv = args.output_dir / "per_condition_abiotic_diagnostics.tsv"
    agg.to_csv(out_tsv, sep="\t", index=False)
    print(f"✓ Wrote: {out_tsv}")

    # Pareto-focused markdown
    p_df = agg[agg["is_pareto"]].sort_values("abiotic_drift_t1_t2_mean")
    md = [
        "# Round-2 abiotic-correction diagnostic for Pareto winners",
        "",
        "**Date:** 2026-05-15",
        "**Method:** join `master_wide_with_nd_predictions.csv` (original, "
        "with predicted Nd) with `master_wide_with_nd_predictions_with_abs660_abiotic.csv` "
        "(new, with `abs660_t{1,2}_abiotic`) on (Plate, Well). Compute "
        "abiotic-only drift between t1 and t2 as the direct empirical signal "
        "for chemistry-only Nd removal in each condition's medium.",
        "",
        "**Limitations:** no `abs660_t3_abiotic` was provided. Note that "
        "round-2 analysis has since adopted t2 as the canonical endpoint "
        "(2026-05-15) precisely because t1+t2 paired data is the most "
        "rigorous timepoint set we have. The diagnostic below uses the "
        "t1→t2 abiotic drift as the direct chemistry signal at the "
        "canonical endpoint window.",
        "",
        "## Per-Pareto-winner diagnostic",
        "",
        "| Condition | Phosphate (mM) | Predicted Q/Ksp | Observed abiotic Δ (t1→t2) | Observed classification | Predicted classification | Concordant? |",
        "|---|---|---|---|---|---|---|",
    ]

    for _, r in p_df.iterrows():
        obs = r["observed_abiotic_classification"]
        pred = r.get("precipitation_risk", "?")
        # Concordance: predicted HIGH ≈ observed HIGH-chemistry; predicted LOW/MEDIUM ≈ observed stable/equilibration
        if pred == "HIGH" and "HIGH" in obs:
            conc = "✅ yes"
        elif pred in ("LOW", "MEDIUM") and obs in ("observed-stable", "observed-equilibration-artifact"):
            conc = "✅ yes"
        else:
            conc = "❌ disagreement"
        md.append(
            f"| {r['Condition_ID']} | {r.get('phosphate_mM', float('nan')):.1f} "
            f"| {r.get('predicted_Q_over_Ksp', float('nan')):.2f} "
            f"| {r['abiotic_drift_t1_t2_mean']:+.4f} ± {r['abiotic_drift_t1_t2_std']:.4f} "
            f"| {obs} | {pred} | {conc} |"
        )

    md += [
        "",
        "## Observed abiotic drift across the full design space",
        "",
    ]
    for cls, sub in agg.groupby("observed_abiotic_classification"):
        md.append(f"- **{cls}**: {len(sub)} conditions (mean abiotic drift = {sub['abiotic_drift_t1_t2_mean'].mean():+.4f})")

    md += [
        "",
        "## Concordance with precipitation model",
        "",
    ]
    if "precipitation_risk" in agg.columns:
        ct = pd.crosstab(agg["precipitation_risk"], agg["observed_abiotic_classification"])
        md.append("Cross-tabulation predicted (rows) × observed (cols):")
        md.append("")
        md.append("```")
        md.append(ct.to_string())
        md.append("```")
        # Pearson correlation: predicted Q/Ksp vs observed abiotic drift magnitude
        valid = agg.dropna(subset=["predicted_Q_over_Ksp", "abiotic_drift_t1_t2_mean"])
        if len(valid) > 2:
            corr = valid[["predicted_Q_over_Ksp", "abiotic_drift_t1_t2_mean"]].corr().iloc[0, 1]
            md.append("")
            md.append(f"**r(predicted Q/Ksp, observed abiotic drift t1→t2) = {corr:.3f}** "
                      f"(n = {len(valid)} conditions; expected NEGATIVE if model correct — "
                      f"higher Q/Ksp should mean MORE chemistry-only removal = MORE negative drift).")

    md += [
        "",
        "## What this changes for v16 / round-3",
        "",
        "The full re-interpretation is in `outputs/round2_precipitation_risk/`"
        " (PRECIPITATION_RISK_REPORT.md, amended) and the v16 design "
        "recommendation. Headline: the observed abiotic data either "
        "**confirms** the predicted-Q/Ksp ranking (in which case the "
        "precipitation hypothesis is now empirically supported, not just "
        "modeled) or **contradicts** it (in which case the chemistry model "
        "needs refinement and the round-2 winners deserve a different rerank).",
        "",
        "## Output files",
        "",
        f"- `per_condition_abiotic_diagnostics.tsv` — full {len(agg)}-condition "
        "table with predicted vs observed chemistry signal per condition.",
        "- `ABIOTIC_DIAGNOSTIC_REPORT.md` — this document.",
    ]
    (args.output_dir / "ABIOTIC_DIAGNOSTIC_REPORT.md").write_text("\n".join(md) + "\n")
    print(f"✓ Wrote: {args.output_dir / 'ABIOTIC_DIAGNOSTIC_REPORT.md'}")

    # Stdout summary
    print()
    print("Pareto winners ranked by observed abiotic Δ (most chemistry first):")
    print(p_df[["Condition_ID", "phosphate_mM", "predicted_Q_over_Ksp",
                "abiotic_drift_t1_t2_mean", "observed_abiotic_classification"]].to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
