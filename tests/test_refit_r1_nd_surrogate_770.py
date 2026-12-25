"""The round-1 Nd surrogate refit (#770): the all-zero Sobol was the kernel, and no kernel
in three families gives the arm held-out skill.

#769 recorded that the frozen round-1 Nd Sobol table cannot be regenerated clean; #770
found why -- the producer's noise-free RBF runs its length scale to the bottom of its
bounds and memorises the design points -- and asked either for a surrogate that is not
constant between points or for a recorded decision that the arm is not worth one. These
tests pin the measurements the decision rests on (on the artifact of record where it is
present) and the script's contract on synthetic data everywhere.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import refit_r1_nd_surrogate as refit  # noqa: E402


def _synthetic(n: int = 40, signal: bool = True, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    x = rng.uniform(0.0, 10.0, size=(n, 6))
    y = (2.0 * x[:, 0] - x[:, 4] + rng.normal(0, 0.5, n)) if signal else rng.normal(0, 5.0, n)
    df = pd.DataFrame(x, columns=list(refit.FACTORS))
    df.insert(0, "Condition_ID", [f"C{i:03d}" for i in range(n)])
    df[refit.DEFAULT_RESPONSE] = y
    return df


def test_a_learnable_response_gives_held_out_skill_under_the_noise_kernels(tmp_path):
    stats = tmp_path / "stats.tsv"
    _synthetic(signal=True).to_csv(stats, sep="\t", index=False)
    table = refit.run(stats, refit.DEFAULT_RESPONSE, tmp_path / "out", restarts=2).set_index("arm")
    assert set(table.index) == {"producer", "noise_floor", "noise_floor_ard"}
    assert table.loc["noise_floor_ard", "r2_loo"] > 0.8
    assert not table.loc["noise_floor_ard", "flat_surrogate"] and not table.loc["noise_floor_ard", "degenerate"]
    for f in ("surrogate_comparison.csv", "sobol_producer.csv", "sobol_noise_floor_ard.csv", "RUN_METADATA.json"):
        assert (tmp_path / "out" / f).exists()


def test_pure_noise_gives_no_held_out_skill_and_is_reported_not_refused(tmp_path):
    """The #176 guard refuses to WRITE a degenerate table; here it is a column, so a
    collapsed arm is visible beside the others."""
    stats = tmp_path / "stats.tsv"
    _synthetic(signal=False).to_csv(stats, sep="\t", index=False)
    table = refit.run(stats, refit.DEFAULT_RESPONSE, tmp_path / "out", restarts=2).set_index("arm")
    assert (table["r2_loo"] <= 0.05).all()
    assert table["degenerate"].dtype == bool and table["flat_surrogate"].dtype == bool


def test_the_global_numpy_rng_is_left_as_it_was_found(tmp_path):
    """#805: SALib's bootstrap needs the global RNG seeded; the caller's must survive."""
    stats = tmp_path / "stats.tsv"
    _synthetic().to_csv(stats, sep="\t", index=False)
    np.random.seed(12345)
    before = np.random.random()
    np.random.seed(12345)
    refit.run(stats, refit.DEFAULT_RESPONSE, tmp_path / "out", restarts=1)
    assert np.random.random() == before, "the global RNG was reseeded by the refit"


def test_the_frozen_directory_is_refused_as_an_output(tmp_path, capsys):
    stats = tmp_path / "stats.tsv"
    _synthetic().to_csv(stats, sep="\t", index=False)
    rc = refit.main(["--stats", str(stats), "--output-dir", str(refit.ASEZURAN_DIR / "optimization")])
    assert rc == 2 and "frozen" in capsys.readouterr().err


def test_a_missing_column_is_a_named_error(tmp_path):
    stats = tmp_path / "stats.tsv"
    _synthetic().drop(columns=["PQQ_first"]).to_csv(stats, sep="\t", index=False)
    with pytest.raises(SystemExit, match="PQQ_first"):
        refit.run(stats, refit.DEFAULT_RESPONSE, tmp_path / "out", restarts=1)


@pytest.mark.skipif(not refit.DEFAULT_STATS.exists(), reason="round-1 asezuran artifacts absent on this checkout")
def test_on_the_artifact_of_record_no_kernel_gives_the_nd_arm_held_out_skill():
    """The measurement #770's decision rests on. The producer memorises (R2 train 1.0,
    constant between points, degenerate Sobol); the noise kernels do not memorise but
    predict no better than the mean; ARD memorises and predicts worse than the mean."""
    table = pd.read_csv(refit.DEFAULT_OUTPUT_DIR / "surrogate_comparison.csv").set_index("arm") \
        if (refit.DEFAULT_OUTPUT_DIR / "surrogate_comparison.csv").exists() else None
    if table is None:
        pytest.skip("run scripts/refit_r1_nd_surrogate.py first")
    assert table.loc["producer", "r2_train"] > 0.999 and table.loc["producer", "degenerate"]
    assert table.loc["producer", "pred_sd_box"] < 1e-9
    assert (table["r2_loo"] < 0.05).all(), "an arm found held-out skill; #770's decision must be revisited"
    assert table.loc["noise_floor", "flat_surrogate"]
    assert table.loc["noise_floor_ard", "r2_loo"] < 0


def test_the_flatness_threshold_is_nowhere_near_any_arm():
    """#804: keep 1%; every threshold from 1e-5 through 0.6 classifies these arms alike.

    Revisit the decision if a later artifact loses this separation.
    """
    path = refit.DEFAULT_OUTPUT_DIR / "surrogate_comparison.csv"
    if not path.exists():
        pytest.skip("run scripts/refit_r1_nd_surrogate.py first")
    d = pd.read_csv(path).set_index("arm")
    rel = d["pred_sd_box"] / d["response_sd"]
    flat, sharp = rel[d["flat_surrogate"]], rel[~d["flat_surrogate"]]
    assert set(flat.index) == {"producer", "noise_floor"}
    assert set(sharp.index) == {"noise_floor_ard"}
    assert sharp.min() / flat.max() > 1e3, "an arm sits near the flatness threshold; #804 becomes live"
    assert flat.max() < 1e-4 < 1e-1 < sharp.min(), (flat.max(), sharp.min())
    for threshold in (1e-5, 0.01, 0.6):
        assert rel.lt(threshold).equals(d["flat_surrogate"]), (threshold, rel.to_dict())
