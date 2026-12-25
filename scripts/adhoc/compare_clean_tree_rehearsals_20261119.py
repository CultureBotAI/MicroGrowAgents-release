#!/usr/bin/env python3
"""Compare two clean-tree rehearsals: files added, changed and removed, and new private locators.

Purpose: release work package 7 (#1652). A pull request that adds files to the public release
should change the clean tree by exactly those files and introduce no private locator. This
script compares the ``RELEASE_MANIFEST.json`` of a rehearsal built from the pull request's head
with one built from its base, and runs the #1636 locator scan on both trees.

Inputs (read only): ``--base`` and ``--head``, two trees written by
``scripts/adhoc/build_public_clean_tree_20261116.py build``; ``--expect-kept`` paths that must be
in the head tree. Output: JSON on stdout with the totals and ``tree_sha256`` of both trees, the
added, changed and removed paths, the kept-path check and, per locator class, the file counts and
the paths that appear only in the head tree. Matched text is never printed. Exit 1 if a kept path
is missing or the head tree adds a locator path.

Serves: release work package 7 (#1652). Date: 2026-11-19.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path
import sys
from typing import Any

SCANNER = Path(__file__).resolve().parent / "scan_clean_tree_private_locators_20261117.py"


def _scan(tree: Path) -> dict[str, dict[str, Any]]:
    """Run the #1636 locator scan on one tree."""
    spec = importlib.util.spec_from_file_location("locator_scan", SCANNER)
    if spec is None or spec.loader is None:
        raise SystemExit(f"cannot load {SCANNER.name}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    result: dict[str, dict[str, Any]] = module.scan(tree)
    return result


def _entries(tree: Path) -> tuple[dict[str, Any], dict[str, str]]:
    """Return the manifest and a path -> canonical-entry map."""
    manifest = json.loads((tree / "RELEASE_MANIFEST.json").read_text(encoding="utf-8"))
    return manifest, {e["path"]: json.dumps(e, sort_keys=True) for e in manifest["files"]}


def compare(base: Path, head: Path, expect_kept: list[str]) -> dict[str, Any]:
    """Compare the two rehearsals."""
    base_manifest, base_files = _entries(base)
    head_manifest, head_files = _entries(head)
    base_scan, head_scan = _scan(base), _scan(head)
    return {
        "base": {k: base_manifest[k] for k in ("source_commit", "totals", "tree_sha256")},
        "head": {k: head_manifest[k] for k in ("source_commit", "totals", "tree_sha256")},
        "added": sorted(set(head_files) - set(base_files)),
        "changed": sorted(p for p in head_files if p in base_files and head_files[p] != base_files[p]),
        "removed": sorted(set(base_files) - set(head_files)),
        "kept": {path: path in head_files for path in expect_kept},
        "locators": {
            name: {
                "base_files": base_scan[name]["files"],
                "head_files": head_scan[name]["files"],
                "new_paths": sorted(set(head_scan[name]["paths"]) - set(base_scan[name]["paths"])),
            }
            for name in head_scan
        },
    }


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--head", type=Path, required=True)
    parser.add_argument("--expect-kept", nargs="*", default=[])
    args = parser.parse_args(argv)
    report = compare(args.base, args.head, args.expect_kept)
    json.dump(report, sys.stdout, indent=2, sort_keys=True)
    sys.stdout.write("\n")
    failed = not all(report["kept"].values()) or any(v["new_paths"] for v in report["locators"].values())
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
