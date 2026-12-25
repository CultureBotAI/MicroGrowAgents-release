#!/usr/bin/env python3
"""Show that the manifest changes of #2337 are two text fields of one gap record, each extended.

Purpose: evidence for re-pinning rounds 1 and 2 in SEMANTIC_GOLDEN
(tests/test_provenance_builder_modules.py). gap:kg_edges_production_load_loss, which both
rounds carry, gains a dated correction at the end of its consequence (the Det-MD baseline's
second arm reads a table that the loader fills in part from the partly loaded edges) and the
owner's re-confirmed decision at the end of its remediation (#2338). Nothing else in a manifest is
meant to change: the gap keeps its type, severity, status and description.

It reuses scripts/adhoc/check_repin_instrument_records_20261212.py (#2075). The rules are that
script's: every base digest is recomputed from the dump and must equal the base pin, each
expected field must change, every other field must serialize identically, and the head digests
must equal the current SEMANTIC_GOLDEN. On top of that this script requires each expected field
to start with its whole base text and to continue with the dated addition, so the earlier
wording is kept and only added to. Paths only are printed, never values. What is compared is
the semantic form SEMANTIC_GOLDEN pins, with the limits described in
scripts/adhoc/check_repin_wavelength_wording_20261213.py.

Input:  a --dump written at the base commit c17b49ce by the #2075 script:
          (in a checkout of c17b49ce) python scripts/adhoc/check_repin_instrument_records_20261212.py \
              --dump <base.json>
        Round 3 has no pin, so its base digest below is the one that --dump printed. No field
        of the campaign index and of rounds 0 and 3 is expected to change, and the comparison
        fails on any that does.
Output: printed paths and digests; exit 1 if any check fails.
        With --negative, the ordinary comparison must first pass; then round 2's remediation
        is left out of the expected changes, so its change must be reported as unexpected, and
        the run exits 0 only if that is the comparison's one and only failure.
Serves: #2337, #2338 (owner decision 1 of 2026-12-23).
Date:   2026-12-23.
Usage:  uv run python scripts/adhoc/check_repin_det_md_gap_20261223.py <base.json> [--negative]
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
BASE_COMMIT = "c17b49ce"  # documentation only: the dump's base is checked through BASE_PINS
BASE_PINS = {  # SEMANTIC_GOLDEN at c17b49ce, plus round 3's --dump digest there
    "campaign_index.yaml": "9884e47adfaab57224106c6708ab12da49cb0da709af65ec32248ab10445d3c0",
    "round0_manifest.yaml": "552cecb7d484bc61e0b521aca0fd9d40bc5f1ef2b42a1d5e8bb5577c1ea8fdfc",
    "round1_manifest.yaml": "66bbad74cbfd2712050d8547941ce7a0dc82a6e58097c78f8c04d096dd3c0a21",
    "round2_manifest.yaml": "565bb4cc900ed5c8b54896e0aa64d4e91c1b8066d761a7265c0a3bd7c6d56567",
    "round3_manifest.yaml": "a859f91e663270aa34b08b958e750844bd41f702f09172c26b60be9af734f868",
}
GAP = "gap:kg_edges_production_load_loss"
#: How each extended field's addition begins.
ADDITIONS = {
    "consequence": " CORRECTED 2026-12-23 (#2337): ",
    "remediation": " RE-CONFIRMED 2026-12-23 (owner decision, #2338): ",
}
FIELDS = {(GAP, (field,)) for field in ADDITIONS}
NEGATIVE_FAILURE = f"FAIL: round2_manifest.yaml: unexpected change at gaps/{GAP}/remediation"


def _load_checker() -> Any:
    path = HERE / "check_repin_instrument_records_20261212.py"
    spec = importlib.util.spec_from_file_location("check_repin_instrument_records_20261212", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _only_extended(checker: Any, source: Path, built: dict[str, dict[str, Any]],
                   expected: dict[str, set[Any]]) -> int:
    """Each expected field is its whole base text followed by the dated addition."""
    base_text = json.loads(source.read_text(encoding="utf-8"))
    status = 0
    print()
    for name in sorted(n for n, fields in expected.items() if fields):
        base = yaml.safe_load(base_text[name])
        head = yaml.safe_load(checker._semantic_text(built[name]))
        for record, path in sorted(expected[name]):
            where = "/".join((record, *path))
            # _value gives YAML text of the field in every occurrence of the record; read it back.
            old, new = (yaml.safe_load(checker._value(content, record, path)) for content in (base, head))
            start = ADDITIONS[path[0]]
            extended = bool(old) and len(old) == len(new) and all(
                isinstance(was, str) and isinstance(now, str) and now.startswith(was + start)
                for was, now in zip(old, new, strict=True)
            )
            if not extended:
                print(f"FAIL: {name}: {where} is not its base text followed by the dated addition")
                status = 1
            else:
                print(f"  {name}: {where} is its base text followed by the dated addition")
    return status


def main() -> int:
    args = sys.argv[1:]
    negative = "--negative" in args
    paths = [arg for arg in args if arg != "--negative"]
    if len(paths) != 1:
        print(__doc__)
        return 2
    checker = _load_checker()
    expected: dict[str, set[Any]] = {
        "campaign_index.yaml": set(),
        "round0_manifest.yaml": set(),
        "round1_manifest.yaml": set(FIELDS),
        "round2_manifest.yaml": set(FIELDS),
        checker.ROUND3: set(),
    }
    if set(BASE_PINS) != set(checker.EXPECTED) or set(BASE_PINS) != set(expected):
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
    checker.EXPECTED = {name: set(fields) for name, fields in expected.items()}
    status = checker.compare(source)
    status = max(status, _only_extended(checker, source, built, expected))
    if not negative:
        return status
    if status != 0:
        print("\nnegative check: FAIL (the ordinary comparison must pass first)")
        return 1
    narrowed = {name: set(fields) for name, fields in expected.items()}
    narrowed["round2_manifest.yaml"].discard((GAP, ("remediation",)))
    checker.EXPECTED = narrowed
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        status = checker.compare(source)
    output = buffer.getvalue()
    print(output, end="")
    failures = [line for line in output.splitlines() if line.startswith("FAIL:")]
    ok = status == 1 and failures == [NEGATIVE_FAILURE]
    print("\nnegative check:", "PASS (only the omitted remediation failed)" if ok else f"FAIL ({len(failures)} failure line(s))")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
