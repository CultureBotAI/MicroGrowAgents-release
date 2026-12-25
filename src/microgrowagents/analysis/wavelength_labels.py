"""Stop a column name from asserting a wavelength the data contradicts (#203).

WHY THIS EXISTS. `gap:od600_is_a_placeholder_name` was recorded as RESOLVED FOR ROUND 2
on the strength of a "pure rename" check. That check compared the four renamed files
against themselves — and a rename is self-consistent by construction, so it could not
fail. It confirmed the edit and never the claim. Measured on 2026-08-04, the claim was
false: `outputs/round2_3way_pareto/joined_t{2,3}_means.tsv` (`OD600_endpoint`) and
`outputs/round2_mc_pareto/mc_pareto_membership.tsv` (`OD600_mean`) hold values EXACTLY
equal to the Biolog **740 nm** means (70/70, atol 1e-9) and nowhere near the arsenazo
600 nm channel (0/70, r=0.3948). The producer had been fixed; its consumers had not, so
the contradiction moved one hop downstream into the artifacts STATUS.md cites.

TWO LAYERS, because neither works alone.

1. `assert_labels_match_wavelength` is a PRODUCER guard. It runs where a frame is
   written, against a declared wavelength, so it needs no committed artifacts and is
   therefore the half that can genuinely run in CI. This matters: `outputs/` is
   gitignored, so a test that walks the output tree finds nothing in CI and reports
   green — the vacuous-gate failure recorded as #109. A guard that only ran there would
   look like protection and provide none.

2. `classify_by_value_identity` / `scan_frame_for_contradictions` are the DIAGNOSTIC.
   They ask the only question a name cannot be trusted to answer — which reference do
   these numbers actually equal — and so catch artifacts written by code that never
   consulted a declaration. They need real data, so they run locally.

WHAT IS DELIBERATELY ALLOWED. `OD600` over 600 nm is CORRECT: the arsenazo plate's own
cell-density channel really is 600 nm, and `outputs/round2_mc_pareto_samewell/` matches
it exactly. A guard that rejected every `OD600` name would forbid the correct case, and a
guard that fires on correct data gets switched off. Round-1 growth also keeps the generic
name. It was kept on purpose while its 600 nm was `INFERRED_NOT_OBSERVED`, when `Abs600`
would have asserted more than the evidence supported; the operator attested the 600 nm on
2026-12-14 (#2234), and the name the columns already carry agrees with it.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Mapping, Optional

import numpy as np
import pandas as pd

#: Column-name prefixes that ASSERT a wavelength, mapped to the wavelength they claim.
#: `OD600` is here because the name states 600 even though the pipeline also used it as a
#: generic placeholder — that double duty is the whole defect.
ASSERTED_WAVELENGTH: dict[str, float] = {
    "OD600": 600.0,
    "Abs590": 590.0,
    "Abs660": 660.0,
    "Abs740": 740.0,
}

#: Below this many overlapping rows, an exact match is not evidence. A handful of values
#: can coincide between related series; 70 identical floats cannot.
MIN_IDENTITY_ROWS = 30


class WavelengthLabelError(ValueError):
    """Raised when a column name asserts a wavelength the declaration contradicts."""


def _asserted(column: str) -> Optional[tuple[str, float]]:
    """The wavelength a column NAME claims, if any."""
    for prefix, nm in ASSERTED_WAVELENGTH.items():
        if column == prefix or column.startswith(f"{prefix}_"):
            return prefix, nm
    return None


def columns_asserting_wavelength(columns: Iterable[str]) -> list[str]:
    """Those column names that CLAIM a wavelength, in order.

    Exposed so callers that cannot run the value test — a prediction grid has no
    condition key to join on — can still report WHICH columns they were unable to
    check, instead of dropping them and printing a clean summary.

    >>> columns_asserting_wavelength(["Condition_ID", "OD600_t1", "Abs740_t2", "pH"])
    ['OD600_t1', 'Abs740_t2']
    """
    return [str(c) for c in columns if _asserted(str(c)) is not None]


def assert_labels_match_wavelength(
    columns: Iterable[str], wavelength_nm: Optional[float], *, context: str
) -> None:
    """Refuse column names that assert a wavelength other than the declared one.

    `wavelength_nm=None` means nobody declared it. That passes, deliberately: refusing
    would block every undeclared path in the repo and the guard would be removed rather
    than satisfied. It is recorded here so the permissiveness is a stated choice and not
    an oversight — an absent declaration is exactly the state the original defect lived
    in, and closing it belongs to the modality registry, not to this function.

    >>> assert_labels_match_wavelength(["Abs740_t1"], 740.0, context="biolog")
    >>> assert_labels_match_wavelength(["OD600_t1"], 600.0, context="arsenazo")
    >>> assert_labels_match_wavelength(["OD600_t1"], 740.0, context="biolog")
    Traceback (most recent call last):
    ...
    microgrowagents.analysis.wavelength_labels.WavelengthLabelError: ...
    """
    if wavelength_nm is None:
        return

    bad = []
    for col in columns:
        hit = _asserted(str(col))
        if hit is None:
            continue
        prefix, claimed = hit
        if not np.isclose(claimed, wavelength_nm):
            bad.append((str(col), prefix, claimed))

    if not bad:
        return

    listed = ", ".join(f"{c} (claims {int(nm)} nm)" for c, _p, nm in bad)
    raise WavelengthLabelError(
        f"{context}: refusing to write {len(bad)} column(s) whose NAME asserts a "
        f"wavelength the declaration contradicts — declared {wavelength_nm:g} nm, but "
        f"{listed}. This is the round-2 defect (#203): a name claiming 600 nm over "
        f"740 nm data. Either rename the column to match the declared wavelength, or "
        f"correct the declaration if the data really is at the claimed one."
    )


def classify_by_value_identity(
    series: pd.Series,
    references: Mapping[str, pd.Series],
    *,
    min_rows: int = MIN_IDENTITY_ROWS,
    atol: float = 1e-9,
) -> Optional[str]:
    """Which reference does this column's data EXACTLY equal, if any.

    Identity rather than correlation, and that is the point. The contradicted columns
    correlate 0.39 with the channel their name claims and 1.0000 with the one they
    actually hold; but a rescaling would also correlate 1.0 while being a different
    quantity. Exact equality over enough rows distinguishes "this IS that series" from
    "this resembles it".

    >>> a = pd.Series([0.1 * i for i in range(40)])
    >>> classify_by_value_identity(a.copy(), {"740nm": a}, min_rows=30)
    '740nm'
    >>> classify_by_value_identity(a * 1.001, {"740nm": a}, min_rows=30) is None
    True
    """
    s = pd.to_numeric(series, errors="coerce").dropna()
    for name, ref in references.items():
        r = pd.to_numeric(ref, errors="coerce").dropna()
        joined = s.to_frame("x").join(r.rename("y"), how="inner").dropna()
        if len(joined) < min_rows:
            continue
        if np.isclose(joined["x"].to_numpy(), joined["y"].to_numpy(), atol=atol).all():
            return name
    return None


@dataclass(frozen=True)
class Contradiction:
    """A column whose name claims one wavelength while its values are another's."""

    column: str
    claimed_nm: float
    matched: str

    def render(self) -> str:
        return (
            f"{self.column}: name claims {int(self.claimed_nm)} nm, "
            f"values are EXACTLY {self.matched}"
        )


