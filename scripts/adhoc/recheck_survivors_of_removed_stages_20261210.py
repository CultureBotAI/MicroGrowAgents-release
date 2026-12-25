"""After two deposit stages were removed: check that every file they held still has a byte-identical copy on disk today.

Purpose: a review of the removal's gates (issue #2058) showed they could have passed falsely in cases the run did not
         rule out (a kept folder that contains the old one, an unreadable subtree, a survivor that changed during the scan,
         copies never verified at their destination). This recheck does not trust those gates. It takes only the sha256 and
         size they recorded for each removed file and looks for a file that exists now with those bytes. Read-only.
Inputs:  --gate FILE.tsv (repeatable; the gate tables written before removal; FILE.tsv:N reads only the first N rows, for the
         table whose folder column does not tell its four folders apart), --removed DIR (repeatable; must be absent),
         --kept DIR (repeatable; folders searched for copies), --checkout DIR, --search-root DIR (repeatable; scanned, .git
         included, for symbolic links that pass through a removed folder).
Outputs: --out FILE.tsv with one row per removed file (gate, path, bytes, sha256, where the surviving copy is, its kind), and a
         JSON summary on stdout. Exit status 1 when a file has no surviving copy or a link passes through a removed folder.
         A copy counts only if it is a regular file, not a link, whose real path lies outside every removed folder, and
         whose size and modification time did not change while it was hashed.
Serves:  pull request #2056 and its review, issue #2058.
Date:    2026-12-10
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import sys
from collections import defaultdict
from pathlib import Path


def fail(error: OSError) -> None:
    raise error


def inside(path: str, folder: str) -> bool:
    """Whether ``path`` is ``folder`` or lies under it; compared without regard to case, as this filesystem does."""
    path, folder = os.path.normpath(path).casefold(), os.path.normpath(folder).casefold()
    return path == folder or path.startswith(folder + os.sep)


def steady_sha256(path: str) -> str | None:
    """The file's sha256, or None when its size or modification time changed while it was read."""
    with open(path, "rb") as handle:
        before = os.fstat(handle.fileno())
        digest = hashlib.sha256()
        while block := handle.read(1 << 22):
            digest.update(block)
        after = os.fstat(handle.fileno())
    now = os.lstat(path)
    same = (before.st_size, before.st_mtime_ns) == (after.st_size, after.st_mtime_ns) == (now.st_size, now.st_mtime_ns)
    return digest.hexdigest() if same and (before.st_dev, before.st_ino) == (now.st_dev, now.st_ino) else None


def regular_files(root: str, removed: list[str]) -> dict[int, list[str]]:
    """Regular files under ``root`` by size: no links, and none whose real path lies in a removed folder."""
    if not os.path.isdir(root):
        raise SystemExit(f"{root} is not a directory")
    found: dict[int, list[str]] = defaultdict(list)
    for folder, _, names in os.walk(root, onerror=fail):
        for name in names:
            path = os.path.join(folder, name)
            status = os.lstat(path)
            if os.path.isfile(path) and not os.path.islink(path) and not any(inside(os.path.realpath(path), gone) for gone in removed):
                found[status.st_size].append(path)
    return found


def links_through(roots: list[str], removed: list[str]) -> tuple[int, list[str]]:
    """Symbolic links under ``roots`` any hop of which passes through a removed folder."""
    scanned, hits = 0, []
    for root in roots:
        if not os.path.isdir(root):
            raise SystemExit(f"{root} is not a directory")
        for folder, folders, names in os.walk(root, onerror=fail):
            for name in [*folders, *names]:
                path = os.path.join(folder, name)
                if not os.path.islink(path):
                    continue
                scanned += 1
                hop, hops = path, 0
                while os.path.islink(hop) and hops < 40:
                    hop = os.path.normpath(os.path.join(os.path.dirname(hop), os.readlink(hop)))
                    hops += 1
                    if any(inside(hop, gone) or inside(os.path.realpath(os.path.dirname(hop)), gone) for gone in removed):
                        hits.append(path)
                        break
    return scanned, hits


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--gate", action="append", required=True)
    parser.add_argument("--removed", action="append", required=True)
    parser.add_argument("--kept", action="append", required=True)
    parser.add_argument("--checkout", required=True)
    parser.add_argument("--search-root", action="append", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    removed = [os.path.abspath(path) for path in args.removed]
    for path in removed:
        if os.path.lexists(path):
            raise SystemExit(f"{path} still exists; this recheck is for folders that were removed")
    wanted = []
    for entry in args.gate:
        name, _, first = entry.partition(".tsv:")
        table = name + ".tsv" if first else entry
        with open(table, encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle, delimiter="\t"))
        wanted += [(os.path.basename(table), row) for row in (rows[:int(first)] if first else rows)]
    kept: dict[int, list[str]] = defaultdict(list)
    for root in args.kept:
        for size, paths in regular_files(os.path.abspath(root), removed).items():
            kept[size] += paths
    hashed: dict[str, str | None] = {}

    def digest_of(path: str) -> str | None:
        if path not in hashed:
            hashed[path] = steady_sha256(path)
        return hashed[path]

    missing = 0
    kinds: dict[str, int] = defaultdict(int)
    with args.out.open("x", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t", lineterminator="\n")
        writer.writerow(["gate", "path", "bytes", "sha256", "surviving_copy", "kind"])
        for gate, row in wanted:
            size, parts = int(row["bytes"]), Path(row["path"]).parts
            survivor, kind = "", "NONE"
            if "repository_files" in parts:
                source = os.path.join(os.path.abspath(args.checkout), *parts[parts.index("repository_files") + 1:])
                real = os.path.realpath(source)
                own = not os.path.islink(source) and os.path.isfile(source) and inside(real, os.path.realpath(args.checkout)) \
                    and not any(inside(real, os.path.realpath(root)) for root in args.kept) and not any(inside(real, gone) for gone in removed)
                if own and os.lstat(source).st_size == size and digest_of(source) == row["sha256"]:
                    survivor, kind = source, "checkout file at the same path"
            if not survivor:
                for path in kept.get(size, []):
                    if digest_of(path) == row["sha256"]:
                        survivor, kind = path, "file in a kept folder"
                        break
            missing += not survivor
            kinds[kind] += 1
            writer.writerow([gate, row["path"], size, row["sha256"], survivor, kind])
    scanned, hits = links_through([os.path.abspath(root) for root in args.search_root], removed)
    print(json.dumps({"removed_files_checked": len(wanted), "by_kind_of_surviving_copy": dict(kinds), "without_a_surviving_copy": missing,
                      "symbolic_links_scanned": scanned, "links_that_pass_through_a_removed_folder": hits}, indent=1))
    return 1 if missing or hits else 0


if __name__ == "__main__":
    sys.exit(main())
