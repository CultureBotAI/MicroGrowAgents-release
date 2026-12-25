"""Further split the cultivation figure into TWO single-panel figures, per PI
direction (2026-06-29):
  - Figure 5 = Biolog Odin growth curves + Δ AUC / Δ μ_max table (single panel)
  - Figure 7 = Orthogonal 48-well shaken-microplate validation + % change table
              (single panel; replaces "old Fig 7 MC Pareto", which becomes Fig 8)

Source images (already extracted from the gdoc):
  outputs/figure5_split/in/image3.png   (composite — left half = growth + table)
  outputs/figure5_split/in/image8.png   (48-well + table — used as-is)

Outputs:
  outputs/figure5_split/figure5_growth_only.png        (single panel, no label)
  outputs/figure5_split/figure7_48well_only.png        (single panel, no label)
  outputs/figure5_split/figure6_grid_narrow.png        (grid resized to fit page width)
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image

REPO = Path(__file__).resolve().parents[2]
IN_DIR = REPO / "outputs/figure5_split/in"
OUT = REPO / "outputs/figure5_split"

# Same split-x as split_figure5.py
SPLIT_X_FRAC = 0.420


def main() -> None:
    src_composite = Image.open(IN_DIR / "image3.png").convert("RGBA")
    src_48well = Image.open(IN_DIR / "image8.png").convert("RGBA")
    cw, ch = src_composite.size
    print(f"composite: {cw}×{ch}; 48-well: {src_48well.size}")

    # Figure 5: growth + table (left portion of composite); NO panel label since
    # it's now a single-panel figure
    split_x = int(cw * SPLIT_X_FRAC)
    growth_only = src_composite.crop((0, 0, split_x, ch))
    growth_only.save(OUT / "figure5_growth_only.png", dpi=(200, 200))
    growth_only.convert("RGB").save(OUT / "figure5_growth_only.pdf", resolution=200.0)
    print(f"wrote figure5_growth_only.{{png,pdf}}  ({growth_only.size})")

    # Figure 7: 48-well validation as-is (no label)
    src_48well.save(OUT / "figure7_48well_only.png", dpi=(200, 200))
    src_48well.convert("RGB").save(OUT / "figure7_48well_only.pdf", resolution=200.0)
    print(f"wrote figure7_48well_only.{{png,pdf}}  ({src_48well.size})")

    # Figure 6 (grid) cut-off fix: rescale to a max-1100px wide so it fits page
    # comfortably at the gdoc's default sizing. Keep aspect ratio.
    grid = Image.open(OUT / "figure5_grid.png").convert("RGBA")
    gw, gh = grid.size
    target_w = 1100
    if gw > target_w:
        scale = target_w / gw
        grid_resized = grid.resize((target_w, int(gh * scale)), Image.LANCZOS)
        grid_resized.save(OUT / "figure6_grid_narrow.png", dpi=(200, 200))
        grid_resized.convert("RGB").save(OUT / "figure6_grid_narrow.pdf", resolution=200.0)
        print(f"wrote figure6_grid_narrow.{{png,pdf}}  ({grid_resized.size}) — was {grid.size}")
    else:
        # already small enough
        grid.save(OUT / "figure6_grid_narrow.png", dpi=(200, 200))
        grid.convert("RGB").save(OUT / "figure6_grid_narrow.pdf", resolution=200.0)
        print(f"wrote figure6_grid_narrow.{{png,pdf}}  ({grid.size}) — unchanged")


if __name__ == "__main__":
    main()
