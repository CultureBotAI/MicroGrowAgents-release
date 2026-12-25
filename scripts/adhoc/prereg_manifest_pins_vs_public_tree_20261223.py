#!/usr/bin/env python3
"""List which files pinned by the plan manifests a built public tree carries unchanged.

Purpose: answer, read-only, a question of the manuscript's record-gap review (2026-12-23): for
each protocol manifest of the registered evaluation plans, which pinned members the public code
release carries with the pinned sha256, which it carries with other bytes, and which it does not
carry. The counts were first taken on 2026-12-01 (``manuscript_b5_identifier_release_map_20261201.py``);
this script names the files, so that a list can stand behind the counts. For a changed member it
also says whether the tree's bytes are those of the development repository at the commit (the
file was edited after the plan was frozen) or differ from them (the build rewrote it).
It writes nothing and touches no network.

Inputs: --commit (full SHA of the commit the tree was built from; manifests are read there),
        --tree (a public tree built from that commit), --repository (default: this checkout),
        --manifest (repeatable; default: the four protocol manifests).
Output: JSON on stdout.
Serves: the manuscript session's release questions of 2026-12-23 (question 3, item 3); #83.
Date: 2026-12-23.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess

MANIFESTS = (
    "provenance/prereg/protocol_manifest_codex_units_v1_1.json",
    "provenance/prereg/protocol_manifest_claude_units_v1.json",
    "provenance/prereg/protocol_manifest_claude_faults_opus_v1.json",
    "provenance/prereg/protocol_manifest_claude_faults_fable_v1.json",
)


def git_blob(repository: Path, commit: str, path: str) -> bytes | None:
    done = subprocess.run(
        ["git", "-C", str(repository), "show", f"{commit}:{path}"], capture_output=True, check=False
    )
    return done.stdout if done.returncode == 0 else None


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--repository", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--commit", required=True)
    parser.add_argument("--tree", type=Path, required=True)
    parser.add_argument("--manifest", action="append")
    args = parser.parse_args(argv)

    report: dict = {"commit": args.commit, "manifests": {}}
    for manifest in args.manifest or MANIFESTS:
        blob = git_blob(args.repository, args.commit, manifest)
        if blob is None:
            report["manifests"][manifest] = {"error": "absent at the commit"}
            continue
        in_tree = args.tree / manifest
        document = json.loads(blob)
        unchanged: list[str] = []
        changed: list[dict] = []
        absent: list[dict] = []
        for member in document["files"]:
            path, pinned = member["path"], member["sha256"]
            target = args.tree / path
            repo_bytes = git_blob(args.repository, args.commit, path)
            if not target.is_file():
                absent.append({"path": path, "tracked_at_commit": repo_bytes is not None})
                continue
            got = sha256(target.read_bytes())
            if got == pinned:
                unchanged.append(path)
            else:
                changed.append(
                    {
                        "path": path,
                        "tree_bytes_equal_repository": repo_bytes is not None and sha256(repo_bytes) == got,
                    }
                )
        report["manifests"][manifest] = {
            "manifest_in_tree": in_tree.is_file(),
            "manifest_sha256": sha256(blob),
            "members": len(document["files"]),
            "unchanged": len(unchanged),
            "changed": len(changed),
            "absent": len(absent),
            "changed_paths": changed,
            "absent_paths": absent,
        }
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
