"""Held-out benchmark script contracts (#717).

Two defects an external review found in scripts/benchmark/run_dry_benchmark.py:
the released copy targeted AUC_740 while the manuscript-side copy targeted
AUC_590 and hardcoded one laptop's path; and the naive baseline was filled with
the mean of ALL conditions including the held-out one, forcing R2 = 0 by
construction. Each contract below is the specific thing that was wrong.
"""

from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "benchmark" / "run_dry_benchmark.py"
sys.path.insert(0, str(SCRIPT.parent))

import run_dry_benchmark as bench  # noqa: E402


def test_the_script_hardcodes_no_absolute_path_outside_the_repository():
    """The manuscript-side copy had REPO = Path("/Users/<one laptop>/..."). Every
    path here must resolve from __file__ or from a CLI argument."""
    src = SCRIPT.read_text()
    offenders = [
        line for line in src.splitlines()
        if re.search(r'Path\(\s*["\']/', line) or "/Users/" in line or "/home/" in line
    ]
    assert offenders == [], offenders


class TestFoldWiseNaiveBaseline:
    def test_each_held_out_condition_is_predicted_by_the_mean_of_the_others(self):
        rng = np.random.default_rng(0)
        y = rng.normal(size=12)
        X = rng.normal(size=(12, 6))
        pred = bench.naive_predictions(X, y, "fold")
        for i in range(len(y)):
            assert pred[i] == pytest.approx(np.delete(y, i).mean())

    def test_fold_wise_r2_is_the_closed_form_negative_value_not_zero(self):
        """R2 of the LOO mean is exactly 1 - (n/(n-1))^2 for any non-constant y:
        -0.029 at n = 70, which is the reviewer's recomputed figure."""
        rng = np.random.default_rng(1)
        for n in (8, 70):
            y = rng.normal(size=n)
            X = rng.normal(size=(n, 6))
            r2, *_ = bench.metrics(y, bench.naive_predictions(X, y, "fold"))
            assert r2 == pytest.approx(1 - (n / (n - 1)) ** 2)
            assert r2 < 0
        assert 1 - (70 / 69) ** 2 == pytest.approx(-0.0292, abs=5e-5)

    def test_global_mode_reproduces_the_archived_leaky_row(self):
        rng = np.random.default_rng(2)
        y = rng.normal(size=10)
        X = rng.normal(size=(10, 6))
        r2, *_ = bench.metrics(y, bench.naive_predictions(X, y, "global"))
        assert r2 == pytest.approx(0.0)
        assert bench.naive_label("global") == "Naive (global mean)"
        assert bench.naive_label("fold") == "Naive (fold mean)"


class TestEveryEstimatorIsSeeded:
    """#743: the GaussianProcess was built without random_state, so its
    n_restarts_optimizer=5 drew restart points from the GLOBAL numpy RNG --
    reseeded from OS entropy in every process. It usually found the same optimum
    (hence 'consecutive runs are byte-identical'), but over 12 draws at 740 nm R2
    ranged 0.4989-0.5616 and Precision@5 fell from 1.00 to 0.80 once, so the
    manifest's SEEDED_STOCHASTIC claim was false for that row."""

    def test_every_model_declares_a_random_state(self):
        for label, factory in bench.models().items():
            estimator = factory()
            params = estimator.get_params()
            seeded = [k for k, v in params.items() if k.endswith("random_state") and v is not None]
            assert seeded, f"{label} has no seeded random_state: {params}"

    def test_gaussian_process_predictions_do_not_depend_on_the_global_rng(self):
        rng = np.random.default_rng(11)
        X = rng.uniform(0.1, 1.0, size=(14, len(bench.FACTORS)))
        y = 3 * X[:, 4] + rng.normal(scale=0.05, size=14)
        gp = bench.models()["GaussianProcess"]
        runs = []
        for global_seed in (0, 12345):
            np.random.seed(global_seed)
            runs.append(bench.loocv(gp, X, y))
        np.testing.assert_array_equal(runs[0], runs[1])


def _synthetic_merged(path: Path, n: int = 8) -> None:
    rng = np.random.default_rng(3)
    fields = ["condition", *bench.FACTORS, "AUC_590_mean", "AUC_740_mean"]
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        for i in range(n):
            x = rng.uniform(0.1, 1.0, size=len(bench.FACTORS))
            row = {"condition": f"C{i}", **{f: f"{v:.4f}" for f, v in zip(bench.FACTORS, x)}}
            row["AUC_590_mean"] = f"{10 * x[4] + rng.normal(scale=0.1):.4f}"
            row["AUC_740_mean"] = f"{20 * x[3] + rng.normal(scale=0.1):.4f}"
            w.writerow(row)


