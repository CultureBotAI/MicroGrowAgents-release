"""#1787: the held-out error of the delivered 590 nm ART run.

The 590 nm files sit in their own folder with their own script and results. The method and
the settings are those of the benchmark supplement: errors pooled over held-out wells,
intervals from 2,000 resamples of whole designs, seed 0.

#1805: the factor check takes the 590 nm condition table of the benchmark supplement as its
reference, so the script reads no file of another ART run.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
from pathlib import Path

import numpy as np
import pytest

from scripts import summarize_art_590_prediction_errors as art590

REPO_ROOT = Path(__file__).resolve().parents[1]
FOLDER = REPO_ROOT / "provenance/art_590_prediction_errors"
EXISTING = REPO_ROOT / "provenance/prediction_error_supplement"
CONDITION_TABLE = "surface_raw_conditions_590.tsv"
#: The files of the benchmark supplement this script reads.
READ_FROM_EXISTING = ("benchmark_predictions_590.tsv", CONDITION_TABLE)
#: "740" as a wavelength or in a name, not as digits inside a number or a hash.
NAMES_740 = re.compile(r"(?<![0-9a-fA-F.])740(?![0-9a-fA-F])")


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _copy(tmp_path: Path) -> Path:
    target = tmp_path / "art_590"
    (target / "inputs").mkdir(parents=True)
    (target / "sources.json").write_bytes((FOLDER / "sources.json").read_bytes())
    for name in art590.FILES:
        (target / "inputs" / name).write_bytes((FOLDER / "inputs" / name).read_bytes())
    return target


def _rewrite(folder: Path, name: str, change) -> None:
    """Change one input and re-pin it, so that only the content check can object."""
    path = folder / "inputs" / name
    with path.open(newline="") as handle:
        rows = list(csv.reader(handle))
    change(rows)
    with path.open("w", newline="") as handle:
        csv.writer(handle, lineterminator="\n").writerows(rows)
    record = json.loads((folder / "sources.json").read_text())
    record["inputs"][name].update(sha256=_sha(path), size_bytes=path.stat().st_size)
    (folder / "sources.json").write_text(json.dumps(record))


def _existing_copy(tmp_path: Path) -> Path:
    """The benchmark supplement's source record and the two files this script reads."""
    existing = tmp_path / "existing"
    (existing / "inputs").mkdir(parents=True)
    (existing / "sources.json").write_bytes((EXISTING / "sources.json").read_bytes())
    for name in READ_FROM_EXISTING:
        (existing / "inputs" / name).write_bytes((EXISTING / "inputs" / name).read_bytes())
    return existing


def _rewrite_condition_table(existing: Path, change) -> None:
    """Change the condition table and re-pin it, so that only the content check can object."""
    path = existing / "inputs" / CONDITION_TABLE
    with path.open(newline="") as handle:
        rows = list(csv.reader(handle, delimiter="\t"))
    change(rows)
    with path.open("w", newline="") as handle:
        csv.writer(handle, delimiter="\t", lineterminator="\n").writerows(rows)
    record = json.loads((existing / "sources.json").read_text())
    record["inputs"][CONDITION_TABLE].update(sha256=_sha(path), size_bytes=path.stat().st_size)
    (existing / "sources.json").write_text(json.dumps(record))


def _is_a_git_checkout() -> bool:
    import subprocess

    done = subprocess.run(["git", "-C", str(REPO_ROOT), "rev-parse", "HEAD"],
                          capture_output=True, check=False)
    return done.returncode == 0


# --- the inputs --------------------------------------------------------------------------


def test_the_inputs_are_the_recorded_bytes() -> None:
    record = json.loads((FOLDER / "sources.json").read_text())
    assert set(record["inputs"]) == art590.FILES
    for name, pin in record["inputs"].items():
        path = FOLDER / "inputs" / name
        assert _sha(path) == pin["sha256"] and path.stat().st_size == pin["size_bytes"], name
    assert record["issue"] == "#1787"


TRACKED = ("sources.json", "README.md", "results/RUN_METADATA.json", "results/REPORT.md",
           "results/summary.json", "results/metrics.tsv", "results/condition_level.tsv")


SCRIPTS = ("scripts/summarize_art_590_prediction_errors.py",
           "scripts/adhoc/verify_art_590_delivery_1787.py")


def test_no_identity_of_the_delivered_archive_is_tracked() -> None:
    """The archive holds ART files that do not ship; its hashes and the source commit stay out.

    Every hexadecimal run of 40 characters or more in the folder's files and the two scripts
    must be the SHA-256 of a tracked file, or the receipt's own revision of this repository.
    """
    record = json.loads((FOLDER / "sources.json").read_text())
    assert not {"commit", "archive", "archive_git_blob", "archive_path"} & set(record["source"])
    receipt = json.loads((FOLDER / "results/RUN_METADATA.json").read_text())
    assert "source" not in receipt["source_verification"]
    allowed = {pin["sha256"] for pin in record["inputs"].values()}
    allowed |= set(receipt["code_sha256"].values()) | set(receipt["outputs"].values())
    allowed |= {receipt["git_revision"], receipt["source_verification"]["sources_sha256"],
                receipt["source_verification"]["reference_condition_table"]["sha256"],
                receipt["source_verification"]["benchmark_predictions"]["sha256"]}
    for path in [FOLDER / name for name in TRACKED] + [REPO_ROOT / name for name in SCRIPTS]:
        found = set(re.findall(r"\b[0-9a-f]{40,}\b", path.read_text()))
        assert found <= allowed, (path.name, len(found - allowed))


def test_the_receipt_pins_only_files_this_repository_tracks() -> None:
    receipt = json.loads((FOLDER / "results/RUN_METADATA.json").read_text())
    for name, digest in receipt["code_sha256"].items():
        assert (REPO_ROOT / name).is_file(), name
        if name.startswith("scripts/"):
            assert _sha(REPO_ROOT / name) == digest, name


