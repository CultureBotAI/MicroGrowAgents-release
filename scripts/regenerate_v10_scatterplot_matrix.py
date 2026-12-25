"""Render the v10 Sobol→MaxPro design's coverage of the six-factor space.

WHAT THIS FIGURE CLAIMS
-----------------------
Each off-diagonal panel projects the 69 selected conditions onto a pair of factors over
the Sobol candidate pool they were chosen from; the diagonals give per-factor marginals
with per-plate replicate counts. Uniform pairwise coverage is the space-filling property
of the MaxPro criterion.

WHY IT IS FUNCTIONS AND NOT A SCRIPT BODY (#693)
------------------------------------------------
This module used to execute everything at import: load, merge, plot, save. So there was
nothing importable to assert on, and no regression test could exist -- while its sibling
``regenerate_response_surface_grid.py`` has had one since #595/#682 precisely because a
figure's LABELS are where the defects live.

Five separate label defects were found in this one figure by eye, none of which a test
could have caught:

* a duplicated mirror-image triangle, and a literal ``\n`` in the title (#594);
* a title naming Latin hypercube sampling, which produced none of the reported designs
  (#593/#594) -- the generator passes ``candidate_method="sobol"``;
* the ``[0, 0]`` diagonal labelled ``Total_Phosphate`` over a count axis (#594);
* no axis carrying a unit, on a grid spanning four orders of magnitude (#594);
* every plate's markers drawn at identical coordinates, hiding each other AND the black
  selected layer beneath (#692).

``build_figure`` returns a Figure without touching the filesystem, so those properties are
now assertable. Keep it that way.

USAGE
-----
    python scripts/regenerate_v10_scatterplot_matrix.py
    python scripts/regenerate_v10_scatterplot_matrix.py --design-dir <path> --quiet
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
import tarfile
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402  (must follow the Agg backend selection)

DEFAULT_DESIGN_DIR = Path("data/designs/MP_latinhypercube/plate_designs_v10_maxprooptblock_long")
DEFAULT_DELIVERED_ARCHIVE = Path("MP_latinhypercube_v10_maxprooptblock_long_20260129.tar.gz")
DELIVERED_SOURCE_MANIFEST = Path(__file__).resolve().parents[1] / "provenance/v10_delivered_source.json"

#: Round-2 coordinates match the January archive to their reported precision (#929).
#: DEFAULT_DESIGN_DIR holds a later 150 mM design, retained only for planned mode.
DEFAULT_DELIVERED_CSV = Path(
    "data/experimental/plate_designs_v10_maxprooptblock_long__round2_results/"
    "condition_design_outputs_merged.csv"
)
DEFAULT_EXECUTED_CSV = Path(
    "data/experimental/plate_designs_v10_maxprooptblock_long__round2_results_asezuran/"
    "master_wide_with_nd_predictions.csv"
)
#: Where a delivered-coordinates render goes. NOT the design directory: that holds the
#: placed planned asset, and a bare run must not overwrite it (#741's lesson).
DEFAULT_DELIVERED_OUT = Path("outputs/round2_design_coverage_matched_20260129")

#: The delivered table names two factors differently from the design matrix.
DELIVERED_RENAMES = {
    "Phosphates": "Total_Phosphate",
    "NH4SO4": "(NH4)2SO4",
}
#: Columns that only the as-dispensed table has. Their absence means someone handed this
#: a design matrix, which is the silent failure #725 records.
DELIVERED_MARKER_COLUMNS = ("condition", "n_reps")
#: The control has recorded factor coordinates, but is not a selected design condition.
NON_DESIGNED_CONDITIONS = ("ctrl_media",)

#: Plate colours are used only on the diagonals. The executed design has four plates.
PLATE_COLORS = ("#9467bd", "#ff7f0e", "#2ca02c", "#1f77b4")
#: The planned design has three blocks; delivered mode reads executed plate identities.
PLATE_LABELS = ("Plate 1", "Plate 2", "Plate 3")

#: The candidate file suffixes its columns with the unit; the design matrix does not.
CANDIDATE_RENAMES = {
    "Total_Phosphate_mM": "Total_Phosphate",
    "(NH4)2SO4_mM": "(NH4)2SO4",
    "Succinate_mM": "Succinate",
    "Methanol_mM": "Methanol",
}


@dataclass(frozen=True)
class DesignData:
    """Everything the figure needs, and nothing that reads the filesystem."""

    design: pd.DataFrame
    candidates: pd.DataFrame
    merged: pd.DataFrame
    factor_names: list[str]
    factor_units: dict[str, str]
    #: "planned" (the later v10 matrix) or "delivered" (matched January archive).
    coordinates: str = "planned"
    source_provenance: dict[str, Any] = field(default_factory=dict)
    reporting_half_units: pd.DataFrame | None = None


def output_stem(coordinates: str) -> str:
    """Distinct stems, so a delivered render can never overwrite the placed asset."""
    if coordinates == "delivered":
        return "scatterplot_matrix_v10_delivered_coordinates"
    return "lhs_scatterplot_matrix_v10_maxprooptblock_long"


def axis_label(factor: str, units: dict[str, str]) -> str:
    """Factor name with its declared unit, e.g. 'PQQ (mM)'.

    Units are NOT hardcoded: they come from factors_v10.json beside the design matrix,
    which is the file the generator wrote them to, so a label cannot drift from the design
    it describes. Every axis here is a concentration and none carried a unit before #594,
    on a grid where CoCl2 runs to 0.1 and Total_Phosphate to 50.
    """
    unit = units.get(factor)
    return f"{factor} ({unit})" if unit else factor


def load_design(design_dir: Path = DEFAULT_DESIGN_DIR) -> DesignData:
    """Read the design, its candidate pool, and the plate assignments."""
    design = pd.read_csv(design_dir / "design_matrix_v10.csv")
    blocks = pd.read_csv(design_dir / "block_assignments_v10.csv")
    candidates = pd.read_csv(design_dir / "candidate_points_v10.csv").rename(
        columns=CANDIDATE_RENAMES
    )

    factors_file = design_dir / "factors_v10.json"
    units: dict[str, str] = {}
    declared: list[str] = []
    if factors_file.exists():
        declared = [f["name"] for f in json.loads(factors_file.read_text())]
        units = {f["name"]: f.get("unit") for f in json.loads(factors_file.read_text())}

    design = design.copy()
    design["Condition_ID"] = [f"MPOB_{i:03d}" for i in range(1, len(design) + 1)]
    experimental = blocks[blocks["Type"] == "experimental"].copy()
    merged = experimental.merge(design, on="Condition_ID", how="left")

    # ORDER COMES FROM THE DESIGN, not from a list in this file. The previous hardcoded
    # order put Methanol before Succinate, while design_matrix_v10.csv, factors_v10.json
    # and the figure's own caption all order them Succinate then Methanol -- so the axes
    # disagreed with the caption enumerating them. factors_v10.json is the design's own
    # declaration of its factors and is where the units come from too, so it decides;
    # the column order is the fallback, and any mismatch is refused rather than silently
    # reordered.
    columns = [c for c in design.columns if c != "Condition_ID"]
    if declared:
        if set(declared) != set(columns):
            raise ValueError(
                f"factors_v10.json declares {declared} but design_matrix_v10.csv has "
                f"{columns}; refusing to guess which the figure should plot"
            )
        factor_names = declared
    else:
        factor_names = columns
    return DesignData(design, candidates, merged, factor_names, units)


def _reject_planned_matrix_as_delivered(path: Path, frame: pd.DataFrame) -> None:
    """A design matrix handed in as the delivered table must fail loudly.

    The delivered table is keyed by condition and carries replicate counts; a design
    matrix has neither. Check the table format before binding its candidate source.
    """
    missing = [c for c in DELIVERED_MARKER_COLUMNS if c not in frame.columns]
    if missing:
        raise ValueError(
            f"{path} looks like the planned design matrix, not the as-dispensed "
            f"coordinates: it has no {', '.join(missing)} column. The delivered table is "
            "data/experimental/plate_designs_v10_maxprooptblock_long__round2_results/"
            "condition_design_outputs_merged.csv. Plotting the planned matrix as though "
            "it were delivered would substitute an unverified design version (#725/#929)."
        )


def _decimal(value: str) -> Decimal:
    """Parse a finite recorded coordinate without losing its decimal precision."""
    try:
        result = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError(f"invalid factor coordinate: {value!r}") from exc
    if not result.is_finite():
        raise ValueError("factor coordinates must be finite")
    return result


def _load_delivered_source(design_dir: Path | None, archive_path: Path) -> DesignData:
    """Read only the three hash-pinned source files, without extracting the archive."""
    spec = json.loads(DELIVERED_SOURCE_MANIFEST.read_text())
    payloads: dict[str, bytes] = {}
    if design_dir is None:
        if not archive_path.is_file():
            raise FileNotFoundError(
                f"matching candidate source archive not found: {archive_path}; restore the "
                "retained January archive or supply --design-dir with its three extracted "
                "members. See docs/V10_DELIVERED_COVERAGE.md; no later design is substituted."
            )
        content = archive_path.read_bytes()
        if hashlib.sha256(content).hexdigest() != spec["archive"]["sha256"]:
            raise ValueError(f"candidate source archive hash mismatch: {archive_path}")
        with tarfile.open(fileobj=io.BytesIO(content), mode="r:gz") as archive:
            for name, pin in spec["members"].items():
                entries = [member for member in archive.getmembers() if member.name == pin["member"]]
                if len(entries) != 1 or not entries[0].isfile():
                    raise ValueError(f"candidate source needs one regular archive member: {name}")
                stream = archive.extractfile(entries[0])
                if stream is None:
                    raise ValueError(f"candidate source member cannot be read: {name}")
                payloads[name] = stream.read()
    else:
        for name in spec["members"]:
            path = design_dir / name
            if not path.is_file():
                raise FileNotFoundError(f"candidate source member missing: {path}; see docs/V10_DELIVERED_COVERAGE.md")
            payloads[name] = path.read_bytes()
    for name, content in payloads.items():
        if hashlib.sha256(content).hexdigest() != spec["members"][name]["sha256"]:
            raise ValueError(
                f"candidate source hash mismatch for {name}: expected {spec['version']}; "
                "the later 150 mM design is only available with --coordinates planned"
            )
    factors = json.loads(payloads["factors_v10.json"])
    names = [item["name"] for item in factors]
    design = pd.read_csv(io.BytesIO(payloads["design_matrix_v10.csv"]), dtype=str, keep_default_na=False)
    candidates = pd.read_csv(io.BytesIO(payloads["candidate_points_v10.csv"]), dtype=str, keep_default_na=False).rename(columns=CANDIDATE_RENAMES)
    if names != spec["factor_names"] or set(names) != set(design) or set(names) != set(candidates):
        raise ValueError("candidate source factor declarations and columns disagree")
    if len(design) != spec["selected_count"] or len(candidates) != spec["candidate_count"]:
        raise ValueError("candidate source row counts disagree with the source manifest")
    candidate_rows = {tuple(_decimal(v) for v in row) for row in candidates[names].itertuples(index=False, name=None)}
    selected_rows = [tuple(_decimal(v) for v in row) for row in design[names].itertuples(index=False, name=None)]
    if len(set(selected_rows)) != len(design) or any(row not in candidate_rows for row in selected_rows):
        raise ValueError("archived design rows must be unique exact candidate members across all factors")
    design["Condition_ID"] = [f"MPOB_{i:03d}" for i in range(1, len(design) + 1)]
    provenance = {
        "version": spec["version"],
        "archive": {**spec["archive"], "path": str(archive_path), "verified": design_dir is None},
        "members": spec["members"],
        "extracted_directory": str(design_dir) if design_dir is not None else None,
        "manifest_sha256": hashlib.sha256(DELIVERED_SOURCE_MANIFEST.read_bytes()).hexdigest(),
        "candidate_count": len(candidates),
        "selected_exact_candidate_members": len(design),
    }
    return DesignData(design, candidates.astype(float), pd.DataFrame(), names,
                      {item["name"]: item["unit"] for item in factors}, source_provenance=provenance)


def _validate_reported_coordinates(
    archived: DesignData, delivered: pd.DataFrame, wells: pd.DataFrame,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Check each decimal cell and the two successive reporting steps (#929)."""
    names = archived.factor_names
    original = archived.design.set_index("Condition_ID")
    reported = delivered.set_index("Condition_ID")
    if set(reported.index) != set(original.index):
        raise ValueError("delivered and archived designed-condition sets differ")
    halves = pd.DataFrame(index=reported.index, columns=names, dtype=float)
    rounding: dict[tuple[str, str], Decimal] = {}
    max_difference = Decimal(0)
    for condition in reported.index:
        for factor in names:
            value = _decimal(reported.at[condition, factor])
            half = Decimal("0.5") * Decimal(10) ** int(value.as_tuple().exponent)
            difference = abs(value - _decimal(original.at[condition, factor]))
            if difference > half:
                raise ValueError(f"delivered {condition}/{factor} disagrees with archived design beyond reported decimal precision")
            rounding[condition, factor] = half
            halves.at[condition, factor] = float(half)
            max_difference = max(max_difference, difference)
    well_half = Decimal("0.0000005")
    combined_needed = 0
    for row in wells.to_dict("records"):
        condition = row["Condition_ID"]
        for factor in names:
            value = _decimal(row[factor])
            if abs(value - _decimal(reported.at[condition, factor])) > well_half:
                raise ValueError(f"executed {condition}/{factor} disagrees with delivered coordinates beyond six-decimal rounding")
            difference = abs(value - _decimal(original.at[condition, factor]))
            if difference > well_half + rounding[condition, factor]:
                raise ValueError(f"executed {condition}/{factor} exceeds combined reporting precision")
            combined_needed += difference > well_half
    return halves, {
        "delivered_cells_checked": len(delivered) * len(names),
        "delivered_max_absolute_difference_mM": str(max_difference),
        "delivered_rule": "half one unit in the last decimal place of each recorded CSV coordinate",
        "well_cells_checked": len(wells) * len(names),
        "well_to_delivered_half_unit_mM": str(well_half),
        "well_to_archive_rule": "sum of the delivered cell half-unit and the six-decimal well half-unit",
        "well_cells_requiring_combined_allowance": int(combined_needed),
    }


