#!/usr/bin/env python3
"""List each private locator in a built clean tree with its line, the identifier masked (#1602).

Purpose: triage for the targeted redaction of 2026-11-20 (owner decision on #1602): which
Drive locators, service-account addresses and home paths are working configuration, which
are prose, and which sit in hash-pinned records. Matches are printed MASKED (first four
characters and the length), so the inventory itself carries no identifier.

Input:  --tree, a built public clean tree (scripts/adhoc/build_public_clean_tree_20261116.py);
        --classes, any of drive_locator, service_account, home_path.
Output: TSV on stdout: class, path, line, masked match, the line with every match masked
        (truncated to 160 characters).
Serves: #1602. Date: 2026-11-20.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

PATTERNS = {
    "drive_locator": re.compile(
        r"(?:drive\.google\.com|docs\.google\.com)/\S+|"
        # Not preceded by a word character, '.' or '-'; may end a sentence (#1728). An ID in a URL
        # path counts too; shared-drive IDs (0A…, 19 characters) are counted as well (#1730).
        r"(?<![\w.-])(?=1[A-Za-z0-9_-]{24,49}(?![\w-]))"
        r"(?=[A-Za-z0-9_-]*[0-9])(?=[A-Za-z0-9_-]*[A-Z])(?=[A-Za-z0-9_-]*[a-z])1[A-Za-z0-9_-]{24,49}(?![\w-])(?!\.\w)|"
        r"(?<![\w-])0A[A-Za-z0-9_-]{17}(?![\w-])"
    ),
    "service_account": re.compile(r"[A-Za-z0-9._-]+@[A-Za-z0-9-]+\.iam\.gserviceaccount\.com"),
    "home_path": re.compile(r"/(?:Users|home)/[A-Za-z0-9._-]+(?![A-Za-z0-9._-])|-(?:Users|home)-[A-Za-z0-9._]+(?=[-/\"'\s]|$)"),
}


def mask(token: str) -> str:
    """Keep four characters and the length; never the identifier itself."""
    return f"{token[:4]}…[{len(token)}]"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tree", type=Path, required=True)
    parser.add_argument("--classes", nargs="*", default=list(PATTERNS))
    args = parser.parse_args()
    out = sys.stdout
    for path in sorted(p for p in args.tree.rglob("*") if p.is_file() and not p.is_symlink()):
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except (UnicodeDecodeError, OSError):
            continue
        rel = path.relative_to(args.tree).as_posix()
        for number, line in enumerate(lines, 1):
            for name in args.classes:
                pattern = PATTERNS[name]
                for match in pattern.finditer(line):
                    shown = pattern.sub(lambda m: mask(m.group(0)), line).strip()[:160]
                    out.write(f"{name}\t{rel}\t{number}\t{mask(match.group(0))}\t{shown}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
