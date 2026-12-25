"""Validate separate privacy decisions against immutable frozen originals."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from microgrowagents.utils.checksums import load_input_availability


FROZEN_AVAILABILITY = Path("provenance/frozen_distribution/availability.json")


def load_frozen_availability(root: Path) -> dict[str, dict[str, Any]]:
    """Load optional frozen privacy policy without changing the curated contract.

    Absence grants no exceptions. Every approved exception must name an unchanged
    baseline pin and a separately pinned derivative and derivation record.
    """
    policy = root / FROZEN_AVAILABILITY
    if policy.is_symlink():
        raise ValueError("Frozen availability policy must not be a symlink")
    if not policy.exists():
        return {}
    entries = load_input_availability(policy)
    baseline = json.loads((root / "frozen_baseline.json").read_text())
    if not isinstance(baseline, dict) or not isinstance(baseline.get("entities"), dict):
        raise ValueError("Frozen availability needs the authoritative frozen baseline")
    originals: dict[str, str] = {}
    for entity in baseline["entities"].values():
        if not isinstance(entity, dict) or not isinstance(entity.get("path"), str):
            raise ValueError("Invalid frozen baseline entity")
        name, pin = entity["path"], entity.get("sha256")
        if not isinstance(pin, str) or (name in originals and originals[name] != pin):
            raise ValueError("Conflicting frozen original pins")
        originals[name] = pin
    public_pins: dict[str, str] = {}
    for name, entry in entries.items():
        if originals.get(name) != entry["sha256"]:
            raise ValueError(f"Frozen availability disagrees with the original pin: {name}")
        view = entry.get("derivative")
        if entry["status"] != "withheld" or not isinstance(view, dict):
            raise ValueError("Frozen privacy policy requires a separately pinned derivative")
        for field, hash_field in (("path", "sha256"), ("record_path", "record_sha256")):
            path, pin = view[field], view[hash_field]
            if (not path.startswith("data/redacted/frozen/") or path in originals
                    or (path in public_pins and public_pins[path] != pin)):
                raise ValueError("Frozen derivative paths or pins conflict with protected records")
            public_pins[path] = pin
    return entries


def combined_frozen_availability(root: Path, curated_policy: Path) -> dict[str, dict[str, Any]]:
    """Combine distinct policy owners; duplicate paths require an explicit repair."""
    curated = load_input_availability(curated_policy)
    frozen = load_frozen_availability(root)
    if curated.keys() & frozen.keys():
        raise ValueError("Duplicate availability policy ownership")
    return {**curated, **frozen}
