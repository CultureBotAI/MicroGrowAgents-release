#!/usr/bin/env python3
"""Fail when a tracked markdown file links to a relative target or an anchor that does not exist.

Added after the 2026-07-31 document move broke eight links and passed every existing gate.
Anchors are checked by GitHub's rule; `just check-docs` checks the built site's (#2325).
See `microgrowagents.analysis.markdown_links` for what is and is not checked.

Scans git-tracked `.md` files, so it never walks `data/`, `outputs/`, `.venv/` or vendored
trees, and needs no exclusion list to maintain.

It needs a Git checkout of this repository: Git lists the tracked files and supplies the
tracked `.gitignore` rules that make a link into `data/` absent by policy rather than broken
(#1867). Exit status:

- 0: every relative link and anchor resolves, or is a recorded pre-existing break;
- 1: new broken links, broken anchors (which have no baseline), or baseline entries that now resolve (an unexpected error exits 1 too);
- 2: the check cannot run here: no Git checkout of this repository, no tracked Markdown file,
  a named file that does not exist (#1872), or no importable markdown-it-py, which reads the
  pages (#2329); argparse's usage errors exit 2 as well.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from microgrowagents.analysis.markdown_links import (  # noqa: E402
    check_anchors,
    check_file,
    git_toplevel_problem,
)


#: Exit status when the check cannot run here; see the module docstring for 0 and 1.
CANNOT_RUN = 2

#: Where a reader of an unpacked archive learns how to make a Git checkout.
HOW_TO = 'docs/GETTING_STARTED.md, "After unpacking an archive: make a Git checkout"'


def tracked_markdown() -> list[Path]:
    """Git-tracked `.md` files, as absolute paths."""
    out = subprocess.run(["git", "-C", str(REPO), "ls-files", "*.md"],
                         capture_output=True, text=True, check=True).stdout
    return [REPO / line for line in out.splitlines() if line]


def named_markdown(paths: list[Path]) -> list[Path]:
    """Named files as absolute paths that keep their own names (#1872).

    Only the directories are resolved, so a symlinked file is reported under its own path,
    as in the default mode and as `check_file` promises (#1541, #1545).
    """
    return [path.absolute().parent.resolve() / path.name for path in paths]


#: Links that were already broken when this gate was written; see the file's own header.
BASELINE = REPO / "docs/known_broken_links.txt"


def load_baseline() -> set[str]:
    if not BASELINE.exists():
        return set()
    return {ln.strip() for ln in BASELINE.read_text().splitlines()
            if ln.strip() and not ln.startswith("#")}


def key(source: Path, target: str) -> str:
    return f"{source.relative_to(REPO).as_posix()} -> {target}"


def main() -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "Check markdown links.").splitlines()[0])
    ap.add_argument("paths", nargs="*", type=Path,
                    help="markdown files to check (default: all git-tracked .md)")
    ap.add_argument("--ignore-baseline", action="store_true",
                    help="report pre-existing breaks too (issue #107)")
    args = ap.parse_args()

    problem = git_toplevel_problem(REPO)
    if problem:
        print("check-links needs a Git checkout of this repository: Git lists the tracked "
              "Markdown files and supplies the tracked .gitignore rules it applies.\n"
              f"  {REPO} is not one: {problem}\n"
              f"  In a tree unpacked from an archive, make one first; see {HOW_TO}.",
              file=sys.stderr)
        return CANNOT_RUN

    try:
        import markdown_it  # noqa: F401
    except ImportError as exc:
        # Not declared in pyproject.toml until the lock file may change (#2329): say what to do.
        print("check-links needs markdown-it-py to read the pages, and cannot import it here: "
              f"{exc}\n  The development environment installs it: run `just install`.",
              file=sys.stderr)
        return CANNOT_RUN

    if args.paths:
        # Absolute, so that a relative name reports its broken links instead of failing in
        # `key` (#1867); a name that does not exist is refused, not counted as checked (#1872).
        files = named_markdown(args.paths)
        missing = [str(name) for name, path in zip(args.paths, files) if not path.exists()]
        if missing:
            print(f"check-links: no such file: {', '.join(missing)}", file=sys.stderr)
            return CANNOT_RUN
    else:
        try:
            files = tracked_markdown()
        except subprocess.CalledProcessError as exc:
            print(f"check-links: git ls-files failed: {(exc.stderr or '').strip()}",
                  file=sys.stderr)
            return CANNOT_RUN
        if not files:
            # A fresh `git init` without `git add`, or a stray GIT_DIR (#1872).
            print("check-links: Git lists no tracked Markdown file in this checkout; was "
                  f"`git add` run? A check of nothing would pass. See {HOW_TO}.",
                  file=sys.stderr)
            return CANNOT_RUN
    broken = [b for f in files if f.exists() for b in check_file(f, REPO)]
    anchors = [a for f in files if f.exists() for a in check_anchors(f, REPO)]
    baseline = set() if args.ignore_baseline else load_baseline()

    fresh = [b for b in broken if key(b.source, b.target) not in baseline]
    print(f"Checked relative links and anchors in {len(files)} markdown files"
          f"{f', ignoring {len(baseline)} known-broken' if baseline else ''}.\n")

    for b in [*fresh, *anchors]:
        print(f"  {b.render()}\n")

    # A baseline nobody prunes silently stops being a record of anything. If a listed link
    # now resolves, the entry must go, or the file drifts into permanent permission.
    stale = sorted(baseline - {key(b.source, b.target) for b in broken}) if not args.paths else []
    for s in stale:
        print(f"  FIXED, but still listed in {BASELINE.name}: {s}")

    if not fresh and not anchors and not stale:
        print("  Every relative link and anchor resolves, or is a recorded pre-existing break.")
        return 0
    if fresh:
        print(f"  {len(fresh)} NEW broken link(s). Fix the target, or make it an "
              "external URL. Do not add it to the baseline.")
    if anchors:
        print(f"  {len(anchors)} broken anchor(s). Under docs/ the built site must give the heading the "
              "same anchor, so reword a heading with '&' or a spaced dash before linking to it.")
    if stale:
        print(f"  {len(stale)} baseline entr(y/ies) now resolve — delete them from "
              f"{BASELINE.name}.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
