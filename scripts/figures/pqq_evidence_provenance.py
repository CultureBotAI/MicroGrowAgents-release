#!/usr/bin/env python3
"""PQQ evidence provenance: data resources, the agent's steps that used them, and the evidence categories.

Purpose: draw the PQQ evidence provenance chart (main-text Figure 4 as numbered on 2026-11-19)
from the tracked PQQ evidence record. Ported on 2026-11-19 (#1652) from the generator the manuscript
session wrote on 2026-11-16. Redrawn on 2026-12-03 in three rows at the owner's request, with two edges the
port lacked (#1909). Redrawn on 2026-12-08 without two boxes, at the owner's decision (#2044): the genome
annotation (Bakta) and the curated fact sheet, with their resources and three dashed edges. The agent's run
opened neither (``provenance/reproduction/pqq_fact_sheet_origin_2026-12-08.json``), and the record cites
neither. The middle row's label became "Agent steps", since no box is a separate tool any more.
``provenance/reproduction/`` holds the summary of the current run, which pins this file's bytes,
the summary of the run of 2026-12-03, and the port's comparison with the original.

Method:
- The heatmap row is read from the record's ``evidence_sources_pqq.tsv``; every category score
  must equal its score in ``pqq_evidence_details.json``.
- Each edge (component -> category) is declared in ``EDGES`` with the record entry that supports
  it. Every edge is *solid*: a source cited in the record, checked against that source's ``type``.
  An edge of any other style stops the run, so content the record does not cite cannot be drawn.
- Arrows from resources are dotted: they show what was searched or used, not what the record cites.
  The agent saw the papers and the PDB entry only as web-search results.
- A box is labelled as the Claude agent's work only if the tracked record of the agent's run
  (``pqq_evidence_agent_run_2026-02-25.json``) holds a search of that kind. Reasoning needs no
  search: it is the same agent's text in the record. No agent of this repository ran, so none is named.
- The agent's prompt named eight categories and expected a score of 1 for each, before any search ran.
  All seven marked categories are among them, and every unmarked one was fixed at 0. The run's record
  lists them (``categories_the_prompt_expected_to_score_1``, ``scores_fixed_by_the_prompt``).
- The chart shows what the record cites, not whether a citation is right; #1912 lists the weak ones.
- Coverage: every marked category has at least one edge. An edge to an unmarked category, a changed
  input hash or a failed check stops the run.
- The JSON names ``Established_Biochemistry`` twice. The first entry holds its three sources; the second
  says "Already counted above" and holds none. The first is read (#1909). Until 2026-12-03 the second
  was, so the category was drawn as having no source of its own. Its second source, three EC numbers, has no
  arrow: its type, "Biochemistry", belongs to no box.

Inputs (read only), relative to ``--repo-root``:
- ``provenance/reproduction/pqq_evidence_record/``: tracked copies of the record's TSV and JSON;
- ``provenance/reproduction/pqq_evidence_agent_run_2026-02-25.json``.

Outputs, written to ``--output-dir``; the run refuses if any of the four names exists there,
even as a dangling symlink and even with ``--no-figure``:
``pqq_evidence_provenance.png`` and ``.pdf``, ``edges.tsv`` (12 edges) and
``summary.json`` (this script's hash, input and output hashes, marked categories, the boxes, and the
Python, matplotlib, numpy and Pillow versions of the run, which draw the images when they are
drawn). Everything that can fail is computed before the first write.

Serves: release work package 7. Date: 2026-11-19; redrawn 2026-12-03 and 2026-12-08.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import to_rgb  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Patch, Rectangle  # noqa: E402

RECORD = "provenance/reproduction/pqq_evidence_record/"
INPUTS = {
    "tsv": (RECORD + "evidence_sources_pqq.tsv", "d5a7b802526cdcbb3db3ba0fb9fb319eb67c796b97696cf5a427bccf4a6df239"),
    "json": (RECORD + "pqq_evidence_details.json", "f39c3820734aea0ec69d4f277db18c0502c59bdcdc5f2fb3bc3f753d350d1afa"),
    "agent_run": ("provenance/reproduction/pqq_evidence_agent_run_2026-02-25.json",
                  "48c50493909943cef40f96ded7f36aa84e318a9462c8b68b3a18b9a319b3cd61"),
}

FIGURE_NAME = "pqq_evidence_provenance.png"
EDGES_NAME = "edges.tsv"
SUMMARY_NAME = "summary.json"
OUTPUT_NAMES = (FIGURE_NAME, FIGURE_NAME.replace(".png", ".pdf"), EDGES_NAME, SUMMARY_NAME)

# Heatmap columns: (TSV column, display label, colour family). REE_Chemistry is 0 and is not shown.
COLUMNS = [
    ("Embedding_Similarity", "Chemical\nrelations\n(ChEBI)", "kg"),
    ("Genome_Annotation", "Genome\nannotation", "gen"),
    ("Metabolic_Gap_Analysis", "Metabolic\ngap\nanalysis", "gen"),
    ("TCA_Pathway", "TCA\npathway", "gen"),
    ("C1_Pathway", "C1\npathway", "gen"),
    ("Published_Media", "Published\nmedia", "pub"),
    ("Experimental_Quintile", "Expt.\nquintile", "exp"),
    ("Experimental_Correlation", "Expt.\ncorre-\nlation", "exp"),
    ("Established_Biochemistry", "Estab-\nlished\nbiochem.", "bio"),
    ("LLM_Inference", "LLM\ninference", "llm"),
]
FILL = {"kg": "#A8BCE3", "gen": "#9FCDA9", "pub": "#E8B4B8", "exp": "#F2C08F", "bio": "#D6B4A2", "llm": "#E3A1AA"}
FAMILY_LABEL = {"kg": "Knowledge graph", "gen": "Genomic / metabolic", "pub": "Published media",
                "exp": "Experimental", "bio": "Established biochemistry", "llm": "LLM inference"}
UNMARKED = "#E4E4E4"

# The agent's steps: (key, title, subtitle, colour), left to right by the mean position of their
# target cells, to limit crossings. Each is the recorded agent's work (#2044).
DOTTED = (0, (1, 1.2))
AGENT, AGENT_MODEL = "Claude agent", "claude-sonnet-4-5"
COMPONENTS = [
    ("kg", "KG-Microbe\nterm lookup", AGENT, "#3B64AD"),
    ("lit", "Literature\nsearch", AGENT, "#B85512"),
    ("llm", "LLM\nreasoning", AGENT, "#7B2D5B"),
]
# Components that are the agent's work, and the kind of recorded search each needs. Reasoning needs none.
AGENT_WORK = {"kg": "graph search", "lit": "literature search", "llm": None}

# Data resources: (component that used it, title, subtitle).
RESOURCES = [
    ("kg", "KG-Microbe", "ChEBI · GO ·\nUniPathway"),
    ("lit", "Papers", "6 cited"),
    ("lit", "PDB", "6OC6"),
    ("llm", "Claude", "Sonnet 4.5"),
]

# Edges: (component, TSV column, style, support). Every edge is 'solid': its support names the record's
# source entries. The style column is kept so that edges.tsv keeps its four columns.
EDGES = [
    ("kg", "Embedding_Similarity", "solid", "record: KG-Microbe CHEBI:25622 class; related compounds CHEBI:18356, 48452, 58442"),
    ("llm", "Embedding_Similarity", "solid", "record: Reasoning entry (quinone-cofactor structural similarity)"),
    ("kg", "Genome_Annotation", "solid", "record: KG-Microbe UPA:UPA00539"),
    ("lit", "Genome_Annotation", "solid", "record: PMID 8132470, PMID 9043136"),
    ("kg", "Metabolic_Gap_Analysis", "solid", "record: KG-Microbe GO:0018189 linked to UPA:UPA00539"),
    ("lit", "Metabolic_Gap_Analysis", "solid", 'record: PMID 8002620; "GapMind-like" gene list from search results'),
    ("kg", "C1_Pathway", "solid", "record: KG-Microbe GO:0052934 (methanol dehydrogenase is GO:0052933)"),
    ("lit", "C1_Pathway", "solid", "record: Vu et al. 2016 (doi 10.1128/JB.00937-15); PDB 6OC6"),
    ("lit", "Published_Media", "solid", "record: PMID 8132470; doi 10.1186/1752-0509-5-189"),
    ("kg", "Established_Biochemistry", "solid", "record: KG-Microbe CHEBI:26461"),
    ("lit", "Established_Biochemistry", "solid", "record: doi 10.1038/s41467-025-61958-w"),
    ("llm", "LLM_Inference", "solid", "record: Reasoning chain"),
]
RECORD_TYPES = {"kg": {"KG-Microbe"}, "lit": {"Literature", "Structure", "GapMind-like analysis"}, "llm": {"Reasoning"}}


def component_table() -> list[dict[str, Any]]:
    """Each box of the middle row: its name, whether it is the agent's work, and its resources."""
    return [{"component": key, "name": " ".join(title.split()), "agent": subtitle == AGENT,
             "resources": [" ".join(f"{name} {sub}".split()) for component, name, sub in RESOURCES if component == key]}
            for key, title, subtitle, _ in COMPONENTS]


