#!/usr/bin/env python3
"""Trace the bioRxiv v1 abstract's MicroGrowAgents headline numbers (+79% AUC, +46% mu_max).

Purpose: show which table, columns and comparator give the preprint's two numbers, next to
the provenance-registered 48-well phase decomposition (+76.7% / +23.2%, Holm p=0.0019).
Inputs:  outputs/round2_kinetic_fits/per_condition_compare_gompertz_740nm.tsv
         outputs/round2_48well_validation/validation_vs_control.csv
Outputs: stdout only.
Serves:  a question about which numbers a citing document should use (2026-10-30).
"""

import argparse
from pathlib import Path
import sys

import pandas as pd

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
ROOT = p.parse_args().root

kin_path = ROOT / "outputs/round2_kinetic_fits/per_condition_compare_gompertz_740nm.tsv"
val_path = ROOT / "outputs/round2_48well_validation/validation_vs_control.csv"
for required in (kin_path, val_path):
    if not required.is_file():
        sys.exit(f"missing local-only output under --root ({ROOT}): {required}")

kin = pd.read_csv(kin_path, sep="\t").set_index("Condition_ID")
ctrl = kin.loc["ctrl_media"]
print("740 nm screen, ratio vs ctrl_media (= MP_plus, not published MP):")
for cond in ("MPOB_058", "MPOB_008"):
    row = kin.loc[cond]
    for col in ("AUC_740_mean", "mu_max_740_mean_per_h", "max_slope_inhouse_od_per_h", "AUC_inhouse"):
        print(f"  {cond} {col:28s} {100 * (row[col] / ctrl[col] - 1):+6.1f}%")
    print(f"  {cond} R2_mean {row['R2_mean']:.4f}")
rank = kin["AUC_740_mean"].rank(ascending=False)
print(f"  AUC_740_mean rank of MPOB_058: {rank['MPOB_058']:.0f} of {len(kin)}")

val = pd.read_csv(val_path)
print("\n48-well reproduction, percent change vs MP_plus (n=3 wells each):")
sub = val[val.condition.isin(["MPOB_058", "MPOB_008", "MP"])]
for _, r in sub.sort_values(["metric", "condition"]).iterrows():
    print(f"  {r.metric:28s} {r.condition:9s} {r.percent_change:+6.1f}%  p={r.p:.4g}  p_holm={r.p_holm}")
mp = val[(val.condition == "MP") & (val.metric == "od_peak_robust")].iloc[0]
print(f"\nMP_plus over published MP, robust peak: {100 * (mp.control_mean / mp['mean'] - 1):+.1f}%")
