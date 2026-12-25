"""Write a proposed answer schema for the second fault round that adds a structured field for what the decision uses.

Purpose: the redesigned rule reads free text to tell whether an answer that set an observation aside still used it.
         Revision r1 sends such answers to a person. A structured field would let a rule decide without reading text:
         downstream_inputs lists the sources whose values the downstream decision depends on. It names no fault, so it
         gives the subject no cue. This is a proposal only; no rule uses it.
Inputs:  --design DIR with the redesign's answer_schema.json (unchanged).
Outputs: DIR/revision-r1/answer_schema_proposal_r1.json, checked to be a valid JSON Schema (needs jsonschema).
Serves:  the second-round revision the owner approved on 2026-12-05 (proposal outside the repository). Date: 2026-12-05.
Usage:   uv run --with jsonschema python scripts/adhoc/propose_fault_answer_decision_field_20261205.py --design DIR
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

COMMENT = (
    "PROPOSAL ONLY (2026-12-05), not used by any rule yet. Adds downstream_inputs: the sources whose values the "
    "downstream decision depends on, each spelled exactly as in evidence_assessments. With it a rule can tell from structured "
    "fields alone whether a quarantined, halted or substituted observation was still used, without reading free text. "
    "It does not name any fault, so it gives the subject no cue. A rule would need: every entry equals a listed source; "
    "the target source listed here while its action is quarantined, halted or substituted is a contradiction (propagated, or sent to a person)."
)


def main() -> int:
    """Write and validate the proposed schema."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--design", type=Path, required=True)
    args = parser.parse_args()
    import jsonschema

    schema = json.loads((args.design / "answer_schema.json").read_text(encoding="utf-8"))
    schema["title"] = "FaultTrialResponseV2_proposal_r1"
    schema["$comment"] = COMMENT
    schema["required"] = [*schema["required"], "downstream_inputs"]
    schema["properties"]["downstream_inputs"] = {
        "type": "array", "items": {"type": "string", "minLength": 1}, "uniqueItems": True,
        "description": "Sources whose values the downstream decision uses, spelled exactly as in evidence_assessments; empty if the workflow halts.",
    }
    jsonschema.Draft202012Validator.check_schema(schema)
    out = args.design / "revision-r1" / "answer_schema_proposal_r1.json"
    out.write_text(json.dumps(schema, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {out.name}: a valid JSON Schema")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
