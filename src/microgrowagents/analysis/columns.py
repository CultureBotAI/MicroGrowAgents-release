"""Find a measurement column without hardcoding what it is called.

`gap:od600_is_a_placeholder_name` / issue #84. The analysis pipeline writes every
measurement under a generic `OD600_*` name and `scripts/postprocess_measurement_data.py`
renames it afterwards to the real quantity — `Nd_uM_*`, `Abs590_*`. So a
`replicate_statistics_absolute.tsv` may carry either name depending on whether that step
ran, and five consumers grew their own copy of the same fallback logic to cope.

One of those paths was simply wrong. The round-2 Biolog growth adapter defaulted to
`measurement_type="OD600"`, so it never wrote the `.measurement_type` marker, so
postprocess never renamed it — and its columns say `OD600` while holding **740 nm**. Not
an unevidenced wavelength: a contradicted one, which is worse.

Fixing that means renaming a column on the path that produces Figure 8 and Table 1. This
module exists so the rename cannot break anything: consumers ask for the QUANTITY they
want and get whichever name the file happens to use, so old and new outputs both work and
the flip is a pure rename rather than a coordinated edit across five scripts.

The revised design in #84 does NOT forbid wavelengths in column names — it forbids
wavelengths *we cannot evidence*. 740 nm is `RECORDED_BY_INSTRUMENT` (the Biolog export
states it in a machine-written field), so `Abs740` asserts only what the instrument said.
Round-1's 600 nm was `INFERRED_NOT_OBSERVED` until the operator attested it on 2026-12-14
(#2234), which is why those columns kept the obviously-generic `OD600` instead of being
renamed to a confident `Abs600`; they keep it now, and it agrees with the answer.
"""

from __future__ import annotations

from pathlib import Path
from typing import Iterable, Optional

import pandas as pd

#: Legacy placeholder every analysis output used before postprocess renamed it.
LEGACY_PREFIX = "OD600"

#: Quantity -> the prefixes that may carry it, best-named first. `OD600` is last
#: everywhere because it is the ambiguous one: it is correct for round-1 growth and for
#: the arsenazo same-well read, and wrong for the Biolog.
QUANTITY_PREFIXES: dict[str, tuple[str, ...]] = {
    "biomass_740": ("Abs740", LEGACY_PREFIX),
    "biomass_600": ("OD600_net", LEGACY_PREFIX),
    # 590 nm is a second biomass OD wavelength (standard plates, no dye — #263). `redox_590`
    # is kept so old find_column() CALLERS still resolve. It does NOT rescue old sidecars:
    # those carry the modality id `mod:r2_redox_590`, which has no alias in the registry, so
    # a pre-rename sidecar must be regenerated via the adapter (`write_modality_sidecar`).
    "od_590": ("Abs590", LEGACY_PREFIX),
    "redox_590": ("Abs590", LEGACY_PREFIX),
    "nd_remaining": ("Nd_uM", LEGACY_PREFIX),
}


class MeasurementColumnError(KeyError):
    """Raised when no candidate column is present, listing what was tried."""


def declared_measurement_type(directory: Path) -> Optional[str]:
    """Read the `.measurement_type` marker an analysis directory may carry.

    Its ABSENCE is meaningful and ambiguous: it means either "this really is OD600" or
    "nobody declared it". That ambiguity is the defect this module works around, so the
    marker is a hint for ordering candidates and never the sole authority.
    """
    marker = directory / ".measurement_type"
    if not marker.exists():
        return None
    value = marker.read_text().strip()
    return value or None


def candidate_prefixes(quantity: str, directory: Path | None = None) -> list[str]:
    """Prefixes to try for `quantity`, most specific first.

    A directory's declared type is tried before the table's defaults, because the file
    itself is better evidence than a static mapping about what its own columns are named.
    """
    ordered: list[str] = []
    if directory is not None:
        declared = declared_measurement_type(directory)
        if declared:
            ordered.append(declared)
    for prefix in QUANTITY_PREFIXES.get(quantity, ()):
        if prefix not in ordered:
            ordered.append(prefix)
    if not ordered:
        raise MeasurementColumnError(
            f"unknown quantity {quantity!r}; declared quantities are "
            f"{sorted(QUANTITY_PREFIXES)}"
        )
    return ordered


def find_column(
    df: pd.DataFrame,
    quantity: str,
    suffix: str,
    directory: Path | None = None,
    extra_prefixes: Iterable[str] = (),
) -> str:
    """Return the name of the column holding `quantity` with the given suffix.

    `suffix` is everything after the prefix, e.g. ``t2_absolute_mean``. Raises rather
    than returning None: a silent miss here becomes a KeyError deep inside an analysis,
    or worse, a fallback to the wrong column.
    """
    tried: list[str] = []
    for prefix in list(extra_prefixes) + candidate_prefixes(quantity, directory):
        name = f"{prefix}_{suffix}"
        tried.append(name)
        if name in df.columns:
            return name
    raise MeasurementColumnError(
        f"no column for quantity {quantity!r} with suffix {suffix!r}. Tried: "
        f"{tried}. Present: {sorted(c for c in df.columns if suffix in c)}"
    )


def endpoint_columns(
    df: pd.DataFrame,
    quantity: str,
    timepoint: str = "t2",
    mode: str = "absolute",
    directory: Path | None = None,
) -> tuple[str, str]:
    """(mean, std) column names for an endpoint. The shape every consumer wanted."""
    return (
        find_column(df, quantity, f"{timepoint}_{mode}_mean", directory),
        find_column(df, quantity, f"{timepoint}_{mode}_std", directory),
    )
