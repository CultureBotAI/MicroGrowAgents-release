#!/usr/bin/env python3
"""Search a checkout for a record of the arsenazo assay's bench procedure values.

Purpose: a comment on #2030 says that no record in the repository holds the acidification and
centrifugation values of the assay procedure. This is the search behind that statement. It
lists every text file that names the assay and counts how many of them hold each value, in
any of the spellings below. It reads the files itself and looks at no ignore file, so files
that git ignores are included. A file or directory it cannot read stops it with an error: a
search that could not look is not reported as a search that found nothing.

Inputs: ``--root``, a checkout (default: this one). Left out: the directories .git, .venv and
node_modules at any depth, the scratch directories tmp and .temp at the root, symbolic links,
notebooks, PDFs and .jsonl files, files over 3 MB, and files with a NUL byte (binary).
Outputs: one count per value on standard output; with ``--list-out`` the list of files that
name the assay, one path per line relative to the root; with ``--show`` the lines that hold
one of the named values.

Spellings searched, for each value: any white space (also none, also a no-break space)
between number and unit; µ, μ or u, and "microliter"; "N" as well as "M" for the acid, in the
orders "0.5 M HCl" and "HCl (0.5 M)"; "x g", "× g", "g" and "rcf" for the centrifugation,
with or without a thousands separator; "min" and "minutes". A number is not matched inside a
longer number, so 120 min is not 20 min and 0.5 M is not 5 M.

Serves: #2030 and #2053. Date: 2026-12-08.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
SKIPPED_ANYWHERE = {".git", ".venv", "node_modules"}
SKIPPED_AT_ROOT = {"tmp", ".temp"}
SKIPPED_SUFFIXES = {".ipynb", ".pdf", ".jsonl"}
LARGEST = 3 * 1024 * 1024
ASSAY = re.compile(r"arsenazo", re.IGNORECASE)

_N = r"(?<![\d.,])"            # not inside a longer number
_UL = r"\s*(?:[µμu]l\b|microlit)"
_ACID = r"\s*(?:m|n|mol/l)\b"
VALUES: dict[str, re.Pattern[str]] = {
    name: re.compile(pattern, re.IGNORECASE)
    for name, pattern in {
        "0.5 M HCl": rf"{_N}0\.5{_ACID}\s*HCl|HCl\s*\(?\s*{_N}0\.5{_ACID}",
        "5 M HCl": rf"{_N}5{_ACID}\s*HCl|HCl\s*\(?\s*{_N}5{_ACID}",
        "12 µL": rf"{_N}12{_UL}",
        "120 µL": rf"{_N}120{_UL}",
        "10 µL": rf"{_N}10{_UL}",
        "2.5 µL": rf"{_N}2\.5{_UL}",
        "200 rpm": rf"{_N}200\s*rpm\b",
        "4,000 x g": rf"{_N}4[,\s]?000\s*(?:[×x*]\s*g\b|g\b|rcf\b)",
        "20 min": rf"{_N}20\s*min",
    }.items()
}


def _text(path: Path) -> str | None:
    """The file's text, or None for a binary file. An unreadable file stops the search."""
    try:
        data = path.read_bytes()
    except OSError as error:
        raise SystemExit(f"{path} could not be read ({error.strerror}); the search is not complete") from error
    return None if b"\x00" in data else data.decode("utf-8", errors="replace")


def files_naming_the_assay(root: Path) -> list[Path]:
    """Every text file under ``root`` that names the assay, in path order."""
    if not root.is_dir():
        raise SystemExit(f"{root} is not a directory")

    def unreadable(error: OSError) -> None:
        raise SystemExit(f"{error.filename} could not be read ({error.strerror}); the search is not complete") from error

    found: list[Path] = []
    for folder, directories, names in os.walk(root, onerror=unreadable):
        at_root = Path(folder) == root
        directories[:] = sorted(name for name in directories
                                if name not in SKIPPED_ANYWHERE and not (at_root and name in SKIPPED_AT_ROOT))
        for name in sorted(names):
            path = Path(folder) / name
            if path.is_symlink() or not path.is_file() or path.suffix.lower() in SKIPPED_SUFFIXES:
                continue
            if path.stat().st_size > LARGEST:
                continue
            text = _text(path)
            if text is not None and ASSAY.search(text):
                found.append(path)
    return sorted(found)


def count_values(files: list[Path]) -> dict[str, int]:
    """For each value, the number of the files that hold it."""
    counts = dict.fromkeys(VALUES, 0)
    for path in files:
        text = _text(path) or ""
        for name, pattern in VALUES.items():
            counts[name] += bool(pattern.search(text))
    return counts


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--list-out", type=Path, help="write the list of files here (relative to the current directory)")
    parser.add_argument("--show", nargs="*", default=[], metavar="VALUE", help="print the lines that hold these values")
    args = parser.parse_args(argv)
    unknown = [name for name in args.show if name not in VALUES]
    if unknown:
        raise SystemExit(f"not a searched value: {unknown}; choose from {list(VALUES)}")
    list_out = args.list_out.resolve() if args.list_out else None
    root = args.root.resolve()

    files = files_naming_the_assay(root)
    print(f"text files that name the assay: {len(files)}")
    for name, count in count_values(files).items():
        print(f"{name} : {count} files")
    for name in args.show:
        for path in files:
            for number, line in enumerate((_text(path) or "").splitlines(), start=1):
                if VALUES[name].search(line):
                    print(f"[{name}] {path.relative_to(root).as_posix()}:{number}: {line.strip()[:220]}")
    if list_out:
        list_out.write_text("".join(f"{path.relative_to(root).as_posix()}\n" for path in files), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