def sha256_file(path: Path) -> str:
    """Return the SHA-256 of a file's bytes."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_and_check(repo_root: Path) -> tuple[dict[str, int], dict[str, Any]]:
    """Verify the inputs and the edge table; return the heatmap row and the record."""
    for key, (rel, digest) in INPUTS.items():
        got = sha256_file(repo_root / rel)
        if got != digest:
            raise SystemExit(f"{key}: {rel} changed ({got})")
    with open(repo_root / INPUTS["tsv"][0], encoding="utf-8") as fh:
        row = next(r for r in csv.DictReader(fh, delimiter="\t") if r["Ingredient"] == "PQQ")
    values = {c: int(row[c]) for c, _, _ in COLUMNS}
    if int(row["REE_Chemistry"]) != 0:
        raise SystemExit("REE_Chemistry is marked; the chart does not show that column")
    text = (repo_root / INPUTS["json"][0]).read_text(encoding="utf-8")
    # The first of two entries with one name is the one that holds the sources.
    rec = json.loads(text, object_pairs_hook=lambda pairs: dict(reversed(pairs)))["evidence_categories"]
    for c, _, _ in COLUMNS:
        if rec[c]["score"] != values[c]:
            raise SystemExit(f"{c}: TSV {values[c]} vs JSON {rec[c]['score']}")
    for comp, col, style, _ in EDGES:
        if values[col] != 1:
            raise SystemExit(f"edge to unmarked {col}")
        if style != "solid":
            raise SystemExit(f"{comp}->{col}: only edges the record cites are drawn, and '{style}' is not one")
        types = {s.get("type") for s in rec[col]["sources"]}
        if not types & RECORD_TYPES[comp]:
            raise SystemExit(f"{comp}->{col}: record types {types}")
    agent_run = json.loads((repo_root / INPUTS["agent_run"][0]).read_text(encoding="utf-8"))
    searches = agent_run["searches"]
    if not agent_run["model"].startswith(AGENT_MODEL):
        raise SystemExit(f"the agent ran {agent_run['model']}, not {AGENT_MODEL}")
    if {key for key, _, subtitle, _ in COMPONENTS if subtitle == AGENT} != set(AGENT_WORK):
        raise SystemExit("a box is labelled as the agent's work without an entry in AGENT_WORK, or the reverse")
    for key, kind in AGENT_WORK.items():
        if kind and not any(s["kind"] == kind and s["evidence_identifiers_returned"] for s in searches):
            raise SystemExit(f"{key}: no {kind} in the record of the agent's run")
    return values, rec


def check_coverage(marked: dict[str, int]) -> int:
    """Every marked category has an edge; return the marked count."""
    for c, _, _ in COLUMNS:
        if marked[c] and not any(e[1] == c for e in EDGES):
            raise SystemExit(f"{c} is marked but has no line")
    return sum(marked.values())


def draw(values: dict[str, int]) -> tuple[Figure, int]:
    """Draw the chart; return the figure and the number of marked categories."""
    marked = dict(values)
    n_marked = check_coverage(marked)

    W, H = 6.5, 3.86
    fig = plt.figure(figsize=(W, H), dpi=300)
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.axis("off")
    plt.rcParams["font.family"] = "DejaVu Sans"

    # heatmap geometry (inches)
    left, cw, ch = 0.66, 0.5, 0.34
    y_cell = 1.02
    ncol = len(COLUMNS)
    xs = {c: left + i * cw + cw / 2 for i, (c, _, _) in enumerate(COLUMNS)}
    ax.text(left - 0.08, y_cell + ch / 2, "PQQ", ha="right", va="center", fontsize=8, fontweight="bold")
    y_box, bh = 2.29, 0.5
    y_res, rh = 3.17, 0.5
    for y, name in ((y_box + bh / 2, "Agent\nsteps"), (y_res + rh / 2, "Data\nresources")):
        ax.text(left - 0.08, y, name, ha="right", va="center", fontsize=6, fontweight="bold", color="#333333")
    for i, (c, label, fam) in enumerate(COLUMNS):
        x0 = left + i * cw
        ax.add_patch(Rectangle((x0, y_cell), cw, ch, facecolor=FILL[fam] if marked[c] else UNMARKED, edgecolor="white",
                               lw=1.2, zorder=2))
        ax.text(x0 + cw / 2, y_cell - 0.06, label, ha="center", va="top", fontsize=6.0, linespacing=1.05,
                color="#222222")
    xc = left + ncol * cw + 0.06
    ax.add_patch(Rectangle((xc, y_cell), cw, ch, facecolor="#B22222", edgecolor="white", lw=1.2, zorder=2))
    ax.text(xc + cw / 2, y_cell + ch / 2, str(n_marked), ha="center", va="center", fontsize=9, color="white",
            fontweight="bold", zorder=3)
    ax.text(xc + cw / 2, y_cell - 0.06, "Marked\ncate-\ngories", ha="center", va="top", fontsize=6.0,
            linespacing=1.05, color="#222222")

    # the agent's steps, and above each one its resources
    span_l, span_r = left, xc + cw
    bw = 1.0
    gap = ((span_r - span_l) - len(COMPONENTS) * bw) / (len(COMPONENTS) - 1)
    comp_x = {}

    def box(x0: float, y0: float, width: float, height: float, colour: Any, title: str, sub: str, ink: str) -> None:
        ax.add_patch(FancyBboxPatch((x0, y0), width, height, boxstyle="round,pad=0.0,rounding_size=0.06",
                                    facecolor=colour, edgecolor="none", zorder=4))
        above, below = 0.1 * (title.count("\n") + 1), 0.09 * (sub.count("\n") + 1)  # inches of title and subtitle
        split = y0 + (height - above - below) / 2 + below
        ax.text(x0 + width / 2, split + 0.005, title, ha="center", va="bottom", fontsize=6.6, linespacing=1.0,
                fontweight="bold", color=ink, zorder=5)
        ax.text(x0 + width / 2, split - 0.015, sub, ha="center", va="top", fontsize=6, linespacing=1.0, color=ink, zorder=5)

    for i, (key, title, sub, col) in enumerate(COMPONENTS):
        x0 = span_l + i * (bw + gap)
        comp_x[key] = x0 + bw / 2
        box(x0, y_box, bw, bh, col, title, sub, "white")
        own = [(name, detail) for component, name, detail in RESOURCES if component == key]
        width = (bw - 0.06 * (len(own) - 1)) / len(own)
        for k, (name, detail) in enumerate(own):
            rx = x0 + k * (width + 0.06)
            box(rx, y_res, width, rh, tuple(1 - 0.3 * (1 - c) for c in to_rgb(col)), name, detail, "#222222")
            ax.add_patch(FancyArrowPatch((rx + width / 2, y_res - 0.01), (rx + width / 2, y_box + bh + 0.015),
                                         arrowstyle="-|>,head_width=0.09,head_length=0.11", mutation_scale=10, color=col,
                                         lw=1.15, linestyle=DOTTED, shrinkA=0, shrinkB=0, zorder=3))

    # edges: fan out the start points along each box's bottom, end on the top centre region of each cell
    comp_col = {k: c for k, _, _, c in COMPONENTS}
    by_comp: dict[str, list[tuple[str, str, str, str]]] = {}
    for e in EDGES:
        by_comp.setdefault(e[0], []).append(e)
    by_col: dict[str, list[tuple[str, str, str, str]]] = {}
    for e in EDGES:
        by_col.setdefault(e[1], []).append(e)
    for comp, edges in by_comp.items():
        edges = sorted(edges, key=lambda e: xs[e[1]])
        for j, (cmp_, colname, style, support) in enumerate(edges):
            if not marked[colname]:
                continue
            sx = comp_x[comp] + (j - (len(edges) - 1) / 2) * 0.12
            peers = sorted(by_col[colname], key=lambda e: comp_x[e[0]])
            k = peers.index((cmp_, colname, style, support))
            ex = xs[colname] + (k - (len(peers) - 1) / 2) * 0.11
            arrow = FancyArrowPatch((sx, y_box - 0.01), (ex, y_cell + ch + 0.005),
                                    arrowstyle="-|>,head_width=0.09,head_length=0.11", mutation_scale=10,
                                    color=comp_col[comp], lw=1.15, linestyle="-",
                                    shrinkA=0, shrinkB=0, zorder=3, alpha=0.95)
            ax.add_patch(arrow)

    # legend
    handles: list[Any] = [Patch(facecolor=FILL[f], edgecolor="none", label=FAMILY_LABEL[f])
                          for f in ["kg", "gen", "pub", "bio", "llm"]]
    handles.append(Patch(facecolor=UNMARKED, edgecolor="none", label="Not marked"))
    handles += [Line2D([], [], color="#555555", lw=1.15, label="Cited in the PQQ evidence record"),
                Line2D([], [], color="#555555", lw=1.15, linestyle=DOTTED, label="Resource searched or used")]
    leg = ax.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, 0.0), ncol=3, fontsize=6,
                    frameon=False, handlelength=1.6, columnspacing=1.2, handletextpad=0.5)
    for t in leg.get_texts():
        t.set_color("#222222")
    return fig, n_marked


def write_edges(path: Path) -> None:
    """Write the edge table; csv's default CRLF line ends are kept, as in the original."""
    with open(path, "x", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, delimiter="\t")
        w.writerow(["component", "category", "style", "support"])
        w.writerows(EDGES)


