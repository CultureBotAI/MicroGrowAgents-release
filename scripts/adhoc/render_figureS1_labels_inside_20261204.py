#!/usr/bin/env python3
"""Draw Supplementary Figure S1 with every point label inside its panel.

Purpose: the review of 2026-12-04 found that the MPOB_045 label runs past the right edge of
         the PQQ panel; MPOB_041's ends at it. This imports the plotting function of the
         manuscript session's S1 renderer, pinned by SHA-256, gives the AUC axis the OD·h unit as
         the placed image has it, and first checks that the result has the placed PNG's pixels
         (its bytes also carry the matplotlib version, 3.10.9 for the placed image). It then moves those two labels to the left of their points (MPOB_041 above,
         MPOB_045 below, as the two points nearly coincide) and checks that every label lies
         inside its panel. Points, axes, limits, statistics and every other text are unchanged.
Inputs:  --renderer, the manuscript session's render_corrected_figures.py (read only, hashed);
         --placed, the placed S1 PNG (hashed, compared with the replay); --conditions, the
         Round-2 condition table (SHA-256 checked).
Outputs: in --output-dir (empty or absent): figureS1_methanol_pqq_od_h.png (200 dpi) and .pdf,
         and labels_inside.json with the hashes, the replay comparison and the label boxes.
Serves:  review item for Figure S1 of 2026-12-04 (this branch's PR). Date: 2026-12-04.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import tempfile
from pathlib import Path
from typing import Any

RENDERER_SHA256 = "180767cfc457f673d0df545e3e3595a3b947c97deef95f1b70043b9670b1619b"
PLACED_SHA256 = "9619a9095f778110af97055701c6a051fb0d83ccd6fc50de3309d50a8d0de492"
CONDITIONS_SHA256 = "0b89761201418874b88f469d7b919db0238be157b1155162af0760bc00d6b0b6"
OLD_YLABEL = "AUC at 590 nm (abs·h, mean per condition)"
YLABEL = "AUC at 590 nm (OD·h, mean per condition)"
STEM = "figureS1_methanol_pqq_od_h"
#: Label offsets in points in the PQQ panel: (dx, dy, horizontal, vertical alignment).
MOVED = {"MPOB_041": (-6, 4, "right", "bottom"), "MPOB_045": (-6, -1, "right", "top")}


def sha256(path: Path) -> str:
    """SHA-256 of a file's bytes."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def changed_pixels(a: Path, b: Path) -> int:
    """Pixels whose RGBA values differ between two PNGs of one size; refuses different sizes."""
    import numpy as np
    from PIL import Image

    pa = np.asarray(Image.open(a).convert("RGBA"))
    pb = np.asarray(Image.open(b).convert("RGBA"))
    if pa.shape != pb.shape:
        raise SystemExit(f"the replay is {pa.shape}, the placed PNG {pb.shape}; stopping")
    return int(np.any(pa != pb, axis=2).sum())


def label_boxes(figure: Any, axes: Any) -> list[dict[str, Any]]:
    """Each point label's box and whether it lies inside its panel, in display pixels."""
    renderer = figure.canvas.get_renderer()
    boxes = []
    for index, axis in enumerate(axes):
        frame = axis.get_window_extent(renderer)
        for text in axis.texts:
            box = text.get_window_extent(renderer)
            inside = frame.x0 <= box.x0 and box.x1 <= frame.x1 and frame.y0 <= box.y0 and box.y1 <= frame.y1
            boxes.append({"panel": index + 1, "label": text.get_text(), "inside": bool(inside),
                          "box_px": [round(v, 1) for v in (box.x0, box.y0, box.x1, box.y1)]})
    return boxes


