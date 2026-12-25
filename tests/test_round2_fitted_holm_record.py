"""The record of the Round-2 590 nm Holm tests on fitted peak and fitted slope (review of 2026-12-04).

``scripts/adhoc/recompute_round2_fitted_peak_slope_holm_590_20261204.py`` writes it. CI has no
campaign data, so the record is checked against itself and against the area record it uses as a
positive control. Where the data is present (set MGA_DATA_ROOT to a checkout that holds it), the
record is written again and must match byte for byte.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = Path(os.environ.get("MGA_DATA_ROOT", ROOT))
RECORD = ROOT / "provenance/reproduction/round2_fitted_peak_slope_holm_590_2026-12-04.json"
SCRIPT = ROOT / "scripts/adhoc/recompute_round2_fitted_peak_slope_holm_590_20261204.py"
AREA_RECORD = ROOT / "provenance/reproduction/round2_screen_own_plate_590_2026-11-16.json"
PER_WELL = "outputs/round2_kinetic_fits_590/per_well_gompertz_590nm.tsv"


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_family_sizes_follow_from_the_failed_fits() -> None:
    record = load(RECORD)
    assert record["fit_quality_failures"] == {"MPOB_001": 2, "MPOB_009": 4, "MPOB_024": 2}
    sizes = {
        family: {m["families"][family]["holm_m"] for m in record["measures"].values()}
        for family in record["families"]
    }
    assert sizes == {"all_wells_m69": {69}, "gated_min2_m68": {68}, "gated_min2_m69": {69}, "gated_all4_m66": {66}}
    for measure in record["measures"].values():
        assert measure["families"]["gated_min2_m68"]["untested"] == ["MPOB_009"]
        assert measure["families"]["gated_all4_m66"]["untested"] == ["MPOB_001", "MPOB_009", "MPOB_024"]


def test_reported_values_fit_every_family_but_the_all_four_rule() -> None:
    """At three decimals 0.002 (peak A) and 0.013 (slope) hold for 69 or 68 media, not for 66."""
    measures = load(RECORD)["measures"]
    peak = {f: r["MPOB_008"]["p_holm_3dp"] for f, r in measures["fitted_peak_A"]["families"].items()}
    slope = {f: r["MPOB_008"]["p_holm_3dp"] for f, r in measures["fitted_slope_mu_max"]["families"].items()}
    assert set(peak.values()) == {0.002}
    assert slope == {"all_wells_m69": 0.013, "gated_min2_m68": 0.013, "gated_min2_m69": 0.013, "gated_all4_m66": 0.012}
    alternative = measures["fitted_peak_K_alternative"]["families"]
    assert all(r["MPOB_008"]["p_holm_3dp"] > 0.04 for r in alternative.values())


def test_area_positive_control_matches_the_area_record() -> None:
    control = load(RECORD)["area_positive_control"]
    counts = load(AREA_RECORD)["counts"]
    assert control["matches_record"] is True
    assert {k: control[k] for k in ("media", "holm_lt_0.05", "holm_higher", "holm_lower")} == {
        k: counts[k] for k in ("media", "holm_lt_0.05", "holm_higher", "holm_lower")
    }
    assert round(control["MPOB_008"]["p_holm"], 4) == 0.0008


@pytest.mark.skipif(not (DATA_ROOT / PER_WELL).is_file(), reason="campaign data is not in the repository")
def test_record_is_written_again_from_the_data(tmp_path: Path) -> None:
    out = tmp_path / "record.json"
    subprocess.run([sys.executable, str(SCRIPT), "--root", str(DATA_ROOT), "--output", str(out)],
                   check=True, capture_output=True, cwd=ROOT)
    assert out.read_bytes() == RECORD.read_bytes()
