#!/usr/bin/env python3
"""Draw main-text Figure 3 once, with square panels, CoCl2 and PQQ in µM, and print-size text and strokes.

Purpose: the review of 2026-12-04 asked that Figure 3 show CoCl2 and PQQ in µM, drawn by the
         square-panel renderer of the manuscript session so the figure is drawn only once.
         This runs that renderer unchanged, pinned by SHA-256, and before its first save gives
         every scatter and histogram axis that carries CoCl2 or PQQ a tick formatter that
         prints the mM value times 1000, and relabels those axes µM. Data, positions, tick
         locations, distances, contours and every other label stay as the renderer draws them.
         The same hook then makes the figure legible where it is placed, 405 pt (5.625 in) wide,
         drawn at 6.4 in: text under TEXT_FLOOR_PT is raised to it (5.1 pt printed), strokes
         under STROKE_FLOOR_PT to it (0.31 pt printed), and the four plate colours of the
         diagonal histograms, which merge under colour-vision deficiency, become PLATE_PALETTE.
         It checks that histogram heights, point positions, panel positions and tick locations
         are unchanged. Matplotlib picks fewer ticks for larger labels, so the ticks are pinned
         to the renderer's before any size changes (#1937).
         Options, for a layout whose text prints at 6 pt and strokes at 0.5 pt where placed:
         --text-floor-pt and --stroke-floor-pt set the drawn floors; --count-labels first keeps
         "Count" on the first histogram only (the others cross the panel on their left);
         --title-lines 2 breaks the upper-panel titles at the slash; --legend-rows 1 puts the
         two keys under the colour bar on one row, which frees the height the second title line
         needs. The script then measures how close every drawn text comes to other text and to
         panels it does not belong to, at the placed width, and records it.
Inputs:  --renderer, the manuscript session's render_figure3_square.py (read only, hashed and
         refused unless it matches RENDERER_SHA256); --mga-root, the checkout that holds the
         untracked inputs (their SHA-256 values are checked against INPUT_SHA256 first);
         --reference-grid-checks, the earlier sampling_gap_grid_checks.json to compare with.
Outputs: in --output-dir, outside the checkout: the renderer's outputs (PNG, PDF, preview,
         grids, checks, provenance) and micromolar_axes.json, which records this script's and
         the renderer's hashes, the options, the axes changed, the text clearances, and whether
         the grid checks are equal.
Serves:  review item for Figure 3 of 2026-12-04 (#1931); #1937. Date: 2026-12-04, changed 2026-12-05.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any
from unittest import mock

RENDERER_SHA256 = "ac683fb1709d64289b9f03560f972142d626bc3b5d97906f85a632c4b4a9db8e"
#: The untracked inputs, with the SHA-256 values of the placed render.
INPUT_SHA256 = {
    "outputs/round2_design_coverage_matched_20260129/scatterplot_matrix_v10_delivered_coordinates_render.json":
        "c0a63da319f14b763ede3795eaba9aff5fa5ff36c41dcb56f13fa363169d383c",
    "MP_latinhypercube_v10_maxprooptblock_long_20260129.tar.gz":
        "d7e681d372f6cd96b4b88a13b160160a32faa496c97f5bf3c8907fded0f12d8e",
    "data/experimental/plate_designs_v10_maxprooptblock_long__round2_results/condition_design_outputs_merged.csv":
        "0b89761201418874b88f469d7b919db0238be157b1155162af0760bc00d6b0b6",
    "data/experimental/plate_designs_v10_maxprooptblock_long__round2_results_asezuran/master_wide_with_nd_predictions.csv":
        "9427f356cd3ba132869bdbe4d648484c9c011b650d20623131058769119743e4",
}
#: Axis labels the renderer gives the two factors, and the factor of 1000 from mM to µM.
MICROMOLAR = {"CoCl₂\n(mM)": "CoCl₂\n(µM)", "PQQ\n(mM)": "PQQ\n(µM)"}
PER_MM = 1000.0
GRID = 6
#: The plate colours of scripts/regenerate_v10_scatterplot_matrix.py (pinned by the renderer), and
#: their replacements, chosen with the figure-wizard design check for colour vision and greyscale.
PLATE_COLORS = ("#9467bd", "#ff7f0e", "#2ca02c", "#1f77b4")
PLATE_PALETTE = ("#004488", "#DDAA33", "#BB5566", "#99DDFF")
#: Drawn sizes: the figure is 6.4 in wide and placed at 5.625 in, so they print at 0.879 of these.
TEXT_FLOOR_PT = 5.8
STROKE_FLOOR_PT = 0.35
PLACED_WIDTH_IN = 5.625
#: Printed clearances under which a text is reported: to other text, and to a panel it is not part of.
MIN_TEXT_GAP_PT = 0.75
MIN_PANEL_GAP_PT = 0.5
#: First words of the two keys under the colour bar, as the renderer writes them.
POINT_KEY, PLATE_KEY = "Archived", "Plate"


def sha256(path: Path) -> str:
    """SHA-256 of a file's bytes, read in pieces."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while piece := handle.read(1 << 20):
            digest.update(piece)
    return digest.hexdigest()