def load_delivered(
    design_dir: Path | None = None,
    delivered_csv: Path = DEFAULT_DELIVERED_CSV,
    executed_csv: Path = DEFAULT_EXECUTED_CSV,
    *,
    archive_path: Path | None = None,
) -> DesignData:
    """Delivered coordinates over their hash-pinned January candidate pool."""

    frame = pd.read_csv(delivered_csv, dtype=str, keep_default_na=False)
    _reject_planned_matrix_as_delivered(Path(delivered_csv), frame)
    planned = _load_delivered_source(design_dir, archive_path or DEFAULT_DELIVERED_ARCHIVE)
    frame = frame.rename(columns=DELIVERED_RENAMES)
    frame = frame[~frame["condition"].isin(NON_DESIGNED_CONDITIONS)].copy()

    missing = [f for f in planned.factor_names if f not in frame.columns]
    if missing:
        raise ValueError(
            f"{delivered_csv} is missing delivered coordinates for {missing}; the figure "
            "plots the six designed factors and will not substitute planned values for "
            "recorded ones"
        )

    design = frame[["condition", *planned.factor_names]].rename(
        columns={"condition": "Condition_ID"}
    )
    if design.empty or design["Condition_ID"].str.strip().eq("").any() or design["Condition_ID"].duplicated().any():
        raise ValueError("delivered coordinates need unique, non-empty condition identifiers")
    if not np.isfinite(design[planned.factor_names].to_numpy(dtype=float)).all():
        raise ValueError("delivered coordinates contain non-finite factor levels")
    wells = pd.read_csv(executed_csv, dtype=str, keep_default_na=False).rename(columns=DELIVERED_RENAMES)
    required = ["Plate", "Well", "Condition_ID", *planned.factor_names]
    missing = [c for c in required if c not in wells]
    if missing:
        raise ValueError(f"{executed_csv}: executed well table is missing {missing}")
    if any(wells[c].str.strip().eq("").any() for c in ("Plate", "Well", "Condition_ID")) or wells.duplicated(["Plate", "Well"]).any():
        raise ValueError("executed well identities must be non-null and unique by Plate/Well")
    plates = pd.to_numeric(wells["Plate"], errors="coerce")
    if not (np.isfinite(plates) & (plates > 0) & (plates == np.floor(plates))).all():
        raise ValueError("executed Plate values must be positive integers")
    wells["Plate"] = plates.astype(int)
    if wells.duplicated(["Plate", "Well"]).any():
        raise ValueError("executed well identities must be unique after canonicalizing Plate values")
    designed = wells[wells["Condition_ID"].str.startswith("MPOB_")].copy()
    if set(designed["Condition_ID"]) != set(design["Condition_ID"]):
        raise ValueError("executed and delivered designed-condition sets differ")
    actual_counts = designed.groupby("Condition_ID").size().sort_index()
    expected_counts = pd.to_numeric(frame.set_index("condition")["n_reps"]).sort_index()
    if not np.array_equal(actual_counts.to_numpy(), expected_counts.to_numpy()):
        raise ValueError("executed replicate counts disagree with delivered n_reps")
    halves, checks = _validate_reported_coordinates(planned, design, designed)
    design[planned.factor_names] = design[planned.factor_names].astype(float)
    merged = designed[["Plate", "Well", "Condition_ID"]].rename(columns={"Plate": "Block"}).merge(
        design, on="Condition_ID", how="left", validate="many_to_one"
    )

    return DesignData(
        design=design,
        candidates=planned.candidates,
        merged=merged,
        factor_names=planned.factor_names,
        factor_units=planned.factor_units,
        coordinates="delivered",
        source_provenance={**planned.source_provenance, "coordinate_checks": checks,
                           "delivered_sha256": hashlib.sha256(delivered_csv.read_bytes()).hexdigest(),
                           "executed_sha256": hashlib.sha256(executed_csv.read_bytes()).hexdigest()},
        reporting_half_units=halves,
    )


