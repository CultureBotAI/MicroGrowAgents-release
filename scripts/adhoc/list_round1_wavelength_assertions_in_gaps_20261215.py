#!/usr/bin/env python3
"""List every place a gap record's prose asserts an observed wavelength.

Purpose: #2242 and #2236 need to know which gap records the self-consistency gate's
         assertion pattern matches today, with the matched words, before a structured
         field is designed for them. Uses the gate's own pattern and round-1 condition.
Inputs:  provenance/gaps/*.yaml (tracked records).
Outputs: per record: whether it mentions round 1, whether the gate exempts the whole
         record as history (it carries one of the gate's history markers), and each
         matched assertion with the field it is in. Then the counts, with how many
         matches the gate's round-1 check actually reaches.
Serves:  #2242, #2236. Date: 2026-12-15.
Usage:   uv run python scripts/adhoc/list_round1_wavelength_assertions_in_gaps_20261215.py
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
import re

import yaml

REPO = Path(__file__).resolve().parents[2]


def main() -> int:
    spec = importlib.util.spec_from_file_location("verifier", REPO / "scripts" / "verify_provenance_manifest.py")
    assert spec is not None and spec.loader is not None
    verifier = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(verifier)
    pattern = verifier._ASSERTS_OBSERVED_NM
    records = matches = round1_records = reached = 0
    for path in sorted((REPO / "provenance" / "gaps").glob("*.yaml")):
        gap = yaml.safe_load(path.read_text(encoding="utf-8"))
        found = [
            (field, match.group(0))
            for field in ("description", "consequence", "remediation")
            for match in pattern.finditer(str(gap.get(field) or ""))
        ]
        if not found:
            continue
        blob = " ".join(str(gap.get(field) or "") for field in ("description", "consequence", "remediation"))
        round1 = bool(re.search(r"round[- ]?1|r1_", blob, re.IGNORECASE))
        records += 1
        round1_records += round1
        matches += len(found)
        exempt = any(marker in " ".join(blob.split()) for marker in verifier._HISTORY_MARKERS)
        if round1 and not exempt:
            reached += len(found)
        print(f"{gap['gap_id']} [{gap.get('status')}] mentions round 1: {round1}; exempt as history: {exempt}")
        for field, text in found:
            print(f"    {field}: {text!r}")
    print(
        f"{records} record(s) with an assertion, {round1_records} of them mention round 1; "
        f"{matches} match(es), {reached} reached by the round-1 check"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
