"""Draw the Round-2 shared-control sensitivity figure with its AUC axis in OD·h.

Purpose: release the version of the figure that is in use. It differs from the run's own image only in
         the unit on the first panel's axis ("OD·h" instead of "absorbance · h").
Inputs:  --run-dir, the outputs of scripts/analyze_round2_shared_control_auc.py that
         provenance/sensitivity/round2_shared_control_auc_2026-10-07.json records (hashes checked).
Outputs: --output, a PNG at a path that does not exist yet; with --pdf, also that PDF (same rule).
         --panel-letters adds the letters A, B and C to the three panels (review of 2026-12-04);
         without it the PNG is the released provenance/sensitivity/round2_shared_control_auc_od_h.png.
         --print-size W H draws the figure at its printed size in inches, so every text size is
         the printed size (#1925): 7 pt text, 6.5 pt ticks and cell values, 600 dpi. With letters,
         each panel's title is left-aligned after its letter, so the two cannot collide.
Serves:  the release records. Date: 2026-12-03; panel letters and PDF added 2026-12-04; print size
         added 2026-12-04 (#1925).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
from pathlib import Path
from typing import Any
from unittest import mock

import matplotlib
import pandas as pd
from matplotlib.figure import Figure

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO), str(REPO / "scripts")]

import analyze_round2_shared_control_auc as analysis  # noqa: E402

RECEIPT = REPO / "provenance/sensitivity/round2_shared_control_auc_2026-10-07.json"
TABLES = ("control_summary", "candidate_estimates")


PANEL_LETTERS = ("A", "B", "C")
#: Text sizes in print mode, in printed points (the figure is drawn at its printed size).
PRINT_RC = {"font.size": 7.0, "axes.titlesize": 7.0, "axes.labelsize": 7.0, "xtick.labelsize": 6.5,
            "ytick.labelsize": 6.5, "legend.fontsize": 6.5}
CELL_PT = 6.5
PRINT_DPI = 600


def two_lines(title: str) -> str:
    """A one-line title broken after its first "; " or before its first " (", as panel C's already is.

    Every title then has two lines, so the three letters sit at one height.
    """
    if "\n" in title:
        return title
    if "; " in title:
        return title.replace("; ", ";\n", 1)
    if " (" in title:
        return title.replace(" (", "\n(", 1)
    raise SystemExit(f"no place to break the title {title!r}")


def draw(run_dir: Path, output: Path, *, panel_letters: bool = False, pdf: Path | None = None,
         print_size: tuple[float, float] | None = None) -> str:
    """Draw the figure with the released plotting code; return the PNG's SHA-256.

    ``panel_letters`` puts A, B and C at the top left of the three panels, beside their titles.
    ``print_size`` (width, height in inches) draws the figure at that size with PRINT_RC's text
    sizes and saves at PRINT_DPI; without it the figure keeps the analysis's 14 x 4.8 in.
    ``pdf`` also writes the figure's PDF there. Both destinations must not exist yet; they
    are checked before anything is read or written (#1926), and opened exclusively.
    """
    for destination in (output, pdf):
        if destination is not None and destination.exists():
            raise SystemExit(f"refusing to overwrite {destination}")
    recorded = json.loads(RECEIPT.read_text(encoding="utf-8"))["outputs"]
    for name in ("well_auc.tsv", *(f"{table}.tsv" for table in TABLES)):
        if hashlib.sha256((run_dir / name).read_bytes()).hexdigest() != recorded[name]:
            raise SystemExit(f"{name} is not the recorded run's")
    wells = pd.read_csv(run_dir / "well_auc.tsv", sep="\t")
    tables = {name: pd.read_csv(run_dir / f"{name}.tsv", sep="\t") for name in TABLES}
    save = Figure.savefig

    def relabel_and_save(figure: Figure, *args: Any, **kwargs: Any) -> None:
        figure.axes[0].set_ylabel("590 nm AUC (OD·h)")
        if print_size is not None:
            figure.set_size_inches(*print_size)
            for cell in figure.axes[2].texts:
                cell.set_fontsize(CELL_PT)
            kwargs["dpi"] = PRINT_DPI  # also the resolution of the heat map inside the PDF
            if str(args[0]).endswith(".pdf"):
                kwargs["metadata"] = {"CreationDate": None}  # so the PDF's bytes repeat
            if panel_letters:
                # In panels this narrow a separate letter would run into the centred title.
                # The hook runs once per save, so a title already moved is left alone.
                for axis, letter in zip(figure.axes[:3], PANEL_LETTERS, strict=True):
                    if title := axis.get_title():
                        axis.set_title("")
                        axis.set_title(f"$\\bf{{{letter}}}$   {two_lines(title)}", loc="left")
        elif panel_letters:
            # A left-aligned title beside each panel's own title, so the constrained layout,
            # which runs during the save, makes room for it.
            for axis, letter in zip(figure.axes[:3], PANEL_LETTERS, strict=True):
                axis.set_title(letter, loc="left", fontsize=14, fontweight="bold")
        save(figure, *args, **kwargs)

    with tempfile.TemporaryDirectory() as folder, mock.patch.object(Figure, "savefig", relabel_and_save), \
            matplotlib.rc_context(PRINT_RC if print_size is not None else {}):
        analysis.make_figure(wells, tables, Path(folder))
        image = (Path(folder) / "shared_control_sensitivity.png").read_bytes()
        vector = (Path(folder) / "shared_control_sensitivity.pdf").read_bytes()
    with output.open("xb") as handle:
        handle.write(image)
    if pdf is not None:
        with pdf.open("xb") as handle:
            handle.write(vector)
    return hashlib.sha256(image).hexdigest()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--run-dir", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--pdf", type=Path, help="also write the PDF here")
    ap.add_argument("--panel-letters", action="store_true", help="label the three panels A, B and C")
    ap.add_argument("--print-size", type=float, nargs=2, metavar=("WIDTH_IN", "HEIGHT_IN"),
                    help="draw at this printed size, with printed text sizes (#1925)")
    args = ap.parse_args()
    size = None if args.print_size is None else (args.print_size[0], args.print_size[1])
    print(draw(args.run_dir, args.output, panel_letters=args.panel_letters, pdf=args.pdf, print_size=size))
