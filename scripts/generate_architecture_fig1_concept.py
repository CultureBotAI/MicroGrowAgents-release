#!/usr/bin/env python3
"""Generate manuscript Figure 1: the conceptual MicroGrowAgents framework.

Renders the layered "framework" diagram in the **true** house style of
``scripts/generate_architecture_diagrams_simplified.py`` (which produced
``microgrow_agents_architecture_simplified.svg``, later hand-polished to
``microgrow_agents_architecture_simplified_edit.svg``): translucent
``alpha=0.3`` colour-coded boxes, dashed-green external-data boxes, bold
dark-gray agent borders, colour-coded UPPERCASE layer titles, shaded background
bands, light connector arrows, a legend, and the "audits all layers" bracket.

Content is driven by ``docs/architecture/architecture_concept.json`` so the
figure conveys the *conceptual parts* (not all 24 agents / 43 skills — those
totals live in the legend). Beyond the original template it adds the three parts
that were missing — **Chemistry & Properties**, an **Experimental Design &
Optimization** layer, and an **Experimental Analysis & Interpretation** layer —
plus the **DBTL feedback loop** (Learn → Design) and the cross-cutting
**Research Auditor**.

Output to ``docs/architecture/``:
  * ``microgrow_agents_architecture_fig1_concept.svg`` (text kept as text)
  * ``microgrow_agents_architecture_fig1_concept.png`` (300 dpi)

Usage::

    uv run python scripts/generate_architecture_fig1_concept.py
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.patches as mpatches  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

plt.rcParams["svg.fonttype"] = "none"  # keep text as text (vector, editable)
plt.rcParams["svg.hashsalt"] = "microgrowagents-fig1"  # deterministic element ids (reproducible SVG)

REPO_ROOT = Path(__file__).resolve().parent.parent
CONCEPT_JSON = REPO_ROOT / "docs" / "architecture" / "architecture_concept.json"
OUT_DIR = REPO_ROOT / "docs" / "architecture"
OUT_STEM = "microgrow_agents_architecture_fig1_concept"
VALIDATOR = REPO_ROOT / "scripts" / "validate_architecture_taxonomy.py"

# --- True-style palette (from generate_architecture_diagrams_simplified.py) ---
SERVICE_GREEN = "#43A047"
AGENT_EDGE = "#37474f"

# Per-layer fill + title colour. Originals reused; two new layers add a teal and
# an indigo that sit naturally in the same palette.
LAYER_STYLE = {
    "DATA SOURCES (External)":               {"fill": "#64B5F6", "title": "#1565C0"},
    "CORE ANALYSIS AGENTS":                  {"fill": "#FFB74D", "title": "#FF8A65"},
    "SPECIALIZED ANALYSIS AGENTS":           {"fill": "#BA68C8", "title": "#6A1B9A"},
    "INTEGRATION & DECISION-MAKING AGENTS":  {"fill": "#FFB74D", "title": "#FF6F00"},
    "EXPERIMENTAL DESIGN & OPTIMIZATION":    {"fill": "#4DB6AC", "title": "#00897B"},
    "SUPPORT SERVICES":                      {"fill": "#43A047", "title": "#2E7D32"},
    "TASKS":                                 {"fill": "#E57373", "title": "#C62828"},
    "EXPERIMENTAL ANALYSIS & INTERPRETATION": {"fill": "#7986CB", "title": "#3949AB"},
}

# Canvas
XMIN, XMAX = 0.55, 10.45        # box row extent (widened to give boxes more room)
BAND_SPACING = 1.70
BOX_H = 0.80
TITLE_DY = 0.60                  # title above box row
ARROW = dict(arrowstyle="->", lw=1.5, color="#999999", alpha=0.35)

# Font sizes — enlarged for legibility when the figure is placed small (~1/4 of
# an 8.5x11 page). Box labels are the priority.
FS_TITLE = 18
FS_LAYER_TITLE = 16.5
FS_BOX = 12.5
FS_LEGEND_HEAD = 11
FS_LEGEND_ITEM = 9.5
FS_LEGEND_TOTALS = 9.5


def load_concept() -> dict:
    if not CONCEPT_JSON.exists():
        sys.exit(f"concept spec not found: {CONCEPT_JSON}")
    return json.loads(CONCEPT_JSON.read_text(encoding="utf-8"))


def wrap_words(label: str, max_chars: int = 12) -> str:
    """Wrap a friendly label to <=2 lines, returning a '\\n'-joined string."""
    words = label.split()
    lines, cur = [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > max_chars:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    if cur:
        lines.append(cur)
    return "\n".join(lines)


def _row_centers(n: int) -> list[float]:
    cell = (XMAX - XMIN) / n
    return [XMIN + cell * (i + 0.5) for i in range(n)]


def _box_halfwidth(n: int, kind: str) -> float:
    cell = (XMAX - XMIN) / n
    cap = {"task": 1.30, "support": 1.0}.get(kind, 1.0)
    return min(cap, cell * 0.44)


def _draw_box(ax, x, y, hw, kind, fill, is_auditor=False):
    if kind == "data":
        edge, lw, ls, alpha = SERVICE_GREEN, 5, "--", 0.3
    elif kind in ("agent", "analysis"):
        edge, lw, ls, alpha = AGENT_EDGE, 4, "solid", 0.32
    elif kind == "support":
        if is_auditor:
            edge, lw, alpha = AGENT_EDGE, 4, 0.45
        else:
            edge, lw, alpha = "white", 2, 0.3
        ls = "solid"
    else:  # task
        edge, lw, ls, alpha = "white", 2, "solid", 0.3
    ax.add_patch(FancyBboxPatch(
        (x - hw, y - BOX_H / 2), 2 * hw, BOX_H, boxstyle="round,pad=0.05",
        facecolor=fill, edgecolor=edge, linewidth=lw, linestyle=ls, alpha=alpha, zorder=2))


def _fan(ax, upper_c, y_u, lower_c, y_l, style):
    for ux in upper_c:
        lx = min(lower_c, key=lambda c: abs(c - ux))
        ax.annotate("", xy=(lx, y_l + BOX_H / 2 + 0.02),
                    xytext=(ux, y_u - BOX_H / 2 - 0.02), arrowprops=style)


def render(concept: dict) -> Path:
    layers = concept["layers"]
    totals = concept["totals"]
    n_bands = len(layers)

    y_top = 0.9 + (n_bands - 1) * BAND_SPACING
    ys = {ly["name"]: y_top - i * BAND_SPACING for i, ly in enumerate(layers)}
    centers = {ly["name"]: _row_centers(len(ly["boxes"])) for ly in layers}

    fig, ax = plt.subplots(figsize=(11, 1.80 * n_bands + 1.2), facecolor="white")
    ax.set_xlim(0, 11)
    ax.set_ylim(min(ys.values()) - 0.9, y_top + 2.15)
    ax.axis("off")

    # Title (subtitle intentionally omitted)
    ax.text(5.5, y_top + 1.55, concept["title"], fontsize=FS_TITLE, fontweight="bold",
            ha="center", va="top")

    # Background bands (data = light green; agent stack = light gray)
    data_y = ys["DATA SOURCES (External)"]
    ax.add_patch(mpatches.Rectangle((0.3, data_y - 0.55), 10.4, 1.05,
                 facecolor="#E8F5E9", edgecolor="none", alpha=0.6, zorder=0))
    agent_top = ys["CORE ANALYSIS AGENTS"] + 0.5
    agent_bot = ys["EXPERIMENTAL DESIGN & OPTIMIZATION"] - 0.55
    ax.add_patch(mpatches.Rectangle((0.3, agent_bot), 10.4, agent_top - agent_bot,
                 facecolor="#F5F5F5", edgecolor="none", alpha=0.7, zorder=0))

    # Layers
    for ly in layers:
        name, kind, boxes = ly["name"], ly["kind"], ly["boxes"]
        y = ys[name]
        style = LAYER_STYLE.get(name, {"fill": "#BDBDBD", "title": "#444444"})
        ax.text(5.5, y + TITLE_DY, name, fontsize=FS_LAYER_TITLE, fontweight="bold",
                ha="center", color=style["title"], zorder=100)
        hw = _box_halfwidth(len(boxes), kind)
        for x, box in zip(centers[name], boxes):
            is_aud = box == concept.get("cross_cutting", {}).get("box")
            _draw_box(ax, x, y, hw, kind, style["fill"], is_auditor=is_aud)
            ax.text(x, y, wrap_words(box, max_chars=11), fontsize=FS_BOX, ha="center",
                    va="center", color="#222222", fontweight="bold", zorder=50)

    # Forward connector arrows (each box -> nearest box in the next layer)
    forward = [
        ("DATA SOURCES (External)", "CORE ANALYSIS AGENTS"),
        ("CORE ANALYSIS AGENTS", "SPECIALIZED ANALYSIS AGENTS"),
        ("SPECIALIZED ANALYSIS AGENTS", "INTEGRATION & DECISION-MAKING AGENTS"),
        ("INTEGRATION & DECISION-MAKING AGENTS", "EXPERIMENTAL DESIGN & OPTIMIZATION"),
        ("EXPERIMENTAL DESIGN & OPTIMIZATION", "TASKS"),
        ("TASKS", "EXPERIMENTAL ANALYSIS & INTERPRETATION"),
    ]
    for up, lo in forward:
        if up in ys and lo in ys:
            _fan(ax, centers[up], ys[up], centers[lo], ys[lo], ARROW)

    # Legend: top-right corner, above the data band, on a white card so it never
    # collides with the data-source boxes or the (centered) subtitle.
    lx = 8.2
    card_top = y_top + 2.05
    ax.add_patch(FancyBboxPatch((lx - 0.14, card_top - 1.18), 2.85, 1.18,
                 boxstyle="round,pad=0.03", facecolor="white", edgecolor="#cccccc",
                 linewidth=1.0, alpha=0.95, zorder=110))
    ax.text(lx, card_top - 0.20, "Legend", fontsize=FS_LEGEND_HEAD, fontweight="bold",
            ha="left", color="#333", zorder=111)
    ax.add_patch(FancyBboxPatch((lx, card_top - 0.58), 0.30, 0.18, boxstyle="round,pad=0.02",
                 facecolor="none", edgecolor=SERVICE_GREEN, linewidth=3, linestyle="--", zorder=111))
    ax.text(lx + 0.44, card_top - 0.49, "External Data", fontsize=FS_LEGEND_ITEM, ha="left", va="center", color="#333", zorder=111)
    ax.add_patch(FancyBboxPatch((lx, card_top - 0.88), 0.30, 0.18, boxstyle="round,pad=0.02",
                 facecolor="none", edgecolor=AGENT_EDGE, linewidth=4, zorder=111))
    ax.text(lx + 0.44, card_top - 0.79, "AI Agents", fontsize=FS_LEGEND_ITEM, ha="left", va="center", color="#333", zorder=111)
    ax.text(lx, card_top - 1.09,
            f"{totals['agents']} agents · {totals['skills']} skills · {totals['categories']} categories",
            fontsize=FS_LEGEND_TOTALS, ha="left", va="center", color="#333", fontweight="bold", zorder=111)

    plt.tight_layout()
    svg_path = OUT_DIR / f"{OUT_STEM}.svg"
    png_path = OUT_DIR / f"{OUT_STEM}.png"
    # metadata Date=None keeps the SVG byte-reproducible across runs
    plt.savefig(svg_path, bbox_inches="tight", facecolor="white", metadata={"Date": None})
    plt.savefig(png_path, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close()
    print(f"✓ wrote {svg_path.relative_to(REPO_ROOT)}")
    print(f"✓ wrote {png_path.relative_to(REPO_ROOT)}")
    return svg_path


def main() -> int:
    concept = load_concept()
    svg_path = render(concept)
    print("\nValidating rendered SVG against conceptual spec ...")
    result = subprocess.run(
        [sys.executable, str(VALIDATOR), "--check-concept-svg", str(svg_path),
         "--no-write", "--quiet"],
    )
    if result.returncode != 0:
        print("✗ rendered SVG failed conceptual validation", file=sys.stderr)
        return 1
    print("✓ Figure 1 (conceptual framework, true style) rendered and validated")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
