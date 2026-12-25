"""Fast uncertainty checks and opt-in archived LOOCV reproduction (#946).

The slow check reads explicitly supplied copies; it never discovers production
paths or writes benchmark reports. Select this module with ``uv run pytest
tests/test_benchmark_uncertainty.py -m slow`` and
``MGA_RUN_BENCHMARK_REPLAY=1``, ``MGA_BENCHMARK_MERGED_CSV=/absolute/input.csv``
and ``MGA_BENCHMARK_ARCHIVED_TSV=/absolute/reference.tsv``. The reference bytes
are retained locally and are not distributed by this test.
"""
from collections.abc import Mapping
import csv
import hashlib
import importlib.util
import json
import os
import sys
from pathlib import Path
from typing import TypeAlias

import numpy as np
from numpy.typing import NDArray
import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/benchmark/benchmark_uncertainty.py"
sys.path.insert(0, str(SCRIPT.parent))
spec = importlib.util.spec_from_file_location("benchmark_uncertainty", SCRIPT)
assert spec is not None and spec.loader is not None
bu = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bu)

FloatArray: TypeAlias = NDArray[np.float64]
LEARNED_MODELS = frozenset({"RandomForest", "GradientBoosting", "GaussianProcess"})
INPUT_VARIABLES = ("MGA_BENCHMARK_MERGED_CSV", "MGA_BENCHMARK_ARCHIVED_TSV")
# Historical identity, not a regenerated reference: the retained uncertainty run
# at 01bde431 binds this TSV hash to the frozen ent:r2_condition_rollup input.
# Its metadata records NumPy 2.2.6 and scikit-learn 1.8.0; it does not bind the
# original CSV producer, Python/SciPy versions, or a complete execution environment.
ARCHIVED_TSV_SHA256 = "5b747f7b81dbd55b392a89a0fd9254838afe9c6dc46353090413c58b4fe18ad0"


def _select_replay_paths(environment: Mapping[str, str]) -> tuple[Path, Path] | None:
    """Opt out by default; an explicit opt-in requires both absolute paths."""
    if environment.get("MGA_RUN_BENCHMARK_REPLAY") != "1":
        return None
    paths = []
    for variable in INPUT_VARIABLES:
        value = environment.get(variable)
        assert value and value.strip(), f"{variable} is required after replay opt-in"
        path = Path(value)
        assert path.is_absolute(), f"{variable} must be an absolute path"
        paths.append(path)
    return paths[0], paths[1]


def _assert_input_hash(path: Path, expected: str) -> None:
    """Require a regular reference file with the explicitly bound bytes."""
    assert not path.is_symlink() and path.is_file(), f"not a regular replay input: {path}"
    observed = hashlib.sha256(path.read_bytes()).hexdigest()
    assert observed == expected, f"replay input SHA256 mismatch: {path}"


def _assert_reproduction(
    y: FloatArray,
    predictions: Mapping[str, FloatArray],
    archived: Mapping[str, Mapping[str, float]],
) -> dict[str, float]:
    """Check all learned models against the unchanged archived R² tolerance."""
    assert bu.R2_TOLERANCE == 0.003
    assert set(predictions) == LEARNED_MODELS, "expected all three learned models"
    assert LEARNED_MODELS <= archived.keys(), "archived table lacks a learned model"
    differences = {}
    for label in sorted(LEARNED_MODELS):
        prediction = predictions[label]
        assert prediction.shape == y.shape and np.isfinite(prediction).all(), label
        observed = float(bu.rdb.metrics(y, prediction)[0])
        expected = archived[label]["R2"]
        assert np.isfinite(observed) and np.isfinite(expected), label
        differences[label] = observed - expected
        assert abs(differences[label]) <= bu.R2_TOLERANCE, (
            f"{label}: R2 delta {differences[label]} exceeds {bu.R2_TOLERANCE}"
        )
    return differences


@pytest.mark.parametrize("opt_in", [None, "", "0", "true"])
def test_replay_requires_explicit_opt_in(opt_in: str | None, tmp_path: Path) -> None:
    environment = {
        INPUT_VARIABLES[0]: str(tmp_path / "provided.csv"),
        INPUT_VARIABLES[1]: str(tmp_path / "provided.tsv"),
    }
    if opt_in is not None:
        environment["MGA_RUN_BENCHMARK_REPLAY"] = opt_in
    assert _select_replay_paths(environment) is None