def scan_frame_for_contradictions(
    frame: pd.DataFrame,
    references: Mapping[str, pd.Series],
    *,
    min_rows: int = MIN_IDENTITY_ROWS,
) -> list[Contradiction]:
    """Every column whose asserted wavelength is contradicted by its own values.

    A column is reported ONLY when its values exactly match a reference whose wavelength
    differs from the one the name claims. Matching the claimed wavelength is silence, and
    matching nothing is silence too — a derived column (a correlation coefficient, a
    membership flag) equals no source series and must not be accused on the strength of
    the directory it sits in.
    """
    out: list[Contradiction] = []
    for col in frame.columns:
        hit = _asserted(str(col))
        if hit is None:
            continue
        _prefix, claimed = hit
        matched = classify_by_value_identity(frame[col], references, min_rows=min_rows)
        if matched is None:
            continue
        ref_nm = _reference_wavelength(matched)
        if ref_nm is not None and not np.isclose(ref_nm, claimed):
            out.append(Contradiction(str(col), claimed, matched))
    return out


def _reference_wavelength(label: str) -> Optional[float]:
    """The wavelength a reference label stands for, e.g. '740nm t2' -> 740.0.

    LEADING digits only. Sweeping up every digit in the string turned the label
    ``'740nm t2'`` into 7402 nm, which matches no asserted wavelength, so every
    contradiction was silently discarded and the scanner reported a clean tree over
    columns already proven wrong.

    >>> _reference_wavelength("740nm")
    740.0
    >>> _reference_wavelength("600nm t3")
    600.0
    >>> _reference_wavelength("nd_uM") is None
    True
    """
    leading = ""
    for ch in label.strip():
        if not ch.isdigit():
            break
        leading += ch
    return float(leading) if leading else None


def declared_wavelength_for(path: Path, stop: Path) -> Optional[float]:
    """The wavelength an ancestor directory DECLARES for ``path``, if any.

    Walks from the file's directory up to (and including) ``stop`` and reads the
    nearest ``measurement_modality.yaml`` sidecar's ``wavelength_nm``. This is
    what lets the checker evaluate files that carry a wavelength-asserting
    column but no ``Condition_ID`` to value-join on (#209 option 2): a GP
    prediction grid equals no source series, but its column NAMES still may
    not contradict the directory's declaration.

    Returns None when nothing declares — the same deliberate permissiveness as
    ``assert_labels_match_wavelength(wavelength_nm=None)``, and for the same
    recorded reason. A malformed sidecar also yields None rather than raising:
    this helper feeds a REPORTING path, and the sidecar's own validity is the
    modality registry's business, not this lookup's.
    """
    import yaml
    from microgrowagents.utils.frozen_distribution import read_modality_sidecar

    directory = path.parent
    while True:
        sidecar_text = read_modality_sidecar(directory)
        if sidecar_text is not None:
            try:
                declared = yaml.safe_load(sidecar_text)
                nm = declared.get("wavelength_nm") if isinstance(declared, dict) else None
                return float(nm) if nm is not None else None
            except (yaml.YAMLError, TypeError, ValueError):
                return None
        if directory == stop or directory.parent == directory:
            return None
        directory = directory.parent
