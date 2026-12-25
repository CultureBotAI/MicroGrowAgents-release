"""Cross-tabulate predicted NdPO₄ precipitation risk vs observed Nd depletion.

For each round-2 condition, compute the NdPO₄ saturation state using the
project's existing chemistry module
(``src/microgrowagents/chemistry/precipitation.py``), then classify each
condition as:

- **biology-likely** — LOW precipitation risk; observed (soluble-Nd) depletion is
  most consistent with biological uptake, but not confirmed without a paired
  fractionated ICP-MS mass balance (§Terminology).
- **mixed** — MEDIUM precipitation risk, observed depletion is a sum of
  biology + chemistry.
- **needs-ICP-MS** — HIGH precipitation risk, observed (soluble-Nd) depletion
  cannot be attributed to biology without a paired fractionated ICP-MS mass
  balance (input, supernatant, washed pellet, vessel/precipitate); pellet Nd is
  cell-associated, not necessarily intracellular. See
  `docs/INSTRUMENT_ASSAY_MAP.md` §Terminology.

Assumptions (documented for traceability):

- Each well dosed with 15 µM Nd (round-2 protocol).
- pH = 7.0 (MP medium target; round-2 design does not vary pH).
- Citrate = 0 (round-2 v10 design has no citrate factor; the medium relies
  on phosphate buffering only).

Outputs (under ``outputs/round2_precipitation_risk/``):

- ``per_condition_risk.tsv`` — one row per condition with risk score,
  observed Nd_uM_remaining at the chosen endpoint timepoint (default t2),
  and the biology-vs-chemistry classification.
- ``pareto_winner_risk_table.md`` — focused table on the 8 round-2 Pareto
  winners + the 5 BO seeds nominated for the round-3 ICP-MS subset.

NOTE (#307): this script does NOT generate ``PRECIPITATION_RISK_REPORT.md`` — that
file is a HAND-AUTHORED narrative summary in the (gitignored) output directory, not
a tracked artifact. Its stale pellet-ICP-MS and "clean biology measurement" phrasings
(predating the #292/#305 terminology correction) were corrected in place on
2026-08-07 (#388), and the report is now in the phrasings gate's
``LOCAL_NARRATIVE_REPORTS`` set, scanned whenever it is present. Read it per
``docs/INSTRUMENT_ASSAY_MAP.md`` §Terminology (arsenazo measures soluble-Nd
depletion, not confirmed biology).
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from microgrowagents.chemistry.precipitation import PrecipitationCalculator

ND_DOSE_UM = 15.0
DEFAULT_PH = 7.0
DEFAULT_CITRATE_UM = 0.0

# Same 8-condition Pareto set used in v16_design_recommendation.md.
PARETO_IDS = [
    "MPOB_008", "MPOB_058", "MPOB_066", "MPOB_022",
    "MPOB_019", "MPOB_020", "MPOB_035", "MPOB_024",
]


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument(
        "--nd-stats",
        type=Path,
        default=Path(
            "outputs/plate_designs_v10_maxprooptblock_long__round2_results_asezuran_experimental_analysis_absolute/"
            "v10_maxprooptblock_long__round2_results_asezuran_replicate_statistics_absolute.tsv"
        ),
    )
    p.add_argument("--output-dir", type=Path, default=Path("outputs/round2_precipitation_risk"))
    p.add_argument("--ph", type=float, default=DEFAULT_PH)
    p.add_argument(
        "--endpoint-timepoint", choices=["t1", "t2", "t3"], default="t2",
        help="Endpoint timepoint to use as observed depletion. Default t2 (6 h) — "
             "canonical after the round-2 abiotic-correction analysis.",
    )
    p.add_argument("--citrate-um", type=float, default=DEFAULT_CITRATE_UM)
    args = p.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    nd = pd.read_csv(args.nd_stats, sep="\t")
    tp = args.endpoint_timepoint
    # Accept either Nd_uM_{tp}_absolute_mean (post-postprocess) or the unrenamed
    # OD600_{tp}_absolute_mean (pre-postprocess) column.
    primary = f"Nd_uM_{tp}_absolute_mean"
    legacy = f"OD600_{tp}_absolute_mean"
    endpoint_col = primary if primary in nd.columns else legacy
    if endpoint_col not in nd.columns:
        raise KeyError(f"No {tp} mean column in {args.nd_stats}")
    keep = nd[["Condition_ID", "Total_Phosphate_mM_first", endpoint_col]].rename(
        columns={"Total_Phosphate_mM_first": "phosphate_mM", endpoint_col: f"Nd_uM_remaining_{tp}"}
    )
    # Drop standards / control if present without phosphate.
    keep = keep[keep["Condition_ID"].str.startswith("MPOB_") | (keep["Condition_ID"] == "ctrl_media")].copy()

    calc = PrecipitationCalculator()
    rows: list[dict] = []
    for _, r in keep.iterrows():
        sat = calc.calculate_saturation_state(
            nd_conc=ND_DOSE_UM,
            po4_conc=float(r["phosphate_mM"]),
            ph=args.ph,
            citrate_conc=args.citrate_um,
        )
        nd_dep = ND_DOSE_UM - float(r[f"Nd_uM_remaining_{tp}"])
        rows.append(
            {
                "Condition_ID": r["Condition_ID"],
                "phosphate_mM": float(r["phosphate_mM"]),
                "predicted_Q_over_Ksp": sat["Q_over_Ksp"],
                "precipitation_risk": sat["risk_level"],
                "predicted_precipitation": sat["predicted_precipitation"],
                f"Nd_uM_remaining_{tp}": float(r[f"Nd_uM_remaining_{tp}"]),
                f"Nd_uM_depleted_{tp}": nd_dep,
                "pct_depleted": 100.0 * nd_dep / ND_DOSE_UM,
                "is_pareto_winner": r["Condition_ID"] in PARETO_IDS,
            }
        )

    df = pd.DataFrame(rows)
    # Classify: high depletion + LOW risk = biology-likely; high depletion + HIGH risk = needs-ICP-MS
    def _label(r):
        if r["pct_depleted"] < 50:
            return "low-uptake"
        if r["precipitation_risk"] == "LOW":
            return "biology-likely"
        if r["precipitation_risk"] == "HIGH":
            return "needs-ICP-MS"
        return "mixed"

    df["classification"] = df.apply(_label, axis=1)
    df = df.sort_values("predicted_Q_over_Ksp", ascending=False)

    out_tsv = args.output_dir / "per_condition_risk.tsv"
    df.to_csv(out_tsv, sep="\t", index=False)
    print(f"✓ Wrote per-condition risk table: {out_tsv}")
    print(f"  conditions: {len(df)}")
    print("  by risk level:")
    for level, n in df["precipitation_risk"].value_counts().items():
        print(f"    {level:>8}: {n}")
    print("  by classification:")
    for cls, n in df["classification"].value_counts().items():
        print(f"    {cls:>20}: {n}")

    # Pareto-focused table
    p_df = df[df["is_pareto_winner"]].sort_values("predicted_Q_over_Ksp", ascending=False).copy()
    md_lines = [
        "# Round-2 Pareto winners — precipitation risk vs observed depletion",
        "",
        f"Assumptions: Nd dose = {ND_DOSE_UM} µM, pH = {args.ph}, "
        f"citrate = {args.citrate_um} µM (round-2 design has no citrate factor).",
        "",
        f"| Condition | Phosphate (mM) | Predicted Q/Ksp | Risk | Nd remaining {tp} (µM) | % depleted | Verdict |",
        "|---|---|---|---|---|---|---|",
    ]
    for _, r in p_df.iterrows():
        verdict_emoji = {
            "biology-likely": "≈ likely-bio (unconfirmed)",
            "mixed": "⚠️ mixed",
            "needs-ICP-MS": "❌ needs-mass-balance",
            "low-uptake": "—",
        }.get(r["classification"], r["classification"])
        md_lines.append(
            f"| {r['Condition_ID']} | {r['phosphate_mM']:.1f} | "
            f"{r['predicted_Q_over_Ksp']:.2f} | {r['precipitation_risk']} | "
            f"{r[f'Nd_uM_remaining_{tp}']:.2f} | {r['pct_depleted']:.1f} % | {verdict_emoji} |"
        )
    (args.output_dir / "pareto_winner_risk_table.md").write_text("\n".join(md_lines) + "\n")
    print(f"\n✓ Wrote Pareto winner table: {args.output_dir / 'pareto_winner_risk_table.md'}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