@pytest.mark.parametrize("variable", INPUT_VARIABLES)
@pytest.mark.parametrize("invalid", [None, "", "  ", "relative.csv"])
def test_replay_opt_in_rejects_missing_or_relative_paths(
    variable: str, invalid: str | None, tmp_path: Path,
) -> None:
    environment = {
        "MGA_RUN_BENCHMARK_REPLAY": "1",
        INPUT_VARIABLES[0]: str(tmp_path / "provided.csv"),
        INPUT_VARIABLES[1]: str(tmp_path / "provided.tsv"),
    }
    if invalid is None:
        del environment[variable]
    else:
        environment[variable] = invalid
    with pytest.raises(AssertionError, match=variable):
        _select_replay_paths(environment)


def test_replay_uses_only_explicit_paths(tmp_path: Path) -> None:
    paths = tmp_path / "supplied.csv", tmp_path / "supplied.tsv"
    environment = {"MGA_RUN_BENCHMARK_REPLAY": "1"}
    environment.update(zip(INPUT_VARIABLES, map(str, paths), strict=True))
    assert _select_replay_paths(environment) == paths


def test_replay_input_binding_rejects_changed_bytes(tmp_path: Path) -> None:
    path = tmp_path / "reference.tsv"
    original = b"model\tR2\nRandomForest\t0.2500\n"
    path.write_bytes(original)
    expected = hashlib.sha256(original).hexdigest()
    _assert_input_hash(path, expected)
    path.write_bytes(original.replace(b"0.2500", b"0.2501"))
    with pytest.raises(AssertionError, match="SHA256 mismatch"):
        _assert_input_hash(path, expected)


@pytest.mark.parametrize("kind", ["missing", "directory", "symlink"])
def test_replay_input_binding_rejects_nonregular_paths(tmp_path: Path, kind: str) -> None:
    path = tmp_path / "input.tsv"
    if kind == "directory":
        path.mkdir()
    elif kind == "symlink":
        target = tmp_path / "target.tsv"
        target.write_bytes(b"model\tR2\n")
        path.symlink_to(target)
    with pytest.raises(AssertionError, match="not a regular replay input"):
        _assert_input_hash(path, hashlib.sha256(b"model\tR2\n").hexdigest())


@pytest.mark.parametrize("label", sorted(LEARNED_MODELS))
def test_reproduction_rejects_drift_in_each_model(label: str) -> None:
    y = np.array([1.0, 2.0, 5.0, 10.0])
    predictions = {name: y.copy() for name in LEARNED_MODELS}
    archived = {name: {"R2": 1.0} for name in LEARNED_MODELS}
    archived[label]["R2"] -= 0.0031
    with pytest.raises(AssertionError, match=label):
        _assert_reproduction(y, predictions, archived)


@pytest.mark.parametrize("missing_from", ["predictions", "archived"])
def test_reproduction_requires_every_learned_model(missing_from: str) -> None:
    y = np.array([1.0, 2.0, 5.0, 10.0])
    predictions = {name: y.copy() for name in LEARNED_MODELS}
    archived = {name: {"R2": 1.0} for name in LEARNED_MODELS}
    if missing_from == "predictions":
        del predictions["GradientBoosting"]
    else:
        del archived["GradientBoosting"]
    with pytest.raises(AssertionError, match="learned model"):
        _assert_reproduction(y, predictions, archived)


@pytest.mark.parametrize("nonfinite", [float("nan"), float("inf")])
def test_reproduction_rejects_nonfinite_reference(nonfinite: float) -> None:
    y = np.array([1.0, 2.0, 5.0, 10.0])
    predictions = {name: y.copy() for name in LEARNED_MODELS}
    archived = {name: {"R2": nonfinite} for name in LEARNED_MODELS}
    with pytest.raises(AssertionError, match="GaussianProcess"):
        _assert_reproduction(y, predictions, archived)


def test_reproduction_accepts_drift_inside_original_tolerance() -> None:
    y = np.array([1.0, 2.0, 5.0, 10.0])
    predictions = {name: y.copy() for name in LEARNED_MODELS}
    archived = {name: {"R2": 1.0 - 0.0029} for name in LEARNED_MODELS}
    differences = _assert_reproduction(y, predictions, archived)
    assert set(differences) == LEARNED_MODELS