@pytest.mark.parametrize("name", TRACKED)
def test_the_tracked_files_hold_no_link_address_or_home_path(name: str) -> None:
    text = (FOLDER / name).read_text()
    assert not re.findall(r"[\w.+-]+@[\w-]+\.\w+", text), "an address"
    assert "/Users/" not in text and "/home/" not in text, "a home path"
    links = re.findall(r"https?://[^\s)\"]+", text)
    assert all(link.startswith("https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/")
               for link in links), links


def test_the_receipt_was_made_with_a_relative_command_on_a_clean_checkout() -> None:
    receipt = json.loads((FOLDER / "results/RUN_METADATA.json").read_text())
    assert receipt["git_status"] == []
    assert not any(str(part).startswith("/") for part in receipt["command"]), receipt["command"]


def test_the_dataset_is_288_wells_of_69_designs_without_the_excluded_one() -> None:
    dataset, checks = art590.load(FOLDER)
    assert dataset.name == "art_590" and len(dataset.y) == 288
    assert len(set(dataset.groups)) == 69 and "MPOB_001" not in set(dataset.groups)
    assert len(dataset.predictions) == 16
    assert all(len(values) == 288 for values in dataset.predictions.values())
    assert max(checks["stated_metric_max_absolute_difference"].values()) < 1e-8


def test_the_factor_check_records_its_reference_its_unit_scale_and_what_it_found() -> None:
    """#1805: the reference is the 590 nm condition table, as its own supplement pins it."""
    _, checks = art590.load(FOLDER)
    pin = json.loads((EXISTING / "sources.json").read_text())["inputs"][CONDITION_TABLE]
    assert checks["reference_condition_table"] == {
        "path": f"provenance/prediction_error_supplement/inputs/{CONDITION_TABLE}",
        "sha256": pin["sha256"], "size_bytes": pin["size_bytes"]}
    assert checks["factor_values_that_differ_from_the_condition_table"] == 0
    assert checks["conditions_of_the_table_absent_here"] == ["MPOB_001"]
    scale = checks["factor_unit_scale"]
    assert scale["art_value_times_scale_equals_table_value"] == {"CoCl2": 1000.0, "PQQ": 1000.0}
    assert scale["relative_tolerance"] <= 1e-9
    assert scale["columns_compared_as_written"] == ["Phosphates", "NH4SO4", "Succinate", "Methanol"]
    assert not NAMES_740.search(json.dumps(checks)), "no key or value names another run"


def test_the_four_unscaled_factors_equal_the_condition_tables_exactly() -> None:
    """Measured here from the two tracked tables, not taken from the script."""
    with (FOLDER / "inputs/art_training_590.csv").open(newline="") as handle:
        wells = list(csv.DictReader(handle))
    with (EXISTING / "inputs" / CONDITION_TABLE).open(newline="") as handle:
        table = {row["condition"]: row for row in csv.DictReader(handle, delimiter="\t")}
    assert len(table) == 70 and len(wells) == 288
    designs = {row["Line Name"].rsplit("-r", 1)[0] for row in wells}
    assert sorted(set(table) - designs) == ["MPOB_001"] and designs < set(table)
    for row in wells:
        reference = table[row["Line Name"].rsplit("-r", 1)[0]]
        for factor in ("Phosphates", "NH4SO4", "Succinate", "Methanol"):
            assert float(row[factor]) == float(reference[factor]), (row["Line Name"], factor)
        for factor in ("CoCl2", "PQQ"):
            assert float(row[factor]) * 1000 == pytest.approx(float(reference[factor]), rel=1e-12)
            assert float(row[factor]) != float(reference[factor]), "the units do differ"


def test_changed_input_bytes_are_refused(tmp_path: Path) -> None:
    folder = _copy(tmp_path)
    path = folder / "inputs" / "art_training_590.csv"
    path.write_bytes(path.read_bytes().replace(b"MPOB_002-r1", b"MPOB_002-r9"))
    with pytest.raises(ValueError, match="SHA256/size mismatch"):
        art590.load(folder)


def test_a_table_that_holds_the_excluded_design_is_refused(tmp_path: Path) -> None:
    folder = _copy(tmp_path)

    def rename(rows: list[list[str]]) -> None:
        for row in rows[1:5]:
            row[0] = row[0].replace("MPOB_002", "MPOB_001")

    _rewrite(folder, "art_training_590.csv", rename)
    with pytest.raises(ValueError, match="replicate/group inventory"):
        art590.load(folder)


def test_a_factor_value_that_differs_from_the_condition_table_is_refused(tmp_path: Path) -> None:
    folder = _copy(tmp_path)
    _rewrite(folder, "art_training_590.csv", lambda rows: rows[1].__setitem__(1, "9.9"))
    with pytest.raises(ValueError, match="1 factor values differ from the 590 nm condition table"):
        art590.load(folder)


@pytest.mark.parametrize("factor", ["Phosphates", "NH4SO4", "Succinate", "Methanol"])
def test_an_unscaled_factor_has_no_tolerance(tmp_path: Path, factor: str) -> None:
    """The four columns in the same unit are compared as numbers: the next float differs."""
    folder = _copy(tmp_path)

    def nudge(rows: list[list[str]]) -> None:
        column = rows[0].index(factor)
        rows[1][column] = repr(float(np.nextafter(float(rows[1][column]), np.inf)))

    _rewrite(folder, "art_training_590.csv", nudge)
    with pytest.raises(ValueError, match="1 factor values differ"):
        art590.load(folder)


