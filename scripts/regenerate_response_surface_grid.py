#!/usr/bin/env python3
"""Regenerate the pairwise response-surface grid for the six round-2 factors (#595).

This is the manuscript's pairwise grid (``REPRODUCIBILITY.md`` Figure 6, the document's
Figure 7): a 6 x 6 matrix whose upper triangle shows one kinetic metric and whose lower
triangle shows another, one factor pair per off-diagonal panel. Before this script existed
the grid had no generator in this repository — the render in the document was pasted in
from outside, and its in-render title called the lower-triangle quantity a "specific growth
rate". It is not one. ``scripts/fit_kinetic_curves.py`` establishes that the Zwietering
``mu_max`` is the maximum ABSOLUTE SLOPE of the fitted curve, in OD/h, so the label is
wrong by a unit and a concept, and text edits cannot reach pixels. This script renders the
grid from the repository's own kinetic fits with the quantity named for what it is.

What is drawn
-------------
* **Upper triangle** — AUC above baseline (OD·h): the blank-corrected integral of the
  measured curve over the full kinetic run (``AUC_above_baseline`` in the per-well fit
  table). A measured quantity, so every well contributes.
* **Lower triangle** — fitted maximum slope (OD h⁻¹): the Gompertz ``mu_max``. A fitted
  parameter, so only wells whose fit describes the data (``fit_quality_ok``, i.e. R² at or
  above ``fit_kinetic_curves.R2_THRESHOLD``) contribute. This is the same WELL gate as
  ``build_metric_sensitivity_table.py``. The condition rules differ: the surface mean
  needs at least one acceptable well, whereas the sensitivity table's within-plate
  contrast needs at least two condition wells and two control wells on that plate.
  A condition with no acceptable fit is left out of the slope surface, and the title
  reports each surface's own condition count.
* Each panel is a slice through ONE surface fitted on all six factors (thin-plate-spline
  RBF on unit-scaled coordinates), with the four factors not on the panel's axes held at
  the reference condition (``--reference``, default MPOB_008). Smoothing is chosen by
  leave-one-out cross-validation unless ``--smoothing`` pins it.
* **Skill is a NESTED leave-one-out figure (#720).** The first version of this script
  chose the smoothing by leave-one-out and then printed that same loop's RMSE and R² as
  the surface's skill. A score that was minimised over a hyper-parameter is a tuning
  score, not a held-out estimate, and the ~0.65 (AUC) / ~0.73 (slope) it produced on the
  round-2 data are optimistic by an amount that version never measured. Now each held-out
  condition is predicted by a surface whose smoothing was chosen on the OTHER conditions
  only (inner leave-one-out over ``SMOOTHING_CANDIDATES``), and the RMSE of those
  predictions — and the R² it implies against a predict-the-mean null — is what the title
  reports as skill. The smoothing-selection score is still written, in its own column,
  labelled as the tuning score it is, so the two cannot be conflated again. The
  per-condition held-out predictions and residuals go to ``_conditions.tsv``: that is the
  only uncertainty representation these surfaces carry — the drawn surface has NO
  pointwise band, and the title says so.
* **Plate-referenced variant, alongside (#720).** Every designed round-2 condition sits on
  exactly one plate, so condition and plate are confounded; ``ctrl_media`` is the one
  medium replicated on all four plates. ``--reference-mode plate`` expresses every well's
  metric as its difference from the mean of its own plate's ``ctrl_media`` wells before
  the condition means are taken, so an ADDITIVE plate offset cancels by construction and the
  surface is fitted on within-plate contrasts (a condition-by-plate interaction cannot be
  identified by this design under any referencing). ``--reference-mode both`` (the default) renders the
  raw and plate-referenced grids side by side and writes one ``_skill.tsv`` holding both
  modes' held-out and tuning scores, so the two are compared in one table.
* **Control inclusion (#772).** Keep ``ctrl_media`` in the fitted surfaces and in their
  held-out skill, counting it once wherever its metric is usable. The skill table also
  reports separate control-excluded fits as diagnostics, with smoothing selected
  independently and the same factor scaling. Those diagnostics do not change the
  rendered surfaces or their per-condition held-out predictions.
* Dots are ALL conditions projected onto the panel's two factors — their other four
  factors vary, so they do not lie on the drawn slice — coloured by the measured metric of
  that triangle on the slice's colour scale.
* ★ marks the argmax of the slice within the panel. A thin-plate spline carries a linear
  tail, so a slice with no interior optimum peaks at the panel edge; such a star is drawn
  HOLLOW and recorded as ``argmax_on_boundary`` in the panels table, because it reports the
  direction of extrapolation, not an optimum. ■ marks the reference condition.

Inputs
------
* Per-well kinetic fits at the reporting wavelength, produced by::

      uv run python scripts/fit_kinetic_curves.py \\
          data/experimental/plate_designs_v10_maxprooptblock_long__round2_results \\
          --wavelength 590 --output outputs/round2_kinetic_fits_590

* The delivered round-2 condition table (``condition_design_outputs_merged.csv``) for the
  six designed factor levels. This is the file whose factor levels match what the bench
  ran (round-2 methanol reaches 499.9 mM); ``pipetting_protocol_v10.csv`` is a generated
  suggestion that never reached the bench and must not be used as the design reference.
  All six factor columns are in mM — ``factors_v10.json`` declares every factor in mM, and
  the table's ``ctrl_media`` row carries CoCl2 = PQQ = 0.001, the control medium's 1 µM of
  each — so cobalt and PQQ are displayed in µM. (The table's README calls PQQ µM; that
  line is wrong, see the issue filed from the #595 review.)

Outputs (under ``--output-dir``, local-only like every ``outputs/`` artifact)
--------
The stem is ``response_surface_grid_<wl>nm`` for the raw metrics and
``response_surface_grid_<wl>nm_plate_referenced`` for the plate-referenced ones.

* ``<stem>.png`` / ``.pdf`` — the figure.
* ``<stem>_conditions.tsv`` — the per-condition values the surfaces were fitted on (factor
  levels in display units, both metrics, well counts) plus each metric's nested held-out
  prediction and residual (``<metric>_heldout_pred``, ``<metric>_heldout_resid``).
* ``<stem>_panels.tsv`` — one row per panel: the slice argmax location and value, whether it
  sits on the panel boundary, and the reference coordinates. Appended after those original
  columns, whose order and text never change: the plotted range (``x_lo``/``x_hi``/
  ``y_lo``/``y_hi``, in the display units of the argmax), ``grid_n``, which end of each axis
  the argmax sits on (``x_edge``/``y_edge``: ``min``, ``max`` or ``interior``), the surface's
  prediction at the reference condition (``reference_value``), how much the prediction
  changes along each grid line through the argmax (``x_span_at_argmax``/
  ``y_span_at_argmax``: max minus min of that row or column), the metric's nested held-out
  RMSE (``nested_loocv_rmse`` at full precision; ``_skill.tsv`` writes the same value
  rounded to 10 significant digits), and how far the maximum rises above the nearer end of
  each of those lines (``x_end_gap``/``y_end_gap``; 0 when the argmax is that end).

  These columns describe the maximum of the GRID, not of the continuous surface. An edge
  label can change with the grid resolution, so a finer grid refines the location but
  cannot confirm it; the end gaps show how far an ``interior`` maximum stands above the
  end it would otherwise sit on. ``argmax_value``, the spans and the end gaps are
  predictions of the unclipped surface, whereas the panel's colour fill is clipped to the
  metric's observed range, so a span can exceed the colour change visible along the line.
  The held-out RMSE is an average error at the design points, not a pointwise band: a span
  or end gap below it means that axis is flat within the held-out error, and a larger one
  is not by itself a resolved change.

  ``--check-grid-factor K`` also locates each maximum on a K-times finer grid over the
  same range (``K*(grid_n-1)+1`` points per axis, so every drawn grid point is on it, up to
  floating-point rounding of the coordinates) and appends ``fine_argmax_x``/
  ``fine_argmax_y``/``fine_x_edge``/``fine_y_edge``/``fine_argmax_value``/``fine_grid_n``/
  ``fine_x_end_gap``/``fine_y_end_gap``. Its cost grows with K²: K = 10 on the default
  60-point grid evaluates 591 x 591 points per panel. Neither addition changes the figure.

  ``--design-rules mp_medium`` (review of 2026-12-04) applies the Round-2 design rules of
  ``create_mp_medium_filter()`` to each slice, whose other four factors sit at the reference:
  the concentrations they exclude are filled grey, each star moves to the highest prediction
  they allow (hollow when it is on the panel edge or next to an excluded grid point), and
  ``design_rules``/``excluded_share``/``feasible_argmax_x``/``feasible_argmax_y``/
  ``feasible_argmax_value``/``feasible_on_boundary``/``feasible_on_rule_limit``/
  ``share_above_scale``/``share_below_scale`` are appended (after the ``fine_*`` columns,
  and followed by ``fine_feasible_*`` when both options are given). The original columns
  keep the unrestricted maximum. A reference condition that breaks the rules is refused.
  Predictions beyond the colour scale are hatched and outlined in every mode. The figure is
  drawn at its printed width, 6.5 in, so its type sizes are the printed ones.
* ``<stem>_render.json`` — the full diagnostic title (kept when ``--no-title`` hides it),
  title visibility, dpi, reference and wavelength; then the path and SHA-256 of each input
  (``inputs``) and the generator's path, SHA-256, ``git_commit`` and
  ``generator_matches_commit`` (``generator``). The commit is recorded only when HEAD's
  copy of this script is byte-for-byte the file that ran (``generator_matches_commit``
  true). An uncommitted edit records a null commit with ``generator_matches_commit``
  false. When git cannot answer (no git, the directory holding ``scripts/`` is not the top
  of a checkout, or HEAD does not hold the script), both are null and that is reported as a
  degraded operation.
* ``<stem>_smoothing.tsv`` — the smoothing-SELECTION table (tuning leave-one-out RMSE per
  candidate, the null-model RMSE, and the chosen value). Nothing in it is a skill figure.
* ``response_surface_grid_<wl>nm_skill.tsv`` — one row per metric, reference mode, and
  control arm (``included`` for the reported fit, ``excluded`` for the diagnostic;
  ``absent`` when a metric has no usable control point):
  ``nested_loocv_rmse`` / ``r2_nested`` (the held-out skill), ``selection_loocv_rmse`` /
  ``r2_selection`` (the tuning score), the null RMSE, n, and the chosen smoothing.
  ``minimum_wells_per_condition`` and ``requires_good_fit`` record the condition rule:
  at least one well, with the fit-quality gate applied only to fitted parameters.
  An exclusion diagnostic that cannot be fitted or scored is omitted with an explicit
  degraded-operation report; the reported fit retains the control. Strict failure mode
  (``MGA_STRICT_FAILURES=1``) raises with the diagnostic's original error as the cause.

The archived first-version grid stays in ``outputs/round2_response_surface_grid/``
(``ARCHIVED_OUTPUT_DIR``); this script never writes there by default.

Usage::

    uv run python scripts/regenerate_response_surface_grid.py
    uv run python scripts/regenerate_response_surface_grid.py --reference-mode raw --grid-n 80
    uv run python scripts/regenerate_response_surface_grid.py --reference-mode raw --check-grid-factor 10
"""

