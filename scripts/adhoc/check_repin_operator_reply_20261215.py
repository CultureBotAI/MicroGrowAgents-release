#!/usr/bin/env python3
"""Show that the manifest changes of #2234 are exactly the intended fields.

Purpose: evidence for re-pinning the campaign index and rounds 1 and 2 in SEMANTIC_GOLDEN
(tests/test_provenance_builder_modules.py). The operator's reply of 2026-12-14 states that
round 1's growth was read at 600 nm on the Synergy H4 and that round 2's undyed OD600
read was done on the same Synergy H4 as the arsenazo read. The records follow it:
mod:r1_od600 moves to ATTESTED_BY_PARTICIPANT, so describe_wavelength() gives the attested
phrase where act:r1_measurement and the campaign index's first note quote round 1's
growth wavelength; the two reader agents' descriptions name the new statements; and three
gap records gain dated updates. gap:missing_instrument_detail also gains
act:r2_measurement_nd among its affected activities (#2239, from the review of the
pull request). Every expected field is listed in EXPECTED below.

It reuses scripts/adhoc/check_repin_instrument_records_20261212.py (#2075), as the #2112
and #2132 wrappers did: that script's --compare reads its module constants, so this one
sets the base pins and the expected changes on the loaded module and calls its compare.
The rules are that script's: every base digest is recomputed from the dump and must equal
the base pin, each expected field must change, every other field must serialize
identically (order and types included), and the head digests must equal the current
SEMANTIC_GOLDEN. Paths only are printed, never values.

What is compared is the semantic form SEMANTIC_GOLDEN pins, not the full generated YAML;
see scripts/adhoc/check_repin_wavelength_wording_20261213.py for what that form leaves
out (entity checksums, the reproducibility block, live replay state and more).

The campaign's cross-round notes are a list of strings, which the #2075 script cannot
address by record identifier. The record name NOTE below stands for the first note only,
so the other notes must serialize identically.

Input:  a --dump written at the base commit 6be2bc59 by the #2075 script:
          (in a checkout of 6be2bc59) python scripts/adhoc/check_repin_instrument_records_20261212.py \
              --dump <base.json>
        Its four pinned digests equal SEMANTIC_GOLDEN at 6be2bc59. Round 3 has no pin, so
        its base digest below is the one that --dump printed, and every field it is
        expected to change must equal round 2's copy, which is pinned.
Output: printed paths and digests; exit 1 if any check fails.
        With --negative, the ordinary comparison must first pass; then mod:r1_od600's
        evidence class is left out of EXPECTED, so its change must be reported as
        unexpected, and the run exits 0 only if that is the comparison's one and only
        failure.
Serves: #2234 (the rule it applies was settled under #2112).
Date: 2026-12-15.
Usage:  uv run python scripts/adhoc/check_repin_operator_reply_20261215.py <base.json> [--negative]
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
BASE_COMMIT = "6be2bc59"  # documentation only: the dump's base is checked through BASE_PINS
BASE_PINS = {  # SEMANTIC_GOLDEN at 6be2bc59, plus round 3's --dump digest there
    "campaign_index.yaml": "8c1009d8781ef6df8098eb1b80b841321d592740a56892b17c5c04597aa42c6a",
    "round0_manifest.yaml": "552cecb7d484bc61e0b521aca0fd9d40bc5f1ef2b42a1d5e8bb5577c1ea8fdfc",
    "round1_manifest.yaml": "2d3015711132a7a5cef90a5541ec499e670498df97ed0a023d21afc50d1cebbc",
    "round2_manifest.yaml": "633a41e3a2f76389c42ead87f4eed6807ebd6eb0c3ef8f3779581dbf64dfc844",
    "round3_manifest.yaml": "989d91d6baf1ab6a44595260e824f78a8421dea0dcbb5fb333d1f6bc06652049",
}
NOTE = "@cross_round_notes[0]"  # the campaign index's first cross-round note (#2132)
ACT_DESCRIPTION = ("act:r1_measurement", ("description",))  # quotes describe_wavelength()
R1_CLASS = ("mod:r1_od600", ("wavelength_evidence", "evidence_class"))
GAP_INSTRUMENT = {
    ("gap:missing_instrument_detail", ("description",)),
    ("gap:missing_instrument_detail", ("remediation",)),
    # #2239: act:r2_measurement_nd joins the affected activities and the consequence says
    # so. The #2075 script addresses a list as a whole, so the whole list is expected to
    # change here and _affected_activities_gain_one() below checks what the change is.
    ("gap:missing_instrument_detail", ("consequence",)),
    ("gap:missing_instrument_detail", ("affected_activities",)),
}
AFFECTED_BASE = ["act:r1_measurement", "act:r2_measurement_growth", "act:r2_validation_48well_measurement"]
AFFECTED_HEAD = [
    "act:r1_measurement",
    "act:r2_measurement_growth",
    "act:r2_measurement_nd",
    "act:r2_validation_48well_measurement",
]
GAP_OD600 = {
    ("gap:od600_is_a_placeholder_name", ("description",)),
    ("gap:od600_is_a_placeholder_name", ("consequence",)),
    ("gap:od600_is_a_placeholder_name", ("remediation",)),
}
EXPECTED: dict[str, set[tuple[str, tuple[str, ...]]]] = {
    "campaign_index.yaml": {(NOTE, ())},
    "round0_manifest.yaml": set(),
    "round1_manifest.yaml": {
        ACT_DESCRIPTION,
        R1_CLASS,
        ("mod:r1_od600", ("wavelength_evidence", "basis")),
        ("mod:r1_od600", ("wavelength_evidence", "attributed_by")),
        ("mod:r1_od600", ("wavelength_evidence", "revision_note")),
        ("agent:plate_reader_r1", ("description",)),
        ("gap:r1_growth_nd_pairing_unknown", ("consequence",)),
        *GAP_INSTRUMENT,
    },
    "round2_manifest.yaml": {
        ("agent:arsenazo_plate_reader", ("description",)),
        *GAP_INSTRUMENT,
        *GAP_OD600,
    },
    "round3_manifest.yaml": {*GAP_INSTRUMENT, *GAP_OD600},
}

NEGATIVE_FAILURE = (
    "FAIL: round1_manifest.yaml: unexpected change at "
    "measurement_modalities/mod:r1_od600/wavelength_evidence/evidence_class"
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


def _affected_activities_gain_one(checker: Any, source: Path, built: dict[str, dict[str, Any]]) -> int:
    """gap:missing_instrument_detail's affected activities: the base list plus one activity."""
    import json

    def affected(content: Any) -> Any:
        gaps = content.get("gaps") if isinstance(content, dict) else None
        for gap in gaps or []:
            if isinstance(gap, dict) and gap.get("gap_id") == "gap:missing_instrument_detail":
                return gap.get("affected_activities")
        return None

    base_text = json.loads(source.read_text(encoding="utf-8"))
    status = 0
    print()
    for name in sorted(n for n in EXPECTED if ("gap:missing_instrument_detail", ("affected_activities",)) in EXPECTED[n]):
        base = affected(yaml.safe_load(base_text[name]))
        head = affected(yaml.safe_load(checker._semantic_text(built[name])))
        if base != AFFECTED_BASE or head != AFFECTED_HEAD:
            print(f"FAIL: {name}: gap:missing_instrument_detail/affected_activities is not the base list plus act:r2_measurement_nd")
            status = 1
        else:
            print(f"  {name}: affected_activities is the base list plus act:r2_measurement_nd")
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
    status = max(status, _affected_activities_gain_one(checker, source, built))
    if not negative:
        return status
    if status != 0:
        print("\nnegative check: FAIL (the ordinary comparison must pass first)")
        return 1
    expected = {name: set(fields) for name, fields in EXPECTED.items()}
    expected["round1_manifest.yaml"].discard(R1_CLASS)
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
    print("\nnegative check:", "PASS (only the omitted evidence class failed)" if ok else f"FAIL ({len(failures)} failure line(s))")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
