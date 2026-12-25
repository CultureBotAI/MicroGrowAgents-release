"""CI drift guard (#27): current-state docs must cite the canonical release counts.

The manuscript-release counts are code-derived and must appear verbatim in the
current-state reference docs, so a registry change cannot silently leave the docs
stale (the drift that motivated #24).

  release agents = the ``AGENTS_SKILLS_TOOLS.md`` catalog count parsed by the
                   taxonomy validator (``tax.n_agents``; cross-checked against the
                   live code in ``tests/test_architecture_taxonomy.py``).
  release skills = ``SkillRegistry.discover_skills(include_experimental=False)``.

Only the **manuscript-release** counts are guarded (the "only numbers that may
appear in the manuscript / Figure 1"); the full registry total is internal. The
audit report's broader inventory (``docs/AUDIT_REPORT_BBOP_SKILLS.md``) and other
point-in-time reports are intentionally exempt — they document a different,
broader inventory.

``README.md`` is guarded since #2327: it counted the files under ``skills/``, which
is a different thing from the registered skills and had drifted from both.
"""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

import pytest

from microgrowagents.skills.registry import SkillRegistry

REPO = Path(__file__).resolve().parents[1]

# Current-state docs that must track the code counts. Point-in-time reports and the
# audit's broader inventory are deliberately NOT listed.
GUARDED_DOCS = [
    "README.md",  # it gave a count of files, 62, where the release has 43 skills (#2327)
    "docs/GETTING_STARTED.md",
    "docs/AGENTS_SKILLS_TOOLS.md",
]


def _load_validator():
    script = REPO / "scripts" / "validate_architecture_taxonomy.py"
    spec = importlib.util.spec_from_file_location("validate_architecture_taxonomy", script)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    # Register before exec so @dataclass can resolve annotations via sys.modules.
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def _release_counts() -> tuple[int, int]:
    release_agents = _load_validator().parse_taxonomy().n_agents
    release_skills = SkillRegistry().discover_skills(include_experimental=False)
    return release_agents, release_skills


def test_docs_cite_canonical_release_counts():
    """Each guarded doc must cite the code-derived release agent + skill counts."""
    agents, skills = _release_counts()
    for rel in GUARDED_DOCS:
        text = (REPO / rel).read_text(encoding="utf-8")
        assert f"{agents} agents" in text, (
            f"{rel} does not cite the release agent count '{agents} agents' — "
            "count drifted or the doc is stale."
        )
        assert f"{skills} skills" in text, (
            f"{rel} does not cite the release skill count '{skills} skills' — "
            "count drifted or the doc is stale."
        )


#: A count of agents or skills written number first, as in "62 user-facing Python skills",
#: "29 specialized agent classes" or "66 skill modules"; at most two words may come between.
_NUMBER_FIRST = re.compile(r"(?<![\w.#])(\d+)\*{0,2}\s+(?:[\w-]+\s+){0,2}?(skills?|agents?)\b", re.IGNORECASE)
#: The same written after the name, as a heading had it: "Python Skills (62)".
_NUMBER_LAST = re.compile(r"\b(skills?|agents?)\*{0,2}\s*\((\d+)\)", re.IGNORECASE)


def stated_counts(text: str) -> list[tuple[str, int]]:
    """Every count of agents or skills that `text` states, as ("agents" or "skills", number)."""
    found = [(m.start(), m.group(2), m.group(1)) for m in _NUMBER_FIRST.finditer(text)]
    found += [(m.start(), m.group(1), m.group(2)) for m in _NUMBER_LAST.finditer(text)]
    return [("skills" if kind.lower().startswith("skill") else "agents", int(number))
            for _, kind, number in sorted(found)]


@pytest.mark.parametrize("text, counts", [
    ("**29 specialized agent classes**, **62 user-facing\nPython skills**", [("agents", 29), ("skills", 62)]),
    ("### Python Skills (62)", [("skills", 62)]),
    ("│   ├── skills/    # 52 user-facing skills (64 .py modules)", [("skills", 52)]),
    ("66 skill modules organised under `src/`", [("skills", 66)]),
    ("provides **24 agents** and\n**43 skills**", [("agents", 24), ("skills", 43)]),
    ("The full test suite is ~2000 tests across the agents, skills, chemistry", []),
    ("and **22 Claude Code slash commands**", []),
    ("download v1.0.0 -R CultureBotAI/MicroGrowAgents, see #27 skills", []),
])
def test_a_stated_count_of_agents_or_skills_is_found(text: str, counts: list[tuple[str, int]]) -> None:
    assert stated_counts(text) == counts


def test_the_readme_states_no_count_of_agents_or_skills_but_the_release_counts():
    """The right numbers being present is not enough: the README gave 43 skills in one section and
    52 in another (#2332). It may state the two release counts and no other total; the full
    registry and the per-pipeline counts are in docs/AGENTS_SKILLS_TOOLS.md."""
    agents, skills = _release_counts()
    stated = stated_counts((REPO / "README.md").read_text(encoding="utf-8"))
    other = [count for count in stated if count not in {("agents", agents), ("skills", skills)}]
    assert not other, (
        f"README.md states {other}; it may give only the release counts ({agents} agents, "
        f"{skills} skills). Put any other total in docs/AGENTS_SKILLS_TOOLS.md and link to it.")


def test_release_is_a_strict_subset_of_registry():
    """Sanity: the release counts are below the full registry totals."""
    _, release_skills = _release_counts()
    registry_skills = SkillRegistry().discover_skills()  # includes experimental
    assert release_skills < registry_skills
