"""Guard the scientific definitions and comparison family of the AUC follow-up."""

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from statsmodels.stats.multitest import multipletests

SPEC = importlib.util.spec_from_file_location(
    "growth_auc_primary", Path(__file__).parents[1] / "scripts/analyze_growth_auc_primary.py"
)
assert SPEC is not None and SPEC.loader is not None
MOD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)


@pytest.fixture
def complete_time_course():
    """A complete plate with nonzero replicate variance and signed AUC values."""
    return pd.DataFrame(
        [
            {
                "condition": condition,
                "well": f"{'BCD'[replicate]}{i + 1}",
                "time_h": time,
                "OD600_blank_subtracted": 10 * (i + 1)
                + (i - 2.2) * (1 + replicate / 10) * (time - 2) / 48,
            }
            for i, condition in enumerate(MOD.CANDIDATES + [MOD.CONTROL, "MP"])
            for replicate in range(3)
            for time in np.linspace(2, 50, 145)
        ]
    )


@pytest.mark.parametrize("key", ["condition", "well"])
def test_unassigned_observation_is_rejected_not_silently_dropped(complete_time_course, key):
    extra = complete_time_course.iloc[[0]].copy()
    extra[key] = None
    long = pd.concat([complete_time_course, extra], ignore_index=True)
    with pytest.raises(ValueError, match="identity|identities|missing"):
        MOD.validation_metrics(long)


def test_one_physical_well_cannot_belong_to_two_conditions(complete_time_course):
    long = complete_time_course.replace({"well": {"B2": "B1"}})
    with pytest.raises(ValueError, match="well|identity"):
        MOD.validation_metrics(long)


def test_plot_preserves_signed_data_and_reports_actual_interval(complete_time_course, tmp_path):
    wells = MOD.validation_metrics(complete_time_course)
    contrasts = MOD.validation_contrasts(wells, "auc_above_first")
    figure = MOD.validation_figure(complete_time_course, wells, contrasts, tmp_path)
    axis = figure.axes[1]
    lower, upper = axis.get_ylim()
    assert lower < wells.auc_above_first.min() < 0
    assert upper > wells.auc_above_first.max() > 30
    assert axis.get_title() == "Observed interval: 2.000–50.000 h"
    assert "* p < 0.05" in figure.texts[0].get_text()
    assert (tmp_path / "48well_auc_primary.png").stat().st_size > 0
    assert (tmp_path / "48well_auc_primary.pdf").stat().st_size > 0


