"""Code-grounded canonical skill count + no-collision guarantee.

The canonical skill count is `SkillRegistry.discover_skills()`, and it must be
*collision-free*: every registered skill has a unique name. A name collision
(two classes registering the same name) both inflates the count and silently
shadows one skill in the registry — that's the bug that produced the bogus "59"
(a deprecated `recommend-media` shim colliding with the real skill). This test
pins the count at 58 and fails if a collision or drift reappears.

Run: ``uv run pytest tests/test_skill_count.py -v``
"""
from __future__ import annotations

import collections
import importlib
import inspect
import os
from pathlib import Path

from microgrowagents.skills.base_skill import BaseSkill
from microgrowagents.skills.registry import SkillRegistry

EXPECTED_SKILLS = 60

# Manuscript-release count: skills exercised to produce documented results.
# Equals EXPECTED_SKILLS minus the experimental (held-back) skills. See
# docs/MANUSCRIPT_RELEASE_FUNCTIONALITY_AUDIT.md §8 (removal tracker).
EXPECTED_RELEASE_SKILLS = 43

# The skills held back from the v1.0.0 manuscript release (experimental=True).
# Pinned so the removal set cannot silently grow or shrink. Includes post-release
# tooling that is not a manuscript capability (manuscript-contribution-review).
EXPECTED_EXPERIMENTAL_SKILLS = {
    "manuscript-contribution-review",
    "search-literature",
    "reconcile-growth-predictions",
    "analyze-gaps",
    "analyze-carbon-sources",
    "check-carbon-sources",
    "compare-gap-fba",
    "compare-auxotrophy-methods",
    "analyze-nitrogen-sources",
    "analyze-metabolic-requirements",
    "predict-growth-cub",
    "predict-growth-hybrid",
    "analyze-limitations",
    "growth-prediction-dashboard",
    "analyze-phosphate-sources",
    "analyze-sulfur-sources",
    "analyze-reasoning-trace",
}


def _discovered_names() -> list[str]:
    """All BaseSkill metadata names found by the registry's own discovery logic."""
    _skills_mod = importlib.import_module("microgrowagents.skills")
    assert _skills_mod.__file__ is not None
    base = os.path.dirname(_skills_mod.__file__)
    src = Path(base).parent.parent
    names: list[str] = []
    for py in Path(base).rglob("*.py"):
        if py.name.startswith("_") or py.name == "base_skill.py":
            continue
        module_path = str(py.relative_to(src).with_suffix("")).replace(os.sep, ".")
        try:
            module = importlib.import_module(module_path)
        except Exception:
            continue
        for _, obj in inspect.getmembers(module, inspect.isclass):
            if issubclass(obj, BaseSkill) and obj is not BaseSkill and obj.__module__ == module_path:
                try:
                    names.append(obj().get_metadata().name)
                except Exception:
                    pass
    return names


def test_registry_skill_count_is_canonical():
    assert SkillRegistry().discover_skills() == EXPECTED_SKILLS


def test_manuscript_release_skill_count():
    """The manuscript-release set excludes experimental skills."""
    reg = SkillRegistry()
    assert reg.discover_skills(include_experimental=False) == EXPECTED_RELEASE_SKILLS


def test_experimental_skill_set_is_pinned():
    """The exact held-back (experimental) skills are locked to the audit set."""
    reg = SkillRegistry()
    reg.discover_skills()
    experimental = {
        name for name, meta in reg._metadata_cache.items() if meta.experimental
    }
    assert experimental == EXPECTED_EXPERIMENTAL_SKILLS
    assert (
        EXPECTED_SKILLS - len(EXPECTED_EXPERIMENTAL_SKILLS) == EXPECTED_RELEASE_SKILLS
    )


def test_no_duplicate_skill_names():
    """No two skill classes may register the same name (the collision bug)."""
    names = _discovered_names()
    dupes = [n for n, c in collections.Counter(names).items() if c > 1]
    assert dupes == [], f"skill name collisions: {dupes}"


def test_discover_matches_unique_registered():
    """discover_skills() must equal the number of unique registered names."""
    reg = SkillRegistry()
    discovered = reg.discover_skills()
    unique = len(reg._skills)
    assert discovered == unique == EXPECTED_SKILLS
