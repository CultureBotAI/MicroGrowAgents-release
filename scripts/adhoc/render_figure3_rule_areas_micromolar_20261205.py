#!/usr/bin/env python3
"""Draw main-text Figure 3 with the black areas of its upper panels taken from the design rules.

Purpose: the owner asked on 2026-12-05 that the black areas show the pairs of concentrations
         the Round-2 design rules make inaccessible. The manuscript session wrote a renderer
         for that, render_figure3_rule_areas.py, which paints a pair black when fewer than
         --min-pass-share of the settings of the other factors satisfy both rules of
         create_mp_medium_filter(). This runs that renderer unchanged, pinned by SHA-256, with
         the µM axes, print floors, plate colours and layout options of
         render_figure3_square_micromolar_20261204.py, whose functions it imports. That script
         stays as it is, so the two versions of 2026-12-05 can still be redrawn from it.
         The distance grids must not change with the black areas, so the 15 pair_*_distance
         arrays are compared with those of the 4 December run, and the run stops on any
         difference. The grid checks and the gap-outline checks differ by design.
Inputs:  --renderer, the manuscript session's render_figure3_rule_areas.py (read only, refused
         unless its SHA-256 is RENDERER_SHA256); --mga-root, the checkout that holds the
         inputs: the four untracked ones of INPUT_SHA256 and the two tracked files the
         renderer imports and reads (TRACKED_INPUT_SHA256), all checked first;
         --reference-grids, the sampling_gap_grids.npz of the 4 December run, checked before
         the draw; --min-pass-share (0.05 is the owner's choice of 2026-12-05; 0 paints only
         the pairs no setting satisfies).
Outputs: in --output-dir, outside the checkout: the renderer's outputs (PNG, PDF, preview,
         grids, checks, provenance) and rule_areas.json, which records the hashes, the
         options, the comparison of the distance grids, the black area of every panel, the
         gap-outline widths as recorded and as drawn, the axes changed and the text
         clearances. When a check fails after the draw, CHECK_FAILED.txt gives the reason and
         rule_areas.json is not written.
Serves:  the Figure 3 rule-areas request of 2026-12-05 (#1951). Date: 2026-12-05.
"""

from __future__ import annotations

import argparse
import contextlib
import importlib.util
import json
import math
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from render_figure3_square_micromolar_20261204 import (  # noqa: E402
    GRID,
    INPUT_SHA256,
    PLACED_WIDTH_IN,
    PLATE_COLORS,
    PLATE_PALETTE,
    STROKE_FLOOR_PT,
    TEXT_FLOOR_PT,
    lay_out,
    sha256,
    to_micromolar,
)

RENDERER_SHA256 = "b29e3852c79e309de511912782011969ad8180061606446f9cd336aba8774184"
#: Tracked files under --mga-root that the renderer imports and reads; INPUT_SHA256 holds the untracked four (#1959).
TRACKED_INPUT_SHA256 = {
    "scripts/regenerate_v10_scatterplot_matrix.py": "0faeced90beed90774ea9fa6189f50aa9c40a1dd547668936eab72dbf4f8a4ad",
    "provenance/v10_delivered_source.json": "ff3963af07a23ae4d85794a11364c6c8b479aa0f8179342c2f9ade5b9b0ca906",
}
ALL_INPUT_SHA256 = INPUT_SHA256 | TRACKED_INPUT_SHA256
PAIRS = tuple((i, j) for i in range(GRID) for j in range(i + 1, GRID))
GRID_NAMES = ("grid_axis", *(f"pair_{i}_{j}_distance" for i, j in PAIRS))
RECORD_NAME = "rule_areas.json"
FAILED_NAME = "CHECK_FAILED.txt"


def changed_inputs(mga_root: Path) -> list[str]:
    """The pinned inputs, untracked and tracked, that are missing under mga_root or are not the pinned bytes."""
    return sorted(name for name, want in ALL_INPUT_SHA256.items()
                  if not (mga_root / name).is_file() or sha256(mga_root / name) != want)


