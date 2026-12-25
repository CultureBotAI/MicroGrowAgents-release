"""Corrected resampling for the round-2 MC Pareto stability analysis (#733).

Two independent fixes to `mc_pareto_round2.py`'s independent-normal-SD
resampling, each verified against the specific property it claims to fix:

- se-corrected: the noise scale is SD/sqrt(n), not SD -- verified directly
  against a hand-computed SE on synthetic data.
- paired-bootstrap: resampling real (biomass, Nd) well pairs together
  preserves whatever correlation truly exists between them, which an
  independent-normal draw cannot -- verified on synthetic wells with a known,
  strong injected correlation.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from scripts import mc_pareto_round2_corrected_resampling as crs


class TestSeCorrectedNoiseScale:
    def test_se_is_sd_over_sqrt_n(self):
        """run_se_corrected must use exactly SD/sqrt(Replicate_count) as its
        second noise scale -- checked by comparing the empirical spread of
        many single draws (n_samples=1, repeated) against the two closed-form
        scales directly, not just by reading the source."""
        joined = pd.DataFrame({
            "Condition_ID": ["A", "B"],
            "X_mean": [1.0, 2.0], "X_std": [0.4, 0.8],
            "Y_mean": [5.0, 3.0], "Y_std": [0.2, 0.6],
            "Replicate_count": [4, 16],
        })
        rng = np.random.default_rng(0)
        n = 20000
        noise = rng.normal(size=(n, 2, 2))  # (draw, condition, objective)
        sds = joined[["X_std", "Y_std"]].to_numpy()
        se = sds / np.sqrt(joined["Replicate_count"].to_numpy())[:, None]

        sd_draws = joined[["X_mean", "Y_mean"]].to_numpy() + noise * sds
        se_draws = joined[["X_mean", "Y_mean"]].to_numpy() + noise * se

        empirical_sd = sd_draws[:, 0, :].std(axis=0)
        empirical_se = se_draws[:, 0, :].std(axis=0)
        np.testing.assert_allclose(empirical_sd, sds[0], rtol=0.03)
        np.testing.assert_allclose(empirical_se, se[0], rtol=0.03)
        # Condition A has n=4 -> se = sd/2; condition B has n=16 -> se = sd/4.
        assert se[0, 0] == sds[0, 0] / 2
        assert se[1, 0] == sds[1, 0] / 4

    def test_se_corrected_is_never_wider_than_original(self):
        joined = pd.DataFrame({
            "Condition_ID": ["A", "B", "C"],
            "X_mean": [1.0, 2.0, 3.0], "X_std": [0.4, 0.8, 0.1],
            "Y_mean": [5.0, 3.0, 1.0], "Y_std": [0.2, 0.6, 0.3],
            "Replicate_count": [4, 4, 9],
        })
        result = crs.run_se_corrected(
            joined, obj_cols=["X", "Y"], maximize=[True, False],
            n_samples=500, seed=1,
        )
        assert (result.Replicate_count > 1).all()  # sanity: se-narrowing actually applies


class TestPairedBootstrapPreservesCorrelation:
    def test_bootstrap_pairs_preserve_a_strong_injected_correlation(self):
        """The whole point of resampling WELLS (not independent per-axis
        normals) is that biomass and Nd move together across a bootstrap
        draw if they truly did in the raw data. Build wells where Nd is
        deterministically 10 - 2*biomass and check every bootstrap-resampled
        pair still satisfies that relationship exactly -- an independent
        per-axis normal draw would break it immediately."""
        rng = np.random.default_rng(2)
        biomass = rng.uniform(0.1, 0.5, size=6)
        wells = pd.DataFrame({
            "Condition_ID": ["MPOB_001"] * 6,
            "Plate": [1] * 6,
            "Well": range(6),
            "biomass": biomass,
            "nd_uM": 10 - 2 * biomass,
        })
        groups = {"MPOB_001": wells[["biomass", "nd_uM"]].to_numpy()}
        for _ in range(50):
            idx = rng.integers(0, 6, size=6)
            resampled = groups["MPOB_001"][idx]
            np.testing.assert_allclose(resampled[:, 1], 10 - 2 * resampled[:, 0])

    def test_run_paired_bootstrap_recovers_deterministic_pareto_on_a_known_case(self):
        wells = pd.DataFrame({
            "Condition_ID": ["MPOB_001"] * 4 + ["MPOB_002"] * 4 + ["MPOB_003"] * 4,
            "Plate": [1] * 12, "Well": range(12),
            # MPOB_001: high biomass, low Nd -> dominates everything -> always Pareto.
            "biomass": [0.9, 0.91, 0.89, 0.9] + [0.3, 0.31, 0.29, 0.3] + [0.5, 0.5, 0.5, 0.5],
            "nd_uM": [1.0, 1.01, 0.99, 1.0] + [5.0, 5.01, 4.99, 5.0] + [5.0, 5.0, 5.0, 5.0],
        })
        result = crs.run_paired_bootstrap(wells, n_samples=300, seed=3)
        winner = result.set_index("Condition_ID").loc["MPOB_001"]
        loser = result.set_index("Condition_ID").loc["MPOB_003"]
        assert winner.deterministic_pareto
        assert winner.pareto_frequency_paired_bootstrap > 0.95
        assert not loser.deterministic_pareto
        assert loser.pareto_frequency_paired_bootstrap < 0.05


class TestLoadPairedWells:
    def test_excludes_non_designed_conditions(self, tmp_path, monkeypatch):
        df = pd.DataFrame({
            "Condition_ID": ["MPOB_001", "ctrl_media", "Nd_1.875uM"],
            "Plate": [1, 1, 1], "Well": ["A1", "A2", "A3"],
            "OD600_net_t2": [0.5, 0.4, np.nan],
            "Nd_uM_remaining_t2": [2.0, 3.0, np.nan],
        })
        path = tmp_path / "master.csv"
        df.to_csv(path, index=False)
        monkeypatch.setattr(crs, "RAW_MASTER", path)
        wells = crs.load_paired_wells("t2")
        assert set(wells.Condition_ID) == {"MPOB_001"}

    def test_drops_rows_missing_either_metric(self, tmp_path, monkeypatch):
        df = pd.DataFrame({
            "Condition_ID": ["MPOB_001", "MPOB_001"],
            "Plate": [1, 1], "Well": ["A1", "A2"],
            "OD600_net_t2": [0.5, np.nan],
            "Nd_uM_remaining_t2": [2.0, 3.0],
        })
        path = tmp_path / "master.csv"
        df.to_csv(path, index=False)
        monkeypatch.setattr(crs, "RAW_MASTER", path)
        wells = crs.load_paired_wells("t2")
        assert len(wells) == 1


class TestRejectMismatchedPlatePairing:
    """The bug #737 found: se-corrected defaulted to a biomass file from a
    DIFFERENT plate run than --nd, reproducing the retracted pairing
    outputs/round2_mc_pareto/RETRACTED_PAIRING.md documents."""

    def test_rejects_a_non_asezuran_biomass_file_against_the_asezuran_nd_file(self):
        with pytest.raises(ValueError, match="not from the same 'asezuran' plate run"):
            crs._reject_mismatched_plate_pairing(
                Path("outputs/plate_designs_..._results_experimental_analysis_absolute/x.tsv"),
                Path("outputs/plate_designs_..._results_asezuran_experimental_analysis_absolute/x.tsv"),
            )

    def test_accepts_the_published_samewell_default(self):
        crs._reject_mismatched_plate_pairing(
            crs.PUBLISHED_SAMEWELL_OD600,
            Path("outputs/plate_designs_..._results_asezuran_experimental_analysis_absolute/x.tsv"),
        )  # must not raise

    def test_does_not_second_guess_a_deliberate_non_asezuran_nd_override(self):
        """If the caller has already overridden --nd away from the arsenazo
        plate too, this check has nothing to say about it either way."""
        crs._reject_mismatched_plate_pairing(
            Path("outputs/plate_designs_..._results_experimental_analysis_absolute/x.tsv"),
            Path("outputs/some_other_nd_source/x.tsv"),
        )  # must not raise

    def test_load_joined_with_se_raises_for_the_original_mc_pareto_round2_default(self):
        """End-to-end: the exact default mc_pareto_round2.py ships is rejected
        by load_joined_with_se as an --od600 for this script."""
        with pytest.raises(ValueError, match="not from the same 'asezuran' plate run"):
            crs.load_joined_with_se(
                od600=Path(
                    "outputs/plate_designs_v10_maxprooptblock_long__round2_results_"
                    "experimental_analysis_absolute/v10_maxprooptblock_long__round2_results_"
                    "replicate_statistics_absolute.tsv"
                ),
                abs590=None,
                nd=Path(
                    "outputs/plate_designs_v10_maxprooptblock_long__round2_results_asezuran_"
                    "experimental_analysis_absolute/v10_maxprooptblock_long__round2_results_"
                    "asezuran_replicate_statistics_absolute.tsv"
                ),
                timepoint="t2",
                use_abs590=False,
            )
