"""The released Round-2 shared-control figure, and its lettered print-size version (review of 2026-12-04).

``scripts/adhoc/draw_shared_control_figure_20261203.py`` draws both from the recorded run's
tables. The released image is drawn at the analysis's 14 x 4.8 in; the lettered one at its
printed size, 6.5 x 2.6 in, so its text sizes are the printed ones (#1925). The two tracked
images keep their bytes; where the run's tables are present (set MGA_DATA_ROOT to a checkout
that holds them), drawing again reproduces each of them.
"""

from __future__ import annotations

import hashlib
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "adhoc"))

import draw_shared_control_figure_20261203 as figure  # noqa: E402

UNLETTERED = ROOT / "provenance/sensitivity/round2_shared_control_auc_od_h.png"
LETTERED = ROOT / "provenance/sensitivity/round2_shared_control_auc_od_h_panels.png"
LETTERED_SHA256 = "919e2c04e998c87cf32f2d9d6285d331c3597858e693e640213ef67c88b80e9d"
PRINT_SIZE = (6.5, 2.6)
#: A checkout that holds the recorded run's local tables (MGA_DATA_ROOT), by default this one.
DATA_ROOT = Path(os.environ.get("MGA_DATA_ROOT", ROOT))
RUN_DIR = DATA_ROOT / "tmp/handoffs/round2-shared-control-auc-2026-10-07/analysis-reviewed"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_the_lettered_image_keeps_its_bytes() -> None:
    assert sha256(LETTERED) == LETTERED_SHA256


@pytest.mark.skipif(not RUN_DIR.is_dir(), reason="the recorded run's tables are local; absent on a fresh clone")
def test_both_images_are_drawn_again_from_the_recorded_run(tmp_path: Path) -> None:
    assert figure.draw(RUN_DIR, tmp_path / "plain.png") == sha256(UNLETTERED)
    pdf = tmp_path / "letters.pdf"
    lettered = figure.draw(RUN_DIR, tmp_path / "letters.png", panel_letters=True, pdf=pdf, print_size=PRINT_SIZE)
    assert lettered == LETTERED_SHA256
    assert pdf.read_bytes().startswith(b"%PDF-")
    again = tmp_path / "again.pdf"
    figure.draw(RUN_DIR, tmp_path / "again.png", panel_letters=True, pdf=again, print_size=PRINT_SIZE)
    assert again.read_bytes() == pdf.read_bytes()  # no creation date, so the PDF repeats
    with pytest.raises(SystemExit, match="refusing to overwrite"):
        figure.draw(RUN_DIR, tmp_path / "letters.png", panel_letters=True, print_size=PRINT_SIZE)


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("MP_plus wells; mean and t 95% CI", "MP_plus wells;\nmean and t 95% CI"),
        ("Candidate ordering (1 = highest)", "Candidate ordering\n(1 = highest)"),
        ("Bootstrap top-five membership\n* Carried into validation",
         "Bootstrap top-five membership\n* Carried into validation"),
    ],
)
def test_each_panel_title_takes_two_lines_at_print_size(title: str, expected: str) -> None:
    """The three letters sit at one height only if every title has two lines."""
    assert figure.two_lines(title) == expected


def test_a_title_with_no_place_to_break_is_refused() -> None:
    with pytest.raises(SystemExit, match="no place to break"):
        figure.two_lines("Plate")


@pytest.mark.parametrize("existing", ["png", "pdf"])
def test_an_existing_destination_is_refused_before_anything_is_written(tmp_path: Path, existing: str) -> None:
    """#1926: either destination existing stops the run before the run's tables are read or a file written."""
    png, pdf = tmp_path / "letters.png", tmp_path / "letters.pdf"
    (png if existing == "png" else pdf).write_bytes(b"kept")
    with pytest.raises(SystemExit, match="refusing to overwrite"):
        figure.draw(tmp_path / "no-such-run", png, panel_letters=True, pdf=pdf)
    assert sorted(p.name for p in tmp_path.iterdir()) == [f"letters.{existing}"]
    assert (tmp_path / f"letters.{existing}").read_bytes() == b"kept"
