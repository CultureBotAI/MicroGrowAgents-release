#!/usr/bin/env python3
"""Show that the manifest changes of #2161 are exactly the two fields that quote the phrase.

Purpose: evidence for re-pinning the campaign index and round 1 in SEMANTIC_GOLDEN
(tests/test_provenance_builder_modules.py). describe_wavelength() gives
"(attested; not instrument-recorded)" for an attested wavelength, where it said who had
stated it (#2161). Two manifest fields quote that phrase: act:r1_measurement's
description in round 1, and the campaign index's first cross-round note. Nothing else in
a manifest is meant to change: the comments corrected in three scripts (#2235) are not
manifest content in the semantic form.

It reuses scripts/adhoc/check_repin_instrument_records_20261212.py (#2075) through
scripts/adhoc/check_repin_operator_reply_20261215.py, which also addresses the first
cross-round note. The rules are the #2075 script's: every base digest is recomputed from
the dump and must equal the base pin, each expected field must change, every other field
must serialize identically, and the head digests must equal the current SEMANTIC_GOLDEN.
On top of that this script requires each expected field to equal its base text with the
old phrase replaced by the new one, so the change is the phrase and nothing more. Paths
only are printed, never values. What is compared is the semantic form SEMANTIC_GOLDEN
pins, with the limits described in scripts/adhoc/check_repin_wavelength_wording_20261213.py.

Input:  a --dump written at the base commit 469b93e6 by the #2075 script:
          (in a checkout of 469b93e6) python scripts/adhoc/check_repin_instrument_records_20261212.py \
              --dump <base.json>
        Round 3 has no pin, so its base digest below is the one that --dump printed. No
        field of rounds 0, 2 and 3 is expected to change, and the comparison fails on any
        that does.
Output: printed paths and digests; exit 1 if any check fails.
        With --negative, the ordinary comparison must first pass; then the activity's
        description is left out of the expected changes for round 1, so its change must
        be reported as unexpected, and the run exits 0 only if that is the comparison's
        one and only failure.
Serves: #2161 (with #2235's comments in the same change).
Date:   2026-12-20.
Usage:  uv run python scripts/adhoc/check_repin_attested_phrase_20261220.py <base.json> [--negative]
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
BASE_COMMIT = "469b93e6"  # documentation only: the dump's base is checked through BASE_PINS
BASE_PINS = {  # SEMANTIC_GOLDEN at 469b93e6, plus round 3's --dump digest there
    "campaign_index.yaml": "8882f99f5f71c3cebacf64f158162fd3ea0b75d045c70307b3c538a7dd4355be",
    "round0_manifest.yaml": "552cecb7d484bc61e0b521aca0fd9d40bc5f1ef2b42a1d5e8bb5577c1ea8fdfc",
    "round1_manifest.yaml": "a1c070ba273e3429e9dec95436fc07fda830d0ae2cc15493c03278730a7a83c7",
    "round2_manifest.yaml": "565bb4cc900ed5c8b54896e0aa64d4e91c1b8066d761a7265c0a3bd7c6d56567",
    "round3_manifest.yaml": "a859f91e663270aa34b08b958e750844bd41f702f09172c26b60be9af734f868",
}
OLD_PHRASE = "(as stated by the experimentalists; not instrument-recorded)"
NEW_PHRASE = "(attested; not instrument-recorded)"
ACT_DESCRIPTION = ("act:r1_measurement", ("description",))
#: How often the old phrase stands in each expected field at the base.
OCCURRENCES = {"campaign_index.yaml": 1, "round1_manifest.yaml": 2}
NEGATIVE_FAILURE = "FAIL: round1_manifest.yaml: unexpected change at activities/act:r1_measurement/description"


def _load(name: str) -> Any:
    path = HERE / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _only_the_phrase(checker: Any, source: Path, built: dict[str, dict[str, Any]], expected: dict[str, set[Any]]) -> int:
    """Each expected field is its base text with the old phrase replaced, and holds it no more."""
    base_text = json.loads(source.read_text(encoding="utf-8"))
    status = 0
    print()
    for name in sorted(n for n, fields in expected.items() if fields):
        base = yaml.safe_load(base_text[name])
        head = yaml.safe_load(checker._semantic_text(built[name]))
        for record, path in sorted(expected[name]):
            where = "/".join((record, *path))
            # _value gives YAML text, which folds long lines; read it back before comparing.
            old, new = (
                json.dumps(yaml.safe_load(checker._value(content, record, path)), ensure_ascii=False)
                for content in (base, head)
            )
            if old.count(OLD_PHRASE) != OCCURRENCES[name] or old.replace(OLD_PHRASE, NEW_PHRASE) != new:
                print(f"FAIL: {name}: {where} is not its base text with the phrase replaced {OCCURRENCES[name]} time(s)")
                status = 1
            else:
                print(f"  {name}: {where} is its base text with the phrase replaced {OCCURRENCES[name]} time(s)")
        if OLD_PHRASE in checker._semantic_text(built[name]):
            print(f"FAIL: {name}: the old phrase is still in the manifest")
            status = 1
    return status


def main() -> int:
    args = sys.argv[1:]
    negative = "--negative" in args
    paths = [arg for arg in args if arg != "--negative"]
    if len(paths) != 1:
        print(__doc__)
        return 2
    wrapper = _load("check_repin_operator_reply_20261215")
    checker = wrapper._load_checker()
    expected: dict[str, set[Any]] = {
        "campaign_index.yaml": {(wrapper.NOTE, ())},
        "round0_manifest.yaml": set(),
        "round1_manifest.yaml": {ACT_DESCRIPTION},
        "round2_manifest.yaml": set(),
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
    wrapper._address_first_note(checker)
    checker.BASE_PINS = BASE_PINS
    checker.EXPECTED = {name: set(fields) for name, fields in expected.items()}
    status = checker.compare(source)
    status = max(status, _only_the_phrase(checker, source, built, expected))
    if not negative:
        return status
    if status != 0:
        print("\nnegative check: FAIL (the ordinary comparison must pass first)")
        return 1
    narrowed = {name: set(fields) for name, fields in expected.items()}
    narrowed["round1_manifest.yaml"].discard(ACT_DESCRIPTION)
    checker.EXPECTED = narrowed
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        status = checker.compare(source)
    output = buffer.getvalue()
    print(output, end="")
    failures = [line for line in output.splitlines() if line.startswith("FAIL:")]
    ok = status == 1 and failures == [NEGATIVE_FAILURE]
    print("\nnegative check:", "PASS (only the omitted description failed)" if ok else f"FAIL ({len(failures)} failure line(s))")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
