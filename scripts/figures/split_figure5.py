"""Split the existing Figure 5 composite into:
  - new Figure 5 = response-surface grid ONLY (right portion of image3.png)
  - new Figure 6 = growth curves + Δ-table (left portion of image3.png) on top,
                   and the 48-well validation (image8.png) on bottom,
                   with (A) and (B) overlay labels.

Inputs (extracted from the live gdoc DOCX, copied here for traceability):
  outputs/figure5_split/in/image3.png  = composite (growth+table left, grid right)
  outputs/figure5_split/in/image8.png  = 48-well validation curves + % table

Outputs:
  outputs/figure5_split/figure5_grid.{png,pdf}
  outputs/figure5_split/figure6_validation.{png,pdf}

Driven by reviewer-panel request (Ning Sun, 2026-06-25):
  - "Need (A), (B), (C) labels in the figure."
  - "figure 5 is too big. Suggest to split it into two figures with the first
     one only showing the grid mapping and rest on a separate figure."
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

REPO = Path(__file__).resolve().parents[2]
IN_DIR = REPO / "outputs/figure5_split/in"
OUT = REPO / "outputs/figure5_split"
OUT.mkdir(parents=True, exist_ok=True)
IN_DIR.mkdir(parents=True, exist_ok=True)

# Source files. These should be copied from the gdoc extract before running.
SRC_COMPOSITE = IN_DIR / "image3.png"   # growth+table on left, grid on right
SRC_48WELL = IN_DIR / "image8.png"      # 48-well validation curves + table

# Where the composite splits visually. image3.png is 2048×1200; the response
# surface grid occupies roughly the right 58% of the canvas. Tweak if needed
# after a first render.
SPLIT_X_FRAC = 0.420  # left portion (panel A material) ends at this fraction


def get_label_font(size: int) -> ImageFont.ImageFont:
    """Try common system fonts; fall back to PIL default."""
    for candidate in [
        "/System/Library/Fonts/Helvetica.ttc",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/Library/Fonts/Arial Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVu-Sans-Bold.ttf",
    ]:
        if Path(candidate).exists():
            try:
                return ImageFont.truetype(candidate, size)
            except Exception:
                continue
    return ImageFont.load_default()


def add_label(img: Image.Image, letter: str, *, pad: int = 20) -> Image.Image:
    """Draw a bold "(letter)" in the top-left corner of img."""
    out = img.copy()
    draw = ImageDraw.Draw(out)
    font_size = max(28, img.height // 24)
    font = get_label_font(font_size)
    text = f"({letter})"
    # White rectangle background for legibility against varied panels
    bbox = draw.textbbox((pad, pad), text, font=font)
    pad_box = 8
    draw.rectangle(
        (bbox[0] - pad_box, bbox[1] - pad_box, bbox[2] + pad_box, bbox[3] + pad_box),
        fill=(255, 255, 255, 230),
        outline=(0, 0, 0, 255),
        width=2,
    )
    draw.text((pad, pad), text, fill=(0, 0, 0, 255), font=font)
    return out


def main() -> None:
    if not SRC_COMPOSITE.exists():
        raise SystemExit(
            f"Source composite not found at {SRC_COMPOSITE}. Copy image3.png from "
            "the gdoc extract there (e.g., from /tmp/gdoc_images/word/media/image3.png)."
        )
    if not SRC_48WELL.exists():
        raise SystemExit(
            f"Source 48-well image not found at {SRC_48WELL}. Copy image8.png from "
            "the gdoc extract there (e.g., from /tmp/gdoc_images/word/media/image8.png)."
        )

    composite = Image.open(SRC_COMPOSITE).convert("RGBA")
    w48 = Image.open(SRC_48WELL).convert("RGBA")
    cw, ch = composite.size
    print(f"composite: {cw}×{ch}; 48-well: {w48.size}")

    # ------------------------------------------------------------------
    # New Figure 5 — response-surface grid ONLY (right portion)
    # ------------------------------------------------------------------
    split_x = int(cw * SPLIT_X_FRAC)
    grid_only = composite.crop((split_x, 0, cw, ch))
    grid_only.save(OUT / "figure5_grid.png", dpi=(200, 200))
    # PDF via PIL
    grid_only.convert("RGB").save(OUT / "figure5_grid.pdf", resolution=200.0)
    print(f"wrote figure5_grid.{{png,pdf}}  ({grid_only.size})")

    # ------------------------------------------------------------------
    # New Figure 6 — Panel A = growth curves + table (left of composite),
    #                Panel B = 48-well validation (image8.png), stacked vertically.
    # Add (A) and (B) labels on each panel.
    # ------------------------------------------------------------------
    panel_a = composite.crop((0, 0, split_x, ch))
    panel_a = add_label(panel_a, "A", pad=24)
    panel_b = add_label(w48, "B", pad=24)

    # Keep panels at their natural pixel sizes (no rescaling — preserves
    # content density). Center each horizontally on a canvas as wide as
    # the wider panel.
    canvas_w = max(panel_a.width, panel_b.width)
    gap = 40
    canvas_h = panel_a.height + gap + panel_b.height
    combined = Image.new("RGBA", (canvas_w, canvas_h), (255, 255, 255, 255))
    a_x = (canvas_w - panel_a.width) // 2
    b_x = (canvas_w - panel_b.width) // 2
    combined.paste(panel_a, (a_x, 0))
    combined.paste(panel_b, (b_x, panel_a.height + gap))
    combined.save(OUT / "figure6_validation.png", dpi=(200, 200))
    combined.convert("RGB").save(OUT / "figure6_validation.pdf", resolution=200.0)
    print(f"wrote figure6_validation.{{png,pdf}}  ({combined.size})")


if __name__ == "__main__":
    main()
