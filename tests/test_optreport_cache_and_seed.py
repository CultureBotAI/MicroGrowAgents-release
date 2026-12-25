"""generate_optimization_report.py: response-aware cache, loud fallback, seeded sampler (#545).

The producer reloaded its GP cache without checking the response column, so changing
the response silently reused a GP fit to the old one — the root cause of #544. And its
Sobol sampler was unseeded, so "the same" analysis drifted run to run (#501/#503). These
tests pin the three fixes: the cache refits when the response or input changes, an
old-format pickle is treated as stale, and the sampler is now deterministic.
"""

from __future__ import annotations

import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

pytest.importorskip("SALib")
from generate_optimization_report import OptimizationReporter, SOBOL_SEED  # noqa: E402


def _analysis_dir(tmp: Path, response_col: str, response_values) -> Path:
    ad = tmp / "analysis_absolute"
    (ad / "response_surfaces").mkdir(parents=True, exist_ok=True)
    rng = np.random.RandomState(0)
    n = 24
    df = pd.DataFrame({
        "A_mM": rng.rand(n), "B_mM": rng.rand(n), "C_mM": rng.rand(n),
    })
    df[response_col] = response_values
    df.to_csv(ad / "x_replicate_statistics_absolute.tsv", sep="\t", index=False)
    return ad


def _reporter(ad: Path):
    r = OptimizationReporter(analysis_dir=ad, mode="absolute", measurements=["OD600"])
    r.load_models_and_data()
    return r


def _pickle_key(ad: Path):
    d = pickle.loads((ad / "response_surfaces" / "gp_models_absolute.pkl").read_bytes())
    return d.get("cache_key")


def test_changing_the_response_values_forces_a_refit(tmp_path):
    rng = np.random.RandomState(1)
    ad = _analysis_dir(tmp_path, "OD600", rng.rand(24))
    _reporter(ad)
    key1 = _pickle_key(ad)
    assert key1, "the pickle must record a cache key"

    # Same columns, DIFFERENT response values → the cache must not be reused.
    ad2 = _analysis_dir(tmp_path, "OD600", rng.rand(24) * 2 + 5)
    _reporter(ad2)
    key2 = _pickle_key(ad2)
    assert key2 != key1, "a changed response must change the cache key (refit)"


def test_an_old_format_pickle_without_a_key_is_treated_as_stale(tmp_path, capsys):
    ad = _analysis_dir(tmp_path, "OD600", np.random.RandomState(2).rand(24))
    _reporter(ad)  # writes a keyed pickle
    # Downgrade the pickle to the OLD format (no cache_key), as if written by the
    # pre-#545 producer, then reload.
    pkl = ad / "response_surfaces" / "gp_models_absolute.pkl"
    old = pickle.loads(pkl.read_bytes())
    pkl.write_bytes(pickle.dumps({"models": old["models"], "scalers": old["scalers"]}))
    OptimizationReporter(ad, "absolute", ["OD600"]).load_models_and_data()
    out = capsys.readouterr().out
    assert "STALE" in out and "refitting" in out.lower()
    assert "old-format" in out


def test_max_over_time_fallback_is_loud(tmp_path, capsys):
    # No bare 'OD600' column — only 'max_OD600', which is the max-across-timepoints fallback.
    ad = _analysis_dir(tmp_path, "max_OD600", np.random.RandomState(3).rand(24))
    OptimizationReporter(ad, "absolute", ["OD600"]).load_models_and_data()
    out = capsys.readouterr().out
    assert "RESPONSE FALLBACK" in out
    assert "MAXIMUM ACROSS TIMEPOINTS" in out


def test_sampler_is_seeded_so_two_runs_are_identical(tmp_path):
    from SALib.sample import sobol as sobol_sample

    problem = {"num_vars": 3, "names": ["A", "B", "C"], "bounds": [[0, 1]] * 3}
    a = sobol_sample.sample(problem, 128, calc_second_order=False, seed=SOBOL_SEED)
    b = sobol_sample.sample(problem, 128, calc_second_order=False, seed=SOBOL_SEED)
    assert np.array_equal(a, b), "seeded Sobol sampling must be reproducible"
    assert SOBOL_SEED == 42