@pytest.mark.parametrize("factor", ["CoCl2", "PQQ"])
@pytest.mark.parametrize("relative_change", [1e-6, -1e-6, 1e-9])
def test_a_scaled_factor_that_is_off_by_a_small_fraction_is_refused(
    tmp_path: Path, factor: str, relative_change: float
) -> None:
    folder = _copy(tmp_path)

    def nudge(rows: list[list[str]]) -> None:
        column = rows[0].index(factor)
        rows[1][column] = repr(float(rows[1][column]) * (1 + relative_change))

    _rewrite(folder, "art_training_590.csv", nudge)
    with pytest.raises(ValueError, match="1 factor values differ"):
        art590.load(folder)


@pytest.mark.parametrize("factor", ["CoCl2", "PQQ"])
def test_a_scaled_factor_given_in_the_tables_unit_is_refused(tmp_path: Path, factor: str) -> None:
    """The value of the condition table, copied without the unit change, is a difference."""
    folder = _copy(tmp_path)
    with (EXISTING / "inputs" / CONDITION_TABLE).open(newline="") as handle:
        table = {row["condition"]: row for row in csv.DictReader(handle, delimiter="\t")}

    def copy_unscaled(rows: list[list[str]]) -> None:
        column = rows[0].index(factor)
        for row in rows[1:]:
            row[column] = table[row[0].rsplit("-r", 1)[0]][factor]

    _rewrite(folder, "art_training_590.csv", copy_unscaled)
    with pytest.raises(ValueError, match="288 factor values differ"):
        art590.load(folder)


def test_a_changed_value_in_the_condition_table_is_refused(tmp_path: Path, monkeypatch) -> None:
    """A re-pinned table with another recipe for one design: its four wells differ."""
    existing = _existing_copy(tmp_path)

    def change(rows: list[list[str]]) -> None:
        row = next(row for row in rows if row[0] == "MPOB_002")
        row[rows[0].index("Methanol")] = "1.5"

    _rewrite_condition_table(existing, change)
    monkeypatch.setattr(art590, "EXISTING", existing)
    with pytest.raises(ValueError, match="4 factor values differ from the 590 nm condition table"):
        art590.load(FOLDER)


def test_a_well_whose_design_is_not_in_the_condition_table_is_refused(
    tmp_path: Path, monkeypatch
) -> None:
    existing = _existing_copy(tmp_path)

    def drop(rows: list[list[str]]) -> None:
        del rows[next(i for i, row in enumerate(rows) if row[0] == "MPOB_002")]

    _rewrite_condition_table(existing, drop)
    monkeypatch.setattr(art590, "EXISTING", existing)
    with pytest.raises(ValueError, match="1 designs are not in the 590 nm condition table"):
        art590.load(FOLDER)


def test_a_condition_table_with_another_absent_condition_is_refused(
    tmp_path: Path, monkeypatch
) -> None:
    """The table's conditions absent here must be the excluded design and nothing else."""
    existing = _existing_copy(tmp_path)

    def rename(rows: list[list[str]]) -> None:
        next(row for row in rows if row[0] == "MPOB_001")[0] = "MPOB_070"

    _rewrite_condition_table(existing, rename)
    monkeypatch.setattr(art590, "EXISTING", existing)
    with pytest.raises(ValueError, match="conditions of the 590 nm condition table absent"):
        art590.load(FOLDER)


def test_a_design_whose_well_count_is_not_the_condition_tables_is_refused(
    tmp_path: Path, monkeypatch
) -> None:
    existing = _existing_copy(tmp_path)

    def change(rows: list[list[str]]) -> None:
        next(row for row in rows if row[0] == "MPOB_002")[rows[0].index("n_wells")] = "3"

    _rewrite_condition_table(existing, change)
    monkeypatch.setattr(art590, "EXISTING", existing)
    with pytest.raises(ValueError, match="1 designs have a number of wells other than"):
        art590.load(FOLDER)


def test_line_names_moved_to_other_rows_are_refused(tmp_path: Path) -> None:
    """Same names, same counts, other rows: the groups would no longer be the scored wells."""
    folder = _copy(tmp_path)

    def swap(rows: list[list[str]]) -> None:
        first = next(i for i, row in enumerate(rows) if row[0].startswith("MPOB_002-"))
        second = next(i for i, row in enumerate(rows) if row[0].startswith("MPOB_003-"))
        rows[first][0], rows[second][0] = rows[second][0], rows[first][0]
        # keep each row's factors with its name, so that only the response is misplaced
        rows[first][1:7], rows[second][1:7] = rows[second][1:7], rows[first][1:7]

    _rewrite(folder, "art_training_590.csv", swap)
    with pytest.raises(ValueError, match="more than one held-out prediction"):
        art590.load(folder)


def test_exchanging_two_designs_names_is_refused_by_the_factor_check(tmp_path: Path) -> None:
    """The one-prediction check ties the grouping, not which design is which. The factor
    columns catch names exchanged alone, because a design's name and its recipe are compared
    with the 590 nm condition table. Two whole rows exchanged, names and factors together,
    are the same table in another order and are not an error."""
    folder = _copy(tmp_path)

    def exchange(rows: list[list[str]]) -> None:
        swap = {"MPOB_002": "MPOB_003", "MPOB_003": "MPOB_002"}
        for row in rows[1:]:
            design, replicate = row[0].rsplit("-r", 1)
            if design in swap:
                row[0] = f"{swap[design]}-r{replicate}"

    _rewrite(folder, "art_training_590.csv", exchange)
    with pytest.raises(ValueError, match="factor values differ"):
        art590.load(folder)


@pytest.mark.parametrize("label", ["-r9", "-r01", "-r0", "-rx", ""])
def test_a_well_that_is_not_a_numbered_replicate_of_its_design_is_refused(
    tmp_path: Path, label: str
) -> None:
    """The condition table has no wells, so the well names are checked on their own: the
    replicates of a design are r1 to r4 (r1 to r16 for the control), each once."""
    folder = _copy(tmp_path)
    _rewrite(folder, "art_training_590.csv",
             lambda rows: rows[1].__setitem__(0, rows[1][0].replace("-r1", label)))
    with pytest.raises(ValueError, match="1 designs have replicates not numbered"):
        art590.load(folder)


