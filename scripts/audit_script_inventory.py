#!/usr/bin/env python3
"""Classify every script in `scripts/` for manuscript-release triage.

Produces a review report. **Marks nothing and modifies no script** — the point is
to give a human a defensible classification to approve or correct before any
gating convention is applied.

Unlike agents and skills, scripts have no release-gating mechanism: nothing
distinguishes a generator that produced a manuscript figure from a superseded
one-off. This computes that distinction from evidence rather than from names.

Classification (first matching rule wins)::

    MANUSCRIPT       referenced by justfile, CLAUDE.md, STATUS.md, or a
                     replay command in a DBTL provenance manifest — load-bearing
                     for a documented result
    SUPERSEDED       version-numbered and a higher version of the same family exists
    DEMO             demo_*.py — illustrative, not result-producing
    DEV_UTILITY      imported or invoked by tests/, src/, or another script
    DOCUMENTED_ONLY  mentioned only in prose; no code references it
    ORPHAN           referenced nowhere outside itself

MANUSCRIPT is checked before SUPERSEDED on purpose: the v10 design generator is
superseded by v16 in version terms but is exactly what produced the manuscript
design, so version order alone would mis-classify it.

Usage::

    uv run python scripts/audit_script_inventory.py
    uv run python scripts/audit_script_inventory.py --output notes/SCRIPT_INVENTORY_AUDIT.md
"""

from __future__ import annotations

import argparse
import ast
import re
import subprocess
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
DEFAULT_OUTPUT = REPO_ROOT / "notes" / "SCRIPT_INVENTORY_AUDIT.md"

#: Files whose reference to a script implies it is load-bearing for the manuscript.
MANUSCRIPT_REFERENCE_FILES = (
    "justfile",
    "CLAUDE.md",
    "STATUS.md",
)

SEARCH_SUFFIXES = (".py", ".md", ".yaml", ".yml", ".toml", ".cfg", ".sh", ".ipynb")
EXCLUDED_DIRS = {".git", ".venv", "node_modules", "__pycache__", "ATTIC", "archives"}

#: `<prefix>_v<N>_<suffix>.py` or `<prefix>_v<N>.py`
VERSION_PATTERN = re.compile(r"^(?P<prefix>.*?)_?v(?P<version>\d+)(?P<suffix>_.*)?$")


@dataclass
class ScriptRecord:
    path: str
    name: str
    lines: int
    last_commit: str
    referenced_by: list[str] = field(default_factory=list)
    code_referenced_by: list[str] = field(default_factory=list)
    manuscript_refs: list[str] = field(default_factory=list)
    in_provenance_manifest: bool = False
    family: str | None = None
    version: int | None = None
    superseded_by: str | None = None
    classification: str = "UNCLASSIFIED"
    rationale: str = ""


def iter_corpus_files(output_path: Path) -> list[Path]:
    """Every file that could plausibly reference a script.

    Excludes this audit's own report: it lists every script path, so leaving it in
    would make every script look referenced on the second run.
    """
    files = []
    for path in REPO_ROOT.rglob("*"):
        if not path.is_file() or path.suffix not in SEARCH_SUFFIXES:
            continue
        if any(part in EXCLUDED_DIRS for part in path.parts):
            continue
        files.append(path)
    files.append(REPO_ROOT / "justfile")
    return [f for f in files if f.exists() and f.resolve() != output_path.resolve()]


def provenance_replay_commands() -> str:
    """Concatenated replay commands from any built provenance manifests."""
    manifest_dir = REPO_ROOT / "data" / "provenance"
    if not manifest_dir.exists():
        return ""
    return "\n".join(p.read_text(errors="ignore") for p in manifest_dir.glob("*.yaml"))


def git_last_commit(path: Path) -> str:
    result = subprocess.run(
        ["git", "log", "-1", "--format=%ad", "--date=short", "--", str(path)],
        capture_output=True,
        text=True,
        cwd=REPO_ROOT,
    )
    return result.stdout.strip() or "untracked"


def parse_version(stem: str) -> tuple[str, int] | None:
    match = VERSION_PATTERN.match(stem)
    if not match:
        return None
    prefix = match.group("prefix")
    suffix = match.group("suffix") or ""
    return f"{prefix}*{suffix}", int(match.group("version"))