def outside_candidate_envelope(data: DesignData) -> dict[str, tuple[int, float, float]]:
    """Counts and exact pool bounds, allowing each delivered cell's reporting precision."""
    counts: dict[str, tuple[int, float, float]] = {}
    for factor in data.factor_names:
        if factor not in data.candidates.columns:
            continue
        lo = float(data.candidates[factor].min())
        hi = float(data.candidates[factor].max())
        values = data.design[factor]
        half = (
            data.reporting_half_units.loc[data.design["Condition_ID"], factor].to_numpy()
            if data.reporting_half_units is not None else 0.0
        )
        counts[factor] = (int(((values < lo - half) | (values > hi + half)).sum()), lo, hi)
    return counts


def build_figure(data: DesignData, no_title: bool = False) -> plt.Figure:
    """The pairs grid. Returns a Figure; writes nothing."""
    names = data.factor_names
    n = len(names)
    # Derive limits from both plotted layers, including rounding at a pool boundary.
    # Planned mode keeps the original autoscale untouched: that asset is placed, and its
    # byte-identical regeneration is recorded in REPRODUCIBILITY.md.
    limits: dict[str, tuple[float, float]] = {}
    if data.coordinates == "delivered":
        for factor in names:
            lo = float(min(data.design[factor].min(), data.candidates[factor].min()))
            hi = float(max(data.design[factor].max(), data.candidates[factor].max()))
            pad = (hi - lo) * 0.05 or max(abs(hi), 1.0) * 0.05
            limits[factor] = (lo - pad, hi + pad)
    # 3 inches per panel reproduces the 18x18 the placed asset has always used at the
    # real n = 6, and still scales for a smaller grid. Changing the figure's dimensions in
    # a refactor would silently alter the asset someone then places.
    fig, axes = plt.subplots(n, n, figsize=(3 * n, 3 * n))

    for i in range(n):
        for j in range(n):
            ax = axes[i, j] if n > 1 else axes

            if j > i:
                # Upper triangle (#594): the mirror image of the panel at [j, i], so it
                # carries no information a reader does not already have.
                ax.axis("off")
                continue

            if i == j:
                # Diagonal: per-plate replicate counts. This is where plate identity
                # actually carries information -- see the off-diagonal note below.
                _, bin_edges = np.histogram(data.merged[names[i]].values, bins=20)
                for colour_index, plate in enumerate(sorted(data.merged["Block"].unique())):
                    values = data.merged[data.merged["Block"] == plate][names[i]].values
                    ax.hist(
                        values,
                        bins=bin_edges,
                        alpha=0.6,
                        color=PLATE_COLORS[colour_index % len(PLATE_COLORS)],
                        edgecolor="white",
                        linewidth=0.8,
                        label=f"Plate {plate}" if i == 0 else None,
                    )
                ax.set_ylabel("Count", fontsize=10)
                if i == 0:
                    ax.legend(fontsize=7, loc="upper right")
            else:
                # Off-diagonal, lower triangle: the search space, and what was chosen out
                # of it. That is the whole claim this panel makes.
                #
                # #692: the per-plate replicate overlay that used to sit on top of this is
                # gone. In the PLANNED design all three plates hold the SAME 69
                # design points -- verified against the planned artifacts, 0 of 69 conditions
                # differ on any factor -- so each plate drew markers at coordinates
                # identical to the others'. Three opaque markers at one point, all at the
                # same zorder, meant green covered orange covered purple, and all three
                # covered the BLACK selected layer this figure exists to show. The legend
                # advertised a Plate 1 swatch that appeared in no panel. Delivered plate
                # membership differs; the diagonal histograms carry its well counts.
                ax.scatter(
                    data.candidates[names[j]],
                    data.candidates[names[i]],
                    s=10,
                    alpha=0.35,
                    color="#b0b0b0",
                    edgecolors="none",
                    label=(
                        (
                            "Archived Sobol candidates"
                            if data.coordinates == "delivered"
                            else "Sobol candidates"
                        )
                        if (i == 1 and j == 0)
                        else None
                    ),
                )
                ax.scatter(
                    data.design[names[j]],
                    data.design[names[i]],
                    s=40,
                    alpha=0.9,
                    color="#2c2c2c",
                    edgecolors="white",
                    linewidths=1.0,
                    label=(
                        # Identify the reported coordinates, validated against the
                        # full-precision archived selection before plotting (#929).
                        (
                            f"As-dispensed conditions ({len(data.design)})"
                            if data.coordinates == "delivered"
                            else f"Selected design points ({len(data.design)})"
                        )
                        if (i == 1 and j == 0)
                        else None
                    ),
                    zorder=10,
                )
                if i == 1 and j == 0:
                    # These labels were assigned here and never drawn: no ax.legend() call
                    # existed anywhere except the [0, 0] diagonal.
                    if data.coordinates == "delivered":
                        legend = ax.legend(fontsize=8, loc="upper left", bbox_to_anchor=(1.3, 1.9), framealpha=0.9)
                        # The legend occupies an unused panel, not extra inter-panel
                        # space. Including it in tight_layout squeezes every axis.
                        legend.set_in_layout(False)
                    else:
                        ax.legend(fontsize=8, loc="upper right", framealpha=0.9)

            ax.autoscale(enable=True, axis="both", tight=False)
            if limits:
                ax.set_xlim(*limits[names[j]])
                if i != j:
                    ax.set_ylim(*limits[names[i]])

            if i == n - 1:
                ax.set_xlabel(
                    axis_label(names[j], data.factor_units), fontsize=11, fontweight="bold"
                )
            # The left column carries the row's factor -- EXCEPT at [0, 0], a histogram
            # whose y-axis is a count, not a concentration. It was the only diagonal in
            # column 0 and so the only one this shared block reached (#594).
            if j == 0 and i != j:
                ax.set_ylabel(
                    axis_label(names[i], data.factor_units), fontsize=11, fontweight="bold"
                )

            ax.tick_params(labelsize=7, length=3, pad=2)
            ax.ticklabel_format(style="plain", useOffset=False)
            ax.grid(True, alpha=0.2, linestyle="--", linewidth=0.5)

    if not no_title:
        fig.suptitle(figure_title(data), fontsize=13 if data.coordinates == "delivered" else 14, y=0.995)
    fig.tight_layout(rect=(0, 0, 1, 0.99))
    return fig


