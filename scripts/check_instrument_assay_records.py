#!/usr/bin/env python3
"""Validate the instrument / assay-type / experiment-plan records (#254).

The #241/#249/#250 thread showed what happens when instrument-assay facts live
only in prose: the cross-plate 740 x 660 pairing reached figures before a
reviewer caught it. This gate makes that class mechanical. It loads the tracked
records (provenance/instruments/, provenance/assay_types/, provenance/plans/)
together with the wavelength registry
(src/microgrowagents/schema/measurement_modalities.yaml) and refuses:

- dangling or duplicate ids anywhere in the graph;
- an objective whose modality reads a wavelength its instrument has no channel
  for (600 nm on the Odin — the historical mis-attribution);
- an objective whose modality is recorded against a DIFFERENT instrument than
  the objective claims;
- an assay drawn on an instrument its record says it cannot run on, or at a
  wavelength it does not use, or measuring a different quantity than the
  modality carries;
- a jointly-analysed pair of objectives sitting on two different instruments
  (#241/B6's defect class — the reason "pairing: CROSS_INSTRUMENT" exists only
  to be rejected);
- a modality in the wavelength registry whose instrument is missing from the
  records or lacks the wavelength as a channel (the cross-check that surfaced
  the arsenazo-reads-attributed-to-the-Odin contradiction).

Exit 1 with every problem listed; 0 when clean.

Usage::

    just check-instrument-assay
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]

INSTRUMENTS_DIR = "provenance/instruments"
ASSAYS_DIR = "provenance/assay_types"
PLANS_DIR = "provenance/plans"
MODALITIES = "src/microgrowagents/schema/measurement_modalities.yaml"


@dataclass
class Registry:
    """Everything the checks read, loaded once."""

    instruments: dict = field(default_factory=dict)
    assays: dict = field(default_factory=dict)
    plans: dict = field(default_factory=dict)
    modalities: list = field(default_factory=list)
    load_problems: list = field(default_factory=list)


def _load_records(root: Path, rel_dir: str, id_key: str, out: dict, problems: list) -> None:
    for path in sorted((root / rel_dir).glob("*.yaml")):
        record = yaml.safe_load(path.read_text())
        rid = record.get(id_key)
        if not rid:
            problems.append(f"{path}: no {id_key}")
            continue
        if rid in out:
            problems.append(f"{path}: duplicate id {rid}")
            continue
        out[rid] = record


def load_registry(root: Path = REPO) -> Registry:
    reg = Registry()
    _load_records(root, INSTRUMENTS_DIR, "instrument_id", reg.instruments, reg.load_problems)
    _load_records(root, ASSAYS_DIR, "assay_id", reg.assays, reg.load_problems)
    _load_records(root, PLANS_DIR, "plan_id", reg.plans, reg.load_problems)
    reg.modalities = yaml.safe_load((root / MODALITIES).read_text())["measurement_modalities"]
    return reg


def _channel_wavelengths(instrument: dict) -> set[int]:
    return {
        int(c["wavelength_nm"])
        for c in instrument.get("channels", [])
        if c.get("wavelength_nm") is not None
    }


#: Mirrors the schema's enums. The LinkML schema is documentation-grade until a
#: linkml-validate step exists (#401/M2 showed enum typos passing silently), so
#: the gate enforces the values that carry semantics.
_CULTURE_REGIMES = {"STATIC", "SHAKEN", "NOT_APPLICABLE", "UNKNOWN"}
_IDENTITY_STATUSES = {"ATTESTED", "UNRESOLVED"}
_PAIRINGS = {"SAME_SOURCE_CULTURE_SPLIT", "SAME_WELL_SINGLE_PREPARATION",
             "CROSS_INSTRUMENT"}


def validate(reg: Registry) -> list[str]:
    """Return every problem found; empty list means the records are coherent."""
    problems = list(reg.load_problems)
    modalities = {m["modality_id"]: m for m in reg.modalities}

    for inst_id, inst in reg.instruments.items():
        if inst.get("identity_status") not in _IDENTITY_STATUSES:
            problems.append(
                f"{inst_id}: identity_status {inst.get('identity_status')!r} is not "
                f"one of {sorted(_IDENTITY_STATUSES)}"
            )
        if inst.get("culture_regime") not in _CULTURE_REGIMES:
            problems.append(
                f"{inst_id}: culture_regime {inst.get('culture_regime')!r} is not "
                f"one of {sorted(_CULTURE_REGIMES)}"
            )
        channels = inst.get("channels") or []
        if not channels:
            problems.append(f"{inst_id}: has no channels")
        for ch in channels:
            if ch.get("wavelength_nm") is None or ch.get("quantity") is None:
                problems.append(
                    f"{inst_id}: channel missing wavelength_nm or quantity: {ch}"
                )

    for assay_id, assay in reg.assays.items():
        for inst_ref in assay.get("runs_on", []):
            if inst_ref not in reg.instruments:
                problems.append(f"{assay_id}: runs_on references unknown instrument {inst_ref}")

    for plan_id, plan in reg.plans.items():
        # Built with explicit duplicate detection: a dict comprehension would
        # silently collapse duplicate ids last-wins, letting a defective early
        # objective hide behind a clean later duplicate (#401/M2).
        obj_list = plan.get("objectives") or []
        if not obj_list:
            problems.append(f"{plan_id}: plan has no objectives")
        objectives: dict = {}
        for o in obj_list:
            oid = o.get("objective_id")
            if not oid:
                problems.append(f"{plan_id}: objective without objective_id: {o.get('goal')!r}")
                continue
            if oid in objectives:
                problems.append(f"{plan_id}: duplicate objective_id {oid}")
                continue
            objectives[oid] = o
        for obj_id, obj in objectives.items():
            inst_ref, assay_ref = obj.get("instrument"), obj.get("assay")
            mod_ref = obj.get("modality")

            inst = reg.instruments.get(inst_ref)
            if inst is None:
                problems.append(f"{plan_id}/{obj_id}: unknown instrument {inst_ref}")
            assay = reg.assays.get(assay_ref)
            if assay is None:
                problems.append(f"{plan_id}/{obj_id}: unknown assay {assay_ref}")
            modality = modalities.get(mod_ref)
            if modality is None:
                problems.append(f"{plan_id}/{obj_id}: unknown modality {mod_ref}")

            if inst is not None and modality is not None:
                nm = int(modality["wavelength_nm"])
                if nm not in _channel_wavelengths(inst):
                    problems.append(
                        f"{plan_id}/{obj_id}: modality {mod_ref} reads {nm} nm "
                        f"but instrument {inst_ref} has no {nm} nm channel "
                        f"(channels: {sorted(_channel_wavelengths(inst))})"
                    )
                if modality.get("instrument") != inst_ref:
                    problems.append(
                        f"{plan_id}/{obj_id}: claims instrument {inst_ref} but "
                        f"modality {mod_ref} is recorded against "
                        f"{modality.get('instrument')}"
                    )
            if assay is not None:
                if inst_ref not in assay.get("runs_on", []):
                    problems.append(
                        f"{plan_id}/{obj_id}: assay {assay_ref} does not run on "
                        f"{inst_ref} (runs_on: {assay.get('runs_on')})"
                    )
                if modality is not None:
                    nm = int(modality["wavelength_nm"])
                    if nm not in [int(w) for w in assay.get("wavelengths_nm", [])]:
                        problems.append(
                            f"{plan_id}/{obj_id}: assay {assay_ref} does not use "
                            f"{nm} nm (wavelengths: {assay.get('wavelengths_nm')})"
                        )
                    if modality.get("quantity") != assay.get("quantity_measured"):
                        problems.append(
                            f"{plan_id}/{obj_id}: assay {assay_ref} measures "
                            f"{assay.get('quantity_measured')} but modality "
                            f"{mod_ref} carries {modality.get('quantity')}"
                        )

            partner_ref = obj.get("paired_with")
            if obj.get("pairing") is not None and obj.get("pairing") not in _PAIRINGS:
                problems.append(
                    f"{plan_id}/{obj_id}: pairing {obj.get('pairing')!r} is not one "
                    f"of {sorted(_PAIRINGS)}"
                )
            if obj.get("pairing") == "CROSS_INSTRUMENT":
                problems.append(
                    f"{plan_id}/{obj_id}: CROSS_INSTRUMENT pairing is declared "
                    "only to be refused (#241/B6)"
                )
            if partner_ref is not None:
                partner = objectives.get(partner_ref)
                if partner is None:
                    problems.append(
                        f"{plan_id}/{obj_id}: paired_with unknown objective {partner_ref}"
                    )
                elif partner.get("instrument") != inst_ref:
                    problems.append(
                        f"{plan_id}/{obj_id}: paired with {partner_ref} on a "
                        f"DIFFERENT instrument ({inst_ref} vs "
                        f"{partner.get('instrument')}) — the cross-plate pairing "
                        "defect class (#241/B6)"
                    )

    # Cross-check the wavelength registry against the instrument records.
    for modality in reg.modalities:
        mid, inst_ref = modality["modality_id"], modality.get("instrument")
        inst = reg.instruments.get(inst_ref)
        if inst is None:
            problems.append(f"{mid}: instrument {inst_ref} has no record under {INSTRUMENTS_DIR}/")
            continue
        nm = int(modality["wavelength_nm"])
        if nm not in _channel_wavelengths(inst):
            problems.append(
                f"{mid}: reads {nm} nm but instrument {inst_ref} has no "
                f"{nm} nm channel (channels: {sorted(_channel_wavelengths(inst))})"
            )
            continue
        # Quantity too, not just wavelength (#401/L2): a quantity flip on a
        # modality no objective references would otherwise pass unexamined.
        channel = next(
            c for c in inst["channels"] if int(c.get("wavelength_nm", -1)) == nm
        )
        if modality.get("quantity") != channel.get("quantity"):
            problems.append(
                f"{mid}: carries quantity {modality.get('quantity')!r} but "
                f"instrument {inst_ref}'s {nm} nm channel reads "
                f"{channel.get('quantity')!r}"
            )
        # Evidence class too (#2244): the registry and the instrument record state the
        # same fact about the same channel, so one cannot call it instrument-recorded
        # while the other calls it attested.
        declared = (modality.get("wavelength_evidence") or {}).get("evidence_class")
        if declared != channel.get("evidence_class"):
            problems.append(
                f"{mid}: the registry gives its {nm} nm the evidence class {declared!r} "
                f"but instrument {inst_ref}'s {nm} nm channel carries "
                f"{channel.get('evidence_class')!r}"
            )

    return problems


def main() -> int:
    reg = load_registry(REPO)
    problems = validate(reg)
    n_obj = sum(len(p.get("objectives", [])) for p in reg.plans.values())
    print(
        f"Checked {len(reg.instruments)} instruments, {len(reg.assays)} assay "
        f"types, {len(reg.plans)} plans ({n_obj} objectives), "
        f"{len(reg.modalities)} modalities."
    )
    if problems:
        print(f"\n  ✗ {len(problems)} problem(s):\n")
        for p in problems:
            print(f"    - {p}")
        return 1
    print("  ✓ instrument/assay/plan records are coherent.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
