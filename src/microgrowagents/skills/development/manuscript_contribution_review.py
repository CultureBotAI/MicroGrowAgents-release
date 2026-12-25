"""Manuscript Contribution Review Skill.

Trace-based review of which MGA agents and skills contributed to the manuscript,
and which must be held back for post-release. This codifies the review method from
``docs/MANUSCRIPT_CONTRIBUTION_MAP.md`` so it can be re-run and kept current.

Guiding rules (learned the hard way — see the contribution map):

- Inclusion needs **real contribution evidence**: an output artifact, an engine
  role feeding another artifact, knowledge-graph/DuckDB-backed core infrastructure,
  or an MGA ``skills_usage``/``decision_log`` trace with ``Success=True``. A
  capability that **ran and produced a documented "not useful" finding** (e.g.
  GEM/FBA) is a *negative result* and counts.
- A **runtime failure** (errored / rate-limited / placeholder / could-not-run) is
  **NOT** a negative result — it is held back for post-release.
- **Never auto-exclude on a missing output file.** Results hide in design
  ``GENERATION_SUMMARY.md`` files, capability docs, and trace logs — not only in
  ``outputs/``. Missing evidence is flagged ``REVIEW``, not ``EXCLUDE``.

This skill is post-release tooling (``experimental=True``); it is not itself a
manuscript capability.
"""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter

# Evidence types that justify manuscript inclusion.
INCLUSION_EVIDENCE = frozenset({"artifact", "engine", "kg", "trace_success", "negative_result"})

# Files that carry contribution evidence beyond ``outputs/``.
_TRACE_GLOBS = ("skills_usage*.tsv", "decision_log*.json", "*generation_provenance*.json")
_TEXT_GLOBS = ("*.md", "*.tsv", "*.json", "*.yaml", "*.txt")

# A "result" file documents an outcome (strong = artifact). A mere mention in an
# implementation/status/session note is weak and must NOT justify inclusion.
_RESULT_NAME_TOKENS = ("REPORT", "RESULT", "MEMO", "GENERATION_SUMMARY", "ANALYSIS")
# Excluded from BOTH result and mention scanning (self-referential / non-evidential).
_EXCLUDE_NAME_TOKENS = (
    "IMPLEMENTATION",
    "COMPLETE",
    "STATUS",
    "BUG_",
    "CI_",
    "TEST_",
    "SESSION_SUMMARY",
    "MANUSCRIPT_CONTRIBUTION",
    "MANUSCRIPT_RELEASE",
    "AGENTS_SKILLS_TOOLS",
    "AUDIT",
)
# Markers that the capability's own source is knowledge-graph / DuckDB-backed.
_KG_MARKERS = ("duckdb", "microgrow.duckdb", "kg_nodes", "kg_edges", "sqlagent")


def classify_capability(held_back: bool, evidence: Set[str]) -> str:
    """Classify one capability for manuscript inclusion.

    ``held_back`` overrides everything. A **documented runtime failure** with no
    successful run then dominates: a failure is not a negative result, and merely
    structural signals (``engine``/``kg``) or failure-documentation ``artifact``s
    must not rescue it → ``HELD_BACK``. Otherwise any inclusion evidence yields
    ``INCLUDE``; no evidence at all yields ``REVIEW`` (never a silent exclude).

    Examples:
        >>> classify_capability(True, {"artifact"})
        'HELD_BACK'
        >>> classify_capability(False, {"artifact"})
        'INCLUDE'
        >>> classify_capability(False, {"trace_success"})
        'INCLUDE'
        >>> classify_capability(False, {"negative_result"})
        'INCLUDE'
        >>> classify_capability(False, {"trace_failure"})
        'HELD_BACK'
        >>> classify_capability(False, {"trace_failure", "engine", "kg", "artifact"})
        'HELD_BACK'
        >>> classify_capability(False, set())
        'REVIEW'
    """
    if held_back:
        return "HELD_BACK"
    # A documented runtime failure with no successful run holds the capability
    # back, overriding structural (engine/kg) and failure-documentation signals.
    if "trace_failure" in evidence and "trace_success" not in evidence:
        return "HELD_BACK"
    if evidence & INCLUSION_EVIDENCE:
        return "INCLUDE"
    return "REVIEW"


