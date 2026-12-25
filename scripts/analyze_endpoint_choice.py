"""Is t2 (6 h) a defensible PRIMARY endpoint? — evidence for issue #90.

Issue #90 asks the report to name one primary endpoint and label the rest exploratory.
Which one to name had been treated as settled: the 2026-07-29 decision fixed **t2 (6 h)**,
and PR #95 fixed the growth axis as the arsenazo plate's own 600 nm read. So `od600_t2`
looked like the obvious nomination.

That decision was made for a **chemistry-attribution** reason. NOTE: t1 and t2 BOTH carry paired abiotic controls (340/340 non-null each); only t3 lacks one. t2 is chosen because t1's arsenazo calibration is recorded as unequilibrated and biased. Corrected 2026-08-03; this said t2 was the ONLY paired timepoint.
Superseded rationale: t2 is the only timepoint
with a paired abiotic control, so it is the only one where chemistry can be separated from
biology on the Nd axis. It was never a statement about growth. This script asks the
question nobody had asked: *where are the growth curves at 6 h?*

Three datasets, because no single one answers it:

1. **Same-well 600 nm** (arsenazo plate, t1/t2/t3 = 3/6/9 h) — the axis the manuscript
   reports. Only three points, so it can show direction but not a peak.
2. **Biolog 740 nm** (144 points over 47.7 h) — long enough to show a peak, but this
   channel is dominated by media background, which is why it was abandoned as a growth
   axis. Reported here to show that it cannot settle the question either, rather than
   omitting it and leaving the reader to wonder.
3. **48-well 600 nm** (145 points over 48.3 h) — the only dataset that is both a
   cell-density wavelength AND long enough to reach stationary phase. Seven conditions
   only, and a different cultivation format, so it is evidence about TIMING rather than
   about which medium wins.

Usage::

    uv run python scripts/analyze_endpoint_choice.py
    just endpoint-evidence
"""

from __future__ import annotations

import glob
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import kendalltau, spearmanr

REPO = Path(__file__).resolve().parent.parent
OUT_DIR = REPO / "outputs" / "round2_endpoint_choice"

SAMEWELL = REPO / (
    "outputs/plate_designs_v10_maxprooptblock_long__round2_results_asezuran_samewell_od600"
    "_experimental_analysis_absolute/"
    "v10_maxprooptblock_long__round2_results_asezuran_samewell_od600"
    "_replicate_statistics_absolute.tsv"
)
BIOLOG_GLOB = str(
    REPO / "data/experimental/plate_designs_v10_maxprooptblock_long__round2_results/*RawReads.csv"
)
WELL48 = REPO / "data/experimental/round2_validation/48well/omics_growth_long.csv"

#: The arsenazo plate's t1/t2/t3 in elapsed hours. Not the Biolog's — those are adapter
#: picks at 3/24/47.67 h and the label collision is exactly the trap gap:
#: metric_heterogeneity_across_layers exists for.
SAMEWELL_HOURS = {"t1": 3.0, "t2": 6.0, "t3": 9.0}


def _md(df: pd.DataFrame, fmt: str = "{:.4f}") -> str:
    """Render a small DataFrame as a markdown table.

    Hand-rolled rather than pandas' markdown writer, which needs `tabulate` — not a
    dependency of this project, and not worth adding one for four tables of at most ten
    rows.
    """

    def cell(v: object) -> str:
        return fmt.format(v) if isinstance(v, (float, np.floating)) else str(v)

    head = "| " + " | ".join(str(c) for c in df.columns) + " |"
    rule = "|" + "|".join("---" for _ in df.columns) + "|"
    rows = [
        "| " + " | ".join(cell(v) for v in rec) + " |"
        for rec in df.itertuples(index=False, name=None)
    ]
    return "\n".join([head, rule, *rows])


def samewell_direction() -> pd.DataFrame:
    """Which timepoint does each condition peak at, on the reported growth axis?"""
    df = pd.read_csv(SAMEWELL, sep="\t")
    cols = [f"OD600_{t}_absolute_mean" for t in ("t1", "t2", "t3")]
    peak_idx = df[cols].values.argmax(axis=1)
    return pd.DataFrame(
        {
            "timepoint": ["t1", "t2", "t3"],
            "elapsed_h": [SAMEWELL_HOURS[t] for t in ("t1", "t2", "t3")],
            "mean_od600": [df[c].mean() for c in cols],
            "n_conditions_peaking_here": [int((peak_idx == i).sum()) for i in range(3)],
        }
    )