def test_minimal_loocv_reproduces_dry_benchmark(tmp_path: Path) -> None:
    """Real four-condition LOOCV reproduces the independent dry-benchmark loop."""
    merged = tmp_path / "conditions.csv"
    factors = np.array([[0.1 + i, 2.0 + i, 0.01 * (i + 1), i, 10 + i, 0.001]
                        for i in range(4)])
    observed = np.array([1.0, 2.0, 5.0, 10.0])
    with merged.open("x", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["condition", *bu.rdb.FACTORS, "AUC_590_mean", "AUC_740_mean"])
        for index in range(4):
            writer.writerow([f"synthetic_{index}", *factors[index], observed[index], 50 - index])
    X, y, names = bu.rdb.load(merged, "AUC_590_mean")
    np.testing.assert_array_equal(X, factors)
    np.testing.assert_array_equal(y, observed)
    assert names == [f"synthetic_{index}" for index in range(4)]

    reference = tmp_path / "dry_benchmark.tsv"
    with reference.open("x", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t")
        writer.writerow(["model", "R2"])
        for label, model_factory in bu.rdb.models().items():
            prediction = bu.rdb.loocv(model_factory, X, y)
            writer.writerow([label, f"{bu.rdb.metrics(y, prediction)[0]:.4f}"])
    predictions, gp_std, naive_mu, naive_sd = bu.loocv_with_std(X, y)
    _assert_reproduction(y, predictions, bu.read_archived(reference))
    assert np.isfinite(gp_std).all() and (gp_std > 0).all()
    assert np.isfinite(naive_sd).all() and (naive_sd > 0).all()
    np.testing.assert_allclose(naive_mu, [(y.sum() - value) / 3 for value in y])


@pytest.mark.slow
@pytest.mark.integration
def test_archived_70_condition_loocv_reproduction() -> None:
    """Reproduce the retained table from explicit, historically bound input copies."""
    environment = {key: os.environ[key]
                   for key in ("MGA_RUN_BENCHMARK_REPLAY", *INPUT_VARIABLES)
                   if key in os.environ}
    paths = _select_replay_paths(environment)
    if paths is None:
        pytest.skip("set MGA_RUN_BENCHMARK_REPLAY=1 and both explicit benchmark input paths")
    assert paths is not None
    merged, archived = paths
    baseline = json.loads((SCRIPT.parents[2] / "frozen_baseline.json").read_text())
    merged_hash = baseline["entities"]["ent:r2_condition_rollup"]["sha256"]
    _assert_input_hash(merged, merged_hash)
    _assert_input_hash(archived, ARCHIVED_TSV_SHA256)

    X, y, names = bu.rdb.load(merged, "AUC_590_mean")
    assert X.shape == (70, 6) and y.shape == (70,) and len(set(names)) == 70
    assert np.isfinite(X).all() and np.isfinite(y).all()
    predictions, _, _, _ = bu.loocv_with_std(X, y)
    differences = _assert_reproduction(y, predictions, bu.read_archived(archived))
    _assert_input_hash(merged, merged_hash)
    _assert_input_hash(archived, ARCHIVED_TSV_SHA256)
    print(json.dumps({"n_conditions": len(y), "R2_deltas": differences,
                      "tolerance": bu.R2_TOLERANCE, "inputs_unchanged": True}))


def test_coverage_and_nlpd_on_calibrated_gaussian():
    rng = np.random.default_rng(1)
    mu = np.zeros(20000)
    sd = np.full(20000, 2.0)
    y = rng.normal(mu, sd)
    assert abs(bu.coverage(y, mu, sd, 0.9) - 0.9) < 0.01
    assert abs(bu.coverage(y, mu, sd, 0.5) - 0.5) < 0.01
    # NLPD of a calibrated Gaussian equals the entropy: 0.5*log(2*pi*e*sd^2)
    expected = 0.5 * np.log(2 * np.pi * np.e * 4.0)
    assert abs(bu.nlpd(y, mu, sd) - expected) < 0.01


def test_bootstrap_r2_is_paired_and_bounded():
    rng = np.random.default_rng(2)
    y = rng.normal(size=70)
    preds = {"a": y + rng.normal(scale=0.5, size=70), "b": y + rng.normal(scale=0.5, size=70)}
    out = bu.bootstrap_r2(y, preds, n_boot=200, seed=3)
    for k in preds:
        lo, hi = out["per_model"][k]["ci95"]
        assert lo <= out["per_model"][k]["point"] <= hi
    assert abs(sum(out["fraction_ranked_first"].values()) - 1.0) < 1e-9
    d = out["pairwise_difference"]["a - b"]
    assert d["ci95"][0] <= d["point"] <= d["ci95"][1]
