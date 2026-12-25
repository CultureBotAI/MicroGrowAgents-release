#!/usr/bin/env python3
"""Measure what withholding the private Drive IDs would touch in a built clean tree (#1602).

Purpose: owner decision of 2026-11-20 on #1602 ("Withhold"): the Drive files named only by
the private download configurations are link-readable (#135), so the public tree must not
carry their IDs. Before changing the builder, this measures the effect on one built tree:
which shipped files contain a withheld ID, how many occurrences, and whether any of those
files is pinned by its SHA-256 elsewhere in the tree (rewriting a pinned file breaks the pin).
IDs are never printed; files are reported by path and count only.

Input:  --tree, a built public clean tree; --sources, the files whose Drive-ID-shaped tokens
        are private; --public, the manifests whose IDs stay public.
Output: JSON on stdout: withheld_id_count, files {path: occurrences}, pinned {path: [pinning
        files]}.
Serves: #1602. Date: 2026-11-21.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

DRIVE_ID = re.compile(
    r"(?<![\w./-])(?=1[A-Za-z0-9_-]{24,49}(?![\w.-]))"
    r"(?=[A-Za-z0-9_-]*[0-9])(?=[A-Za-z0-9_-]*[A-Z])(?=[A-Za-z0-9_-]*[a-z])1[A-Za-z0-9_-]{24,49}(?![\w.-])"
)


def tokens(path: Path) -> set[str]:
    return set(DRIVE_ID.findall(path.read_text(encoding="utf-8")))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tree", type=Path, required=True)
    parser.add_argument("--sources", nargs="+", required=True)
    parser.add_argument("--public", nargs="+", required=True)
    args = parser.parse_args()
    public = set().union(*(tokens(args.tree / p) for p in args.public))
    withheld = set().union(*(tokens(args.tree / p) for p in args.sources)) - public
    files: dict[str, int] = {}
    texts: dict[str, str] = {}
    for path in sorted(p for p in args.tree.rglob("*") if p.is_file() and not p.is_symlink()):
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        rel = path.relative_to(args.tree).as_posix()
        texts[rel] = text
        count = sum(1 for m in DRIVE_ID.finditer(text) if m.group(0) in withheld)
        if count:
            files[rel] = count
    pinned: dict[str, list[str]] = {}
    for rel in files:
        digest = hashlib.sha256((args.tree / rel).read_bytes()).hexdigest()
        holders = sorted(other for other, text in texts.items() if other != rel and digest in text)
        if holders:
            pinned[rel] = holders
    json.dump(
        {"withheld_id_count": len(withheld), "files": files, "pinned": pinned}, sys.stdout, indent=2
    )
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