def micromolar_label(value: float, position: object = None) -> str:
    """A tick at ``value`` mM, printed in µM: 0.025 -> '25'; ``position`` is FuncFormatter's, unused."""
    del position
    return f"{round(value * PER_MM, 6):g}"


def to_micromolar(figure: Any) -> list[str]:
    """Give every grid axis that carries CoCl2 or PQQ µM tick labels and a µM label; idempotent.

    The first 36 axes are the 6 x 6 grid. Column k of the bottom row names factor k. Axis x of
    panel (i, j) with j <= i carries factor j; axis y of panel (i, j) with j < i carries factor i.
    The upper triangle is the renderer's unit-scaled distance map and is not touched.
    """
    from matplotlib.ticker import FuncFormatter

    grid = [figure.axes[r * GRID:(r + 1) * GRID] for r in range(GRID)]
    bottom = [grid[GRID - 1][j].get_xlabel() for j in range(GRID)]
    columns = {bottom.index(old): (old, new) for old, new in MICROMOLAR.items() if old in bottom}
    already = {bottom.index(new): (new, new) for new in MICROMOLAR.values() if new in bottom}
    columns.update(already)
    if sorted(columns) != [2, 5] or len(columns) != len(MICROMOLAR):
        raise SystemExit(f"CoCl2 and PQQ are not the third and sixth factors: bottom labels {bottom}")
    changed = []
    for k, (old, new) in sorted(columns.items()):
        for i in range(k, GRID):
            axis = grid[i][k]
            axis.xaxis.set_major_formatter(FuncFormatter(micromolar_label))
            if axis.get_xlabel() == old:
                axis.set_xlabel(new)
            changed.append(f"panel ({i + 1}, {k + 1}) x")
        for j in range(k):
            axis = grid[k][j]
            axis.yaxis.set_major_formatter(FuncFormatter(micromolar_label))
            if axis.get_ylabel() == old:
                axis.set_ylabel(new)
            changed.append(f"panel ({k + 1}, {j + 1}) y")
    return changed


def _geometry(figure: Any) -> list[Any]:
    """Axes positions, histogram bar heights and scatter offsets, to show they do not change."""
    import numpy as np

    state: list[Any] = []
    for axis in figure.axes:
        state.append(tuple(round(v, 9) for v in axis.get_position().bounds))
        state.extend(round(patch.get_height(), 9) for patch in axis.patches if hasattr(patch, "get_height"))
        state.extend(np.asarray(c.get_offsets(), dtype=np.float64).round(12).tobytes() for c in axis.collections
                     if hasattr(c, "get_offsets"))
    return state


def ticks(figure: Any) -> dict[str, list[float]]:
    """Major tick locations inside the view of every axis, keyed 'axes <n> x|y'."""
    import numpy as np

    found = {}
    for n, axis in enumerate(figure.axes):
        for which, values, limits in (("x", axis.get_xticks(), axis.get_xlim()), ("y", axis.get_yticks(), axis.get_ylim())):
            low, high = sorted(limits)
            found[f"axes {n} {which}"] = [round(float(v), 9) for v in np.asarray(values) if low <= v <= high]
    return found


def data_state(figure: Any) -> tuple[list[Any], dict[str, list[float]]]:
    """What must not change: panel positions, bar heights and point positions, and the ticks drawn."""
    return _geometry(figure), ticks(figure)


