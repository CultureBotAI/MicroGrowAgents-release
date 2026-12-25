"""The well-inclusion rule the round-2 kinetic analyses actually apply (#719).

The manuscript described a replicate-outlier procedure -- Ward clustering, wells removed
beyond 3 SD from their cluster centroid, over 95% retained -- that has no implementation
anywhere in this repository (ignore-independent search, 2026-09-09). What the code does:

* ``AUC_above_baseline`` is integrated from the measured curve, so EVERY well contributes.
* the fitted maximum slope (``mu_max``, OD/h) contributes only from wells whose Gompertz
  fit describes the data, ``fit_quality_ok`` (R2 >= ``fit_kinetic_curves.R2_THRESHOLD``).
  That is the one inclusion rule, it is per well, and it is not a distance from anything.
* ``scripts/analyze_plate_replicates.py`` carries a z-score outlier DETECTOR whose default
  is 3 SD from the replicate mean -- the likely origin of the "3 SD" phrase -- but its
  removal switch defaults to off and no caller in the repository turns it on.
* ``scripts/cluster_heatmap_replicates.py`` clusters replicates it SYNTHESISES from a
  condition's mean and SD; it removes nothing and could not identify a real outlying well.

These tests pin that rule against the code and, where the local artifacts are present,
against the real well counts, so the description cannot drift back to a procedure that
does not exist. The retention the real rule produces (slope surface only) is 282/292 at
740 nm and 284/292 at 590 nm -- above 95%, which is why the described figure was never
contradicted by the data.
"""

from __future__ import annotations

import inspect
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import analyze_plate_replicates as apr  # noqa: E402
import cluster_heatmap_replicates as chr_  # noqa: E402
import fit_kinetic_curves as fkc  # noqa: E402

from scripts import regenerate_response_surface_grid as grid  # noqa: E402
from scripts import build_metric_sensitivity_table as sensitivity  # noqa: E402

PER_WELL = {
    740: REPO_ROOT / "outputs/round2_kinetic_fits/per_well_gompertz_740nm.tsv",
    590: REPO_ROOT / "outputs/round2_kinetic_fits_590/per_well_gompertz_590nm.tsv",
}


class TestTheDescribedProcedureDoesNotExist:
    def test_no_pipeline_module_measures_distance_from_a_cluster_centroid(self):
        """Scoped to the three pipeline modules (#778): a repository-wide grep for the word
        would fail on an unrelated future use and pass a removal that names its quantity
        differently. The behavioural check below is the one that carries the claim."""
        for mod in (apr, chr_, fkc):
            src = inspect.getsource(mod)
            assert "centroid" not in src.lower(), mod.__name__

    def test_the_clustering_script_removes_nothing_and_clusters_synthetic_replicates(self):
        src = inspect.getsource(chr_)
        assert "synthetic replicates" in src  # load_replicate_data reconstructs draws from mean +/- std
        assert not any(n.startswith("remove") or "outlier" in n.lower() for n in dir(chr_)), (
            "cluster_heatmap_replicates gained a removal step; the inclusion rule must be re-recorded"
        )
        # Behaviour, not names (#779): n rows in, n cluster labels out, including a wild row.
        rng = np.random.default_rng(0)
        matrix = pd.DataFrame(rng.normal(size=(12, 4)), index=[f"c{i}" for i in range(12)])
        matrix.iloc[0] += 50.0  # a row any centroid-distance rule would remove
        _linkage, labels, distances = chr_.perform_hierarchical_clustering(matrix, n_clusters=3)
        assert len(labels) == 12
        assert len(distances) == 12 * 11 // 2  # every pair present: nothing was dropped first

    def test_the_only_detector_is_a_three_sd_zscore_flag_that_is_off_by_default(self):
        sig = inspect.signature(apr.detect_outliers)
        assert sig.parameters["method"].default == "zscore"
        assert sig.parameters["threshold"].default == 3.0
        assert inspect.signature(apr.calculate_replicate_statistics).parameters["remove_outliers"].default is False

    def test_no_caller_in_the_repository_turns_removal_on(self):
        pattern = re.compile(r"remove_outliers\s*=\s*True")
        hits = [
            str(p.relative_to(REPO_ROOT))
            for root in ("scripts", "src")
            for p in (REPO_ROOT / root).rglob("*.py")
            if pattern.search(p.read_text(errors="ignore"))
        ]
        assert hits == [], hits


