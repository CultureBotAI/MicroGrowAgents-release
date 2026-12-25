"""Freeze manifest-named historical inputs and recover the two extant prompt versions.

Large inputs stay local. Their bundle inventories and prompt digests are the
tracked preregistration records. Missing prompts are never described as recovered.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from microgrowagents.analysis.agentic_evidence import digest, freeze_files

ACTIVITIES = [
    "act:r0_mp_plus_design",
    "act:r1_v13_agentic",
    "act:r1_interpretation",
    "act:r2_interpretation",
    "act:r2_v16_recommendation",
]


def main() -> int:
    import yaml

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, default=ROOT / "outputs/agentic_program_v1/historical_inputs"
    )
    args = parser.parse_args()
    specs = []
    for round_number in range(3):
        manifest = yaml.safe_load(
            (ROOT / f"data/provenance/round{round_number}_manifest.yaml").read_text()
        )
        entities = {entity["entity_id"]: entity for entity in manifest["entities"]}
        for activity in manifest["activities"]:
            if activity["activity_id"] not in ACTIVITIES:
                continue
            activity_id = activity["activity_id"]
            key = activity_id.removeprefix("act:")
            files = {}
            inputs = []
            for entity_id in activity["used"]:
                entity = entities[entity_id]
                source = ROOT / entity["path"]
                if not source.is_file() or digest(source) != entity["sha256"]:
                    raise ValueError(f"manifest input missing or changed: {entity_id}")
                files[entity["path"]] = source
                inputs.append(
                    {
                        "entity_id": entity_id,
                        "path": entity["path"],
                        "sha256": entity["sha256"],
                        "role": "manifest_used",
                    }
                )
            if key == "r1_v13_agentic":
                # These extra inputs are explicitly named inside the historical
                # decision artifact but omitted from its manifest's used list.
                historical = yaml.safe_load(
                    (
                        ROOT
                        / "data/designs/MP_plus/MP_plus_v13_agentic/recommendations_v13_agentic.yaml"
                    ).read_text()
                )
                for item in historical["metadata"]["provenance"]["data_sources"]:
                    name = item.get("path")
                    if (
                        name
                        and (ROOT / name).is_file()
                        and name not in files
                        and "experimental" in item.get("source_type", "")
                    ):
                        files[name] = ROOT / name
                        inputs.append(
                            {
                                "path": name,
                                "sha256": digest(ROOT / name),
                                "role": "historical_artifact_data_source",
                            }
                        )
            destination = args.output / key
            freeze_files(
                files,
                destination,
                metadata={"activity_id": activity_id, "round_id": f"round{round_number}"},
            )
            prompt_path = ROOT / f"provenance/prereg/prompts/{key}_v1.txt"
            if key == "r0_mp_plus_design":
                source = ROOT / "data/designs/MP_plus/MP_plus_v1/prompt.md"
                prompt = source.read_bytes()
                fidelity = "RECOVERED_ARCHIVED_PROMPT; current manifest-pinned ingredient table, not a claim of recovered January input bytes"
                prompt_source = str(source.relative_to(ROOT))
            elif key == "r1_v13_agentic":
                source_ref = "011575a:.claude/prompts/SUGGEST_ADDITIONAL_INGREDIENTS__EXPERIMENTAL_ANALYSIS__ME_AM1_v13.md"
                prompt = subprocess.run(
                    ["git", "show", source_ref], cwd=ROOT, capture_output=True, check=True
                ).stdout
                fidelity = "RECOVERED_PRE_RUN_GIT_PROMPT; regenerated embedding substitute and artifact-named extra experimental inputs explicitly pinned"
                prompt_source = source_ref
            else:
                prompt = prompt_path.read_bytes()
                fidelity = (
                    "RECONSTRUCTED_PROMPT; original prompt and historical model trace unavailable"
                )
                prompt_source = (
                    "new fixed reconstruction, requires author acceptance before execution"
                )
            if key in {"r0_mp_plus_design", "r1_v13_agentic"}:
                prompt_path.write_bytes(prompt)
            specs.append(
                {
                    "activity_id": activity_id,
                    "key": key,
                    "round_id": f"round{round_number}",
                    "prompt": str(prompt_path.relative_to(ROOT)),
                    "prompt_sha256": hashlib.sha256(prompt).hexdigest(),
                    "prompt_source": prompt_source,
                    "fidelity": fidelity,
                    "requires_reconstruction_acceptance": fidelity.startswith("RECONSTRUCTED"),
                    "bundle": str(destination.relative_to(ROOT)),
                    "input_manifest_sha256": digest(destination / "MANIFEST.json"),
                    "inputs": inputs,
                    "comparison_reference": f"provenance/prereg/references/{key}_v1.json",
                }
            )
    output = ROOT / "provenance/prereg/historical_activities_v1.json"
    if output.exists():
        raise FileExistsError(f"refusing to replace existing activity freeze: {output}")
    output.write_text(
        json.dumps({"schema_version": 1, "activities": specs}, indent=2, sort_keys=True) + "\n"
    )
    print(f"Frozen {len(specs)} activity input bundles")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