def stop_if_changed(figure: Any, state: tuple[list[Any], dict[str, list[float]]], after: str) -> None:
    """Stop when a panel, bar, point or tick differs from ``state``; ``after`` names what was just done."""
    geometry, drawn = state
    if _geometry(figure) != geometry:
        raise SystemExit(f"{after} moved a panel, a bar or a point; stopping")
    now = ticks(figure)
    moved = sorted(key for key, values in drawn.items() if now[key] != values)
    if moved:
        raise SystemExit(f"{after} changed the ticks of {moved}; stopping")


def tick_labels(figure: Any) -> dict[str, list[str]]:
    """The text of every major tick label inside the view, keyed 'axes <n> x|y'. Call it after a draw."""
    found = {}
    for n, axis in enumerate(figure.axes):
        for which, side, limits in (("x", axis.xaxis, axis.get_xlim()), ("y", axis.yaxis, axis.get_ylim())):
            low, high = sorted(limits)
            found[f"axes {n} {which}"] = [
                str(label.get_text())
                for location, label in zip(side.get_majorticklocs(), side.get_majorticklabels(), strict=True)
                if low <= location <= high
            ]
    return found


def stop_if_labels_changed(figure: Any, labels: dict[str, list[str]], after: str) -> None:
    """Stop when a tick label reads differently from ``labels`` (#1949). Call it after a draw."""
    now = tick_labels(figure)
    changed = sorted(key for key, texts in labels.items() if now[key] != texts)
    if changed:
        raise SystemExit(f"{after} changed the tick labels of {changed}; stopping")


def pin_ticks(figure: Any) -> int:
    """Fix every automatic tick locator at the locations it gives now; returns how many were pinned.

    Matplotlib's automatic locator allows fewer ticks when the labels are larger, so raising
    the label size alone changes which ticks are drawn (#1937).
    """
    from matplotlib.ticker import FixedLocator

    pinned = 0
    for axis in figure.axes:
        for side in (axis.xaxis, axis.yaxis):
            if not isinstance(side.get_major_locator(), FixedLocator):
                side.set_major_locator(FixedLocator(side.get_majorticklocs()))
                pinned += 1
    return pinned


def for_print(figure: Any, text_floor: float = TEXT_FLOOR_PT, stroke_floor: float = STROKE_FLOOR_PT) -> dict[str, int]:
    """Raise small text and thin strokes to the floors and recolour the plates; returns what changed."""
    import numpy as np
    from matplotlib.collections import Collection
    from matplotlib.colors import to_hex, to_rgba
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    from matplotlib.text import Text

    state = data_state(figure)
    counts = {"pinned_tick_locators": pin_ticks(figure), "tick_label_sets": 0, "texts": 0, "strokes": 0,
              "plate_patches": 0}
    for axis in figure.axes:
        for which, labels in (("x", axis.get_xticklabels()), ("y", axis.get_yticklabels())):
            if labels and min(label.get_fontsize() for label in labels) < text_floor:
                axis.tick_params(axis=which, labelsize=text_floor)
                counts["tick_label_sets"] += 1
    for text in figure.findobj(Text):
        if text.get_text() and text.get_fontsize() < text_floor:
            text.set_fontsize(text_floor)
            counts["texts"] += 1
    recolour = {old: new for old, new in zip(PLATE_COLORS, PLATE_PALETTE, strict=True)}
    for artist in figure.findobj():
        if isinstance(artist, Patch):
            face = to_rgba(artist.get_facecolor())
            if to_hex(face[:3]) in recolour:
                artist.set_facecolor(to_rgba(recolour[to_hex(face[:3])], face[3]))
                counts["plate_patches"] += 1
            if 0 < artist.get_linewidth() < stroke_floor and to_rgba(artist.get_edgecolor())[3] > 0:
                artist.set_linewidth(stroke_floor)
                counts["strokes"] += 1
        elif isinstance(artist, Line2D):
            if 0 < artist.get_linewidth() < stroke_floor and artist.get_linestyle() not in ("None", "none", ""):
                artist.set_linewidth(stroke_floor)
                counts["strokes"] += 1
            if 0 < artist.get_markeredgewidth() < stroke_floor and artist.get_marker() not in ("None", "none", "", None):
                artist.set_markeredgewidth(stroke_floor)
                counts["strokes"] += 1
        elif isinstance(artist, Collection):
            widths = np.asarray(artist.get_linewidth(), dtype=np.float64).ravel()
            edges = np.asarray(artist.get_edgecolor())
            if widths.size and edges.size and (edges[:, 3] > 0).any() and ((widths > 0) & (widths < stroke_floor)).any():
                artist.set_linewidth(np.where((widths > 0) & (widths < stroke_floor), stroke_floor, widths).tolist())
                counts["strokes"] += 1
    stop_if_changed(figure, state, "raising text and strokes")
    if counts["plate_patches"] == 0:
        raise SystemExit("no plate-coloured bar was found; the producer's colours changed")
    return counts


