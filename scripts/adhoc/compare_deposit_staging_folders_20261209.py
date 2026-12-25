"""List the files of old deposit staging folders that have no byte-identical copy in the newer ones.

Purpose: a read-only check before the owner decides whether old staging folders may be deleted. Nothing is removed or changed.
Inputs:  --old DIR (repeatable), --kept DIR (repeatable), --checkout DIR (the development checkout the stages were copied from).
Outputs: --out FILE.tsv with one row per regular file of an old folder (folder as given, path, bytes, sha256, in_kept, in_another_old,
         same_bytes_in_checkout), and a JSON summary on stdout. Symbolic links are left out and not followed. A staged file
         counts as held by the checkout when the path after "repository_files/" is a regular file there (not a link, and not
         inside an old or kept folder) with the same sha256.
Serves:  the owner's question of 2026-12-09 about the staging folders under tmp/handoffs/ (deposit candidate, issue #2054).
Date:    2026-12-09
Changed: 2026-12-10, after the run, for the review in issue #2058. It now stops when a folder is missing or unreadable, when
         two of the --old and --kept folders are the same folder or one contains the other (a file would count as its own
         copy), and when something, a dangling link included, is at the output path. The runs of 2026-12-09 were given
         stage folders and kept folders that were separate; recheck_survivors_of_removed_stages_20261210.py repeats
         their conclusion without relying on this script.
Limits:  a kept file that changes while the scan runs can still be counted as a copy; see issue #2058.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
from collections import defaultdict
from pathlib import Path


def _stop(error: OSError) -> None:
    raise SystemExit(f"cannot read {error.filename}: {error.strerror}")


def separate(roots: list[Path]) -> None:
    """Stop unless every folder exists and no two are the same folder or one inside the other."""
    for root in roots:
        if not root.is_dir():
            raise SystemExit(f"{root} is not a directory")
    real = [Path(os.path.realpath(root)) for root in roots]
    for index, (first, name) in enumerate(zip(real, roots)):
        for second, other in zip(real[index + 1:], roots[index + 1:]):
            if os.path.samefile(first, second):
                raise SystemExit(f"{name} and {other} are the same folder")
            for outer, inner in ((first, second), (second, first)):
                if any(os.path.samefile(parent, outer) for parent in inner.parents):
                    raise SystemExit(f"one of {name} and {other} contains the other")


def files(root: Path) -> list[Path]:
    """Every regular file under ``root``, symbolic links left out. An unreadable folder stops the run."""
    found = []
    for folder, _, names in os.walk(root, onerror=_stop):
        for name in names:
            path = Path(folder) / name
            if path.is_file() and not path.is_symlink():
                found.append(path)
    return sorted(found)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while block := handle.read(1 << 22):
            digest.update(block)
    return digest.hexdigest()


def checkout_holds(checkout: Path, staged: Path, size: int, digest: str, inside: list[Path], seen: dict[Path, str]) -> bool:
    """Whether the checkout holds the staged file's bytes as a regular file of its own at the staged path."""
    parts = staged.parts
    if "repository_files" not in parts:
        return False
    source = checkout.joinpath(*parts[parts.index("repository_files") + 1:])
    if source.is_symlink() or not source.is_file() or source.stat().st_size != size:
        return False
    real = source.resolve()
    if any(root.resolve() in real.parents for root in inside):
        return False
    if source not in seen:
        seen[source] = sha256(source)
    return seen[source] == digest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--old", action="append", type=Path, required=True)
    parser.add_argument("--kept", action="append", type=Path, required=True)
    parser.add_argument("--checkout", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    if os.path.lexists(args.out):
        raise SystemExit(f"{args.out} exists")
    separate([*args.old, *args.kept])
    old = {root: files(root) for root in args.old}
    sizes = {path.stat().st_size for paths in old.values() for path in paths}
    kept: set[str] = set()
    for root in args.kept:
        for path in files(root):
            if path.stat().st_size in sizes:
                kept.add(sha256(path))
    rows = [(root, path, path.stat().st_size, sha256(path)) for root, paths in old.items() for path in paths]
    holders: dict[str, set[Path]] = defaultdict(set)
    for root, _, _, digest in rows:
        holders[digest].add(root)
    summary: dict[str, dict[str, int]] = {}
    with args.out.open("x", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t")
        writer.writerow(["folder", "path", "bytes", "sha256", "in_kept", "in_another_old", "same_bytes_in_checkout"])
        seen: dict[Path, str] = {}
        for root, path, size, digest in rows:
            in_kept, elsewhere = digest in kept, len(holders[digest]) > 1
            held = checkout_holds(args.checkout, path.relative_to(root), size, digest, [*args.old, *args.kept], seen)
            writer.writerow([root, path.relative_to(root), size, digest, in_kept, elsewhere, held])
            entry = summary.setdefault(str(root), {"files": 0, "bytes": 0, "files_not_in_kept": 0, "bytes_not_in_kept": 0,
                                                   "files_only_here": 0, "bytes_only_here": 0,
                                                   "files_in_neither_kept_nor_checkout": 0, "bytes_in_neither_kept_nor_checkout": 0})
            entry["files"] += 1
            entry["bytes"] += size
            if not in_kept and not held:
                entry["files_in_neither_kept_nor_checkout"] += 1
                entry["bytes_in_neither_kept_nor_checkout"] += size
            if not in_kept:
                entry["files_not_in_kept"] += 1
                entry["bytes_not_in_kept"] += size
                if not elsewhere:
                    entry["files_only_here"] += 1
                    entry["bytes_only_here"] += size
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