class ManuscriptContributionReviewSkill(BaseSkill):
    """Review MGA agents/skills against manuscript-inclusion criteria.

    Enumerates the current agents and skills, gathers trace-based evidence for
    each, classifies them (INCLUDE / HELD_BACK / REVIEW), and writes a
    timestamped TSV table plus a Markdown summary.

    Examples:
        >>> skill = ManuscriptContributionReviewSkill()
        >>> skill.get_metadata().name
        'manuscript-contribution-review'
        >>> result = skill.execute(output_dir="/tmp/mcr_demo")  # doctest: +SKIP
        >>> result["success"]  # doctest: +SKIP
        True
    """

    def get_metadata(self) -> SkillMetadata:
        return SkillMetadata(
            name="manuscript-contribution-review",
            description=(
                "Trace-based review of which agents/skills contributed to the "
                "manuscript; writes a timestamped TSV + Markdown report"
            ),
            category="development",
            experimental=True,
            requires_database=False,
            requires_internet=False,
            parameters=[
                SkillParameter(
                    name="repo_root",
                    type="string",
                    description="Repository root (defaults to the installed package repo)",
                    required=False,
                    default=None,
                ),
                SkillParameter(
                    name="output_dir",
                    type="string",
                    description="Directory for the timestamped report (default outputs/manuscript_review)",
                    required=False,
                    default=None,
                ),
                SkillParameter(
                    name="timestamp",
                    type="string",
                    description="Override the report timestamp (YYYYMMDD_HHMMSS); defaults to now",
                    required=False,
                    default=None,
                ),
            ],
            examples=[
                "manuscript-contribution-review",
                "manuscript-contribution-review output_dir='outputs/manuscript_review'",
            ],
            dependencies=[],
            triggers=[
                "manuscript contribution review",
                "review agent contributions",
                "which agents contributed",
            ],
            workflow_stage="review",
            supports_parallel=True,
        )

    # ---- enumeration -------------------------------------------------------

    def _repo_root(self, repo_root: Optional[str]) -> Path:
        if repo_root:
            return Path(repo_root)
        # this file: src/microgrowagents/skills/development/<file>.py -> repo is 5 up
        return Path(__file__).resolve().parents[4]

    def _enumerate_agents(self, repo_root: Path) -> List[Dict[str, Any]]:
        agents_dir = repo_root / "src" / "microgrowagents" / "agents"
        rows: List[Dict[str, Any]] = []
        for py in sorted(agents_dir.rglob("*.py")):
            if py.name.startswith("_"):
                continue
            text = py.read_text(encoding="utf-8", errors="ignore")
            cls_match = re.search(r"^class (\w+)\(BaseAgent\)", text, re.M)
            if not cls_match:
                continue
            held_back = bool(re.search(r"^# EXPERIMENTAL", text, re.M))
            rows.append(
                {
                    "type": "agent",
                    "name": cls_match.group(1),
                    "class": cls_match.group(1),
                    "file": str(py.relative_to(repo_root)),
                    "held_back": held_back,
                }
            )
        return rows

    def _enumerate_skills(self, repo_root: Path) -> tuple[List[Dict[str, Any]], Set[str]]:
        """Return skill rows and the set of slugs that other skills depend on."""
        # Local import so the module has no import-time dependency on the registry.
        import inspect

        from microgrowagents.skills.registry import SkillRegistry

        reg = SkillRegistry()
        reg.discover_skills()
        depended_on: Set[str] = set()
        for deps in reg._dependency_graph.values():
            depended_on.update(deps)

        rows: List[Dict[str, Any]] = []
        for name, meta in sorted(reg._metadata_cache.items()):
            cls = reg._skills.get(name)
            if cls is None:
                rel = ""
            else:
                try:
                    rel = str(Path(inspect.getfile(cls)).resolve().relative_to(repo_root))
                except (TypeError, ValueError):
                    rel = ""
            rows.append(
                {
                    "type": "skill",
                    "name": name,
                    "class": cls.__name__ if cls else name,
                    "file": rel,
                    "held_back": bool(meta.experimental),
                }
            )
        return rows, depended_on

    # ---- evidence ----------------------------------------------------------

    def _trace_files(self, repo_root: Path) -> List[Path]:
        roots = [repo_root / "data" / "designs", repo_root / "outputs"]
        files: List[Path] = []
        for root in roots:
            if not root.exists():
                continue
            for pattern in _TRACE_GLOBS:
                files.extend(root.rglob(pattern))
        return files

    def _classified_text(self, repo_root: Path) -> tuple[str, str]:
        """Return (result_blob, mention_blob).

        ``result_blob`` is text from outcome-documenting files (outputs/, design
        ``GENERATION_SUMMARY``, ``*REPORT*``/``*RESULT*``/``*MEMO*``/``*ANALYSIS*``);
        a name found here is a strong **artifact** signal. ``mention_blob`` is all
        other prose — a name found only here is a weak **mention** (→ REVIEW).
        Implementation/status/session/audit files are excluded from both.
        """
        roots = [
            repo_root / "notes",
            repo_root / "docs",
            repo_root / "outputs",
            repo_root / "data" / "designs",
        ]
        result_parts: List[str] = []
        mention_parts: List[str] = []
        for root in roots:
            if not root.exists():
                continue
            for pattern in _TEXT_GLOBS:
                for p in root.rglob(pattern):
                    upper = p.name.upper()
                    if any(tok in upper for tok in _EXCLUDE_NAME_TOKENS):
                        continue
                    text = p.read_text(encoding="utf-8", errors="ignore").lower()
                    in_outputs = "outputs" in {part.lower() for part in p.parts}
                    is_result = in_outputs or any(tok in upper for tok in _RESULT_NAME_TOKENS)
                    (result_parts if is_result else mention_parts).append(text)
        return "\n".join(result_parts), "\n".join(mention_parts)

    def _src_files(self, repo_root: Path) -> List[tuple[str, str]]:
        """(path, source-text) for every package .py file, excluding tests."""
        pkg = repo_root / "src" / "microgrowagents"
        out: List[tuple[str, str]] = []
        for p in pkg.rglob("*.py"):
            if "tests" in {part.lower() for part in p.parts}:
                continue
            out.append((str(p.resolve()), p.read_text(encoding="utf-8", errors="ignore")))
        return out

    def _gather_evidence(
        self,
        row: Dict[str, Any],
        repo_root: Path,
        trace_blobs: List[str],
        result_blob: str,
        mention_blob: str,
        src_files: List[tuple[str, str]],
        depended_on: Set[str],
    ) -> Set[str]:
        """Return the evidence-type set for one capability.

        Strong signals → inclusion: ``trace_success`` (ran, output used),
        ``engine`` (imported/depended-on by other code), ``kg`` (own source is
        DuckDB/KG-backed), ``artifact`` (named in a result/outcome file). Weak
        ``mention`` (named only in prose) and ``trace_failure`` (ran but errored)
        do NOT justify inclusion on their own.
        """
        evidence: Set[str] = set()
        name = row["name"]
        cls = row.get("class", name)
        needle = name.lower()

        # Trace evidence: scoped to the capability's OWN line(s) in a
        # skills_usage / decision_log, so a failure logged for a *different*
        # capability in the same file cannot taint this one. A documented failure
        # dominates — if any trace line for this capability records a failure,
        # mark ``trace_failure`` and suppress ``trace_success`` (a single
        # documented failure is not overridden by a bland success elsewhere).
        cls_low = cls.lower()
        failure_re = re.compile(r"success\W+false|429|not usable|placeholder|0 results")
        has_failure = has_success = False
        for blob in trace_blobs:
            low = blob.lower()
            if needle not in low and cls_low not in low:
                continue
            for line in low.splitlines():
                if needle not in line and cls_low not in line:
                    continue
                if failure_re.search(line):
                    has_failure = True
                else:
                    has_success = True
        if has_failure:
            evidence.add("trace_failure")
        elif has_success:
            evidence.add("trace_success")

        # Engine: agent class imported/referenced by another non-experimental,
        # non-own package module; or (skill) its slug depended on by another skill.
        own = str((repo_root / row["file"]).resolve()) if row.get("file") else ""
        for path, text in src_files:
            if path == own:
                continue
            if "# EXPERIMENTAL" in text:
                continue
            if re.search(rf"\b{re.escape(cls)}\b", text):
                evidence.add("engine")
                break
        if row["type"] == "skill" and name in depended_on:
            evidence.add("engine")

        # KG: the capability's own source is DuckDB/knowledge-graph-backed.
        if own:
            own_text = Path(own).read_text(encoding="utf-8", errors="ignore").lower()
            if any(m in own_text for m in _KG_MARKERS):
                evidence.add("kg")

        # Artifact vs weak mention.
        if needle in result_blob:
            evidence.add("artifact")
        elif needle in mention_blob:
            evidence.add("mention")
        return evidence

    # ---- output ------------------------------------------------------------

    def _write_tsv(self, rows: List[Dict[str, Any]], path: Path) -> None:
        header = ["Type", "Name", "File", "Held_Back", "Evidence", "Verdict"]
        lines = ["\t".join(header)]
        for r in rows:
            lines.append(
                "\t".join(
                    [
                        r["type"],
                        r["name"],
                        r["file"],
                        "yes" if r["held_back"] else "no",
                        ";".join(sorted(r["evidence"])) or "-",
                        r["verdict"],
                    ]
                )
            )
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def _write_md(self, rows: List[Dict[str, Any]], path: Path, stamp: str) -> None:
        counts: Dict[str, int] = {}
        for r in rows:
            counts[r["verdict"]] = counts.get(r["verdict"], 0) + 1
        n_agents = sum(1 for r in rows if r["type"] == "agent")
        n_skills = sum(1 for r in rows if r["type"] == "skill")
        lines = [
            f"# MGA Manuscript Contribution Review — {stamp}",
            "",
            f"Agents: {n_agents} · Skills: {n_skills}",
            "",
            "| Verdict | Count |",
            "|---|---|",
        ]
        for verdict in ("INCLUDE", "HELD_BACK", "REVIEW"):
            lines.append(f"| {verdict} | {counts.get(verdict, 0)} |")
        lines += [
            "",
            "See the sibling `.tsv` for the full table. Authoritative rationale: "
            "`docs/MANUSCRIPT_CONTRIBUTION_MAP.md`.",
            "",
            "> **REVIEW** rows have only a weak mention or no auto-found evidence "
            "(no trace / engine / KG / result-file artifact). Verify by hand against "
            "design `GENERATION_SUMMARY.md` files, capability docs, and traces — and "
            "against the structural/operational and negative-result decisions in the "
            "contribution map — before excluding. Missing output file ≠ no contribution.",
        ]
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # ---- execute -----------------------------------------------------------

    def execute(self, **kwargs: Any) -> Dict[str, Any]:
        """Run the review and write the timestamped TSV + Markdown report.

        Returns a dict with ``success``, the row table, per-verdict counts, and
        the output file paths.
        """
        repo_root = self._repo_root(kwargs.get("repo_root"))
        stamp = kwargs.get("timestamp") or datetime.now().strftime("%Y%m%d_%H%M%S")
        out_dir = Path(kwargs.get("output_dir") or (repo_root / "outputs" / "manuscript_review"))
        out_dir.mkdir(parents=True, exist_ok=True)

        skill_rows, depended_on = self._enumerate_skills(repo_root)
        rows = self._enumerate_agents(repo_root) + skill_rows

        trace_blobs = [
            p.read_text(encoding="utf-8", errors="ignore") for p in self._trace_files(repo_root)
        ]
        result_blob, mention_blob = self._classified_text(repo_root)
        src_files = self._src_files(repo_root)

        for r in rows:
            r["evidence"] = self._gather_evidence(
                r, repo_root, trace_blobs, result_blob, mention_blob, src_files, depended_on
            )
            r["verdict"] = classify_capability(r["held_back"], r["evidence"])

        tsv_path = out_dir / f"manuscript_contribution_review_{stamp}.tsv"
        md_path = out_dir / f"manuscript_contribution_review_{stamp}.md"
        self._write_tsv(rows, tsv_path)
        self._write_md(rows, md_path, stamp)

        counts: Dict[str, int] = {}
        for r in rows:
            counts[r["verdict"]] = counts.get(r["verdict"], 0) + 1

        # Make rows JSON-friendly (evidence set -> sorted list).
        table = [
            {**{k: v for k, v in r.items() if k != "evidence"}, "evidence": sorted(r["evidence"])}
            for r in rows
        ]
        return {
            "success": True,
            "data": {
                "timestamp": stamp,
                "n_agents": sum(1 for r in rows if r["type"] == "agent"),
                "n_skills": sum(1 for r in rows if r["type"] == "skill"),
                "counts": counts,
                "tsv_path": str(tsv_path),
                "md_path": str(md_path),
                "rows": table,
            },
            "error": None,
        }
