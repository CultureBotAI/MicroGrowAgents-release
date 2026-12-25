"""The word check behind Figure 3's clearance measurement (#1950).

``scripts/adhoc/check_figure3_measured_words_20261205.py`` compares the words a run measured
with the words in its PDF. These tests save a small real figure as that PDF. They need
``pdftotext`` (Poppler) and skip without it.
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pytest  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "adhoc"))

import check_figure3_measured_words_20261205 as check  # noqa: E402
import render_figure3_square_micromolar_20261204 as wrapper  # noqa: E402

pytestmark = pytest.mark.skipif(shutil.which("pdftotext") is None, reason="pdftotext (Poppler) is not installed")


def run_folder(folder: Path) -> dict[str, int]:
    """Save a small figure as the run's PDF and record, and return the words that were measured."""
    with plt.rc_context({"pdf.fonttype": 42}):
        figure, axis = plt.subplots(figsize=(3, 2))
        figure.subplots_adjust(bottom=0.3, top=0.8)  # room for the axis label, which would otherwise fall off the page
        axis.set(xlim=(0, 10), ylim=(-2, 2), xlabel="Total phosphate (mM)", title="Alpha / Beta")
        figure.text(0.5, 0.97, "Delivered conditions (69)", ha="center", va="top", fontsize=7)
        figure.canvas.draw()
        words = wrapper.clearances(figure, placed_width_in=3.0)["words_measured"]
        figure.savefig(folder / check.PDF_NAME)
        plt.close(figure)
    write_record(folder, words)
    return dict(words)


def write_record(folder: Path, words: dict[str, int]) -> None:
    record = {"clearances_at_placed_width": {"words_measured": words}}
    (folder / "micromolar_axes.json").write_text(json.dumps(record), encoding="utf-8")


def test_a_figure_whose_every_text_was_measured_compares_equal(tmp_path: Path) -> None:
    words = run_folder(tmp_path)
    result = check.compare(tmp_path)
    assert result["in_pdf_but_not_measured"] == {} and result["measured_but_not_in_pdf"] == {}
    assert result["words_measured"] == result["words_in_pdf"] == sum(words.values())
    assert "\N{MINUS SIGN}2" in words  # the y axis has negative ticks; the minus sign is matched to the PDF's


def test_a_text_the_measurement_left_out_is_reported(tmp_path: Path) -> None:
    words = run_folder(tmp_path)
    del words["Delivered"]
    write_record(tmp_path, words)
    result = check.compare(tmp_path)
    assert result["in_pdf_but_not_measured"] == {"Delivered": 1} and result["measured_but_not_in_pdf"] == {}


def test_a_measured_word_the_pdf_lacks_is_reported(tmp_path: Path) -> None:
    words = run_folder(tmp_path)
    words["Count"] = 2
    write_record(tmp_path, words)
    result = check.compare(tmp_path)
    assert result["measured_but_not_in_pdf"] == {"Count": 2} and result["in_pdf_but_not_measured"] == {}


def test_a_run_with_another_record_name_is_read(tmp_path: Path) -> None:
    """The rule-areas wrapper records its run in rule_areas.json."""
    run_folder(tmp_path)
    (tmp_path / "micromolar_axes.json").rename(tmp_path / "rule_areas.json")
    with pytest.raises(FileNotFoundError):
        check.compare(tmp_path)
    result = check.compare(tmp_path, record_name="rule_areas.json")
    assert result["in_pdf_but_not_measured"] == {} and result["measured_but_not_in_pdf"] == {}