def test_a_duplicated_well_is_refused(tmp_path: Path) -> None:
    folder = _copy(tmp_path)
    _rewrite(folder, "art_training_590.csv",
             lambda rows: rows[2].__setitem__(0, rows[1][0]))
    with pytest.raises(ValueError):
        art590.load(folder)


def test_a_missing_model_is_refused(tmp_path: Path) -> None:
    folder = _copy(tmp_path)
    _rewrite(folder, "art_cv_590.csv", lambda rows: rows.pop())
    with pytest.raises(ValueError, match="model inventory"):
        art590.load(folder)


def test_the_condition_table_is_used_only_as_its_own_supplement_pins_it(
    tmp_path: Path, monkeypatch
) -> None:
    existing = _existing_copy(tmp_path)
    path = existing / "inputs" / CONDITION_TABLE
    path.write_bytes(path.read_bytes().replace(b"MPOB_002", b"MPOB_902"))
    monkeypatch.setattr(art590, "EXISTING", existing)
    with pytest.raises(ValueError, match=f"SHA256/size mismatch: {CONDITION_TABLE}"):
        art590.load(FOLDER)


def test_a_condition_table_of_another_size_is_refused(tmp_path: Path, monkeypatch) -> None:
    existing = _existing_copy(tmp_path)
    record = json.loads((existing / "sources.json").read_text())
    record["inputs"][CONDITION_TABLE]["size_bytes"] += 1
    (existing / "sources.json").write_text(json.dumps(record))
    monkeypatch.setattr(art590, "EXISTING", existing)
    with pytest.raises(ValueError, match=f"SHA256/size mismatch: {CONDITION_TABLE}"):
        art590.load(FOLDER)


@pytest.mark.skipif(not _is_a_git_checkout(), reason="the receipt records a Git revision")
def test_a_run_reads_two_files_of_the_benchmark_supplement_and_no_other(
    tmp_path: Path, monkeypatch
) -> None:
    """#1805: a tree without any file of another ART run gives every output."""
    existing = _existing_copy(tmp_path)
    assert sorted(path.name for path in (existing / "inputs").iterdir()) == sorted(READ_FROM_EXISTING)
    monkeypatch.setattr(art590, "EXISTING", existing)
    receipt = art590.run(_copy(tmp_path), tmp_path / "out", iterations=20, seed=0)
    assert sorted(receipt["outputs"]) == ["REPORT.md", "condition_level.tsv", "metrics.tsv",
                                         "summary.json"]


def test_a_stated_metric_that_does_not_follow_from_the_predictions_is_refused(
    tmp_path: Path,
) -> None:
    folder = _copy(tmp_path)

    def change(rows: list[list[str]]) -> None:
        column = rows[0].index("$R^2$")
        rows[1][column] = "0.9"

    _rewrite(folder, "art_cv_590.csv", change)
    with pytest.raises(ValueError, match="R\\^2"):
        art590.load(folder)


def test_a_prediction_array_of_the_wrong_length_is_refused(tmp_path: Path) -> None:
    folder = _copy(tmp_path)

    def change(rows: list[list[str]]) -> None:
        column = rows[0].index("Predictions")
        rows[1][column] = "[" + " ".join(rows[1][column].strip()[1:-1].split()[:-1]) + "]"

    _rewrite(folder, "art_cv_590.csv", change)
    with pytest.raises(ValueError, match="predictions for 288 wells"):
        art590.load(folder)


def test_an_unsupported_source_record_is_refused(tmp_path: Path) -> None:
    folder = _copy(tmp_path)
    record = json.loads((folder / "sources.json").read_text())
    record["schema_version"] = 2
    (folder / "sources.json").write_text(json.dumps(record))
    with pytest.raises(ValueError, match="Unsupported or incomplete source inventory"):
        art590.load(folder)


def test_a_source_record_that_lists_another_file_is_refused(tmp_path: Path) -> None:
    folder = _copy(tmp_path)
    record = json.loads((folder / "sources.json").read_text())
    record["inputs"]["art_model_590.cpkl"] = {"sha256": "0" * 64, "size_bytes": 1}
    (folder / "sources.json").write_text(json.dumps(record))
    with pytest.raises(ValueError, match="Unsupported or incomplete source inventory"):
        art590.load(folder)


def test_a_malformed_prediction_array_is_refused(tmp_path: Path) -> None:
    folder = _copy(tmp_path)

    def change(rows: list[list[str]]) -> None:
        column = rows[0].index("Predictions")
        rows[1][column] = rows[1][column].strip()[1:]

    _rewrite(folder, "art_cv_590.csv", change)
    with pytest.raises(ValueError, match="Malformed ART prediction array"):
        art590.load(folder)


def test_a_design_with_a_wrong_number_of_wells_is_refused(tmp_path: Path) -> None:
    folder = _copy(tmp_path)

    def drop(rows: list[list[str]]) -> None:
        del rows[next(i for i, row in enumerate(rows) if row[0] == "MPOB_002-r4")]

    _rewrite(folder, "art_training_590.csv", drop)
    with pytest.raises(ValueError, match="replicate/group inventory"):
        art590.load(folder)


def test_a_response_that_is_not_a_finite_number_is_refused(tmp_path: Path) -> None:
    folder = _copy(tmp_path)

    def change(rows: list[list[str]]) -> None:
        rows[1][rows[0].index("AUC_590")] = "nan"

    _rewrite(folder, "art_training_590.csv", change)
    with pytest.raises(ValueError, match="Nonfinite column: AUC_590"):
        art590.load(folder)


