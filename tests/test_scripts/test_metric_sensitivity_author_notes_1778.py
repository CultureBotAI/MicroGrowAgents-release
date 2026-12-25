"""The report's author-facing section lives in its own module (#1778).

The public tree leaves ``scripts/metric_sensitivity_author_notes.py`` out. The
metric-sensitivity script must then write the same report without that section and change
no other output. These tests run the script's ``build`` on small files in the delivered
formats. They take the section's text from the module and never restate it.
"""
from __future__ import annotations

import importlib
import runpy
import sys
from pathlib import Path

import pandas as pd
import pytest

from scripts import build_metric_sensitivity_table as sensitivity

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = REPO_ROOT / "scripts"
REPORT = "METRIC_SENSITIVITY_REPORT.md"

#: The name the script imports when it is loaded as ``scripts.<name>``, as it is here.
MODULE_NAME = f"scripts.{sensitivity.AUTHOR_NOTES_MODULE}"

# Look for the file, not for an import error: a module that is present and broken must
# fail these tests, and only a tree that leaves the file out may skip them.
requires_author_notes = pytest.mark.skipif(
    not (SCRIPTS / f"{sensitivity.AUTHOR_NOTES_MODULE}.py").is_file(),
    reason="the author-facing section's module is left out of the public tree (#1778)",
)

PLATES = {
    1: ("ctrl_media", "MPOB_008", "MPOB_019", "MPOB_020", "MPOB_058"),
    2: ("ctrl_media", "MPOB_022", "MPOB_024", "MPOB_035", "MPOB_066"),
}
CONDITIONS = sorted({c for members in PLATES.values() for c in members})
VALIDATED = ("MPOB_008", "MPOB_058", "MPOB_066")


def _value(plate: int, condition: str, replicate: int, scale: float) -> float:
    """A fixed value per well: a condition effect, a plate offset and replicate spread."""
    index = CONDITIONS.index(condition)
    spread = ((replicate * 7 + index * 3 + plate) % 5) / 100
    return round(scale * (1.0 + 0.11 * index + 0.05 * plate + spread), 6)


def _per_well(scale: float) -> pd.DataFrame:
    return pd.DataFrame([
        {"Plate": plate, "Well": f"{'ABCDE'[row]}{replicate + 1}", "Condition_ID": condition,
         "Replicate": replicate + 1, "A": _value(plate, condition, replicate, 0.4 * scale),
         "mu_max": _value(plate, condition, replicate, 0.03 * scale),
         "AUC_above_baseline": _value(plate, condition, replicate, 9.0 * scale),
         "fit_quality_ok": True}
        for plate, members in PLATES.items()
        for row, condition in enumerate(members)
        for replicate in range(3)
    ])


def _same_well() -> pd.DataFrame:
    return pd.DataFrame([
        {"Condition_ID": condition, "Well": f"{'ABCDE'[row]}{replicate + 1}",
         "Replicate": replicate + 1, "Plate": plate,
         "OD600_t1_absolute": _value(plate, condition, replicate, 0.05),
         "OD600_t2_absolute": _value(plate, condition, replicate, 0.08),
         "OD600_t3_absolute": _value(plate, condition, replicate, 0.12)}
        for plate, members in PLATES.items()
        for row, condition in enumerate(members)
        for replicate in range(3)
    ])


def _condition_level() -> pd.DataFrame:
    return pd.DataFrame([
        {"condition": condition, "n_reps": 3,
         "AUC_740_mean": _value(1, condition, 0, 9.0),
         "max_delta_740_mean": _value(1, condition, 1, 0.4),
         "AUC_590_mean": _value(1, condition, 2, 11.0)}
        for condition in CONDITIONS
    ])


def _validation() -> pd.DataFrame:
    return pd.DataFrame([
        {"condition": condition, "n": 3, "metric": metric,
         "percent_change": round(4.0 * (index + 1) - 3.5 * position, 3)}
        for position, (_, _, metric, _) in enumerate(sensitivity.VALIDATION_METRICS)
        for index, condition in enumerate(VALIDATED)
    ])