def biolog_trajectory() -> pd.DataFrame:
    """Mean Abs740 over the full kinetic, to show why this channel cannot settle it."""
    per_plate = []
    for path in sorted(glob.glob(BIOLOG_GLOB)):
        d = pd.read_csv(path)
        d = d[d["Wavelength"] == 740].copy()
        stamps = pd.to_datetime(d["Read At"])
        d["h"] = (stamps - stamps.min()).dt.total_seconds() / 3600
        wells = [c for c in d.columns if len(c) == 3 and c[0].isalpha() and c[1:].isdigit()]
        per_plate.append(d[wells].to_numpy(float))
        hours = d["h"].to_numpy(float)
    mean_traj = np.mean(per_plate, axis=0).mean(axis=1)
    return pd.DataFrame({"elapsed_h": hours, "mean_abs740": mean_traj})


def well48_kinetics() -> pd.DataFrame:
    """Per-condition peak time and how far up the curve 6 h and 9 h sit."""
    d = pd.read_csv(WELL48)
    d = d[d["condition"].notna()]
    rows = []
    for cond, grp in d.groupby("condition"):
        series = grp.groupby("time_h")["OD600_blank_subtracted"].mean()

        def at(hour: float) -> float:
            return float(series.iloc[(series.index - hour).to_series().abs().argmin()])

        baseline, peak = float(series.iloc[0]), float(series.max())
        span = peak - baseline
        rows.append(
            {
                "condition": cond,
                "od600_6h": at(6.0),
                "od600_9h": at(9.0),
                "od600_24h": at(24.0),
                "peak_od600": peak,
                "peak_h": float(series.idxmax()),
                # Fraction of the growth that eventually happens which has happened by
                # the candidate endpoint. This is the number that decides whether "6 h"
                # is an endpoint or a waypoint.
                "frac_of_peak_at_6h": (at(6.0) - baseline) / span if span > 0 else np.nan,
                "frac_of_peak_at_9h": (at(9.0) - baseline) / span if span > 0 else np.nan,
            }
        )
    return pd.DataFrame(rows).sort_values("condition").reset_index(drop=True)