def check_reference(reference: Path, output_dir: Path) -> None:
    """Stop before the draw unless the reference grids are a file outside the output folder with every array (#1957)."""
    if not reference.is_file():
        raise SystemExit(f"--reference-grids is not a file: {reference.name}; stopping")
    if output_dir in reference.parents:
        raise SystemExit("--reference-grids is inside the output folder, so it cannot be another run's; stopping")
    with np.load(reference, allow_pickle=False) as arrays:
        missing = [name for name in GRID_NAMES if name not in arrays.files]
    if missing:
        raise SystemExit(f"--reference-grids lacks {missing}; stopping")


@contextlib.contextmanager
def failures_recorded_in(output_dir: Path) -> Iterator[None]:
    """Write CHECK_FAILED.txt into the folder when a check inside stops the run, so the drawn figure is marked (#1957)."""
    try:
        yield
    except SystemExit as stop:
        (output_dir / FAILED_NAME).write_text(
            f"{stop.code}\nThe figure in this folder failed this check after it was drawn. Do not use it.\n", encoding="utf-8")
        raise


def renderer_arguments(renderer: Path, mga_root: Path, output_dir: Path, min_pass_share: float) -> list[str]:
    """The command line the renderer is run with."""
    if not (math.isfinite(min_pass_share) and 0 <= min_pass_share < 1):
        raise SystemExit(f"--min-pass-share must be at least 0 and under 1, not {min_pass_share}")
    return [str(renderer), "--mga-root", str(mga_root), "--output-dir", str(output_dir),
            "--min-pass-share", repr(float(min_pass_share))]


def compare_distances(grids: Path, reference: Path) -> dict[str, Any]:
    """Compare the 15 distance grids and the grid axis of two runs, value for value."""
    with np.load(grids, allow_pickle=False) as new, np.load(reference, allow_pickle=False) as old:
        differing = []
        for name in GRID_NAMES:
            missing = [path.name for path, arrays in ((grids, new), (reference, old)) if name not in arrays.files]
            if missing:
                raise SystemExit(f"{name} is not in {missing}; stopping")
            if name != "grid_axis" and not np.array_equal(new[name], old[name]):
                differing.append(name)
        axis_equal = bool(np.array_equal(new["grid_axis"], old["grid_axis"]))
    return {"pairs_compared": len(PAIRS), "pairs_equal": len(PAIRS) - len(differing), "pairs_differing": differing,
            "grid_axis_equal": axis_equal}


def stop_unless_distances_equal(compared: dict[str, Any]) -> None:
    """Stop when a distance grid or the grid axis differs from the reference run's."""
    if compared["pairs_differing"] or not compared["grid_axis_equal"]:
        raise SystemExit(f"the distance grids differ from the reference run: {compared['pairs_differing']}, "
                         f"grid axis equal: {compared['grid_axis_equal']}; stopping")


def pass_share_used(provenance: dict[str, Any], asked: float) -> float:
    """The pass share the renderer recorded; stops unless it is the one it was asked for (#1952)."""
    if "rule_area" not in provenance or "min_pass_share" not in provenance["rule_area"]:
        raise SystemExit("the renderer's provenance has no rule_area.min_pass_share; stopping")
    used = float(provenance["rule_area"]["min_pass_share"])
    if used != float(asked):
        raise SystemExit(f"the renderer used a pass share of {used:g}, not the {asked:g} it was asked for; stopping")
    return used