def first_count_label_only(figure: Any, grid: int = GRID) -> int:
    """Remove "Count" from every diagonal histogram but the first; returns how many were removed.

    The first histogram's label has the left margin to itself. Each other one sits in the gap
    to the panel on its left and crosses that panel's frame.
    """
    labels = [figure.axes[i * grid + i].get_ylabel() for i in range(grid)]
    if labels != ["Count"] * grid:
        raise SystemExit(f'the diagonal panels are not all labelled "Count": {labels}')
    for i in range(1, grid):
        figure.axes[i * grid + i].set_ylabel("")
    return grid - 1


def two_line_titles(figure: Any) -> int:
    """Break every panel title of the form 'A / B' after the slash; returns how many were broken."""
    broken = 0
    for axis in figure.axes:
        title = axis.get_title()
        if " / " in title and "\n" not in title:
            axis.title.set_text(title.replace(" / ", " /\n"))
            axis.title.set_linespacing(1.0)
            broken += 1
    return broken


def drawn_texts(figure: Any) -> list[Any]:
    """Every text the figure draws: tick labels inside the view, axis labels, titles, keys and figure text.

    Call it after a draw, which is when tick labels get their text.
    """
    texts: list[Any] = list(figure.texts)
    for legend in figure.legends:
        texts.extend(legend.get_texts())
    for axis in figure.axes:
        texts.extend([axis.title, axis.xaxis.label, axis.yaxis.label, *axis.texts])
        if axis.get_legend() is not None:
            texts.extend(axis.get_legend().get_texts())
        for side, limits in ((axis.xaxis, axis.get_xlim()), (axis.yaxis, axis.get_ylim())):
            low, high = sorted(limits)
            texts.extend(label for location, label in zip(side.get_majorticklocs(), side.get_majorticklabels(), strict=True)
                         if low <= location <= high)
    return [text for text in texts if text.get_visible() and text.get_text().strip()]


def _gap(a: Any, b: Any) -> float:
    """Distance between two boxes in their own units; negative, by the overlap's smaller side, when they overlap."""
    across, up = max(a.x0 - b.x1, b.x0 - a.x1), max(a.y0 - b.y1, b.y0 - a.y1)
    if across < 0 and up < 0:
        return float(max(across, up))
    return float(max(across, up) if min(across, up) < 0 else (across**2 + up**2) ** 0.5)


