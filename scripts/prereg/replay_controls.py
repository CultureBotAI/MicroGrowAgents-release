"""Recompute only the registered deterministic control artifact; never call a model."""

from __future__ import annotations

import argparse
from pathlib import Path

from score_program import ROOT, deterministic_proposals, read_json, write_json
from microgrowagents.analysis.agentic_evidence import verify_bundle
from microgrowagents.analysis.agentic_results import score_proposal


def main() -> int:
    import yaml

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    config = yaml.safe_load((ROOT / "provenance/prereg/agentic_prereg_v1.yaml").read_text())
    paths = config["paths"]
    bundle = ROOT / paths["evidence"]
    if problems := verify_bundle(bundle):
        raise ValueError("invalid evidence: " + "; ".join(problems))
    rules = yaml.safe_load((ROOT / paths["d1_rules"]).read_text())
    reference = read_json(ROOT / paths["reference"])
    sensitivity = read_json(ROOT / "provenance/prereg/response_surface_reference_v1.json")
    reference["indices"].update(
        {key: row["normalized_contributions"] for key, row in sensitivity["endpoints"].items()}
    )
    controls = deterministic_proposals(bundle, rules, reference)
    for value in controls.values():
        value["score"] = score_proposal(
            value["proposal"], reference, config["exclusions"], rules["molar_masses"]
        )
    write_json(args.output, controls)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