def black_areas(checks: dict[str, Any]) -> dict[str, Any]:
    """The black area of every upper panel, from the renderer's grid checks."""
    panels = {}
    for entry in checks["panels"]:
        if entry["inside_allowed_nodes"] + entry["black_nodes"] != entry["grid_nodes"]:
            raise SystemExit(f"{entry['key']}: allowed and black nodes do not add up to the grid; stopping")
        panels[entry["key"]] = {
            "panel": f"{entry['factor_row_y']} / {entry['factor_column_x']}",
            "black_percent_of_panel": round(100 * (1 - entry["allowed_area_normalized"]), 3),
            "black_nodes": int(entry["black_nodes"]),
            "candidates_in_black_area": int(entry["candidates_in_black_area"]),
            "delivered_in_black_area": int(entry["delivered_in_black_area"]),
            "minimum_pass_share_on_grid": float(entry["minimum_pass_share_on_grid"]),
        }
    if sorted(panels) != sorted(f"pair_{i}_{j}" for i, j in PAIRS):
        raise SystemExit(f"expected {len(PAIRS)} panels in the grid checks, found {sorted(panels)}")
    return {
        "panels": panels,
        "panels_with_black": [key for key, row in panels.items() if row["black_nodes"]],
        "candidates_in_black_area_total": sum(row["candidates_in_black_area"] for row in panels.values()),
        "delivered_in_black_area_total": sum(row["delivered_in_black_area"] for row in panels.values()),
    }


def stop_if_delivered_in_black(areas: dict[str, Any]) -> None:
    """Stop when a delivered condition lies in a black area; the pass share was chosen so that none does."""
    panels = [key for key, row in areas["panels"].items() if row["delivered_in_black_area"]]
    if panels:
        raise SystemExit(f"a delivered condition lies in a black area of {panels}; stopping")


def gap_outline_widths(gap_checks: dict[str, Any], stroke_floor: float) -> dict[str, Any]:
    """The gap-outline widths the renderer recorded and those drawn once strokes under the floor are raised (#1958)."""
    recorded = {"interior": float(gap_checks["interior_linewidth_pt"]),
                "edge_touching": float(gap_checks["edge_linewidth_pt"])}
    return {
        "recorded_by_the_renderer_pt": recorded,
        "drawn_pt": {kind: max(width, stroke_floor) for kind, width in recorded.items()},
        "widened_to_the_stroke_floor": [kind for kind, width in recorded.items() if width < stroke_floor],
        "note": "closed_gap_outline_checks.json records the renderer's own line widths; every stroke under the "
                "stroke floor is drawn at the floor",
    }