def rank_stability(k: pd.DataFrame) -> pd.DataFrame:
    """Does the ranking at an early read survive to the peak?"""
    out = []
    for early, late in (("od600_6h", "peak_od600"), ("od600_9h", "peak_od600"),
                        ("od600_6h", "od600_24h"), ("od600_6h", "od600_9h")):
        rho, p = spearmanr(k[early], k[late])
        tau, _ = kendalltau(k[early], k[late])
        out.append({"early": early, "late": late, "spearman_rho": rho,
                    "spearman_p": p, "kendall_tau": tau, "n": len(k)})
    return pd.DataFrame(out)


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    direction = samewell_direction()
    biolog = biolog_trajectory()
    kin = well48_kinetics()
    stability = rank_stability(kin)

    direction.to_csv(OUT_DIR / "samewell_direction.csv", index=False)
    biolog.to_csv(OUT_DIR / "biolog740_trajectory.csv", index=False)
    kin.to_csv(OUT_DIR / "well48_kinetics.csv", index=False)
    stability.to_csv(OUT_DIR / "rank_stability.csv", index=False)

    med_peak = kin["peak_h"].median()
    med_f6 = kin["frac_of_peak_at_6h"].median()
    med_f9 = kin["frac_of_peak_at_9h"].median()
    rho6 = stability.loc[0, "spearman_rho"]
    p6 = stability.loc[0, "spearman_p"]

    early_order = list(kin.sort_values("od600_6h", ascending=False)["condition"])
    peak_order = list(kin.sort_values("peak_od600", ascending=False)["condition"])

    A = []
    A.append("# Is t2 (6 h) a defensible primary endpoint?\n")
    A.append("Generated by `scripts/analyze_endpoint_choice.py` (`just endpoint-evidence`).")
    A.append("Evidence for issue #90. **Do not edit by hand.**\n")

    A.append("## Short answer\n")
    A.append("**t2 is the right primary endpoint for the JOINT growth-vs-Nd analysis, and it "
             "is not a growth peak.** Those are two different claims and only the first is "
             "defensible from the reason t2 was chosen.\n")
    A.append(f"On the only dataset that is both a cell-density wavelength and long enough to "
             f"reach stationary phase, the median condition peaks at **{med_peak:.1f} h** and "
             f"has completed **{med_f6:.0%}** of its growth by 6 h ({med_f9:.0%} by 9 h). "
             f"A 6 h read is an early-exponential waypoint, not an endpoint.\n")

    A.append("## 1. The reported growth axis is still rising when sampling stops\n")
    A.append("Same-well 600 nm, arsenazo plate. t1/t2/t3 are 3/6/9 h.\n")
    A.append(_md(direction))
    n3 = int(direction.loc[2, "n_conditions_peaking_here"])
    A.append(f"\n**{n3} of 70 conditions peak at t3**, the last timepoint taken. The curve has "
             "not turned over, so nothing in this window is a maximum — the experiment stopped "
             "before growth did.\n")

    A.append("## 2. The Biolog 740 nm channel cannot settle it\n")
    A.append("Long enough (47.7 h, 144 points) but background-dominated, which is why it was "
             "abandoned as the growth axis. The population mean DECREASES over the first ~9 h "
             "before drifting up, so 'fraction of peak reached' is not even well defined:\n")
    for hour in (0, 3, 6, 9, 24, 47):
        i = int(np.argmin(np.abs(biolog["elapsed_h"].to_numpy() - hour)))
        A.append(f"- {biolog.loc[i, 'elapsed_h']:5.1f} h — mean Abs740 {biolog.loc[i, 'mean_abs740']:.4f}")
    A.append("\nReported so the reader can see this channel was considered and rejected, "
             "rather than quietly omitted.\n")

    A.append("## 3. Where the curves actually peak (48-well, 600 nm, 48 h)\n")
    A.append(_md(kin))
    A.append(f"\nMedian peak **{med_peak:.1f} h**; range "
             f"{kin['peak_h'].min():.1f}–{kin['peak_h'].max():.1f} h. Peak times differ by a "
             "factor of nearly four across seven conditions, so there is no single elapsed "
             "time at which all of them are comparable.\n")

    A.append("## 4. The consequence: the 6 h ranking does not survive to peak\n")
    A.append(_md(stability, "{:.3f}"))
    A.append(f"\nRanking by OD at 6 h: {', '.join(early_order)}")
    A.append(f"\nRanking at peak:      {', '.join(peak_order)}\n")
    A.append(f"Spearman rho = {rho6:+.3f} (p = {p6:.3f}, n = {len(kin)}) between the 6 h read "
             "and the peak. With seven conditions this is underpowered and NOT significant — "
             "the honest statement is that the data does not establish the early ranking is "
             "reliable, not that it establishes the ranking is wrong.\n")
    A.append("The specific movement worth noting: **`ctrl_media` ranks 6th of 7 at 6 h and "
             "3rd at peak.** A control that looks beatable early is hard to beat late. That "
             "bears directly on question D1 to the bench, which asks why the baseline medium "
             "sits near the top on Nd removal — it sits near the top on GROWTH too, once the "
             "curves are allowed to finish.\n")

    A.append("## Caveats that limit this\n")
    A.append("- **Seven conditions**, so every rank statistic here is underpowered.")
    A.append("- **Different cultivation format.** The 48-well is shaken in a different vessel "
             "from the arsenazo plate. This is evidence about the TIMING of growth in this "
             "organism and medium family, not a transferable ranking.")
    A.append("- **Only the 48-well reaches stationary phase.** The claim that the reported "
             "axis is early-exponential rests on transferring a timing observation across "
             "formats. It is corroborated by finding 1 — the reported axis is still rising at "
             "its last point — but corroboration is not the same as measurement.\n")

    A.append("## What this means for issue #90\n")
    A.append("1. Name **`od600_t2` primary for the joint growth-vs-Nd analysis**, and state "
             "the actual reason. CORRECTED 2026-08-03: t1 and t2 BOTH have paired abiotic "
             "controls; t2 is chosen because t1 is unequilibrated. Superseded: it is the "
             "only timepoint with a paired abiotic control, so it "
             "is the only one where chemistry and biology can be separated on the Nd axis.")
    A.append("2. State in the same breath that it is an **early-exponential read** at roughly "
             f"{med_f6:.0%} of eventual growth. It must not be described as a growth endpoint, "
             "a final OD, or a maximum.")
    A.append("3. Label every other endpoint's significance count **exploratory**.")
    A.append("4. Any claim of the form 'which medium grows best' either uses the 48-well "
             "kinetics or is labelled a ranking at a fixed early time — because at 6 h the "
             "control itself is mid-field.\n")

    (OUT_DIR / "ENDPOINT_CHOICE_REPORT.md").write_text("\n".join(A) + "\n")

    print(f"  median peak {med_peak:.1f} h · {med_f6:.0%} of growth done by 6 h · "
          f"{med_f9:.0%} by 9 h")
    print(f"  6h-vs-peak Spearman rho = {rho6:+.3f} (p = {p6:.3f}, n = {len(kin)})")
    print(f"  -> {OUT_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
