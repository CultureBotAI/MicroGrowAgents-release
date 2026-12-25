#!/usr/bin/env python3
# Purpose: probe consumer attribution and symbolic-link ordering in header recovery.
# Inputs: owned #1457 worktree and exact retained Debian archive; outputs: new fixtures/JSON.
# Review issue #1468; date 2026-10-19. No candidate code execution or original edits.
"""Retain bounded negative tests of the package-only header resolver."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import importlib.util
import json
import subprocess
import sys
import tarfile
from pathlib import Path
from typing import Any


def member(name: str, target: str | None = None) -> tarfile.TarInfo:
    result = tarfile.TarInfo(name)
    if target is not None:
        result.type = tarfile.SYMTYPE
        result.linkname = target
    return result


def probe(worktree: Path, deb: Path, output: Path) -> dict[str, Any]:
    """Check a changed consumer and compare an archive path with a local fixture."""
    output.mkdir(parents=True, exist_ok=False)
    helper = worktree / "scripts/adhoc/review_header_symlink_targets_20261019.py"
    sys.path.insert(0, str(helper.parent))
    spec = importlib.util.spec_from_file_location("header_symlink_probe", helper)
    assert spec is not None and spec.loader is not None
    module: Any = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    fixture = output / "fixture"
    (fixture / "usr/include").mkdir(parents=True)
    (fixture / "usr/lib").mkdir(parents=True)
    (fixture / "opt/deep/dir").mkdir(parents=True)
    (fixture / "opt/deep/target.h").write_bytes(b"actual target")
    (fixture / "usr/lib/target.h").write_bytes(b"lexically collapsed target")
    (fixture / "usr/lib/alias").symlink_to("../../opt/deep/dir")
    (fixture / "usr/include/start.h").symlink_to("../lib/alias/../target.h")
    expected = (fixture / "usr/include/start.h").resolve().relative_to(fixture.resolve()).as_posix()
    members = {
        "usr/include/start.h": member("usr/include/start.h", "../lib/alias/../target.h"),
        "usr/lib/alias": member("usr/lib/alias", "../../opt/deep/dir"),
        "opt/deep/target.h": member("opt/deep/target.h"),
        "usr/lib/target.h": member("usr/lib/target.h"),
    }
    try:
        actual, chain = module.resolve(members, "usr/include/start.h")
        resolver = {"expected": expected, "actual": actual, "matches": actual == expected, "chain": chain}
    except ValueError as exc:
        resolver = {"expected": expected, "refused": True, "error": str(exc)}
    base = worktree / "provenance/license_audit/20261019"
    raw = (base / "header-crosswalk/crosswalk.json.gz").read_bytes()
    crosswalk = json.loads(gzip.decompress(raw))
    changed = next(row for row in crosswalk["headers"] if row["status"] == "package-symlink-unresolved")
    original_consumers = changed["consumers"]
    changed["consumers"] = ["invented-consumer-for-review"]
    modified = output / "changed-crosswalk.json.gz"
    modified.write_bytes(gzip.compress(json.dumps(crosswalk).encode(), mtime=0))
    run = subprocess.run(
        [sys.executable, str(helper), "--crosswalk", str(modified), "--receipt",
         str(base / "debian-headers/linux-libc-dev/receipt.json"), "--deb", str(deb),
         "--output", str(output / "consumer-result")],
        capture_output=True, text=True, check=False,
    )
    consumer: dict[str, Any] = {"exit_code": run.returncode, "original_consumers": original_consumers,
                                "mutated_consumers": changed["consumers"], "stdout": run.stdout, "stderr": run.stderr}
    if run.returncode == 0:
        receipt = json.loads((output / "consumer-result/review.json").read_text())
        consumer["reported_consumers"] = next(row["consumers"] for row in receipt["results"] if row["path"] == changed["path"])
    result = {"issue": 1468, "helper_sha256": hashlib.sha256(helper.read_bytes()).hexdigest(),
              "original_crosswalk_sha256": hashlib.sha256(raw).hexdigest(),
              "symlink_parent_ordering": resolver, "consumer_binding": consumer,
              "original_inputs_modified": False}
    (output / "review.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worktree", type=Path, required=True)
    parser.add_argument("--deb", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(probe(args.worktree.resolve(), args.deb.resolve(), args.output.resolve()), sort_keys=True))


if __name__ == "__main__":
    main()
