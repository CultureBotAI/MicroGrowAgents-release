#!/usr/bin/env python3
"""Count private locators in a built public clean tree, by class, without printing matches.

Purpose: owner decision on #1602 (2026-11-17). Redact home-directory paths and Drive
identifiers before the release commit, review email addresses, keep links to the private
repository (with a README note). This script finds the files that still carry each class,
so the redaction can be checked against a built tree rather than the working tree.

Input:  --tree DIR      a tree written by build_public_clean_tree_20261116.py
        --classes ...  optional subset of the classes below
Output: JSON on stdout: per class, the file count, occurrence count and sorted paths.
        Matched text is never printed (repository content policy).
Serves: #1602. Date: 2026-11-17.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys

#: Tags of the public repository; its first is v1.3.0 (#1603). The release steps add later ones here,
#: in scripts/adhoc/check_outside_links_20261225.py and in tests/test_repository_addresses_2362.py.
PUBLIC_TAGS = ("v1.3.0",)
CLASSES = {
    # Also the dash-encoded form of Claude project directories, -Users-<name>- (#1737).
    "home_path": re.compile(r"/(?:Users|home)/[A-Za-z0-9._-]+(?![A-Za-z0-9._-])|-(?:Users|home)-[A-Za-z0-9._]+(?=[-/\"'\s]|$)"),
    "email": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    # Any Drive/Docs/Sheets URL, or any bare token shaped like a Drive id: it starts with 1,
    # has 25 to 50 URL-safe characters with upper and lower case and a digit, and is not
    # part of a file name or a longer token (widened after the review of #1636).
    "drive_locator": re.compile(
        r"(?:drive\.google\.com|docs\.google\.com)/\S+|"
        # Not preceded by a word character, '.' or '-'; may end a sentence (#1728). An ID in a URL
        # path counts too; shared-drive IDs (0A…, 19 characters) are counted as well (#1730).
        r"(?<![\w.-])(?=1[A-Za-z0-9_-]{24,49}(?![\w-]))"
        r"(?=[A-Za-z0-9_-]*[0-9])(?=[A-Za-z0-9_-]*[A-Z])(?=[A-Za-z0-9_-]*[a-z])1[A-Za-z0-9_-]{24,49}(?![\w-])(?!\.\w)|"
        r"(?<![\w-])0A[A-Za-z0-9_-]{17}(?![\w-])"
    ),
    # The development repository is `MicroGrowAgents-dev` since the name swap (#2362). A file whose
    # bytes are recorded keeps the old form of an issue, pull-request or commit link; it counts too.
    # A release tag of the public repository, PUBLIC_TAGS, is a public address and does not (#2367).
    "private_repo_link": re.compile(
        r"github\.com/CultureBotAI/MicroGrowAgents-dev(?![-\w])"
        r"|github\.com/CultureBotAI/MicroGrowAgents/(?:(?:issues|pull)/\d|commit/|compare/|actions/"
        rf"|releases/tag/(?!(?:{'|'.join(map(re.escape, PUBLIC_TAGS))})(?![\w.-])))"
    ),
}
# Addresses that are placeholders, not people.
PLACEHOLDER_EMAIL = re.compile(r"@(?:example\.(?:com|org|invalid)|users\.noreply\.github\.com|localhost)\b")


def scan(tree: Path) -> dict[str, dict[str, object]]:
    """Count each class per file; text files only, the release manifest excluded."""
    found: dict[str, dict[str, int]] = {name: {} for name in CLASSES}
    for path in sorted(tree.rglob("*")):
        if not path.is_file() or path.is_symlink() or path.name == "RELEASE_MANIFEST.json":
            continue
        if ".git" in path.relative_to(tree).parts:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        relative = path.relative_to(tree).as_posix()
        for name, pattern in CLASSES.items():
            matches = pattern.findall(text)
            if name == "email":
                matches = [m for m in matches if not PLACEHOLDER_EMAIL.search(m)]
            if matches:
                found[name][relative] = len(matches)
    return {
        name: {"files": len(per_file), "occurrences": sum(per_file.values()), "paths": per_file}
        for name, per_file in found.items()
    }


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--tree", type=Path, required=True)
    parser.add_argument("--classes", nargs="*", default=list(CLASSES))
    args = parser.parse_args(argv)
    report = scan(args.tree)
    json.dump({name: report[name] for name in args.classes}, sys.stdout, indent=2, sort_keys=True)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