@pytest.fixture
def inputs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Write the five input files and point the script at them."""
    source = tmp_path / "inputs"
    source.mkdir()
    _per_well(1.0).to_csv(source / "per_well_740.tsv", sep="\t", index=False)
    _per_well(1.3).to_csv(source / "per_well_590.tsv", sep="\t", index=False)
    _condition_level().to_csv(source / "input1.csv", index=False)
    _same_well().to_csv(source / "same_well.tsv", sep="\t", index=False)
    _validation().to_csv(source / "validation_vs_control.csv", index=False)
    monkeypatch.setattr(sensitivity, "PER_WELL_BIOLOG", source / "per_well_740.tsv")
    monkeypatch.setattr(sensitivity, "PER_WELL_SECONDARY", source / "per_well_590.tsv")
    monkeypatch.setattr(sensitivity, "CONDITION_ART", source / "input1.csv")
    monkeypatch.setattr(sensitivity, "SAME_WELL", source / "same_well.tsv")
    monkeypatch.setattr(sensitivity, "VALIDATION_48", source / "validation_vs_control.csv")
    # The PDF records its creation date; a fixed date makes two runs comparable.
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1795564800")
    return tmp_path


def _files(folder: Path) -> dict[str, bytes]:
    return {path.name: path.read_bytes() for path in sorted(folder.iterdir())}


def _section_bytes() -> bytes:
    notes = importlib.import_module(MODULE_NAME)
    return ("\n".join(notes.author_notes_lines()) + "\n").encode("utf-8")


def _leave_module_out(monkeypatch: pytest.MonkeyPatch) -> None:
    """Point the script at a sibling file that is not there, as in a tree that leaves it out."""
    monkeypatch.setattr(sensitivity, "AUTHOR_NOTES_FILE", SCRIPTS / "no_such_file_1778.py")


@requires_author_notes
def test_section_is_a_blank_line_then_one_second_level_heading() -> None:
    lines = importlib.import_module(MODULE_NAME).author_notes_lines()
    assert lines[0] == ""
    assert lines[1].startswith("## ")
    assert [line for line in lines if line.startswith("#")] == [lines[1]]
    assert lines[-1].strip()


@requires_author_notes
def test_report_ends_with_the_section_when_the_module_is_present(
    inputs: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    sensitivity.build(inputs / "present", top_k=5)
    report = (inputs / "present" / REPORT).read_bytes()
    section = _section_bytes()
    assert report.endswith(section)
    assert report.count(section) == 1
    assert "not part of this tree" not in capsys.readouterr().out


@requires_author_notes
def test_leaving_the_module_out_removes_the_section_and_changes_nothing_else(
    inputs: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    sensitivity.build(inputs / "present", top_k=5)
    section = _section_bytes()
    _leave_module_out(monkeypatch)
    sensitivity.build(inputs / "absent", top_k=5)
    present, absent = _files(inputs / "present"), _files(inputs / "absent")
    assert present[REPORT] == absent[REPORT] + section
    assert set(present) == set(absent)
    assert {name for name in present if present[name] != absent[name]} == {REPORT}


def test_report_is_written_without_the_module_and_says_so_once(
    inputs: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """Passes in a tree that leaves the module out: it needs none of the module's text."""
    _leave_module_out(monkeypatch)
    sensitivity.build(inputs / "absent", top_k=5)
    report = (inputs / "absent" / REPORT).read_text(encoding="utf-8")
    assert report.startswith("# ")
    assert report.endswith("\n") and not report.endswith("\n\n")
    said = [line for line in capsys.readouterr().out.splitlines()
            if "not part of this tree" in line]
    assert len(said) == 1
    assert sensitivity.AUTHOR_NOTES_MODULE in said[0]
    assert {"metric_definitions.tsv", "primary_endpoint_dunnett.tsv", "metric_sensitivity.pdf",
            "within_plate_contrasts.tsv"} <= set(_files(inputs / "absent"))


def test_absence_is_the_absence_of_the_file(monkeypatch: pytest.MonkeyPatch) -> None:
    _leave_module_out(monkeypatch)
    assert sensitivity.author_notes_lines() is None


@requires_author_notes
def test_a_present_file_with_no_importable_name_is_still_loaded(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """#1811: with the file in the tree, a failed import by name must not drop the section."""
    expected = importlib.import_module(MODULE_NAME).author_notes_lines()
    monkeypatch.setitem(sys.modules, MODULE_NAME, None)
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module(MODULE_NAME)
    assert sensitivity.author_notes_lines() == expected
    assert "not part of this tree" not in capsys.readouterr().out


@pytest.mark.parametrize("body, error", [
    ("import a_module_that_is_not_installed_1778\n", ModuleNotFoundError),
    ("raise ImportError('broken on purpose')\n", ImportError),
    ("raise RuntimeError('broken on purpose')\n", RuntimeError),
])
def test_a_failure_inside_the_module_is_not_taken_for_its_absence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, body: str, error: type[Exception],
) -> None:
    """A module that is present and fails to import must stop the script."""
    broken = tmp_path / "scripts"
    broken.mkdir()
    (broken / f"{sensitivity.AUTHOR_NOTES_MODULE}.py").write_text(body, encoding="utf-8")
    # The file is present, as far as the script can tell, in every tree: also in one that
    # leaves the real module out, where the script would otherwise stop before importing.
    monkeypatch.setattr(sensitivity, "AUTHOR_NOTES_FILE", broken / f"{sensitivity.AUTHOR_NOTES_MODULE}.py")
    # `scripts` is a namespace package: the copy on the earliest path entry is found first.
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.delitem(sys.modules, MODULE_NAME, raising=False)
    with pytest.raises(error) as raised:
        sensitivity.author_notes_lines()
    assert type(raised.value) is error
    if isinstance(raised.value, ModuleNotFoundError):
        assert raised.value.name == "a_module_that_is_not_installed_1778"
    monkeypatch.delitem(sys.modules, MODULE_NAME, raising=False)


def test_run_as_a_script_the_absence_of_the_file_is_reported(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    """Run by path from a folder that holds the script and not the sibling, as the public
    tree does: the script loads, returns no section and says so once."""
    copy = tmp_path / "build_metric_sensitivity_table.py"
    copy.write_bytes((SCRIPTS / "build_metric_sensitivity_table.py").read_bytes())
    as_script = runpy.run_path(str(copy), run_name="build_metric_sensitivity_table")
    assert as_script["author_notes_lines"]() is None
    assert f"{sensitivity.AUTHOR_NOTES_MODULE} is not part of this tree" in capsys.readouterr().out


@requires_author_notes
def test_run_as_a_script_beside_the_file_the_section_is_loaded() -> None:
    """Run by path, the script has no package; the sibling is found beside it."""
    expected = importlib.import_module(MODULE_NAME).author_notes_lines()
    as_script = runpy.run_path(str(SCRIPTS / "build_metric_sensitivity_table.py"),
                               run_name="build_metric_sensitivity_table")
    assert as_script["author_notes_lines"]() == expected