def clearances(figure: Any, placed_width_in: float = PLACED_WIDTH_IN, text_limit: float = MIN_TEXT_GAP_PT,
               panel_limit: float = MIN_PANEL_GAP_PT) -> dict[str, Any]:
    """How close each drawn text comes to other text and to panels it is not part of, in printed points.

    The design check passes text whose ink does not overlap, so titles that touch end to end
    pass it. This measures the boxes. Call it after a draw. ``words_measured`` lists what was
    measured, so that check_figure3_measured_words_20261205.py can compare it with the words in
    the saved PDF.
    """
    import itertools

    renderer = figure.canvas.get_renderer()
    to_points = float(placed_width_in * 72.0 / figure.bbox.width)
    boxes = [(text, text.get_window_extent(renderer)) for text in drawn_texts(figure)]
    boxes = [(text, box) for text, box in boxes if box.width > 0 and box.height > 0]

    def name(text: Any) -> str:
        return str(text.get_text()).replace("\n", " ")

    pairs = sorted(((round(_gap(a, b) * to_points, 2), sorted([name(ta), name(tb)]))
                    for (ta, a), (tb, b) in itertools.combinations(boxes, 2)), key=lambda item: item[0])
    panels = []
    for text, box in boxes:
        for n, axis in enumerate(figure.axes):
            if text.axes is not axis:
                panels.append((round(_gap(box, axis.bbox) * to_points, 2), name(text), n))
    panels.sort(key=lambda item: item[0])
    words: dict[str, int] = {}
    for text, _ in boxes:
        for word in str(text.get_text()).split():
            words[word] = words.get(word, 0) + 1
    return {
        "placed_width_in": placed_width_in,
        "texts_measured": len(boxes),
        "words_measured": dict(sorted(words.items())),
        "smallest_text_pt": round(float(min(text.get_fontsize() for text, _ in boxes) * placed_width_in
                                        / figure.get_size_inches()[0]), 2),
        "text_gap_limit_pt": text_limit,
        "smallest_text_gap_pt": pairs[0][0] if pairs else None,
        "text_pairs_under_limit": [{"gap_pt": gap, "texts": texts} for gap, texts in pairs if gap < text_limit],
        "panel_gap_limit_pt": panel_limit,
        "smallest_gap_to_another_panel_pt": panels[0][0] if panels else None,
        "texts_under_limit_of_another_panel": [{"gap_pt": gap, "text": text, "axes": n} for gap, text, n in panels
                                               if gap < panel_limit],
    }


def one_legend_row(figure: Any, grid: int = GRID, gap_pt: float = 9.0) -> dict[str, float]:
    """Put the point key and the plate key side by side, midway between the header above and the panels below.

    The renderer stacks the two keys. One row frees the height that a second title line needs.
    "Midway" is measured on the drawn text, not on the keys' padded boxes. Returns the row's
    position as fractions of the figure, and the clear height above and below it in drawn points.
    """
    points = [legend for legend in figure.legends if legend.get_texts()[0].get_text().startswith(POINT_KEY)]
    plates = [legend for legend in figure.legends if legend.get_texts()[0].get_text().startswith(PLATE_KEY)]
    if len(points) != 1 or len(plates) != 1:
        raise SystemExit(f"expected one point key and one plate key, found {len(points)} and {len(plates)}")
    point_key, plate_key = points[0], plates[0]
    figure.canvas.draw()
    renderer = figure.canvas.get_renderer()
    width, height = figure.bbox.width, figure.bbox.height
    a, b = point_key.get_window_extent(renderer), plate_key.get_window_extent(renderer)
    gap = gap_pt / 72.0 * figure.dpi
    if a.width + gap + b.width > width:
        raise SystemExit("the two keys do not fit on one row")
    row_texts = [*point_key.get_texts(), *plate_key.get_texts()]
    others = [text.get_window_extent(renderer) for text in drawn_texts(figure) if text not in row_texts]
    others += [axis.bbox for axis in figure.axes]
    grid_top = max(axis.bbox.y1 for axis in figure.axes[:grid * grid])
    centre = (a.x0 + a.x1) / 2
    left = centre - (a.width + gap + b.width) / 2
    top = a.y1
    above, below = 0.0, 1.0
    for _ in range(6):  # place, measure the clear height on both sides, and move by half the difference
        point_key.set_bbox_to_anchor(((left + a.width / 2) / width, top / height), transform=figure.transFigure)
        plate_key.set_bbox_to_anchor(((left + a.width + gap + b.width / 2) / width, top / height), transform=figure.transFigure)
        for key in (point_key, plate_key):
            key.set_loc("upper center")
        figure.canvas.draw()
        row = [text.get_window_extent(renderer) for text in row_texts]
        row_low, row_high = min(box.y0 for box in row), max(box.y1 for box in row)
        middle = (row_low + row_high) / 2
        floor = max((box.y1 for box in others if grid_top < box.y1 and (box.y0 + box.y1) / 2 < middle), default=grid_top)
        ceiling = min((box.y0 for box in others if (box.y0 + box.y1) / 2 > middle), default=height)
        above, below = ceiling - row_high, row_low - floor
        if abs(above - below) < 0.01:  # pixels; the keys now stand where ``top`` says
            break
        top += (above - below) / 2
    else:
        raise SystemExit("the key row did not settle midway between the header and the panels")
    if min(above, below) < 0:
        raise SystemExit("no room for the key row between the header and the panels")
    to_points = 72.0 / figure.dpi
    return {"top": round(float(top / height), 5), "left": round(float(left / width), 5),
            "right": round(float((left + a.width + gap + b.width) / width), 5),
            "clear_above_drawn_pt": round(float(above * to_points), 2), "clear_below_drawn_pt": round(float(below * to_points), 2)}


