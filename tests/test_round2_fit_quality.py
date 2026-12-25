"""How well the Gompertz curves fit each Round-2 well, and which wells the MPOB_008 comparison rests on."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pandas as pd
import pytest

from scripts.adhoc import record_round2_fit_quality_20261203 as recorder

ROOT = Path(__file__).resolve().parents[1]
RECORD = json.loads((ROOT / "provenance/reproduction/round2_fit_quality_2026-12-03.json").read_text(encoding="utf-8"))
WELLS = pd.read_csv(ROOT / RECORD["per_well_table"]["path"], sep="\t")


def test_the_summary_follows_from_the_per_well_table() -> None:
    assert len(WELLS) == 292 and not WELLS.duplicated(["plate", "well"]).any()
    assert recorder.summary(WELLS) == RECORD["summary"]
    assert recorder.sha256(ROOT / RECORD["per_well_table"]["path"]) == RECORD["per_well_table"]["sha256"]


def test_every_well_of_the_mpob_008_comparison_fits_above_099() -> None:
    """The comparison uses four wells of the medium and the four control wells on its plate, at 590 nm."""
    plates = set(WELLS.loc[WELLS.medium == "MPOB_008", "plate"])
    compared = WELLS[WELLS.plate.isin(plates) & WELLS.medium.isin(["MPOB_008", "ctrl_media"])]
    assert len(plates) == 1 and compared.medium.value_counts().to_dict() == {"MPOB_008": 4, "ctrl_media": 4}
    assert (compared.r2_590 > 0.99).all()
    assert RECORD["summary"]["590"]["wells_above_0.99"] < len(WELLS) * 0.6


def test_fits_recompute_from_the_raw_reads() -> None:
    root = Path(os.environ.get("MGA_DATA_ROOT", ROOT))
    if not (root / recorder.DATA / "well_assignment.xlsx").is_file() or not list((root / recorder.DATA).glob(recorder.READS)):
        pytest.skip("the raw reads are in the deposit, not in this checkout")
    found = recorder.per_well(root)
    pd.testing.assert_frame_equal(found, WELLS, check_exact=False, rtol=0, atol=2e-4)