def render(renderer: Path, mga_root: Path, output_dir: Path, reference_grids: Path, *, min_pass_share: float,
           text_floor: float = TEXT_FLOOR_PT, stroke_floor: float = STROKE_FLOOR_PT,
           placed_width_in: float = PLACED_WIDTH_IN, count_labels: str = "all", title_lines: int = 1,
           legend_rows: int = 2, strict_clearance: bool = False) -> dict[str, Any]:
    """Check the pins, run the renderer with the µM hook and the chosen layout, compare and record."""
    from importlib.metadata import version

    import matplotlib.figure

    if sha256(renderer) != RENDERER_SHA256:
        raise SystemExit(f"the renderer's SHA-256 is not {RENDERER_SHA256}; stopping")
    arguments = renderer_arguments(renderer, mga_root, output_dir, min_pass_share)
    if changed_inputs(mga_root):
        raise SystemExit(f"inputs are missing or differ from the pinned ones: {changed_inputs(mga_root)}; stopping")
    if output_dir.exists() and any(output_dir.iterdir()):
        raise SystemExit(f"refusing to write into a non-empty directory: {output_dir}")
    check_reference(reference_grids, output_dir)

    spec = importlib.util.spec_from_file_location("render_figure3_rule_areas", renderer)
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

    with mock.patch.object(matplotlib.figure.Figure, "savefig", save_in_micromolar), \
            mock.patch.object(sys, "argv", arguments):
        module.main()
    with failures_recorded_in(output_dir):
        if len(changed) != 12:
            raise SystemExit(f"expected 12 axes in µM, changed {len(changed)}")
        compared = compare_distances(output_dir / "sampling_gap_grids.npz", reference_grids)
        stop_unless_distances_equal(compared)
        provenance = json.loads((output_dir / "figure3_void_contours_provenance.json").read_text(encoding="utf-8"))
        used = pass_share_used(provenance, min_pass_share)
        checks = json.loads((output_dir / "sampling_gap_grid_checks.json").read_text(encoding="utf-8"))
        areas = black_areas(checks)
        stop_if_delivered_in_black(areas)
        gap_checks = json.loads((output_dir / "closed_gap_outline_checks.json").read_text(encoding="utf-8"))
        outlines = gap_outline_widths(gap_checks, stroke_floor)
    scale = placed_width_in / done["drawn_width_in"]
    names = (f"{module.STEM}.png", f"{module.STEM}.pdf", f"{module.STEM}_preview.png", "sampling_gap_grids.npz",
             "sampling_gap_grid_checks.json", "closed_gap_outline_checks.json", "figure3_void_contours_provenance.json")
    record = {
        "record_date": "2026-12-05",
        "change": "black areas of the upper panels from the design rules (the renderer's min_pass_share); "
                  "CoCl2 and PQQ axes in µM; ticks pinned to the renderer's; text and strokes raised to print "
                  "floors; plate colours replaced; layout options as recorded",
        "min_pass_share": used,
        "min_pass_share_read_from": "the renderer's provenance, and equal to the argument",
        "black_areas": areas,
        "distance_grids_compared_with_reference": compared,
        "reference_grids_sha256": sha256(reference_grids),
        "print_floors_drawn_pt": {"text": text_floor, "stroke": stroke_floor},
        "print_floors_placed_pt": {"text": round(text_floor * scale, 3), "stroke": round(stroke_floor * scale, 3)},
        "drawn_width_in": done["drawn_width_in"], "placed_width_in": placed_width_in,
        "options": {"count_labels": count_labels, "title_lines": title_lines, "legend_rows": legend_rows},
        "layout_changes": done["layout_changes"],
        "ticks_unchanged_by_print_and_layout_changes": True,
        "tick_labels_unchanged_by_print_and_layout_changes": True,
        "geometry_unchanged_by_print_and_layout_changes": True,
        "clearances_at_placed_width": done["clearances"],
        "plate_colours": dict(zip(PLATE_COLORS, PLATE_PALETTE, strict=True)),
        "print_changes": done["print_changes"],
        "gap_outline_widths": outlines,
        "wrapper_sha256": sha256(Path(__file__)),
        "layout_module_sha256": sha256(Path(__file__).with_name("render_figure3_square_micromolar_20261204.py")),
        "renderer_sha256": RENDERER_SHA256,
        "inputs_sha256": ALL_INPUT_SHA256,
        "axes_in_micromolar": changed,
        "versions": {name: version(name) for name in ("numpy", "scipy", "shapely", "contourpy", "matplotlib")},
        "outputs_sha256": {name: sha256(output_dir / name) for name in names},
    }
    (output_dir / RECORD_NAME).write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return record


def main() -> int:
    """Parse the arguments and render."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--renderer", type=Path, required=True)
    parser.add_argument("--mga-root", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--reference-grids", type=Path, required=True,
                        help="sampling_gap_grids.npz of the 4 December run; its distance grids must equal this run's")
    parser.add_argument("--min-pass-share", type=float, required=True,
                        help="black where fewer than this share of the other factors' settings satisfy the rules")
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
                    args.reference_grids.resolve(), min_pass_share=args.min_pass_share,
                    text_floor=args.text_floor_pt, stroke_floor=args.stroke_floor_pt,
                    placed_width_in=args.placed_width_in, count_labels=args.count_labels,
                    title_lines=args.title_lines, legend_rows=args.legend_rows,
                    strict_clearance=args.strict_clearance)
    shown = ("min_pass_share", "black_areas", "distance_grids_compared_with_reference", "print_floors_placed_pt",
             "outputs_sha256")
    print(json.dumps({k: record[k] for k in shown}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
