#!/usr/bin/env python3
"""Predict the private-strings scan's result for the members the next candidate adds.

Purpose: before staging the 2026-12-01 candidate, run the stage scan's own per-member reader
(``scan_stage_members_for_private_strings_20261128.scan_member``) on each file the candidate
adds or replaces, so that the reviewed list of hits can be written and reviewed before the
stage exists (advice of 2026-12-01). The scan's rules are the stage scan's; nothing is
re-implemented here.

Input:  --root DIR (the development checkout that holds the files), then the files' paths
        relative to it.
Output: JSON on stdout: per file, its size, the hits and the tallies of what was not counted,
        as kinds, rules, counts and distinct counts. Matched text is never written.
Serves: the next dated candidate (deposit #1411; #1817). Date: 2026-12-01 (UTC).
"""

from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import scan_stage_members_for_private_strings_20261128 as scan  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    """Print the per-member prediction; exit 1 if a file cannot be read whole."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("paths", nargs="+")
    args = parser.parse_args(argv)
    report: dict[str, object] = {}
    unread = 0
    for relative in args.paths:
        path = args.root / relative
        try:
            result = scan.scan_member(path)
        except (OSError, ValueError, EOFError, zipfile.BadZipFile) as error:
            report[relative] = {"error": type(error).__name__}
            unread += 1
            continue
        report[relative] = {
            "size_bytes": result["size"],
            "hits": scan.counts(result["hits"]),
            "not_counted": scan.tallies(result["not_counted"]),
            "read_whole": result["read_whole"],
        }
        unread += 0 if result["read_whole"] else 1
        print(f"read {relative}", file=sys.stderr)
    print(json.dumps(report, indent=1, sort_keys=True))
    return 1 if unread else 0


if __name__ == "__main__":
    sys.exit(main())
