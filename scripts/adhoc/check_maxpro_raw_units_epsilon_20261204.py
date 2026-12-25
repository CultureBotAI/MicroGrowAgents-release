#!/usr/bin/env python3
"""Check which units the archived v10 design's MaxPro criterion was computed in, and what ε does there.

Purpose: answer the review question of 2026-12-04 on MaxPro spacing. MaxProOptBlockAgent passes
         native mM values to MaxProCriterion, which adds ε = 1e-6 to every squared difference;
         projects/design.py works on unit-scaled factors. This recomputes the criterion the
         archive recorded, from the archive's own design matrix, in raw mM and unit-scaled form,
         and measures each factor's nearest-neighbour spacing in its one-dimensional projection
         against ε. Read only.
Inputs:  --archive, MP_latinhypercube_v10_maxprooptblock_long_20260129.tar.gz (members
         design_matrix_v10.csv, factors_v10.json and design_quality_metrics_v10.yaml are read in
         memory; nothing is extracted).
Outputs: stdout only (JSON).
Serves:  review question on MaxPro spacing, 2026-12-04 (this branch's PR). Date: 2026-12-04.
"""

from __future__ import annotations

import argparse
import io
import json
import tarfile
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

from microgrowagents.utils.maxpro_optblock import MaxProCriterion

PREFIX = "plate_designs_v10_maxprooptblock_long/"


def read_member(archive: tarfile.TarFile, name: str) -> bytes:
    """Bytes of one archive member, read in memory."""
    handle = archive.extractfile(PREFIX + name)
    if handle is None:
        raise SystemExit(f"{name} is not a file in the archive")
    return handle.read()


def check(archive_path: Path) -> dict[str, Any]:
    """Recompute the recorded criterion both ways and measure spacing against ε."""
    with tarfile.open(archive_path, mode="r:gz") as archive:
        design = pd.read_csv(io.BytesIO(read_member(archive, "design_matrix_v10.csv")))
        factors = json.loads(read_member(archive, "factors_v10.json"))
        recorded = yaml.safe_load(read_member(archive, "design_quality_metrics_v10.yaml"))["maxpro_criterion"]
    names = [f["name"] for f in factors]
    if list(design.columns) != names:
        raise SystemExit(f"design columns {list(design.columns)} differ from the factors {names}")
    raw = design[names].to_numpy(float)
    unique = np.unique(raw, axis=0)
    lower = np.array([f["min"] for f in factors])
    span = np.array([f["max"] - f["min"] for f in factors])
    unit = (unique - lower) / span
    criterion = MaxProCriterion(p=None, epsilon=1e-6)
    spacing = {}
    for k, name in enumerate(names):
        gaps = np.diff(np.sort(unique[:, k]))
        spacing[name] = {
            "range_mM": float(span[k]),
            "range_squared_over_epsilon": float(span[k] ** 2 / criterion.epsilon),
            "median_neighbour_gap_mM": float(np.median(gaps)),
            "share_of_neighbour_gaps_with_square_below_epsilon": round(float(np.mean(gaps**2 < criterion.epsilon)), 3),
        }
    return {
        "design_rows": int(len(raw)),
        "unique_conditions": int(len(unique)),
        "recorded_criterion": recorded,
        "criterion_raw_mM": criterion.calculate(unique),
        "criterion_unit_scaled": criterion.calculate(unit),
        "spacing": spacing,
    }


def main() -> int:
    """Parse the archive path and print the check."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--archive", type=Path, required=True)
    print(json.dumps(check(parser.parse_args().archive), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
