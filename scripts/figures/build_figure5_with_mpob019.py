"""Build a new Figure 5 with two panels:
  Panel A — existing top-5 growth curves + Δ-table (image file `figure5_growth_only.png`)
  Panel B — MPOB_019 growth curve + Nd depletion-and-rebound trace, framing the
             chemistry-confounded lowest-Nd trade-off winner.

Motivation: Ceci Martinez-Gomez pointed out (gdoc comment AAAB9L7q41s) that
MPOB_019 was mentioned in captions but not visible in the top-5 growth panel.
MPOB_019 is a legitimate two-objective Pareto winner (rank 1 of 70 on residual
Nd; rank 15-18 on OD600), so it belongs alongside the top-5 biomass conditions
in Figure 5, but as its own sub-panel that also foregrounds the chemistry
caveat (t2 → t3 Nd rebound = NdPO_4 precipitation shifting back into solution).
"""

from __future__ import annotations

from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from PIL import Image

mpl.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9,
    "axes.titlesize": 10,
    "axes.labelsize": 9,
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
    "legend.fontsize": 7.5,
})

REPO = Path(__file__).resolve().parents[2]
DATA = REPO / "outputs/figure5_mpob019_panel"
SRC_A = REPO / "outputs/figure5_split/figure5_growth_only.png"
OUT = REPO / "outputs/figure5_with_mpob019"
OUT.mkdir(parents=True, exist_ok=True)


def build_panel_b() -> Image.Image:
    """Render MPOB_019 growth curve + Nd time-course into a single PIL image."""
    mpob = pd.read_csv(DATA / "mpob019_growth_740nm_p1.csv")
    ctrl = pd.read_csv(DATA / "ctrl_media_growth_740nm_p1.csv")
    nd = pd.read_csv(DATA / "mpob019_nd_timecourse.csv")

    fig, (ax_growth, ax_nd) = plt.subplots(
        1, 2, figsize=(9.5, 2.9),
        gridspec_kw={"width_ratios": [1.7, 1.0], "wspace": 0.32},
    )

    # -------- Left: growth curves --------
    hours = mpob["hours"].values
    mpob_wells = [c for c in mpob.columns if c != "hours"]
    ctrl_wells = [c for c in ctrl.columns if c != "hours"]

    mpob_arr = mpob[mpob_wells].astype(float).values  # (T, 4)
    ctrl_arr = ctrl[ctrl_wells].astype(float).values

    mpob_mean = mpob_arr.mean(axis=1)
    mpob_std = mpob_arr.std(axis=1)
    ctrl_mean = ctrl_arr.mean(axis=1)
    ctrl_std = ctrl_arr.std(axis=1)

    ax_growth.plot(hours, mpob_mean, color="#d95f02", lw=1.7,
                   label=f"MPOB_019 (n={len(mpob_wells)})")
    ax_growth.fill_between(hours, mpob_mean - mpob_std, mpob_mean + mpob_std,
                            color="#d95f02", alpha=0.22, linewidth=0)
    ax_growth.plot(hours, ctrl_mean, color="#666", lw=1.3, linestyle="--",
                   label=f"ctrl_media (n={len(ctrl_wells)})")
    ax_growth.fill_between(hours, ctrl_mean - ctrl_std, ctrl_mean + ctrl_std,
                            color="#666", alpha=0.15, linewidth=0)

    ax_growth.set_xlabel("Time (h)")
    ax_growth.set_ylabel("OD₇₄₀ (baseline-subtracted)")
    ax_growth.set_title("MPOB_019 vs ctrl_media (740 nm, Plate 1, mean ± SD)",
                        fontsize=9)
    ax_growth.legend(loc="lower right", frameon=True, framealpha=0.9)
    ax_growth.grid(True, alpha=0.3)
    ax_growth.spines[["top", "right"]].set_visible(False)

    # -------- Right: Nd depletion / rebound --------
    tps = nd["timepoint"].tolist()  # ["t1","t2","t3"]
    valid = nd["MPOB_019_mean"].notna()
    tps_v = [t for t, v in zip(tps, valid) if v]
    x = np.arange(len(tps_v))
    width = 0.35
    m019_means = nd.loc[valid, "MPOB_019_mean"].values
    m019_stds = nd.loc[valid, "MPOB_019_std"].values
    ctrl_means = nd.loc[valid, "ctrl_media_mean"].values
    ctrl_stds = nd.loc[valid, "ctrl_media_std"].values

    ax_nd.bar(x - width / 2, m019_means, width, yerr=m019_stds, capsize=3,
              color="#d95f02", edgecolor="black", linewidth=0.5,
              label="MPOB_019")
    ax_nd.bar(x + width / 2, ctrl_means, width, yerr=ctrl_stds, capsize=3,
              color="#bbbbbb", edgecolor="black", linewidth=0.5,
              label="ctrl_media")

    ax_nd.set_xticks(x)
    ax_nd.set_xticklabels(tps_v)
    ax_nd.set_ylabel("Residual Nd (µM)")
    ax_nd.set_title("Residual Nd at t2/t3 — rebound signals chemistry",
                    fontsize=9)
    ax_nd.grid(True, axis="y", alpha=0.3)
    ax_nd.spines[["top", "right"]].set_visible(False)
    ax_nd.legend(loc="upper left", frameon=True, framealpha=0.9)

    # Annotate the rebound
    if len(tps_v) >= 2:
        t2_val = m019_means[tps_v.index("t2")] if "t2" in tps_v else None
        t3_val = m019_means[tps_v.index("t3")] if "t3" in tps_v else None
        if t2_val is not None and t3_val is not None:
            ax_nd.annotate(
                f"Nd rises {t2_val:.2f} → {t3_val:.2f} µM\n"
                f"(NdPO₄ dissolves as phosphate is\n"
                f"consumed — Q/Ksp = 4.76)",
                xy=(tps_v.index("t3") - width / 2, t3_val),
                xytext=(0.55, 0.82), textcoords="axes fraction",
                fontsize=6.8, ha="left", va="top", color="#333",
                bbox=dict(boxstyle="round,pad=0.28", facecolor="#fff7e6",
                          edgecolor="#d95f02", linewidth=0.6),
                arrowprops=dict(arrowstyle="->", lw=0.6, color="#d95f02"),
            )

    plt.tight_layout()
    tmp = OUT / "panel_b_mpob019.png"
    fig.savefig(tmp, dpi=200, bbox_inches="tight")
    fig.savefig(OUT / "panel_b_mpob019.pdf", bbox_inches="tight")
    plt.close(fig)
    return Image.open(tmp).convert("RGBA")


