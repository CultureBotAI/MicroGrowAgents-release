#!/usr/bin/env python3
"""Show that the manifest changes of #2112 are exactly the intended text fields.

Purpose: evidence for re-pinning rounds 1 and 2 in SEMANTIC_GOLDEN
(tests/test_provenance_builder_modules.py) after #2112 rewrote the wavelength basis of
mod:r1_od600 in src/microgrowagents/schema/measurement_modalities.yaml to record the owner's
600 nm statement of 2026-08-05, and added to its revision note the owner's decision of
2026-12-12 to keep the class INFERRED_NOT_OBSERVED until the operator answers. The Codex
review fixes add more text fields: act:r1_measurement's verification strategy (#2131),
gap:missing_instrument_detail's remediation (#2126, #2138, #2144), gap:od600_is_a_placeholder_name's
description (#2130, #2143) and remediation (#2141), mod:r1_nd's revision note (#2141), and the
freeze rationales of the two round-1 workbooks (#2142). Every expected field is listed in
EXPECTED below.

It reuses scripts/adhoc/check_repin_instrument_records_20261212.py (#2075) unchanged: that
script's --compare reads its module constants, so this one sets the base pins and the
expected changes for #2112 on the loaded module and calls its compare. The rules are that
script's: every base digest is recomputed from the dump and must equal the base pin, each
expected field must change, every other field must serialize identically (order and types
included), and the head digests must equal the current SEMANTIC_GOLDEN. Paths only are
printed, never values.

Input:  a --dump written at the base commit 6adc33bd by the #2075 script:
          (in a checkout of 6adc33bd) python scripts/adhoc/check_repin_instrument_records_20261212.py \
              --dump <base.json>
        Its four pinned digests equal SEMANTIC_GOLDEN at 6adc33bd. Round 3 has no pin, so its
        base digest below is the one that --dump printed, and every field it is expected to
        change must equal round 2's copy, which is pinned (#2136).
Output: printed paths and digests; exit 1 if any check fails.
        With --negative, the ordinary comparison must first pass (#2137); then the revision
        note is left out of EXPECTED, so its change must be reported as unexpected, and the
        run exits 0 only if that is the comparison's one and only failure (#2127). This
        shows the constants set here are the ones the comparison uses, and that the dump is
        otherwise a valid base.
Serves: #2112. Date: 2026-12-12.
Usage:  uv run python scripts/adhoc/check_repin_r1_od600_basis_20261212.py <base.json> [--negative]
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
from pathlib import Path
import sys
from typing import Any

import yaml

HERE = Path(__file__).resolve().parent
BASE_COMMIT = "6adc33bd"  # documentation only: the dump's base is checked through BASE_PINS (#2122)
BASE_PINS = {  # SEMANTIC_GOLDEN at 6adc33bd, plus round 3's --dump digest there
    "campaign_index.yaml": "fc9178dd71dee903be971a3d37104cbaa79dbfa79164e82e507d76c097fa4f7b",
    "round0_manifest.yaml": "552cecb7d484bc61e0b521aca0fd9d40bc5f1ef2b42a1d5e8bb5577c1ea8fdfc",
    "round1_manifest.yaml": "b449e6557e735eb38586b41686837144c0d58dde107fbf147f6c12103c7e0531",
    "round2_manifest.yaml": "20bbba71b397582b292375a14d456727bea1f3a0daa2f7d94ed2f7dc20e101ae",
    "round3_manifest.yaml": "8c974ef353ff7ea6ce9633de55d7f78d2fa93c46eb7639d1516f7f25910c5a1d",
}
GAP_REMEDIATION = ("gap:missing_instrument_detail", ("remediation",))  # #2126, #2138, #2144
GAP_OD600 = ("gap:od600_is_a_placeholder_name", ("description",))  # #2130, #2143
GAP_OD600_REMEDIATION = ("gap:od600_is_a_placeholder_name", ("remediation",))  # #2141
EXPECTED: dict[str, set[tuple[str, tuple[str, ...]]]] = {
    "campaign_index.yaml": set(),
    "round0_manifest.yaml": set(),
    "round1_manifest.yaml": {
        ("mod:r1_od600", ("wavelength_evidence", "basis")),
        ("mod:r1_od600", ("wavelength_evidence", "revision_note")),
        ("mod:r1_nd", ("wavelength_evidence", "revision_note")),  # #2141
        ("act:r1_measurement", ("nondeterminism", "verification_strategy")),  # #2131
        ("ent:r1_raw_workbook", ("freeze_rationale",)),  # #2142
        ("ent:r1_nd_workbook", ("freeze_rationale",)),  # #2142
        GAP_REMEDIATION,
    },
    "round2_manifest.yaml": {GAP_REMEDIATION, GAP_OD600, GAP_OD600_REMEDIATION},
    "round3_manifest.yaml": {GAP_REMEDIATION, GAP_OD600, GAP_OD600_REMEDIATION},
}


NEGATIVE_FAILURE = (
    "FAIL: round1_manifest.yaml: unexpected change at "
    "measurement_modalities/mod:r1_od600/wavelength_evidence/revision_note"
)


def _load_checker() -> Any:
    path = HERE / "check_repin_instrument_records_20261212.py"
    spec = importlib.util.spec_from_file_location("check_repin_instrument_records_20261212", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _round3_matches_round2(checker: Any, built: dict[str, dict[str, Any]]) -> int:
    """Round 3 has no pin: each field it is expected to change must equal round 2's (#2136)."""
    content = {name: yaml.safe_load(checker._semantic_text(built[name])) for name in ("round2_manifest.yaml", checker.ROUND3)}
    status = 0
    print()
    for record, path in sorted(EXPECTED[checker.ROUND3]):
        where = "/".join((record, *path))
        if checker._value(content[checker.ROUND3], record, path) != checker._value(content["round2_manifest.yaml"], record, path):
            print(f"FAIL: round3_manifest.yaml: {where} differs from round 2's pinned copy")
            status = 1
        else:
            print(f"  round 3 equals round 2 at {where}")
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
    status = max(status, _round3_matches_round2(checker, built))
    if not negative:
        return status
    if status != 0:
        print("\nnegative check: FAIL (the ordinary comparison must pass first; #2137)")
        return 1
    expected = {name: set(fields) for name, fields in EXPECTED.items()}
    expected["round1_manifest.yaml"].discard(("mod:r1_od600", ("wavelength_evidence", "revision_note")))
    checker.EXPECTED = expected
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        status = checker.compare(source)
    output = buffer.getvalue()
    print(output, end="")
    # The omitted field must be the one and only failure; any other failure (an empty or
    # wrong dump, a manifest-name mismatch, a digest mismatch) fails the control (#2127).
    failures = [line for line in output.splitlines() if line.startswith("FAIL:")]
    ok = status == 1 and failures == [NEGATIVE_FAILURE]
    print("\nnegative check:", "PASS (only the omitted revision note failed)" if ok else f"FAIL ({len(failures)} failure line(s))")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
