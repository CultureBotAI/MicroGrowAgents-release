#!/usr/bin/env python3
"""Show that adding wavelength claims to three gap records changes the manifests in exactly that way.

Purpose: evidence for re-pinning rounds 1 and 2 in SEMANTIC_GOLDEN
(tests/test_provenance_builder_modules.py) for #2242. Three gap records state how a
wavelength is known; each now also states it as fields, in ``wavelength_claims``. The
records' prose and every other field are unchanged.

The comparison builds what the head is expected to be from the base and requires the head
to equal it exactly: in each manifest, each listed gap record gains the key
``wavelength_claims`` with the value its tracked file under provenance/gaps/ holds, and
nothing else changes.
  round 1: gap:missing_instrument_detail, gap:r1_growth_nd_pairing_unknown
  round 2: gap:missing_instrument_detail, gap:od600_is_a_placeholder_name
  round 3: the same two as round 2 (round 3 has no pin; it carries round 2's copies)
  the campaign index and round 0: nothing.
Every base digest is recomputed from the dump and must equal the base pin; the head digests
of the pinned manifests must equal the current SEMANTIC_GOLDEN. What is compared is the
semantic form SEMANTIC_GOLDEN pins, with the limits described in
scripts/adhoc/check_repin_wavelength_wording_20261213.py. The build, the semantic form and
the digest are those of scripts/adhoc/check_repin_instrument_records_20261212.py (#2075).

Input:  a --dump written by the #2075 script at the base commit 7f593f33:
          python scripts/adhoc/check_repin_instrument_records_20261212.py --dump <base.json>
        Round 3 has no pin, so its base digest below is the one --dump printed.
Output: printed lines and digests; exit 1 if any check fails.
        With --negative, the ordinary comparison must first pass; then one addition is
        left out of the expected changes (round 2's gap:od600_is_a_placeholder_name), and
        the run exits 0 only if round 2 differing is the comparison's one and only failure.
Serves: #2242. Date: 2026-12-15.
Usage:  uv run python scripts/adhoc/check_repin_gap_wavelength_claims_20261215.py <base.json> [--negative]
"""

from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path
import sys
from typing import Any

import yaml

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
BASE_COMMIT = "7f593f33"  # documentation only: the dump's base is checked through BASE_PINS
BASE_PINS = {  # SEMANTIC_GOLDEN at 7f593f33, plus round 3's --dump digest there
    "campaign_index.yaml": "8882f99f5f71c3cebacf64f158162fd3ea0b75d045c70307b3c538a7dd4355be",
    "round0_manifest.yaml": "552cecb7d484bc61e0b521aca0fd9d40bc5f1ef2b42a1d5e8bb5577c1ea8fdfc",
    "round1_manifest.yaml": "964ff25534d56d55ea93d20be7e5496e0a29440396b6957f5ecf96184208d0aa",
    "round2_manifest.yaml": "cd1ce0e4808296b1d4d0ca36400342e5a60ea2dda381f79eb6ac9cb1ac31ee25",
    "round3_manifest.yaml": "7a0a9cbb31ab8663dcd3b97259ed15b1d2b848a16ba366c8b39edf8692fb9592",
}
INSTRUMENT, PLACEHOLDER, PAIRING = (
    "gap:missing_instrument_detail",
    "gap:od600_is_a_placeholder_name",
    "gap:r1_growth_nd_pairing_unknown",
)
GAINS: dict[str, tuple[str, ...]] = {
    "campaign_index.yaml": (),
    "round0_manifest.yaml": (),
    "round1_manifest.yaml": (INSTRUMENT, PAIRING),
    "round2_manifest.yaml": (INSTRUMENT, PLACEHOLDER),
    "round3_manifest.yaml": (INSTRUMENT, PLACEHOLDER),
}
FIELD = "wavelength_claims"
NEGATIVE_OMITS = ("round2_manifest.yaml", PLACEHOLDER)
NEGATIVE_FAILURE = "FAIL: round2_manifest.yaml: the head is not the base plus the expected changes"


