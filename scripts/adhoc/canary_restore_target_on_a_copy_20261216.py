#!/usr/bin/env python3
"""Exercise the replay runner's restore on a scratch copy of a real folder.

Purpose: #2253 replaced the restore in scripts/run_provenance_replay.py. Before that code
         restores a real write target, this runs it on a copy: the copy is damaged the way
         the folder was on 2026-12-15 (files removed, two emptied, one added), restored
         from a second copy, and compared with the source byte for byte.
Inputs:  argv[1]  a real folder to copy (read only)
         argv[2]  an empty or absent scratch directory to work in
Outputs: printed counts; exit 1 if the restored copy differs from the source or a
         staging folder is left behind. The source folder is never written.
Serves:  #2253. Date: 2026-12-16.
Usage:   uv run python scripts/adhoc/canary_restore_target_on_a_copy_20261216.py <folder> <scratch>
"""

from __future__ import annotations

import filecmp
import importlib.util
from pathlib import Path
import shutil
import sys


def _same(left: Path, right: Path) -> bool:
    comparison = filecmp.dircmp(left, right)
    if comparison.left_only or comparison.right_only or comparison.funny_files:
        return False
    _, mismatch, errors = filecmp.cmpfiles(left, right, comparison.common_files, shallow=False)
    return not mismatch and not errors and all(
        _same(left / name, right / name) for name in comparison.common_dirs
    )


def main() -> int:
    source, scratch = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    if scratch.exists() and any(scratch.iterdir()):
        print(f"refusing: {scratch} is not empty")
        return 2
    spec = importlib.util.spec_from_file_location(
        "run_provenance_replay", Path(__file__).resolve().parents[1] / "run_provenance_replay.py")
    assert spec is not None and spec.loader is not None
    harness = importlib.util.module_from_spec(spec)
    sys.modules["run_provenance_replay"] = harness
    spec.loader.exec_module(harness)

    target, backup = scratch / "work" / source.name, scratch / "backup" / source.name
    shutil.copytree(source, target)
    shutil.copytree(source, backup)
    files = sorted(p for p in target.rglob("*") if p.is_file())
    for path in files[:8]:
        path.unlink()
    for path in files[8:10]:
        path.write_bytes(b"")
    (target / "stray.txt").write_text("stray\n")
    print(f"{len(files)} files; damaged copy: 8 removed, {len(files[8:10])} emptied, 1 added")
    harness.restore_target(target, backup)
    left_behind = sorted(p.name for p in target.parent.iterdir() if p.name != source.name)
    same = _same(source, target)
    print(f"restored copy equals the source: {same}; left beside it: {left_behind}")
    print(f"space the step would need: {harness.required_free_bytes([target]) // 2**20} MiB; "
          f"free here: {harness.free_bytes(scratch) // 2**20} MiB")
    return 0 if same and not left_behind else 1


if __name__ == "__main__":
    raise SystemExit(main())