def run(repo_root: Path, output_dir: Path, *, figure: bool = True) -> dict[str, Any]:
    """Check the inputs, write the outputs to absent paths, and return the summary."""
    values, _ = load_and_check(repo_root)
    names = [EDGES_NAME, SUMMARY_NAME] + ([FIGURE_NAME, FIGURE_NAME.replace(".png", ".pdf")] if figure else [])
    # lexists: a dangling symlink counts, so nothing can be written through one (#1657).
    existing = [name for name in OUTPUT_NAMES if os.path.lexists(output_dir / name)]
    if existing:
        raise SystemExit(f"refusing to overwrite existing outputs: {existing}")
    marked_categories = [c for c, _, _ in COLUMNS if values[c]]
    n_marked = check_coverage(values)
    # Before any write, so a failed lookup cannot strand partial outputs (#1663).
    environment = {
        "python": platform.python_version(),
        **{name: importlib.metadata.version(name) for name in ("matplotlib", "numpy", "pillow")},
    }
    generator_sha256 = sha256_file(Path(__file__))
    output_dir.mkdir(parents=True, exist_ok=True)
    if figure:
        fig, n_marked = draw(values)
        fig.savefig(output_dir / FIGURE_NAME, dpi=300, facecolor="white")
        fig.savefig(output_dir / FIGURE_NAME.replace(".png", ".pdf"), facecolor="white", metadata={"CreationDate": None})
        plt.close(fig)
    write_edges(output_dir / EDGES_NAME)
    summary: dict[str, Any] = {
        "generator_sha256": generator_sha256,
        "inputs_sha256": {key: digest for key, (_, digest) in INPUTS.items()},
        "marked_categories": n_marked,
        "marked_category_names": marked_categories,
        "edges": len(EDGES),
        "components": component_table(),
        "environment": environment,
        "outputs_sha256": {name: sha256_file(output_dir / name) for name in names if name != SUMMARY_NAME},
    }
    with (output_dir / SUMMARY_NAME).open("x", encoding="utf-8") as destination:
        destination.write(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    return summary


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[2],
                        help="Checkout that holds the tracked record (read only); defaults to this one")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--no-figure", action="store_true", help="Write the edge table and summary only")
    args = parser.parse_args(argv)
    print(json.dumps(run(args.repo_root, args.output_dir, figure=not args.no_figure), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