def is_code_reference(text: str, name: str) -> bool:
    """True iff Python source ``text`` references ``name`` from CODE.

    A code reference is an import of the script's module or the script name
    inside a non-docstring string literal (subprocess/os.system invocations,
    f-string commands). Docstrings and comments are prose: counting them is
    the #418 defect — v2_simplified was promoted to DEV_UTILITY as "imported
    or invoked by ..._v3.py" on the strength of a docstring mention.

    Unparseable sources fall back to the substring check (conservative:
    better a spurious mention than a silently dropped real reference).
    """
    stem = name[:-3] if name.endswith(".py") else name
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return name in text

    docstrings: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(
            node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
        ):
            doc = ast.get_docstring(node, clean=False)
            if doc:
                docstrings.add(doc)

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            if any(alias.name.split(".")[-1] == stem for alias in node.names):
                return True
        elif isinstance(node, ast.ImportFrom):
            module_tail = (node.module or "").split(".")[-1]
            if module_tail == stem or any(a.name == stem for a in node.names):
                return True
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            if node.value in docstrings:
                continue
            if name in node.value:
                return True
    return False


def build_records(output_path: Path = DEFAULT_OUTPUT) -> list[ScriptRecord]:
    scripts = sorted(SCRIPTS_DIR.rglob("*.py"))
    scripts = [s for s in scripts if not any(p in EXCLUDED_DIRS for p in s.parts)]

    corpus = iter_corpus_files(output_path)
    corpus_text = {p: p.read_text(errors="ignore") for p in corpus}
    manifest_text = provenance_replay_commands()

    records: list[ScriptRecord] = []
    for script in scripts:
        rel = script.relative_to(REPO_ROOT).as_posix()
        name = script.name

        referenced_by, manuscript_refs, code_referenced_by = [], [], []
        for path, text in corpus_text.items():
            if path == script or name not in text:
                continue
            path_rel = path.relative_to(REPO_ROOT).as_posix()
            referenced_by.append(path_rel)
            if path_rel in MANUSCRIPT_REFERENCE_FILES:
                manuscript_refs.append(path_rel)
            # Only genuine code references feed DEV_UTILITY (#418): for .py
            # files that means imports / non-docstring literals; non-.py
            # corpus files (shell, configs) keep the substring behaviour —
            # a script name there IS an invocation or wiring.
            if path.suffix != ".py" or is_code_reference(text, name):
                code_referenced_by.append(path_rel)

        record = ScriptRecord(
            path=rel,
            name=name,
            lines=len(script.read_text(errors="ignore").splitlines()),
            last_commit=git_last_commit(script),
            referenced_by=sorted(referenced_by),
            code_referenced_by=sorted(code_referenced_by),
            manuscript_refs=sorted(manuscript_refs),
            in_provenance_manifest=name in manifest_text,
        )
        parsed = parse_version(script.stem)
        if parsed:
            record.family, record.version = parsed
        records.append(record)

    # Resolve version families to find superseding scripts.
    families: dict[str, list[ScriptRecord]] = defaultdict(list)
    for record in records:
        if record.family:
            families[record.family].append(record)
    for members in families.values():
        if len(members) < 2:
            continue
        newest = max(members, key=lambda r: r.version or 0)
        for member in members:
            if member is not newest:
                member.superseded_by = newest.name

    for record in records:
        classify(record)
    return records


def classify(record: ScriptRecord) -> None:
    """Apply the first matching rule. MANUSCRIPT outranks SUPERSEDED."""
    if record.manuscript_refs or record.in_provenance_manifest:
        sources = list(record.manuscript_refs)
        if record.in_provenance_manifest:
            sources.append("provenance manifest replay")
        record.classification = "MANUSCRIPT"
        record.rationale = "referenced by " + ", ".join(sources)
        return

    if record.superseded_by:
        record.classification = "SUPERSEDED"
        record.rationale = f"a later version exists ({record.superseded_by})"
        return

    if record.name.startswith("demo_"):
        record.classification = "DEMO"
        record.rationale = "illustrative demo, not result-producing"
        return

    code_refs = [
        f
        for f in record.code_referenced_by
        if f.startswith(("tests/", "src/", "scripts/"))
    ]
    if code_refs:
        record.classification = "DEV_UTILITY"
        record.rationale = "imported or invoked by " + ", ".join(code_refs[:3]) + (
            f" (+{len(code_refs) - 3} more)" if len(code_refs) > 3 else ""
        )
        return

    if record.referenced_by:
        record.classification = "DOCUMENTED_ONLY"
        record.rationale = (
            f"mentioned only in prose ({len(record.referenced_by)} file(s), "
            f"e.g. {record.referenced_by[0]}) — no code references it"
        )
        return

    record.classification = "ORPHAN"
    record.rationale = "referenced nowhere outside itself"


ORDER = ("MANUSCRIPT", "SUPERSEDED", "DEMO", "DEV_UTILITY", "DOCUMENTED_ONLY", "ORPHAN")