from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Sequence

import numpy as np
import pandas as pd

from microgrowagents.failures import report_degraded_operation

#: This file: the generator whose identity ``_render.json`` records.
SCRIPT = Path(__file__).resolve()
REPO = SCRIPT.parents[1]

DEFAULT_FITS = REPO / "outputs" / "round2_kinetic_fits_590" / "per_well_gompertz_590nm.tsv"
DEFAULT_CONDITIONS = (
    REPO
    / "data"
    / "experimental"
    / "plate_designs_v10_maxprooptblock_long__round2_results"
    / "condition_design_outputs_merged.csv"
)
#: The first-version grid (tuning score reported as skill, #720) is archived here, untouched.
ARCHIVED_OUTPUT_DIR = REPO / "outputs" / "round2_response_surface_grid"
DEFAULT_OUTPUT_DIR = REPO / "outputs" / "round2_response_surface_grid_nested_cv"

CONTROL = "ctrl_media"

#: How each well's metric is referenced before the condition means are taken.
REFERENCE_MODES: tuple[str, ...] = ("raw", "plate")
PLATE_COLUMN = "Plate"

#: Smoothing values tried by leave-one-out CV, on unit-scaled coordinates.
SMOOTHING_CANDIDATES: tuple[float, ...] = (0.01, 0.03, 0.1, 0.3, 1.0, 3.0, 10.0)

#: Design rules a slice can be masked by (``--design-rules``). ``mp_medium`` is the Round-2
#: rule set of :func:`microgrowagents.utils.design_constraints.create_mp_medium_filter`
#: (osmolarity and carbon to nitrogen); ``none`` masks nothing and is the default.
DESIGN_RULES: tuple[str, ...] = ("none", "mp_medium")
#: The factor order that filter indexes, which ``FACTORS`` must keep.
MP_MEDIUM_FACTOR_ORDER: tuple[str, ...] = ("Phosphates", "NH4SO4", "CoCl2", "Succinate", "Methanol", "PQQ")

#: The figure is drawn at the width it is printed at, so its type sizes are the printed ones.
PRINT_WIDTH_IN = 6.5
TICK_PT, FACTOR_PT, COLORBAR_PT, KEY_PT, TITLE_PT = 7.0, 7.5, 7.0, 7.0, 6.5
#: Fill of concentrations the design rules exclude, and the hatch over predictions beyond the colour scale.
EXCLUDED_GREY = "#C8C8C8"
ABOVE_HATCH, BELOW_HATCH = "//////", "\\\\\\\\\\\\"


@dataclass(frozen=True)
class Factor:
    """One designed factor: its column in the condition table and how it is displayed."""

    column: str
    label: str
    #: Multiplier from the table's unit (mM) to the displayed unit.
    display_scale: float = 1.0


#: The six designed factors, in the order the manuscript caption lists them.
FACTORS: tuple[Factor, ...] = (
    Factor("Phosphates", "Total phosphate (mM)"),
    Factor("NH4SO4", "(NH₄)₂SO₄ (mM)"),
    Factor("CoCl2", "CoCl₂ (µM)", 1000.0),
    Factor("Succinate", "Succinate (mM)"),
    Factor("Methanol", "Methanol (mM)"),
    Factor("PQQ", "PQQ (µM)", 1000.0),
)
FACTOR_COLUMNS: tuple[str, ...] = tuple(f.column for f in FACTORS)


@dataclass(frozen=True)
class Metric:
    """A per-condition kinetic metric and where it comes from in the per-well table."""

    key: str
    per_well_column: str
    label: str
    unit: str
    #: Fitted parameters are only meaningful where the fit describes the data.
    requires_good_fit: bool
    cmap: str
    #: Colorbar tick format; the slope is ~0.005 OD/h so it needs more decimals than the AUC.
    tick_format: str
    #: Format for the leave-one-out RMSE in the title.
    rmse_format: str


AUC = Metric("auc_above_baseline", "AUC_above_baseline", "AUC above baseline (OD·h)", "OD·h", False, "viridis", "%.1f", "{:.2f}")
SLOPE = Metric("max_slope", "mu_max", "fitted maximum slope (OD h⁻¹)", "OD h⁻¹", True, "magma", "%.4f", "{:.4f}")

#: Upper triangle (row < column) shows AUC; lower triangle (row > column) shows the slope.
UPPER, LOWER = AUC, SLOPE

PER_WELL_REQUIRED = ("Condition_ID", AUC.per_well_column, SLOPE.per_well_column, "fit_quality_ok")


# ── per-condition inputs ───────────────────────────────────────────────────────


def _as_bool(series: pd.Series) -> pd.Series:
    """Read a flag column whether pandas parsed it as bool or left it as text."""
    if series.dtype == bool:
        return series
    return series.astype(str).str.strip().str.lower().map({"true": True, "false": False}).fillna(False)


def plate_reference(per_well: pd.DataFrame) -> pd.DataFrame:
    """Express each well's metrics as differences from its own plate's ``ctrl_media`` mean.

    The AUC reference is the mean over every control well on the plate; the slope
    reference is the mean over the plate's ``fit_quality_ok`` control wells, since the
    slope of a rejected fit is not a value. A plate with no usable control well for a
    metric cannot be referenced and is refused rather than silently left raw.
    """
    if PLATE_COLUMN not in per_well.columns:
        raise SystemExit(f"per-well fit table lacks the {PLATE_COLUMN!r} column needed for --reference-mode plate")
    out = per_well.copy()
    ctrl = out[out["Condition_ID"] == CONTROL]
    good_ctrl = ctrl[_as_bool(ctrl["fit_quality_ok"])]
    plates = sorted(out[PLATE_COLUMN].unique())
    for metric, pool in ((AUC, ctrl), (SLOPE, good_ctrl)):
        ref = pool.groupby(PLATE_COLUMN)[metric.per_well_column].mean()
        lacking = [int(p) for p in plates if p not in ref.index or not np.isfinite(ref[p])]
        if lacking:
            raise SystemExit(
                f"plate(s) {lacking} have no usable {CONTROL} well for {metric.per_well_column}; "
                "cannot plate-reference"
            )
        out[metric.per_well_column] = out[metric.per_well_column] - out[PLATE_COLUMN].map(ref).to_numpy(dtype=float)
    return out


def plate_referenced(metric: Metric) -> Metric:
    """The same metric, labelled as the within-plate contrast it becomes under plate mode."""
    return dataclasses.replace(metric, label=f"{metric.label}, Δ vs same-plate {CONTROL}")