@pytest.mark.skipif(not _is_a_git_checkout(), reason="the receipt records a Git revision")
def test_the_command_line_writes_into_a_new_folder(tmp_path: Path, monkeypatch, capsys) -> None:
    out = tmp_path / "from-main"
    monkeypatch.setattr("sys.argv", ["summarize_art_590_prediction_errors.py", "--output-dir",
                                     str(out), "--iterations", "10", "--seed", "0"])
    art590.main()
    assert "wrote 4 outputs" in capsys.readouterr().out, "the four the receipt names"
    assert (out / "RUN_METADATA.json").is_file() and (out / "condition_level.tsv").is_file()


# --- the summary -------------------------------------------------------------------------


def test_the_ensemble_score_is_the_recalculated_one() -> None:
    dataset, _ = art590.load(FOLDER)
    summary = art590.summarize(dataset, iterations=200, seed=0)
    row = next(r for r in summary["metrics"] if r["model"] == "Ensemble Model (L1)")
    assert row["r2"] == pytest.approx(0.616449, abs=1e-6)
    assert row["rmse"] == pytest.approx(0.560216, abs=1e-6)
    assert row["mae"] == pytest.approx(0.395737, abs=1e-6)
    assert row["rmse_ci95"][0] < row["rmse"] < row["rmse_ci95"][1]
    assert row["spearman"] is None and row["precision_at_k"] is None


def test_art_adds_no_paired_comparison_and_reports_its_coverage() -> None:
    dataset, _ = art590.load(FOLDER)
    summary = art590.summarize(dataset, iterations=50, seed=0)
    assert summary["paired_differences"] == []
    assert summary["coverage"] == [{
        "dataset": "art_590", "n": 288, "groups": 69,
        "units": "delivered AUC_590 units (net of the first read, 48 h)",
        "excluded_identities": ["MPOB_001"],
    }]
    assert len(summary["metrics"]) == 16


def test_the_summary_is_the_same_for_the_same_seed() -> None:
    dataset, _ = art590.load(FOLDER)
    first = art590.summarize(dataset, iterations=50, seed=0)
    assert first == art590.summarize(dataset, iterations=50, seed=0)
    assert first != art590.summarize(dataset, iterations=50, seed=1)


# --- beside the 590 nm benchmark, on condition means -------------------------------------


def _block(iterations: int = 200, seed: int = 0) -> dict:
    dataset, _ = art590.load(FOLDER)
    benchmark, _ = art590.load_benchmark()
    return art590.condition_level(dataset, benchmark, iterations, seed)


def test_the_comparison_is_on_the_69_conditions_both_have() -> None:
    """Owner decision of 2026-11-24 (#1787): condition level, the shared conditions only."""
    block = _block()
    assert block["n"] == 69
    assert block["conditions_scored_by_the_benchmark_and_absent_from_art"] == ["MPOB_001"]
    assert [row["model"] for row in block["metrics"]] == [
        "ART ensemble", "Random forest", "Gradient boosting", "Gaussian process"]
    assert all(row["n"] == 69 for row in block["metrics"])
    assert block["target_max_absolute_difference_from_art_well_means"] < 1e-3


def test_the_condition_level_scores_are_the_recalculated_ones() -> None:
    rows = {row["model"]: row for row in _block()["metrics"]}
    art = rows["ART ensemble"]
    assert art["r2"] == pytest.approx(0.665, abs=2e-3)
    assert art["rmse"] == pytest.approx(0.517, abs=2e-3)
    assert art["mae"] == pytest.approx(0.337, abs=2e-3)
    assert rows["Gaussian process"]["r2"] == pytest.approx(0.591, abs=2e-3)
    assert rows["Gradient boosting"]["r2"] == pytest.approx(0.570, abs=2e-3)
    assert rows["Random forest"]["r2"] == pytest.approx(0.487, abs=2e-3)
    for row in rows.values():
        assert row["rmse_ci95"][0] < row["rmse"] < row["rmse_ci95"][1]
        assert row["spearman"] is not None
        assert "precision_at_k" not in row, "no top-k column beside a comparison with no winner"


def test_art_is_scored_on_one_prediction_and_the_mean_of_a_designs_wells() -> None:
    dataset, _ = art590.load(FOLDER)
    benchmark, _ = art590.load_benchmark()
    block = art590.condition_level(dataset, benchmark, 50, 0)
    ensemble = dataset.predictions["Ensemble Model (L1)"]
    shared = sorted(set(dataset.groups) & set(benchmark))
    held = np.array([next(p for g, p in zip(dataset.groups, ensemble) if g == name)
                     for name in shared])
    observed = np.array([benchmark[name]["observed"] for name in shared])
    art = block["metrics"][0]
    assert art["rmse"] == pytest.approx(float(np.sqrt(np.mean((observed - held) ** 2))), abs=1e-12)
    means = np.array([np.mean([y for g, y in zip(dataset.groups, dataset.y) if g == name])
                      for name in shared])
    assert float(np.max(np.abs(means - observed))) == pytest.approx(
        block["target_max_absolute_difference_from_art_well_means"], abs=1e-12)


def test_the_differences_are_art_minus_each_benchmark_model() -> None:
    block = _block()
    rows = {row["model"]: row for row in block["metrics"]}
    assert [(d["model"], d["error"]) for d in block["differences"]] == [
        (model, error) for model in ("Random forest", "Gradient boosting", "Gaussian process")
        for error in ("rmse", "mae")]
    for difference in block["differences"]:
        expected = rows["ART ensemble"][difference["error"]] - rows[difference["model"]][difference["error"]]
        assert difference["art_minus_model"] == pytest.approx(expected, abs=1e-12)
        low, high = difference["ci95"]
        assert low < high
        assert difference["interval_includes_zero"] is (low <= 0.0 <= high)
        basic = difference["ci95_basic"]
        assert basic == pytest.approx([2 * expected - high, 2 * expected - low], abs=1e-12)
        assert difference["basic_interval_includes_zero"] is (basic[0] <= 0.0 <= basic[1])


