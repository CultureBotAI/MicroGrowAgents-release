#!/usr/bin/env python3
"""Reject manuscript drafting material and non-AM1 organism content without echoing matched text."""

import argparse
import os
from dataclasses import dataclass
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import tarfile
from typing import Iterable, Sequence
import zipfile


BLOCKED_DIRECTORY_NAMES = {
    "gdoc_backup",
    "gdoc_backups",
    "manuscript",
    "manuscript_draft",
    "manuscript_drafts",
    "reviewer_replies",
    "reviewer_responses",
}
BLOCKED_DOCUMENT_SUFFIXES = {".docx", ".odt", ".pdf", ".rtf"}
PROJECT_BLOCKED_NAMES = {
    "key_resources_table",
    "manuscript_changes_2026_07",
    "manuscript_revisions_from_audit",
}
CONTENT_EXEMPT_PATHS = {
    "CLAUDE.md",
    "scripts/check_manuscript_content.py",
    "tests/test_manuscript_content_gate.py",
}
TEXT_SUFFIXES = {".html", ".htm", ".json", ".md", ".rst", ".tex", ".txt", ".yaml", ".yml"}
MAX_TEXT_BYTES = 2 * 1024 * 1024
CONTENT_MARKERS = (
    re.compile(r"suggested\s+manuscript\s+wording", re.IGNORECASE),
    re.compile(r"paste[- ]ready", re.IGNORECASE),
    re.compile(r"ready\s+to\s+paste", re.IGNORECASE),
    re.compile(r"replacement\s+prose", re.IGNORECASE),
)
# Per-organism program directories live in a workspace outside the repository (#1549, #1551).
ORGANISM_PROGRAM_DIRECTORY_NAMES = {"organisms"}
ORGANISM_WORKSPACE_ENV = "MGA_ORGANISM_WORKSPACE"
MIN_GENUS_TERM_LENGTH = 5
MIN_STRAIN_TERM_LENGTH = 3
# Genera the repository may name: the AM1 case study and the packaged software examples.
# "example" keeps the documentation's placeholder organism from becoming a term.
ALLOWED_ORGANISM_TERMS = {"methylobacterium", "methylorubrum", "escherichia", "bacillus", "example"}
REDACTED_TERM = "[registered-term]"
HISTORY_PICKAXE_MARKERS = (
    "suggested manuscript wording",
    "paste-ready",
    "paste ready",
    "ready to paste",
    "replacement prose",
)


@dataclass(frozen=True, order=True)
class Finding:
    """A policy failure that records no matched manuscript text."""

    source: str
    path: str
    rule: str


def _normalized_path(path: str) -> str:
    """Return a stable repository-style path."""
    normalized = path.replace("\\", "/")
    while normalized.startswith("./"):
        normalized = normalized[2:]
    return normalized.strip("/")


def _name_key(name: str) -> str:
    """Normalize a file or directory name for policy comparisons."""
    stem = PurePosixPath(name).stem.lower()
    return re.sub(r"[^a-z0-9]+", "_", stem).strip("_")


def path_findings(path: str, source: str = "path") -> list[Finding]:
    """Return prohibited-path findings for one repository-relative path."""
    normalized = _normalized_path(path)
    pure_path = PurePosixPath(normalized)
    keys = tuple(_name_key(part) for part in pure_path.parts)
    findings: list[Finding] = []

    if BLOCKED_DIRECTORY_NAMES.intersection(keys[:-1]):
        findings.append(Finding(source, normalized, "manuscript-directory"))

    if pure_path.suffix.lower() in BLOCKED_DOCUMENT_SUFFIXES:
        findings.append(Finding(source, normalized, "document-export"))

    if PROJECT_BLOCKED_NAMES.intersection(keys):
        findings.append(Finding(source, normalized, "known-drafting-file"))

    joined = "_".join(keys)
    if "manuscript" in joined and any(
        token in joined for token in ("backup", "changes", "draft", "export", "revision", "snapshot")
    ):
        findings.append(Finding(source, normalized, "manuscript-drafting-path"))
    if "reviewer" in joined and any(token in joined for token in ("reply", "response")):
        findings.append(Finding(source, normalized, "reviewer-response-path"))
    if "cover_letter" in joined:
        findings.append(Finding(source, normalized, "cover-letter-path"))
    if (
        pure_path.suffix.lower() in TEXT_SUFFIXES
        and "gdoc" in joined
        and any(token in joined for token in ("backup", "export", "snapshot"))
    ):
        findings.append(Finding(source, normalized, "gdoc-export-path"))

    # Avoid duplicate reports when a project-specific filename also matches a
    # general category. The category names, not source text, are the useful output.
    return sorted(set(findings))


class OrganismWorkspaceError(RuntimeError):
    """A configured external organism workspace could not be read."""