def lay_out(figure: Any, *, text_floor: float = TEXT_FLOOR_PT, stroke_floor: float = STROKE_FLOOR_PT,
            placed_width_in: float = PLACED_WIDTH_IN, count_labels: str = "all", title_lines: int = 1,
            legend_rows: int = 2, strict_clearance: bool = False, grid: int = GRID) -> dict[str, Any]:
    """Apply the print changes and the layout options to a figure, in order, and measure the result.

    The key row goes last, because it centres on the titles below it. The data state is
    compared again at the end, so no option can move a panel, bar, point or tick unnoticed,
    and so is the text of every tick label.
    The baseline is taken after a first draw: matplotlib narrows a colour bar with an arrow
    end when it is first drawn, which is not a change made here.
    """
    figure.canvas.draw()
    state, labels = data_state(figure), tick_labels(figure)
    printed = for_print(figure, text_floor, stroke_floor)
    changes: dict[str, Any] = {}
    if count_labels == "first":
        changes["count_labels_removed"] = first_count_label_only(figure, grid)
    if title_lines == 2:
        changes["titles_broken"] = two_line_titles(figure)
        if changes["titles_broken"] != grid * (grid - 1) // 2:
            raise SystemExit(f"expected {grid * (grid - 1) // 2} upper-panel titles, broke {changes['titles_broken']}")
    if legend_rows == 1:
        changes["key_row"] = one_legend_row(figure, grid)
    figure.canvas.draw()
    stop_if_changed(figure, state, "the layout options")
    stop_if_labels_changed(figure, labels, "the print changes or the layout options")
    measured = clearances(figure, placed_width_in)
    too_close = len(measured["text_pairs_under_limit"]) + len(measured["texts_under_limit_of_another_panel"])
    if strict_clearance and too_close:
        raise SystemExit(f"{too_close} text clearances are under the limits; choose another layout")
    return {"print_changes": printed, "layout_changes": changes, "clearances": measured,
            "drawn_width_in": float(figure.get_size_inches()[0])}