def _synthetic(shift: float) -> tuple:
    """ART's own data, with benchmark models that are ART's prediction plus ``shift``."""
    dataset, _ = art590.load(FOLDER)
    held: dict[str, float] = {}
    wells: dict[str, list[float]] = {}
    for group, y, p in zip(dataset.groups, dataset.y, dataset.predictions["Ensemble Model (L1)"]):
        held[group] = float(p)
        wells.setdefault(group, []).append(float(y))
    benchmark = {name: {"observed": float(np.mean(values)),
                        **{label: held[name] + shift * (1 + index)
                           for index, label in enumerate(art590.BENCHMARK_MODELS.values())}}
                 for name, values in wells.items()}
    return dataset, benchmark


def test_a_model_that_is_worse_everywhere_gives_intervals_that_exclude_zero() -> None:
    """The flag, the sign and the other branch of the report sentence, on a made-up case."""
    dataset, benchmark = _synthetic(shift=5.0)
    block = art590.condition_level(dataset, benchmark, 200, 0)
    assert all(d["art_minus_model"] < 0 for d in block["differences"])
    assert all(d["ci95"][1] < 0 and not d["interval_includes_zero"] for d in block["differences"])
    assert not any(d["basic_interval_includes_zero"] for d in block["differences"])
    summary = art590.summarize(dataset, 20, 0)
    summary["condition_level"] = block
    _, checks = art590.load(FOLDER)
    text = art590.report(summary, checks, 20, 0).decode()
    assert "6 of the 6 percentile intervals exclude zero: Random forest RMSE" in text
    assert "The two kinds of interval agree about zero for every comparison." in text
    assert "No claim is made that one model predicts better than another." in text


def test_the_differences_come_from_paired_resamples() -> None:
    """A model that equals ART plus a constant has an error difference that barely varies
    when both are scored on the same resampled conditions, and varies a lot when not."""
    dataset, benchmark = _synthetic(shift=0.01)
    block = art590.condition_level(dataset, benchmark, 400, 0)
    by_model = {row["model"]: row for row in block["metrics"]}
    for difference in block["differences"]:
        paired_width = difference["ci95"][1] - difference["ci95"][0]
        single = by_model["ART ensemble"][f"{difference['error']}_ci95"]
        assert paired_width < 0.25 * (single[1] - single[0]), difference


def test_the_intervals_are_the_central_95_percent_of_the_paired_draws() -> None:
    """The level, checked against draws made here with the same seed (#1809)."""
    from microgrowagents.analysis.prediction_error_summary import paired_error_bootstrap

    dataset, _ = art590.load(FOLDER)
    benchmark, _ = art590.load_benchmark()
    block = art590.condition_level(dataset, benchmark, 500, 3)
    shared = sorted(set(dataset.groups) & set(benchmark))
    held = {g: float(p) for g, p in zip(dataset.groups, dataset.predictions["Ensemble Model (L1)"])}
    observed = np.array([benchmark[name]["observed"] for name in shared])
    predictions = {"ART ensemble": np.array([held[name] for name in shared])}
    for label in art590.BENCHMARK_MODELS.values():
        predictions[label] = np.array([benchmark[name][label] for name in shared])
    draws = paired_error_bootstrap(observed, predictions, 500, 3)
    for difference in block["differences"]:
        spread = draws["ART ensemble"][difference["error"]] - draws[difference["model"]][difference["error"]]
        assert difference["ci95"] == pytest.approx(np.percentile(spread, [2.5, 97.5]).tolist(), abs=1e-12)
        outside = np.mean((spread < difference["ci95"][0]) | (spread > difference["ci95"][1]))
        assert 0.03 < outside < 0.07, "five percent of the draws lie outside"
    for row in block["metrics"]:
        own = draws[row["model"]]["rmse"]
        assert row["rmse_ci95"] == pytest.approx(np.percentile(own, [2.5, 97.5]).tolist(), abs=1e-12)


def test_every_model_is_scored_against_the_benchmarks_observed_means() -> None:
    dataset, _ = art590.load(FOLDER)
    benchmark, _ = art590.load_benchmark()
    block = art590.condition_level(dataset, benchmark, 50, 0)
    shared = sorted(set(dataset.groups) & set(benchmark))
    observed = np.array([benchmark[name]["observed"] for name in shared])
    for row in block["metrics"][1:]:
        predicted = np.array([benchmark[name][row["model"]] for name in shared])
        assert row["mae"] == pytest.approx(float(np.mean(np.abs(observed - predicted))), abs=1e-12)
        assert row["rmse"] == pytest.approx(float(np.sqrt(np.mean((observed - predicted) ** 2))), abs=1e-12)


def test_a_dataset_without_designs_is_refused() -> None:
    import dataclasses

    dataset, _ = art590.load(FOLDER)
    benchmark, _ = art590.load_benchmark()
    with pytest.raises(ValueError, match="names no design"):
        art590.condition_level(dataclasses.replace(dataset, groups=None), benchmark, 10, 0)


def test_the_condition_level_block_is_the_same_for_the_same_seed() -> None:
    assert _block(50, 0) == _block(50, 0)
    assert _block(50, 0)["differences"] != _block(50, 1)["differences"]


def test_the_benchmark_predictions_are_used_only_as_their_supplement_pins_them(
    tmp_path: Path, monkeypatch
) -> None:
    existing = _existing_copy(tmp_path)
    path = existing / "inputs/benchmark_predictions_590.tsv"
    path.write_bytes(path.read_bytes().replace(b"MPOB_008", b"MPOB_908"))
    monkeypatch.setattr(art590, "EXISTING", existing)
    with pytest.raises(ValueError, match="SHA256/size mismatch: benchmark_predictions_590.tsv"):
        art590.load_benchmark()