def organism_path_findings(path: str, source: str = "path") -> list[Finding]:
    """Reject files kept in a per-organism program directory."""
    normalized = _normalized_path(path)
    parents = {part.lower() for part in PurePosixPath(normalized).parts[:-1]}
    if ORGANISM_PROGRAM_DIRECTORY_NAMES.intersection(parents):
        return [Finding(source, normalized, "organism-program-directory")]
    return []


def _term_pattern(term: str) -> re.Pattern[str]:
    """Match a term as a whole token, treating spaces, hyphens and underscores alike."""
    pieces = [re.escape(piece) for piece in re.split(r"[\s_-]+", term.strip()) if piece]
    return re.compile(
        r"(?<![A-Za-z0-9])" + r"[\s_-]+".join(pieces) + r"(?![A-Za-z0-9])", re.IGNORECASE
    )


def _record_terms(record: Path) -> set[str]:
    """Return the match terms of one registration record, or raise ``ValueError``."""
    data = json.loads(record.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("record is not a JSON object")
    values = [data["organism_id"], data["name"], data["strain"]]
    if not all(isinstance(value, str) for value in values):
        raise ValueError("record field is not a string")
    organism_id, name, strain = (value.strip() for value in values)
    if not any(char.isalnum() for char in organism_id) or not any(char.isalpha() for char in name):
        raise ValueError("record identifier or name is empty")
    terms = {organism_id, name}
    genus = name.split()[0]
    if len(genus) >= MIN_GENUS_TERM_LENGTH:
        terms.add(genus)
    if (
        len(strain) >= MIN_STRAIN_TERM_LENGTH
        and any(char.isalpha() for char in strain)
        and any(char.isdigit() for char in strain)
    ):
        terms.add(strain)
    return {term for term in terms if term.lower() not in ALLOWED_ORGANISM_TERMS}


def registered_organism_patterns(workspace: Path) -> list[re.Pattern[str]]:
    """Build match patterns from the organisms registered in an external workspace.

    Each ``organisms/<id>/organism.json`` contributes its identifier, its full name, its
    genus and a strain label distinctive enough not to match unrelated text. Terms equal
    to an allowed genus (the AM1 case study and the packaged software examples) are
    dropped. The terms stay outside the repository and are never printed; errors identify
    a record by position only, because its directory name is the organism identifier.
    """
    organisms = workspace / "organisms"
    if not organisms.is_dir():
        raise OrganismWorkspaceError("The organism workspace has no organisms directory")
    records = sorted(organisms.glob("*/organism.json"))
    if not records:
        raise OrganismWorkspaceError("The organism workspace registers no organism")
    terms: set[str] = set()
    for position, record in enumerate(records, start=1):
        try:
            terms.update(_record_terms(record))
        except (OSError, ValueError, KeyError) as error:
            # json.JSONDecodeError and UnicodeDecodeError are ValueErrors. The cause is
            # deliberately not chained into the message: it can quote the record.
            raise OrganismWorkspaceError(
                f"Organism record {position} of {len(records)} is unreadable or malformed "
                f"({type(error).__name__})"
            ) from None
    return [_term_pattern(term) for term in sorted(terms)]


def organism_term_findings(
    path: str,
    content: bytes,
    patterns: Sequence[re.Pattern[str]],
    source: str = "content",
) -> list[Finding]:
    """Return a category-only finding when a path or text file names a registered organism.

    A term inside the path itself is replaced in the reported path, so that a finding
    never carries the term.
    """
    if not patterns:
        return []
    normalized = _normalized_path(path)
    redacted = normalized
    for pattern in patterns:
        redacted = pattern.sub(REDACTED_TERM, redacted)
    in_text = b"\0" not in content and any(
        pattern.search(content.decode("utf-8", errors="ignore")) for pattern in patterns
    )
    if redacted != normalized or in_text:
        return [Finding(source, redacted, "registered-organism-term")]
    return []


def content_findings(path: str, content: bytes, source: str = "content") -> list[Finding]:
    """Return a category-only finding when text contains a drafting marker."""
    normalized = _normalized_path(path)
    if normalized in CONTENT_EXEMPT_PATHS:
        return []
    if PurePosixPath(normalized).suffix.lower() not in TEXT_SUFFIXES:
        return []
    if len(content) > MAX_TEXT_BYTES:
        return [Finding(source, normalized, "oversize-unscanned-text")]
    text = content.decode("utf-8", errors="ignore")
    if any(marker.search(text) for marker in CONTENT_MARKERS):
        return [Finding(source, normalized, "drafting-marker")]
    return []


def content_size_findings(path: str, size: int, source: str = "content") -> list[Finding]:
    """Fail closed when a text member is too large for bounded inspection."""
    normalized = _normalized_path(path)
    if normalized in CONTENT_EXEMPT_PATHS:
        return []
    if PurePosixPath(normalized).suffix.lower() not in TEXT_SUFFIXES:
        return []
    if size > MAX_TEXT_BYTES:
        return [Finding(source, normalized, "oversize-unscanned-text")]
    return []


def _git_checkout_problem(repo: Path) -> str | None:
    """Why Git finds no checkout at `repo`, or None when it finds one (#1867, #1872).

    Kept here rather than shared with the link checker's helper in the package: the publish
    workflow runs this gate with `uv run --no-sync`, and the gate needs only the standard
    library.
    """
    try:
        top = subprocess.run(
            ["git", "-C", str(repo), "rev-parse", "--show-toplevel"],
            capture_output=True,
            text=True,
        )
    except OSError as exc:
        return f"Git could not be run: {exc}"
    if top.returncode != 0:
        return top.stderr.strip() or f"git rev-parse exited with status {top.returncode}"
    return None


def _git(repo: Path, *args: str) -> bytes:
    """Run a read-only Git query and return its bytes."""
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
    )
    return result.stdout


