#!/usr/bin/env python3
"""Run the tests of the member scan against mutants of it, one at a time.

Purpose: the review of #1826 (#1827, m9) found that 23 of 66 mutants of the first scanner
    passed its tests, 17 of them in the direction of missing a string. This script applies
    each mutation below to a copy of the scanner, runs the scanner's tests on that copy and
    reports which mutants the tests kill. Each mutant is a text replacement that must apply
    exactly once. The tests that read the tracked reviewed list or the scanner's own source
    are left out of the copy's run (they test files, not behaviour).
Inputs:  the scanner and its tests in this checkout (read only).
Output:  one line per mutant on stdout (killed or survived) and a total. Exit 1 if any
    mutant survives. Copies are made under a new temporary directory, removed at the end.
Serves:  #1827 (#1817). Date: 2026-11-29.
"""

from __future__ import annotations

from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
SCANNER = Path("scripts/adhoc/scan_stage_members_for_private_strings_20261128.py")
TESTS = Path("tests/test_scripts/test_scan_stage_members_for_private_strings_20261128.py")
LEFT_OUT = ("test_the_tracked_reviewed_list_is_complete_and_holds_no_matched_text",
            "test_the_scanner_and_its_tests_hold_no_string_the_scan_reports")

#: (what the mutant does, text to replace, replacement).
MUTANTS: tuple[tuple[str, str, str], ...] = (
    ("smaller windows 32/64", "LEFT, RIGHT = 128, 512", "LEFT, RIGHT = 32, 64"),
    ("smaller windows 16/32", "LEFT, RIGHT = 128, 512", "LEFT, RIGHT = 16, 32"),
    ("readable threshold one half", "CONTEXT, READABLE = 24, 0.75", "CONTEXT, READABLE = 24, 0.5"),
    ("tab and line breaks not readable", "{0x00, 0x09, 0x0A, 0x0D}", "{0x00}"),
    ("NUL not readable", "{0x00, 0x09, 0x0A, 0x0D}", "{0x09, 0x0A, 0x0D}"),
    ("a web address runs over white space", 'ftp)://[^\\s\\"\'<>()\\[\\]]*\\Z', 'ftp)://[^\\"\'<>()\\[\\]]*\\Z'),
    ("a web address ends at a line end", 'ftp)://[^\\s\\"\'<>()\\[\\]]*\\Z', 'ftp)://[^\\s\\"\'<>()\\[\\]]*$'),
    ("a local part ends at a line end", '[A-Za-z0-9._%+-]*\\Z")', '[A-Za-z0-9._%+-]*$")'),
    ("no web-address rule", "    if anchor in SLASH_ROOTS and _WEB_TOKEN.search", "    if False and _WEB_TOKEN.search"),
    ("no readable rule", "        if around and sum(", "        if False and sum("),
    ("streams read to 64 KiB only", "        data = stream.read(chunk)\n",
     "        data = stream.read(chunk) if total < 65536 else b\"\"\n"),
    ("gzip comment not read", "for flag in (0x08, 0x10):", "for flag in (0x08,):"),
    ("gzip extra field not skipped", "        out.append(head[at + 2:at + 2 + size])\n        at += 2 + size\n",
     "        out.append(head[at + 2:at + 2 + size])\n"),
    ("archive comment not read", "for piece in [*pieces, archive.comment]:", "for piece in [*pieces]:"),
    ("properties part not searched for paths", "            found, dropped, _ = scan_stream(io.BytesIO(data), chunk)\n            fields",
     "            found, dropped = {}, {}\n            fields"),
    ("any bracketed field is redacted", '_REDACTED = re.compile(rb"\\[redacted-[a-z0-9-]+\\]")', '_REDACTED = re.compile(rb"\\[.*\\]")'),
    ("no dashed home anchor", 'DASHED_ROOTS = (b"-Users-", b"-home-")', 'DASHED_ROOTS = (b"-Users-",)'),
    ("no wide anchors", "ANCHORS = (b\"@\", *SLASH_ROOTS, *DASHED_ROOTS, *WINDOWS_ROOTS, *(anchor for _, anchor in WIDE_ROOTS))",
     "ANCHORS = (b\"@\", *SLASH_ROOTS, *DASHED_ROOTS, *WINDOWS_ROOTS)"),
    ("letter case kept everywhere", "haystack = buffer if anchor in CASED else lowered", "haystack = buffer"),
    ("pieces of one label overwrite", "setdefault(found_kind, []).extend(values)", "__setitem__(found_kind, list(values))"),
    ("totals not compared", "    equal = sizes == listed and sum(sizes.values())", "    equal = sizes == listed or sum(sizes.values())"),
    ("member sizes not compared", "    equal = sizes == listed and sum(", "    equal = True and sum("),
    ("read-whole not required", "and not errors and not not_whole and not differing", "and not errors and not differing"),
    ("trailer size not compared", "size % 2**32 == expected if group == \"gzip\" else size == expected", "True"),
    ("unreadable member not recorded", "            errors[member] = type(error).__name__\n", ""),
    ("part names shown as they are", '    return f"(part {number})" if found or dropped else name', "    return name"),
    ("whole domain shown", "'.'.join(labels[-2:])", "'.'.join(labels)"),
    ("full stage path shown", '"stage": "/".join(args.stage.resolve().parts[-2:])', '"stage": str(args.stage.resolve())'),
    ("candidate of the list not compared", '        if reviewed.get("candidate_id") != candidate.get("candidate_id"):',
     "        if False:"),
    ("member count of the list not compared", '        if reviewed.get("members_scanned") != len(staged):', "        if False:"),
    ("what was left out not compared", "    differing += differences(left_out,", "    _ = (left_out,"),
    ("placeholder counted as a name", "    if name == USER_PLACEHOLDER:\n", "    if False:\n"),
)


def run(mutated: str, work: Path) -> bool:
    """True if the tests fail on the mutated scanner (the mutant is killed)."""
    (work / SCANNER).write_text(mutated)
    selection = " and ".join(f"not {name}" for name in LEFT_OUT)
    result = subprocess.run(
        [sys.executable, "-m", "pytest", str(work / TESTS), "-q", "-x", "-p", "no:cacheprovider", "-k", selection],
        cwd=work, capture_output=True, text=True, check=False)
    return result.returncode != 0


def main() -> int:
    original = (ROOT / SCANNER).read_text()
    survived = 0
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        for path in (SCANNER, TESTS):
            (work / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / path, work / path)
        if run(original, work):
            print("the tests fail on the unchanged scanner; nothing to compare")
            return 1
        for what, old, new in MUTANTS:
            if original.count(old) != 1:
                print(f"NOT APPLIED  {what}")
                survived += 1
                continue
            killed = run(original.replace(old, new), work)
            survived += not killed
            print(f"{'killed  ' if killed else 'SURVIVED'}  {what}")
    print(f"{len(MUTANTS) - survived} of {len(MUTANTS)} mutants killed")
    return 0 if survived == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