def test_a_benchmark_target_that_is_not_the_mean_of_arts_wells_is_refused(
    tmp_path: Path, monkeypatch
) -> None:
    """The two are compared only if they were scored against the same condition means."""
    existing = _existing_copy(tmp_path)
    path = existing / "inputs/benchmark_predictions_590.tsv"
    lines = path.read_text().splitlines()
    cells = lines[1].split("\t")
    cells[1] = f"{float(cells[1]) + 0.5:.6f}"
    lines[1] = "\t".join(cells)
    path.write_text("\n".join(lines) + "\n")
    record = json.loads((existing / "sources.json").read_text())
    record["inputs"]["benchmark_predictions_590.tsv"].update(
        sha256=_sha(path), size_bytes=path.stat().st_size)
    (existing / "sources.json").write_text(json.dumps(record))
    monkeypatch.setattr(art590, "EXISTING", existing)
    dataset, _ = art590.load(FOLDER)
    benchmark, _ = art590.load_benchmark()
    with pytest.raises(ValueError, match="condition means differ"):
        art590.condition_level(dataset, benchmark, 10, 0)


def _report(iterations: int = 50) -> str:
    dataset, checks = art590.load(FOLDER)
    benchmark, pin = art590.load_benchmark()
    summary = art590.summarize(dataset, iterations, 0)
    summary["condition_level"] = art590.condition_level(dataset, benchmark, iterations, 0)
    return art590.report(summary, {**checks, "benchmark_predictions": pin}, iterations, 0).decode()


def test_the_report_discloses_the_run_date_and_the_excluded_design() -> None:
    """Owner decision of 2026-11-24 (#1787): both are said wherever the score is reported."""
    text = _report()
    assert "2026-11-22 and 2026-11-23" in text
    assert "MPOB_001" in text and "left" in text
    # the benchmark models had the design in their training folds; ART did not
    assert "training folds" in text
    assert "owner's decision (#1787)" not in text, "the question is answered"
    assert "ART was fitted to wells" not in text, "not known: one row per well is what is known"


def test_the_report_gives_the_answer_about_nesting_and_what_is_not_checked() -> None:
    """#1836: the person who ran ART has answered; the report gives the answer, unchecked."""
    text = _report()
    flat = " ".join(text.split())
    assert "not known here" not in flat, "the question is answered"
    assert (
        "The person who ran ART states that it chose its models and its ensemble weights inside "
        "each partition, from that partition's training designs only"
    ) in flat
    assert "(gap:r2_art_590_run_not_held)" in flat
    assert "That is not checked here; if it did not, its held-out error is optimistic." in flat


def test_the_sources_record_the_terms_of_the_person_who_ran_it() -> None:
    """#1836: the terms of 2026-11-30 are recorded beside the inputs they cover."""
    licence = json.loads((FOLDER / "sources.json").read_text())["licence"]
    assert licence == {
        "terms": "CC BY 4.0",
        "stated_by": "agent:expert_naseem",
        "stated_on": "2026-11-30",
        "record": "provenance/deposit/operator_terms_2026-11-30.json",
        "group": "art_590_tables",
    }
    terms = json.loads((REPO_ROOT / licence["record"]).read_text())
    assert terms["licence"] == licence["terms"] and terms["stated_on"] == licence["stated_on"]
    (group,) = [g for g in terms["covered"] if g["group"] == licence["group"]]
    covered = {f["repository_path"] for f in group["files"]}
    record = json.loads((FOLDER / "sources.json").read_text())
    assert covered == {f"provenance/art_590_prediction_errors/inputs/{n}" for n in record["inputs"]}


def test_the_readme_no_longer_calls_the_report_stale() -> None:
    readme = " ".join((FOLDER / "README.md").read_text().split())
    assert "still says that this is not known here" not in readme
    assert "`sources.json` is unchanged" not in readme


def test_the_report_gives_the_comparison_and_claims_no_winner() -> None:
    text = _report()
    assert "## Beside the 590 nm benchmark, on condition means" in text
    for model in ("ART ensemble", "Random forest", "Gradient boosting", "Gaussian process"):
        assert f"| {model} |" in text
    assert "No claim is made that one model predicts better than another" in text
    assert not re.search(r"outperform|is the best|beats|better than the", text, re.I)
    assert "made in November 2026" in text


def test_the_report_says_nothing_of_another_art_run() -> None:
    """#1805: neither its score, its files nor its wavelength."""
    assert not NAMES_740.search(_report())
    assert "CoCl2 and PQQ" in _report(), "the unit change is said where the check is reported"


@pytest.mark.parametrize("name", [*TRACKED, SCRIPTS[0]])
def test_the_folder_and_its_script_say_nothing_of_another_art_run(name: str) -> None:
    path = REPO_ROOT / name if name.startswith("scripts/") else FOLDER / name
    assert not NAMES_740.search(path.read_text()), name


def test_the_readme_keeps_the_three_disclosures() -> None:
    """Owner decisions of 2026-11-24 (#1787): said wherever the 590 nm score is given."""
    text = " ".join((FOLDER / "README.md").read_text().split())
    assert "November 2026" in text and "2026-11-22 and 2026-11-23" in text
    assert "left design `MPOB_001` out" in text
    assert "no claim that one model predicts better than another" in text


def test_the_report_says_how_many_difference_intervals_exclude_zero() -> None:
    """And how near the nearest one comes, and whether the two kinds of interval agree."""
    recorded = (FOLDER / "results/REPORT.md").read_text()
    block = json.loads((FOLDER / "results/summary.json").read_text())["condition_level"]
    assert block["iterations"] == art590.CONDITION_DRAWS == 100_000
    assert all(d["interval_includes_zero"] for d in block["differences"])
    assert "All 6 percentile intervals include zero." in recorded
    split = [d for d in block["differences"]
             if d["interval_includes_zero"] != d["basic_interval_includes_zero"]]
    assert [(d["model"], d["error"]) for d in split] == [("Random forest", "rmse")]
    assert ("The two kinds of interval disagree about zero for Random forest RMSE, so for that "
            "comparison the answer depends on how the interval is formed.") in recorded
    nearest = re.search(r"nearest zero is Random forest RMSE: (\S+) from zero on a width of (\S+)\.",
                        recorded)
    assert nearest and 0.003 < float(nearest.group(1)) < 0.009
    assert "All intervals in this section come from 100000 resamples of conditions with seed 0." in recorded
    assert "Every interval includes zero" not in recorded, "the yes-or-no sentence is gone"


