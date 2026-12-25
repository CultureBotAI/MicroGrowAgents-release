#!/usr/bin/env python3
"""Fail when tracked prose points a reader into a retracted output directory (#723).

`outputs/` is gitignored in its entirety, so the marker file that says a directory was
retracted lives only on the machine that produced it. A reader of a fresh clone following
a pointer from the README has no way to learn that the directory behind it was retracted
-- and the retraction markers in this repository are good practice defeated by exactly
that asymmetry. `provenance/retracted_outputs.yaml` is the tracked copy of the fact; this
gate enforces it.

What it checks
--------------
1. **Every citation carries its caveat** (any checkout). A tracked markdown file that
   names a registered directory must carry a caveat word in the same block -- the
   contiguous run of non-blank lines around the citation, which is how a reader meets it.
   A pointer without one is the defect #723 describes.
2. **The registry is not stale** (only where `outputs/` exists). Every directory on disk
   carrying a marker file must be registered, so a new retraction cannot appear without
   the tracked record gaining it.
3. **Installed retractions retain their markers.** In each registered directory present
   locally, every registered marker must be there. Uninstalled historical directories
   are reported as unavailable, rather than required by an unrelated new analysis.
4. **Replacements are real.** Each `superseded_by` directory must itself be unretracted,
   and must be cited somewhere in tracked prose -- a correction nobody is pointed at is
   not a correction.

Checks 2 and 3 are skipped, loudly, where `outputs/` is absent; 1 and 4 run everywhere,
which is what makes this a CI gate rather than a local convenience.

Usage::

    uv run python scripts/check_advertised_outputs.py
    uv run python scripts/check_advertised_outputs.py --quiet
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
REGISTRY = REPO_ROOT / "provenance" / "retracted_outputs.yaml"
OUTPUTS = REPO_ROOT / "outputs"

#: Directories whose markdown is scanned. `outputs/` itself is excluded: the marker files
#: live there and naturally name their own directory.
# Tracked prose only: `prompts/` left git in #1528, so scanning it would read files a clone lacks.
PROSE_ROOTS = ("README.md", "STATUS.md", "NEXT_TASKS.md", "REPRODUCIBILITY.md", "CLAUDE.md", "AGENTS.md", "docs")
MARKER_RE = re.compile(r"^(RETIRED|RETRACTED|SUPERSEDED)", re.I)


@dataclass(frozen=True)
class Entry:
    directory: str
    markers: tuple[str, ...]
    scope: str
    reason: str
    superseded_by: str


@dataclass(frozen=True)
class Problem:
    path: str
    line: int
    detail: str


def load_registry(path: Path = REGISTRY) -> tuple[list[Entry], tuple[str, ...]]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    entries = []
    for raw in data["retracted"]:
        missing = [k for k in ("directory", "markers", "scope", "reason", "superseded_by") if not raw.get(k)]
        if missing:
            raise SystemExit(f"{path.name}: entry {raw.get('directory', '?')} lacks {missing}")
        if raw["scope"] not in ("whole", "joint_growth_nd"):
            raise SystemExit(f"{path.name}: {raw['directory']} has scope {raw['scope']!r}")
        entries.append(
            Entry(raw["directory"], tuple(raw["markers"]), raw["scope"], raw["reason"], raw["superseded_by"])
        )
    return entries, tuple(data["caveat_markers"])


def prose_files(repo: Path = REPO_ROOT) -> list[Path]:
    out: list[Path] = []
    for name in PROSE_ROOTS:
        p = repo / name
        if p.is_dir():
            out.extend(sorted(q for q in p.rglob("*.md") if "ATTIC" not in q.parts))
        elif p.exists():
            out.append(p)
    return out


def blocks(text: str) -> list[tuple[int, str]]:
    """``(1-based first line, block text)`` for each run of non-blank lines.

    A reader meets a citation inside its paragraph, table row or bullet, so that is the
    unit a caveat has to be visible in. Blank lines separate blocks; nothing else does --
    except that a RUN of heading-only blocks is joined to the next non-heading block,
    because a heading and the text under it are one unit to a reader and a caveat in the
    text is visible from the heading. Without that, a heading naming the path is a block of
    its own that no caveat can ever reach; and without the "run" part, `## A` followed by
    `### outputs/x` would consume each other and leave the text unreachable (#810).
    """
    raw: list[tuple[int, str]] = []
    buf: list[str] = []
    start = 0
    for i, line in enumerate(text.splitlines(), 1):
        if line.strip():
            if not buf:
                start = i
            buf.append(line)
        elif buf:
            raw.append((start, "\n".join(buf)))
            buf = []
    if buf:
        raw.append((start, "\n".join(buf)))

    out: list[tuple[int, str]] = []
    pending: list[tuple[int, str]] = []
    for first, block in raw:
        if all(ln.lstrip().startswith("#") for ln in block.splitlines()):
            pending.append((first, block))  # a RUN of headings, #810
            continue
        if pending:
            out.append((pending[0][0], "\n".join(b for _, b in pending) + "\n" + block))
            pending = []
            continue
        out.append((first, block))
    out.extend(pending)  # trailing heading(s) with nothing under them
    return out


def uncaveated_citations(entries: Iterable[Entry], caveats: tuple[str, ...], repo: Path = REPO_ROOT) -> list[Problem]:
    problems: list[Problem] = []
    for path in prose_files(repo):
        text = path.read_text(encoding="utf-8")
        rel = path.relative_to(repo).as_posix()
        for first, block in blocks(text):
            for e in entries:
                # `outputs/x` must not match `outputs/x_samewell`: the replacement
                # directories are named by extending the retracted one's name.
                if not re.search(rf"{re.escape(e.directory)}(?![\w-])", block):
                    continue
                if any(c in block for c in caveats):
                    continue
                offset = next(
                    (n for n, ln in enumerate(block.splitlines()) if re.search(rf"{re.escape(e.directory)}(?![\w-])", ln)),
                    0,
                )
                problems.append(
                    Problem(rel, first + offset, f"cites {e.directory} (retracted: {e.scope}) with no caveat in the block")
                )
    return problems


def registry_vs_disk(entries: list[Entry], repo: Path = REPO_ROOT) -> tuple[list[str], bool]:
    """``(problems, checked)`` -- empty and False where `outputs/` is absent.

    Both halves read the SAME tree (#812): the directory scan and the marker-existence
    check used to disagree whenever the caller passed anything but the repository's own.
    """
    outputs = repo / "outputs"
    if not outputs.is_dir():
        return [], False
    problems: list[str] = []
    registered = {e.directory for e in entries}
    on_disk = {
        f"outputs/{d.name}"
        for d in sorted(outputs.iterdir())
        if d.is_dir() and any(MARKER_RE.match(f.name) for f in d.iterdir() if f.is_file())
    }
    for d in sorted(on_disk - registered):
        problems.append(f"{d} carries a retraction marker on disk but is not in {REGISTRY.name}")
    for e in entries:
        directory = repo / e.directory
        if not directory.exists() and not directory.is_symlink():
            continue
        for m in e.markers:
            if not (repo / e.directory / m).exists():
                problems.append(f"{e.directory}: registry names marker {m}, which is not on disk")
    return problems, True


def replacement_problems(entries: list[Entry], repo: Path = REPO_ROOT) -> list[str]:
    problems: list[str] = []
    retracted = {e.directory for e in entries}
    cited = "\n".join(p.read_text(encoding="utf-8") for p in prose_files(repo))
    for e in entries:
        if e.superseded_by in retracted:
            problems.append(f"{e.directory}: superseded_by {e.superseded_by}, which is itself retracted")
        if not re.search(rf"{re.escape(e.superseded_by)}(?![\w-])", cited):
            problems.append(f"{e.directory}: superseded_by {e.superseded_by}, which no tracked prose cites")
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--quiet", action="store_true", help="print only on failure")
    args = ap.parse_args(argv)

    entries, caveats = load_registry()
    citations = uncaveated_citations(entries, caveats)
    disk, disk_checked = registry_vs_disk(entries)
    replacements = replacement_problems(entries)

    if citations:
        print("\nCITATIONS INTO RETRACTED OUTPUT DIRECTORIES, with no caveat in the block:\n", file=sys.stderr)
        for p in citations:
            print(f"  {p.path}:{p.line}\n    {p.detail}", file=sys.stderr)
        print(
            "\n  Add the caveat the reader needs, or repoint at the superseding directory.\n"
            f"  Scope and replacement per directory: {REGISTRY.relative_to(REPO_ROOT)}",
            file=sys.stderr,
        )
    for problem in disk + replacements:
        print(f"  {problem}", file=sys.stderr)
    if citations or disk or replacements:
        return 1

    if not args.quiet:
        n_files = len(prose_files())
        print(f"  Scanned {n_files} tracked markdown files against {len(entries)} retracted output directories.")
        present = [e for e in entries if (REPO_ROOT / e.directory).exists() or (REPO_ROOT / e.directory).is_symlink()]
        unavailable = sorted(e.directory for e in entries if e not in present)
        print(
            "  Registry vs disk: "
            + (f"checked present directories ({sum(len(e.markers) for e in present)} marker file(s)); "
               "scanned for unregistered markers." if disk_checked
               else "NOT CHECKED — outputs/ is absent on this checkout (the citation and replacement checks still ran).")
        )
        if unavailable:
            print("  Registered output directories unavailable locally: " + ", ".join(unavailable))
        print("\n  Every citation of a retracted output directory carries a caveat; every replacement is real.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