def aggregate_condition_metrics(per_well: pd.DataFrame, reference_mode: str = "raw") -> pd.DataFrame:
    """Condition means of both metrics from the per-well fit table.

    AUC above baseline is integrated from the measured curve, so every well counts.
    The maximum slope is a fitted parameter and is averaged over ``fit_quality_ok`` wells
    only; a condition with no acceptable fit gets NaN and is left out of the slope surface.
    Under ``reference_mode="plate"`` each well is first referenced to its plate's controls
    (:func:`plate_reference`), so the means are within-plate contrasts.
    """
    missing = [c for c in PER_WELL_REQUIRED if c not in per_well.columns]
    if missing:
        raise SystemExit(f"per-well fit table lacks column(s) {missing}; expected the output of fit_kinetic_curves.py")
    if reference_mode not in REFERENCE_MODES:
        raise SystemExit(f"reference_mode must be one of {REFERENCE_MODES}, got {reference_mode!r}")
    if reference_mode == "plate":
        per_well = plate_reference(per_well)
    good = per_well[_as_bool(per_well["fit_quality_ok"])]
    by_cond = per_well.groupby("Condition_ID")
    out = pd.DataFrame(
        {
            AUC.key: by_cond[AUC.per_well_column].mean(),
            "n_wells": by_cond.size(),
            SLOPE.key: good.groupby("Condition_ID")[SLOPE.per_well_column].mean(),
            "n_good_fit_wells": good.groupby("Condition_ID").size(),
        }
    )
    out["n_good_fit_wells"] = out["n_good_fit_wells"].fillna(0).astype(int)
    out.index.name = "condition"
    return out.reset_index()


def load_conditions(conditions_path: Path, fits_path: Path, reference_mode: str = "raw") -> pd.DataFrame:
    """Join factor levels to condition metrics, refusing inputs a surface cannot be fitted on.

    Every condition with fits must have factor levels; conditions must be unique; factor
    levels and the AUC must be finite. (A NaN factor level makes the RBF return an all-NaN
    surface without raising, so it is rejected here rather than rendered as a blank panel.)
    """
    levels = pd.read_csv(conditions_path)
    missing_cols = [c for c in ("condition", *FACTOR_COLUMNS) if c not in levels.columns]
    if missing_cols:
        raise SystemExit(f"{conditions_path.name} lacks column(s) {missing_cols}")
    levels = levels[["condition", *FACTOR_COLUMNS]]
    dup = sorted(levels.loc[levels["condition"].duplicated(), "condition"].unique())
    if dup:
        raise SystemExit(f"duplicate condition rows in {conditions_path.name}: {dup}")
    per_well = pd.read_csv(fits_path, sep="\t")
    metrics = aggregate_condition_metrics(per_well, reference_mode)
    missing = sorted(set(metrics["condition"]) - set(levels["condition"]))
    if missing:
        raise SystemExit(f"conditions with fits but no factor levels in {conditions_path.name}: {missing}")
    joined = levels.merge(metrics, on="condition", how="inner")
    bad = joined.loc[~np.isfinite(joined[list(FACTOR_COLUMNS)].to_numpy(dtype=float)).all(axis=1), "condition"].tolist()
    if bad:
        raise SystemExit(f"non-finite factor level(s) for {bad} in {conditions_path.name}")
    bad = joined.loc[~np.isfinite(joined[AUC.key].to_numpy(dtype=float)), "condition"].tolist()
    if bad:
        raise SystemExit(f"non-finite {AUC.per_well_column} for {bad} in {fits_path.name}")
    for f in FACTORS:
        joined[f.column] = joined[f.column] * f.display_scale
    return joined.sort_values("condition").reset_index(drop=True)


# ── surfaces ───────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Surface:
    """A metric's RBF model over all six factors, plus what it was fitted on and how well."""

    metric: Metric
    model: Callable[[np.ndarray], np.ndarray]  # scipy RBFInterpolator; the import stays lazy
    lo: np.ndarray  # per-factor axis minima (display units) shared by both surfaces
    hi: np.ndarray
    observed: pd.DataFrame  # conditions the model was fitted on (display units + metric)
    smoothing: float
    kernel: str
    #: Leave-one-out RMSE at the chosen smoothing, i.e. the value the selection minimised.
    #: A TUNING score: it was optimised over the candidates and is not held-out skill.
    selection_rmse: float
    #: Nested leave-one-out RMSE: each condition predicted by a surface whose smoothing was
    #: chosen on the other conditions only. The held-out skill figure (#720).
    nested_rmse: float
    #: Leave-one-out RMSE of predicting each held-out value by the mean of the others.
    null_rmse: float
    #: Nested held-out prediction per row of ``observed``.
    heldout_pred: np.ndarray
    #: How the smoothing was fixed: ``"nested_loocv"`` or ``"argument"`` (``--smoothing``).
    smoothing_selected_by: str

    @property
    def r2_selection(self) -> float:
        """R² implied by the tuning score. Optimistic; reported only as such."""
        return 1.0 - (self.selection_rmse / self.null_rmse) ** 2

    @property
    def r2_nested(self) -> float:
        """R² implied by the nested held-out RMSE against the predict-the-mean null."""
        return 1.0 - (self.nested_rmse / self.null_rmse) ** 2


def unit_scale(x: np.ndarray, lo: np.ndarray, hi: np.ndarray) -> np.ndarray:
    return (x - lo) / (hi - lo)


def _fit_rbf(x01: np.ndarray, y: np.ndarray, smoothing: float, kernel: str):
    from scipy.interpolate import RBFInterpolator

    return RBFInterpolator(x01, y, kernel=kernel, smoothing=smoothing)


def loocv_predictions(x01: np.ndarray, y: np.ndarray, smoothing: float, kernel: str) -> np.ndarray:
    """Plain leave-one-out predictions at one fixed smoothing (no selection inside)."""
    n = len(y)
    pred = np.empty(n)
    for k in range(n):
        keep = np.arange(n) != k
        pred[k] = float(_fit_rbf(x01[keep], y[keep], smoothing, kernel)(x01[k : k + 1])[0])
    return pred


def loocv_rmse(x01: np.ndarray, y: np.ndarray, smoothing: float, kernel: str) -> float:
    """Leave-one-out RMSE of the RBF at one smoothing value."""
    return float(np.sqrt(np.mean((loocv_predictions(x01, y, smoothing, kernel) - y) ** 2)))


def null_loocv_rmse(y: np.ndarray) -> float:
    """Leave-one-out RMSE of the no-surface model: predict each value by the others' mean."""
    n = len(y)
    others_mean = (y.sum() - y) / (n - 1)
    return float(np.sqrt(np.mean((y - others_mean) ** 2)))


def choose_smoothing(
    x01: np.ndarray,
    y: np.ndarray,
    kernel: str,
    candidates: Sequence[float] = SMOOTHING_CANDIDATES,
) -> tuple[float, pd.DataFrame]:
    """Pick the candidate with the lowest leave-one-out RMSE; ties go to the smoother fit."""
    rows = [{"smoothing": s, "selection_loocv_rmse": loocv_rmse(x01, y, s, kernel)} for s in candidates]
    table = pd.DataFrame(rows)
    best = table.sort_values(["selection_loocv_rmse", "smoothing"], ascending=[True, False]).iloc[0]
    return float(best["smoothing"]), table


def nested_loocv_predictions(
    x01: np.ndarray,
    y: np.ndarray,
    kernel: str,
    candidates: Sequence[float] = SMOOTHING_CANDIDATES,
) -> tuple[np.ndarray, np.ndarray]:
    """Held-out prediction for every point, with the smoothing chosen WITHOUT that point.

    Outer loop: hold out condition ``k``. Inner loop: :func:`choose_smoothing` on the other
    ``n - 1`` conditions (their own leave-one-out). Fit on those ``n - 1`` at the chosen
    value and predict ``k``. The held-out point never influences the smoothing that
    predicts it, which is what makes the RMSE of these predictions a skill figure rather
    than the tuning score the single loop in :func:`choose_smoothing` produces (#720).

    Returns the predictions and the per-fold chosen smoothing, both aligned with ``y``.
    """
    n = len(y)
    pred = np.empty(n)
    chosen = np.empty(n)
    for k in range(n):
        keep = np.arange(n) != k
        s, _ = choose_smoothing(x01[keep], y[keep], kernel, candidates)
        chosen[k] = s
        pred[k] = float(_fit_rbf(x01[keep], y[keep], s, kernel)(x01[k : k + 1])[0])
    return pred, chosen


