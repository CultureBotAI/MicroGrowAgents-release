#!/usr/bin/env python3
"""Show that #2198's manifest change is exactly the five round-2 adapters' new replay fields.

Purpose: evidence for re-pinning round 2 in SEMANTIC_GOLDEN
(tests/test_provenance_builder_modules.py). #2198 adds two optional ReplaySpec fields:
- all five round-2 adapters (act:r2_adapt_growth, _growth_t369, _nd, _redox and
  _growth_samewell) declare the modality registry in `replay.bound_source_files`;
- the Nd and same-well adapters also declare `replay.key_exclusions` for their modality
  sidecars, each pinned since 2026-12-14 to the tracked July hash (`recorded_sha256`,
  #2202, from the review of PR #2199); the field list below did not change.
Every expected field is listed in EXPECTED below. No other record, and no other manifest,
may change.

It reuses scripts/adhoc/check_repin_instrument_records_20261212.py (#2075), as the #2112
and #2132 wrappers did. That script's --compare reads its module constants, so this one
sets the base pins and the expected changes on the loaded module and calls its compare.
The rules are that script's:
- every base digest is recomputed from the dump and must equal the base pin;
- each expected field must change;
- every other field must serialize identically, order and types included;
- the head digests must equal the current SEMANTIC_GOLDEN.
Paths only are printed, never values. What is compared is the semantic form
SEMANTIC_GOLDEN pins; `_semantic_content` in that test module lists what it drops (among
others the live replay state, entity checksums and the generation time).

Input:  a --dump written at the base commit e544cde1 by the #2075 script:
          (in a checkout of e544cde1) python scripts/adhoc/check_repin_instrument_records_20261212.py \
              --dump <base.json>
        Its four pinned digests equal SEMANTIC_GOLDEN at e544cde1. Round 3 has no pin, so
        its base digest below is the one that --dump printed; round 3 must not change.
Output: printed paths and digests; exit 1 if any check fails.
        With --negative, the ordinary comparison must first pass; then act:r2_adapt_nd's
        key_exclusions is left out of EXPECTED, so its change must be reported as
        unexpected, and the run exits 0 only if that is the comparison's one and only
        failure.
Serves: #2198 and #2202. Date: 2026-12-13; updated 2026-12-14.
Usage:  uv run python scripts/adhoc/check_repin_replay_bindings_20261213.py <base.json> [--negative]
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
from pathlib import Path
import sys
from typing import Any

HERE = Path(__file__).resolve().parent
BASE_COMMIT = "e544cde1"  # documentation only: the dump's base is checked through BASE_PINS
BASE_PINS = {  # SEMANTIC_GOLDEN at e544cde1, plus round 3's --dump digest there
    "campaign_index.yaml": "8c1009d8781ef6df8098eb1b80b841321d592740a56892b17c5c04597aa42c6a",
    "round0_manifest.yaml": "552cecb7d484bc61e0b521aca0fd9d40bc5f1ef2b42a1d5e8bb5577c1ea8fdfc",
    "round1_manifest.yaml": "2d3015711132a7a5cef90a5541ec499e670498df97ed0a023d21afc50d1cebbc",
    "round2_manifest.yaml": "463e14989556ac12a2e71aeb5e5a99d980de7f78f7cec9d292abd65a219ed9b4",
    "round3_manifest.yaml": "989d91d6baf1ab6a44595260e824f78a8421dea0dcbb5fb333d1f6bc06652049",
}
BOUND: tuple[str, ...] = ("replay", "bound_source_files")
EXCLUDED: tuple[str, ...] = ("replay", "key_exclusions")
ADAPTERS = ("act:r2_adapt_growth", "act:r2_adapt_growth_t369", "act:r2_adapt_nd",
            "act:r2_adapt_redox", "act:r2_adapt_growth_samewell")
EXPECTED: dict[str, set[tuple[str, tuple[str, ...]]]] = {
    "campaign_index.yaml": set(),
    "round0_manifest.yaml": set(),
    "round1_manifest.yaml": set(),
    "round2_manifest.yaml": (
        {(activity, BOUND) for activity in ADAPTERS}
        | {("act:r2_adapt_nd", EXCLUDED), ("act:r2_adapt_growth_samewell", EXCLUDED)}
    ),
    "round3_manifest.yaml": set(),
}
OMITTED: tuple[str, tuple[str, ...]] = ("act:r2_adapt_nd", EXCLUDED)
NEGATIVE_FAILURE = (
    "FAIL: round2_manifest.yaml: unexpected change at activities/act:r2_adapt_nd/replay/key_exclusions"
)


def _load_checker() -> Any:
    path = HERE / "check_repin_instrument_records_20261212.py"
    spec = importlib.util.spec_from_file_location("check_repin_instrument_records_20261212", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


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

    def build_once() -> dict[str, dict[str, Any]]:  # one build serves both comparisons
        if not built:
            built.update(build())
        return built

    checker._build = build_once
    checker.BASE_PINS = BASE_PINS
    checker.EXPECTED = {name: set(fields) for name, fields in EXPECTED.items()}
    status = checker.compare(source)
    if not negative:
        return status
    if status != 0:
        print("\nnegative check: FAIL (the ordinary comparison must pass first)")
        return 1
    expected = {name: set(fields) for name, fields in EXPECTED.items()}
    expected["round2_manifest.yaml"].discard(OMITTED)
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
    print("\nnegative check:", "PASS (only the omitted exclusion failed)" if ok else f"FAIL ({len(failures)} failure line(s))")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