def figure_title(data: DesignData) -> str:
    """Detailed diagnostics, retained in the sidecar when the visible title is omitted."""
    # The design is a MaxPro selection over a SOBOL candidate pool --
    # generate_v10_maxpro_design_long.py passes candidate_method="sobol". It was never
    # Latin hypercube sampling; that was an earlier alternative which produced no reported
    # design, and the legacy MP_latinhypercube directory name was leaking into this title
    # (#593/#594). A title must not name a legend the figure does not have either, which
    # is why the marker-shape line went with the overlay it described (#692).
    if data.coordinates == "delivered":
        outside = outside_candidate_envelope(data)
        worst_factor, (worst_n, _lo, worst_hi) = max(
            outside.items(), key=lambda kv: kv[1][0], default=("", (0, 0.0, 0.0))
        )
        unit = data.factor_units.get(worst_factor)
        ranges = ", ".join(
            f"{f} {data.design[f].min():.4g}–{data.design[f].max():.4g}"
            f"{' ' + data.factor_units[f] if data.factor_units.get(f) else ''}"
            for f in data.factor_names
        )
        if worst_n:
            finding = (
                f"{worst_n} of {len(data.design)} dispensed conditions fall outside the "
                f"archived Sobol candidate pool on {worst_factor} "
                f"(pool max {worst_hi:.2f}{' ' + unit if unit else ''}) — "
                "source/coordinate mismatch beyond reporting precision"
            )
        else:
            finding = (
                f"All {len(data.design)} dispensed conditions fall inside the archived "
                "Sobol candidate pool within reported precision"
            )
        return (
            "V10 Round-2 Design Coverage - AS-DISPENSED coordinates - Scatterplot Matrix\n"
            f"Off-diagonal: {len(data.candidates)} archived Sobol candidates (grey) and the "
            f"{len(data.design)} conditions as actually dispensed (black); lower triangle "
            "only, the upper would mirror it\n"
            f"{finding}\n"
            f"Diagonal: executed per-plate replicate counts across {data.merged['Block'].nunique()} plates\n"
            f"Delivered ranges: {ranges}"
        )
    else:
        return (
            "V10 Sobol→MaxPro Optimal-Blocking Design - Scatterplot Matrix\n"
            f"Off-diagonal: {len(data.candidates)} Sobol candidates (grey) and the "
            f"{len(data.design)} selected design points (black); lower triangle only, "
            "the upper would mirror it\n"
            "Diagonal: per-plate replicate counts. "
            "276 wells total: 69 conditions × 4 replicates across 3 plates"
        )