def fit_surface(
    conditions: pd.DataFrame,
    metric: Metric,
    kernel: str,
    smoothing: float | None,
    lo: np.ndarray | None = None,
    hi: np.ndarray | None = None,
) -> tuple[Surface, pd.DataFrame]:
    """Fit one metric's surface on every condition that has a value for it.

    ``lo``/``hi`` are the axis box (display units); when omitted they come from the fitted
    rows. ``build`` passes the box of ALL conditions so both triangles share axes even if
    a dropped-slope condition were a factor extreme.
    """
    cols = list(FACTOR_COLUMNS)
    observed = conditions.dropna(subset=[metric.key]).reset_index(drop=True)
    if len(observed) < 8:
        raise SystemExit(f"only {len(observed)} conditions carry {metric.key}; too few to fit a six-factor surface")
    x = observed[cols].to_numpy(dtype=float)
    y = observed[metric.key].to_numpy(dtype=float)
    lo = x.min(axis=0) if lo is None else np.asarray(lo, dtype=float)
    hi = x.max(axis=0) if hi is None else np.asarray(hi, dtype=float)
    x01 = unit_scale(x, lo, hi)
    if smoothing is None:
        smoothing, table = choose_smoothing(x01, y, kernel)
        heldout, _ = nested_loocv_predictions(x01, y, kernel)
        selected_by = "nested_loocv"
    else:
        # Pinned by the caller, so no selection touched these data: the plain leave-one-out
        # at that value IS held-out, and the tuning score coincides with it.
        heldout = loocv_predictions(x01, y, smoothing, kernel)
        table = pd.DataFrame({"smoothing": [smoothing], "selection_loocv_rmse": [float(np.sqrt(np.mean((heldout - y) ** 2)))]})
        selected_by = "argument"
    null = null_loocv_rmse(y)
    table.insert(0, "metric", metric.key)
    table["null_loocv_rmse"] = null
    table["chosen"] = table["smoothing"] == smoothing
    selection_rmse = float(table.loc[table["chosen"], "selection_loocv_rmse"].iloc[0])
    nested_rmse = float(np.sqrt(np.mean((heldout - y) ** 2)))
    model = _fit_rbf(x01, y, smoothing, kernel)
    surface = Surface(
        metric, model, lo, hi, observed, smoothing, kernel,
        selection_rmse, nested_rmse, null, heldout, selected_by,
    )
    return surface, table


def skill_row(surface: Surface, reference_mode: str, control: str | None = None) -> dict[str, Any]:
    """One row of the ``_skill.tsv``: held-out skill and tuning score in separate columns.

    ``control`` names the reporting arm (#772); by default it reflects whether the
    surface has a usable ``ctrl_media`` point. Pass ``excluded`` for a diagnostic refit.
    """
    if control is None:
        control = "included" if CONTROL in set(surface.observed["condition"]) else "absent"
    return {
        "metric": surface.metric.key,
        "reference_mode": reference_mode,
        "control": control,
        "n": len(surface.observed),
        "minimum_wells_per_condition": 1,
        "requires_good_fit": surface.metric.requires_good_fit,
        "kernel": surface.kernel,
        "smoothing": surface.smoothing,
        "smoothing_selected_by": surface.smoothing_selected_by,
        "nested_loocv_rmse": surface.nested_rmse,
        "r2_nested": surface.r2_nested,
        "selection_loocv_rmse": surface.selection_rmse,
        "r2_selection": surface.r2_selection,
        "null_loocv_rmse": surface.null_rmse,
        "r2_optimism": surface.r2_selection - surface.r2_nested,
    }