def _nul_paths(output: bytes) -> list[str]:
    """Decode NUL-separated Git paths."""
    return [item.decode("utf-8", errors="surrogateescape") for item in output.split(b"\0") if item]


def _scan_paths_with_reader(
    paths: Iterable[str],
    reader,
    source: str,
    organism_patterns: Sequence[re.Pattern[str]] = (),
) -> list[Finding]:
    """Apply path and content rules using the supplied byte reader."""
    findings: list[Finding] = []
    for path in paths:
        # Path rules need no content, so they also cover a tracked file that is missing
        # from the worktree; only the content rules are skipped when it cannot be read.
        findings.extend(path_findings(path, source))
        findings.extend(organism_path_findings(path, source))
        try:
            content = reader(path)
        except (FileNotFoundError, IsADirectoryError, subprocess.CalledProcessError):
            findings.extend(organism_term_findings(path, b"", organism_patterns, source))
            continue
        findings.extend(content_findings(path, content, source))
        findings.extend(organism_term_findings(path, content, organism_patterns, source))
    return sorted(set(findings))


def scan_tracked(repo: Path, organism_patterns: Sequence[re.Pattern[str]] = ()) -> list[Finding]:
    """Scan files named by ``git ls-files`` using current worktree content."""
    paths = _nul_paths(_git(repo, "ls-files", "-z"))
    return _scan_paths_with_reader(
        paths, lambda path: (repo / path).read_bytes(), "tracked", organism_patterns
    )


def scan_staged(repo: Path, organism_patterns: Sequence[re.Pattern[str]] = ()) -> list[Finding]:
    """Scan added or modified index entries using staged, not worktree, bytes."""
    paths = _nul_paths(
        _git(repo, "diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z")
    )
    return _scan_paths_with_reader(
        paths,
        lambda path: _git(repo, "show", f":{path}"),
        "staged",
        organism_patterns,
    )


def scan_history(repo: Path) -> list[Finding]:
    """Audit historical paths and drafting markers without printing source text."""
    findings: list[Finding] = []
    historical_paths = _nul_paths(_git(repo, "log", "--all", "--format=", "--name-only", "-z"))
    for path in historical_paths:
        path_results = path_findings(path, "history")
        if PurePosixPath(_normalized_path(path)).suffix.lower() == ".pdf":
            # The owner-reviewed history inventory classifies the repository's
            # historical PDFs as generated analysis figures/reports. A PDF path
            # alone is therefore insufficient historical evidence, while a
            # manuscript-shaped PDF path still fails its more specific rule.
            path_results = [finding for finding in path_results if finding.rule != "document-export"]
        findings.extend(path_results)

    pathspecs = tuple(f"*{suffix}" for suffix in sorted(TEXT_SUFFIXES))
    for marker in HISTORY_PICKAXE_MARKERS:
        output = _git(
            repo,
            "log",
            "--all",
            "-i",
            "-S",
            marker,
            "--format=",
            "--name-only",
            "-z",
            "--",
            *pathspecs,
        )
        for path in _nul_paths(output):
            normalized = _normalized_path(path)
            if normalized not in CONTENT_EXEMPT_PATHS:
                findings.append(Finding("history", normalized, "historical-drafting-marker"))
    return sorted(set(findings))


def _archive_relative_path(name: str, is_sdist: bool) -> str:
    """Remove the conventional sdist root directory from a member path."""
    normalized = _normalized_path(name)
    parts = PurePosixPath(normalized).parts
    if is_sdist and len(parts) > 1:
        return PurePosixPath(*parts[1:]).as_posix()
    return normalized


