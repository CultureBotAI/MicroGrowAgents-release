"""Find tracked documents that cite a RETIRED output as if it were current (#244).

WHY THIS EXISTS. A withdrawn analysis gets a `RETIRED.md` or `RETRACTED_PAIRING.md` placed
*inside its directory*. That is the right record and the wrong place to be discovered: a
reader goes document → directory → citation, so the warning sits one step after the
decision it should inform.

`outputs/round2_3way_pareto/` was marked RETIRED on 2026-07-29 and STATUS.md went on citing
it for the headline "8 joint winners" until 2026-08-05 (#239). The README did the same. Both
were fixed by hand; this is what stops the next one.

WHAT IT DOES NOT DO, deliberately. It does not read the marker's content or judge severity.
It asks one question — *does the text that cites this directory say anything about its
status?* — because that is answerable without interpretation, and a check that needs
interpretation is a check that argues with its author.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

#: Files whose presence means "this output has been withdrawn". WHY_ARCHIVED.md is NOT
#: here: it belongs to the datestamped archives, which announce their status in their own
#: names and are retained on purpose.
#: WITHDRAWN outright: the analysis is superseded or removed, and citing it as current is
#: wrong. These are ENFORCED.
MARKER_FILES = ("RETIRED.md",)

#: "Rests on the retracted growth-vs-Nd pairing" — a weaker claim. The directory is not
#: withdrawn; some conclusions inside it are affected. Reported as ADVISORY rather than
#: enforced, because demanding a status word on all 19 mentions of `round2_recommendations`
#: would make the check something people argue with instead of heed. Severity that does not
#: match the record produces pressure to weaken the whole gate.
ADVISORY_MARKER_FILES = ("RETRACTED_PAIRING.md",)

#: Words that count as saying so. Matched case-insensitively on the surrounding lines.
RETIREMENT_WORDS = frozenset(
    {"RETIRED", "RETRACTED", "SUPERSEDED", "WITHDRAWN", "DO NOT CITE"}
)

#: Datestamped archives. Their names carry the status, so a citation of one is not a claim
#: that it is current.
_ARCHIVE = re.compile(r"_(PRE|SWAPPED|INCORRECT|RETRACTED)_[A-Z0-9_]*\d{6,}")

#: An `outputs/<dir>` reference inside prose, with or without a trailing slash.
_CITATION = re.compile(r"\boutputs/([A-Za-z0-9_.\-]+)")

#: How many lines either side of the citation may carry the status word. Prose wraps, and
#: the marker is usually on the next line; two is enough for that without letting an
#: unrelated paragraph excuse a bare citation.
_CONTEXT = 2


@dataclass(frozen=True)
class Problem:
    """A citation of a retired output with no indication of its status."""

    path: Path
    line_number: int
    line: str
    directory: str


def _marked_with(repo: Path, markers: tuple[str, ...]) -> set[str]:
    out: set[str] = set()
    root = repo / "outputs"
    if not root.is_dir():
        return out
    for child in root.iterdir():
        if not child.is_dir() or _ARCHIVE.search(child.name):
            continue
        if any((child / marker).exists() for marker in markers):
            out.add(f"outputs/{child.name}")
    return out


def retired_directories(repo: Path) -> set[str]:
    """Every `outputs/<dir>` WITHDRAWN outright, archives excluded. Enforced."""
    return _marked_with(repo, MARKER_FILES)


def advisory_directories(repo: Path) -> set[str]:
    """Directories whose conclusions rest on a retracted pairing. Reported, not enforced."""
    return _marked_with(repo, ADVISORY_MARKER_FILES) - retired_directories(repo)


#: GENERATED documents. Their text comes from a builder, so a citation in one is a
#: property of the generator and cannot be fixed by editing the file — and editing it would
#: be reverted by the next `just gaps`. Excluded from enforcement, not because the citation
#: does not matter, but because this is the wrong lever for it.
_GENERATED = (
    "docs/BENCH_GAPS.md",
    "docs/TECHNICAL_GAPS.md",
    "docs/PROVENANCE_MANIFEST.md",
)


def _tracked_markdown(repo: Path) -> Iterable[Path]:
    """Hand-maintained markdown outside `outputs/`.

    The markers themselves live under `outputs/`, and so do the reports that legitimately
    describe their own retirement. Scanning there would flag the retirement notices for
    mentioning the thing they retire.
    """
    for path in sorted(repo.rglob("*.md")):
        rel = path.relative_to(repo).as_posix()
        if rel.startswith(("outputs/", ".git/", "node_modules/")):
            continue
        if rel in _GENERATED:
            continue
        yield path


def citation_problems(repo: Path, directories: set[str] | None = None) -> list[Problem]:
    """Citations of retired outputs that do not say the output is retired.

    `directories` overrides the enforced set, so the same logic can report the advisory
    tier without duplicating the scanning.
    """
    retired = retired_directories(repo) if directories is None else directories
    if not retired:
        return []

    problems: list[Problem] = []
    for path in _tracked_markdown(repo):
        try:
            lines = path.read_text(errors="replace").splitlines()
        except OSError:
            continue
        for i, line in enumerate(lines):
            names = {f"outputs/{m.group(1).rstrip('/')}" for m in _CITATION.finditer(line)}
            hits = names & retired
            if not hits:
                continue
            window = "\n".join(lines[max(0, i - _CONTEXT) : i + _CONTEXT + 1])
            # Strip the PATHS before looking for a status word, or a directory whose own
            # name contains one excuses its own citation. Caught by a test whose fixture
            # was called `round2_retired`: every bare citation of it passed, because
            # "RETIRED" was inside the path being cited.
            window = _CITATION.sub(" ", window).upper()
            if any(word in window for word in RETIREMENT_WORDS):
                continue
            for directory in sorted(hits):
                problems.append(Problem(path, i + 1, line, directory))
    return problems
