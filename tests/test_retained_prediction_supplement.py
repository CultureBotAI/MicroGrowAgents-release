"""Supplementary metric identity and preservation regressions (#1358).

Since #1805 the supplement holds the 590 nm benchmark and the four 590 nm surface
populations, and no ART population. ART's held-out error is in
``provenance/art_590_prediction_errors``.
"""

import csv
import hashlib
import json
from pathlib import Path
import re
import shutil

import numpy as np
import pytest

from scripts.summarize_retained_prediction_errors import (
    FILES,
    INPUTS,
    load_datasets,
    read_table,
    run,
    summarize,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
RESULTS = INPUTS / "results"
SCRIPT = "scripts/summarize_retained_prediction_errors.py"
POPULATIONS = [
    "benchmark_590",
    "surface_raw_auc_above_baseline_590",
    "surface_raw_max_slope_590",
    "surface_plate_auc_above_baseline_590",
    "surface_plate_max_slope_590",
]
#: Names and wordings of a population this supplement no longer holds (#1805).
RETIRED = re.compile(r"\bART\b|\bart_|AUC_740|740 nm|ent:r2_art")


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _is_a_git_checkout() -> bool:
    import subprocess

    done = subprocess.run(["git", "-C", str(REPO_ROOT), "rev-parse", "HEAD"],
                          capture_output=True, check=False)
    return done.returncode == 0


def test_retained_targets_and_archived_metrics_reconcile():
    datasets, _ = load_datasets(INPUTS)
    assert [item.name for item in datasets] == POPULATIONS
    assert [len(item.y) for item in datasets] == [70, 70, 69, 70, 69]
    assert all(item.groups is None for item in datasets), "every row is one condition"
    assert set(datasets[0].identities) == set(datasets[1].identities)
    assert "MPOB_009" not in datasets[2].identities
    assert "MPOB_009" in datasets[1].identities


def test_the_source_record_names_the_six_590_nm_files_only():
    record = json.loads((INPUTS / "sources.json").read_text())
    assert set(record["inputs"]) == FILES
    assert len(FILES) == 6 and all(name.rsplit(".", 1)[0].endswith("_590") for name in FILES)
    assert not RETIRED.search(json.dumps(record))
    for name, pin in record["inputs"].items():
        path = INPUTS / "inputs" / name
        assert _sha(path) == pin["sha256"] and path.stat().st_size == pin["size_bytes"], name


@pytest.mark.skipif(not _is_a_git_checkout(), reason="the receipt records a Git revision")
def test_a_run_needs_only_the_files_the_source_record_names(tmp_path):
    """A copy that holds the six listed inputs and nothing else gives every output (#1805)."""
    source = tmp_path / "source"
    (source / "inputs").mkdir(parents=True)
    shutil.copy(INPUTS / "sources.json", source / "sources.json")
    for name in FILES:
        shutil.copy(INPUTS / "inputs" / name, source / "inputs" / name)
    assert sorted(path.name for path in (source / "inputs").iterdir()) == sorted(FILES)
    output = tmp_path / "result"
    receipt = run(source, output, iterations=20, seed=0)
    assert receipt["datasets"] == POPULATIONS
    assert sorted(path.name for path in output.iterdir()) == [
        "REPORT.md", "RUN_METADATA.json", "metrics.tsv", "paired_differences.tsv", "summary.json"]
    # The receipt lists the checkout's uncommitted paths, which are not part of the result.
    written = json.loads((output / "RUN_METADATA.json").read_text())
    (output / "RUN_METADATA.json").write_text(json.dumps({**written, "git_status": []}))
    for path in output.iterdir():
        assert not RETIRED.search(path.read_text()), path.name


def test_a_source_record_that_lists_another_file_is_refused(tmp_path):
    source = tmp_path / "source"
    shutil.copytree(INPUTS, source, ignore=shutil.ignore_patterns("results"))
    record = json.loads((source / "sources.json").read_text())
    record["inputs"]["another_590.csv"] = {"sha256": "0" * 64, "size_bytes": 1}
    (source / "sources.json").write_text(json.dumps(record))
    with pytest.raises(ValueError, match="Unsupported or incomplete source inventory"):
        load_datasets(source)


def test_hash_mismatch_refuses_before_output(tmp_path):
    source = tmp_path / "source"
    shutil.copytree(INPUTS, source)
    path = source / "inputs/benchmark_predictions_590.tsv"
    path.write_bytes(path.read_bytes() + b"\n")
    output = tmp_path / "result"
    with pytest.raises(ValueError, match="SHA256"):
        run(source, output, iterations=100, seed=0)
    assert not output.exists()


def test_rehashed_inconsistent_archive_is_not_silently_accepted(tmp_path):
    source = tmp_path / "source"
    shutil.copytree(INPUTS, source)
    name = "benchmark_results_590.tsv"
    path = source / "inputs" / name
    contents = path.read_bytes().replace(b"0.6075", b"0.9075")
    path.write_bytes(contents)
    contract = json.loads((source / "sources.json").read_text())
    contract["inputs"][name]["sha256"] = hashlib.sha256(contents).hexdigest()
    metadata_path = source / "inputs/benchmark_metadata_590.json"
    metadata = json.loads(metadata_path.read_text())
    metadata["archived_tsv_sha256"] = hashlib.sha256(contents).hexdigest()
    metadata_bytes = json.dumps(metadata).encode()
    metadata_path.write_bytes(metadata_bytes)
    contract["inputs"][metadata_path.name]["sha256"] = hashlib.sha256(metadata_bytes).hexdigest()
    contract["inputs"][metadata_path.name]["size_bytes"] = len(metadata_bytes)
    (source / "sources.json").write_text(json.dumps(contract))
    with pytest.raises(ValueError, match="archived.*R2"):
        load_datasets(source)


def test_table_parser_refuses_duplicate_headers_and_ragged_rows():
    for content in (b"condition\tcondition\na\tb\n", b"a\tb\n1\n"):
        with pytest.raises(ValueError):
            read_table(content, "\t")


# The run writes a receipt that records the Git revision. A tree with no Git history (an
# unpacked release) cannot make one, so the test of a full run is skipped there (#1805).
@pytest.mark.skipif(not _is_a_git_checkout(), reason="the receipt records a Git revision")
def test_new_output_and_receipt_preserve_sources(tmp_path):
    before = {p: p.read_bytes() for p in INPUTS.rglob("*") if p.is_file()}
    output = tmp_path / "result"
    receipt = run(INPUTS, output, iterations=100, seed=0, selected="benchmark_590")
    assert receipt["model_fitting_performed"] is False
    assert receipt["settings"]["seed"] == 0
    assert receipt["datasets"] == ["benchmark_590"]
    for name, digest in receipt["outputs"].items():
        assert hashlib.sha256((output / name).read_bytes()).hexdigest() == digest
    scores = json.loads((output / "summary.json").read_text())
    gp = next(row for row in scores["metrics"] if row["model"] == "GaussianProcess")
    # Independently summed scalar residuals from the retained six-decimal table.
    assert gp["rmse"] == pytest.approx(0.5680255975538301, abs=1e-12)
    assert gp["precision_at_k"] == 1.0
    assert "paired_differences" in scores
    assert before == {p: p.read_bytes() for p in before}
    existing = {p.name: p.read_bytes() for p in output.iterdir()}
    with pytest.raises(FileExistsError):
        run(INPUTS, output, iterations=100, seed=0)
    assert existing == {p.name: p.read_bytes() for p in output.iterdir()}


def test_dangling_output_symlink_is_preserved(tmp_path):
    output = tmp_path / "existing-link"
    output.symlink_to(tmp_path / "missing")
    with pytest.raises(FileExistsError):
        run(INPUTS, output, iterations=100, seed=0)
    assert output.is_symlink()
    assert not (tmp_path / "missing").exists()


def test_surface_skill_is_not_conventional_r_squared():
    datasets, _ = load_datasets(INPUTS)
    surface = datasets[1]
    y = surface.y
    pred = surface.predictions["RBF"]
    baseline = surface.predictions["FoldMean"]
    conventional = 1 - np.sum((y - pred) ** 2) / np.sum((y - y.mean()) ** 2)
    skill = 1 - np.sum((y - pred) ** 2) / np.sum((y - baseline) ** 2)
    assert skill == pytest.approx(0.6452984589)
    assert conventional != pytest.approx(skill)


# --- the recorded results ----------------------------------------------------------------


def test_the_recorded_results_are_what_the_receipt_describes():
    receipt = json.loads((RESULTS / "RUN_METADATA.json").read_text())
    assert receipt["datasets"] == POPULATIONS
    assert (receipt["settings"]["iterations"], receipt["settings"]["seed"]) == (2000, 0)
    assert sorted(receipt["outputs"]) == [
        "REPORT.md", "metrics.tsv", "paired_differences.tsv", "summary.json"]
    for name, digest in receipt["outputs"].items():
        assert _sha(RESULTS / name) == digest, name
    assert _sha(REPO_ROOT / SCRIPT) == receipt["code_sha256"][SCRIPT], "rerun after a change"
    assert receipt["source_verification"]["sources_sha256"] == _sha(INPUTS / "sources.json")
    assert receipt["source_verification"]["inputs"] == json.loads(
        (INPUTS / "sources.json").read_text())["inputs"]
    for name in receipt["code_sha256"]:
        assert (REPO_ROOT / name).is_file(), name


def test_the_receipt_was_made_with_a_relative_command_on_a_clean_checkout():
    receipt = json.loads((RESULTS / "RUN_METADATA.json").read_text())
    assert receipt["git_status"] == []
    assert not any(str(part).startswith("/") for part in receipt["command"]), receipt["command"]
    assert receipt["model_fitting_performed"] is False


@pytest.mark.parametrize("name", ["REPORT.md", "RUN_METADATA.json", "metrics.tsv",
                                  "paired_differences.tsv", "summary.json"])
def test_the_recorded_results_hold_no_art_population(name):
    """#1805: the supplement was regenerated without its ART rows."""
    assert not RETIRED.search((RESULTS / name).read_text())


def test_the_recorded_tables_hold_the_five_populations():
    with (RESULTS / "metrics.tsv").open(newline="") as handle:
        metrics = list(csv.DictReader(handle, delimiter="\t"))
    assert [row["dataset"] for row in metrics] == (
        ["benchmark_590"] * 4 + [name for name in POPULATIONS[1:] for _ in range(2)])
    with (RESULTS / "paired_differences.tsv").open(newline="") as handle:
        differences = list(csv.DictReader(handle, delimiter="\t"))
    assert len(differences) == 12 + 4 * 2
    assert {row["dataset"] for row in differences} == set(POPULATIONS)


def test_a_fresh_summary_gives_the_recorded_numbers():
    """To 1e-9, not bit for bit: a numerical library update may change the last digits."""
    datasets, _ = load_datasets(INPUTS)
    fresh = summarize(datasets, iterations=2000, seed=0)
    recorded = json.loads((RESULTS / "summary.json").read_text())
    assert [(row["dataset"], row["model"]) for row in fresh["metrics"]] == [
        (row["dataset"], row["model"]) for row in recorded["metrics"]]
    for new, old in zip(fresh["metrics"], recorded["metrics"]):
        for key in ("rmse", "mae", "r2", "fold_mean_skill", "rmse_ci95", "mae_ci95"):
            assert new[key] == pytest.approx(old[key], abs=1e-9), (new["model"], key)
    assert len(fresh["paired_differences"]) == len(recorded["paired_differences"])
    for new, old in zip(fresh["paired_differences"], recorded["paired_differences"]):
        assert [new[key] for key in ("dataset", "first", "second", "metric")] == [
            old[key] for key in ("dataset", "first", "second", "metric")]
        assert new["point"] == pytest.approx(old["point"], abs=1e-9)
        assert new["ci95"] == pytest.approx(old["ci95"], abs=1e-9)
