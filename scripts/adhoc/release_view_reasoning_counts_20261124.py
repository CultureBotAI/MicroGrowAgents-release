#!/usr/bin/env python3
"""Count the reasoning-trace records in a directory of round manifests.

Purpose: the counts behind #1781: what a public
    reader gets when the released reasoning-trace builder is run over the deposit copies
    of the round manifests.
Inputs:  MANIFEST_DIR holding round{0,1,2}_manifest.yaml (the deposit copies under
    data/provenance/deposit_views/2026-11-22/). Read-only.
Outputs: JSON on stdout with per-round and total counts. Identifiers and counts only;
    no claim text.
Serves:  #1781, #1784. Date: 2026-11-24.

Run it with the environment of the tree under test, e.g. from a built public tree:
    uv run python <this file> data/provenance/deposit_views/2026-11-22
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from microgrowagents.analysis import reasoning_trace as rt


#: The value the generic coding-agent record carries where no model was recorded.
NO_MODEL = "not recorded per-session"


def language_model_steps(manifest_dir: Path) -> dict[str, dict[str, str]]:
    """Reasoning steps with a LANGUAGE_MODEL agent, and the model value that agent carries."""
    import yaml

    found: dict[str, dict[str, str]] = {}
    for number in (0, 1, 2):
        manifest = yaml.safe_load((manifest_dir / f"round{number}_manifest.yaml").read_text())
        agents = {agent.get("agent_id"): agent for agent in manifest.get("agents", [])}
        hits: dict[str, str] = {}
        for activity in manifest.get("activities", []):
            if activity.get("determinism") not in rt.REASONING_DETERMINISM:
                continue
            for agent_id in activity.get("was_associated_with") or []:
                agent = agents.get(agent_id, {})
                if agent.get("agent_type") == "LANGUAGE_MODEL":
                    hits[activity["activity_id"]] = str(agent.get("model_id"))
                    break
        found[f"round{number}"] = hits
    return found


def main() -> int:
    manifest_dir = Path(sys.argv[1])
    trace = rt.build_reasoning_trace_from_dir([0, 1, 2], manifest_dir)
    document = rt.render_json(trace, rt.summarize(trace))
    rounds = []
    totals = {"claims": 0, "generative_steps": 0, "steps_with_inferred_model": 0}
    for entry in document["rounds"]:
        steps = entry.get("generative_steps", [])
        claims = entry.get("claims", [])
        # 2026-11-27 (#1822, m9): since #1781 the rendered `model_id` shows the model from
        # either place; the retrospective slot has its own field. Read that field when the
        # module provides it, so this key keeps meaning "the slot names a model".
        with_model = [step["activity_id"] for step in steps
                      if step.get("inferred_model_id" if "inferred_model_id" in step else "model_id")]
        rounds.append({"round": entry.get("round_id"), "claims": len(claims),
                       "generative_steps": [step["activity_id"] for step in steps],
                       "steps_with_inferred_model": with_model,
                       "claim_ids": [claim.get("claim_id") for claim in claims]})
        totals["claims"] += len(claims)
        totals["generative_steps"] += len(steps)
        totals["steps_with_inferred_model"] += len(with_model)
    overall = {key: value for key, value in document["summary"]["overall"].items()
               if not isinstance(value, (list, dict))}
    by_agent = language_model_steps(manifest_dir)
    inferred = {step for entry in rounds for step in entry["steps_with_inferred_model"]}
    specific = {step for hits in by_agent.values() for step, model in hits.items()
                if model not in (NO_MODEL, "None", "")}
    print(json.dumps({"rounds": rounds, "totals": totals, "summary_overall": overall,
                      "steps_with_language_model_agent": by_agent,
                      "steps_whose_agent_names_a_specific_model": sorted(specific),
                      "steps_with_a_specific_model_from_either_source":
                          sorted(inferred | specific)},
                     indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