def render(renderer: Path, mga_root: Path, output_dir: Path, reference_checks: Path, *,
           text_floor: float = TEXT_FLOOR_PT, stroke_floor: float = STROKE_FLOOR_PT,
           placed_width_in: float = PLACED_WIDTH_IN, count_labels: str = "all", title_lines: int = 1,
           legend_rows: int = 2, strict_clearance: bool = False) -> dict[str, Any]:
    """Check the pins, run the renderer with the µM hook and the chosen layout, and record what changed."""
    import matplotlib.figure

    if sha256(renderer) != RENDERER_SHA256:
        raise SystemExit(f"the renderer's SHA-256 is not {RENDERER_SHA256}; stopping")
    changed_inputs = {p: sha256(mga_root / p) for p, want in INPUT_SHA256.items() if sha256(mga_root / p) != want}
    if changed_inputs:
        raise SystemExit(f"inputs differ from the placed render: {sorted(changed_inputs)}; stopping")
    if output_dir.exists() and any(output_dir.iterdir()):
        raise SystemExit(f"refusing to write into a non-empty directory: {output_dir}")

    spec = importlib.util.spec_from_file_location("render_figure3_square", renderer)
    if spec is None or spec.loader is None:
        raise SystemExit(f"cannot import {renderer}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    save = matplotlib.figure.Figure.savefig
    changed: list[str] = []
    done: dict[str, Any] = {}

    def save_in_micromolar(figure: Any, *args: Any, **kwargs: Any) -> None:
        if len(figure.axes) >= GRID * GRID:
            changed[:] = to_micromolar(figure)
            if not done:  # the first of the renderer's three saves; the figure keeps the changes for the rest
                done.update(lay_out(figure, text_floor=text_floor, stroke_floor=stroke_floor,
                                    placed_width_in=placed_width_in, count_labels=count_labels,
                                    title_lines=title_lines, legend_rows=legend_rows,
                                    strict_clearance=strict_clearance))
        save(figure, *args, **kwargs)

    arguments = [str(renderer), "--mga-root", str(mga_root), "--output-dir", str(output_dir)]
    with mock.patch.object(matplotlib.figure.Figure, "savefig", save_in_micromolar), \
            mock.patch.object(sys, "argv", arguments):
        module.main()
    if len(changed) != 12:
        raise SystemExit(f"expected 12 axes in µM, changed {len(changed)}")
    scale = placed_width_in / done["drawn_width_in"]
    checks = output_dir / "sampling_gap_grid_checks.json"
    outputs = {
        name: sha256(output_dir / name)
        for name in (f"{module.STEM}.png", f"{module.STEM}.pdf", f"{module.STEM}_preview.png")
    }
    record = {
        "record_date": "2026-12-05",
        "change": "CoCl2 and PQQ axes in µM (tick labels print mM x 1000); square panels from the renderer; "
                  "ticks pinned to the renderer's (#1937); text and strokes raised to print floors; "
                  "plate colours replaced; layout options as recorded",
        "print_floors_drawn_pt": {"text": text_floor, "stroke": stroke_floor},
        "print_floors_placed_pt": {"text": round(text_floor * scale, 3), "stroke": round(stroke_floor * scale, 3)},
        "drawn_width_in": done["drawn_width_in"], "placed_width_in": placed_width_in,
        "options": {"count_labels": count_labels, "title_lines": title_lines, "legend_rows": legend_rows},
        "layout_changes": done["layout_changes"],
        "ticks_unchanged_by_print_and_layout_changes": True,
        "tick_labels_unchanged_by_print_and_layout_changes": True,
        "clearances_at_placed_width": done["clearances"],
        "plate_colours": dict(zip(PLATE_COLORS, PLATE_PALETTE, strict=True)),
        "print_changes": done["print_changes"],
        "geometry_unchanged_by_print_and_layout_changes": True,
        "note": "closed_gap_outline_checks.json records the renderer's own line widths; strokes under "
                f"{stroke_floor} pt, its 0.25 pt interior gap outlines among them, are drawn at {stroke_floor} pt. "
                "The edge-touching outlines keep the renderer's 0.80 pt.",
        "wrapper_sha256": sha256(Path(__file__)),
        "renderer_sha256": RENDERER_SHA256,
        "inputs_sha256": INPUT_SHA256,
        "axes_in_micromolar": changed,
        "grid_checks_equal_to_reference": checks.read_bytes() == reference_checks.read_bytes(),
        "reference_grid_checks_sha256": sha256(reference_checks),
        "outputs_sha256": outputs,
    }
    (output_dir / "micromolar_axes.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return record


def main() -> int:
    """Parse the arguments and render."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--renderer", type=Path, required=True)
    parser.add_argument("--mga-root", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--reference-grid-checks", type=Path, required=True)
    parser.add_argument("--text-floor-pt", type=float, default=TEXT_FLOOR_PT, help="smallest text, as drawn")
    parser.add_argument("--stroke-floor-pt", type=float, default=STROKE_FLOOR_PT, help="thinnest stroke, as drawn")
    parser.add_argument("--placed-width-in", type=float, default=PLACED_WIDTH_IN,
                        help="width the figure is placed at; clearances and printed sizes are reported at it")
    parser.add_argument("--count-labels", choices=("all", "first"), default="all")
    parser.add_argument("--title-lines", type=int, choices=(1, 2), default=1)
    parser.add_argument("--legend-rows", type=int, choices=(1, 2), default=2)
    parser.add_argument("--strict-clearance", action="store_true", help="stop when a text clearance is under its limit")
    args = parser.parse_args()
    record = render(args.renderer.resolve(), args.mga_root.resolve(), args.output_dir.resolve(),
                    args.reference_grid_checks.resolve(), text_floor=args.text_floor_pt,
                    stroke_floor=args.stroke_floor_pt, placed_width_in=args.placed_width_in,
                    count_labels=args.count_labels, title_lines=args.title_lines, legend_rows=args.legend_rows,
                    strict_clearance=args.strict_clearance)
    shown = ("grid_checks_equal_to_reference", "print_floors_placed_pt", "clearances_at_placed_width", "outputs_sha256")
    print(json.dumps({k: record[k] for k in shown}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