@pytest.fixture
def round1_data_root(tmp_path, monkeypatch):
    """Three real TSV fixtures with four replicates per own-plate design/control."""
    monkeypatch.syspath_prepend(str(Path(__file__).parents[1] / "scripts"))
    folder = tmp_path / MOD.ROUND1
    folder.mkdir(parents=True)
    for plate in (1, 2, 3):
        rows = []
        for index in range(96):
            condition = MOD.CONTROL if index < 4 else f"MPOB_{(plate - 1) * 23 + index // 4:03d}"
            value = 0.01 * (1 + index // 4) + 0.002 * (index % 4)
            row = {"Well": f"{'ABCDEFGH'[index % 8]}{index // 8 + 1}", "Condition_ID": condition}
            for n, hour in enumerate((17, 30, 46), 1):
                column = f"OD600_{hour}hrs" if plate == 3 else f"OD600_t{n}"
                row[column] = n * value
            rows.append(row)
        pd.DataFrame(rows).to_csv(folder / f"plate{plate}.tsv", sep="\t", index=False)
    return tmp_path


@pytest.mark.parametrize("defect", ["missing_well", "unknown_design"])
def test_round1_rejects_invalid_identities_even_when_counts_match(round1_data_root, defect):
    path = round1_data_root / MOD.ROUND1 / "plate1.tsv"
    plate = pd.read_csv(path, sep="\t")
    if defect == "missing_well":
        plate.loc[0, "Well"] = None
    else:
        plate.loc[plate.Condition_ID == "MPOB_001", "Condition_ID"] = "MPOB_999"
    plate.to_csv(path, sep="\t", index=False)
    with pytest.raises(ValueError, match="well|identities|design"):
        MOD.round1_metrics(round1_data_root)


def test_round1_keeps_observed_bounds_and_own_plate_controls(round1_data_root):
    wells, contrasts = MOD.round1_metrics(round1_data_root)
    assert len(wells) == 288
    assert len(contrasts) == 3 * 69
    expected = 13 * (wells.OD600_t1 + wells.OD600_t2) / 2
    expected += 16 * (wells.OD600_t2 + wells.OD600_t3) / 2
    np.testing.assert_allclose(wells.sparse_auc_observed_17_46, expected)
    np.testing.assert_allclose(wells.sparse_auc_above_17h, expected - 29 * wells.OD600_t1)
    for row in contrasts.itertuples():
        control = wells[(wells.Plate == row.plate) & (wells.Condition_ID == MOD.CONTROL)]
        assert row.reference_mean == pytest.approx(control[row.metric].mean())
    for _, family in contrasts.groupby("metric"):
        np.testing.assert_allclose(family.p_holm, multipletests(family.p, method="holm")[1])
        np.testing.assert_allclose(family.q_bh, multipletests(family.p, method="fdr_bh")[1])


def test_irregular_integral_keeps_negative_area_and_observed_bounds():
    # First reading is at 2 h, not 0. Signed trapezoids: -3 + 4 = 1 OD h.
    raw, delta = MOD.integrals(np.array([2.0, 5.0, 9.0]), np.array([4.0, 2.0, 8.0]))
    assert raw == pytest.approx(29.0)
    assert delta == pytest.approx(1.0)
    assert MOD.integrals(np.array([2.0, 5.0, 9.0]), np.array([14.0, 12.0, 18.0]))[
        1
    ] == pytest.approx(delta)


@pytest.mark.parametrize(
    "t,y", [([0, 0, 1], [1, 2, 3]), ([0, 2, 1], [1, 2, 3]), ([0, 1, 2], [1, np.nan, 3])]
)
def test_invalid_series_fails_instead_of_dropping_points(t, y):
    with pytest.raises(ValueError):
        MOD.integrals(np.asarray(t), np.asarray(y))


def test_family_contains_five_candidates_and_oriented_development_contrast():
    names = MOD.CANDIDATES + [MOD.CONTROL, "MP"]
    wells = pd.DataFrame(
        [
            {"condition": name, "auc_above_first": i + value}
            for i, name in enumerate(names)
            for value in [1.0, 1.2, 1.5]
        ]
    )
    table = MOD.validation_contrasts(wells, "auc_above_first")
    assert len(table) == 6
    assert set(zip(table.condition, table.reference)) == {
        *((name, MOD.CONTROL) for name in MOD.CANDIDATES),
        (MOD.CONTROL, "MP"),
    }
    assert np.allclose(table.p_holm, multipletests(table.p, method="holm")[1])
    assert (table.ci_low < table.mean_difference).all()
    assert (table.ci_high > table.mean_difference).all()


def test_incomplete_comparison_family_is_rejected():
    with pytest.raises(ValueError, match="conditions"):
        MOD.validation_contrasts(
            pd.DataFrame({"condition": [MOD.CONTROL] * 3, "auc_above_first": [1, 2, 3]}),
            "auc_above_first",
        )


def test_missing_read_in_every_well_is_not_a_complete_grid():
    long = pd.DataFrame(
        [
            {
                "condition": c,
                "well": f"{i}-{r}",
                "time_h": float(t),
                "OD600_blank_subtracted": float(t) / 100,
            }
            for i, c in enumerate(MOD.CANDIDATES + [MOD.CONTROL, "MP"])
            for r in range(3)
            for t in range(144)
        ]
    )
    with pytest.raises(ValueError, match="145"):
        MOD.validation_metrics(long)