def _scan_archive_member(path: str, content: bytes, source: str) -> list[Finding]:
    """Scan one normalized archive member."""
    return (
        path_findings(path, source)
        + organism_path_findings(path, source)
        + content_findings(path, content, source)
    )


def scan_archives(dist_dir: Path) -> list[Finding]:
    """Scan every wheel and source archive in a distribution directory."""
    findings: list[Finding] = []
    for archive_path in sorted(dist_dir.glob("*.tar.gz")):
        source = f"archive:{archive_path.name}"
        with tarfile.open(archive_path, "r:gz") as archive:
            for tar_member in archive.getmembers():
                relative = _archive_relative_path(tar_member.name, is_sdist=True)
                content = b""
                if tar_member.isfile() and tar_member.size <= MAX_TEXT_BYTES:
                    extracted = archive.extractfile(tar_member)
                    if extracted is not None:
                        content = extracted.read(MAX_TEXT_BYTES + 1)
                findings.extend(_scan_archive_member(relative, content, source))
                if tar_member.isfile():
                    findings.extend(content_size_findings(relative, tar_member.size, source))

    for archive_path in sorted(dist_dir.glob("*.whl")):
        source = f"archive:{archive_path.name}"
        with zipfile.ZipFile(archive_path) as archive:
            for zip_member in archive.infolist():
                relative = _archive_relative_path(zip_member.filename, is_sdist=False)
                content = b""
                if not zip_member.is_dir() and zip_member.file_size <= MAX_TEXT_BYTES:
                    content = archive.read(zip_member, pwd=None)[: MAX_TEXT_BYTES + 1]
                findings.extend(_scan_archive_member(relative, content, source))
                if not zip_member.is_dir():
                    findings.extend(content_size_findings(relative, zip_member.file_size, source))
    return sorted(set(findings))


def main() -> int:
    """Run selected policy scans and print path/category-only diagnostics."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd(), help="Git repository root")
    parser.add_argument("--tracked", action="store_true", help="Scan git ls-files")
    parser.add_argument("--staged", action="store_true", help="Scan staged additions/changes")
    parser.add_argument("--history", action="store_true", help="Audit all Git history")
    parser.add_argument("--archives", type=Path, help="Directory of wheels and sdists")
    parser.add_argument(
        "--organism-workspace",
        type=Path,
        default=os.environ.get(ORGANISM_WORKSPACE_ENV) or None,
        help=(
            "External organism workspace whose registered names must not appear in tracked "
            f"or staged files (default: ${ORGANISM_WORKSPACE_ENV})"
        ),
    )
    args = parser.parse_args()

    selected = args.tracked or args.staged or args.history or args.archives is not None
    run_tracked = args.tracked or not selected
    run_staged = args.staged or not selected
    scopes = " and ".join(
        name for name, ran in (("tracked", run_tracked), ("staged", run_staged)) if ran
    )
    if run_tracked or run_staged or args.history:
        problem = _git_checkout_problem(args.repo)
        if problem:
            print(
                "Manuscript-content policy ERROR: this scan needs a Git checkout, and "
                f"{args.repo} is not in one: {problem}\n"
                "  In a tree unpacked from an archive, make one first; see "
                'docs/GETTING_STARTED.md, "After unpacking an archive: make a Git checkout".'
            )
            return 2

    organism_patterns: list[re.Pattern[str]] = []
    if not scopes:
        coverage = "Registered-organism scan: NOT run (it applies to tracked and staged scans only)."
    elif args.organism_workspace is None:
        coverage = f"Registered-organism scan: NOT run (set {ORGANISM_WORKSPACE_ENV} to a workspace root)."
    else:
        try:
            organism_patterns = registered_organism_patterns(Path(args.organism_workspace))
        except OrganismWorkspaceError as error:
            print(f"Manuscript-content policy ERROR: {error}")
            return 2
        records = len(list((Path(args.organism_workspace) / "organisms").glob("*/organism.json")))
        coverage = (
            f"Registered-organism scan: {records} organism record(s), {len(organism_patterns)} "
            f"term(s) checked against {scopes} files."
        )

    findings: list[Finding] = []
    if run_tracked:
        findings.extend(scan_tracked(args.repo, organism_patterns))
    if run_staged:
        findings.extend(scan_staged(args.repo, organism_patterns))
    if args.history:
        findings.extend(scan_history(args.repo))
    if args.archives is not None:
        findings.extend(scan_archives(args.archives))

    findings = sorted(set(findings))
    if findings:
        print(f"Manuscript-content policy FAILED: {len(findings)} finding(s)")
        for finding in findings:
            print(
                f"  - source={finding.source} path={json.dumps(finding.path)} "
                f"category={finding.rule}"
            )
        print(coverage)
        return 1

    print("Manuscript-content policy passed: no prohibited paths or drafting markers.")
    print(coverage)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
