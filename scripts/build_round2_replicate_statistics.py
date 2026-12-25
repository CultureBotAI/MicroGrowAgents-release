"""Adapt round-2 (DBTL2) data into the round-1 analysis output schema.

Round 2 ships data in two non-standard layouts that the round-1 pipeline
(`just analyze-experimental` → `scripts/analyze_plate_replicates.py`) cannot
ingest directly:

- Growth: 4 raw Biolog PM08 CSVs (144 timepoints × 2 wavelengths) plus a
  per-condition rollup (``condition_design_outputs_merged.csv``) and a
  well→Condition_ID lookup (``well_assignment.xlsx``).
- Nd uptake: a single wide-format CSV (``master_wide_with_nd_predictions.csv``)
  with predicted ``Nd_uM_remaining_t{1,2,3}`` and per-well 1σ uncertainty
  ``Nd_sigma_uM_t{1,2,3}``, plus 48 row-B Nd calibration standards mixed in
  with sample wells.

This adapter trusts the collaborator's pre-computed kinetic metrics
(condition rollup for growth, per-well Nd predictions for uptake) and rebuilds
only the schema that downstream code needs:

- ``{prefix}_processed_data_raw.tsv`` — one row per well, raw measurements
- ``{prefix}_processed_data_absolute.tsv`` — one row per well, processed (== raw for absolute mode)
- ``{prefix}_replicate_statistics_absolute.tsv`` — one row per condition, mean/std/cv across reps
- ``{prefix}_control_statistics.tsv`` — control_media well stats

Outputs land in ``outputs/{source_data_id}_experimental_analysis_absolute/``
matching the LinkML schema at
``src/microgrowagents/schema/experimental_analysis_outputs_schema.yaml``.

Usage::

    uv run python scripts/build_round2_replicate_statistics.py growth \\
        data/experimental/plate_designs_v10_maxprooptblock_long__round2_results
    uv run python scripts/build_round2_replicate_statistics.py nd \\
        data/experimental/plate_designs_v10_maxprooptblock_long__round2_results_asezuran

For Nd, the script writes ``OD600_*`` column names first; running
``scripts/postprocess_measurement_data.py`` on the resulting directory will
rename them to ``Nd_uM_*`` (consistent with the round-1 _asezuran flow).
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path
from typing import Optional

import pandas as pd

from microgrowagents.provenance.modality import load_registry as _load_modalities

# Standard ingredient mapping: round-2 column → round-1 schema name.
# Round-1 ingredient columns are detected by the response-surface code via the
# ``_first`` suffix (see scripts/analyze_response_surfaces.py:159-205).
INGREDIENT_MAP = {
    "Phosphates": "Total_Phosphate_mM",
    "NH4SO4": "(NH4)2SO4_mM",
    "CoCl2": "CoCl2",
    "Succinate": "Succinate_mM",
    "Methanol": "Methanol_mM",
    "PQQ": "PQQ",
}

# Pattern that identifies row-B calibration standards in master_wide_with_nd_predictions.csv
NB_STANDARD_RE = re.compile(r"^Nd_[\d.]+uM$")


# --------------------------- shared utilities ---------------------------- #


def source_data_id_from_dir(data_dir: Path) -> str:
    """Source data ID is the directory name, matching the round-1 convention."""
    return data_dir.name


def file_prefix(source_data_id: str) -> str:
    """File prefix has ``plate_designs_`` stripped (matches output_schema.extract_file_prefix)."""
    if source_data_id.startswith("plate_designs_"):
        return source_data_id[len("plate_designs_"):]
    return source_data_id


def output_dir_for(output_base: Path, source_data_id: str, mode: str = "absolute") -> Path:
    return output_base / f"{source_data_id}_experimental_analysis_{mode}"


def write_processed_data(
    df: pd.DataFrame,
    output_dir: Path,
    prefix: str,
    mode: str,
    measurement: str = "OD600",
) -> None:
    """Write processed_data_raw.tsv and processed_data_{mode}.tsv.

    Round-1 ``processed_data_raw.tsv`` carries ``max_OD``, ``final_OD``,
    ``delta_OD``, ``growth_rate`` columns derived per well; we compute the same
    from the three timepoint columns.
    Round-1 ``processed_data_absolute.tsv`` adds ``{measurement}_t{1,2,3}_absolute``
    columns (a copy of the raw values for absolute mode — control subtraction
    happens only in relative mode).
    """
    t1, t2, t3 = (f"{measurement}_t1", f"{measurement}_t2", f"{measurement}_t3")

    raw = df.copy()
    raw["max_OD"] = raw[[t1, t2, t3]].max(axis=1)
    raw["final_OD"] = raw[t3]
    raw["delta_OD"] = raw[t3] - raw[t1]
    # Round-1 growth_rate is a simple log ratio over the t3-t1 window.
    safe_t1 = raw[t1].where(raw[t1] > 0, other=1e-9)
    raw["growth_rate"] = (raw[t3] / safe_t1).apply(
        lambda x: 0.0 if x <= 0 else __import__("math").log(x)
    )
    raw_path = output_dir / f"{prefix}_processed_data_raw.tsv"
    raw.to_csv(raw_path, sep="\t", index=False)

    absolute = df.copy()
    for tp in (t1, t2, t3):
        absolute[f"{tp}_{mode}"] = absolute[tp]
    abs_path = output_dir / f"{prefix}_processed_data_{mode}.tsv"
    absolute.to_csv(abs_path, sep="\t", index=False)


def write_replicate_statistics(
    df: pd.DataFrame,
    output_dir: Path,
    prefix: str,
    mode: str,
    measurement: str = "OD600",
    extra_mean_cols: Optional[list[str]] = None,
) -> None:
    """Aggregate per Condition_ID into the round-1 replicate_statistics schema.

    Columns:
        Condition_ID, Replicate_count,
        {measurement}_t{1,2,3}_{mode}_{mean,std,cv},
        {ingredient}_first  for each design ingredient,
        max_{measurement}_{mode},
        and any extra per-well columns averaged to per-condition (``extra_mean_cols``)
        — used for Nd σ-propagation.
    """
    t1, t2, t3 = (f"{measurement}_t1", f"{measurement}_t2", f"{measurement}_t3")
    ingredient_cols = list(INGREDIENT_MAP.values())

    rows = []
    for cond, group in df.groupby("Condition_ID", sort=False):
        n = len(group)
        row: dict = {"Condition_ID": cond, "Replicate_count": n}
        for tp in (t1, t2, t3):
            mean = group[tp].mean()
            std = group[tp].std(ddof=0) if n > 1 else 0.0
            row[f"{tp}_{mode}_mean"] = mean
            row[f"{tp}_{mode}_std"] = std
            # Mean may be NaN (e.g. t1 masked by --no-keep-t1) or zero;
            # both should yield NaN/0 CV rather than a divide-by-zero error.
            if pd.isna(mean) or pd.isna(std):
                row[f"{tp}_{mode}_cv"] = float("nan")
            elif mean:
                row[f"{tp}_{mode}_cv"] = std / mean
            else:
                row[f"{tp}_{mode}_cv"] = 0.0
        for ing in ingredient_cols:
            if ing in group.columns:
                row[f"{ing}_first"] = group[ing].iloc[0]
        row[f"max_{measurement}_{mode}"] = group[[t1, t2, t3]].max(axis=1).mean()
        for extra in extra_mean_cols or []:
            if extra in group.columns:
                row[f"{extra}_mean"] = group[extra].mean()
        rows.append(row)

    out = pd.DataFrame(rows)
    out.to_csv(output_dir / f"{prefix}_replicate_statistics_{mode}.tsv", sep="\t", index=False)


def write_control_statistics(
    df: pd.DataFrame,
    output_dir: Path,
    prefix: str,
    measurement: str = "OD600",
) -> None:
    """Aggregate the ``ctrl_media`` wells into the round-1 control_statistics schema.

    Round-1 control_statistics.tsv layout: first column is a blank-header index
    naming the timepoint (e.g. ``OD600_t1``), with columns mean/std/median/min/max/n.
    """
    ctrl = df[df["Condition_ID"] == "ctrl_media"]
    timepoints = [f"{measurement}_t{i}" for i in (1, 2, 3)]
    if ctrl.empty:
        # No ctrl_media in this batch — still emit the file with NaNs so the
        # file-presence validator passes.
        idx = pd.Index(timepoints)
        empty = pd.DataFrame(index=idx, columns=["mean", "std", "median", "min", "max", "n"])
        empty.to_csv(output_dir / f"{prefix}_control_statistics.tsv", sep="\t")
        return
    stats = ctrl[timepoints].agg(["mean", "std", "median", "min", "max", "count"]).T
    stats = stats.rename(columns={"count": "n"})
    stats.to_csv(output_dir / f"{prefix}_control_statistics.tsv", sep="\t")


# ----------------------------- growth path ------------------------------- #


def _select_three_timepoints(
    read_at: pd.Series, target_hours: list[float] | None = None
) -> list[int]:
    """Pick three row indices for t1/t2/t3 from a Biolog ~48-hour kinetic.

    Default strategy: choose ~3 h, ~24 h, and the final read. Falls back to
    first / middle / last if the actual times don't span those hours.

    .. warning::

       The default picks (3 h, 24 h, ~47.7 h) are **not** the arsenazo run's
       timepoints, which are 3 / 6 / 9 h. Both datasets label their columns
       ``t1/t2/t3``, so joining growth to Nd on the label alone pairs 24 h
       biomass with 6 h Nd. Pass ``target_hours=[3.0, 6.0, 9.0]`` to build a
       growth rollup that is time-aligned with the Nd data.

    Args:
        read_at: Per-read timestamps for one plate.
        target_hours: Elapsed hours to select. ``None`` keeps the legacy
            ``[3, 24, last]`` behaviour.
    """
    times = pd.to_datetime(read_at).sort_values()
    elapsed_h = (times - times.iloc[0]).dt.total_seconds() / 3600.0
    if target_hours is None:
        target_hours = [3.0, 24.0, elapsed_h.iloc[-1]]
    chosen: list[int] = []
    for target in target_hours:
        idx = (elapsed_h - target).abs().idxmin()
        if idx not in chosen:
            chosen.append(idx)
    # In the rare case nearest-match picks duplicates, pad from first/middle/last.
    while len(chosen) < 3:
        for candidate in (times.index[0], times.index[len(times) // 2], times.index[-1]):
            if candidate not in chosen:
                chosen.append(candidate)
                break
    return chosen[:3]


def _load_biolog_plate(csv_path: Path, wavelength: int = 740) -> pd.DataFrame:
    """Load one Biolog raw CSV, filter to the given wavelength, return rows sorted by time."""
    df = pd.read_csv(csv_path)
    df.columns = [c.lstrip("﻿") for c in df.columns]  # strip BOM on Id
    df = df[df["Wavelength"] == wavelength].copy()
    df = df.sort_values("Read At").reset_index(drop=True)
    return df


def write_modality_sidecar(
    out_dir: Path, modality_id: str, column_prefix: str | None = None
) -> Path:
    """Declare, beside the data, what the columns in this directory actually are.

    This adapter writes columns named `OD600_*` whatever they hold, and
    `scripts/postprocess_measurement_data.py` renames them afterwards from the declared
    measurement type: round 2's arsenazo columns to `Nd_uM_*` and its 590 nm channel to
    `Abs590_*` (since 2026-05-10), and its Biolog growth (740 nm) to `Abs740_*` (since
    2026-07-29, #84); round 1's arsenazo table is renamed to `Nd_uM_*` the same way. This
    sidecar states the prefix a column carries once the pipeline has finished (see
    `column_prefix` below). Two tables keep `OD600_*`: round 1's growth, and round 2's
    same-well growth (`growth-samewell`, the arsenazo plate's own 600 nm reads, declared
    with that prefix in its sidecar; #2192). Wavelength names for round 1's columns were
    rejected when the design was chosen on 2026-07-29: two of the
    wavelengths then declared (mod:r1_od600 and mod:r1_nd) were inferred, and writing a
    confident `Abs660` into ~69 files would have made correcting them a second migration
    of the same size. The
    operator's answers of 2026-12-11 attested one of them (round 1's arsenazo
    wavelength, mod:r1_nd); the registry holds the current evidence for the other, round
    1's growth wavelength (mod:r1_od600). `OD600` is obviously generic, and a reader's
    suspicion of it is doing useful work. (#2134, #2158, #2160, #2180.)

    What was missing is any way to find out what the column really holds without reading
    the adapter's source. This sidecar closes that: it names the modality, the
    wavelength, and — the part that matters — the evidence class behind the wavelength,
    so a consumer can tell an instrument record from our own inference.

    Revising a wavelength stays a one-line edit to schema/measurement_modalities.yaml;
    this file is regenerated from it and never hand-edited.
    """
    mod = _load_modalities().get(modality_id)
    ev = mod.wavelength_evidence
    lines = [
        "# Generated by build_round2_replicate_statistics.py — do not edit.",
        "# Source of truth: src/microgrowagents/schema/measurement_modalities.yaml",
        f"modality_id: {mod.modality_id}",
        f"quantity: {mod.quantity}",
        f"measurement_type: {mod.measurement_type}",
        f"unit: {mod.unit}",
        f"calibrated: {str(mod.calibrated).lower()}",
        f"wavelength_nm: {mod.wavelength_nm if mod.wavelength_nm is not None else 'null'}",
    ]
    if ev is not None:
        lines += [
            "wavelength_evidence:",
            f"  evidence_class: {ev.evidence_class}",
            f"  basis: >-\n    {' '.join(ev.basis.split())}",
        ]
        if ev.attributed_by:
            lines.append(f"  attributed_by: {ev.attributed_by}")
        lines.append(f"  revisable: {str(ev.revisable).lower()}")
    # State the prefix this modality's columns CARRY ONCE THE PIPELINE HAS FINISHED, and
    # do not try to introspect the directory. Two things were wrong before:
    #   - it asserted "columns are named OD600_*" unconditionally, which became false the
    #     moment the Abs740 rename landed — a provenance sidecar contradicting its own data;
    #   - reading the headers instead was worse, because the sidecar is written by the
    #     adapter BEFORE postprocess renames anything, so it recorded a transient state.
    # `column_prefix` comes from the CALLER, because the caller is what passes
    # measurement_type to postprocess — and the two can differ. The 590 nm path passes
    # "Abs590" while its registry entry's measurement_type is "od_590", so deriving the
    # prefix from the registry alone would have written a sidecar claiming od_590 beside
    # Abs590_* columns. Found by review before any 590 nm output was regenerated.
    # The note's last clause is out of date and is kept on purpose (#2235): round 1's
    # 600 nm has been attested by the operator since 2026-12-14 (#2234), not inferred, and
    # the registry entry mod:r1_od600 holds the current evidence. The recorded sidecars
    # are compared bytewise by five replays, and two of them are frozen records inside a
    # distributed archive (provenance/replay_inputs/matched_culture_pareto.json), so the
    # text changes only when that archive is superseded. What still holds: no instrument
    # export records round 1's wavelength, which is why its columns keep the generic name.
    lines += [
        f"column_prefix_after_postprocess: {column_prefix or mod.measurement_type}",
        "column_note: >-",
        "    Read `wavelength_nm` above, never a column name. The adapter writes generic",
        "    OD600_* columns and `postprocess_measurement_data.py` renames them to the",
        "    prefix named above; a directory still showing OD600_* has not been",
        "    postprocessed. Names encode the quantity where it can be evidenced and stay",
        "    deliberately generic where it cannot — round-1 keeps OD600_* because its",
        "    600 nm is inferred, not recorded.",
        "",
    ]
    path = out_dir / "measurement_modality.yaml"
    path.write_text("\n".join(lines))
    return path


def build_growth(
    data_dir: Path,
    output_base: Path,
    wavelength: int = 740,
    measurement_type: str = "OD600",
    output_suffix: str = "",
    target_hours: list[float] | None = None,
) -> Path:
    """Build round-2 growth output directory from Biolog raw CSVs + lookups.

    Args:
        data_dir: Round-2 source directory (contains raw CSVs + lookups).
        output_base: Base outputs directory (typically ``outputs/``).
        wavelength: Biolog wavelength to filter on (740 and 590 are both biomass OD).
        measurement_type: Logical measurement label; written to ``.measurement_type``
            so postprocess renames the standard ``OD600_*`` columns to this.
        output_suffix: Appended to the source-data-id to disambiguate sibling
            output dirs (e.g. ``"_redox"`` for the 590-nm channel).
        target_hours: Elapsed hours to sample for t1/t2/t3. ``None`` keeps the
            legacy ``[3, 24, last]`` picks. Pass ``[3.0, 6.0, 9.0]`` to align
            with the arsenazo run — see :func:`_select_three_timepoints`.
    """
    source_id = source_data_id_from_dir(data_dir) + output_suffix
    prefix = file_prefix(source_id)
    out_dir = output_dir_for(output_base, source_id, mode="absolute")
    out_dir.mkdir(parents=True, exist_ok=True)

    well_assign = pd.read_excel(data_dir / "well_assignment.xlsx")
    well_assign.columns = [c.strip() for c in well_assign.columns]
    # Normalize Well to the raw-CSV style "A01"/"H12"; some round-2 sheets
    # use "A1"/"H12" without zero-padding.
    well_assign["Well"] = well_assign["Well"].astype(str).str.replace(
        r"^([A-H])(\d)$", r"\g<1>0\g<2>", regex=True
    )
    # well_assignment.xlsx is shared with the Nd plate and includes 48 row-B
    # Nd calibration standards (no medium, no cells). Drop them before growth
    # aggregation; they would otherwise show up as four bogus conditions.
    well_assign = well_assign[
        ~well_assign["Condition_ID"].astype(str).str.match(NB_STANDARD_RE)
    ].copy()

    rollup = pd.read_csv(data_dir / "condition_design_outputs_merged.csv")
    rollup = rollup.rename(columns={"condition": "Condition_ID", **INGREDIENT_MAP})

    raw_csvs = sorted(data_dir.glob("SN1_PM08_custom_SN1_*_RawReads.csv"))
    per_well_rows: list[dict] = []
    for plate_num, csv_path in enumerate(raw_csvs, start=1):
        plate_df = _load_biolog_plate(csv_path, wavelength=wavelength)
        tp_idx = _select_three_timepoints(plate_df["Read At"], target_hours=target_hours)
        well_cols = [c for c in plate_df.columns if re.fullmatch(r"[A-H](0[1-9]|1[0-2])", c)]
        for well in well_cols:
            values = plate_df.loc[tp_idx, well].tolist()
            per_well_rows.append(
                {
                    "Plate": plate_num,
                    "Well": well,
                    "OD600_t1": values[0],
                    "OD600_t2": values[1],
                    "OD600_t3": values[2],
                }
            )

    per_well = pd.DataFrame(per_well_rows)
    merged = well_assign.merge(per_well, on=["Plate", "Well"], how="inner")
    merged = merged.merge(
        rollup[["Condition_ID", *INGREDIENT_MAP.values()]], on="Condition_ID", how="left"
    )

    # Round-1 processed_data columns include MPOB_Condition_Number, Volume_ml,
    # Transfer_ml. These are not in round-2 deliverables; fill with NaN so the
    # downstream consumers see the expected schema and skip missing fields.
    if "MPOB_Condition_Number" not in merged.columns:
        merged["MPOB_Condition_Number"] = (
            merged["Condition_ID"].str.extract(r"MPOB_(\d+)", expand=False).astype("Int64")
        )
    for col in ("Volume_ml", "Transfer_ml"):
        if col not in merged.columns:
            merged[col] = pd.NA

    ordered_cols = [
        "Condition_ID", "MPOB_Condition_Number", "Well", "Replicate",
        "Volume_ml", "Transfer_ml",
        *INGREDIENT_MAP.values(),
        "OD600_t1", "OD600_t2", "OD600_t3",
        "Plate",
    ]
    merged = merged[[c for c in ordered_cols if c in merged.columns]]

    write_processed_data(merged, out_dir, prefix, mode="absolute", measurement="OD600")
    write_replicate_statistics(merged, out_dir, prefix, mode="absolute", measurement="OD600")
    write_control_statistics(merged, out_dir, prefix, measurement="OD600")

    # Always declare the measurement type, so postprocess renames the generic OD600_*
    # columns to the real quantity on EVERY path. Until 2026-07-29 this was written only
    # when `measurement_type != "OD600"`, and the growth path defaulted to "OD600" — so
    # the one output holding 740 nm was also the one output that never got renamed.
    (out_dir / ".measurement_type").write_text(measurement_type)

    # Keyed on WAVELENGTH, which is what actually distinguishes these, rather than on
    # `measurement_type != "OD600"`. That test worked only while the growth path left its
    # type at the default; the moment growth declared "Abs740" it would have selected the
    # 590 nm modality (mod:r2_od_590) and mislabelled the sidecar 590 nm.
    write_modality_sidecar(
        out_dir,
        # The ENDPOINT modality, not mod:r2_growth_740. This output holds absorbances
        # sampled at three timepoints, not the absorbance-hours integral that entry
        # describes — copying it declared a false measurement_type and unit beside
        # correctly-named data.
        "mod:r2_od_590" if int(wavelength) == 590 else "mod:r2_growth_740_endpoint",
        column_prefix=measurement_type,
    )
    return out_dir


def build_growth_samewell(data_dir: Path, output_base: Path) -> Path:
    """Build a growth rollup from the arsenazo plate's OWN 600 nm reads.

    The arsenazo run measures cell density (600 nm) and Nd (660 nm) in the
    *same wells at the same timepoints* (3 / 6 / 9 h). The round-2 README is
    explicit that ``OD600_net`` (biotic minus the matched abiotic well) is the
    cells-only growth signal and is what any growth analysis should use.

    The Biolog path (:func:`build_growth`) instead reads a different physical
    plate on a different time base, so pairing it with Nd per condition is a
    join across experiments. This builder exists so that growth-vs-Nd analyses
    can be run on genuinely paired measurements.

    Emits ``OD600_t{1,2,3}`` from ``OD600_net_t{1,2,3}``. No ``.measurement_type``
    marker is written into ``data_dir`` — that file is shared with
    :func:`build_nd`, which sets it to ``Nd_uM``; overwriting it would corrupt
    the Nd path.
    """
    source_id = source_data_id_from_dir(data_dir) + "_samewell_od600"
    prefix = file_prefix(source_id)
    out_dir = output_dir_for(output_base, source_id, mode="absolute")
    out_dir.mkdir(parents=True, exist_ok=True)

    wide = pd.read_csv(data_dir / "master_wide_with_nd_predictions.csv")
    samples = wide[~wide["Condition_ID"].astype(str).str.match(NB_STANDARD_RE)].copy()
    samples = samples.rename(columns=INGREDIENT_MAP)

    for i in (1, 2, 3):
        samples[f"OD600_t{i}"] = pd.to_numeric(
            samples[f"OD600_net_t{i}"], errors="coerce"
        )

    if "MPOB_Condition_Number" not in samples.columns:
        samples["MPOB_Condition_Number"] = (
            samples["Condition_ID"].str.extract(r"MPOB_(\d+)", expand=False).astype("Int64")
        )
    for col in ("Volume_ml", "Transfer_ml"):
        samples[col] = pd.NA

    ordered_cols = [
        "Condition_ID", "MPOB_Condition_Number", "Well", "Replicate",
        "Volume_ml", "Transfer_ml",
        *INGREDIENT_MAP.values(),
        "OD600_t1", "OD600_t2", "OD600_t3",
        "Plate",
    ]
    samples = samples[[c for c in ordered_cols if c in samples.columns]]

    write_processed_data(samples, out_dir, prefix, mode="absolute", measurement="OD600")
    write_replicate_statistics(samples, out_dir, prefix, mode="absolute", measurement="OD600")
    write_control_statistics(samples, out_dir, prefix, measurement="OD600")
    # The arsenazo plate's own 600 nm read — same wells, same timepoints as the Nd
    # readout. This is the axis the manuscript reports after the 2026-07-29 decision.
    #
    # column_prefix="OD600" explicitly, because this path writes OD600_* and runs NO
    # postprocess (its replay command has no rename step). Without the override the
    # sidecar would fall back to the registry's measurement_type, "OD600_net", and
    # declare a prefix these columns do not use — on the manuscript's reported axis, of
    # all places. The redox path had the same defect one wavelength over.
    write_modality_sidecar(out_dir, "mod:r2_arsenazo_od600", column_prefix="OD600")
    return out_dir


# ------------------------------- Nd path --------------------------------- #


def build_nd(data_dir: Path, output_base: Path, keep_t1: bool = False) -> Path:
    """Build round-2 Nd-uptake output directory from master_wide_with_nd_predictions.csv.

    The wide CSV contains ``Nd_uM_remaining_t{1,2,3}`` and per-well 1σ
    ``Nd_sigma_uM_t{1,2,3}``. We emit ``OD600_t{1,2,3}`` columns (the round-1
    convention) so that running ``scripts/postprocess_measurement_data.py`` on
    the output dir will rename them back to ``Nd_uM_t{1,2,3}``. Per-condition
    σ is carried as ``Nd_sigma_uM_t{1,2,3}_mean`` (mean of per-well σ).

    By default Nd_uM_remaining_t1 (and its σ) is masked to NaN because the
    arsenazo III–Nd colour reaction is not equilibrated at the 3-hour read
    (per round-2 README "Important data-quality caveat"). The Pareto step
    already fits on t3, but downstream CSV consumers would otherwise see
    unphysical negative t1 values. Pass ``keep_t1=True`` to retain the raw
    t1 values for method-development inspection.
    """
    source_id = source_data_id_from_dir(data_dir)
    prefix = file_prefix(source_id)
    out_dir = output_dir_for(output_base, source_id, mode="absolute")
    out_dir.mkdir(parents=True, exist_ok=True)

    wide = pd.read_csv(data_dir / "master_wide_with_nd_predictions.csv")
    # Filter row-B calibration standards (Condition_ID like "Nd_7.5uM").
    samples = wide[~wide["Condition_ID"].astype(str).str.match(NB_STANDARD_RE)].copy()

    # Map design columns to the round-1 ingredient names so the response-
    # surface code's _detect_ingredient_columns picks them up via the _first suffix.
    samples = samples.rename(columns=INGREDIENT_MAP)

    if not keep_t1:
        # Documented t1 calibration bias — round-2 brief says: "the t1
        # calibrations have lower slope (~0.006 vs ~0.009 at t2/t3) and
        # worse R²"; t1 Nd_uM_remaining is systematically biased low and
        # produces an artifactual 'Nd increases over time' pattern.
        samples["Nd_uM_remaining_t1"] = float("nan")
        samples["Nd_sigma_uM_t1"] = float("nan")

    # Use the collaborator's predicted Nd-remaining as our t1/t2/t3 signal.
    # We are emitting under OD600_* names; postprocess will rename to Nd_uM_*.
    samples["OD600_t1"] = samples["Nd_uM_remaining_t1"]
    samples["OD600_t2"] = samples["Nd_uM_remaining_t2"]
    samples["OD600_t3"] = samples["Nd_uM_remaining_t3"]

    if "MPOB_Condition_Number" not in samples.columns:
        samples["MPOB_Condition_Number"] = (
            samples["Condition_ID"].str.extract(r"MPOB_(\d+)", expand=False).astype("Int64")
        )
    for col in ("Volume_ml", "Transfer_ml"):
        samples[col] = pd.NA

    ordered_cols = [
        "Condition_ID", "MPOB_Condition_Number", "Well", "Replicate",
        "Volume_ml", "Transfer_ml",
        *INGREDIENT_MAP.values(),
        "OD600_t1", "OD600_t2", "OD600_t3",
        "Plate",
        "Nd_sigma_uM_t1", "Nd_sigma_uM_t2", "Nd_sigma_uM_t3",
    ]
    samples = samples[[c for c in ordered_cols if c in samples.columns]]

    write_processed_data(samples, out_dir, prefix, mode="absolute", measurement="OD600")
    write_replicate_statistics(
        samples,
        out_dir,
        prefix,
        mode="absolute",
        measurement="OD600",
        extra_mean_cols=["Nd_sigma_uM_t1", "Nd_sigma_uM_t2", "Nd_sigma_uM_t3"],
    )
    write_control_statistics(samples, out_dir, prefix, measurement="OD600")

    # Drop .measurement_type markers so the downstream pipeline can flip
    # OD600_* back to Nd_uM_* (matches scripts/preprocess_measurement_data.py).
    # postprocess reads it from the source data dir; visualize reads it from
    # the output dir — write both.
    (out_dir / ".measurement_type").write_text("Nd_uM")
    write_modality_sidecar(out_dir, "mod:r2_nd")
    (data_dir / ".measurement_type").write_text("Nd_uM")
    return out_dir


# ------------------------------ CLI driver ------------------------------- #


def main() -> int:
    parser = argparse.ArgumentParser(description="Build round-2 replicate statistics")
    sub = parser.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("growth", help="Build outputs from Biolog raw CSVs + rollup")
    g.add_argument("data_dir", type=Path)
    g.add_argument("--output-base", type=Path, default=Path("outputs"))
    g.add_argument(
        "--target-hours", type=float, nargs=3, default=None, metavar=("T1", "T2", "T3"),
        help="Elapsed hours to sample for t1/t2/t3. Default [3, 24, last]. Use "
             "'--target-hours 3 6 9' to time-align with the arsenazo run, whose "
             "t1/t2/t3 ARE 3/6/9 h — the labels otherwise collide.",
    )
    g.add_argument(
        "--output-suffix", default="",
        help="Appended to the source-data-id so a variant build does not "
             "overwrite the default one (e.g. '_t369').",
    )
    gs = sub.add_parser(
        "growth-samewell",
        help="Build growth from the arsenazo plate's own 600 nm reads (same "
             "culture and timepoints as Nd, split into two preparations)",
    )
    gs.add_argument("data_dir", type=Path)
    gs.add_argument("--output-base", type=Path, default=Path("outputs"))
    gr = sub.add_parser(
        "growth-redox",
        help="Build a sibling outputs dir for the 590 nm channel — a 2nd biomass OD "
        "wavelength (standard plates, no dye; 'redox'/'_redox' are legacy names, #263)",
    )
    gr.add_argument("data_dir", type=Path)
    gr.add_argument("--output-base", type=Path, default=Path("outputs"))
    n = sub.add_parser("nd", help="Build outputs from master_wide_with_nd_predictions.csv")
    n.add_argument("data_dir", type=Path)
    n.add_argument("--output-base", type=Path, default=Path("outputs"))
    n.add_argument(
        "--keep-t1",
        action="store_true",
        help="Retain raw Nd_uM_remaining_t1 values (default: masked to NaN due to "
        "documented arsenazo-equilibration bias at the 3 h read).",
    )
    args = parser.parse_args()

    if args.cmd == "growth":
        # measurement_type="Abs740", not the "OD600" default. Issue #84: this path reads
        # the Biolog at 740 nm, and leaving the default meant no `.measurement_type`
        # marker was written, so postprocess never renamed the columns — the output said
        # OD600 while holding 740 nm. Not an unevidenced wavelength but a CONTRADICTED
        # one, which is worse, and it was the only path in the pipeline where that was
        # true (Nd and redox both declare themselves; round-1 and the arsenazo same-well
        # read genuinely are 600 nm).
        #
        # `Abs740` is legitimate under #84's revised design, which forbids wavelengths we
        # cannot EVIDENCE rather than wavelengths as such: the Biolog export states 740 nm
        # in a machine-written field, so the name asserts only what the instrument said.
        # Round-1's 600 nm stays the obviously-generic `OD600` because no instrument
        # export records it: the operator attested it on 2026-12-14 (#2234); until then
        # it was INFERRED_NOT_OBSERVED.
        out = build_growth(
            args.data_dir,
            args.output_base,
            measurement_type="Abs740",
            output_suffix=args.output_suffix,
            target_hours=args.target_hours,
        )
    elif args.cmd == "growth-samewell":
        out = build_growth_samewell(args.data_dir, args.output_base)
    elif args.cmd == "growth-redox":
        out = build_growth(
            args.data_dir,
            args.output_base,
            wavelength=590,
            measurement_type="Abs590",
            output_suffix="_redox",
        )
    else:
        out = build_nd(args.data_dir, args.output_base, keep_t1=args.keep_t1)
    print(f"✓ Built round-2 analysis directory: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
