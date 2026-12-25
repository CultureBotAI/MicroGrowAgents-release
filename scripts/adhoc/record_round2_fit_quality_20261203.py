"""Record how well the Gompertz curve fits each of the 292 Round-2 screen wells, at 590 and 740 nm.

Purpose: a tracked source for the fit quality (R2) of every well, and for which wells a statement about it covers.
         The wells are fitted again from the raw reads with the maintained script and compared with the stored tables.
Inputs:  <data root>/data/experimental/plate_designs_v10_maxprooptblock_long__round2_results/ (in the deposit)
         <data root>/outputs/round2_kinetic_fits*/ (the stored tables; local)
Outputs: provenance/reproduction/round2_fit_quality_2026-12-03.{json,tsv} (must not exist)
Serves:  the release records (#1907). Date: 2026-12-03.
Usage:   uv run --extra analysis python scripts/adhoc/record_round2_fit_quality_20261203.py --data-root <checkout>
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))

from fit_kinetic_curves import R2_THRESHOLD, fit_plate  # noqa: E402

OUTPUT = REPO / "provenance/reproduction/round2_fit_quality_2026-12-03.json"
DATA = "data/experimental/plate_designs_v10_maxprooptblock_long__round2_results"
READS = "SN1_PM08_custom_SN1_*_RawReads.csv"
STORED = {"590": "outputs/round2_kinetic_fits_590/per_well_gompertz_590nm.tsv",
          "740": "outputs/round2_kinetic_fits/per_well_gompertz_740nm.tsv"}
CARRIED = ["MPOB_008", "MPOB_041", "MPOB_045", "MPOB_058", "MPOB_068"]


def sha256(path: Path) -> str:
    """SHA-256 of a file."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def per_well(data_root: Path) -> pd.DataFrame:
    """One row per well with the R2 of its fit at each wavelength, fitted from the raw reads."""
    folder = data_root / DATA
    layout = pd.read_excel(folder / "well_assignment.xlsx")
    tables = {}
    for wavelength in STORED:
        plates = [fit_plate(path, number, layout, "gompertz", int(wavelength))
                  for number, path in enumerate(sorted(folder.glob(READS)), start=1)]
        tables[wavelength] = pd.concat(plates).set_index(["Plate", "Well", "Condition_ID", "Replicate"]).R2
    wells = pd.DataFrame({f"r2_{wavelength}": values.round(6) for wavelength, values in tables.items()}).reset_index()
    return wells.rename(columns={"Plate": "plate", "Well": "well", "Condition_ID": "medium", "Replicate": "replicate"}
                        ).sort_values(["plate", "well"], ignore_index=True)


def summary(wells: pd.DataFrame) -> dict[str, Any]:
    """Counts per wavelength, and the range of R2 in the wells of the MPOB_008 comparison and the carried media."""
    found: dict[str, Any] = {}
    plate = wells.loc[wells.medium == "MPOB_008", "plate"].iloc[0]
    for wavelength in STORED:
        r2 = wells[f"r2_{wavelength}"]
        below = wells[r2 < R2_THRESHOLD].groupby("medium").size()
        groups = {"MPOB_008": wells.medium == "MPOB_008",
                  "ctrl_media on the same plate": (wells.medium == "ctrl_media") & (wells.plate == plate),
                  "the five media carried forward": wells.medium.isin(CARRIED)}
        found[wavelength] = {
            "wells": len(wells),
            "wells_above_0.99": int((r2 > 0.99).sum()),
            f"wells_below_{R2_THRESHOLD}": {name: int(count) for name, count in below.items()},
            "median": round(float(r2.median()), 4),
            "smallest_and_largest": {name: {"wells": int(rows.sum()), "r2": [round(float(r2[rows].min()), 4), round(float(r2[rows].max()), 4)]}
                                     for name, rows in groups.items()},
        }
    return found


def compared_with_stored(wells: pd.DataFrame, data_root: Path) -> dict[str, Any]:
    """Largest difference in R2 between these fits and the stored tables."""
    found = {}
    for wavelength, name in STORED.items():
        table = pd.read_csv(data_root / name, sep="\t").rename(columns={"Plate": "plate", "Well": "well"})
        both = wells.merge(table[["plate", "well", "R2"]], on=["plate", "well"], validate="one_to_one")
        assert len(both) == len(wells) == len(table)
        found[wavelength] = {"path": name, "sha256": sha256(data_root / name),
                             "largest_difference_in_r2": round(float((both[f"r2_{wavelength}"] - both.R2).abs().max()), 6)}
    return found


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Record the fit quality of every Round-2 well.")
    parser.add_argument("--data-root", type=Path, default=REPO)
    root = parser.parse_args().data_root
    table = per_well(root)
    rows = OUTPUT.with_suffix(".tsv")
    if OUTPUT.exists() or rows.exists():
        sys.exit(f"{OUTPUT.name} or its table exists; this script does not overwrite a record")
    stored = compared_with_stored(table, root)
    text = table.to_csv(sep="\t", index=False)
    inputs = [*sorted((root / DATA).glob(READS)), root / DATA / "well_assignment.xlsx"]
    record = {
        "schema_version": 1,
        "record_date": "2026-12-03",
        "generator": "scripts/adhoc/record_round2_fit_quality_20261203.py",
        "fitted_with": {"path": "scripts/fit_kinetic_curves.py", "sha256": sha256(REPO / "scripts/fit_kinetic_curves.py")},
        "inputs": {path.relative_to(root).as_posix(): sha256(path) for path in inputs},
        "per_well_table": {"path": rows.relative_to(REPO).as_posix(), "sha256": hashlib.sha256(text.encode()).hexdigest()},
        "note": "R2 describes how closely a fitted curve follows one well's reads. Wells below the threshold keep their "
                "measured growth area; only their fitted parameters are left out.",
        "summary": summary(table),
        "stored_tables": stored,
    }
    rows.write_text(text, encoding="utf-8")
    OUTPUT.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