def panel_slice(
    surface: Surface,
    x_factor: int,
    y_factor: int,
    reference: np.ndarray,
    grid_n: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Evaluate the surface on a grid over two factors, the other four held at ``reference``.

    ``reference`` is the full six-factor vector in display units. Returns the grid axes (in
    display units) and the metric values, shaped (grid_n, grid_n) with rows along y.
    """
    gx = np.linspace(surface.lo[x_factor], surface.hi[x_factor], grid_n)
    gy = np.linspace(surface.lo[y_factor], surface.hi[y_factor], grid_n)
    points = slice_points(gx, gy, x_factor, y_factor, reference)
    z = surface.model(unit_scale(points, surface.lo, surface.hi)).reshape(len(gy), len(gx))
    return gx, gy, z


def slice_points(gx: np.ndarray, gy: np.ndarray, x_factor: int, y_factor: int, reference: np.ndarray) -> np.ndarray:
    """The six-factor points of a slice grid (display units), rows along y as in :func:`panel_slice`."""
    xx, yy = np.meshgrid(gx, gy)
    points = np.tile(np.asarray(reference, dtype=float), (xx.size, 1))
    points[:, x_factor] = xx.ravel()
    points[:, y_factor] = yy.ravel()
    return points


def design_rule_mask(points: np.ndarray, rules: str) -> np.ndarray:
    """Which six-factor points (display units, ``FACTORS`` order) the design rules allow.

    ``mp_medium`` applies every constraint of ``create_mp_medium_filter()`` (osmolarity at
    most 800, and carbon to nitrogen strictly between 2 and 100), the rules the Round-2
    candidates were filtered by. The points are converted back to the table's mM first;
    cobalt and PQQ do not enter either rule. ``none`` allows every point.
    """
    table = np.atleast_2d(np.asarray(points, dtype=float))
    if rules == "none":
        return np.ones(len(table), dtype=bool)
    if rules != "mp_medium":
        raise SystemExit(f"unknown design rules {rules!r}; choose one of {', '.join(DESIGN_RULES)}")
    if FACTOR_COLUMNS != MP_MEDIUM_FACTOR_ORDER:
        raise SystemExit(f"the mp_medium filter indexes {MP_MEDIUM_FACTOR_ORDER}, not {FACTOR_COLUMNS}")
    from microgrowagents.utils.design_constraints import create_mp_medium_filter

    table = table / np.array([f.display_scale for f in FACTORS])
    allowed = np.ones(len(table), dtype=bool)
    for constraint in create_mp_medium_filter().constraints:
        allowed &= np.asarray(constraint["function"](table, constraint["factor_indices"]), dtype=bool)
    return allowed


def panel_allowed(
    gx: np.ndarray, gy: np.ndarray, x_factor: int, y_factor: int, reference: np.ndarray, rules: str
) -> np.ndarray:
    """The slice grid's design-rule mask, shaped like :func:`panel_slice`'s values."""
    points = slice_points(gx, gy, x_factor, y_factor, reference)
    return design_rule_mask(points, rules).reshape(len(gy), len(gx))


def feasible_maximum(
    gx: np.ndarray, gy: np.ndarray, z: np.ndarray, allowed: np.ndarray, vmin: float, vmax: float
) -> dict[str, Any]:
    """The slice maximum among the grid points the design rules allow, and how much they exclude.

    Returns the ``_panels.tsv`` columns that follow ``design_rules``: the excluded share of
    the grid; the location and value of the highest allowed prediction; whether it lies on
    the panel's edge, or next to an excluded grid point (any of its eight neighbours), where
    the rule rather than the surface bounds it; and the shares of the ALLOWED points whose
    prediction lies above ``vmax`` or below ``vmin``, the colour scale's ends. Like the
    unrestricted columns, this is the grid's maximum: a rule-limited one lies within one
    grid step of the limit, which ``--check-grid-factor`` narrows.
    """
    if not allowed.any():
        raise SystemExit("no concentration in this slice satisfies the design rules, so it has no maximum to mark")
    iy, ix, on_boundary = slice_argmax(np.where(allowed, z, -np.inf))
    neighbours = allowed[max(iy - 1, 0): iy + 2, max(ix - 1, 0): ix + 2]
    shown = z[allowed]
    return {
        "excluded_share": float(1.0 - allowed.mean()),
        "feasible_argmax_x": float(gx[ix]),
        "feasible_argmax_y": float(gy[iy]),
        "feasible_argmax_value": float(z[iy, ix]),
        "feasible_on_boundary": on_boundary,
        "feasible_on_rule_limit": bool(not neighbours.all()),
        "share_above_scale": float((shown > vmax).mean()),
        "share_below_scale": float((shown < vmin).mean()),
    }


def slice_argmax(z: np.ndarray) -> tuple[int, int, bool]:
    """Grid indices (iy, ix) of the slice maximum and whether it lies on the grid boundary.

    Exact ties go to the first maximum in C order, as in ``np.argmax``: the lowest row
    ``iy``, then the lowest column ``ix``. So a slice that is flat along an axis puts its
    argmax at that axis's ``min`` end, and a line whose two ends tie for the maximum is
    labelled ``min``; the tie itself is not reported.
    """
    iy, ix = np.unravel_index(int(np.argmax(z)), z.shape)
    ny, nx = z.shape
    on_boundary = iy in (0, ny - 1) or ix in (0, nx - 1)
    return int(iy), int(ix), bool(on_boundary)


def edge_label(index: int, n: int) -> str:
    """Which end of an ``n``-point grid axis ``index`` sits on: ``min``, ``max`` or ``interior``.

    ``index`` comes from :func:`slice_argmax`, which resolves exact ties to the lowest
    index, so a flat line or one whose two ends tie for the maximum is labelled ``min``.
    """
    if index == 0:
        return "min"
    if index == n - 1:
        return "max"
    return "interior"


def end_gap(line: np.ndarray, index: int) -> float:
    """How far ``line``'s maximum rises above its value at the end nearer ``index``.

    ``line`` is the grid line through the slice argmax and ``index`` the argmax's position
    on it, so the result is 0 when the argmax is itself an end. When ``index`` is exactly
    midway, the end with the higher value is used, which gives the smaller gap. An
    ``interior`` label with a gap below the held-out error is within that error of an end.
    """
    top = line.max()
    to_low, to_high = index, len(line) - 1 - index
    if to_low < to_high:
        return float(top - line[0])
    if to_high < to_low:
        return float(top - line[-1])
    return float(top - max(line[0], line[-1]))


def slice_maximum_detail(
    gx: np.ndarray,
    gy: np.ndarray,
    z: np.ndarray,
    reference_value: float,
    nested_rmse: float,
) -> dict[str, Any]:
    """The ``_panels.tsv`` columns that qualify a slice maximum, in their column order.

    The plotted range and grid size; which end of each axis the argmax sits on (the
    per-axis form of ``argmax_on_boundary``); the surface's prediction at the reference
    condition; how much the prediction changes along each grid line through the argmax
    (max minus min of that row or column); the metric's nested held-out RMSE; and how far
    the maximum rises above the nearer end of each of those lines (:func:`end_gap`).

    ``z`` is the unclipped surface on the drawn grid, so the spans and gaps can exceed the
    colour change the clipped panel fill shows. All of it describes the GRID argmax, which
    a finer grid refines but cannot confirm. The RMSE is an average held-out error at the
    design points, not a pointwise band: a span or gap below it means that axis is flat
    within the held-out error, and a larger one is not by itself a resolved change.
    """
    iy, ix, _ = slice_argmax(z)
    along_x, along_y = z[iy, :], z[:, ix]
    return {
        "x_lo": float(gx[0]),
        "x_hi": float(gx[-1]),
        "y_lo": float(gy[0]),
        "y_hi": float(gy[-1]),
        "grid_n": len(gx),
        "x_edge": edge_label(ix, len(gx)),
        "y_edge": edge_label(iy, len(gy)),
        "reference_value": float(reference_value),
        "x_span_at_argmax": float(along_x.max() - along_x.min()),
        "y_span_at_argmax": float(along_y.max() - along_y.min()),
        "nested_loocv_rmse": float(nested_rmse),
        "x_end_gap": end_gap(along_x, ix),
        "y_end_gap": end_gap(along_y, iy),
    }


def reference_prediction(surface: Surface, reference: np.ndarray) -> float:
    """The surface's prediction at the full six-factor ``reference`` vector (display units)."""
    point = np.asarray(reference, dtype=float)[None, :]
    return float(surface.model(unit_scale(point, surface.lo, surface.hi))[0])


def fine_grid_size(grid_n: int, factor: int) -> int:
    """Points per axis for ``--check-grid-factor``: ``factor * (grid_n - 1) + 1``.

    That spacing puts every drawn grid point on the finer grid too (up to floating-point
    rounding of the coordinates), so the finer maximum can move but not drop.
    """
    if factor < 2:
        raise SystemExit("--check-grid-factor must be at least 2")
    return factor * (grid_n - 1) + 1


def finer_grid_maximum(
    surface: Surface,
    x_factor: int,
    y_factor: int,
    reference: np.ndarray,
    grid_n: int,
    rules: str = "none",
) -> dict[str, Any]:
    """Where a panel's slice maximum lies on a ``grid_n``-point grid over the same range.

    Same surface, same plotted range and same reference as the drawn panel; only the grid
    is finer. Returns the ``fine_*`` columns appended to ``_panels.tsv``, end gaps included
    (:func:`end_gap`, on the finer grid). They describe this grid's argmax in turn: a finer
    grid refines the drawn one's location but cannot confirm it. With design ``rules``, the
    ``fine_feasible_*`` columns give the highest allowed prediction on the finer grid too.
    """
    gx, gy, z = panel_slice(surface, x_factor, y_factor, reference, grid_n)
    iy, ix, _ = slice_argmax(z)
    feasible: dict[str, Any] = {}
    if rules != "none":
        held = feasible_maximum(gx, gy, z, panel_allowed(gx, gy, x_factor, y_factor, reference, rules), -np.inf, np.inf)
        feasible = {f"fine_{key}": held[key] for key in (
            "feasible_argmax_x", "feasible_argmax_y", "feasible_argmax_value", "feasible_on_rule_limit",
        )}
    return {
        "fine_argmax_x": float(gx[ix]),
        "fine_argmax_y": float(gy[iy]),
        "fine_x_edge": edge_label(ix, grid_n),
        "fine_y_edge": edge_label(iy, grid_n),
        "fine_argmax_value": float(z[iy, ix]),
        "fine_grid_n": grid_n,
        "fine_x_end_gap": end_gap(z[iy, :], ix),
        "fine_y_end_gap": end_gap(z[:, ix], iy),
    } | feasible


def triangle_metric(row: int, col: int) -> Metric | None:
    """Which metric a panel shows: AUC above the diagonal, slope below, nothing on it."""
    if row < col:
        return UPPER
    if row > col:
        return LOWER
    return None


# ── titles ─────────────────────────────────────────────────────────────────────


def figure_title(wavelength: int, reference: str, surfaces: dict[str, Surface], design_rules: str = "none") -> str:
    """The in-render title. Names the lower-triangle quantity as the slope it is, and the
    skill figure as the NESTED held-out one; the tuning score is named as a tuning score.
    With design rules, it says what the grey fill, the stars and the hatching mean."""
    upper, lower = surfaces[UPPER.key], surfaces[LOWER.key]
    skill = "; ".join(
        f"{side}: n = {len(s.observed)}, smoothing {s.smoothing:g}, "
        f"nested leave-one-out RMSE {s.metric.rmse_format.format(s.nested_rmse)} {s.metric.unit} "
        f"(held-out R² {s.r2_nested:.2f}; smoothing-selection R² {s.r2_selection:.2f} is a tuning score, not skill)"
        for side, s in (("upper", upper), ("lower", lower))
    )
    return (
        f"Pairwise response-surface grid @ {wavelength} nm — "
        f"upper triangle: {upper.metric.label}; lower triangle: {lower.metric.label}\n"
        f"Other four factors held at {reference}; dots = all conditions projected onto the pair "
        f"(their off-axis factors vary), coloured by measured metric\n"
        + (
            f"★ = slice argmax (hollow = on the panel edge, no interior optimum); ■ = {reference}\n"
            if design_rules == "none" else
            f"Grey = concentrations the {design_rules} design rules exclude with the other four factors at {reference}; "
            f"★ = highest prediction they allow (hollow = on the panel edge or next to an excluded point); ■ = {reference}; "
            f"hatched = prediction beyond the colour scale\n"
        ) +
        f"Thin-plate-spline RBF on all six factors — {skill}\n"
        f"Surfaces carry no pointwise uncertainty band; per-condition held-out residuals are in _conditions.tsv"
    )


# ── run provenance ─────────────────────────────────────────────────────────────


def file_sha256(path: Path) -> str:
    """SHA-256 of a file's bytes."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _recorded_path(path: Path) -> str:
    """``path`` relative to the repository when it lies inside it, otherwise absolute."""
    resolved = path.resolve()
    return resolved.relative_to(REPO).as_posix() if resolved.is_relative_to(REPO) else str(resolved)


GENERATOR_COMMIT_OPERATION = "response_surface_grid.generator_commit"


def _git(repo: Path, *args: str) -> str:
    """Run ``git -C repo`` with the search for a repository confined to ``repo`` itself.

    ``GIT_CEILING_DIRECTORIES`` stops git from walking up into ``repo``'s parent, so a
    directory that is not itself the top of a checkout fails the lookup instead of
    borrowing the HEAD of an enclosing repository.
    """
    env = {**os.environ, "GIT_CEILING_DIRECTORIES": str(repo.parent)}
    command = ["git", "-C", str(repo), *args]
    return subprocess.run(command, capture_output=True, text=True, check=True, env=env).stdout.strip()


def generator_commit(repo: Path = REPO, script: Path = SCRIPT) -> tuple[str | None, bool | None]:
    """The commit holding the running generator, for ``_render.json``.

    Returns ``(git_commit, generator_matches_commit)``:

    * ``(HEAD, True)`` when HEAD's blob for the script (``git rev-parse HEAD:<path>``) is
      the running file (``git hash-object``), so the commit holds exactly this code;
    * ``(None, False)`` when the running file differs from HEAD's copy, as after an
      uncommitted edit. That is a recorded state, not a failure: no commit holds the code;
    * ``(None, None)`` when git cannot answer: git is missing, ``repo`` is not the top of a
      checkout (an enclosing repository is never consulted), HEAD has no commit, or HEAD
      does not hold the script. That is reported as a degraded operation (raised under
      ``MGA_STRICT_FAILURES=1``) with git's own message, so an unversioned run is not
      mistaken for a versioned one.

    Only the script's own bytes are compared, not the modules it imports. The SHA-256
    recorded beside the commit identifies the script in every case.
    """
    repo = repo.resolve()
    relative = script.resolve().relative_to(repo).as_posix()
    try:
        head, committed = _git(repo, "rev-parse", "HEAD", f"HEAD:{relative}").splitlines()
        running = _git(repo, "hash-object", "--", relative)
    except (OSError, subprocess.CalledProcessError) as error:
        context: dict[str, str] = {"repo": str(repo), "script": relative}
        if isinstance(error, subprocess.CalledProcessError):
            # git's reason (not a repository, dubious ownership, no commits) is only on stderr.
            context["stderr"] = (error.stderr or "").strip()
        reason = context.get("stderr", "").partition("\n")[0] or str(error)
        print(f"note: no git commit recorded for {relative}: {reason}", file=sys.stderr)
        report_degraded_operation(GENERATOR_COMMIT_OPERATION, error, **context)
        return None, None
    if committed != running:
        print(f"note: {relative} differs from its copy in HEAD ({head}); no git commit recorded", file=sys.stderr)
        return None, False
    return head, True


def run_provenance(fits: Path, conditions_path: Path) -> dict[str, Any]:
    """Identity of a run's inputs and generator, recorded in ``_render.json``."""
    commit, matches = generator_commit(REPO, SCRIPT)
    return {
        "inputs": {
            "fits": {"path": _recorded_path(fits), "sha256": file_sha256(fits)},
            "conditions": {"path": _recorded_path(conditions_path), "sha256": file_sha256(conditions_path)},
        },
        "generator": {
            "path": _recorded_path(SCRIPT),
            "sha256": file_sha256(SCRIPT),
            "git_commit": commit,
            "generator_matches_commit": matches,
        },
    }


# ── rendering ──────────────────────────────────────────────────────────────────


def render(
    conditions: pd.DataFrame,
    surfaces: dict[str, Surface],
    reference: str,
    wavelength: int,
    grid_n: int,
    output_dir: Path,
    dpi: int,
    stem_suffix: str = "",
    no_title: bool = False,
    check_grid_factor: int | None = None,
    run_metadata: dict[str, Any] | None = None,
    design_rules: str = "none",
) -> tuple[Path, pd.DataFrame]:
    """Draw the grid at its printed width and return its PNG and the per-panel table.

    ``check_grid_factor`` adds the ``fine_*`` columns (see :func:`finer_grid_maximum`);
    ``run_metadata`` is merged into ``_render.json`` after its rendering keys. Neither
    changes the figure. ``design_rules`` (see :func:`design_rule_mask`) fills the
    concentrations the rules exclude in grey, puts each star on the highest prediction
    they allow and appends the ``feasible_*`` columns; the original columns keep the
    unrestricted grid maximum. Predictions beyond the colour scale (the metric's observed
    range) are hatched wherever the rules allow them.
    """
    import textwrap

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.artist import Artist
    from matplotlib.colors import Normalize
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    from matplotlib.ticker import MaxNLocator, NullFormatter

    if grid_n < 2:
        raise SystemExit("--grid-n must be at least 2")
    if dpi < 1:
        raise SystemExit("--dpi must be positive")
    design_rule_mask(np.zeros((1, len(FACTORS))), design_rules)  # refuse unknown rules before drawing
    fine_n = None if check_grid_factor is None else fine_grid_size(grid_n, check_grid_factor)
    mask_n = 4 * (grid_n - 1) + 1  # the grey fill's own grid, so its edge is not a staircase
    cols = list(FACTOR_COLUMNS)
    ref_row = conditions.loc[conditions["condition"] == reference]
    if ref_row.empty:
        raise SystemExit(f"reference condition {reference!r} is not in the condition table")
    ref_vec = ref_row[cols].to_numpy(dtype=float)[0]
    if not design_rule_mask(ref_vec[None, :], design_rules)[0]:
        raise SystemExit(f"{reference} itself breaks the {design_rules} design rules, so its slices cannot be masked by them")
    for m in (UPPER, LOWER):
        if reference not in set(surfaces[m.key].observed["condition"]):
            print(f"note: {reference} has no {m.key} value, so the {m.key} surface was fitted without it", file=sys.stderr)
    # Each surface's own prediction at the reference: the value a panel maximum is a gain over.
    reference_values = {m.key: reference_prediction(surfaces[m.key], ref_vec) for m in (UPPER, LOWER)}

    # Colour scale per metric = the observed range; predictions beyond it are hatched.
    limits: dict[str, tuple[float, float]] = {
        m.key: (float(surfaces[m.key].observed[m.key].min()), float(surfaces[m.key].observed[m.key].max()))
        for m in (UPPER, LOWER)
    }

    n = len(FACTORS)
    # Inches, at the printed width: tick-label margin, key strip, panel, gap, colour-bar strip.
    left, bottom, key_h, panel, gap, bar_w = 0.40, 0.28, 0.58, 0.80, 0.08, 0.80
    grid_w = n * panel + (n - 1) * gap
    width, height = PRINT_WIDTH_IN, bottom + grid_w + key_h
    if left + grid_w + bar_w > width + 1e-9:
        raise SystemExit("the panel grid does not fit the printed width")
    fig = plt.figure(figsize=(width, height))
    panel_rows: list[dict] = []
    mappables: dict[str, Any] = {}
    above = below = False
    stars = {"filled": False, "hollow": False}

    def rect(r: int, c: int) -> tuple[float, float, float, float]:
        x0 = left + c * (panel + gap)
        y0 = bottom + (n - 1 - r) * (panel + gap)
        return (x0 / width, y0 / height, panel / width, panel / height)

    for r in range(n):
        for c in range(n):
            ax = fig.add_axes(rect(r, c))
            metric = triangle_metric(r, c)
            if metric is None:
                ax.set_axis_off()
                name, unit = FACTORS[r].label.rsplit(" ", 1)
                ax.text(0.5, 0.5, "\n".join([*textwrap.wrap(name, 10), unit]), ha="center", va="center",
                        fontsize=FACTOR_PT, fontweight="bold", linespacing=1.15)
                continue
            surface = surfaces[metric.key]
            gx, gy, z = panel_slice(surface, c, r, ref_vec, grid_n)
            allowed = panel_allowed(gx, gy, c, r, ref_vec, design_rules)
            vmin, vmax = limits[metric.key]
            norm = Normalize(vmin=vmin, vmax=vmax)
            levels = np.linspace(vmin, vmax, 14)
            cf = ax.contourf(gx, gy, np.clip(z, vmin, vmax), levels=levels, cmap=metric.cmap, norm=norm,
                             extend="neither", zorder=1)
            mappables.setdefault(metric.key, cf)
            if (z[allowed] > vmax).any():
                above = True
                with plt.rc_context({"hatch.color": "black", "hatch.linewidth": 0.5}):
                    ax.contourf(gx, gy, z, levels=[vmax, np.inf], colors="none", hatches=[ABOVE_HATCH], zorder=1.5)
                # Outlined too: these areas can be small corners that a hatch alone would hide.
                ax.contour(gx, gy, z, levels=[vmax], colors="black", linewidths=0.6, zorder=1.6)
            if (z[allowed] < vmin).any():
                below = True
                with plt.rc_context({"hatch.color": "white", "hatch.linewidth": 0.5}):
                    ax.contourf(gx, gy, z, levels=[-np.inf, vmin], colors="none", hatches=[BELOW_HATCH], zorder=1.5)
                ax.contour(gx, gy, z, levels=[vmin], colors="white", linewidths=0.6, zorder=1.6)
            if not allowed.all():
                fx = np.linspace(gx[0], gx[-1], mask_n)
                fy = np.linspace(gy[0], gy[-1], mask_n)
                fine_allowed = panel_allowed(fx, fy, c, r, ref_vec, design_rules)
                ax.contourf(fx, fy, fine_allowed.astype(float), levels=[-0.5, 0.5], colors=[EXCLUDED_GREY], zorder=2)
            obs = surface.observed
            ax.scatter(
                obs[cols[c]], obs[cols[r]], c=obs[metric.key], cmap=metric.cmap, norm=norm,
                s=6, edgecolors="black", linewidths=0.5, zorder=3,
            )
            iy, ix, on_boundary = slice_argmax(z)
            row: dict[str, Any] = {
                "metric": metric.key, "x_factor": cols[c], "y_factor": cols[r],
                "argmax_x": float(gx[ix]), "argmax_y": float(gy[iy]), "argmax_value": float(z[iy, ix]),
                "argmax_on_boundary": on_boundary,
                "reference_x": float(ref_vec[c]), "reference_y": float(ref_vec[r]),
            }
            # Appended after the original columns, so their order and text never change.
            row.update(slice_maximum_detail(gx, gy, z, reference_values[metric.key], surface.nested_rmse))
            fine = {} if fine_n is None else finer_grid_maximum(surface, c, r, ref_vec, fine_n, design_rules)
            row.update({k: v for k, v in fine.items() if not k.startswith("fine_feasible_")})
            star_x, star_y, hollow = float(gx[ix]), float(gy[iy]), on_boundary
            if design_rules != "none":
                held = feasible_maximum(gx, gy, z, allowed, vmin, vmax)
                row.update({"design_rules": design_rules, **held})
                row.update({k: v for k, v in fine.items() if k.startswith("fine_feasible_")})
                star_x, star_y = held["feasible_argmax_x"], held["feasible_argmax_y"]
                hollow = held["feasible_on_boundary"] or held["feasible_on_rule_limit"]
            panel_rows.append(row)
            ax.plot(ref_vec[c], ref_vec[r], marker="s", markersize=3.6, color="black", zorder=4, clip_on=False)
            # Unclipped so an edge star is not half lost; hollow when it is only the edge of the box.
            ax.plot(
                star_x, star_y, marker="*", markersize=8, linestyle="none",
                markerfacecolor="none" if hollow else "gold", markeredgecolor="black",
                markeredgewidth=0.7, zorder=5, clip_on=False,
            )
            stars["hollow" if hollow else "filled"] = True
            ax.set_xlim(gx[0], gx[-1])
            ax.set_ylim(gy[0], gy[-1])
            ax.xaxis.set_major_locator(MaxNLocator(nbins=3, min_n_ticks=2))
            ax.yaxis.set_major_locator(MaxNLocator(nbins=3, min_n_ticks=2))
            ax.tick_params(labelsize=TICK_PT, length=2, width=0.5, pad=1.5)
            for spine in ax.spines.values():
                spine.set_linewidth(0.5)
            # Tick labels on the outer panel of each factor's column and row only.
            if not (r == n - 1 or (c == n - 1 and r == n - 2)):
                ax.xaxis.set_major_formatter(NullFormatter())
            if not (c == 0 or (r == 0 and c == 1)):
                ax.yaxis.set_major_formatter(NullFormatter())

    bar_x = (left + grid_w + 0.10) / width
    half = (grid_w - gap) / 2
    for side, metric, y0 in (("Upper", UPPER, bottom + half + gap), ("Lower", LOWER, bottom)):
        cax = fig.add_axes((bar_x, (y0 + 0.05) / height, 0.08 / width, (half - 0.10) / height))
        cb = fig.colorbar(mappables[metric.key], cax=cax, format=metric.tick_format)
        lo_tick, hi_tick = limits[metric.key]
        cb.set_ticks([t for t in MaxNLocator(nbins=5).tick_values(lo_tick, hi_tick) if lo_tick <= t <= hi_tick])
        cb.ax.tick_params(labelsize=COLORBAR_PT, length=2, width=0.5, pad=1.5)
        for outline in cb.ax.spines.values():  # the colour bar's outline is its one spine
            outline.set_linewidth(0.5)
        cb.set_label(f"{side} triangle:\n{surfaces[metric.key].metric.label}", fontsize=COLORBAR_PT, labelpad=3)

    handles: list[Artist] = [
        Line2D([], [], marker="o", linestyle="none", markersize=3, markerfacecolor="#9a9a9a",
               markeredgecolor="black", markeredgewidth=0.5, label="Condition mean"),
        Line2D([], [], marker="s", linestyle="none", markersize=3.6, color="black", label=reference),
    ]
    if stars["filled"]:
        handles.append(Line2D([], [], marker="*", linestyle="none", markersize=8, markerfacecolor="gold",
                              markeredgecolor="black", markeredgewidth=0.7, label="Highest prediction"))
    if stars["hollow"]:
        limit = "edge or rule limit" if design_rules != "none" else "panel edge"
        handles.append(Line2D([], [], marker="*", linestyle="none", markersize=8, markerfacecolor="none",
                              markeredgecolor="black", markeredgewidth=0.7, label=f"Highest, at the {limit}"))
    if design_rules != "none":
        handles.append(Patch(facecolor=EXCLUDED_GREY, edgecolor="none", label="Excluded by the design rules"))
    with plt.rc_context({"hatch.linewidth": 0.5}):
        if above:
            handles.append(Patch(facecolor="white", edgecolor="black", hatch=ABOVE_HATCH, linewidth=0.6,
                                 label="Above the colour scale (outlined)"))
        if below:
            handles.append(Patch(facecolor="#555555", edgecolor="black", hatch=BELOW_HATCH, linewidth=0.4,
                                 label="Below the colour scale"))
        fig.legend(handles=handles, loc="center left", bbox_to_anchor=(left / width, 1 - key_h / 2 / height),
                   ncol=3, frameon=False, fontsize=KEY_PT, handlelength=1.4, handletextpad=0.4,
                   columnspacing=1.2, borderaxespad=0, borderpad=0)

    diagnostics = figure_title(wavelength, reference, surfaces, design_rules)
    if not no_title:
        wrapped = "\n".join(textwrap.fill(line, 150) for line in diagnostics.splitlines())
        fig.suptitle(wrapped, fontsize=TITLE_PT, y=1.0, va="bottom")

    output_dir.mkdir(parents=True, exist_ok=True)
    stem = output_dir / f"response_surface_grid_{wavelength}nm{stem_suffix}"
    png = stem.with_suffix(".png")
    fig.savefig(png, dpi=dpi, bbox_inches="tight", pad_inches=0.04)
    fig.savefig(stem.with_suffix(".pdf"), bbox_inches="tight", pad_inches=0.04)
    stem.with_name(stem.name + "_render.json").write_text(json.dumps({
        "diagnostics": diagnostics, "title_visible": not no_title, "dpi": dpi,
        "reference": reference, "wavelength_nm": wavelength,
        "design_rules": design_rules, "print_width_in": PRINT_WIDTH_IN,
        **(run_metadata or {}),
    }, indent=2) + "\n")
    plt.close(fig)
    return png, pd.DataFrame(panel_rows)


# ── entry point ────────────────────────────────────────────────────────────────


STEM_SUFFIX: dict[str, str] = {"raw": "", "plate": "_plate_referenced"}


def build_one(
    fits: Path,
    conditions_path: Path,
    output_dir: Path,
    reference: str,
    wavelength: int,
    grid_n: int,
    kernel: str,
    smoothing: float | None,
    dpi: int,
    reference_mode: str = "raw",
    no_title: bool = False,
    check_grid_factor: int | None = None,
    run_metadata: dict[str, Any] | None = None,
    design_rules: str = "none",
) -> tuple[Path, list[dict[str, Any]]]:
    """Render one reference mode's grid; returns the PNG and its ``_skill.tsv`` rows.

    ``run_metadata`` (input hashes and generator identity for ``_render.json``) is computed
    here when the caller has not already computed it once for several modes.
    """
    if run_metadata is None:
        run_metadata = run_provenance(fits, conditions_path)
    conditions = load_conditions(conditions_path, fits, reference_mode)
    x_all = conditions[list(FACTOR_COLUMNS)].to_numpy(dtype=float)
    lo, hi = x_all.min(axis=0), x_all.max(axis=0)
    surfaces: dict[str, Surface] = {}
    tables = []
    for metric in (UPPER, LOWER):
        labelled = plate_referenced(metric) if reference_mode == "plate" else metric
        surface, table = fit_surface(conditions, labelled, kernel, smoothing, lo, hi)
        surfaces[metric.key] = surface
        tables.append(table)
        # Held-out prediction and residual per condition: the surfaces' only uncertainty figure.
        pred = pd.Series(surface.heldout_pred, index=surface.observed["condition"].to_numpy())
        conditions[f"{metric.key}_heldout_pred"] = conditions["condition"].map(pred)
        conditions[f"{metric.key}_heldout_resid"] = conditions[metric.key] - conditions[f"{metric.key}_heldout_pred"]
    suffix = STEM_SUFFIX[reference_mode]
    png, panels = render(
        conditions, surfaces, reference, wavelength, grid_n, output_dir, dpi, stem_suffix=suffix, no_title=no_title,
        check_grid_factor=check_grid_factor, run_metadata=run_metadata, design_rules=design_rules,
    )
    stem = output_dir / f"response_surface_grid_{wavelength}nm{suffix}"
    conditions.to_csv(f"{stem}_conditions.tsv", sep="\t", index=False)
    panels.to_csv(f"{stem}_panels.tsv", sep="\t", index=False)
    pd.concat(tables).to_csv(f"{stem}_smoothing.tsv", sep="\t", index=False)

    dropped = conditions[conditions[SLOPE.key].isna()]["condition"].tolist()
    print(f"[{reference_mode}] conditions: {len(conditions)} (control included: {CONTROL in set(conditions['condition'])})")
    print(f"[{reference_mode}] slope surface fitted on {len(surfaces[SLOPE.key].observed)} conditions; no acceptable fit: {dropped or 'none'}")
    # #772: compare dropping ctrl_media in both modes while retaining it in the reported
    # surfaces. Reuse the full design box so only the fitted/scored point set changes.
    without = conditions[conditions["condition"] != CONTROL].reset_index(drop=True)
    rows = []
    for metric in (UPPER, LOWER):
        s = surfaces[metric.key]
        rows.append(skill_row(s, reference_mode))
        if CONTROL in set(s.observed["condition"]):
            n_without = len(s.observed) - 1
            try:
                # Match fit_surface's minimum input size; the solver checks the kernel's
                # fold sizes and polynomial rank. Counts alone cannot establish feasibility.
                if n_without < 8:
                    raise ValueError(f"only {n_without} conditions remain; too few to fit a six-factor surface")
                s_without, _ = fit_surface(without, s.metric, kernel, smoothing, lo, hi)
                diagnostic = skill_row(s_without, reference_mode, control="excluded")
            except (ValueError, np.linalg.LinAlgError, ZeroDivisionError) as error:
                report_degraded_operation(
                    "response_surface_grid.control_exclusion", error,
                    metric=metric.key, reference_mode=reference_mode, kernel=kernel,
                    n_conditions=n_without,
                )
                print(
                    f"[{reference_mode}] {metric.key}: control-exclusion diagnostic unavailable; "
                    f"{error} (#772, #815)"
                )
            else:
                rows.append(diagnostic)
                print(
                    f"[{reference_mode}] {metric.key}: ctrl_media contributes "
                    f"{s.r2_nested - s_without.r2_nested:+.4f} held-out R2 "
                    f"(n {len(s.observed)} -> {len(s_without.observed)}) (#772)"
                )
        print(
            f"[{reference_mode}] {s.metric.label}: n={len(s.observed)} kernel={s.kernel} smoothing={s.smoothing:g} "
            f"nested LOO RMSE={s.nested_rmse:.4g} (held-out R2={s.r2_nested:.2f}) | "
            f"selection LOO RMSE={s.selection_rmse:.4g} (tuning R2={s.r2_selection:.2f}) | null RMSE={s.null_rmse:.4g}"
        )
    on_edge = int(panels["argmax_on_boundary"].sum())
    print(f"[{reference_mode}] slice argmax on the panel edge (no interior optimum): {on_edge} of {len(panels)} panels")
    if design_rules != "none":
        moved = panels[(panels["feasible_argmax_x"] != panels["argmax_x"]) | (panels["feasible_argmax_y"] != panels["argmax_y"])]
        print(
            f"[{reference_mode}] {design_rules} rules exclude part of {int(panels['excluded_share'].gt(0).sum())} of {len(panels)} panels; "
            f"the star moves in {len(moved)}: {', '.join(moved['metric'] + ' ' + moved['x_factor'] + ' x ' + moved['y_factor']) or 'none'}"
        )
    if check_grid_factor is not None:
        fine_on_edge = int((panels["fine_x_edge"].ne("interior") | panels["fine_y_edge"].ne("interior")).sum())
        moved = int((panels["fine_x_edge"].ne(panels["x_edge"]) | panels["fine_y_edge"].ne(panels["y_edge"])).sum())
        print(
            f"[{reference_mode}] finer-grid check ({check_grid_factor}x, {panels['fine_grid_n'].iloc[0]} points per axis): "
            f"argmax on the panel edge in {fine_on_edge} of {len(panels)} panels; "
            f"per-axis edge label of the grid argmax changed in {moved} (see the end-gap columns)"
        )
    print(f"[{reference_mode}] wrote {png} and siblings (.pdf, _conditions.tsv, _panels.tsv, _smoothing.tsv)")
    return png, rows


def build(
    fits: Path,
    conditions_path: Path,
    output_dir: Path,
    reference: str,
    wavelength: int,
    grid_n: int,
    kernel: str,
    smoothing: float | None,
    dpi: int,
    reference_mode: str = "both",
    no_title: bool = False,
    check_grid_factor: int | None = None,
    run_metadata: dict[str, Any] | None = None,
    design_rules: str = "none",
) -> Path:
    """Render the requested mode(s) and write the shared ``_skill.tsv``.

    ``check_grid_factor`` appends the finer-grid ``fine_*`` columns to every mode's
    ``_panels.tsv``; a bad factor is refused before any surface is fitted. The run
    provenance written to each ``_render.json`` (input hashes and generator identity, see
    :func:`run_provenance`) is computed once for all modes. A caller that passes
    ``run_metadata`` has it written as given instead, and git is not consulted. Returns the
    raw grid's PNG when it was rendered, otherwise the plate-referenced one.
    """
    if check_grid_factor is not None:
        fine_grid_size(grid_n, check_grid_factor)  # refuse a bad factor before any surface is fitted
    design_rule_mask(np.zeros((1, len(FACTORS))), design_rules)  # and unknown design rules
    modes = list(REFERENCE_MODES) if reference_mode == "both" else [reference_mode]
    if "plate" in modes and PLATE_COLUMN not in pd.read_csv(fits, sep="\t", nrows=0).columns:
        # Refuse before the raw grid is rendered, so a Plate-less table cannot leave half a run behind.
        raise SystemExit(f"{fits.name} lacks the {PLATE_COLUMN!r} column needed for --reference-mode plate; use --reference-mode raw")
    if run_metadata is None:
        run_metadata = run_provenance(fits, conditions_path)
    pngs: dict[str, Path] = {}
    rows: list[dict[str, Any]] = []
    for mode in modes:
        pngs[mode], mode_rows = build_one(
            fits, conditions_path, output_dir, reference, wavelength, grid_n, kernel, smoothing, dpi, mode, no_title,
            check_grid_factor=check_grid_factor, run_metadata=run_metadata, design_rules=design_rules,
        )
        rows.extend(mode_rows)
    skill = pd.DataFrame(rows)
    skill_path = output_dir / f"response_surface_grid_{wavelength}nm_skill.tsv"
    skill.to_csv(skill_path, sep="\t", index=False, float_format="%.10g")
    if len(modes) == 2:
        for metric in (UPPER, LOWER):
            by_mode = skill[(skill["metric"] == metric.key) & (skill["control"] != "excluded")].set_index("reference_mode")
            print(
                f"compare {metric.key}: held-out R2 raw {by_mode.loc['raw', 'r2_nested']:.2f} vs "
                f"plate-referenced {by_mode.loc['plate', 'r2_nested']:.2f}; "
                f"tuning-score optimism raw {by_mode.loc['raw', 'r2_optimism']:+.3f}, "
                f"plate-referenced {by_mode.loc['plate', 'r2_optimism']:+.3f}"
            )
    print(f"wrote {skill_path}")
    return pngs.get("raw", pngs.get("plate", skill_path))


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__.splitlines()[0], formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--fits", type=Path, default=DEFAULT_FITS, help="per-well fit table from fit_kinetic_curves.py")
    ap.add_argument("--conditions", type=Path, default=DEFAULT_CONDITIONS, help="delivered round-2 condition table")
    ap.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    ap.add_argument("--reference", default="MPOB_008", help="condition whose levels the off-panel factors are held at")
    ap.add_argument("--wavelength", type=int, default=590, help="reporting wavelength named in the title and file names")
    ap.add_argument("--grid-n", type=int, default=60, help="surface grid resolution per axis (at least 2)")
    ap.add_argument("--kernel", default="thin_plate_spline", help="scipy RBFInterpolator kernel")
    ap.add_argument("--smoothing", type=float, default=None, help="pin the RBF smoothing instead of choosing it by leave-one-out CV")
    ap.add_argument(
        "--reference-mode", choices=(*REFERENCE_MODES, "both"), default="both",
        help="raw metrics, metrics referenced to each plate's ctrl_media mean, or both side by side (#720)",
    )
    ap.add_argument("--dpi", type=int, default=300)
    ap.add_argument("--no-title", action="store_true", help="omit the visible title; retain full diagnostics in _render.json")
    ap.add_argument(
        "--check-grid-factor", type=int, default=None, metavar="K",
        help="also locate each panel's argmax on a K-times finer grid over the same range "
        "(K >= 2; K*(grid_n-1)+1 points per axis) and append fine_* columns to _panels.tsv; "
        "off by default; time and memory grow with K squared; the figure is unchanged",
    )
    ap.add_argument(
        "--design-rules", choices=DESIGN_RULES, default="none",
        help="grey out the concentrations these design rules exclude in each slice, place each star on the "
        "highest prediction they allow, and append the feasible_* columns to _panels.tsv (mp_medium: the "
        "Round-2 osmolarity and carbon-to-nitrogen rules of create_mp_medium_filter)",
    )
    args = ap.parse_args(argv)
    for path in (args.fits, args.conditions):
        if not path.exists():
            print(f"missing input: {path}", file=sys.stderr)
            return 2
    if args.output_dir.resolve() == ARCHIVED_OUTPUT_DIR.resolve():
        print(
            f"refusing to write into the archived first-version grid {ARCHIVED_OUTPUT_DIR} (#720); "
            "choose another --output-dir",
            file=sys.stderr,
        )
        return 2
    build(
        args.fits, args.conditions, args.output_dir, args.reference, args.wavelength,
        args.grid_n, args.kernel, args.smoothing, args.dpi, args.reference_mode, args.no_title,
        check_grid_factor=args.check_grid_factor, design_rules=args.design_rules,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
