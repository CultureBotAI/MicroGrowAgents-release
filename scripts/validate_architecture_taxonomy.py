#!/usr/bin/env python3
"""Extract and validate the MicroGrowAgents agent/skill taxonomy.

Single source of truth: ``docs/AGENTS_SKILLS_TOOLS.md``. This script parses that
document into a canonical taxonomy (7 functional agent categories, the agents in
each, and the skill groups/skills), cross-checks every agent against the live
code under ``src/microgrowagents/agents/``, and emits a machine-readable JSON
(``docs/architecture/architecture_taxonomy.json``) used as the canonical agent
taxonomy (7 categories / 24 agents / 43 skills — the manuscript-release set, the
skill count generated from the code registry with a scientific / infrastructure /
development-meta breakdown (#721);
held-back experimental capabilities are tracked in
``docs/MANUSCRIPT_RELEASE_FUNCTIONALITY_AUDIT.md`` §8).

It is the automated backstop behind manuscript Figure 1: run it in CI / the test
suite to guarantee the reference doc and the code never silently drift apart, and
to validate the conceptual framework figure against its spec
(``docs/architecture/architecture_concept.json``, rendered by
``scripts/generate_architecture_fig1_concept.py``).

Usage::

    # Validate the doc, cross-check code, (re)write the taxonomy JSON
    uv run python scripts/validate_architecture_taxonomy.py

    # Additionally validate that the conceptual figure renders all layers + boxes
    uv run python scripts/validate_architecture_taxonomy.py --check-concept-svg \\
        docs/architecture/microgrow_agents_architecture_fig1_concept.svg

    # Parse/validate only, do not (re)write the JSON
    uv run python scripts/validate_architecture_taxonomy.py --no-write

Exit code is non-zero if any invariant fails, so it doubles as a CI gate.

>>> tax = parse_taxonomy(DOC_PATH)
>>> tax.n_categories
7
>>> tax.n_agents
24
>>> [c.name for c in tax.categories][0]
'Knowledge & Database'
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DOC_PATH = REPO_ROOT / "docs" / "AGENTS_SKILLS_TOOLS.md"
AGENTS_DIR = REPO_ROOT / "src" / "microgrowagents" / "agents"
TAXONOMY_JSON = REPO_ROOT / "docs" / "architecture" / "architecture_taxonomy.json"
CONCEPT_JSON = REPO_ROOT / "docs" / "architecture" / "architecture_concept.json"

# Manuscript Figure 1 caption asserts these. Pinned so a drift fails loudly.
# These are the manuscript-RELEASE counts: experimental (held-back) capabilities
# are excluded. See docs/MANUSCRIPT_RELEASE_FUNCTIONALITY_AUDIT.md §8.
EXPECTED_CATEGORIES = 7
EXPECTED_AGENTS = 24
# Canonical skill count = SkillRegistry.discover_skills(include_experimental=False)
# (collision-free, release set). The Figure 1 caption asserts this number, so it is
# pinned here AND recomputed from the registry at run time (#721): validate() fails
# if the two disagree, and the JSON's "skills" is the live registry count, never the
# pin. The doc's "## Skills by Category" catalog must list exactly the registry's
# release set -- validate() fails on any difference -- so the three numbers that used
# to be written side by side (43 / 45 / 44) now have one meaning each and are labelled.
EXPECTED_SKILLS = 43

# The headline denominator mixes "things this system can do to microbiology" with
# "things it can do to its own source code" (#721). Every registry category maps to
# exactly one bucket; an unmapped category is a validation failure, not a guess.
SKILL_BUCKETS: dict[str, str] = {
    "simple": "scientific",
    "analysis": "scientific",
    "analysis/experimental": "scientific",
    "workflow": "scientific",
    "utility": "infrastructure",
    "development": "development_meta",
    "meta": "development_meta",
}
BUCKET_ORDER = ("scientific", "infrastructure", "development_meta")


def registry_release_skills() -> dict[str, str]:
    """``{skill name: registry category}`` for the manuscript-release set, from the
    registry the runtime actually uses (not the Markdown catalog, not a constant)."""
    from microgrowagents.skills.registry import SkillRegistry

    reg = SkillRegistry()
    reg.discover_skills(include_experimental=False)
    return {name: reg.get_metadata(name).category for name in reg.get_all_skills()}


def skill_breakdown(release: dict[str, str]) -> dict[str, int]:
    """Release count split into the buckets above; keys are stable for the JSON."""
    out = {b: 0 for b in BUCKET_ORDER}
    for name, cat in release.items():
        if cat not in SKILL_BUCKETS:
            raise ValueError(f"registry category {cat!r} (skill {name!r}) has no bucket in SKILL_BUCKETS")
        out[SKILL_BUCKETS[cat]] += 1
    return out

# Section anchors in the reference doc.
_AGENTS_START = "## Core Agents"
_SKILLS_START = "## Skills by Category"
_SKILLS_END = "## Analysis Scripts and Tools"

_CATEGORY_RE = re.compile(r"^### (.*?) Agents\s*$")
_AGENT_RE = re.compile(r"^#### \d+\. \*\*([A-Za-z0-9_]+)\*\* \(`([^`]+)`\)")
_SKILL_GROUP_RE = re.compile(r"^### (.+?)\s*$")
_SKILL_RE = re.compile(r"^#### \*\*([a-z0-9-]+)\*\*")


@dataclass
class Category:
    name: str
    agents: list[dict] = field(default_factory=list)  # {"name":..., "file":...}


@dataclass
class SkillGroup:
    name: str
    skills: list[str] = field(default_factory=list)


@dataclass
class Taxonomy:
    categories: list[Category]
    skill_groups: list[SkillGroup]

    @property
    def n_categories(self) -> int:
        return len(self.categories)

    @property
    def n_agents(self) -> int:
        return sum(len(c.agents) for c in self.categories)

    @property
    def skills_listed(self) -> int:
        """Total skill entries as written (matches the doc's literal count)."""
        return sum(len(g.skills) for g in self.skill_groups)

    @property
    def skills_unique(self) -> int:
        """Distinct skill slugs (de-duplicates cross-referenced listings)."""
        return len({s for g in self.skill_groups for s in g.skills})

    @property
    def duplicate_skills(self) -> list[str]:
        seen: dict[str, int] = {}
        for g in self.skill_groups:
            for s in g.skills:
                seen[s] = seen.get(s, 0) + 1
        return sorted(s for s, n in seen.items() if n > 1)

    @property
    def catalog_skills(self) -> set[str]:
        return {s for g in self.skill_groups for s in g.skills}

    def to_dict(self) -> dict:
        release = registry_release_skills()
        breakdown = skill_breakdown(release)
        return {
            "categories": [asdict(c) for c in self.categories],
            "skill_groups": [asdict(g) for g in self.skill_groups],
            "counts": {
                "categories": self.n_categories,
                "agents": self.n_agents,
                # The one authoritative skill count: the registry's release set (#721).
                "skills": len(release),
                "skills_scientific": breakdown["scientific"],
                "skills_infrastructure": breakdown["infrastructure"],
                "skills_development_meta": breakdown["development_meta"],
                # The Markdown catalog, labelled for what it is: it must enumerate the
                # same set (validate() enforces it); "listed" exceeds "unique" only by
                # deliberate cross-listings, named in duplicate_skills.
                "doc_catalog_unique": self.skills_unique,
                "doc_catalog_listed": self.skills_listed,
            },
            "counts_note": (
                "skills is generated from SkillRegistry.discover_skills(include_experimental=False) "
                "and equals skills_scientific + skills_infrastructure + skills_development_meta; "
                "the scientific bucket is the headline capability count, the other two are "
                "utilities and skills that act on this repository's own source. "
                "doc_catalog_* describe docs/AGENTS_SKILLS_TOOLS.md's enumeration of the same set."
            ),
            "skill_buckets": {b: sorted(n for n, c in release.items() if SKILL_BUCKETS[c] == b) for b in BUCKET_ORDER},
            "duplicate_skills": self.duplicate_skills,
        }


def _slice(lines: list[str], start: str, end: str | None) -> list[str]:
    """Return lines strictly between the ``start`` and ``end`` headings."""
    s = next(i for i, ln in enumerate(lines) if ln.strip() == start)
    if end is None:
        return lines[s + 1 :]
    e = next(i for i, ln in enumerate(lines) if i > s and ln.strip() == end)
    return lines[s + 1 : e]


def parse_taxonomy(doc_path: Path = DOC_PATH) -> Taxonomy:
    """Parse the reference doc into a :class:`Taxonomy`."""
    lines = doc_path.read_text(encoding="utf-8").splitlines()

    # --- Agents: 7 "### X Agents" categories, each with "#### N. **Name** (`file`)"
    categories: list[Category] = []
    current: Category | None = None
    for ln in _slice(lines, _AGENTS_START, _SKILLS_START):
        mc = _CATEGORY_RE.match(ln)
        if mc:
            current = Category(name=mc.group(1).strip())
            categories.append(current)
            continue
        ma = _AGENT_RE.match(ln)
        if ma and current is not None:
            current.agents.append({"name": ma.group(1), "file": ma.group(2)})

    # --- Skills: "### Group" with "#### **slug** (...)"
    skill_groups: list[SkillGroup] = []
    cur_g: SkillGroup | None = None
    for ln in _slice(lines, _SKILLS_START, _SKILLS_END):
        mg = _SKILL_GROUP_RE.match(ln)
        if mg:
            cur_g = SkillGroup(name=mg.group(1).strip())
            skill_groups.append(cur_g)
            continue
        ms = _SKILL_RE.match(ln)
        if ms and cur_g is not None:
            cur_g.skills.append(ms.group(1))

    # A doc section that documents only non-skills (a helper function, a Markdown skill,
    # the executor) is not a skill group; emitting it empty reads as a missing entry.
    skill_groups = [g for g in skill_groups if g.skills]
    return Taxonomy(categories=categories, skill_groups=skill_groups)


def cross_check_code(tax: Taxonomy) -> list[str]:
    """Return a list of problems where doc agents don't match live code."""
    problems: list[str] = []
    py_files = {p.name for p in AGENTS_DIR.rglob("*.py")}
    sources = {p.name: p.read_text(encoding="utf-8") for p in AGENTS_DIR.rglob("*.py")}
    for cat in tax.categories:
        for agent in cat.agents:
            fname, cls = agent["file"], agent["name"]
            if fname not in py_files:
                problems.append(f"missing file: {fname} (agent {cls})")
                continue
            if not re.search(rf"^class {re.escape(cls)}\b", sources[fname], re.M):
                problems.append(f"class {cls} not defined in {fname}")
    return problems


def validate(tax: Taxonomy) -> list[str]:
    """Return a list of hard-invariant failures (empty == all good)."""
    failures: list[str] = []
    if tax.n_categories != EXPECTED_CATEGORIES:
        failures.append(f"expected {EXPECTED_CATEGORIES} categories, got {tax.n_categories}")
    if tax.n_agents != EXPECTED_AGENTS:
        failures.append(f"expected {EXPECTED_AGENTS} agents, got {tax.n_agents}")
    failures.extend(cross_check_code(tax))
    failures.extend(cross_check_counts(tax))
    return failures


def cross_check_counts(tax: Taxonomy, concept: dict | None = None) -> list[str]:
    """The registry count must match the Figure 1 pin, every registry category must
    map to a bucket, the doc catalog must enumerate exactly the registry set, and the
    concept spec's legend totals must equal the generated counts (#721)."""
    problems: list[str] = []
    release = registry_release_skills()
    if len(release) != EXPECTED_SKILLS:
        problems.append(f"registry release set has {len(release)} skills; Figure 1 pin is {EXPECTED_SKILLS}")
    totals = (concept if concept is not None else load_concept()).get("totals", {})
    expected_totals = {"agents": tax.n_agents, "skills": len(release), "categories": tax.n_categories}
    for key, want in expected_totals.items():
        if totals.get(key) != want:
            problems.append(f"architecture_concept.json totals.{key} = {totals.get(key)!r}; generated count is {want}")
    unmapped = sorted({c for c in release.values() if c not in SKILL_BUCKETS})
    if unmapped:
        problems.append(f"registry categories with no bucket in SKILL_BUCKETS: {unmapped}")
    only_doc = sorted(tax.catalog_skills - set(release))
    only_reg = sorted(set(release) - tax.catalog_skills)
    if only_doc:
        problems.append(f"catalog lists skills the registry's release set does not have: {only_doc}")
    if only_reg:
        problems.append(f"registry release skills missing from the catalog: {only_reg}")
    return problems


def _normalized_svg_text(svg_path: Path) -> str:
    """SVG text with tags stripped, entities unescaped, whitespace removed."""
    raw = svg_path.read_text(encoding="utf-8")
    text = html.unescape(re.sub(r"<[^>]+>", "", raw))
    return re.sub(r"\s+", "", text).lower()


def load_concept(path: Path = CONCEPT_JSON) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def validate_concept(concept: dict) -> list[str]:
    """Hard invariants on the conceptual spec itself (not the SVG)."""
    failures: list[str] = []
    layers = concept.get("layers", [])
    names = [ly["name"] for ly in layers]
    # The conceptual framework must convey the input→agents→tasks→learn arc.
    required = ["DATA SOURCES", "TASKS", "EXPERIMENTAL DESIGN", "EXPERIMENTAL ANALYSIS"]
    for token in required:
        if not any(token in n for n in names):
            failures.append(f"conceptual layer missing: a layer containing '{token}'")
    # Cross-cutting auditor must be present somewhere.
    cc = concept.get("cross_cutting", {}).get("box")
    if cc and not any(cc in ly["boxes"] for ly in layers):
        failures.append(f"cross-cutting box '{cc}' not found in any layer")
    # Feedback endpoints must reference real layers (the DBTL loop).
    fb = concept.get("feedback", {})
    for end in ("from", "to"):
        if fb.get(end) and fb[end] not in names:
            failures.append(f"feedback {end!r} references unknown layer: {fb.get(end)}")
    return failures


def check_concept_svg(concept: dict, svg_path: Path) -> list[str]:
    """Validate a conceptual SVG renders every layer title and every box label.

    This is the figure check for the conceptual Figure 1 — it asserts the
    framework's *conceptual parts* are present (every layer and every box),
    rather than enumerating all 29 agent class names (which the conceptual
    figure intentionally does not list).
    """
    if not svg_path.exists():
        return [f"SVG not found: {svg_path}"]
    norm = _normalized_svg_text(svg_path)

    def present(label: str) -> bool:
        return re.sub(r"\s+", "", label).lower() in norm

    problems: list[str] = []
    for layer in concept["layers"]:
        if not present(layer["name"]):
            problems.append(f"layer title missing from SVG: {layer['name']}")
        for box in layer["boxes"]:
            if not present(box):
                problems.append(f"box label missing from SVG: {box}")
    return problems


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check-concept-svg", type=Path,
                    help="Validate this SVG against the conceptual framework spec "
                         "(architecture_concept.json): all layers + boxes present.")
    ap.add_argument("--no-write", action="store_true", help="Do not (re)write the taxonomy JSON.")
    ap.add_argument("--quiet", action="store_true", help="Only print on failure.")
    args = ap.parse_args()

    tax = parse_taxonomy()
    failures = validate(tax)

    if not args.quiet:
        print("=" * 70)
        print("MicroGrowAgents architecture taxonomy")
        print("=" * 70)
        for cat in tax.categories:
            print(f"  {cat.name:<28} {len(cat.agents)} agents: "
                  f"{', '.join(a['name'] for a in cat.agents)}")
        print(f"\n  categories : {tax.n_categories}")
        print(f"  agents     : {tax.n_agents}")
        release = registry_release_skills()
        breakdown = skill_breakdown(release)
        print(f"  skills     : {len(release)} (registry release set) = "
              + " + ".join(f"{breakdown[b]} {b}" for b in BUCKET_ORDER))
        print(f"  catalog    : {tax.skills_unique} unique ({tax.skills_listed} listed)")
        if tax.duplicate_skills:
            print(f"  duplicate skill listings: {', '.join(tax.duplicate_skills)}")

    if not args.no_write:
        TAXONOMY_JSON.parent.mkdir(parents=True, exist_ok=True)
        TAXONOMY_JSON.write_text(json.dumps(tax.to_dict(), indent=2) + "\n", encoding="utf-8")
        if not args.quiet:
            print(f"\n  wrote: {TAXONOMY_JSON.relative_to(REPO_ROOT)}")

    if args.check_concept_svg:
        concept = load_concept()
        failures.extend(validate_concept(concept))
        concept_problems = check_concept_svg(concept, args.check_concept_svg)
        if concept_problems:
            failures.extend(concept_problems)
        elif not args.quiet:
            n_layers = len(concept["layers"])
            n_boxes = sum(len(ly["boxes"]) for ly in concept["layers"])
            print(f"\n  concept SVG OK: {args.check_concept_svg} renders all "
                  f"{n_layers} layers and {n_boxes} boxes")

    if failures:
        print("\nVALIDATION FAILED:", file=sys.stderr)
        for f in failures:
            print(f"  ✗ {f}", file=sys.stderr)
        return 1
    if not args.quiet:
        print("\n✓ all invariants passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