def render(renderer: Path, placed: Path, conditions: Path, output_dir: Path) -> dict[str, Any]:
    """Replay the placed image, move the two labels, check every label, and save."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd

    if sha256(renderer) != RENDERER_SHA256:
        raise SystemExit(f"the renderer's SHA-256 is not {RENDERER_SHA256}; stopping")
    if sha256(placed) != PLACED_SHA256:  # the full value (#1927)
        raise SystemExit(f"the placed PNG's SHA-256 is not {PLACED_SHA256}; stopping")
    if sha256(conditions) != CONDITIONS_SHA256:
        raise SystemExit("the condition table differs from the one the placed figure used; stopping")
    if output_dir.exists() and any(output_dir.iterdir()):
        raise SystemExit(f"refusing to write into a non-empty directory: {output_dir}")
    spec = importlib.util.spec_from_file_location("s1_renderer", renderer)
    if spec is None or spec.loader is None:
        raise SystemExit(f"cannot import {renderer}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    figure, axes, statistics = module.build_s1(pd.read_csv(conditions), module.NEW_S1)
    if axes[0].get_ylabel() != OLD_YLABEL:
        raise SystemExit("the renderer's AUC label changed; stopping")
    axes[0].set_ylabel(YLABEL)
    with tempfile.TemporaryDirectory() as folder:
        replay = Path(folder) / "replay.png"
        figure.savefig(replay, dpi=200, bbox_inches="tight")
        replay_identical = replay.read_bytes() == placed.read_bytes()
        replay_changed = changed_pixels(replay, placed)
    if replay_changed:
        raise SystemExit(f"the replay differs from the placed PNG in {replay_changed} pixels; stopping before any change")
    before = label_boxes(figure, axes)

    moved = []
    for text in axes[1].texts:
        if text.get_text() in MOVED:
            dx, dy, horizontal, vertical = MOVED[text.get_text()]
            text.xyann = (dx, dy)  # type: ignore[attr-defined]  # Annotation offset, in points
            text.set_horizontalalignment(horizontal)
            text.set_verticalalignment(vertical)
            moved.append(text.get_text())
    if sorted(moved) != sorted(MOVED):
        raise SystemExit(f"expected to move {sorted(MOVED)} in the PQQ panel, moved {moved}")
    after = label_boxes(figure, axes)
    outside = [b for b in after if not b["inside"]]
    if outside:
        raise SystemExit(f"labels still outside their panel: {outside}")

    output_dir.mkdir(parents=True, exist_ok=True)
    png, pdf = output_dir / f"{STEM}.png", output_dir / f"{STEM}.pdf"
    figure.savefig(png, dpi=200, bbox_inches="tight")
    figure.savefig(pdf, bbox_inches="tight", metadata={"CreationDate": None, "ModDate": None})
    plt.close(figure)
    record = {
        "record_date": "2026-12-04",
        "change": "MPOB_041 and MPOB_045 labels in the PQQ panel moved left of their points; AUC axis in OD·h",
        "wrapper_sha256": sha256(Path(__file__)),
        "renderer_sha256": RENDERER_SHA256,
        "conditions_sha256": CONDITIONS_SHA256,
        "placed_png_sha256": sha256(placed),
        "replay_before_the_change_changed_pixels_vs_placed": replay_changed,
        "replay_before_the_change_byte_identical_to_placed": replay_identical,
        "statistics": statistics,
        "labels_outside_before": [b["label"] for b in before if not b["inside"]],
        "labels_after": after,
        "outputs_sha256": {png.name: sha256(png), pdf.name: sha256(pdf)},
    }
    (output_dir / "labels_inside.json").write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return record


def main() -> int:
    """Parse the arguments and render."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--renderer", type=Path, required=True)
    parser.add_argument("--placed", type=Path, required=True)
    parser.add_argument("--conditions", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    record = render(args.renderer.resolve(), args.placed.resolve(), args.conditions.resolve(), args.output_dir.resolve())
    print(json.dumps({k: record[k] for k in ("replay_before_the_change_changed_pixels_vs_placed",
                                             "labels_outside_before", "outputs_sha256")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
