#!/usr/bin/env python3
"""Show, masked, the address-shaped byte runs the private-strings scan leaves out of a file.

Purpose: the stage scan of the 2026-12-01 candidate tallies six address-shaped runs of bytes
outside readable text (rule ``unreadable_context``) in each of the 590 nm run's three model
objects (#1852). Its reviewed list admits an entry only if it was read in place and holds no
person's name or address. This script finds the same runs with the scan's own patterns and
context rule (``scan_stage_members_for_private_strings_20261128``) and prints each in the
scan's masked form (the local part's length and the last two labels of the domain) with the
share of printable bytes around it, so a reviewer can judge them without the text.

Input:  the files' paths. They are read as bytes; a pickle is never loaded.
Output: one line per run on stdout; matched text is never printed.
Serves: #1852 (deposit #1411; #1817). Date: 2026-12-01 (UTC).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import scan_stage_members_for_private_strings_20261128 as scan  # noqa: E402


def runs(data: bytes) -> list[tuple[str, float]]:
    """The masked form and the printable share of context of each run the scan leaves out."""
    found = []
    index = data.find(b"@")
    while index != -1:
        local = scan._LOCAL.search(data, max(0, index - scan.LEFT), index)
        domain = scan._DOMAIN.match(data, index + 1, index + 1 + scan.RIGHT)
        if local and domain:
            around = (
                data[max(0, local.start() - scan.CONTEXT) : local.start()]
                + data[domain.end() : domain.end() + scan.CONTEXT]
            )
            share = sum(byte in scan._PRINTABLE for byte in around) / max(1, len(around))
            if around and share < scan.READABLE:
                value = local.group() + b"@" + domain.group()
                found.append((scan.masked("address", value), share))
        index = data.find(b"@", index + 1)
    return found


def main(argv: list[str] | None = None) -> int:
    """Print the masked runs of each file."""
    for name in argv if argv is not None else sys.argv[1:]:
        found = runs(Path(name).read_bytes())
        print(f"{Path(name).name}: {len(found)} run(s)")
        for form, share in found:
            print(f"  {form}  (printable around it: {share:.0%})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
