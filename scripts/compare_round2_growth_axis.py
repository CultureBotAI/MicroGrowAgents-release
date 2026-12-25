"""Compare the three candidate growth axes for the round-2 growth-vs-Nd analyses.

Round 2 contains **two independent cell-density measurements** on two different
physical plates:

============================  ==================  ============  ==================
run                           cell density        Nd readout    timepoints
============================  ==================  ============  ==================
arsenazo plate                ``OD600_net`` 600nm ``abs660``    3 / 6 / 9 h
Biolog PM08 plate             740 nm turbidity    --            continuous 47.7 h
============================  ==================  ============  ==================

Both datasets label their columns ``t1/t2/t3``, but the labels mean different
elapsed times: the adapter samples the Biolog at ``[3, 24, last]`` h while the
arsenazo run is ``[3, 6, 9]`` h. Joining growth to Nd on the label therefore
pairs **24 h biomass with 6 h Nd**. Every joint analysis (Pareto frontier,
Monte-Carlo stability, three-way) inherited that pairing.

This script quantifies the consequence across three growth axes:

A. ``baseline``  -- Biolog 740 nm at 24 h (as published)
B. ``t369``      -- Biolog 740 nm re-sampled at 6 h (time-aligned, same plate)
C. ``samewell``  -- ``OD600_net`` at 6 h from the arsenazo plate itself

**Corrected 2026-07-27 after independent review.** This script previously reported a
home-made variance ratio -- variance of condition means over the square of the
unweighted mean within-condition SD -- and treated ``ratio <= 1`` as proof of "no
signal". That was wrong twice over. The quantity is not an F statistic: it ignores
replicate counts, uses an unweighted mean of population SDs, and mixed the 16-replicate
control in with 4-replicate conditions. And the conclusion it was used for does not
hold.

It now reports a conventional one-way ANOVA over the 69 designed conditions, and it
reports BOTH endpoint definitions, because the choice turns the answer around:

- the Biolog exports are RAW and UNBLANKED, so absolute 740 nm absorbance is dominated
  by media background -- the condition effect is real but weak (F(68,207) = 1.70,
  p = 0.0025), not absent;
- on the within-well increment ``OD740_6h - OD740_3h``, which removes that background,
  the same axis is strongly rankable (F = 16.30, p = 1.4e-54).

So a time-aligned Biolog axis is NOT empty. What is true is narrower: absolute Biolog
absorbance at 6 h ranks conditions poorly, and the same-well read -- already blanked as
biotic minus abiotic -- does not need the increment to be usable.

Run::

    uv run python scripts/compare_round2_growth_axis.py

Writes ``outputs/round2_growth_axis_comparison/``.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import sys

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from microgrowagents.analysis.columns import (  # noqa: E402
    MeasurementColumnError,
    find_column,
)

OUT_DEFAULT = Path("outputs/round2_growth_axis_comparison")
BASE = "outputs/plate_designs_v10_maxprooptblock_long__round2_results"

GROWTH_AXES: dict[str, tuple[str, str]] = {
    "A_baseline_biolog740_24h": (
        f"{BASE}_experimental_analysis_absolute/"
        "v10_maxprooptblock_long__round2_results_replicate_statistics_absolute.tsv",
        "Biolog 740 nm, timepoints [3, 24, 47.7] h -- as published",
    ),
    "B_timealigned_biolog740_6h": (
        f"{BASE}_t369_experimental_analysis_absolute/"
        "v10_maxprooptblock_long__round2_results_t369_replicate_statistics_absolute.tsv",
        "Biolog 740 nm, re-sampled at [3, 6, 9] h -- time-aligned to the Nd run",
    ),
    "C_samewell_od600_6h": (
        f"{BASE}_asezuran_samewell_od600_experimental_analysis_absolute/"
        "v10_maxprooptblock_long__round2_results_asezuran_samewell_od600"
        "_replicate_statistics_absolute.tsv",
        "OD600_net from the arsenazo plate -- same wells, same 3/6/9 h as Nd",
    ),
}

MC_RUNS: dict[str, str] = {
    "A_baseline_biolog740_24h": "outputs/round2_mc_pareto/mc_pareto_membership.tsv",
    "B_timealigned_biolog740_6h": (
        "outputs/round2_mc_pareto_t369biolog/mc_pareto_membership.tsv"
    ),
    "C_samewell_od600_6h": "outputs/round2_mc_pareto_samewell/mc_pareto_membership.tsv",
}

STABLE_THRESHOLD = 0.8


def signal_to_noise(path: Path) -> pd.DataFrame:
    """Descriptive spread per timepoint, from per-condition summary statistics.

    Retained for continuity with the earlier report, but the ratio column is NO
    LONGER presented as evidence: see ``condition_effect_anova`` for the statistic
    that decides whether an axis can rank conditions. Computed from summary rows, so
    it cannot weight by replicate count and it includes the 16-replicate control
    alongside 4-replicate conditions -- which is precisely why it misled.

    Args:
        path: A ``replicate_statistics_absolute.tsv``.

    Returns:
        One row per timepoint with ``between_sd``, ``within_sd`` and ``ratio``.
    """
    d = pd.read_csv(path, sep="\t")
    rows = []
    for tp in ("t1", "t2", "t3"):
        # Resolve by quantity rather than assuming OD600_*. This silently `continue`d for
        # every timepoint once the Biolog output was renamed to Abs740_* (issue #84),
        # emitting an EMPTY table — and the replay then VERIFIED that empty artifact,
        # which is worse than a crash: the provenance record blessed it.
        try:
            mean_col = find_column(d, "biomass_740", f"{tp}_absolute_mean")
            std_col = find_column(d, "biomass_740", f"{tp}_absolute_std")
        except MeasurementColumnError:
            continue
        between, within = float(d[mean_col].std()), float(d[std_col].mean())
        rows.append(
            {
                "timepoint": tp,
                "between_sd": between,
                "within_sd": within,
                "ratio_descriptive_only": (between / within) ** 2 if within else float("nan"),
            }
        )
    return pd.DataFrame(rows)


def condition_effect_anova(values: dict[str, list[float]]) -> tuple[float, float, int, int]:
    """One-way ANOVA for a condition effect: F, p, df_between, df_within.

    Groups with fewer than two observations are dropped — they carry no
    within-condition variance and would silently inflate the statistic.
    """
    from scipy import stats as _stats

    groups = [v for v in values.values() if len(v) > 1]
    if len(groups) < 2:
        return float("nan"), float("nan"), 0, 0
    f_stat, p_value = _stats.f_oneway(*groups)
    df_b = len(groups) - 1
    df_w = sum(len(g) for g in groups) - len(groups)
    return float(f_stat), float(p_value), df_b, df_w


def mc_summary(path: Path) -> pd.DataFrame:
    """Pareto-membership frequencies, highest first."""
    d = pd.read_csv(path, sep="\t")
    key = next(c for c in d.columns if "cond" in c.lower())
    freq = next(c for c in d.columns if "freq" in c.lower())
    return (
        d[[key, freq]]
        .rename(columns={key: "Condition_ID", freq: "pareto_frequency"})
        .sort_values("pareto_frequency", ascending=False)
        .reset_index(drop=True)
    )


def render_report(sn: pd.DataFrame, mc: pd.DataFrame, anova: pd.DataFrame) -> str:
    """Build the markdown report from the computed tables."""
    lines = [
        "# Round-2 growth axis — which cell-density measurement pairs with Nd?",
        "",
        "Generated by `scripts/compare_round2_growth_axis.py`.",
        "",
        "## The defect",
        "",
        "Round 2 has two independent cell-density measurements on two different",
        "plates. Both label their timepoints `t1/t2/t3`, but the Biolog adapter",
        "samples `[3, 24, last]` h while the arsenazo run is `[3, 6, 9]` h. Joining",
        "on the label pairs **24 h biomass with 6 h Nd**.",
        "",
        "## Signal-to-noise by growth axis",
        "",
        "`F = (between-condition SD / within-replicate SD)^2`. **F <= 1 means the",
        "condition effect is smaller than replicate noise** — nothing to rank.",
        "",
    ]
    for axis, (_, desc) in GROWTH_AXES.items():
        sub = sn[sn.axis == axis]
        lines += [f"**{axis}** — {desc}", "", "| timepoint | between SD | within SD | ratio (descriptive only) |",
                  "|---|---:|---:|---:|"]
        for _, r in sub.iterrows():
            flag = ""
            lines.append(
                f"| {r.timepoint} | {r.between_sd:.5f} | {r.within_sd:.5f} "
                f"| {r.ratio_descriptive_only:.2f}{flag} |"
            )
        lines.append("")

    lines += [
        "### Condition effect — one-way ANOVA on per-well data",
        "",
        "**This supersedes the descriptive ratio above**, which an independent review",
        "found was not an F statistic and was being used to claim more than it could.",
        "Both endpoint definitions are shown because the choice reverses the answer.",
        "",
        "| axis | endpoint | definition | F | p |",
        "|---|---|---|---:|---:|",
    ]
    for _, r in anova.iterrows():
        lines.append(
            f"| {r.axis} | {r.endpoint} | {r.definition} | "
            f"{r.F:.2f} ({r.df}) | {r.p:.2g} |"
        )
    lines += [
        "",
        "### What this does and does not show",
        "",
        "**Corrected.** An earlier version of this report said the Biolog carries *no*",
        "condition signal at 6-9 h and that time-aligning it is therefore not a valid",
        "repair. That was wrong. The Biolog exports are raw and UNBLANKED, so absolute",
        "740 nm absorbance is dominated by media background — the condition effect is",
        "weak there but real. On the within-well increment, which removes that",
        "background, the same axis is strongly rankable.",
        "",
        "What survives is the narrower and still decisive point: the two axes measure",
        "different physical wells on different time bases, so pairing 24 h Biolog",
        "biomass with 6 h Nd describes no culture that ever existed. The same-well read",
        "is preferred because it is *physically paired* with the Nd measurement and",
        "because the wet-lab operator instructed it — not because the Biolog is empty.",
        "",
        "## Monte-Carlo Pareto membership",
        "",
        f"Stable winner = frequency >= {STABLE_THRESHOLD}. Top 6 per axis.",
        "",
    ]
    for axis in GROWTH_AXES:
        sub = mc[mc.axis == axis].head(6)
        lines += [f"**{axis}**", "", "| condition | Pareto frequency | |", "|---|---:|---|"]
        for _, r in sub.iterrows():
            tag = "**stable**" if r.pareto_frequency >= STABLE_THRESHOLD else ""
            lines.append(f"| {r.Condition_ID} | {r.pareto_frequency:.3f} | {tag} |")
        lines.append("")

    def freq_of(axis: str, cond: str) -> float:
        s = mc[(mc.axis == axis) & (mc.Condition_ID == cond)].pareto_frequency
        return float(s.iloc[0]) if len(s) else float("nan")

    a58, c58 = freq_of("A_baseline_biolog740_24h", "MPOB_058"), freq_of(
        "C_samewell_od600_6h", "MPOB_058"
    )
    a20, c20 = freq_of("A_baseline_biolog740_24h", "MPOB_020"), freq_of(
        "C_samewell_od600_6h", "MPOB_020"
    )
    a08, c08 = freq_of("A_baseline_biolog740_24h", "MPOB_008"), freq_of(
        "C_samewell_od600_6h", "MPOB_008"
    )
    lines += [
        "## Result",
        "",
        f"- **MPOB_058**, the published MC-stable winner, falls from **{a58:.3f}** to "
        f"**{c58:.3f}** — it is not a winner once growth and Nd come from the same wells.",
        f"- **MPOB_020** rises from **{a20:.3f}** to **{c20:.3f}** and becomes the only "
        "stable winner.",
        f"- **MPOB_008** is essentially unchanged (**{a08:.3f}** -> **{c08:.3f}**) and "
        "remains borderline under both axes — the one robust carry-over.",
        "",
        "The v16 anchor allocation gives MPOB_058 the largest share (4 wells) on the",
        "strength of the baseline number. That allocation should be recomputed.",
        "",
        "## Caveat",
        "",
        "Axis C is the defensible pairing, but it is not a free upgrade: the arsenazo",
        "plate is followed only to 9 h, so it measures early growth, whereas the",
        "Biolog 24 h reading captures a much larger biomass excursion. The honest",
        "statement is that **round 2 cannot support a growth-vs-Nd trade-off at a",
        "common, well-developed timepoint** — the two quantities were never measured",
        "together late enough for growth to differentiate. Confirmation from the",
        "experimentalists is pending (see `docs/Qs_FOR_EXPERIMENTALISTS.md` §2).",
        "",
    ]
    return "\n".join(lines)


def per_well_anovas() -> pd.DataFrame:
    """ANOVA on per-WELL data for both axes and both endpoint definitions.

    Summary statistics cannot support an ANOVA, so this reads the well-level sources
    directly: the arsenazo CSV for the same-well axis, and the raw Biolog exports for
    the 740 nm axis. Both endpoint definitions are reported because the choice
    changes the answer — that is the finding, not a detail.
    """
    import glob
    import re

    rows: list[dict] = []

    ars = pd.read_csv(
        "data/experimental/plate_designs_v10_maxprooptblock_long__round2_results_asezuran/"
        "master_wide_with_nd_predictions.csv"
    )
    mp = ars[ars.Condition_ID.astype(str).str.startswith("MPOB_")].copy()
    for tp, hours in (("t2", 6), ("t3", 9)):
        absolute = {k: pd.to_numeric(g[f"OD600_net_{tp}"], errors="coerce").dropna().tolist()
                    for k, g in mp.groupby("Condition_ID")}
        inc = {
            k: (pd.to_numeric(g[f"OD600_net_{tp}"], errors="coerce")
                - pd.to_numeric(g["OD600_net_t1"], errors="coerce")).dropna().tolist()
            for k, g in mp.groupby("Condition_ID")
        }
        for label, vals in (("absolute", absolute), ("increment vs 3 h", inc)):
            f_stat, p_value, df_b, df_w = condition_effect_anova(vals)
            rows.append({"axis": "same-well OD600_net", "endpoint": f"{hours} h",
                         "definition": label, "F": f_stat, "p": p_value,
                         "df": f"{df_b},{df_w}"})

    base = "data/experimental/plate_designs_v10_maxprooptblock_long__round2_results"
    assign = pd.read_excel(f"{base}/well_assignment.xlsx")
    assign.columns = [c.strip() for c in assign.columns]
    assign["Well"] = assign.Well.astype(str).str.replace(
        r"^([A-H])(\d)$", r"\g<1>0\g<2>", regex=True
    )
    recs: list[dict] = []
    for plate, path in enumerate(sorted(glob.glob(f"{base}/SN1_PM08*_RawReads.csv")), 1):
        raw = pd.read_csv(path)
        raw.columns = [c.lstrip("\ufeff") for c in raw.columns]
        raw = raw[raw.Wavelength == 740].sort_values("Read At").reset_index(drop=True)
        elapsed = (pd.to_datetime(raw["Read At"]) - pd.to_datetime(raw["Read At"]).iloc[0])
        hours_series = elapsed.dt.total_seconds() / 3600
        idx = {h: int((hours_series - h).abs().idxmin()) for h in (3, 6, 9)}
        wells = [c for c in raw.columns if re.fullmatch(r"[A-H](0[1-9]|1[0-2])", c)]
        for well in wells:
            recs.append({
                "Plate": plate, "Well": well,
                "abs_6": raw.loc[idx[6], well], "abs_9": raw.loc[idx[9], well],
                "inc_6": raw.loc[idx[6], well] - raw.loc[idx[3], well],
                "inc_9": raw.loc[idx[9], well] - raw.loc[idx[3], well],
            })
    bio = pd.DataFrame(recs).merge(assign[["Plate", "Well", "Condition_ID"]],
                                   on=["Plate", "Well"], how="inner")
    bio = bio[bio.Condition_ID.astype(str).str.startswith("MPOB_")]
    for hours, acol, icol in ((6, "abs_6", "inc_6"), (9, "abs_9", "inc_9")):
        for label, col in (("absolute", acol), ("increment vs 3 h", icol)):
            vals = {k: g[col].dropna().tolist() for k, g in bio.groupby("Condition_ID")}
            f_stat, p_value, df_b, df_w = condition_effect_anova(vals)
            rows.append({"axis": "Biolog 740 nm (raw, unblanked)", "endpoint": f"{hours} h",
                         "definition": label, "F": f_stat, "p": p_value,
                         "df": f"{df_b},{df_w}"})
    return pd.DataFrame(rows)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--output-dir", type=Path, default=OUT_DEFAULT)
    args = p.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    sn = pd.concat(
        [signal_to_noise(Path(f)).assign(axis=a) for a, (f, _) in GROWTH_AXES.items()],
        ignore_index=True,
    )[["axis", "timepoint", "between_sd", "within_sd", "ratio_descriptive_only"]]

    mc = pd.concat(
        [mc_summary(Path(f)).assign(axis=a) for a, f in MC_RUNS.items()],
        ignore_index=True,
    )[["axis", "Condition_ID", "pareto_frequency"]]

    sn.to_csv(args.output_dir / "growth_axis_signal_to_noise.tsv", sep="\t", index=False)
    mc.to_csv(args.output_dir / "growth_axis_mc_membership.tsv", sep="\t", index=False)
    anova = per_well_anovas()
    anova.to_csv(args.output_dir / "condition_effect_anova.tsv", sep="\t", index=False)
    (args.output_dir / "GROWTH_AXIS_REPORT.md").write_text(render_report(sn, mc, anova))

    print(sn.to_string(index=False))
    print(f"\n-> {args.output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
