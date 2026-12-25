#!/usr/bin/env python3
"""Copy the local files the provenance manifests describe into this worktree (#1411).

Purpose: a manifest build hashes local files that git ignores, and a worktree does not have them.
    This copies them from the main checkout, so the build runs at the worktree's commit and
    writes nothing in the main checkout. On APFS the copies are clones and take no space.
Inputs:  --records, a folder with earlier manifests of record (they name the files);
         --data-root, the checkout that holds the files; --target, the worktree.
Outputs: the copies, at the same paths, and printed counts. A file that exists already is kept. Exit 1
         if a file is absent, or if a kept file that git does not track differs from its source (#1915).
Serves:  the deposit candidate of 2026-12-04 (#1411). Date: 2026-12-04.
"""

from __future__ import annotations

import argparse
import filecmp
import json
import subprocess
from pathlib import Path

import yaml

ROUNDS = ("round0_manifest.yaml", "round1_manifest.yaml", "round2_manifest.yaml")
#: Read by the builder, and named by no manifest entity.
ALSO = ("data/provenance/replay_results.json",)


def named_files(records: Path) -> list[str]:
    """Every path an entity of the earlier manifests has, and the builder's own inputs."""
    paths = set(ALSO)
    for name in ROUNDS:
        manifest = yaml.safe_load((records / name).read_text(encoding="utf-8"))
        paths |= {str(entity["path"]) for entity in manifest["entities"] if entity.get("path")}
    return sorted(paths)


def main() -> int:
    """Copy what is missing."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--records", type=Path, required=True)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--target", type=Path, required=True)
    args = parser.parse_args()
    counts = {"copied": 0, "kept": 0, "absent": 0, "different": 0}
    paths = named_files(args.records)
    listed = subprocess.run(["git", "ls-files", "--", *paths], cwd=args.target, check=True, capture_output=True, text=True)
    tracked = set(listed.stdout.splitlines())
    for path in paths:
        source, target = args.data_root / path, args.target / path
        if path in tracked:
            counts["kept"] += 1
        elif not source.is_file():
            counts["absent"] += 1
            print(f"absent in the data root: {path}")
        elif target.exists():
            same = filecmp.cmp(source, target, shallow=False)
            counts["kept" if same else "different"] += 1
            if not same:
                print(f"differs from the data root: {path}")
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(["cp", "-c", "-p", str(source), str(target)], check=True)
            counts["copied"] += 1
    print(json.dumps(counts))
    return 1 if counts["absent"] or counts["different"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
