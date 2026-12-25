#!/usr/bin/env python3
"""Show that the manifest changes of #2245 are exactly the intended fields.

Purpose: evidence for re-pinning round 1 in SEMANTIC_GOLDEN
(tests/test_provenance_builder_modules.py), whose manifest is the one that carries the gap. gap:replay_binding_blind_to_imported_modules
said an edit to the modality registry leaves every replay current. Since #2199 five
replays bind the registry, so the description is corrected and names the two replayed
activities whose scripts load the registry without binding it (#2245). The affected
activities are left as they were (#2249), and this script checks that they are.
Nothing else in a manifest is meant to change: the Biolog instrument record
(#2244) and the gate change (#2243, #2248) are not manifest content.

It reuses scripts/adhoc/check_repin_instrument_records_20261212.py (#2075), as
check_repin_operator_reply_20261215.py did: that script's --compare reads its module
constants, so this one sets the base pins and the expected changes on the loaded module
and calls its compare. Every base digest is recomputed from the dump and must equal the
base pin, each expected field must change, every other field must serialize identically,
and the head digests must equal the current SEMANTIC_GOLDEN. Paths only are printed.
What is compared is the semantic form SEMANTIC_GOLDEN pins, with the limits described in
scripts/adhoc/check_repin_wavelength_wording_20261213.py.

Input:  a --dump written at the base commit 8527c3d3 by the #2075 script:
          (in a checkout of 8527c3d3) python scripts/adhoc/check_repin_instrument_records_20261212.py \
              --dump <base.json>
        Round 3 has no pin, so its base digest below is the one that --dump printed. No
        field of the campaign index or of rounds 0, 2 and 3 is expected to change, and
        the comparison fails on any that does.
Output: printed paths and digests; exit 1 if any check fails.
        With --negative, the ordinary comparison must first pass; then the gap's
        description is left out of the expected changes for round 1, so its change must
        be reported as unexpected, and the run exits 0 only if that is the comparison's
        one and only failure.
Serves: #2245 (with #2243 and #2244 in the same change).
Date:   2026-12-15.
Usage:  uv run python scripts/adhoc/check_repin_review_followups_20261215.py <base.json> [--negative]
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
from pathlib import Path
import sys
from typing import Any

import yaml

HERE = Path(__file__).resolve().parent
BASE_COMMIT = "8527c3d3"  # documentation only: the dump's base is checked through BASE_PINS
BASE_PINS = {  # SEMANTIC_GOLDEN at 8527c3d3, plus round 3's --dump digest there
    "campaign_index.yaml": "8882f99f5f71c3cebacf64f158162fd3ea0b75d045c70307b3c538a7dd4355be",
    "round0_manifest.yaml": "552cecb7d484bc61e0b521aca0fd9d40bc5f1ef2b42a1d5e8bb5577c1ea8fdfc",
    "round1_manifest.yaml": "bccef4ad314c55093a2c9e1a2fdc8886fc927715648a8690180620adb7b9a209",
    "round2_manifest.yaml": "bb50e6f0dc0e71c8a770f459039720407445116aea7e4f5e5bf84b64b0beca34",
    "round3_manifest.yaml": "7a0a9cbb31ab8663dcd3b97259ed15b1d2b848a16ba366c8b39edf8692fb9592",
}
GAP = "gap:replay_binding_blind_to_imported_modules"
GAP_DESCRIPTION = (GAP, ("description",))
GAP_FIELDS = {GAP_DESCRIPTION}
CARRIERS: tuple[str, ...] = ()  # the manifests that carry the gap; filled in below
EXPECTED: dict[str, set[tuple[str, tuple[str, ...]]]] = {
    "campaign_index.yaml": set(),
    "round0_manifest.yaml": set(),
    "round1_manifest.yaml": set(GAP_FIELDS),
    "round2_manifest.yaml": set(),
    "round3_manifest.yaml": set(),
}
CARRIERS = tuple(sorted(name for name, fields in EXPECTED.items() if fields))
AFFECTED = ["act:r2_metric_sensitivity"]  # unchanged from the base
NEGATIVE_FAILURE = (
    "FAIL: round1_manifest.yaml: unexpected change at "
    "gaps/gap:replay_binding_blind_to_imported_modules/description"
)


def _load_checker() -> Any:
    path = HERE / "check_repin_instrument_records_20261212.py"
    spec = importlib.util.spec_from_file_location("check_repin_instrument_records_20261212", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _affected(content: Any) -> Any:
    gaps = content.get("gaps") if isinstance(content, dict) else None
    for gap in gaps or []:
        if isinstance(gap, dict) and gap.get("gap_id") == GAP:
            return gap.get("affected_activities")
    return None


def _affected_activities_unchanged(checker: Any, source: Path, built: dict[str, dict[str, Any]]) -> int:
    """The gap's affected activities are the one entry the base had (#2249)."""
    base_text = json.loads(source.read_text(encoding="utf-8"))
    status = 0
    print()
    for name in CARRIERS:
        base = _affected(yaml.safe_load(base_text[name]))
        head = _affected(yaml.safe_load(checker._semantic_text(built[name])))
        if base != AFFECTED or head != AFFECTED:
            print(f"FAIL: {name}: {GAP}/affected_activities is not the single base entry")
            status = 1
        else:
            print(f"  {name}: affected_activities is the single base entry, unchanged")
    return status


def main() -> int:
    args = sys.argv[1:]
    negative = "--negative" in args
    paths = [arg for arg in args if arg != "--negative"]
    if len(paths) != 1:
        print(__doc__)
        return 2
    checker = _load_checker()
    if set(BASE_PINS) != set(checker.EXPECTED) or checker.ROUND3 not in BASE_PINS:
        print(f"FAIL: manifest names differ from the #2075 checker's: {sorted(checker.EXPECTED)}")
        return 1
    source = Path(paths[0])
    built: dict[str, dict[str, Any]] = {}
    build = checker._build

    def build_once() -> dict[str, dict[str, Any]]:  # one build serves every comparison below
        if not built:
            built.update(build())
        return built

    checker._build = build_once
    checker.BASE_PINS = BASE_PINS
    checker.EXPECTED = {name: set(fields) for name, fields in EXPECTED.items()}
    status = checker.compare(source)
    status = max(status, _affected_activities_unchanged(checker, source, built))
    if not negative:
        return status
    if status != 0:
        print("\nnegative check: FAIL (the ordinary comparison must pass first)")
        return 1
    expected = {name: set(fields) for name, fields in EXPECTED.items()}
    expected["round1_manifest.yaml"].discard(GAP_DESCRIPTION)
    checker.EXPECTED = expected
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        status = checker.compare(source)
    output = buffer.getvalue()
    print(output, end="")
    # The omitted field must be the one and only failure; any other failure (an empty or
    # wrong dump, a manifest-name mismatch, a digest mismatch) fails the control.
    failures = [line for line in output.splitlines() if line.startswith("FAIL:")]
    ok = status == 1 and failures == [NEGATIVE_FAILURE]
    print(f"\nnegative check: {'PASS (only the omitted description failed)' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
