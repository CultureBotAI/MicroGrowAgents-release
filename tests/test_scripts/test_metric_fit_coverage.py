"""Channel-specific fit coverage and the distinct condition rules (#840, #841)."""
from __future__ import annotations

import pandas as pd
import pytest

from scripts import build_metric_sensitivity_table as sensitivity
from scripts import regenerate_response_surface_grid as grid


def _wells(wavelength: int) -> pd.DataFrame:
    """Four real-format replicate rows per condition, including usable controls."""
    accepted = {"MPOB_001": 1 if wavelength == 740 else 2,
                "MPOB_009": 0, "MPOB_024": 1 if wavelength == 740 else 2,
                "MPOB_008": 4, "ctrl_media": 4}
    return pd.DataFrame([
        {"Condition_ID": condition, "Plate": 1,
         "AUC_above_baseline": 1.0 + condition_index + replicate / 10,
         "mu_max": 0.1 + condition_index / 100 + replicate / 1000,
         "fit_quality_ok": replicate < n_good}
        for condition_index, (condition, n_good) in enumerate(accepted.items())
        for replicate in range(4)
    ])


@pytest.mark.parametrize("wavelength, expected_contrast, dropped", [
    (740, {"MPOB_008"}, 3),
    (590, {"MPOB_001", "MPOB_024", "MPOB_008"}, 1),
])
def test_same_wells_produce_the_registered_distinct_condition_sets(
    wavelength: int, expected_contrast: set[str], dropped: int,
) -> None:
    wells = _wells(wavelength)
    surface = grid.aggregate_condition_metrics(wells).set_index("condition")
    surface_conditions = set(surface[grid.SLOPE.key].dropna().index) - {grid.CONTROL}
    fitted, dropped_wells, dropped_conditions = sensitivity.fitted_parameter_inputs(wells)
    contrast = sensitivity.within_plate_contrast(fitted, value_col="mu_max")
    ranked = contrast.dropna(subset=["delta_vs_plate_control"])
    assert surface_conditions == {"MPOB_001", "MPOB_024", "MPOB_008"}
    assert set(ranked["Condition_ID"]) == expected_contrast
    assert dropped_conditions == dropped
    assert dropped_wells == {740: 10, 590: 8}[wavelength]
    assert set(surface[grid.AUC.key].dropna().index) == set(wells["Condition_ID"])


def test_report_derives_fit_exclusions_separately_for_both_channels() -> None:
    table = pd.DataFrame([{
        "label": "fitted maximum slope", "wavelength_nm": 740,
        "requires_good_fit": True, "wells_dropped_poor_fit": 10,
        "conditions_dropped_poor_fit": 3,
    }])
    text = "\n".join(sensitivity.fit_quality_report(table, {740: _wells(740), 590: _wells(590)}))
    assert "| 590 | 8 / 20 | 1 |" in text
    assert "| 740 | 10 / 20 | 3 |" in text
    assert "MPOB_001: 2 / 4" in text and "MPOB_001: 3 / 4" in text
    assert "| Measure | Wavelength (nm) |" in text
    assert "| fitted maximum slope | 740 | yes | 10 | 3 |" in text


def test_report_recomputes_counts_when_a_channel_changes() -> None:
    changed = _wells(590)
    changed["fit_quality_ok"] = True
    table = pd.DataFrame(columns=["label", "wavelength_nm", "requires_good_fit",
                                  "wells_dropped_poor_fit", "conditions_dropped_poor_fit"])
    text = "\n".join(sensitivity.fit_quality_report(table, {590: changed}))
    assert "| 590 | 0 / 20 | 0 |" in text
    assert "8 / 20" not in text and "10 / 292" not in text
