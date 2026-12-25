"""The two quantities this campaign calls mu_max, and the guard that keeps them apart (#691).

Two per-condition quantities in this project are both named ``mu_max``. They are not the
same measurement, they are roughly 30-40x apart in magnitude, and joined on
``Condition_ID`` they look like one column that disagrees with itself:

* the COLLABORATOR's ``mu_max_*_per_h`` really is a specific growth rate in 1/h --
  a sliding 4-h log-linear regression on ln(delta abs) after Savitzky-Golay smoothing,
  documented in the delivered ``data/experimental/round2_validation/48well/README.md``;
* this repository's per-well ``mu_max`` is the Zwietering-parameterised maximum ABSOLUTE
  SLOPE of the fitted curve, in OD/h (``scripts/fit_kinetic_curves.py``).

A slope divided by the biomass at which it was measured is not the slope, so neither
converts to the other without that biomass, and their DIFFERENCE has no unit at all.

This already cost something. "The top-five mu_max winners span PQQ ..." resolves to
0.118-4.972 uM (42x, conditions 041/058/008/020/063) on the collaborator's column and
0.118-4.167 uM (35x, conditions 041/024/058/009/008) on this repository's -- two published
numbers, both correct, neither naming its estimator. See ``docs/PQQ_STORY.md`` §4.1.

``scripts/hash_input_data.py`` records the same collision for the delivered 48-well data,
and #683/#684 gate the PROSE. This module is the artifact-side half: it names the columns,
emits a data dictionary to ship beside generated tables, and refuses a frame that silently
carries both.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable

import pandas as pd

# The collaborator's columns are suffixed with the unit they really carry. Matching on the
# suffix rather than on a fixed list means a new wavelength's column is classified the same
# way instead of falling through as unknown.
COLLABORATOR_PATTERN = re.compile(r"^mu_max_\w*?_?mean_per_h$|^mu_max_\d+_mean_per_h$")

# The in-house family is also a pattern, not a pair of literals. The per-condition
# aggregate in fit_kinetic_curves.py renames the column to ``mu_max_inhouse`` /
# ``max_slope_inhouse_od_per_h`` before joining the collaborator's rollup -- so a literal
# match missed the JOINED frame, which is the one frame the guard exists for. Caught by
# running the generator rather than by reading the guard.
INHOUSE_PATTERN = re.compile(r"^mu_max(?:_inhouse(?:_std)?)?$|^max_slope(?:_inhouse)?_od_per_h$")


@dataclass(frozen=True)
class Estimator:
    """One of the two quantities named mu_max."""

    key: str
    quantity: str
    unit: str
    method: str
    produced_by: str

    def describe(self) -> str:
        return f"{self.quantity} ({self.unit}), {self.method} — {self.produced_by}"


COLLABORATOR_SPECIFIC_RATE = Estimator(
    key="mu_max_*_mean_per_h",
    quantity="specific growth rate",
    unit="1/h",
    method="sliding 4-h log-linear regression on ln(delta abs) after Savitzky-Golay smoothing",
    produced_by="delivered by the collaborator; data/experimental/round2_validation/48well/README.md",
)

INHOUSE_MAX_SLOPE = Estimator(
    key="mu_max",
    quantity="maximum absolute slope of the fitted curve",
    unit="OD/h",
    method="3-parameter Zwietering-parameterised logistic or Gompertz fit",
    produced_by="scripts/fit_kinetic_curves.py",
)

ESTIMATORS = (INHOUSE_MAX_SLOPE, COLLABORATOR_SPECIFIC_RATE)

#: The correctly-named sibling this repository now emits beside its own ``mu_max``. The
#: original name is retained because saved outputs reference it -- the same treatment
#: ``AUC_above_baseline`` and ``inverse_max_slope_h_per_OD`` already get.
INHOUSE_SIBLING_COLUMN = "max_slope_od_per_h"


def collaborator_columns(columns: Iterable[str]) -> tuple[str, ...]:
    """Column names holding the collaborator's specific growth rate."""
    return tuple(c for c in columns if COLLABORATOR_PATTERN.match(c))


def inhouse_columns(columns: Iterable[str]) -> tuple[str, ...]:
    """Column names holding this repository's fitted maximum slope, aggregates included."""
    return tuple(c for c in columns if INHOUSE_PATTERN.match(c))


def describe_columns(columns: Iterable[str]) -> dict[str, Estimator]:
    """Map each recognised mu_max-ish column to the quantity it actually holds."""
    columns = list(columns)
    found: dict[str, Estimator] = {c: INHOUSE_MAX_SLOPE for c in inhouse_columns(columns)}
    found.update({c: COLLABORATOR_SPECIFIC_RATE for c in collaborator_columns(columns)})
    return found


def assert_single_estimator(frame: pd.DataFrame, *, context: str = "frame") -> None:
    """Refuse a frame that carries BOTH quantities under mu_max-ish names.

    A join that brings both together is exactly where the two get ranked, differenced or
    correlated as if they were one measurement. Carrying both is legitimate -- the
    comparison table in fit_kinetic_curves.py does it deliberately -- but only when it is
    deliberate, so this raises and names both rather than warning into a log nobody reads.
    """
    ours = inhouse_columns(frame.columns)
    theirs = collaborator_columns(frame.columns)
    if ours and theirs:
        raise ValueError(
            f"{context} carries two DIFFERENT quantities both named mu_max: "
            f"{list(ours)} is {INHOUSE_MAX_SLOPE.describe()}; "
            f"{list(theirs)} is {COLLABORATOR_SPECIFIC_RATE.describe()}. "
            "They are ~30-40x apart and their difference has no unit. Rank, difference or "
            "correlate them only after choosing one and saying which "
            "(microgrowagents.analysis.mu_max_estimators, #691)."
        )


def data_dictionary_markdown() -> str:
    """The two-row table to ship beside any generated table carrying either column."""
    rows = "\n".join(
        f"| `{e.key}` | {e.quantity} | {e.unit} | {e.method} | {e.produced_by} |"
        for e in ESTIMATORS
    )
    return f"""# Data dictionary — the two quantities named `mu_max` (#691)

| Column | Quantity | Unit | Method | Produced by |
|---|---|---|---|---|
{rows}

`{INHOUSE_SIBLING_COLUMN}` is a correctly-named duplicate of `{INHOUSE_MAX_SLOPE.key}`,
emitted so downstream code can select the quantity by name. `{INHOUSE_MAX_SLOPE.key}` is
retained because saved outputs reference it.

**Do not difference the two.** A slope in OD/h minus a specific rate in 1/h has no unit.
Their ratio is interpretable as a diagnostic of the ~30-40x separation, and a correlation
across conditions is interpretable as agreement in ORDERING, not in value.

Generated by `microgrowagents.analysis.mu_max_estimators.data_dictionary_markdown()`.
"""