@pytest.mark.skipif(not _is_a_git_checkout(), reason="the receipt records a Git revision")
def test_a_run_writes_the_outputs_its_receipt_names(tmp_path: Path) -> None:
    out = tmp_path / "out"
    receipt = art590.run(FOLDER, out, iterations=20, seed=0)
    assert sorted(path.name for path in out.iterdir()) == [
        "REPORT.md", "RUN_METADATA.json", "condition_level.tsv", "metrics.tsv", "summary.json"]
    for name, digest in receipt["outputs"].items():
        assert _sha(out / name) == digest, name
    written = json.loads((out / "RUN_METADATA.json").read_text())
    assert written["source_verification"]["benchmark_predictions"]["sha256"] == json.loads(
        (EXISTING / "sources.json").read_text())["inputs"]["benchmark_predictions_590.tsv"]["sha256"]
    with (out / "condition_level.tsv").open(newline="") as handle:
        assert len(list(csv.DictReader(handle, delimiter="\t"))) == 4


# --- the recorded results ----------------------------------------------------------------


def test_the_recorded_results_are_what_the_receipt_describes() -> None:
    receipt = json.loads((FOLDER / "results/RUN_METADATA.json").read_text())
    assert (receipt["settings"]["iterations"], receipt["settings"]["seed"]) == (2000, 0)
    for name in ("metrics.tsv", "condition_level.tsv", "summary.json", "REPORT.md"):
        assert _sha(FOLDER / "results" / name) == receipt["outputs"][name], name
    script = "scripts/summarize_art_590_prediction_errors.py"
    assert _sha(REPO_ROOT / script) == receipt["code_sha256"][script], "rerun after a change"
    assert receipt["source_verification"]["sources_sha256"] == _sha(FOLDER / "sources.json")


def test_a_fresh_summary_gives_the_recorded_numbers() -> None:
    """To 1e-9, like the existing supplement's test: not bit for bit, which a numerical
    library update could change without changing the result. It needs no receipt, so it
    runs wherever the tests run, a tree without Git included."""
    dataset, _ = art590.load(FOLDER)
    fresh = art590.summarize(dataset, iterations=2000, seed=0)
    recorded = json.loads((FOLDER / "results/summary.json").read_text())
    assert fresh["coverage"] == recorded["coverage"]
    assert [row["model"] for row in fresh["metrics"]] == [row["model"] for row in recorded["metrics"]]
    for new, old in zip(fresh["metrics"], recorded["metrics"]):
        for key in ("rmse", "mae", "r2"):
            assert new[key] == pytest.approx(old[key], abs=1e-9), (new["model"], key)
        for key in ("rmse_ci95", "mae_ci95"):
            assert new[key] == pytest.approx(old[key], abs=1e-9), (new["model"], key)


def test_a_fresh_condition_level_block_gives_the_recorded_numbers() -> None:
    fresh = _block(art590.CONDITION_DRAWS, 0)
    recorded = json.loads((FOLDER / "results/summary.json").read_text())["condition_level"]
    assert fresh["n"] == recorded["n"]
    assert [row["model"] for row in fresh["metrics"]] == [row["model"] for row in recorded["metrics"]]
    for new, old in zip(fresh["metrics"], recorded["metrics"]):
        for key in ("rmse", "mae", "r2", "spearman"):
            assert new[key] == pytest.approx(old[key], abs=1e-9), (new["model"], key)
        for key in ("rmse_ci95", "mae_ci95"):
            assert new[key] == pytest.approx(old[key], abs=1e-9), (new["model"], key)
    for new, old in zip(fresh["differences"], recorded["differences"]):
        assert (new["model"], new["error"]) == (old["model"], old["error"])
        assert new["art_minus_model"] == pytest.approx(old["art_minus_model"], abs=1e-9)
        assert new["ci95"] == pytest.approx(old["ci95"], abs=1e-9)
        assert new["ci95_basic"] == pytest.approx(old["ci95_basic"], abs=1e-9)
        assert new["interval_includes_zero"] is old["interval_includes_zero"]
        assert new["basic_interval_includes_zero"] is old["basic_interval_includes_zero"]


def test_the_receipt_binds_the_inputs_and_says_nothing_was_fitted() -> None:
    receipt = json.loads((FOLDER / "results/RUN_METADATA.json").read_text())
    assert receipt["model_fitting_performed"] is False
    assert receipt["source_verification"]["inputs"] == json.loads(
        (FOLDER / "sources.json").read_text())["inputs"]
    assert receipt["source_verification"]["one_held_out_prediction_per_design"] is True


def test_an_existing_destination_is_refused(tmp_path: Path) -> None:
    out = tmp_path / "out"
    out.mkdir()
    with pytest.raises(FileExistsError):
        art590.run(FOLDER, out, iterations=10, seed=0)


def test_the_benchmark_supplements_receipt_describes_its_script_and_results() -> None:
    """This script imports that one, so a change to it shows in both receipts."""
    receipt = json.loads((EXISTING / "results/RUN_METADATA.json").read_text())
    script = "scripts/summarize_retained_prediction_errors.py"
    assert _sha(REPO_ROOT / script) == receipt["code_sha256"][script]
    for name, digest in receipt["outputs"].items():
        assert _sha(EXISTING / "results" / name) == digest, name
