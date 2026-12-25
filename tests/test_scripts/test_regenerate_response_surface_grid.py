"""The pairwise response-surface grid generator (#595).

The defect that motivated the script was a label: the render in the document called the
lower-triangle quantity a specific growth rate when ``fit_kinetic_curves.py`` establishes it
is a maximum slope in OD/h. So the properties under test are the ones that make the figure
say what the data are: the slope is averaged over acceptable fits only while the measured
AUC uses every well; a condition with no acceptable fit leaves the slope surface and the
title's count says so; a panel really holds the four off-axis factors at the reference; an
argmax on the panel edge is flagged rather than presented as an optimum; inputs the RBF
would silently turn into a blank panel are refused; and the in-render title names the slope
for what it is.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from microgrowagents.failures import DegradedOperationError, capture_degraded_operations
from scripts import regenerate_response_surface_grid as grid

FACTOR_COLS = list(grid.FACTOR_COLUMNS)
WEIGHTS = np.array([2.0, -1.0, 0.5, 3.0, -2.0, 1.0])

#: Degraded-operation names. A test filters by the operation it is about, because a run
#: outside a git checkout also reports the generator commit as unknown (#1011).
CONTROL_EXCLUSION = "response_surface_grid.control_exclusion"
GENERATOR_COMMIT = "response_surface_grid.generator_commit"
#: A fixed run record for tests whose subject is not provenance: with it, build() never
#: consults git, so the git lookup cannot raise first in strict mode (#1011).
FIXED_RUN_METADATA = {
    "inputs": {},
    "generator": {"path": "fixed", "sha256": "0" * 64, "git_commit": None, "generator_matches_commit": None},
}


def _per_well() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Condition_ID": ["MPOB_001"] * 3 + ["MPOB_002"] * 2,
            "AUC_above_baseline": [1.0, 2.0, 3.0, 10.0, 20.0],
            "mu_max": [0.10, 0.20, 0.90, 0.5, 0.7],
            "fit_quality_ok": [True, True, False, False, False],
        }
    )


def test_slope_uses_acceptable_fits_only_while_auc_uses_every_well():
    out = grid.aggregate_condition_metrics(_per_well()).set_index("condition")
    assert out.loc["MPOB_001", grid.AUC.key] == pytest.approx(2.0)  # all three wells
    assert out.loc["MPOB_001", grid.SLOPE.key] == pytest.approx(0.15)  # the 0.90 bad fit is out
    assert out.loc["MPOB_001", "n_good_fit_wells"] == 2
    assert np.isnan(out.loc["MPOB_002", grid.SLOPE.key])  # no acceptable fit -> NaN, not a number
    assert out.loc["MPOB_002", grid.AUC.key] == pytest.approx(15.0)
    assert out.loc["MPOB_002", "n_good_fit_wells"] == 0


def test_text_flags_are_not_all_truthy():
    """A TSV read with the flag as text must not treat the string 'False' as True."""
    pw = _per_well()
    pw["fit_quality_ok"] = pw["fit_quality_ok"].map({True: "True", False: "False"})
    out = grid.aggregate_condition_metrics(pw).set_index("condition")
    assert out.loc["MPOB_001", grid.SLOPE.key] == pytest.approx(0.15)
    assert np.isnan(out.loc["MPOB_002", grid.SLOPE.key])


def test_missing_fit_quality_flag_is_a_clear_error():
    with pytest.raises(SystemExit, match="fit_quality_ok"):
        grid.aggregate_condition_metrics(_per_well().drop(columns=["fit_quality_ok"]))


def test_triangles_carry_the_captioned_metrics():
    assert grid.triangle_metric(0, 1) is grid.AUC  # above the diagonal
    assert grid.triangle_metric(1, 0) is grid.SLOPE  # below it
    assert grid.triangle_metric(2, 2) is None


def _linear_conditions(n: int = 40, seed: int = 0) -> pd.DataFrame:
    """Conditions whose metric is an exact linear function of the six factors."""
    rng = np.random.default_rng(seed)
    x = rng.uniform(0.0, 10.0, size=(n, 6))
    df = pd.DataFrame(x, columns=FACTOR_COLS)
    df.insert(0, "condition", [f"MPOB_{i:03d}" for i in range(1, n + 1)])
    df[grid.AUC.key] = x @ WEIGHTS
    df[grid.SLOPE.key] = x @ WEIGHTS
    return df


def test_panel_slice_holds_the_other_four_factors_at_the_reference():
    conditions = _linear_conditions()
    surface, _ = grid.fit_surface(conditions, grid.AUC, "thin_plate_spline", smoothing=0.0)
    reference = conditions.loc[3, FACTOR_COLS].to_numpy(dtype=float)
    gx, gy, z = grid.panel_slice(surface, x_factor=4, y_factor=1, reference=reference, grid_n=7)
    expected = np.empty_like(z)
    for iy, y in enumerate(gy):
        for ix, x in enumerate(gx):
            point = reference.copy()
            point[4], point[1] = x, y
            expected[iy, ix] = point @ WEIGHTS
    assert z.shape == (7, 7)
    # A thin-plate spline reproduces a plane to machine precision; an x/y swap is off by ~10.
    assert np.allclose(z, expected, atol=1e-6)


def test_argmax_on_the_panel_edge_is_flagged():
    z = np.array([[1.0, 2.0, 3.0], [4.0, 9.0, 5.0], [6.0, 7.0, 8.0]])
    assert grid.slice_argmax(z) == (1, 1, False)
    z[2, 0] = 20.0
    assert grid.slice_argmax(z) == (2, 0, True)
    # A plane has no interior optimum, so a linear surface must be flagged on every panel.
    conditions = _linear_conditions()
    surface, _ = grid.fit_surface(conditions, grid.AUC, "thin_plate_spline", smoothing=0.0)
    _, _, z = grid.panel_slice(surface, 0, 3, conditions.loc[0, FACTOR_COLS].to_numpy(float), 9)
    assert grid.slice_argmax(z)[2] is True


def test_smoothing_is_chosen_by_leave_one_out_with_a_recorded_table():
    conditions = _linear_conditions()
    x01 = grid.unit_scale(conditions[FACTOR_COLS].to_numpy(float), conditions[FACTOR_COLS].min().to_numpy(), conditions[FACTOR_COLS].max().to_numpy())
    best, table = grid.choose_smoothing(x01, conditions[grid.AUC.key].to_numpy(float), "thin_plate_spline", candidates=(0.01, 1.0, 100.0))
    assert set(table["smoothing"]) == {0.01, 1.0, 100.0}
    assert best == table.loc[table["selection_loocv_rmse"].idxmin(), "smoothing"]


def test_surface_records_leave_one_out_skill_against_the_null():
    conditions = _linear_conditions()
    surface, table = grid.fit_surface(conditions, grid.AUC, "thin_plate_spline", smoothing=0.01)
    assert surface.null_rmse == pytest.approx(grid.null_loocv_rmse(conditions[grid.AUC.key].to_numpy(float)))
    assert surface.nested_rmse < surface.null_rmse  # a plane is learnable from 40 points
    assert 0.9 < surface.r2_nested <= 1.0
    assert table["chosen"].sum() == 1 and "null_loocv_rmse" in table.columns


def test_null_rmse_is_the_leave_one_out_mean_predictor():
    y = np.array([1.0, 2.0, 3.0, 6.0])
    # held-out 1 predicted by mean(2,3,6)=11/3, etc.
    expected = np.sqrt(np.mean([(1 - 11 / 3) ** 2, (2 - 10 / 3) ** 2, (3 - 3) ** 2, (6 - 2) ** 2]))
    assert grid.null_loocv_rmse(y) == pytest.approx(expected)


def test_title_names_the_slope_for_what_it_is_and_counts_each_surface():
    conditions = _linear_conditions()
    conditions.loc[0, grid.SLOPE.key] = np.nan  # one condition with no acceptable fit
    surfaces = {m.key: grid.fit_surface(conditions, m, "thin_plate_spline", smoothing=0.1)[0] for m in (grid.AUC, grid.SLOPE)}
    title = grid.figure_title(590, "MPOB_004", surfaces)
    assert "590 nm" in title
    assert "fitted maximum slope (OD h⁻¹)" in title
    assert "AUC above baseline" in title
    assert "MPOB_004" in title
    assert "upper: n = 40" in title and "lower: n = 39" in title
    assert "nested leave-one-out RMSE" in title and "hollow" in title and "off-axis factors vary" in title
    for wrong in ("specific growth", "growth rate", "μmax", "μ_max", "mu_max", "1/h", "h⁻¹,", "doubling"):
        assert wrong not in title


def _write_inputs(tmp_path: Path, conditions: pd.DataFrame, bad_fit: str | None = None) -> tuple[Path, Path]:
    levels = conditions[["condition", *FACTOR_COLS]].copy()
    # Table units are mM; the script displays CoCl2 and PQQ in µM, so give the table mM values.
    for f in grid.FACTORS:
        levels[f.column] = levels[f.column] / f.display_scale
    conditions_csv = tmp_path / "conditions.csv"
    levels.to_csv(conditions_csv, index=False)
    rows = []
    for _, row in conditions.iterrows():
        for rep in range(2):
            rows.append(
                {
                    "Condition_ID": row["condition"],
                    "AUC_above_baseline": row[grid.AUC.key] + rep * 0.01,
                    "mu_max": abs(row[grid.SLOPE.key]) / 100 + rep * 0.001,
                    "fit_quality_ok": row["condition"] != bad_fit,
                }
            )
    fits_tsv = tmp_path / "fits.tsv"
    pd.DataFrame(rows).to_csv(fits_tsv, sep="\t", index=False)
    return fits_tsv, conditions_csv


def test_end_to_end_drops_the_no_good_fit_condition_from_the_slope_surface_only(tmp_path: Path):
    conditions = _linear_conditions(n=25)
    fits_tsv, conditions_csv = _write_inputs(tmp_path, conditions, bad_fit="MPOB_007")
    out_dir = tmp_path / "out"
    png = grid.build(fits_tsv, conditions_csv, out_dir, "MPOB_004", 590, grid_n=8, kernel="thin_plate_spline", smoothing=0.1, dpi=40, reference_mode="raw")

    assert png == out_dir / "response_surface_grid_590nm.png" and png.stat().st_size > 0
    assert (out_dir / "response_surface_grid_590nm.pdf").stat().st_size > 0
    written = pd.read_csv(out_dir / "response_surface_grid_590nm_conditions.tsv", sep="\t").set_index("condition")
    assert len(written) == 25 and set(FACTOR_COLS) <= set(written.columns)
    assert np.isnan(written.loc["MPOB_007", grid.SLOPE.key]) and written.loc["MPOB_007", "n_good_fit_wells"] == 0
    assert np.isfinite(written.loc["MPOB_007", grid.AUC.key])  # measured AUC survives a bad fit
    # The displayed CoCl2/PQQ are back in µM, i.e. what the linear model was built on.
    for col in ("CoCl2", "PQQ"):
        assert np.allclose(written[col].sort_index().to_numpy(), conditions.set_index("condition")[col].sort_index().to_numpy())
    panels = pd.read_csv(out_dir / "response_surface_grid_590nm_panels.tsv", sep="\t")
    assert len(panels) == 30  # 15 pairs x 2 triangles
    assert set(panels["metric"]) == {grid.AUC.key, grid.SLOPE.key}
    assert panels["argmax_on_boundary"].all()  # a plane peaks on the edge of every panel
    assert (panels["argmax_value"] >= 0).any() and panels[["argmax_x", "argmax_y"]].notna().all().all()
    ref = conditions.set_index("condition").loc["MPOB_004"]
    row = panels[(panels["x_factor"] == "Methanol") & (panels["y_factor"] == "Phosphates")].iloc[0]
    assert row["reference_x"] == pytest.approx(ref["Methanol"]) and row["reference_y"] == pytest.approx(ref["Phosphates"])
    smoothing = pd.read_csv(out_dir / "response_surface_grid_590nm_smoothing.tsv", sep="\t")
    assert set(smoothing["metric"]) == {grid.AUC.key, grid.SLOPE.key}
    assert set(smoothing.columns) >= {"selection_loocv_rmse", "null_loocv_rmse", "chosen"}
    skill = pd.read_csv(out_dir / "response_surface_grid_590nm_skill.tsv", sep="\t")
    assert skill["minimum_wells_per_condition"].eq(1).all()
    assert skill.loc[skill["metric"] == grid.SLOPE.key, "requires_good_fit"].all()
    assert not skill.loc[skill["metric"] == grid.AUC.key, "requires_good_fit"].any()
    assert len(skill) == 2 and set(skill["control"]) == {"absent"}


def test_title_free_render_keeps_panel_canvas_and_diagnostics(tmp_path: Path):
    """A long diagnostic title must not expand the placement canvas (#822)."""
    import json

    from PIL import Image

    conditions = _linear_conditions(n=12)
    fits, levels = _write_inputs(tmp_path, conditions)
    png = grid.build(
        fits, levels, tmp_path / "out", "MPOB_004", 590, grid_n=5,
        kernel="thin_plate_spline", smoothing=0.1, dpi=200,
        reference_mode="raw", no_title=True,
    )
    with Image.open(png) as image:
        width, height = image.size
    assert width * height < 25_000_000
    assert 0.9 < width / height < 1.08
    metadata = json.loads(png.with_name(png.stem + "_render.json").read_text())
    assert metadata["title_visible"] is False
    assert "nested leave-one-out RMSE" in metadata["diagnostics"]
    assert "no pointwise uncertainty band" in metadata["diagnostics"]


def test_nan_factor_level_is_refused_not_rendered_blank(tmp_path: Path):
    conditions = _linear_conditions(n=20)
    fits_tsv, conditions_csv = _write_inputs(tmp_path, conditions)
    levels = pd.read_csv(conditions_csv)
    levels.loc[2, "Succinate"] = np.nan
    levels.to_csv(conditions_csv, index=False)
    with pytest.raises(SystemExit, match="non-finite factor"):
        grid.load_conditions(conditions_csv, fits_tsv)


def test_duplicate_condition_rows_are_refused(tmp_path: Path):
    conditions = _linear_conditions(n=20)
    fits_tsv, conditions_csv = _write_inputs(tmp_path, conditions)
    levels = pd.read_csv(conditions_csv)
    pd.concat([levels, levels.iloc[[0]]]).to_csv(conditions_csv, index=False)
    with pytest.raises(SystemExit, match="duplicate condition"):
        grid.load_conditions(conditions_csv, fits_tsv)


def test_missing_reference_condition_is_an_error(tmp_path: Path):
    conditions = _linear_conditions(n=12)
    surfaces = {m.key: grid.fit_surface(conditions, m, "thin_plate_spline", smoothing=0.1)[0] for m in (grid.AUC, grid.SLOPE)}
    with pytest.raises(SystemExit):
        grid.render(conditions, surfaces, "MPOB_999", 590, 5, tmp_path, 40)


def test_grid_n_below_two_is_an_error_before_matplotlib(tmp_path: Path):
    conditions = _linear_conditions(n=12)
    surfaces = {m.key: grid.fit_surface(conditions, m, "thin_plate_spline", smoothing=0.1)[0] for m in (grid.AUC, grid.SLOPE)}
    with pytest.raises(SystemExit, match="grid-n"):
        grid.render(conditions, surfaces, "MPOB_001", 590, 1, tmp_path, 40)


# ── #720: the skill figure must be held-out, and the plate-referenced variant alongside ──


def _write_plate_inputs(tmp_path: Path, conditions: pd.DataFrame, n_plates: int = 2, offsets=(0.0, 5.0)) -> tuple[Path, Path]:
    """Two wells per condition, conditions dealt round-robin onto plates, each plate carrying
    two ``ctrl_media`` wells, and a known additive per-plate offset on every well."""
    levels = conditions[["condition", *FACTOR_COLS]].copy()
    for f in grid.FACTORS:
        levels[f.column] = levels[f.column] / f.display_scale
    # Control levels inside the design box (5.0 in display units, so /display_scale in table units).
    ctrl_levels = {"condition": grid.CONTROL, **{f.column: 5.0 / f.display_scale for f in grid.FACTORS}}
    conditions_csv = tmp_path / "conditions.csv"
    pd.concat([levels, pd.DataFrame([ctrl_levels])]).to_csv(conditions_csv, index=False)
    rows = []
    for i, (_, row) in enumerate(conditions.iterrows()):
        plate = (i % n_plates) + 1
        for rep in range(2):
            rows.append({
                "Plate": plate, "Condition_ID": row["condition"],
                "AUC_above_baseline": row[grid.AUC.key] + rep * 0.01 + offsets[plate - 1],
                "mu_max": abs(row[grid.SLOPE.key]) / 100 + rep * 0.001 + offsets[plate - 1] / 100,
                "fit_quality_ok": True,
            })
    for plate in range(1, n_plates + 1):
        for rep in range(2):
            rows.append({
                "Plate": plate, "Condition_ID": grid.CONTROL,
                "AUC_above_baseline": 3.0 + rep * 0.2 + offsets[plate - 1],
                "mu_max": 0.03 + rep * 0.002 + offsets[plate - 1] / 100,
                "fit_quality_ok": True,
            })
    fits_tsv = tmp_path / "fits.tsv"
    pd.DataFrame(rows).to_csv(fits_tsv, sep="\t", index=False)
    return fits_tsv, conditions_csv


def test_nested_loocv_never_lets_the_held_out_point_choose_its_smoothing():
    """Each held-out prediction must equal what an inner selection on the OTHER points,
    followed by a fit on those points only, predicts. A single-loop score (choose on all n,
    then score on all n) is exactly what this rules out."""
    rng = np.random.default_rng(3)
    conditions = _linear_conditions(n=12, seed=3)
    y = conditions[grid.AUC.key].to_numpy(float) + rng.normal(0, 2.0, 12)
    x = conditions[FACTOR_COLS].to_numpy(float)
    x01 = grid.unit_scale(x, x.min(axis=0), x.max(axis=0))
    cands = (0.01, 1.0, 100.0)
    pred, chosen = grid.nested_loocv_predictions(x01, y, "thin_plate_spline", cands)
    for k in range(12):
        keep = np.arange(12) != k
        s_inner, _ = grid.choose_smoothing(x01[keep], y[keep], "thin_plate_spline", cands)
        assert chosen[k] == s_inner
        expect = float(grid._fit_rbf(x01[keep], y[keep], s_inner, "thin_plate_spline")(x01[k : k + 1])[0])
        assert pred[k] == pytest.approx(expect)


def test_nested_and_tuning_scores_differ_when_folds_disagree_on_the_smoothing():
    """The whole point of #720, on data built so the folds cannot all agree: one condition
    is an outlier, and a fold that holds it out prefers a rougher surface than the folds
    that keep it. Then the nested RMSE is provably not the single-loop tuning RMSE."""
    conditions = _linear_conditions(n=12, seed=5)
    y = conditions[grid.AUC.key].to_numpy(float).copy()
    y[0] += 80.0  # one wild point
    x = conditions[FACTOR_COLS].to_numpy(float)
    x01 = grid.unit_scale(x, x.min(axis=0), x.max(axis=0))
    cands = (0.001, 0.3, 30.0)
    pred, chosen = grid.nested_loocv_predictions(x01, y, "thin_plate_spline", cands)
    s_all, table = grid.choose_smoothing(x01, y, "thin_plate_spline", cands)
    assert len(set(chosen.tolist())) > 1, "fixture no longer makes the folds disagree; rebuild it"
    nested_rmse = float(np.sqrt(np.mean((pred - y) ** 2)))
    tuning_rmse = float(table.loc[table["smoothing"] == s_all, "selection_loocv_rmse"].iloc[0])
    assert nested_rmse != pytest.approx(tuning_rmse, rel=1e-6)


def test_surface_separates_the_tuning_score_from_the_held_out_one():
    rng = np.random.default_rng(1)
    conditions = _linear_conditions(n=14, seed=1)
    conditions[grid.AUC.key] += rng.normal(0, 3.0, 14)
    surface, table = grid.fit_surface(conditions, grid.AUC, "thin_plate_spline", smoothing=None)
    assert surface.smoothing_selected_by == "nested_loocv"
    assert surface.selection_rmse == pytest.approx(float(table.loc[table["chosen"], "selection_loocv_rmse"].iloc[0]))
    assert surface.nested_rmse == pytest.approx(float(np.sqrt(np.mean((surface.heldout_pred - conditions[grid.AUC.key].to_numpy(float)) ** 2))))
    assert len(surface.heldout_pred) == 14
    row = grid.skill_row(surface, "raw")
    assert row["r2_optimism"] == pytest.approx(row["r2_selection"] - row["r2_nested"])
    assert {"nested_loocv_rmse", "selection_loocv_rmse", "r2_nested", "r2_selection", "null_loocv_rmse"} <= set(row)
    # the selection table itself carries no skill column, so it cannot be read as one
    assert not any("nested" in c or "r2" in c for c in table.columns)


def test_a_pinned_smoothing_has_no_selection_so_both_scores_coincide():
    conditions = _linear_conditions(n=12)
    surface, _ = grid.fit_surface(conditions, grid.AUC, "thin_plate_spline", smoothing=0.3)
    assert surface.smoothing_selected_by == "argument"
    assert surface.nested_rmse == pytest.approx(surface.selection_rmse)


def test_title_reports_nested_skill_and_names_the_selection_score_a_tuning_score():
    conditions = _linear_conditions(n=12)
    surfaces = {m.key: grid.fit_surface(conditions, m, "thin_plate_spline", smoothing=0.1)[0] for m in (grid.AUC, grid.SLOPE)}
    title = grid.figure_title(590, "MPOB_004", surfaces)
    assert "nested leave-one-out RMSE" in title and "held-out R²" in title
    assert "tuning score, not skill" in title
    assert "no pointwise uncertainty band" in title
    assert "(R² " not in title  # the old bare R² that read as skill


def test_plate_reference_subtracts_each_plates_own_control_mean():
    per_well = pd.DataFrame({
        "Plate": [1, 1, 1, 2, 2, 2],
        "Condition_ID": ["A", grid.CONTROL, grid.CONTROL, "A", grid.CONTROL, grid.CONTROL],
        "AUC_above_baseline": [5.0, 1.0, 3.0, 15.0, 11.0, 13.0],  # plate offset +10; ctrl mean 2 vs 12
        "mu_max": [0.5, 0.1, 0.9, 0.7, 0.2, 0.2],
        "fit_quality_ok": [True, True, False, True, True, True],  # plate-1 slope reference = good well only
    })
    ref = grid.plate_reference(per_well)
    assert ref.loc[0, "AUC_above_baseline"] == pytest.approx(3.0) and ref.loc[3, "AUC_above_baseline"] == pytest.approx(3.0)
    assert ref.loc[0, "mu_max"] == pytest.approx(0.4)  # 0.5 - 0.1, the rejected 0.9 control fit excluded
    assert ref.loc[3, "mu_max"] == pytest.approx(0.5)
    agg = grid.aggregate_condition_metrics(per_well, "plate")
    a = agg.set_index("condition").loc["A"]
    assert a[grid.AUC.key] == pytest.approx(3.0)  # the +10 plate offset is gone
    assert agg.set_index("condition").loc[grid.CONTROL, grid.AUC.key] == pytest.approx(0.0)


def test_plate_mode_refuses_a_plate_without_a_usable_control():
    per_well = pd.DataFrame({
        "Plate": [1, 1, 2],
        "Condition_ID": ["A", grid.CONTROL, "B"],
        "AUC_above_baseline": [5.0, 1.0, 15.0],
        "mu_max": [0.5, 0.1, 0.7],
        "fit_quality_ok": [True, True, True],
    })
    with pytest.raises(SystemExit, match=r"plate\(s\) \[2\] have no usable"):
        grid.aggregate_condition_metrics(per_well, "plate")
    with pytest.raises(SystemExit, match="lacks the 'Plate' column"):
        grid.aggregate_condition_metrics(per_well.drop(columns=["Plate"]), "plate")
    with pytest.raises(SystemExit, match="reference_mode"):
        grid.aggregate_condition_metrics(per_well, "sideways")


def test_both_modes_render_side_by_side_with_one_skill_table(tmp_path: Path):
    conditions = _linear_conditions(n=16)
    fits_tsv, conditions_csv = _write_plate_inputs(tmp_path, conditions)
    out = tmp_path / "out"
    png = grid.build(fits_tsv, conditions_csv, out, "MPOB_004", 590, grid_n=6, kernel="thin_plate_spline", smoothing=0.1, dpi=30, reference_mode="both")
    assert png == out / "response_surface_grid_590nm.png"
    for stem in ("response_surface_grid_590nm", "response_surface_grid_590nm_plate_referenced"):
        for ext in (".png", ".pdf", "_conditions.tsv", "_panels.tsv", "_smoothing.tsv"):
            assert (out / f"{stem}{ext}").stat().st_size > 0, stem + ext
    skill = pd.read_csv(out / "response_surface_grid_590nm_skill.tsv", sep="\t")
    assert sorted(zip(skill["metric"], skill["reference_mode"], skill["control"])) == sorted(
        [(m, mode, control) for m in (grid.AUC.key, grid.SLOPE.key) for mode in ("raw", "plate") for control in ("included", "excluded")]
    )
    assert {"nested_loocv_rmse", "selection_loocv_rmse", "r2_nested", "r2_selection", "r2_optimism"} <= set(skill.columns)
    # the plate offset (+5 on plate 2) is a nuisance the raw fit has to absorb and the
    # plate-referenced fit never sees: its held-out error on a planar signal is lower
    auc = skill[(skill["metric"] == grid.AUC.key) & (skill["control"] == "included")].set_index("reference_mode")
    assert auc.loc["plate", "nested_loocv_rmse"] < auc.loc["raw", "nested_loocv_rmse"]
    raw = pd.read_csv(out / "response_surface_grid_590nm_conditions.tsv", sep="\t").set_index("condition")
    plate = pd.read_csv(out / "response_surface_grid_590nm_plate_referenced_conditions.tsv", sep="\t").set_index("condition")
    assert plate.loc[grid.CONTROL, grid.AUC.key] == pytest.approx(0.0)
    assert raw.loc[grid.CONTROL, grid.AUC.key] != pytest.approx(0.0)
    for col in (f"{grid.AUC.key}_heldout_pred", f"{grid.AUC.key}_heldout_resid", f"{grid.SLOPE.key}_heldout_resid"):
        assert col in raw.columns and raw[col].notna().all()
    assert np.allclose(raw[f"{grid.AUC.key}_heldout_resid"], raw[grid.AUC.key] - raw[f"{grid.AUC.key}_heldout_pred"])


def test_both_modes_refuse_a_plate_less_table_before_rendering_anything(tmp_path: Path):
    conditions = _linear_conditions(n=12)
    fits_tsv, conditions_csv = _write_inputs(tmp_path, conditions)  # no Plate column
    out = tmp_path / "out"
    with pytest.raises(SystemExit, match="lacks the 'Plate' column"):
        grid.build(fits_tsv, conditions_csv, out, "MPOB_004", 590, grid_n=6, kernel="thin_plate_spline", smoothing=0.1, dpi=30, reference_mode="both")
    assert not out.exists() or not any(out.iterdir())


def test_main_refuses_to_write_into_the_archived_grid(tmp_path: Path, capsys):
    conditions = _linear_conditions(n=12)
    fits_tsv, conditions_csv = _write_inputs(tmp_path, conditions)
    rc = grid.main(["--fits", str(fits_tsv), "--conditions", str(conditions_csv), "--output-dir", str(grid.ARCHIVED_OUTPUT_DIR)])
    assert rc == 2 and "archived" in capsys.readouterr().err
    assert grid.DEFAULT_OUTPUT_DIR != grid.ARCHIVED_OUTPUT_DIR


# ── #772: is ctrl_media a definitional anchor or an ordinary design point? ─────


def test_the_skill_table_carries_both_control_arms(tmp_path: Path):
    conditions = _linear_conditions(n=16)
    fits_tsv, conditions_csv = _write_plate_inputs(tmp_path, conditions)
    out = tmp_path / "out"
    grid.build(fits_tsv, conditions_csv, out, "MPOB_004", 590, grid_n=6, kernel="thin_plate_spline", smoothing=0.1, dpi=30, reference_mode="both")
    skill = pd.read_csv(out / "response_surface_grid_590nm_skill.tsv", sep="\t")
    assert sorted(set(skill["control"])) == ["excluded", "included"]
    assert len(skill) == 8  # 2 metrics x 2 modes x 2 control arms
    for (metric, mode), g in skill.groupby(["metric", "reference_mode"]):
        inc = g[g["control"] == "included"].iloc[0]
        exc = g[g["control"] == "excluded"].iloc[0]
        assert exc["n"] == inc["n"] - 1, (metric, mode)  # exactly the control point


@pytest.mark.parametrize("mode", grid.REFERENCE_MODES)
def test_the_excluded_arm_does_not_change_what_is_rendered(tmp_path: Path, mode: str):
    """The grid is always the control-included fit; the excluded arm is reporting only."""
    conditions = _linear_conditions(n=16)
    fits_tsv, conditions_csv = _write_plate_inputs(tmp_path, conditions)
    out = tmp_path / "out"
    grid.build(fits_tsv, conditions_csv, out, "MPOB_004", 590, grid_n=6, kernel="thin_plate_spline", smoothing=0.1, dpi=30, reference_mode=mode)
    stem = out / f"response_surface_grid_590nm{grid.STEM_SUFFIX[mode]}"
    written = pd.read_csv(f"{stem}_conditions.tsv", sep="\t").set_index("condition")
    panels = pd.read_csv(f"{stem}_panels.tsv", sep="\t")
    fitted = grid.load_conditions(conditions_csv, fits_tsv, mode)
    reference = fitted.set_index("condition").loc["MPOB_004", FACTOR_COLS].to_numpy(float)
    assert grid.CONTROL in written.index
    for metric in (grid.AUC, grid.SLOPE):
        expected, _ = grid.fit_surface(fitted, metric, "thin_plate_spline", smoothing=0.1)
        assert np.allclose(written.loc[expected.observed["condition"], f"{metric.key}_heldout_pred"], expected.heldout_pred)
        for panel in panels[panels["metric"] == metric.key].itertuples():
            _, _, z = grid.panel_slice(expected, FACTOR_COLS.index(panel.x_factor), FACTOR_COLS.index(panel.y_factor), reference, 6)
            assert panel.argmax_value == pytest.approx(float(z.max()))


@pytest.mark.parametrize("n_conditions,smoothing", [(7, 0.1), (8, None)])
def test_control_diagnostics_do_not_block_a_supported_small_fit(tmp_path: Path, capsys, n_conditions: int, smoothing: float | None):
    """Dropping the control leaves too few points for LOO; retain the valid main fit."""
    fits_tsv, conditions_csv = _write_plate_inputs(tmp_path, _linear_conditions(n=n_conditions))
    out = tmp_path / "out"
    grid.build(fits_tsv, conditions_csv, out, "MPOB_004", 590, grid_n=6, kernel="thin_plate_spline", smoothing=smoothing, dpi=30, reference_mode="raw")
    skill = pd.read_csv(out / "response_surface_grid_590nm_skill.tsv", sep="\t")
    assert len(skill) == 2 and set(skill["control"]) == {"included"}
    assert set(skill["n"]) == {n_conditions + 1}
    assert "control-exclusion diagnostic unavailable" in capsys.readouterr().out


def _diagnostic_failure_inputs(tmp_path: Path, case: str) -> tuple[Path, Path]:
    """Real designs whose included fit is valid but an excluded fit or score is not."""
    conditions = _linear_conditions(n=28 if case == "quintic" else 16)
    if case == "rank":
        conditions["PQQ"] = 0.0
        conditions.loc[0, "PQQ"] = 4.0  # only this point and the control vary along PQQ
    fits, levels = _write_plate_inputs(tmp_path, conditions)
    if case == "constant":
        per_well = pd.read_csv(fits, sep="\t")
        per_well[grid.AUC.per_well_column] = (per_well["Condition_ID"] != grid.CONTROL).astype(float)
        per_well.to_csv(fits, sep="\t", index=False)
    return fits, levels


@pytest.mark.parametrize("case,error_type", [("quintic", "ValueError"), ("rank", "LinAlgError"), ("constant", "ZeroDivisionError")])
def test_unavailable_control_diagnostics_preserve_primary_outputs(tmp_path: Path, capsys, monkeypatch, case: str, error_type: str):
    """Diagnostic-only failures remain observable while every primary result is saved."""
    monkeypatch.delenv("MGA_STRICT_FAILURES", raising=False)
    fits, levels = _diagnostic_failure_inputs(tmp_path, case)
    kernel = "quintic" if case == "quintic" else "thin_plate_spline"
    out = tmp_path / "out"
    with capture_degraded_operations() as recorded:
        grid.build(fits, levels, out, "MPOB_004", 590, 6, kernel, 0.1, 30, "raw")
    # The diagnostic is under test. Outside a git checkout the generator commit is reported
    # as well (#1011); no other operation may be.
    assert {f.operation for f in recorded} <= {CONTROL_EXCLUSION, GENERATOR_COMMIT}
    failures = [f for f in recorded if f.operation == CONTROL_EXCLUSION]
    expected_failed = {grid.AUC.key} if case == "constant" else {grid.AUC.key, grid.SLOPE.key}
    assert len(failures) == len(expected_failed)
    assert {f.exception_type for f in failures} == {error_type}
    assert {f.context["metric"] for f in failures} == expected_failed
    assert all(f.context["reference_mode"] == "raw" and f.status == "failed" for f in failures)
    assert "control-exclusion diagnostic unavailable" in capsys.readouterr().out
    skill = pd.read_csv(out / "response_surface_grid_590nm_skill.tsv", sep="\t")
    primary = skill[skill["control"] == "included"].set_index("metric")
    assert set(primary.index) == {grid.AUC.key, grid.SLOPE.key}
    assert set(skill.loc[skill["control"] == "excluded", "metric"]) == {grid.AUC.key, grid.SLOPE.key} - expected_failed
    loaded = grid.load_conditions(levels, fits, "raw")
    written = pd.read_csv(out / "response_surface_grid_590nm_conditions.tsv", sep="\t").set_index("condition")
    for metric in (grid.AUC, grid.SLOPE):
        expected, _ = grid.fit_surface(loaded, metric, kernel, 0.1)
        assert primary.loc[metric.key, "n"] == len(expected.observed)
        assert primary.loc[metric.key, "r2_nested"] == pytest.approx(expected.r2_nested)
        assert np.allclose(written.loc[expected.observed["condition"], f"{metric.key}_heldout_pred"], expected.heldout_pred)
    for suffix in (".png", ".pdf", "_panels.tsv", "_smoothing.tsv"):
        assert (out / f"response_surface_grid_590nm{suffix}").stat().st_size > 0


def test_control_diagnostic_failure_preserves_the_cause_in_strict_mode(tmp_path: Path, monkeypatch):
    fits, levels = _diagnostic_failure_inputs(tmp_path, "rank")
    monkeypatch.setenv("MGA_STRICT_FAILURES", "1")
    with pytest.raises(DegradedOperationError) as caught:
        # A fixed run record, so a failed git lookup cannot raise before the diagnostic (#1011).
        grid.build(
            fits, levels, tmp_path / "out", "MPOB_004", 590, 6, "thin_plate_spline", 0.1, 30, "raw",
            run_metadata=FIXED_RUN_METADATA,
        )
    assert caught.value.operation == CONTROL_EXCLUSION
    assert isinstance(caught.value.__cause__, np.linalg.LinAlgError)
    assert "full column rank" in str(caught.value.__cause__)


def test_primary_fitting_failure_is_not_downgraded_to_a_diagnostic(tmp_path: Path):
    fits, levels = _write_plate_inputs(tmp_path, _linear_conditions(n=27))
    with capture_degraded_operations() as failures:
        with pytest.raises(ValueError, match="At least 28 data points"):
            grid.build(fits, levels, tmp_path / "out", "MPOB_004", 590, 6, "quintic", 0.1, 30, "raw")
    # Outside a git checkout the generator commit is reported too (#1011); nothing else may be.
    assert [f for f in failures if f.operation != GENERATOR_COMMIT] == []
    assert not (tmp_path / "out").exists()


def test_linear_kernel_keeps_a_feasible_eight_point_nested_diagnostic(tmp_path: Path):
    fits, levels = _write_plate_inputs(tmp_path, _linear_conditions(n=8))
    grid.build(fits, levels, tmp_path / "out", "MPOB_004", 590, 6, "linear", None, 30, "raw")
    skill = pd.read_csv(tmp_path / "out" / "response_surface_grid_590nm_skill.tsv", sep="\t")
    excluded = skill[skill["control"] == "excluded"]
    assert len(excluded) == 2 and set(excluded["n"]) == {8}


def test_on_the_real_table_the_control_point_is_not_a_definitional_anchor():
    """#772: retain the control in fitting and scoring; its AUC contribution is comparable
    in both reference modes. Revisit the decision if that evidence changes."""
    path = grid.DEFAULT_OUTPUT_DIR / "response_surface_grid_590nm_skill.tsv"
    if not path.exists():
        pytest.skip("local-only artifact absent on this checkout")
    skill = pd.read_csv(path, sep="\t").set_index(["metric", "reference_mode", "control"])
    delta = {
        (m, mode): skill.loc[(m, mode, "included"), "r2_nested"] - skill.loc[(m, mode, "excluded"), "r2_nested"]
        for m in (grid.AUC.key, grid.SLOPE.key)
        for mode in ("raw", "plate")
    }
    auc_gap = abs(delta[(grid.AUC.key, "raw")] - delta[(grid.AUC.key, "plate")])
    assert auc_gap < 0.005, f"the control point's contribution became mode-specific ({delta})"
    assert delta[(grid.AUC.key, "raw")] == pytest.approx(0.0247, abs=5e-4)
    assert delta[(grid.AUC.key, "plate")] == pytest.approx(0.0248, abs=5e-4)
    # The slope deltas are small and of opposite sign: noise, not an anchor effect.
    assert abs(delta[(grid.SLOPE.key, "raw")]) < 0.01 and abs(delta[(grid.SLOPE.key, "plate")]) < 0.01


# ── panel maxima in detail: range, per-axis edge, reference prediction, spans ──

#: The panels table's columns as first written. Later columns are appended after these,
#: never interleaved, so a reader of an older table finds every column where it was.
ORIGINAL_PANEL_COLUMNS = [
    "metric", "x_factor", "y_factor", "argmax_x", "argmax_y", "argmax_value",
    "argmax_on_boundary", "reference_x", "reference_y",
]
DETAIL_PANEL_COLUMNS = [
    "x_lo", "x_hi", "y_lo", "y_hi", "grid_n", "x_edge", "y_edge", "reference_value",
    "x_span_at_argmax", "y_span_at_argmax", "nested_loocv_rmse", "x_end_gap", "y_end_gap",
]
FINE_PANEL_COLUMNS = [
    "fine_argmax_x", "fine_argmax_y", "fine_x_edge", "fine_y_edge", "fine_argmax_value", "fine_grid_n",
    "fine_x_end_gap", "fine_y_end_gap",
]
SHA_HEX = r"[0-9a-f]{40}([0-9a-f]{24})?"  # SHA-1 or SHA-256 object names


def _gap_to_nearer_end(line: np.ndarray, index: int) -> float:
    """The end-gap rule restated for the tests: the line's maximum minus its value at the end
    nearer ``index``; exactly midway, minus the higher of the two end values (#1005)."""
    to_low, to_high = index, len(line) - 1 - index
    ends = [line[0]] if to_low < to_high else [line[-1]] if to_high < to_low else [line[0], line[-1]]
    return float(line.max() - max(ends))


def _fitted_box_and_reference(conditions_csv: Path, fits_tsv: Path) -> tuple[pd.DataFrame, np.ndarray, np.ndarray, np.ndarray]:
    """The conditions as the generator loads them, its axis box, and the MPOB_004 vector."""
    fitted = grid.load_conditions(conditions_csv, fits_tsv)
    x = fitted[FACTOR_COLS].to_numpy(float)
    reference = fitted.set_index("condition").loc["MPOB_004", FACTOR_COLS].to_numpy(float)
    return fitted, x.min(axis=0), x.max(axis=0), reference


def _assert_edges_match_coordinates(panels: pd.DataFrame, prefix: str = "") -> None:
    """``min``/``max`` sit exactly on the plotted range ends; ``interior`` strictly inside."""
    for axis in ("x", "y"):
        edge = panels[f"{prefix}{axis}_edge"]
        at = panels[f"{prefix}argmax_{axis}" if prefix else f"argmax_{axis}"]
        lo, hi = panels[f"{axis}_lo"], panels[f"{axis}_hi"]
        assert set(edge) <= {"min", "max", "interior"}
        assert (at[edge == "min"] == lo[edge == "min"]).all()
        assert (at[edge == "max"] == hi[edge == "max"]).all()
        inside = edge == "interior"
        assert ((at[inside] > lo[inside]) & (at[inside] < hi[inside])).all()


@pytest.mark.parametrize("index,n,expected", [(0, 6, "min"), (5, 6, "max"), (3, 6, "interior"), (0, 2, "min"), (1, 2, "max")])
def test_edge_label_names_the_end_of_the_axis(index: int, n: int, expected: str):
    assert grid.edge_label(index, n) == expected


def test_slice_maximum_detail_reports_each_axis_edge_and_the_span_through_the_argmax():
    gx = np.array([0.0, 1.0, 2.0])
    gy = np.array([10.0, 20.0, 30.0])
    z = np.array([[1.0, 2.0, 0.0], [4.0, 9.0, 5.0], [6.0, 7.0, 3.0]])  # row index = y, column index = x
    cases = []
    detail = grid.slice_maximum_detail(gx, gy, z, reference_value=4.5, nested_rmse=0.25)
    assert list(detail) == DETAIL_PANEL_COLUMNS
    assert (detail["x_lo"], detail["x_hi"], detail["y_lo"], detail["y_hi"], detail["grid_n"]) == (0.0, 2.0, 10.0, 30.0, 3)
    assert (detail["reference_value"], detail["nested_loocv_rmse"]) == (4.5, 0.25)
    # the 9 at (iy=1, ix=1): inside on both axes; its row is [4, 9, 5] and its column [2, 9, 7]
    assert (detail["x_edge"], detail["y_edge"]) == ("interior", "interior")
    assert (detail["x_span_at_argmax"], detail["y_span_at_argmax"]) == (5.0, 7.0)
    # midway on a 3-point axis both ends are nearest, so the higher end gives the gap: 9 - 5, 9 - 7
    assert (detail["x_end_gap"], detail["y_end_gap"]) == (4.0, 2.0)
    cases.append((z.copy(), detail))
    z[0, 2] = 20.0  # lowest y, highest x: row [1, 2, 20], column [20, 5, 3]
    detail = grid.slice_maximum_detail(gx, gy, z, 4.5, 0.25)
    assert (detail["x_edge"], detail["y_edge"]) == ("max", "min")
    assert (detail["x_span_at_argmax"], detail["y_span_at_argmax"]) == (19.0, 17.0)
    assert (detail["x_end_gap"], detail["y_end_gap"]) == (0.0, 0.0)  # an argmax on an end has no gap
    cases.append((z.copy(), detail))
    z[2, 1] = 30.0  # highest y, inside along x: row [6, 30, 3], column [2, 9, 30]
    detail = grid.slice_maximum_detail(gx, gy, z, 4.5, 0.25)
    assert (detail["x_edge"], detail["y_edge"]) == ("interior", "max")
    assert (detail["x_span_at_argmax"], detail["y_span_at_argmax"]) == (27.0, 28.0)
    assert (detail["x_end_gap"], detail["y_end_gap"]) == (24.0, 0.0)
    cases.append((z.copy(), detail))
    for zz, d in cases:  # the per-axis edges refine, and never contradict, argmax_on_boundary
        assert grid.slice_argmax(zz)[2] == (d["x_edge"] != "interior" or d["y_edge"] != "interior")


@pytest.mark.parametrize(
    "line,index,gap",
    [
        ([1.0, 5.0, 4.0, 3.0, 2.0], 1, 4.0),  # nearer the low end: 5 - 1, not 5 - 2 at the far end
        ([2.0, 3.0, 4.0, 5.0, 1.0], 3, 4.0),  # nearer the high end: 5 - 1
        ([1.0, 9.0, 4.0], 1, 5.0),  # exactly midway: the higher end, so the smaller gap
        ([7.0, 6.0, 1.0], 0, 0.0),  # an argmax on an end has no gap
        ([1.0, 6.0, 7.0], 2, 0.0),
    ],
)
def test_end_gap_is_the_rise_of_the_line_maximum_above_the_nearer_end(line: list[float], index: int, gap: float):
    """#1005: how far an interior grid maximum stands above the end it would otherwise sit on."""
    assert grid.end_gap(np.array(line), index) == gap


def test_end_gaps_follow_the_argmax_row_and_column_to_their_nearer_ends():
    """x is measured along the argmax's row and y along its column, each to the end nearer the
    argmax, on a slice that is not square. The values are exact binary fractions."""
    gx, gy = np.arange(5.0), np.arange(4.0) * 10.0
    z = np.array([
        [0.0, 1.0, 0.5, 0.25, 0.125],
        [0.5, 2.0, 0.25, 0.25, 0.75],  # the maximum, at (iy=1, ix=1)
        [0.25, 0.5, 0.25, 0.125, 0.0],
        [0.125, 1.25, 0.25, 0.0, 0.0],
    ])
    for zz in (z, z[::-1, ::-1]):  # mirrored, the nearer end of each line is the high one
        detail = grid.slice_maximum_detail(gx, gy, zz, reference_value=0.0, nested_rmse=1.0)
        assert (detail["x_edge"], detail["y_edge"]) == ("interior", "interior")
        # row [0.5, 2, 0.25, 0.25, 0.75]: 2 - 0.5 at the nearer end (the far end would give 1.25);
        # column [1, 2, 0.5, 1.25]: 2 - 1 at the nearer end (the far end would give 0.75)
        assert (detail["x_end_gap"], detail["y_end_gap"]) == (1.5, 1.0)
        assert (detail["x_span_at_argmax"], detail["y_span_at_argmax"]) == (1.75, 1.5)


def test_panels_table_appends_range_edges_reference_prediction_spans_and_held_out_rmse(tmp_path: Path):
    conditions = _linear_conditions(n=25)
    fits_tsv, conditions_csv = _write_inputs(tmp_path, conditions, bad_fit="MPOB_007")
    out = tmp_path / "out"
    grid.build(fits_tsv, conditions_csv, out, "MPOB_004", 590, grid_n=8, kernel="thin_plate_spline", smoothing=0.1, dpi=30, reference_mode="raw")
    panels = pd.read_csv(out / "response_surface_grid_590nm_panels.tsv", sep="\t")
    assert list(panels.columns) == ORIGINAL_PANEL_COLUMNS + DETAIL_PANEL_COLUMNS
    assert panels["grid_n"].eq(8).all()

    fitted, lo, hi, reference = _fitted_box_and_reference(conditions_csv, fits_tsv)
    for axis in ("x", "y"):  # the plotted range is the design box, in display units
        factor = panels[f"{axis}_factor"].map(FACTOR_COLS.index)
        assert np.allclose(panels[f"{axis}_lo"], lo[factor]) and np.allclose(panels[f"{axis}_hi"], hi[factor])
    _assert_edges_match_coordinates(panels)
    on_edge = panels["x_edge"].ne("interior") | panels["y_edge"].ne("interior")
    assert on_edge.equals(panels["argmax_on_boundary"].astype(bool))
    assert (panels[["x_span_at_argmax", "y_span_at_argmax"]] >= 0).all().all()
    for axis in ("x", "y"):  # an argmax on an end has no end gap, and no gap is negative
        assert (panels.loc[panels[f"{axis}_edge"] != "interior", f"{axis}_end_gap"] == 0).all()
        assert (panels[f"{axis}_end_gap"] >= 0).all()

    # The AUC surface is the plane x @ WEIGHTS (+0.005, the mean replicate offset), so its
    # prediction at the reference is known, and the change along any axis line is |w| x range.
    auc = panels[panels["metric"] == grid.AUC.key]
    assert np.allclose(auc["reference_value"], reference @ WEIGHTS + 0.005, rtol=1e-6)
    weight = dict(zip(FACTOR_COLS, np.abs(WEIGHTS)))
    for axis in ("x", "y"):
        expected = auc[f"{axis}_factor"].map(weight) * (auc[f"{axis}_hi"] - auc[f"{axis}_lo"])
        assert np.allclose(auc[f"{axis}_span_at_argmax"], expected, rtol=1e-6)

    skill = pd.read_csv(out / "response_surface_grid_590nm_skill.tsv", sep="\t").set_index("metric")
    for metric in (grid.AUC, grid.SLOPE):
        rows = panels[panels["metric"] == metric.key]
        surface, _ = grid.fit_surface(fitted, metric, "thin_plate_spline", 0.1, lo, hi)
        at_reference = float(surface.model(grid.unit_scale(reference[None, :], surface.lo, surface.hi))[0])
        assert rows["reference_value"].to_numpy() == pytest.approx(np.full(len(rows), at_reference))
        # _skill.tsv rounds the same value to 10 significant digits (#1009)
        assert np.allclose(rows["nested_loocv_rmse"], skill.loc[metric.key, "nested_loocv_rmse"], rtol=1e-9)
        for panel in rows.itertuples():  # spans and end gaps are taken along the grid lines through the star
            _, _, z = grid.panel_slice(surface, FACTOR_COLS.index(panel.x_factor), FACTOR_COLS.index(panel.y_factor), reference, 8)
            iy, ix, _ = grid.slice_argmax(z)
            assert panel.x_span_at_argmax == pytest.approx(float(z[iy, :].max() - z[iy, :].min()))
            assert panel.y_span_at_argmax == pytest.approx(float(z[:, ix].max() - z[:, ix].min()))
            assert panel.x_end_gap == pytest.approx(_gap_to_nearer_end(z[iy, :], ix))
            assert panel.y_end_gap == pytest.approx(_gap_to_nearer_end(z[:, ix], iy))


def test_check_grid_factor_appends_finer_grid_maxima_and_changes_nothing_else(tmp_path: Path):
    conditions = _linear_conditions(n=16)
    fits_tsv, conditions_csv = _write_inputs(tmp_path, conditions, bad_fit="MPOB_007")
    settings = dict(kernel="thin_plate_spline", smoothing=0.1, dpi=30, reference_mode="raw")
    off_png = grid.build(fits_tsv, conditions_csv, tmp_path / "off", "MPOB_004", 590, grid_n=6, **settings)
    on_png = grid.build(fits_tsv, conditions_csv, tmp_path / "on", "MPOB_004", 590, grid_n=6, check_grid_factor=4, **settings)
    off_path = off_png.with_name("response_surface_grid_590nm_panels.tsv")
    on_path = on_png.with_name("response_surface_grid_590nm_panels.tsv")
    off, on = pd.read_csv(off_path, sep="\t"), pd.read_csv(on_path, sep="\t")
    assert list(off.columns) == ORIGINAL_PANEL_COLUMNS + DETAIL_PANEL_COLUMNS  # off by default
    assert list(on.columns) == ORIGINAL_PANEL_COLUMNS + DETAIL_PANEL_COLUMNS + FINE_PANEL_COLUMNS
    # The flag only appends: every default column is the same text, and the figure the same bytes.
    width = len(off.columns)
    on_lines = [line.split("\t")[:width] for line in on_path.read_text().splitlines()]
    assert on_lines == [line.split("\t") for line in off_path.read_text().splitlines()]
    assert on_png.read_bytes() == off_png.read_bytes()

    # contains every drawn grid point, up to floating-point rounding of the coordinates
    assert on["fine_grid_n"].eq(4 * (6 - 1) + 1).all()
    _assert_edges_match_coordinates(on)
    _assert_edges_match_coordinates(on, prefix="fine_")
    for prefix in ("", "fine_"):  # the slope surface has a maximum inside one axis on both grids
        assert (on[[f"{prefix}x_edge", f"{prefix}y_edge"]] == "interior").any().any(), "fixture lost its interior maximum; rebuild it"
        for axis in ("x", "y"):  # an interior maximum stands above its nearer end; one on an end has no gap
            inside = on[f"{prefix}{axis}_edge"] == "interior"
            assert (on.loc[inside, f"{prefix}{axis}_end_gap"] > 0).all()
            assert (on.loc[~inside, f"{prefix}{axis}_end_gap"] == 0).all()
    assert (on["fine_argmax_value"] >= on["argmax_value"] - 1e-9).all()  # a superset never peaks lower
    auc = on[on["metric"] == grid.AUC.key]  # a plane peaks in the same corner on any grid
    assert auc["fine_x_edge"].equals(auc["x_edge"]) and auc["fine_y_edge"].equals(auc["y_edge"])
    assert np.allclose(auc["fine_argmax_value"], auc["argmax_value"])
    fitted, lo, hi, reference = _fitted_box_and_reference(conditions_csv, fits_tsv)
    for metric in (grid.AUC, grid.SLOPE):
        surface, _ = grid.fit_surface(fitted, metric, "thin_plate_spline", 0.1, lo, hi)
        for panel in on[on["metric"] == metric.key].itertuples():
            gx, gy, z = grid.panel_slice(surface, FACTOR_COLS.index(panel.x_factor), FACTOR_COLS.index(panel.y_factor), reference, 21)
            iy, ix, _ = grid.slice_argmax(z)
            assert (panel.fine_argmax_x, panel.fine_argmax_y) == (pytest.approx(gx[ix]), pytest.approx(gy[iy]))
            assert panel.fine_argmax_value == pytest.approx(float(z[iy, ix]))
            assert panel.fine_x_end_gap == pytest.approx(_gap_to_nearer_end(z[iy, :], ix))
            assert panel.fine_y_end_gap == pytest.approx(_gap_to_nearer_end(z[:, ix], iy))


def test_cli_check_grid_factor_reaches_the_panels_table(tmp_path: Path):
    fits_tsv, conditions_csv = _write_inputs(tmp_path, _linear_conditions(n=12))
    out = tmp_path / "out"
    rc = grid.main([
        "--fits", str(fits_tsv), "--conditions", str(conditions_csv), "--output-dir", str(out),
        "--reference", "MPOB_004", "--reference-mode", "raw", "--grid-n", "5", "--smoothing", "0.1",
        "--dpi", "30", "--check-grid-factor", "3",
    ])
    assert rc == 0
    panels = pd.read_csv(out / "response_surface_grid_590nm_panels.tsv", sep="\t")
    assert list(panels.columns)[-len(FINE_PANEL_COLUMNS):] == FINE_PANEL_COLUMNS
    assert panels["fine_grid_n"].eq(3 * (5 - 1) + 1).all()


@pytest.mark.parametrize("factor", [1, 0, -3])
def test_check_grid_factor_below_two_is_refused_before_any_fit(tmp_path: Path, factor: int):
    fits_tsv, conditions_csv = _write_inputs(tmp_path, _linear_conditions(n=12))
    with pytest.raises(SystemExit, match="check-grid-factor"):
        grid.build(fits_tsv, conditions_csv, tmp_path / "out", "MPOB_004", 590, 5, "thin_plate_spline", 0.1, 30, "raw", check_grid_factor=factor)
    assert not (tmp_path / "out").exists()


def test_render_json_records_input_hashes_and_the_generator_identity(tmp_path: Path):
    import hashlib
    import json
    import re

    fits_tsv, conditions_csv = _write_inputs(tmp_path, _linear_conditions(n=12))
    png = grid.build(fits_tsv, conditions_csv, tmp_path / "out", "MPOB_004", 590, grid_n=5, kernel="thin_plate_spline", smoothing=0.1, dpi=30, reference_mode="raw")
    metadata = json.loads(png.with_name(png.stem + "_render.json").read_text())
    assert list(metadata)[:5] == ["diagnostics", "title_visible", "dpi", "reference", "wavelength_nm"]
    for key, path in (("fits", fits_tsv), ("conditions", conditions_csv)):
        # tmp_path lies outside the repository, so the recorded path is absolute
        assert metadata["inputs"][key] == {"path": str(path.resolve()), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    script = Path(grid.__file__).resolve()
    assert script == grid.SCRIPT
    generator = metadata["generator"]
    assert list(generator) == ["path", "sha256", "git_commit", "generator_matches_commit"]
    assert generator["path"] == script.relative_to(grid.REPO).as_posix()
    assert generator["sha256"] == hashlib.sha256(script.read_bytes()).hexdigest()
    # A commit is recorded only together with a confirmed match (#1012).
    assert generator["generator_matches_commit"] in (True, False, None)
    assert (generator["git_commit"] is not None) == (generator["generator_matches_commit"] is True)
    assert generator["git_commit"] is None or re.fullmatch(SHA_HEX, generator["git_commit"])


def test_build_records_a_given_run_metadata_without_consulting_git(tmp_path: Path, monkeypatch):
    """#1011: a caller's run record is written as given, and no provenance lookup runs."""
    import json

    def no_lookup(*_args: object) -> dict:
        raise AssertionError("run_provenance must not run when build() is given run_metadata")

    monkeypatch.setattr(grid, "run_provenance", no_lookup)
    fits_tsv, conditions_csv = _write_inputs(tmp_path, _linear_conditions(n=12))
    png = grid.build(
        fits_tsv, conditions_csv, tmp_path / "out", "MPOB_004", 590, grid_n=5, kernel="thin_plate_spline",
        smoothing=0.1, dpi=30, reference_mode="raw", run_metadata=FIXED_RUN_METADATA,
    )
    metadata = json.loads(png.with_name(png.stem + "_render.json").read_text())
    assert {key: metadata[key] for key in FIXED_RUN_METADATA} == FIXED_RUN_METADATA


# ── generator identity: a commit is recorded only when it holds the code that ran (#1012) ──


def test_generator_identity_agrees_with_git_wherever_the_suite_runs(monkeypatch):
    """In a checkout whose HEAD tracks the generator, the commit is recorded exactly when
    HEAD's copy is the running file. Anywhere else, such as an archive or a copy without
    ``.git``, it is null and reported, never borrowed (#1011, #1012)."""
    monkeypatch.delenv("MGA_STRICT_FAILURES", raising=False)
    relative = grid.SCRIPT.relative_to(grid.REPO).as_posix()
    env = {**os.environ, "GIT_CEILING_DIRECTORIES": str(grid.REPO.parent)}

    def read(*args: str) -> str | None:
        try:
            command = ["git", "-C", str(grid.REPO), *args]
            return subprocess.run(command, capture_output=True, text=True, check=True, env=env).stdout.strip()
        except (OSError, subprocess.CalledProcessError):
            return None  # this checkout cannot answer; the generator must say so itself

    head, committed = read("rev-parse", "HEAD"), read("rev-parse", f"HEAD:{relative}")
    running = read("hash-object", "--", relative)
    with capture_degraded_operations() as failures:
        commit, matches = grid.generator_commit()
    if head is None or committed is None or running is None:
        assert (commit, matches) == (None, None)
        assert [f.operation for f in failures] == [GENERATOR_COMMIT]
    else:
        assert matches is (committed == running)
        assert commit == (head if matches else None)
        assert failures == []


def _git(cwd: Path, *args: str) -> str:
    """Run git in ``cwd`` with the test's environment; any git error fails the test."""
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture
def isolated_git(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Git that can reach only the repositories a test creates under ``tmp_path``.

    Inherited ``GIT_*`` variables are dropped (a git hook exports ``GIT_DIR``, which would aim
    every command here at the real repository), user and system configuration are ignored,
    discovery stops at ``tmp_path``, and git's messages are untranslated.
    """
    if shutil.which("git") is None:
        pytest.skip("git is not installed")
    for name in [name for name in os.environ if name.startswith("GIT_")]:
        monkeypatch.delenv(name)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    monkeypatch.setenv("LC_ALL", "C")
    for role in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{role}_NAME", "generator test")
        monkeypatch.setenv(f"GIT_{role}_EMAIL", "generator-test")
    monkeypatch.delenv("MGA_STRICT_FAILURES", raising=False)
    return tmp_path


def _new_repository(root: Path, *tracked: str) -> Path:
    """A new repository at ``root`` whose one commit holds ``tracked`` small text files."""
    root.mkdir(parents=True)
    _git(root, "init", "-q")
    for name in tracked:
        (root / name).write_text(f"{name}\n")
        _git(root, "add", "--", name)
    if tracked:
        _git(root, "commit", "-q", "-m", "initial")
    return root


def _copy_generator_into(root: Path) -> Path:
    """A copy of the generator at its usual path under ``root``."""
    script = root / grid.SCRIPT.relative_to(grid.REPO)
    script.parent.mkdir(parents=True)
    shutil.copyfile(grid.SCRIPT, script)
    return script


def test_generator_commit_is_recorded_only_while_the_running_script_is_the_committed_one(isolated_git: Path, capsys):
    """#1012 (b): an uncommitted edit to the generator must not be recorded under HEAD."""
    repo = _new_repository(isolated_git / "checkout", "README.md")
    script = _copy_generator_into(repo)
    _git(repo, "add", "--", "scripts")
    _git(repo, "commit", "-q", "-m", "add the generator")
    with capture_degraded_operations() as failures:
        assert grid.generator_commit(repo, script) == (_git(repo, "rev-parse", "HEAD"), True)
        (repo / "README.md").write_text("an uncommitted change elsewhere\n")  # only the generator's bytes count
        assert grid.generator_commit(repo, script) == (_git(repo, "rev-parse", "HEAD"), True)
        script.write_text(script.read_text() + "# an uncommitted edit\n")
        assert grid.generator_commit(repo, script) == (None, False)
        assert "differs from its copy in HEAD" in capsys.readouterr().err
        _git(repo, "commit", "-q", "-am", "commit the edits")
        assert grid.generator_commit(repo, script) == (_git(repo, "rev-parse", "HEAD"), True)
    assert failures == []  # an edited generator is a recorded state, not a failed lookup


def test_an_enclosing_repository_does_not_lend_its_commit(isolated_git: Path, monkeypatch, capsys):
    """#1012 (a): a copy of the generator inside an unrelated repository is not a versioned run."""
    outer = _new_repository(isolated_git / "outer", "README.md")
    copy = outer / "copy"
    script = _copy_generator_into(copy)
    # The reviewed case: git's own discovery walks up from the copy to the outer repository.
    assert _git(copy, "rev-parse", "HEAD") == _git(outer, "rev-parse", "HEAD")
    with capture_degraded_operations() as failures:
        assert grid.generator_commit(copy, script) == (None, None)
    [failure] = failures
    assert (failure.operation, failure.exception_type) == (GENERATOR_COMMIT, "CalledProcessError")
    # git's own reason is kept in the record and printed, not only its exit status (#1014)
    assert "not a git repository" in failure.context["stderr"]
    assert "not a git repository" in capsys.readouterr().err
    monkeypatch.setenv("MGA_STRICT_FAILURES", "1")
    with pytest.raises(DegradedOperationError) as caught:
        grid.generator_commit(copy, script)
    assert isinstance(caught.value.__cause__, subprocess.CalledProcessError)


@pytest.mark.parametrize("tracked", [(), ("README.md",)], ids=["no commit yet", "generator not committed"])
def test_a_generator_that_head_does_not_hold_has_no_commit(isolated_git: Path, tracked: tuple[str, ...]):
    """#1012: an untracked generator records null and reports why, in git's words (#1014)."""
    repo = _new_repository(isolated_git / "checkout", *tracked)
    script = _copy_generator_into(repo)
    with capture_degraded_operations() as failures:
        assert grid.generator_commit(repo, script) == (None, None)
    [failure] = failures
    assert (failure.operation, failure.exception_type) == (GENERATOR_COMMIT, "CalledProcessError")
    assert "HEAD" in failure.context["stderr"]  # git names the revision it could not resolve


def test_without_git_the_commit_is_null_and_reported(isolated_git: Path, monkeypatch):
    repo = _new_repository(isolated_git / "checkout", "README.md")
    script = _copy_generator_into(repo)
    monkeypatch.setenv("PATH", str(isolated_git / "no-executables-here"))
    with capture_degraded_operations() as failures:
        assert grid.generator_commit(repo, script) == (None, None)
    [failure] = failures
    assert (failure.operation, failure.exception_type) == (GENERATOR_COMMIT, "FileNotFoundError")


# ── design rules: excluded concentrations are masked and the stars kept inside the rules ──
# Review of 2026-12-04: a slice holds four factors at the reference, so part of a panel can
# break the Round-2 design rules (create_mp_medium_filter). Opt-in; the default is unchanged.

FEASIBLE_PANEL_COLUMNS = [
    "design_rules", "excluded_share", "feasible_argmax_x", "feasible_argmax_y", "feasible_argmax_value",
    "feasible_on_boundary", "feasible_on_rule_limit", "share_above_scale", "share_below_scale",
]
FINE_FEASIBLE_PANEL_COLUMNS = [
    "fine_feasible_argmax_x", "fine_feasible_argmax_y", "fine_feasible_argmax_value", "fine_feasible_on_rule_limit",
]
DISPLAY_SCALE = np.array([f.display_scale for f in grid.FACTORS])


def _display_point(phosphate: float, nh4: float, succinate: float, methanol: float) -> np.ndarray:
    """One six-factor point in display units; CoCl2 and PQQ (µM) do not enter the rules."""
    return np.array([[phosphate, nh4, 0.92, succinate, methanol, 0.12]])


def test_rule_mask_agrees_with_the_mp_medium_filter_in_display_units():
    from microgrowagents.utils.design_constraints import create_mp_medium_filter

    rng = np.random.default_rng(20261204)
    points = rng.uniform([0.5, 1.0, 0.9, 0.9, 10.0, 0.07], [50.0, 100.0, 100.0, 150.0, 500.0, 5.0], size=(500, 6))
    allowed = grid.design_rule_mask(points, "mp_medium")
    kept, _ = create_mp_medium_filter().filter_candidates(points / DISPLAY_SCALE)  # the filter reads table units
    assert 0 < allowed.sum() < len(points)
    np.testing.assert_allclose(points[allowed] / DISPLAY_SCALE, kept, rtol=0, atol=0)
    assert grid.design_rule_mask(points, "none").all()


@pytest.mark.parametrize(
    "phosphate,nh4,succinate,methanol,allowed",
    [
        (6.06, 9.81, 0.90, 16.18, False),  # the reviewed star: carbon to nitrogen (16.18 + 0.90) / 9.81 = 1.74
        (1.0, 10.0, 5.0, 15.0, False),  # exactly 2 is excluded: the rule is strict
        (1.0, 10.0, 5.0, 15.2, True),  # 2.02
        (1.0, 1.0, 50.0, 49.0, True),  # 99
        (1.0, 1.0, 50.0, 50.01, False),  # 100.01 (the filter's 1e-10 guard keeps exactly 100 just inside)
        (123.33, 10.0, 100.0, 100.0, True),  # osmolarity 799.99
        (124.0, 10.0, 100.0, 100.0, False),  # osmolarity 802
    ],
)
def test_rule_mask_at_the_limits(phosphate: float, nh4: float, succinate: float, methanol: float, allowed: bool):
    assert bool(grid.design_rule_mask(_display_point(phosphate, nh4, succinate, methanol), "mp_medium")[0]) is allowed


def test_unknown_design_rules_are_refused():
    with pytest.raises(SystemExit, match="design rules"):
        grid.design_rule_mask(_display_point(1.0, 10.0, 5.0, 50.0), "round9")


def test_feasible_maximum_skips_excluded_cells_and_flags_the_rule_limit():
    z = np.array([[1.0, 2.0, 3.0], [4.0, 9.0, 5.0], [6.0, 7.0, 8.0]])
    gx, gy = np.array([0.0, 1.0, 2.0]), np.array([0.0, 10.0, 20.0])
    allowed = np.ones_like(z, dtype=bool)
    free = grid.feasible_maximum(gx, gy, z, allowed, vmin=1.0, vmax=8.5)
    assert (free["feasible_argmax_x"], free["feasible_argmax_y"], free["feasible_argmax_value"]) == (1.0, 10.0, 9.0)
    assert free["excluded_share"] == 0.0 and not free["feasible_on_boundary"] and not free["feasible_on_rule_limit"]
    assert free["share_above_scale"] == pytest.approx(1 / 9) and free["share_below_scale"] == 0.0
    allowed[1, 1] = False  # the unrestricted maximum is excluded
    held = grid.feasible_maximum(gx, gy, z, allowed, vmin=1.0, vmax=8.5)
    assert (held["feasible_argmax_x"], held["feasible_argmax_y"], held["feasible_argmax_value"]) == (2.0, 20.0, 8.0)
    assert held["feasible_on_boundary"] and held["feasible_on_rule_limit"]  # next to the excluded cell, diagonally
    assert held["excluded_share"] == pytest.approx(1 / 9) and held["share_above_scale"] == 0.0  # 9 is excluded
    with pytest.raises(SystemExit, match="no concentration"):
        grid.feasible_maximum(gx, gy, z, np.zeros_like(allowed), vmin=1.0, vmax=8.5)


def _rule_conditions(n: int = 30, seed: int = 4) -> pd.DataFrame:
    """Conditions in the Round-2 ranges (display units) that all satisfy the rules, as the design did,
    with a metric that rises toward low (NH₄)₂SO₄ and low methanol, where the C:N rule cuts in."""
    rng = np.random.default_rng(seed)
    x = rng.uniform([0.5, 1.0, 0.9, 0.9, 16.0, 0.07], [50.0, 100.0, 100.0, 150.0, 500.0, 5.0], size=(20 * n, 6))
    x = x[grid.design_rule_mask(x, "mp_medium")][:n]
    assert len(x) == n
    df = pd.DataFrame(x, columns=FACTOR_COLS)
    df.insert(0, "condition", [f"MPOB_{i:03d}" for i in range(1, n + 1)])
    df[grid.AUC.key] = 10.0 - 0.05 * x[:, 1] - 0.01 * x[:, 4] + 0.01 * x[:, 0]
    df[grid.SLOPE.key] = df[grid.AUC.key]
    return df


def test_a_reference_that_breaks_the_design_rules_is_refused(tmp_path: Path):
    conditions = _rule_conditions()
    conditions.loc[conditions["condition"] == "MPOB_004", ["NH4SO4", "Succinate", "Methanol"]] = [50.0, 10.0, 20.0]  # C:N 0.6
    fits_tsv, conditions_csv = _write_inputs(tmp_path, conditions)
    with pytest.raises(SystemExit, match="MPOB_004 itself breaks the mp_medium design rules"):
        grid.build(fits_tsv, conditions_csv, tmp_path / "out", "MPOB_004", 590, 6, "thin_plate_spline", 0.1, 30, "raw",
                   run_metadata=FIXED_RUN_METADATA, design_rules="mp_medium")


def test_design_rules_append_columns_and_leave_every_fitted_value_alone(tmp_path: Path):
    import json

    conditions = _rule_conditions()
    fits_tsv, conditions_csv = _write_inputs(tmp_path, conditions)
    common = dict(grid_n=8, kernel="thin_plate_spline", smoothing=0.1, dpi=40, reference_mode="raw", run_metadata=FIXED_RUN_METADATA)
    grid.build(fits_tsv, conditions_csv, tmp_path / "off", "MPOB_004", 590, **common)
    grid.build(fits_tsv, conditions_csv, tmp_path / "on", "MPOB_004", 590, design_rules="mp_medium", **common)
    stem = "response_surface_grid_590nm"
    for suffix in ("_conditions.tsv", "_smoothing.tsv"):
        assert (tmp_path / "on" / f"{stem}{suffix}").read_bytes() == (tmp_path / "off" / f"{stem}{suffix}").read_bytes()
    assert (tmp_path / "on" / f"{stem}_skill.tsv").read_bytes() == (tmp_path / "off" / f"{stem}_skill.tsv").read_bytes()
    off = pd.read_csv(tmp_path / "off" / f"{stem}_panels.tsv", sep="\t")
    on = pd.read_csv(tmp_path / "on" / f"{stem}_panels.tsv", sep="\t")
    assert list(on.columns) == ORIGINAL_PANEL_COLUMNS + DETAIL_PANEL_COLUMNS + FEASIBLE_PANEL_COLUMNS
    pd.testing.assert_frame_equal(on[ORIGINAL_PANEL_COLUMNS + DETAIL_PANEL_COLUMNS], off)
    assert on["design_rules"].eq("mp_medium").all()
    assert on["excluded_share"].between(0, 1).all() and on["excluded_share"].gt(0).any()
    assert (on["feasible_argmax_value"] <= on["argmax_value"] + 1e-12).all()
    untouched = on["excluded_share"].eq(0)
    assert (on.loc[untouched, "feasible_argmax_value"] == on.loc[untouched, "argmax_value"]).all()
    assert (on["feasible_argmax_value"] < on["argmax_value"]).any()  # the fixture's rule does move a star
    reference = grid.load_conditions(conditions_csv, fits_tsv).set_index("condition").loc["MPOB_004", FACTOR_COLS]
    for row in on.itertuples():
        point = reference.to_numpy(float).copy()
        point[FACTOR_COLS.index(row.x_factor)] = row.feasible_argmax_x
        point[FACTOR_COLS.index(row.y_factor)] = row.feasible_argmax_y
        assert grid.design_rule_mask(point[None, :], "mp_medium")[0], row
    metadata = json.loads((tmp_path / "on" / f"{stem}_render.json").read_text())
    assert metadata["design_rules"] == "mp_medium" and "design rules" in metadata["diagnostics"]
    assert json.loads((tmp_path / "off" / f"{stem}_render.json").read_text())["design_rules"] == "none"


def test_cli_design_rules_and_finer_grid_reach_the_panels_table(tmp_path: Path):
    fits_tsv, conditions_csv = _write_inputs(tmp_path, _rule_conditions())
    out = tmp_path / "out"
    rc = grid.main([
        "--fits", str(fits_tsv), "--conditions", str(conditions_csv), "--output-dir", str(out),
        "--reference", "MPOB_004", "--reference-mode", "raw", "--grid-n", "5", "--smoothing", "0.1",
        "--dpi", "30", "--check-grid-factor", "3", "--design-rules", "mp_medium",
    ])
    assert rc == 0
    panels = pd.read_csv(out / "response_surface_grid_590nm_panels.tsv", sep="\t")
    assert list(panels.columns) == (
        ORIGINAL_PANEL_COLUMNS + DETAIL_PANEL_COLUMNS + FINE_PANEL_COLUMNS + FEASIBLE_PANEL_COLUMNS + FINE_FEASIBLE_PANEL_COLUMNS
    )
    # The finer grid holds every drawn point, so its in-rule maximum cannot be lower.
    assert (panels["fine_feasible_argmax_value"] >= panels["feasible_argmax_value"] - 1e-9).all()