def save_figure(
    fig: plt.Figure,
    out_dir: Path,
    quiet: bool = False,
    coordinates: str = "planned",
    dpi: int = 300,
) -> tuple[Path, Path]:
    """Write the PNG at the requested resolution and the vector PDF."""
    if dpi < 1:
        raise ValueError("dpi must be positive")
    stem = output_stem(coordinates)
    out_dir.mkdir(parents=True, exist_ok=True)
    png = out_dir / f"{stem}.png"
    pdf = out_dir / f"{stem}.pdf"
    fig.savefig(png, dpi=dpi, bbox_inches="tight")
    fig.savefig(pdf, format="pdf", bbox_inches="tight")
    if not quiet:
        print(f"✓ Saved: {png}")
        print(f"✓ Saved: {pdf}  (vector — use this one for placement)")
    return png, pdf


def report(data: DesignData) -> None:
    """What was drawn, and the one thing a reader should not look for."""
    print(f"Loaded {len(data.design)} selected conditions from {len(data.candidates)} candidates")
    print(
        f"Merged wells: {len(data.merged)}  unique conditions: {data.merged['Condition_ID'].nunique()}"
    )
    print("\nReplicate structure (shown on the DIAGONAL histograms, not the scatters):")
    for plate in sorted(data.merged["Block"].unique()):
        print(
            f"  - Plate {plate}: {len(data.merged[data.merged['Block'] == plate])} wells"
        )
    # This used to tell the reader to look for "4 overlapping colored markers" at every
    # (x, y). That was the defect, not a feature (#692).
    if data.coordinates == "delivered":
        outside = outside_candidate_envelope(data)
        print(f"\nCandidate source: {data.source_provenance['version']}")
        print("  Archived selections are exact candidate members; delivered and executed")
        print("  coordinates agree within their documented reporting precision.")
        print("  Conditions outside the matched candidate envelope beyond reporting precision:")
        for factor, (count, _lo, hi) in outside.items():
            if count:
                print(f"    - {factor}: {count} of {len(data.design)} (pool max {hi:.2f})")
    else:
        print("\nOff-diagonal panels show the search space and what was chosen from it.")
    print("  Plate membership is shown in the diagonal replicate counts.")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--design-dir", type=Path, default=None,
                    help="planned: later design directory; delivered: hash-pinned extracted January members")
    ap.add_argument("--source-archive", type=Path, default=DEFAULT_DELIVERED_ARCHIVE,
                    help="matching January archive for delivered mode; read in memory without extraction")
    # #725: delivered is the default because it is the coordinate set every round-2
    # analysis uses. `planned` regenerates the placed asset and is opt-in.
    ap.add_argument("--coordinates", choices=("delivered", "planned"), default="delivered")
    ap.add_argument("--delivered-csv", type=Path, default=DEFAULT_DELIVERED_CSV)
    ap.add_argument("--executed-csv", type=Path, default=DEFAULT_EXECUTED_CSV,
                    help="executed well table with Plate, Well, Condition_ID and factor levels")
    ap.add_argument("--no-title", action="store_true", help="omit the visible title; retain diagnostics in _render.json")
    ap.add_argument("--dpi", type=int, default=300, help="PNG resolution; use 200 for a compact inline image")
    ap.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="defaults to outputs/round2_design_coverage_matched_20260129 for --coordinates "
        "delivered, and to --design-dir for planned (where the placed asset lives)",
    )
    ap.add_argument("--quiet", action="store_true")
    return ap.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    try:
        if args.coordinates == "delivered":
            data = load_delivered(args.design_dir, args.delivered_csv, args.executed_csv,
                                  archive_path=args.source_archive)
            out_dir = args.output_dir or DEFAULT_DELIVERED_OUT
            if out_dir.resolve() == Path("outputs/round2_design_coverage_delivered").resolve():
                raise ValueError("the superseded delivered output directory is preserved; choose a new --output-dir")
        else:
            design_dir = args.design_dir or DEFAULT_DESIGN_DIR
            data = load_design(design_dir)
            out_dir = args.output_dir or design_dir
    except (OSError, ValueError, tarfile.TarError) as exc:
        print(f"cannot render design coverage: {exc}", file=sys.stderr)
        return 2

    if not args.quiet:
        report(data)
    fig = build_figure(data, no_title=args.no_title)
    png, pdf = save_figure(fig, out_dir, quiet=args.quiet, coordinates=args.coordinates, dpi=args.dpi)
    png.with_name(png.stem + "_render.json").write_text(json.dumps({
        "diagnostics": figure_title(data), "title_visible": not args.no_title, "dpi": args.dpi,
        "coordinates": args.coordinates,
        "plate_source": str(args.executed_csv if args.coordinates == "delivered" else design_dir / "block_assignments_v10.csv"),
        "wells_per_plate": {str(p): int(n) for p, n in data.merged.groupby("Block").size().items()},
        "source": data.source_provenance,
        "outside_candidate_envelope": outside_candidate_envelope(data),
        "outputs": {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in (png, pdf)},
        "producer_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }, indent=2) + "\n")
    plt.close(fig)
    return 0


if __name__ == "__main__":
    sys.exit(main())