BLURB = {
    "MANUSCRIPT": (
        "Load-bearing for a documented result. **Keep and present.** These are the "
        "scripts a reader must be able to run."
    ),
    "SUPERSEDED": (
        "A later version of the same family exists and none of the manuscript "
        "reference files points here. **Candidates for a `# SUPERSEDED` header** — "
        "code stays, status becomes legible."
    ),
    "DEMO": "Illustrative only. Candidates for a `# DEMO` header or a `scripts/demos/` move.",
    "DEV_UTILITY": (
        "Imported or invoked by tests, `src/`, or another script — real code coupling. "
        "Keep; no marking needed."
    ),
    "DOCUMENTED_ONLY": (
        "Mentioned in prose (usually a `notes/` session log) but **no code references "
        "it**. This is the bulk of the tail: one-off analyses that were written up once "
        "and never wired into anything. Largest review batch, and the one most likely "
        "to contain both keepers and dead code."
    ),
    "ORPHAN": (
        "**Needs a human decision.** Referenced nowhere. Either it produced a result "
        "whose reference was lost (→ MANUSCRIPT, and wire it up), or it is dead "
        "(→ mark or delete)."
    ),
}


def render_report(records: list[ScriptRecord]) -> str:
    counts = {key: [r for r in records if r.classification == key] for key in ORDER}
    total = len(records)

    lines = [
        "# Script Inventory Audit",
        "",
        "Generated by `scripts/audit_script_inventory.py` — re-run to refresh.",
        "**Nothing is marked or modified by this audit.** It exists so the script tail",
        "can be triaged with evidence before any gating convention is applied.",
        "",
        "## Why this exists",
        "",
        "Agents and skills have a release-gating mechanism (`experimental=True`,",
        "`# EXPERIMENTAL`, registry filtering, counts pinned in tests). Scripts have",
        "**none** — nothing distinguishes a generator that produced a manuscript result",
        "from a superseded one-off. This classifies them from reference evidence.",
        "",
        "## Summary",
        "",
        "| Class | Count | Share |",
        "|---|---:|---:|",
    ]
    for key in ORDER:
        n = len(counts[key])
        lines.append(f"| {key} | {n} | {n / total:.0%} |")
    lines += [f"| **Total** | **{total}** | |", ""]

    lines += [
        "## Method",
        "",
        "First matching rule wins:",
        "",
        "1. **MANUSCRIPT** — referenced by `justfile`, `CLAUDE.md`, `STATUS.md`,",
        "   or a replay command in a DBTL provenance manifest.",
        "2. **SUPERSEDED** — version-numbered, and a higher version of the same family exists.",
        "3. **DEMO** — `demo_*.py`.",
        "4. **DEV_UTILITY** — referenced only by tests, other scripts, or non-status docs.",
        "5. **ORPHAN** — referenced nowhere outside itself.",
        "",
        "MANUSCRIPT is checked *before* SUPERSEDED deliberately: the v10 design generator",
        "is superseded by v16 in version terms but is what produced the manuscript design.",
        "",
        "**Known limits of this heuristic** — treat ORPHAN as a question, not a verdict:",
        "",
        "- A script whose output was pasted into a doc without naming the script reads as",
        "  ORPHAN despite being load-bearing.",
        "- Reference counting is by filename substring, so a renamed script loses its history.",
        "- `data/` and `outputs/` are gitignored, so artifacts a script produced cannot be",
        "  used as evidence here.",
        "",
    ]

    for key in ORDER:
        group = counts[key]
        lines += [f"## {key} ({len(group)})", "", BLURB[key], ""]
        if not group:
            lines += ["_None._", ""]
            continue
        lines += ["| Script | LOC | Last commit | Evidence |", "|---|---:|---|---|"]
        for record in sorted(group, key=lambda r: r.path):
            lines.append(
                f"| `{record.path}` | {record.lines} | {record.last_commit} | {record.rationale} |"
            )
        lines.append("")

    lines += [
        "## Suggested next step",
        "",
        "Review **ORPHAN** first — it is the only class where the classifier cannot tell",
        "'lost reference' from 'dead code', and both answers are actionable. Then confirm",
        "**SUPERSEDED**, which is the natural first batch for a `# SUPERSEDED` header if",
        "you decide to extend the reversible-gating pattern to scripts.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    records = build_records(args.output)
    report = render_report(records)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report)

    for key in ORDER:
        print(f"{key:<12} {sum(1 for r in records if r.classification == key):>4}")
    print(f"{'TOTAL':<12} {len(records):>4}")
    print(f"\nreport → {args.output.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