class TestTheRuleTheCodeApplies:
    def test_auc_uses_every_well_and_the_slope_uses_acceptable_fits_only(self):
        per_well = pd.DataFrame({
            "Condition_ID": ["A"] * 4,
            "AUC_above_baseline": [1.0, 2.0, 3.0, 40.0],  # the 40 is a wild well: still counted
            "mu_max": [0.1, 0.2, 0.3, 9.0],
            "fit_quality_ok": [True, True, True, False],
        })
        agg = grid.aggregate_condition_metrics(per_well).set_index("condition").loc["A"]
        assert agg["n_wells"] == 4 and agg[grid.AUC.key] == pytest.approx(11.5)
        assert agg["n_good_fit_wells"] == 3 and agg[grid.SLOPE.key] == pytest.approx(0.2)

    def test_the_threshold_is_the_documented_r2(self):
        assert fkc.R2_THRESHOLD == 0.9

    @pytest.mark.parametrize("wavelength", sorted(PER_WELL))
    def test_real_well_counts(self, wavelength: int):
        path = PER_WELL[wavelength]
        if not path.exists():
            pytest.skip("local-only artifact absent on this checkout")
        d = pd.read_csv(path, sep="\t")
        ok = d["fit_quality_ok"].astype(str).str.lower().eq("true")
        assert len(d) == 292 and d["Condition_ID"].nunique() == 70
        assert d["AUC_above_baseline"].notna().all()  # every well carries the measured metric
        retained = {740: 282, 590: 284}[wavelength]
        assert int(ok.sum()) == retained
        assert ok.mean() > 0.95  # the "over 95% retained" figure is true of THIS rule, for the slope only
        agg = grid.aggregate_condition_metrics(d)
        assert int(agg["n_wells"].sum()) == 292
        assert int(agg["n_good_fit_wells"].sum()) == retained
        assert (agg["n_good_fit_wells"] == 0).sum() == 1  # MPOB_009: no acceptable fit, dropped from the slope surface only
        assert agg.loc[agg["n_good_fit_wells"] == 0, "condition"].tolist() == ["MPOB_009"]
        field = set(d["Condition_ID"]) - {grid.CONTROL}
        surface_field = set(agg.loc[agg[grid.SLOPE.key].notna(), "condition"]) - {grid.CONTROL}
        fitted, _, dropped_conditions = sensitivity.fitted_parameter_inputs(d)
        contrast = sensitivity.within_plate_contrast(fitted, value_col="mu_max")
        excluded = {740: {"MPOB_001", "MPOB_009", "MPOB_024"}, 590: {"MPOB_009"}}[wavelength]
        assert surface_field == field - {"MPOB_009"}
        assert set(contrast["Condition_ID"]) == field - excluded
        assert dropped_conditions == len(excluded)


def test_the_architecture_diagram_no_longer_advertises_an_outlier_filter_or_a_qc_role_for_clustering():
    src = (REPO_ROOT / "scripts/generate_architecture_diagrams_v2.py").read_text()
    assert "Outlier filter" not in src
    assert "no well removal" in src


@pytest.mark.parametrize("wavelength", sorted(PER_WELL))
def test_no_well_sits_close_enough_to_the_threshold_for_solver_drift_to_flip_it(wavelength: int):
    """#781: revisit the margin if a re-record puts a well near R2 = 0.9.

    The retained-count assertions remain strict: a changed fitter that moves counts
    warrants investigation. Check each channel independently when local data exist.
    """
    margin = 0.005
    path = PER_WELL[wavelength]
    if not path.exists():
        pytest.skip("local-only artifact absent on this checkout")
    r2 = pd.read_csv(path, sep="\t")["R2"].to_numpy(float)
    below, above = r2[r2 < fkc.R2_THRESHOLD], r2[r2 >= fkc.R2_THRESHOLD]
    assert len(below) and len(above), f"{wavelength} nm: the fit-quality distribution changed"
    assert fkc.R2_THRESHOLD - below.max() > margin, f"{wavelength} nm: a well sits just below the threshold"
    assert above.min() - fkc.R2_THRESHOLD > margin, f"{wavelength} nm: a well sits just above the threshold"
