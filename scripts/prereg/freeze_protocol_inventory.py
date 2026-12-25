"""Create the file inventory for a new immutable pre-experiment Git tag."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from microgrowagents.analysis.agentic_evidence import digest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", default="agentic-prereg-v1")
    parser.add_argument(
        "--output", type=Path, default=ROOT / "provenance/prereg/protocol_manifest_v1.json"
    )
    args = parser.parse_args()
    tag = subprocess.run(
        ["git", "-C", str(ROOT), "rev-parse", "--verify", "refs/tags/" + args.tag],
        capture_output=True,
    )
    if tag.returncode == 0:
        raise ValueError("the preregistration tag already exists; do not replace its inventory")
    members = {
        ROOT / path
        for path in [
            "uv.lock",
            "pyproject.toml",
            "scripts/ablation/det_md_baseline.py",
            "scripts/provenance/harness_trace_hook.py",
            "scripts/provenance/trace_session.py",
        ]
    }
    for directory in ["src/microgrowagents", "scripts/prereg", "provenance/prereg"]:
        members.update(
            path
            for path in (ROOT / directory).rglob("*")
            if path.is_file()
            and "__pycache__" not in path.parts
            and path.suffix in {".py", ".yaml", ".yml", ".json", ".csv", ".tsv", ".txt", ".md"}
        )
    members.discard(args.output.resolve())
    value = {
        "prereg_id": args.tag,
        "scope": "all shipped Python/schema files, experiment scripts, protocol, prompts, references, evidence, trace code, D0 code, and dependency definitions",
        "files": [
            {
                "path": str(path.relative_to(ROOT)),
                "sha256": digest(path),
                "size_bytes": path.stat().st_size,
            }
            for path in sorted(members)
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        stream.write(json.dumps(value, indent=2, sort_keys=True) + "\n")
    print(
        f"Inventory contains {len(members)} files; commit and tag before any experimental model call"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
