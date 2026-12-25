#!/usr/bin/env python3
"""Show that listing one gap for round 2 changes the manifests in exactly the intended way.

Purpose: evidence for re-pinning rounds 1 and 2 in SEMANTIC_GOLDEN
(tests/test_provenance_builder_modules.py) for #2250. gap:replay_binding_blind_to_imported_modules
was listed for round 1 only, though the activities it names are round 2's. It is now listed
for round 2 as well, names both replayed activities whose scripts load the modality registry
unbound, and its description's last sentences say so.

The comparison builds what the head is expected to be from the base and then requires the
head to equal it exactly, manifest by manifest:
  round 1: the gap's affected activities go from one entry to two, and its description
           changes only after the words "statement stands. ";
  round 2: one gap record is appended, equal to round 1's copy of the gap;
  the campaign index, round 0 and round 3: nothing.
Every base digest is recomputed from the dump and must equal the base pin; the head digests
of the pinned manifests must equal the current SEMANTIC_GOLDEN. What is compared is the
semantic form SEMANTIC_GOLDEN pins, with the limits described in
scripts/adhoc/check_repin_wavelength_wording_20261213.py. The build, the semantic form and
the digest are those of scripts/adhoc/check_repin_instrument_records_20261212.py (#2075).

Input:  a --dump written by the #2075 script at a commit whose manifests equal the base
        6d7077b1 (the first commit of this change alters no manifest content, and the
        base pins below verify that the dump is that content):
          python scripts/adhoc/check_repin_instrument_records_20261212.py --dump <base.json>
        Round 3 has no pin, so its base digest below is the one --dump printed.
Output: printed lines and digests; exit 1 if any check fails.
        With --negative, the ordinary comparison must first pass; then the appended
        round-2 record is left out of the expected changes, and the run exits 0 only if
        round 2 differing is the comparison's one and only failure.
Serves: #2250. Date: 2026-12-15.
Usage:  uv run python scripts/adhoc/check_repin_gap_listed_for_round2_20261215.py <base.json> [--negative]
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
BASE_COMMIT = "6d7077b1"  # documentation only: the dump's base is checked through BASE_PINS
BASE_PINS = {  # SEMANTIC_GOLDEN at 6d7077b1, plus round 3's --dump digest
    "campaign_index.yaml": "8882f99f5f71c3cebacf64f158162fd3ea0b75d045c70307b3c538a7dd4355be",
    "round0_manifest.yaml": "552cecb7d484bc61e0b521aca0fd9d40bc5f1ef2b42a1d5e8bb5577c1ea8fdfc",
    "round1_manifest.yaml": "e5c73d356c46918bf3f2bfb8e1bd0189234187e51df05cefc6474ccc19ed982e",
    "round2_manifest.yaml": "bb50e6f0dc0e71c8a770f459039720407445116aea7e4f5e5bf84b64b0beca34",
    "round3_manifest.yaml": "7a0a9cbb31ab8663dcd3b97259ed15b1d2b848a16ba366c8b39edf8692fb9592",
}
ROUND1, ROUND2 = "round1_manifest.yaml", "round2_manifest.yaml"
GAP = "gap:replay_binding_blind_to_imported_modules"
AFFECTED_BASE = ["act:r2_metric_sensitivity"]
AFFECTED_HEAD = ["act:r2_metric_sensitivity", "act:r2_round_comparison"]
UNCHANGED_UP_TO = "statement stands. "
NEGATIVE_FAILURE = f"FAIL: {ROUND2}: the head is not the base plus the expected changes"


def _load_checker() -> Any:
    path = HERE / "check_repin_instrument_records_20261212.py"
    spec = importlib.util.spec_from_file_location("check_repin_instrument_records_20261212", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _gap(manifest: dict[str, Any]) -> dict[str, Any] | None:
    for gap in manifest.get("gaps") or []:
        if gap.get("gap_id") == GAP:
            return gap
    return None


def _expected(base: dict[str, dict[str, Any]], head: dict[str, dict[str, Any]], append: bool) -> tuple[dict[str, dict[str, Any]], list[str]]:
    """The base with the intended changes applied, and what was wrong while applying them."""
    failures: list[str] = []
    expected = copy.deepcopy(base)
    base_gap, head_gap = _gap(expected[ROUND1]), _gap(head[ROUND1])
    if base_gap is None or head_gap is None:
        return expected, [f"FAIL: {ROUND1}: the gap record is absent from the base or the head"]
    if base_gap.get("affected_activities") != AFFECTED_BASE or head_gap.get("affected_activities") != AFFECTED_HEAD:
        failures.append(f"FAIL: {ROUND1}: affected_activities is not the base entry plus act:r2_round_comparison")
    before, marker, _ = str(base_gap.get("description")).partition(UNCHANGED_UP_TO)
    head_before, head_marker, head_after = str(head_gap.get("description")).partition(UNCHANGED_UP_TO)
    if not marker or not head_marker or before != head_before or "#2250" not in head_after:
        failures.append(f"FAIL: {ROUND1}: the description changed before its last sentences, or does not cite #2250")
    base_gap["affected_activities"] = list(AFFECTED_HEAD)
    base_gap["description"] = head_gap.get("description")
    if _gap(expected[ROUND2]) is not None:
        failures.append(f"FAIL: {ROUND2}: the base already carries the gap")
    if append:
        expected[ROUND2].setdefault("gaps", []).append(copy.deepcopy(base_gap))
    return expected, failures


def _compare(checker: Any, source: Path, append: bool) -> list[str]:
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
    expected, problems = _expected(base, head, append)
    failures.extend(problems)
    for name in sorted(BASE_PINS):
        if expected[name] != head[name]:
            failures.append(f"FAIL: {name}: the head is not the base plus the expected changes")
        elif expected[name] != base[name]:
            print(f"  {name}: equals the base plus the expected changes")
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
    failures = _compare(checker, source, append=True)
    for failure in failures:
        print(failure)
    if not negative:
        return 1 if failures else 0
    if failures:
        print("\nnegative check: FAIL (the ordinary comparison must pass first)")
        return 1
    print()
    failures = _compare(checker, source, append=False)
    for failure in failures:
        print(failure)
    ok = failures == [NEGATIVE_FAILURE]
    print(f"\nnegative check: {'PASS (only the omitted round-2 record failed)' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