def _load_checker() -> Any:
    path = HERE / "check_repin_instrument_records_20261212.py"
    spec = importlib.util.spec_from_file_location("check_repin_instrument_records_20261212", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _tracked_claims(gap_id: str) -> Any:
    record = yaml.safe_load((REPO / "provenance" / "gaps" / f"{gap_id.removeprefix('gap:')}.yaml").read_text(encoding="utf-8"))
    return record.get(FIELD)


def _expected(base: dict[str, Any], omit: tuple[str, str] | None) -> tuple[dict[str, Any], list[str]]:
    """The base with each expected gap record given its tracked claims, and what went wrong."""
    failures: list[str] = []
    expected = copy.deepcopy(base)
    for name, gap_ids in GAINS.items():
        for gap_id in gap_ids:
            claims = _tracked_claims(gap_id)
            gap = next((g for g in expected[name].get("gaps") or [] if g.get("gap_id") == gap_id), None)
            if gap is None or FIELD in gap or not claims:
                failures.append(f"FAIL: {name}: {gap_id} is absent from the base, already has claims, or its file has none")
                continue
            if (name, gap_id) != omit:
                gap[FIELD] = claims
    return expected, failures


def _compare(checker: Any, source: Path, omit: tuple[str, str] | None) -> list[str]:
    base_text: dict[str, str] = json.loads(source.read_text(encoding="utf-8"))
    head_text = {name: checker._semantic_text(manifest) for name, manifest in checker._build().items()}
    if set(base_text) != set(BASE_PINS) or set(head_text) != set(BASE_PINS):
        return [f"FAIL: manifests: base {sorted(base_text)}, head {sorted(head_text)}"]
    failures: list[str] = []
    for name in sorted(BASE_PINS):
        base_digest, head_digest = checker._sha(base_text[name]), checker._sha(head_text[name])
        print(f"{name}: base {base_digest[:12]}  head {head_digest[:12]}")
        if base_digest != BASE_PINS[name]:
            failures.append(f"FAIL: {name}: the dumped text hashes to {base_digest}, not the base digest")
        if name != checker.ROUND3 and head_digest != checker.SEMANTIC_GOLDEN[name]:
            failures.append(f"FAIL: {name}: head digest {head_digest} is not the pinned one")
    base = {name: yaml.safe_load(text) for name, text in base_text.items()}
    head = {name: yaml.safe_load(text) for name, text in head_text.items()}
    expected, problems = _expected(base, omit)
    failures.extend(problems)
    for name in sorted(BASE_PINS):
        if expected[name] != head[name]:
            failures.append(f"FAIL: {name}: the head is not the base plus the expected changes")
        elif GAINS[name]:
            print(f"  {name}: equals the base plus {FIELD} on {len(GAINS[name])} gap record(s)")
        else:
            print(f"  {name}: unchanged")
    return failures


def main() -> int:
    args = sys.argv[1:]
    negative = "--negative" in args
    paths = [arg for arg in args if arg != "--negative"]
    if len(paths) != 1:
        print(__doc__)
        return 2
    checker = _load_checker()
    built: dict[str, dict[str, Any]] = {}
    build = checker._build

    def build_once() -> dict[str, dict[str, Any]]:  # one build serves both comparisons
        if not built:
            built.update(build())
        return built

    checker._build = build_once
    source = Path(paths[0])
    failures = _compare(checker, source, omit=None)
    for failure in failures:
        print(failure)
    if not negative:
        return 1 if failures else 0
    if failures:
        print("\nnegative check: FAIL (the ordinary comparison must pass first)")
        return 1
    print()
    failures = _compare(checker, source, omit=NEGATIVE_OMITS)
    for failure in failures:
        print(failure)
    ok = failures == [NEGATIVE_FAILURE]
    print(f"\nnegative check: {'PASS (only the omitted addition failed)' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
