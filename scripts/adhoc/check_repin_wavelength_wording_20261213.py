#!/usr/bin/env python3
"""Show that the manifest changes of #2132 and #2134 are exactly the intended text fields.

Purpose: evidence for re-pinning the campaign index and rounds 1 and 2 in SEMANTIC_GOLDEN
(tests/test_provenance_builder_modules.py). Two record texts stated round 1's 600 nm as
a definite setting (#2132): the first cross-round note of the campaign index and the
description of act:r1_measurement. Both now quote the wavelength through
describe_wavelength(), whose phrase for an inferred wavelength changed in the same PR
(#2143). The remediation of gap:od600_is_a_placeholder_name gave the 2026-07-29 count of
inferred wavelengths as current; it now has a dated correction (#2134). Every expected
field is listed in EXPECTED below.

It reuses scripts/adhoc/check_repin_instrument_records_20261212.py (#2075), as the #2112
wrapper did: that script's --compare reads its module constants, so this one sets the base
pins and the expected changes on the loaded module and calls its compare. The rules are
that script's: every base digest is recomputed from the dump and must equal the base pin,
each expected field must change, every other field must serialize identically (order and
types included), and the head digests must equal the current SEMANTIC_GOLDEN. Paths only
are printed, never values.

What is compared is the semantic form SEMANTIC_GOLDEN pins, not the full generated YAML.
The #2075 script normalises each manifest with `_semantic_content` from that test module,
whose code is the full list of what it drops or folds: among them the generation time,
the reproducibility block, the package agent's description, version and commit, entity
availability, sizes and checksums, the sha256 of each referenced manifest, live replay
state, and the source label of a `git_commit` parameter. A diff of the full generated
YAML shows those fields as well (#2183, #2196).

One addition: the campaign's cross-round notes are a list of strings, which the #2075
script cannot address by record identifier. The record name NOTE below stands for the
first note only, so the other notes must serialize identically.

Input:  a --dump written at the base commit 9adc8e62 by the #2075 script:
          (in a checkout of 9adc8e62) python scripts/adhoc/check_repin_instrument_records_20261212.py \
              --dump <base.json>
        Its four pinned digests equal SEMANTIC_GOLDEN at 9adc8e62. Round 3 has no pin, so
        its base digest below is the one that --dump printed, and every field it is
        expected to change must equal round 2's copy, which is pinned.
Output: printed paths and digests; exit 1 if any check fails.
        With --negative, the ordinary comparison must first pass; then act:r1_measurement's
        description is left out of EXPECTED, so its change must be reported as unexpected,
        and the run exits 0 only if that is the comparison's one and only failure.
Serves: #2132, #2134 (and #2143's caption phrase, which the two records now quote).
Date: 2026-12-13.
Usage:  uv run python scripts/adhoc/check_repin_wavelength_wording_20261213.py <base.json> [--negative]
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
BASE_COMMIT = "9adc8e62"  # documentation only: the dump's base is checked through BASE_PINS
BASE_PINS = {  # SEMANTIC_GOLDEN at 9adc8e62, plus round 3's --dump digest there
    "campaign_index.yaml": "fc9178dd71dee903be971a3d37104cbaa79dbfa79164e82e507d76c097fa4f7b",
    "round0_manifest.yaml": "552cecb7d484bc61e0b521aca0fd9d40bc5f1ef2b42a1d5e8bb5577c1ea8fdfc",
    "round1_manifest.yaml": "92403babba58bf5941930ff7659ced4d1db35d62df4c9383fc4bee18d8a27683",
    "round2_manifest.yaml": "51c4aa8e52a22f4e8e0aec3fd9d0a4ef81c3aedbc8e4c3bf496adff2dfe2894e",
    "round3_manifest.yaml": "d75f4281b62904b099fc0604e675bb6d302484b4f9ef97cda57e7dec199f5331",
}
NOTE = "@cross_round_notes[0]"  # the campaign index's first cross-round note (#2132)
ACT_DESCRIPTION = ("act:r1_measurement", ("description",))  # #2132
GAP_OD600_REMEDIATION = ("gap:od600_is_a_placeholder_name", ("remediation",))  # #2134
EXPECTED: dict[str, set[tuple[str, tuple[str, ...]]]] = {
    "campaign_index.yaml": {(NOTE, ())},
    "round0_manifest.yaml": set(),
    "round1_manifest.yaml": {ACT_DESCRIPTION},
    "round2_manifest.yaml": {GAP_OD600_REMEDIATION},
    "round3_manifest.yaml": {GAP_OD600_REMEDIATION},
}

NEGATIVE_FAILURE = (
    "FAIL: round1_manifest.yaml: unexpected change at activities/act:r1_measurement/description"
)


def _load_checker() -> Any:
    path = HERE / "check_repin_instrument_records_20261212.py"
    spec = importlib.util.spec_from_file_location("check_repin_instrument_records_20261212", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _address_first_note(checker: Any) -> None:
    """Let the #2075 script's _value and _mask address NOTE; other records are unchanged."""
    value, mask = checker._value, checker._mask

    def _value_with_note(content: Any, record: str, path: tuple[str, ...]) -> str:
        if record != NOTE:
            return str(value(content, record, path))
        notes = content.get("cross_round_notes") if isinstance(content, dict) else None
        first = notes[0] if isinstance(notes, list) and notes else checker.ABSENT
        return yaml.safe_dump([first], sort_keys=True, allow_unicode=True)

    def _mask_with_note(content: Any, record: str, path: tuple[str, ...]) -> None:
        if record != NOTE:
            mask(content, record, path)
            return
        notes = content.get("cross_round_notes") if isinstance(content, dict) else None
        if isinstance(notes, list) and notes:
            notes[0] = checker.MASK  # set on both sides, so presence alone cannot differ

    checker._value, checker._mask = _value_with_note, _mask_with_note


def _round3_matches_round2(checker: Any, built: dict[str, dict[str, Any]]) -> int:
    """Round 3 has no pin: each field it is expected to change must equal round 2's."""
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
    _address_first_note(checker)
    checker.BASE_PINS = BASE_PINS
    checker.EXPECTED = {name: set(fields) for name, fields in EXPECTED.items()}
    status = checker.compare(source)
    status = max(status, _round3_matches_round2(checker, built))
    if not negative:
        return status
    if status != 0:
        print("\nnegative check: FAIL (the ordinary comparison must pass first)")
        return 1
    expected = {name: set(fields) for name, fields in EXPECTED.items()}
    expected["round1_manifest.yaml"].discard(ACT_DESCRIPTION)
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
    print("\nnegative check:", "PASS (only the omitted description failed)" if ok else f"FAIL ({len(failures)} failure line(s))")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
