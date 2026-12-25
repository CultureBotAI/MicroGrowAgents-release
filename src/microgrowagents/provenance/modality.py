"""Resolve a data column to the measurement modality that produced it.

`OD600_t1/t2/t3` was a placeholder standing for four different physical quantities. The
repair is not to rename the columns — when this design was chosen on 2026-07-29, two of
the wavelengths then declared (mod:r1_od600 and mod:r1_nd, both round 1's) were inferred
rather than observed, so a confident name would have stated an inference as fact — but to
keep the wavelength in one revisable declaration and resolve against it. The operator's
answers of 2026-12-11 attested round 1's arsenazo wavelength (mod:r1_nd), and the reply of
2026-12-14 its growth wavelength (mod:r1_od600); the registry holds the current evidence
of each. (#2134, #2158, #2234.)

Two things this module exists to make impossible:

1. **Reading a wavelength without its evidence class.** `wavelength_nm` and
   `wavelength_evidence` are returned together, so a caller cannot quote 600 nm for
   round 1 without the evidence class that qualifies it.
2. **Joining across incompatible wavelengths.** `compare_round1_vs_round2.py` joined
   round-1 600 nm to round-2 740 nm because both columns were spelled `OD600_t2`.
   `assert_join_comparable` compares the DECLARED wavelengths, so renaming a column
   cannot defeat it and neither can a future mislabel.

The declarations live in `schema/measurement_modalities.yaml`, tracked in git. See that
file's header for why they are not under `data/provenance/`.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional

import yaml

REGISTRY_PATH = Path(__file__).resolve().parents[1] / "schema" / "measurement_modalities.yaml"

#: Evidence classes ordered weakest to strongest. An inferred wavelength and an
#: instrument-recorded one must never be interchangeable, so this ordering is what
#: callers use to decide how loudly to caveat a number.
EVIDENCE_STRENGTH = {
    "INFERRED_NOT_OBSERVED": 0,
    "ATTESTED_BY_PARTICIPANT": 1,
    "RECORDED_BY_INSTRUMENT": 2,
}


class WavelengthMismatchError(ValueError):
    """Raised when two columns with different declared wavelengths would be joined."""


@dataclass(frozen=True)
class WavelengthEvidence:
    """How a wavelength is known — never collapsed into the wavelength itself."""

    evidence_class: str
    basis: str
    attributed_by: Optional[str] = None
    revisable: bool = True
    revision_note: Optional[str] = None

    @property
    def is_observed(self) -> bool:
        return self.evidence_class == "RECORDED_BY_INSTRUMENT"

    def __str__(self) -> str:
        who = f" ({self.attributed_by})" if self.attributed_by else ""
        return f"{self.evidence_class}{who}"


@dataclass(frozen=True)
class Modality:
    """One assay + instrument + readout configuration."""

    modality_id: str
    measurement_type: str
    # Optional in the manifest schema, so a manifest's records may omit it (#2177); every
    # modality in the tracked registry declares one, which a registry test enforces.
    quantity: Optional[str]
    contexts: tuple[str, ...]
    column_patterns: tuple[str, ...]
    wavelength_nm: Optional[float] = None
    wavelength_evidence: Optional[WavelengthEvidence] = None
    unit: Optional[str] = None
    calibrated: bool = False
    assay: Optional[str] = None
    instrument: Optional[str] = None
    n_timepoints: Optional[int] = None
    timepoint_labels: tuple[str, ...] = ()
    comparability_note: Optional[str] = None

    def describe_wavelength(self) -> str:
        """The phrase a figure caption or Methods sentence should use.

        Captions read this rather than hardcoding a number, so correcting the
        declaration propagates instead of needing to be chased through the manuscript.
        """
        if self.wavelength_nm is None:
            return "wavelength not recorded"
        base = f"{self.wavelength_nm:g} nm"
        ev = self.wavelength_evidence
        if ev is None or ev.is_observed:
            return base
        if ev.evidence_class == "ATTESTED_BY_PARTICIPANT":
            # The phrase names the evidence class and no witness: it said "the
            # experimentalists" until #2161, which reads as more than one person, and
            # each attested declaration rests on one operator's statement or on
            # workbooks. Who attested is in the record (`attributed_by`).
            #
            # Two recorded outputs carry this phrase, written by
            # scripts/build_metric_sensitivity_table.py: metric_definitions.tsv
            # (column `wavelength_phrase`) and METRIC_SENSITIVITY_REPORT.md under
            # outputs/round2_metric_sensitivity/. Both are compared bytewise by the
            # replay `act:r2_metric_sensitivity`, and the table is a member of the
            # deposit candidates under provenance/deposit/. `outputs/` is not tracked,
            # so no diff shows them. When the phrase changes, regenerate those two
            # files where the data is held, rebuild the manifests and run that
            # replay; the candidate that lists the table then needs a successor
            # (#2054). The built manifests carry the phrase too, in round 1's
            # measurement description and the campaign index; SEMANTIC_GOLDEN pins
            # those.
            return f"{base} (attested; not instrument-recorded)"
        # Not "no instrument record exists": an instrument record under
        # provenance/instruments/ may list an inferred channel (plate_reader_r1.yaml listed
        # round 1's 600 nm one until the record was updated on 2026-12-15 for the
        # attestation of 2026-12-14, #2234). The limit is that no instrument export
        # records the setting (#2143, #2148).
        return f"{base} (inferred; not instrument-recorded)"


@dataclass
class ModalityRegistry:
    """The declarations, plus resolution and the join guard."""

    _by_id: dict[str, Modality] = field(default_factory=dict)

    def modalities(self) -> list[Modality]:
        return list(self._by_id.values())

    def get(self, modality_id: str) -> Modality:
        if modality_id not in self._by_id:
            raise KeyError(f"no modality {modality_id!r} declared in {REGISTRY_PATH.name}")
        return self._by_id[modality_id]

    def contexts(self) -> set[str]:
        return {c for m in self._by_id.values() for c in m.contexts}

    def resolve(self, column: str, context: str) -> Modality:
        """Find the modality that produced `column` within `context`.

        A context is required and never defaulted. There is no correct answer for
        `OD600_net_t2` in the abstract — that ambiguity IS the placeholder problem, and
        silently guessing a round would recreate it inside the fix.
        """
        known = self.contexts()
        if context not in known:
            raise KeyError(
                f"unknown context {context!r}; declared contexts are {sorted(known)}"
            )
        for mod in self._by_id.values():
            if context not in mod.contexts:
                continue
            for pattern in mod.column_patterns:
                if re.fullmatch(pattern, column):
                    return mod
        raise KeyError(
            f"column {column!r} is not declared for context {context!r} in "
            f"{REGISTRY_PATH.name}. Add it to that modality's column_patterns rather "
            f"than assuming a wavelength here."
        )

    def assert_join_comparable(
        self, left: tuple[str, str], right: tuple[str, str]
    ) -> None:
        """Refuse a join between columns whose declared wavelengths differ.

        Each argument is (column, context). Raises WavelengthMismatchError naming both
        wavelengths and both evidence classes, so a reader can see which side is the
        weaker claim without opening the registry.
        """
        a = self.resolve(*left)
        b = self.resolve(*right)
        if a.wavelength_nm == b.wavelength_nm:
            return
        raise WavelengthMismatchError(
            f"{left[0]!r} ({left[1]}) and {right[0]!r} ({right[1]}) have DIFFERENT "
            f"declared wavelengths: "
            f"{a.modality_id} at {a.wavelength_nm:g} nm [{a.wavelength_evidence}] "
            f"vs {b.modality_id} at {b.wavelength_nm:g} nm [{b.wavelength_evidence}]. "
            f"These measure different physical quantities; a shared column name does not "
            f"make them comparable. If the comparison is genuinely intended, do it on "
            f"ranks and say so explicitly."
        )

    def single_caveats(self, column: str, context: str) -> list[str]:
        """Caveats for reading `column` on its own — no second axis to compare against.

        The same two properties `join_caveats` warns about (an inferred wavelength, an
        uncalibrated Nd reading) apply just as much to a standalone report as to a
        cross-round join; a reader of one round's own numbers has no second column to
        notice the mismatch from, so this must not be join-only.
        """
        notes: list[str] = []
        mod = self.resolve(column, context)
        ev = mod.wavelength_evidence
        if ev is not None and not ev.is_observed:
            notes.append(
                f"{column} ({context}) -> {mod.modality_id}: wavelength "
                f"{mod.wavelength_nm:g} nm is {ev.evidence_class}, not "
                f"instrument-recorded. {ev.basis.strip()}"
            )
        if not mod.calibrated and mod.quantity == "nd_remaining":
            notes.append(
                f"{column} ({context}) is not a calibrated concentration; "
                f"absolute differences are not meaningful."
            )
        elif not mod.calibrated and mod.quantity is None:
            # A record may omit quantity (#2177); then the check above cannot be made,
            # and saying nothing would read as a clean bill (#2189).
            notes.append(
                f"{column} ({context}) -> {mod.modality_id} declares no quantity, so "
                f"whether it is an uncalibrated concentration cannot be checked."
            )
        return notes

    def join_caveats(self, left: tuple[str, str], right: tuple[str, str]) -> list[str]:
        """Caveats for a join that IS permitted.

        Permitted is not the same as certain: a 600-to-600 comparison is defensible, but
        if either 600 is inferred the result inherits that uncertainty and the caller
        should say so rather than presenting it as a clean match.
        """
        return self.single_caveats(*left) + self.single_caveats(*right)


def _evidence(raw: Optional[dict[str, Any]]) -> Optional[WavelengthEvidence]:
    if not raw:
        return None
    return WavelengthEvidence(
        evidence_class=raw["evidence_class"],
        basis=raw.get("basis", ""),
        attributed_by=raw.get("attributed_by"),
        revisable=bool(raw.get("revisable", True)),
        revision_note=raw.get("revision_note"),
    )


def load_registry(path: Path | None = None) -> ModalityRegistry:
    """Read the declarations. Uncached when a path is given, so tests can vary input."""
    if path is None:
        return _cached_registry()
    return _build(path)


@lru_cache(maxsize=1)
def _cached_registry() -> ModalityRegistry:
    return _build(REGISTRY_PATH)


def _build(path: Path) -> ModalityRegistry:
    return registry_from_records(yaml.safe_load(path.read_text())["measurement_modalities"])


def registry_from_records(records: Iterable[Mapping[str, Any]]) -> ModalityRegistry:
    """A registry over declaration records, such as a built manifest's modality records.

    The manifest builders render wavelength phrases from the same records they emit, so
    one build cannot record one wavelength and describe another (#2159).
    """
    registry = ModalityRegistry()
    for entry in records:
        mod = Modality(
            modality_id=entry["modality_id"],
            measurement_type=entry["measurement_type"],
            quantity=entry.get("quantity"),
            contexts=tuple(entry.get("contexts", ())),
            column_patterns=tuple(entry.get("column_patterns", ())),
            wavelength_nm=entry.get("wavelength_nm"),
            wavelength_evidence=_evidence(entry.get("wavelength_evidence")),
            unit=entry.get("unit"),
            calibrated=bool(entry.get("calibrated", False)),
            assay=entry.get("assay"),
            instrument=entry.get("instrument"),
            n_timepoints=entry.get("n_timepoints"),
            timepoint_labels=tuple(entry.get("timepoint_labels", ())),
            comparability_note=entry.get("comparability_note"),
        )
        registry._by_id[mod.modality_id] = mod
    return registry


def manifest_records(path: Path | None = None) -> list[dict[str, Any]]:
    """The declarations in the shape `build_provenance_manifest.py` emits.

    The builder reads these rather than defining modalities itself, so the manifest and
    the code that writes captions cannot disagree about a wavelength.
    """
    raw = yaml.safe_load((path or REGISTRY_PATH).read_text())
    return list(raw["measurement_modalities"])
