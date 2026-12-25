"""Check round-2 arsenazo readings against the range the in-plate standards cover.

Purpose: test the operator's 2026-11-02 remark that the arsenazo runs were "over the
detection capacity" of the assay. Reports (1) whether the standards stay linear up to
the 15 uM top standard, (2) how many sample wells read outside the absorbance span
of the standards on their own plate and timepoint (i.e. are extrapolated), and (3) the
standards' median absorbance per level and the per-uM slope ratio above vs below 7.5 uM.
Each level is the median of its 3 wells, as in the round-3 check, so one stray well
cannot set the span or bend the curve. (2) also prints the single-well min/max span
for comparison.
Inputs (relative to --root, a checkout holding the local round-2 data, default "."; the
         runs of 2026-11-02 to 2026-11-08 used the primary checkout, where data/ is ignored):
         data/experimental/plate_designs_v10_maxprooptblock_long__round2_results_asezuran/
         master_wide_with_nd_predictions.csv
Outputs: stdout only.
Serves:  #1520 (arsenazo range), raised by the 2026-11-02 operator answers.
Date:    2026-11-02 (--root added 2026-11-04; per-level medians 2026-11-08, after the
         second PR #1523 review: one plate-4 1.875 uM well at t2 and one plate-4 7.5 uM
         well at t3 set the earlier min/max span and mean curve).
"""

import argparse
import re
from pathlib import Path

import numpy as np
import pandas as pd

SRC = (
    "data/experimental/plate_designs_v10_maxprooptblock_long__round2_results_asezuran/"
    "master_wide_with_nd_predictions.csv"
)
ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
ap.add_argument("--root", type=Path, default=Path("."))
d = pd.read_csv(ap.parse_args().root / SRC)
is_std = d["Condition_ID"].astype(str).str.match(re.compile(r"^Nd_[\d.]+uM$"))
std, smp = d[is_std].copy(), d[~is_std].copy()
std["conc"] = pd.to_numeric(std["Nd_target_uM"], errors="coerce")
levels = [float(x) for x in sorted(std.conc.unique())]
targets = [float(x) for x in sorted(pd.to_numeric(smp.Nd_target_uM, errors="coerce").dropna().unique())]
print(f"standards: {len(std)} wells, levels {levels}; samples: {len(smp)} wells")
print(f"sample Nd_target_uM values: {targets}")

print("\n(1) Linearity: 15 uM standard vs the line through 1.875-7.5 uM (per plate, median of 3)")
for tp in ("t1", "t2", "t3"):
    excess = []
    for plate, g in std.groupby("Plate"):
        m = g.groupby("conc")[f"abs660_{tp}"].median()
        low = m.loc[m.index < 15]
        slope, icpt = np.polyfit(low.index, low.values, 1)
        pred15 = slope * 15 + icpt
        excess.append(100 * (m.loc[15] - pred15) / (pred15 - icpt))
    print(f"  {tp}: 15 uM signal vs linear prediction, per plate: "
          + ", ".join(f"{s:+.0f}%" for s in excess))

print("\n(2) Sample wells outside the absorbance span of their own plate's standards")
print("    span = lowest- to highest-signal per-level median; [single-well min/max span]")
for tp in ("t1", "t2", "t3"):
    col = f"abs660_{tp}"
    med = std.groupby(["Plate", "conc"])[col].median().groupby("Plate").agg(["min", "max"])
    raw = std.groupby("Plate")[col].agg(["min", "max"])
    jm, jr = smp.join(med, on="Plate"), smp.join(raw, on="Plate")
    above, below = (jm[col] > jm["max"]).sum(), (jm[col] < jm["min"]).sum()
    above_r, below_r = (jr[col] > jr["max"]).sum(), (jr[col] < jr["min"]).sum()
    n = jm[col].notna().sum()
    nd = smp[f"Nd_uM_remaining_{tp}"]
    print(f"  {tp}: n={n}  above highest-signal standard={above} ({100*above/n:.0f}%) [{above_r}]  "
          f"below lowest-signal={below} ({100*below/n:.0f}%) [{below_r}]  "
          f"Nd_uM_remaining >15: {(nd > 15).sum()}, >10: {(nd > 10).sum()}, <0: {(nd < 0).sum()}  "
          f"median {nd.median():.2f} uM")

print("\n(3) Median abs660 of the standards, per plate and level (3 wells each)")
for tp in ("t1", "t2", "t3"):
    t = std.pivot_table(index="Plate", columns="conc", values=f"abs660_{tp}", aggfunc="median")
    print(f"  {tp}:\n" + t.round(4).to_string())
    # Per-uM slope from 7.5 to 15 uM over the slope from 1.875 to 7.5 uM (end points).
    ratio = ((t[15.0] - t[7.5]) / 7.5) / ((t[7.5] - t[1.875]) / 5.625)
    print(f"  {tp} slope ratio above/below 7.5 uM, per plate: "
          + ", ".join(f"{r:.2f}" for r in ratio))
print("\n    sample abs660 quantiles (5/50/95%):")
for tp in ("t1", "t2", "t3"):
    q = smp[f"abs660_{tp}"].quantile([0.05, 0.5, 0.95]).round(4).tolist()
    print(f"  {tp}: {q}")