def main() -> None:
    if not SRC_A.exists():
        raise SystemExit(f"Missing Panel A source: {SRC_A}")
    panel_a = Image.open(SRC_A).convert("RGBA")

    # Add "(A)" and "(B)" overlays to each panel — reuse the label helper from
    # split_figure5.py. Import lazily to avoid a hard dep on that module.
    from PIL import ImageDraw, ImageFont

    def get_label_font(size: int) -> ImageFont.ImageFont:
        for candidate in [
            "/System/Library/Fonts/Helvetica.ttc",
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVu-Sans-Bold.ttf",
        ]:
            if Path(candidate).exists():
                try:
                    return ImageFont.truetype(candidate, size)
                except Exception:
                    continue
        return ImageFont.load_default()

    def add_label(img: Image.Image, letter: str, pad: int = 24) -> Image.Image:
        out = img.copy()
        draw = ImageDraw.Draw(out)
        font_size = max(28, img.height // 26)
        font = get_label_font(font_size)
        text = f"({letter})"
        bbox = draw.textbbox((pad, pad), text, font=font)
        pb = 8
        draw.rectangle(
            (bbox[0] - pb, bbox[1] - pb, bbox[2] + pb, bbox[3] + pb),
            fill=(255, 255, 255, 230), outline=(0, 0, 0, 255), width=2,
        )
        draw.text((pad, pad), text, fill=(0, 0, 0, 255), font=font)
        return out

    panel_a_lab = add_label(panel_a, "A", pad=28)
    panel_b_raw = build_panel_b()
    panel_b_lab = add_label(panel_b_raw, "B", pad=20)

    # Stack panels vertically on a common canvas. Keep native pixel sizes;
    # center each horizontally on a canvas as wide as the wider panel.
    canvas_w = max(panel_a_lab.width, panel_b_lab.width)
    gap = 30
    canvas_h = panel_a_lab.height + gap + panel_b_lab.height
    combined = Image.new("RGBA", (canvas_w, canvas_h), (255, 255, 255, 255))
    combined.paste(panel_a_lab, ((canvas_w - panel_a_lab.width) // 2, 0))
    combined.paste(panel_b_lab, ((canvas_w - panel_b_lab.width) // 2,
                                 panel_a_lab.height + gap))

    out_png = OUT / "figure5_with_mpob019.png"
    combined.save(out_png, dpi=(200, 200))
    combined.convert("RGB").save(OUT / "figure5_with_mpob019.pdf", resolution=200.0)
    print(f"wrote {out_png} ({combined.size})")


if __name__ == "__main__":
    main()
