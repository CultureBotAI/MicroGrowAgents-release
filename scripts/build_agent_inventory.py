#!/usr/bin/env python3
"""Generate the agent inventory: one row per class under ``agents/``, from code (#726).

"24 agents" is a count of documentation entries. Before anything can be demonstrated
about the agent architecture, the record has to say what each class IS, whether it
calls a model (none does -- the LLM in this system is the coding-agent harness that
invokes these classes), whether it was released, and whether the campaign ever used
it. This script derives all of that from the sources that already exist and writes
``docs/architecture/agent_inventory.{json,md}``; ``--check`` fails when the committed
inventory no longer matches a fresh derivation, so it cannot drift from the code.

Columns and their sources
-------------------------
* ``class``, ``module``, ``base_agent`` -- AST over ``src/microgrowagents/agents/``.
  Dataclasses, data-only list subclasses (result/record types), and ``BaseAgent``
  itself are excluded. List records have a single direct ``list`` base, no class
  decorators or keywords, and only an initializer, docstring, or ``pass`` in the class body.
* ``taxonomy_category`` -- ``docs/architecture/architecture_taxonomy.json`` (the
  Figure 1 taxonomy) or ``"not listed"``.
* ``release_status`` -- ``held-back`` when the class declares
  ``EXPERIMENTAL: ClassVar[bool] = True`` (#792; skills have carried the equivalent in
  their metadata since the release audit). The grep-able ``# EXPERIMENTAL`` comment the
  audit uses (``docs/MANUSCRIPT_RELEASE_FUNCTIONALITY_AUDIT.md`` §8.2) is kept for a
  reader and CROSS-CHECKED here, per class, from the comment block immediately above it
  (#807): a class carrying one and not the other is reported in ``warnings``. The flag is
  resolved through the base chain, so a subclass of a held-back agent is held back (#808). ``released`` when the class is in the taxonomy; otherwise
  ``not-in-taxonomy`` (present in code, in neither list).
* ``calls_model`` -- a regex scan of the module for any LLM SDK, HTTP-to-LLM or
  prompt-construction pattern. Expected ``false`` for every class; a ``true`` is
  a finding, not a feature.
* ``role_class`` -- ``deterministic-tool`` by default, overridden per class from
  ``docs/architecture/agent_roles.yaml`` (``model-wrapper``, ``orchestrator``,
  ``harness-invoked``), each override carrying a reason. The default is stated in
  the row so a reader can tell a derived role from a curated one.
* ``external`` -- what the module reaches for: ``db`` (DuckDB/SQLite), ``http``,
  ``subprocess``, ``model`` (cobra / sklearn / scipy.optimize). Heuristic, by import
  and call pattern; it is what the role overrides are checked against.
* ``campaign_use`` -- every place the campaign record names the class: activity or
  entity records in the built provenance manifests (a text mention, reported as
  ``cited``), scripts named in replay commands that import the class (``used``), and
  the v13 decision log's ``agents_used`` with its per-agent error messages (``used``
  or ``failed``). ``campaign_outcome`` is the strongest of failed > used > cited > none.
  Names in the log that match no class are reported in ``warnings``, not dropped.
* ``contribution_map`` -- the verdict and evidence type from
  ``docs/MANUSCRIPT_CONTRIBUTION_MAP.md`` (the manuscript's inclusion record), so the
  inventory and that hand-maintained table can be compared row by row.
* ``skills`` -- skill modules under ``skills/`` that import the class.

Usage::

    uv run python scripts/build_agent_inventory.py            # (re)write both files
    uv run python scripts/build_agent_inventory.py --check    # exit 1 if stale
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
AGENTS_DIR = REPO_ROOT / "src" / "microgrowagents" / "agents"
SKILLS_DIR = REPO_ROOT / "src" / "microgrowagents" / "skills"
TAXONOMY_JSON = REPO_ROOT / "docs" / "architecture" / "architecture_taxonomy.json"
ROLES_YAML = REPO_ROOT / "docs" / "architecture" / "agent_roles.yaml"
CONTRIBUTION_MAP = REPO_ROOT / "docs" / "MANUSCRIPT_CONTRIBUTION_MAP.md"
MANIFEST_DIR = REPO_ROOT / "data" / "provenance"
V13_LOG = REPO_ROOT / "data" / "designs" / "MP_plus" / "MP_plus_v13_agentic" / "recommendations_v13_agentic.yaml"
OUT_JSON = REPO_ROOT / "docs" / "architecture" / "agent_inventory.json"
OUT_MD = REPO_ROOT / "docs" / "architecture" / "agent_inventory.md"

ROLE_CLASSES = ("deterministic-tool", "model-wrapper", "orchestrator", "harness-invoked")

#: Anything that would make a class an LLM client. Expected to match nothing.
MODEL_CALL_RE = re.compile(
    r"\b(import anthropic|from anthropic|Anthropic\(|messages\.create|import openai|from openai|"
    r"litellm|ChatCompletion|\.generate_content\(|api\.anthropic\.com|api\.openai\.com|"
    r"build_prompt|system_prompt|prompt_template)\b"
)
EXTERNAL_PATTERNS = {
    "db": re.compile(r"\bduckdb\b|\bsqlite3\b|\.duckdb\b"),
    "http": re.compile(r"\brequests\.|\bhttpx\b|urllib\.request"),
    "subprocess": re.compile(r"\bsubprocess\b"),
    "model": re.compile(r"\bcobra\b|\bsklearn\b|GaussianProcess|RandomForest|scipy\.optimize"),
}


@dataclass
class AgentRow:
    class_name: str
    module: str
    base_agent: bool
    taxonomy_category: str
    release_status: str
    calls_model: bool
    role_class: str
    role_source: str  # "default" or "override"
    role_reason: str
    external: list[str]
    campaign_use: list[str]
    campaign_outcome: str
    contribution_map_verdict: str
    contribution_map_evidence: str
    skills: list[str] = field(default_factory=list)


# ── sources ────────────────────────────────────────────────────────────────────


def _is_dataclass(node: ast.ClassDef) -> bool:
    for d in node.decorator_list:
        name = d.func if isinstance(d, ast.Call) else d
        if isinstance(name, ast.Name) and name.id == "dataclass":
            return True
        if isinstance(name, ast.Attribute) and name.attr == "dataclass":
            return True
    return False


def _is_list_record(node: ast.ClassDef) -> bool:
    """Recognize initializer-only list records without importing agent modules (#1456).

    Other methods, decorators, keywords, additional bases, and unknown class-body statements
    keep a class visible: an operational list subclass must not silently disappear.
    """
    if node.decorator_list or node.keywords or len(node.bases) != 1:
        return False
    base = node.bases[0]
    if isinstance(base, ast.Subscript):
        base = base.value
    if not isinstance(base, ast.Name) or base.id != "list":
        return False
    for stmt in node.body:
        if isinstance(stmt, ast.Pass):
            continue
        if isinstance(stmt, ast.FunctionDef) and stmt.name == "__init__":
            continue
        if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant) and isinstance(stmt.value.value, str):
            continue
        return False
    return True


def _declares_experimental(node: ast.ClassDef) -> bool:
    """``EXPERIMENTAL: ClassVar[bool] = True`` in the class body (#792)."""
    for stmt in node.body:
        target = None
        if isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
            target, value = stmt.target, stmt.value
        elif isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name):
            target, value = stmt.targets[0], stmt.value
        if target is not None and target.id == "EXPERIMENTAL":
            return isinstance(value, ast.Constant) and value.value is True
    return False


def _marker_above(src: str, node: ast.ClassDef) -> bool:
    """``# EXPERIMENTAL`` in the contiguous comment block immediately above the class.

    Per class, like the flag (#807). A module-wide substring search reports a second class
    in a marked module as marked, and counts prose that merely mentions the marker -- this
    script's own docstring, or ``base_agent.py``'s -- as one.
    """
    first = min([node.lineno] + [d.lineno for d in node.decorator_list])
    lines = src.splitlines()
    i = first - 2  # 0-based line above the class/decorator
    while i >= 0 and lines[i].lstrip().startswith("#"):
        if "# EXPERIMENTAL" in lines[i]:
            return True
        i -= 1
    return False


def _resolve_experimental(raw: dict[str, tuple[bool, set[str]]]) -> dict[str, bool]:
    """Held back if the class declares the flag or inherits it from a class under agents/
    (#808): ``EXPERIMENTAL`` is a normal class attribute and a subclass inherits it."""
    resolved: dict[str, bool] = {}

    def held(name: str, seen: frozenset[str] = frozenset()) -> bool:
        if name in resolved:
            return resolved[name]
        declares, bases = raw.get(name, (False, set()))
        if name in seen:  # a cycle cannot happen in valid Python, but do not hang on one
            return declares
        value = declares or any(held(b, seen | {name}) for b in bases if b in raw)
        resolved[name] = value
        return value

    for name in raw:
        held(name)
    return resolved


def agent_classes() -> list[tuple[str, Path, bool, str, bool]]:
    """``(class, module path, is BaseAgent subclass, module source, held back)`` for every
    class under agents/ except dataclasses, data-only list records, and BaseAgent itself. "Held back" is the
    ``EXPERIMENTAL`` flag resolved through the base chain (#808)."""
    found: list[tuple[str, Path, bool, str]] = []
    raw: dict[str, tuple[bool, set[str]]] = {}
    for p in sorted(AGENTS_DIR.rglob("*.py")):
        src = p.read_text(encoding="utf-8")
        for node in ast.walk(ast.parse(src)):
            if not isinstance(node, ast.ClassDef) or _is_dataclass(node) or _is_list_record(node):
                continue
            bases = {ast.unparse(b).rsplit(".", 1)[-1] for b in node.bases}
            raw[node.name] = (_declares_experimental(node), bases)
            if node.name != "BaseAgent":
                found.append((node.name, p, "BaseAgent" in bases, src))
    resolved = _resolve_experimental(raw)
    return [(c, p, b, src, resolved.get(c, False)) for c, p, b, src in found]


def taxonomy_categories() -> dict[str, str]:
    data = json.loads(TAXONOMY_JSON.read_text(encoding="utf-8"))
    return {a["name"]: c["name"] for c in data["categories"] for a in c["agents"]}


def role_overrides() -> dict[str, dict[str, str]]:
    if not ROLES_YAML.exists():
        return {}
    data = yaml.safe_load(ROLES_YAML.read_text(encoding="utf-8")) or {}
    out: dict[str, dict[str, str]] = {}
    for cls, spec in (data.get("overrides") or {}).items():
        if spec.get("role") not in ROLE_CLASSES:
            raise SystemExit(f"agent_roles.yaml: {cls} has role {spec.get('role')!r}, not one of {ROLE_CLASSES}")
        if not spec.get("reason"):
            raise SystemExit(f"agent_roles.yaml: {cls} override carries no reason")
        out[cls] = {"role": spec["role"], "reason": spec["reason"]}
    return out


def contribution_map_rows() -> dict[str, tuple[str, str]]:
    """``{class: (verdict, evidence)}`` from the Agents table of the contribution map."""
    rows: dict[str, tuple[str, str]] = {}
    text = CONTRIBUTION_MAP.read_text(encoding="utf-8")
    section = text.split("## Agents — contribution & verdict", 1)[-1].split("\n## ", 1)[0]
    for line in section.splitlines():
        m = re.match(r"^\|\s*([A-Za-z]+)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*$", line)
        if m and m.group(1) not in ("Agent", "---"):
            # Bold and Markdown links are flattened to their text: the generated file lives
            # in docs/architecture/, so a relative link copied from docs/ would not resolve.
            def _plain(cell: str) -> str:
                cell = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", cell)
                return re.sub(r"\*\*", "", cell).strip()
            rows[m.group(1)] = (_plain(m.group(3)), _plain(m.group(2)))
    return rows


def manifest_citations(classes: list[str]) -> tuple[dict[str, set[str]], dict[str, set[str]], list[str]]:
    """``(cited, used, warnings)``: records whose TEXT names a class (a mention, which is
    reported as ``cited``), and replayed scripts that import it (a use)."""
    cited: dict[str, set[str]] = {c: set() for c in classes}
    used: dict[str, set[str]] = {c: set() for c in classes}
    warnings: list[str] = []
    for rnd in ("round0", "round1", "round2"):
        path = MANIFEST_DIR / f"{rnd}_manifest.yaml"
        if not path.exists():
            warnings.append(f"{path.name} not built (run just build-provenance-manifest); campaign_use is incomplete")
            continue
        m = yaml.safe_load(path.read_text(encoding="utf-8"))
        for a in m.get("activities", []):
            blob = yaml.safe_dump(a)
            for c in classes:
                if re.search(rf"\b{c}\b", blob):
                    cited[c].add(a["activity_id"])
            cmd = (a.get("replay") or {}).get("command") or ""
            for s in re.findall(r"scripts/[\w/\-.]+\.py", cmd):
                sp = REPO_ROOT / s
                if not sp.exists():
                    continue
                src = sp.read_text(encoding="utf-8", errors="ignore")
                for c in classes:
                    if re.search(rf"\b{c}\b", src):
                        used[c].add(f"{a['activity_id']} (via {s})")
        for e in m.get("entities", []):
            blob = yaml.safe_dump(e)
            for c in classes:
                if re.search(rf"\b{c}\b", blob):
                    cited[c].add(e["entity_id"])
    return cited, used, warnings


def v13_log_use(classes: list[str]) -> tuple[dict[str, tuple[str, str]], list[str]]:
    """``{class: (activity ref, error message or '')}`` from the v13 decision log, and the
    ``agents_used`` names that match no class (reported, not dropped)."""
    out: dict[str, tuple[str, str]] = {}
    unmatched: list[str] = []
    if not V13_LOG.exists():
        shown = V13_LOG.relative_to(REPO_ROOT).as_posix() if V13_LOG.is_relative_to(REPO_ROOT) else str(V13_LOG)
        unmatched.append(f"SOURCE ABSENT: {shown} (data/ is local-only); v13 use and failures not derived")
        return out, unmatched
    data = yaml.safe_load(V13_LOG.read_text(encoding="utf-8"))
    meta = data.get("metadata", {})
    errors = {
        s.get("skill_name"): s.get("error_message", "")
        for s in (meta.get("provenance", {}) or {}).get("skills_used", []) or []
    }
    for name in meta.get("agents_used", []) or []:
        if name in classes:
            out[name] = ("act:r1_v13_agentic (decision log agents_used)", errors.get(name) or "")
        else:
            unmatched.append(name)
    return out, unmatched


def _imported_agent_names(src: str) -> set[str]:
    """Symbol names imported from ``microgrowagents.agents`` via ``from ... import ...`` (#1441)."""
    return {
        alias.name
        for node in ast.walk(ast.parse(src))
        if isinstance(node, ast.ImportFrom)
        and node.module is not None
        and (
            node.module == "microgrowagents.agents"
            or node.module.startswith("microgrowagents.agents.")
        )
        for alias in node.names
    }


def skills_routing(classes: list[str]) -> dict[str, list[str]]:
    out: dict[str, set[str]] = {c: set() for c in classes}
    for p in sorted(SKILLS_DIR.rglob("*.py")):
        src = p.read_text(encoding="utf-8", errors="ignore")
        names = _imported_agent_names(src)
        # The skill's registry name: the name= inside SkillMetadata(...) of a module that
        # DEFINES get_metadata. base_skill.py imports ResearchAuditor on behalf of every
        # skill and carries a SkillMetadata example in a docstring, so it is named for what
        # it is rather than for the example (#791).
        if p.name == "base_skill.py":
            label = "base_skill (every skill)"
        else:
            meta = re.search(r"SkillMetadata\(.*?name\s*=\s*['\"]([a-z0-9-]+)['\"]", src, re.S)
            label = meta.group(1) if (meta and "def get_metadata" in src) else p.relative_to(SKILLS_DIR).as_posix()
        for c in classes:
            if c in names:
                out[c].add(label)
    return {c: sorted(v) for c, v in out.items()}


# ── build ──────────────────────────────────────────────────────────────────────


def build() -> dict[str, Any]:
    found = agent_classes()
    classes = [c for c, _, _, _, _ in found]
    tax = taxonomy_categories()
    overrides = role_overrides()
    cmap = contribution_map_rows()
    cited, used_by_script, warnings = manifest_citations(classes)
    v13, unmatched = v13_log_use(classes)
    absent = [u for u in unmatched if u.startswith("SOURCE ABSENT")]
    names = [u for u in unmatched if not u.startswith("SOURCE ABSENT")]
    warnings.extend(absent)
    if names:
        warnings.append(f"v13 decision log agents_used names that match no class under agents/: {names}")
    routing = skills_routing(classes)

    rows: list[AgentRow] = []
    for cls, path, is_base, src, declares in found:
        module = path.relative_to(REPO_ROOT / "src").as_posix()
        # #792: the class flag is the machine-readable fact; the comment marker is what the
        # release audit greps. A class that carries one and not the other is a defect in the
        # record, not something to resolve silently in favour of either. The marker is read
        # per class, from the comment block above it (#807).
        node = next(
            n for n in ast.walk(ast.parse(src))
            if isinstance(n, ast.ClassDef) and n.name == cls
        )
        marked = _marker_above(src, node)
        held_back = declares
        if marked != declares:
            warnings.append(
                f"{cls}: '# EXPERIMENTAL' comment {'present' if marked else 'absent'} but "
                f"EXPERIMENTAL class flag {'set' if declares else 'unset'} -- they must agree (#792)"
            )
        if held_back:
            status = "held-back"
        elif cls in tax:
            status = "released"
        else:
            status = "not-in-taxonomy"
        external = sorted(k for k, rx in EXTERNAL_PATTERNS.items() if rx.search(src))
        # Outcome precedence: failed > used > cited > none. A text mention in a manifest
        # record is a citation; use needs a replayed script that imports the class or a
        # decision-log entry (#790).
        use = [f"{ref}: cited" for ref in sorted(cited[cls])] + [f"{ref}: used" for ref in sorted(used_by_script[cls])]
        outcome = "used" if used_by_script[cls] else ("cited" if cited[cls] else "none")
        if cls in v13:
            ref, err = v13[cls]
            use.append(f"{ref}: {'FAILED -- ' + err if err else 'used'}")
            outcome = "failed" if err else "used"
        ov = overrides.get(cls)
        verdict, evidence = cmap.get(cls, ("not in map", ""))
        rows.append(
            AgentRow(
                class_name=cls,
                module=module,
                base_agent=is_base,
                taxonomy_category=tax.get(cls, "not listed"),
                release_status=status,
                calls_model=bool(MODEL_CALL_RE.search(src)),
                role_class=ov["role"] if ov else "deterministic-tool",
                role_source="override" if ov else "default",
                role_reason=ov["reason"] if ov else "",
                external=external,
                campaign_use=use,
                campaign_outcome=outcome,
                contribution_map_verdict=verdict,
                contribution_map_evidence=evidence,
                skills=routing[cls],
            )
        )
    unknown_overrides = sorted(set(overrides) - set(classes))
    if unknown_overrides:
        raise SystemExit(f"agent_roles.yaml names classes that do not exist: {unknown_overrides}")

    summary = {
        "classes": len(rows),
        "base_agent_subclasses": sum(r.base_agent for r in rows),
        "in_taxonomy": sum(r.taxonomy_category != "not listed" for r in rows),
        "released": sum(r.release_status == "released" for r in rows),
        "held_back": sum(r.release_status == "held-back" for r in rows),
        "not_in_taxonomy": sum(r.release_status == "not-in-taxonomy" for r in rows),
        "calls_model": sum(r.calls_model for r in rows),
        "campaign_used": sorted(r.class_name for r in rows if r.campaign_outcome == "used"),
        "campaign_failed": sorted(r.class_name for r in rows if r.campaign_outcome == "failed"),
        "campaign_cited_only": sorted(r.class_name for r in rows if r.campaign_outcome == "cited"),
        "campaign_none": sum(r.campaign_outcome == "none" for r in rows),
        "role_classes": {rc: sorted(r.class_name for r in rows if r.role_class == rc) for rc in ROLE_CLASSES},
    }
    return {
        "_generated_by": "scripts/build_agent_inventory.py -- GENERATED, do not hand-edit; see the docstring",
        "summary": summary,
        "warnings": warnings,
        "agents": [asdict(r) for r in rows],
    }


def render_md(inv: dict[str, Any]) -> str:
    s = inv["summary"]
    lines = [
        "# Agent inventory (GENERATED — do not hand-edit)",
        "",
        "Generated by `scripts/build_agent_inventory.py` (#726); `--check` fails when this file is stale.",
        "One row per class under `src/microgrowagents/agents/`, excluding dataclasses, data-only list records,",
        "and `BaseAgent` itself. The exact exclusions and column sources are in the script docstring.",
        "",
        f"**{s['classes']} classes**: {s['base_agent_subclasses']} subclass `BaseAgent`; {s['in_taxonomy']} are in the",
        f"Figure 1 taxonomy ({s['released']} released), {s['held_back']} carry the `# EXPERIMENTAL` held-back marker,",
        f"{s['not_in_taxonomy']} are in code but in neither list. **{s['calls_model']} construct a prompt or call a model.**",
        f"Campaign record names **{len(s['campaign_used'])}** as used ({', '.join(s['campaign_used']) or 'none'}) and",
        f"**{len(s['campaign_failed'])}** as failed ({', '.join(s['campaign_failed']) or 'none'}); "
        f"{len(s['campaign_cited_only'])} are only mentioned in a record's text ({', '.join(s['campaign_cited_only']) or 'none'}); "
        f"{s['campaign_none']} are cited nowhere in it.",
        "",
        "*`calls model` is a regex over each module for LLM SDK imports, known model endpoints and",
        "prompt-construction identifiers. It cannot see a model call made through a generic HTTP client",
        "to an endpoint it does not name; read the `external` column's `http` flag beside it. `held-back`",
        "keys on the release audit's `# EXPERIMENTAL` comment marker. Campaign use: `used` needs a replayed",
        "script that imports the class or a decision-log entry; a text mention in a record is `cited`.*",
        "",
    ]
    if inv["warnings"]:
        lines += ["> ⚠️ " + w for w in inv["warnings"]] + [""]
    lines += [
        "| class | BaseAgent | taxonomy | release | role (source) | calls model | external | campaign use | contribution map | skills |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in inv["agents"]:
        use = "<br>".join(r["campaign_use"]) or "—"
        role = f"{r['role_class']} ({r['role_source']})"
        lines.append(
            f"| `{r['class_name']}` | {'yes' if r['base_agent'] else 'no'} | {r['taxonomy_category']} | {r['release_status']} | "
            f"{role} | {'YES' if r['calls_model'] else 'no'} | {', '.join(r['external']) or '—'} | {use} | "
            f"{r['contribution_map_verdict']} | {', '.join(r['skills']) or '—'} |"
        )
    lines += ["", "## Role overrides (curated, with reasons)", ""]
    for r in inv["agents"]:
        if r["role_source"] == "override":
            lines.append(f"- `{r['class_name']}` → **{r['role_class']}**: {r['role_reason']}")
    lines.append("")
    return "\n".join(lines)


RECORD_FIELDS = ("campaign_use", "campaign_outcome")
RECORD_SUMMARY_PREFIX = "campaign_"


def sources_absent(inv: dict[str, Any]) -> list[str]:
    """Record sources this environment lacks (manifests not built, data/ not present)."""
    return [w for w in inv["warnings"] if "not built" in w or "SOURCE ABSENT" in w]


def code_derived_view(inv: dict[str, Any]) -> dict[str, Any]:
    """The inventory with every record-derived field removed: what --check can hold an
    environment to when that environment cannot see the campaign record."""
    view = json.loads(json.dumps(inv))
    view.pop("warnings", None)
    view["summary"] = {k: v for k, v in view["summary"].items() if not k.startswith(RECORD_SUMMARY_PREFIX)}
    for row in view["agents"]:
        for f in RECORD_FIELDS:
            row.pop(f, None)
    return view


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="exit 1 if the committed inventory differs from a fresh derivation")
    args = ap.parse_args(argv)
    inv = build()
    js = json.dumps(inv, indent=2, ensure_ascii=False) + "\n"
    md = render_md(inv)
    if args.check:
        if not OUT_JSON.exists() or not OUT_MD.exists():
            print("STALE agent inventory: not generated -- run: uv run python scripts/build_agent_inventory.py", file=sys.stderr)
            return 1
        absent = sources_absent(inv)
        if absent:
            # CI and fresh clones have no data/ tree and may have no manifests: hold them to
            # the code-derived columns, and say so, rather than fail on what they cannot see.
            committed = json.loads(OUT_JSON.read_text(encoding="utf-8"))
            if code_derived_view(committed) != code_derived_view(inv):
                print("STALE agent inventory (code-derived columns differ) -- run: uv run python scripts/build_agent_inventory.py", file=sys.stderr)
                return 1
            print(f"agent inventory is current on code-derived columns -- {inv['summary']['classes']} classes; "
                  f"campaign columns NOT checked here: {absent}")
            return 0
        stale = []
        if OUT_JSON.read_text(encoding="utf-8") != js:
            stale.append(OUT_JSON.relative_to(REPO_ROOT).as_posix())
        if OUT_MD.read_text(encoding="utf-8") != md:
            stale.append(OUT_MD.relative_to(REPO_ROOT).as_posix())
        if stale:
            print(f"STALE agent inventory: {stale} -- run: uv run python scripts/build_agent_inventory.py", file=sys.stderr)
            return 1
        print(f"agent inventory is current -- {inv['summary']['classes']} classes")
        return 0
    OUT_JSON.write_text(js, encoding="utf-8")
    OUT_MD.write_text(md, encoding="utf-8")
    for w in inv["warnings"]:
        print(f"warning: {w}", file=sys.stderr)
    s = inv["summary"]
    print(
        f"wrote {OUT_JSON.relative_to(REPO_ROOT)} and .md: {s['classes']} classes, "
        f"{s['calls_model']} call a model, campaign used {s['campaign_used']}, failed {s['campaign_failed']}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