class TestTargetIsAParameterAndIsNamedInTheOutput:
    def test_default_target_is_the_590_channel_and_default_output_is_not_the_archived_dir(self):
        args = bench.parse_args([])
        assert args.target == "AUC_590_mean"
        assert args.naive == "fold"
        assert args.output_dir != REPO_ROOT / "outputs" / "table_s2_benchmark"

    @pytest.mark.parametrize("target", ["AUC_590_mean", "AUC_740_mean"])
    def test_end_to_end_names_the_target_and_naive_mode_in_every_output(self, tmp_path, target):
        merged = tmp_path / "merged.csv"
        _synthetic_merged(merged)
        out = tmp_path / "out"
        bench.main([
            "--target", target, "--merged", str(merged), "--output-dir", str(out),
            "--fba-model", str(tmp_path / "absent.xml"), "--art-cv", str(tmp_path / "absent.csv"),
        ])
        meta = json.loads((out / "RUN_METADATA.json").read_text())
        assert meta["target"] == target
        assert meta["naive_mode"] == "fold"
        assert meta["n_conditions"] == 8
        assert meta["art_cv"] is None
        channel = target.replace("_mean", "")
        md = (out / "benchmark_results.md").read_text()
        assert md.startswith(f"# Dry retrospective benchmark — Round-2 {channel} prediction")
        with open(out / "benchmark_results.tsv", newline="") as fh:
            rows = list(csv.DictReader(fh, delimiter="\t"))
        assert rows[0]["model"] == "Naive (fold mean)"
        assert float(rows[0]["R2"]) == pytest.approx(1 - (8 / 7) ** 2, abs=1e-4)
        assert {r["model"] for r in rows[1:]} == {"RandomForest", "GradientBoosting", "GaussianProcess"}

    def test_the_two_channels_give_different_tables(self, tmp_path):
        merged = tmp_path / "merged.csv"
        _synthetic_merged(merged)
        tables = {}
        for target in ("AUC_590_mean", "AUC_740_mean"):
            out = tmp_path / target
            bench.main(["--target", target, "--merged", str(merged), "--output-dir", str(out),
                        "--fba-model", str(tmp_path / "absent.xml"), "--art-cv", str(tmp_path / "absent.csv")])
            tables[target] = (out / "benchmark_results.tsv").read_text()
        assert tables["AUC_590_mean"] != tables["AUC_740_mean"]


class TestTheArtTableIsNamedForWhatItIs:
    """#1812: by default the script reads ``metric_<channel>.csv``, ART's training-fit table.
    The report used to head it "cross-validation"."""

    def _run(self, tmp_path: Path, name: str) -> str:
        merged = tmp_path / "merged.csv"
        _synthetic_merged(merged)
        table = tmp_path / name
        table.write_text("Name,MAE,MSE,$R^2$\nModel A,0.1,0.02,0.9\nModel B,0.2,0.05,0.8\n")
        out = tmp_path / "out"
        bench.main([
            "--target", "AUC_740_mean", "--merged", str(merged), "--output-dir", str(out),
            "--fba-model", str(tmp_path / "absent.xml"), "--art-cv", str(table),
        ])
        return (out / "benchmark_results.md").read_text()

    def test_the_section_is_not_headed_cross_validation(self, tmp_path):
        report = self._run(tmp_path, "metric_AUC_740.csv")
        headings = [line for line in report.splitlines() if line.startswith("## ") and "ART" in line]
        assert headings == ["## ART metric table (project artifact)"]
        assert "cross-validation (project artifact)" not in report
        assert "Model A" in report and "Model B" in report

    def test_the_section_says_which_of_arts_two_tables_a_file_name_means(self, tmp_path):
        report = self._run(tmp_path, "metric_AUC_740.csv")
        section = report[report.index("## ART metric table"):]
        assert "`metric_<channel>.csv`" in section and "training-fit" in section
        assert "`cv_metric_<channel>.csv`" in section and "cross-validated" in section
        assert "No figure of this benchmark is computed from it" in section

    def test_the_help_and_the_docstring_do_not_call_the_default_table_cross_validation(self, capsys):
        assert "pre-computed ART cross-validation" not in (bench.__doc__ or "")
        with pytest.raises(SystemExit):
            bench.parse_args(["--help"])
        shown = " ".join(capsys.readouterr().out.split())
        assert "ART leaderboard CSV" not in shown
        assert "ART metric table CSV; default metric_<channel>.csv (ART's training-fit table)" in shown
