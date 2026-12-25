"""
Skill registry for discovery and management.

Provides central registry for:
- Auto-discovery of skills via directory scanning
- Metadata indexing for fast lookup
- Dependency graph construction
- Auto-activation based on triggers
- Skill versioning and compatibility
"""

import os
import importlib
import inspect
from pathlib import Path
from typing import Dict, List, Optional, Type
from collections import defaultdict

from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata
from microgrowagents.failures import report_degraded_operation


class SkillRegistry:
    """
    Central registry for skill discovery and management.

    Features:
    - Auto-discovery of skills via directory scanning
    - Metadata indexing for fast lookup
    - Dependency graph construction
    - Auto-activation based on triggers
    - Skill versioning and compatibility

    Examples:
        >>> registry = SkillRegistry()
        >>> count = registry.discover_skills()
        >>> count >= 0
        True
    """

    def __init__(self):
        """Initialize the skill registry."""
        self._skills: Dict[str, Type[BaseSkill]] = {}
        self._metadata_cache: Dict[str, SkillMetadata] = {}
        self._category_index: Dict[str, List[str]] = defaultdict(list)
        self._trigger_index: Dict[str, List[str]] = defaultdict(list)
        self._dependency_graph: Dict[str, List[str]] = {}

    def discover_skills(
        self, base_path: Optional[str] = None, include_experimental: bool = True
    ) -> int:
        """
        Auto-discover skills from directory structure.

        Scans skill directories and imports skill classes.

        Args:
            base_path: Optional base path (defaults to package skills directory)
            include_experimental: If False, skills whose metadata has
                ``experimental=True`` are skipped. Experimental skills were not
                exercised to produce documented results for the v1.0.0 manuscript
                release (see docs/MANUSCRIPT_RELEASE_FUNCTIONALITY_AUDIT.md); pass
                ``False`` to enumerate only the manuscript-release capability set.

        Returns:
            Number of skills discovered

        Examples:
            >>> registry = SkillRegistry()
            >>> count = registry.discover_skills()
            >>> count >= 0
            True
        """
        if base_path is None:
            # Use package skills directory
            skills_module = importlib.import_module("microgrowagents.skills")
            assert skills_module.__file__ is not None
            base_path = os.path.dirname(skills_module.__file__)

        discovered = 0

        # Scan all Python files in skills directory (recursively)
        for py_file in Path(base_path).rglob("*.py"):
            if py_file.name.startswith("_") or py_file.name == "base_skill.py":
                continue

            # Convert file path to module path
            # Get path relative to src/ directory (parent of microgrowagents)
            src_dir = Path(base_path).parent.parent
            relative_path = py_file.relative_to(src_dir)
            module_path = str(relative_path.with_suffix("")).replace(os.sep, ".")

            try:
                module = importlib.import_module(module_path)

                # Find BaseSkill subclasses
                for name, obj in inspect.getmembers(module, inspect.isclass):
                    if (
                        issubclass(obj, BaseSkill)
                        and obj is not BaseSkill
                        and obj.__module__ == module_path
                    ):
                        if self.register_skill(
                            obj, include_experimental=include_experimental
                        ):
                            discovered += 1

            except Exception as error:
                # Skip modules that can't be imported
                report_degraded_operation(
                    "skills.registry.discover_module", error,
                    module=module_path,
                )
                continue

        return discovered

    def register_skill(
        self, skill_class: Type[BaseSkill], include_experimental: bool = True
    ) -> bool:
        """
        Register a skill class.

        Args:
            skill_class: Skill class to register
            include_experimental: If False, an ``experimental=True`` skill is not
                registered (returns False without side effects).

        Returns:
            True if the skill was registered, False if it was skipped.
        """
        # Get metadata from skill
        try:
            skill_instance = skill_class()
            metadata = skill_instance.get_metadata()
        except Exception as error:
            # Skip skills that can't be instantiated
            report_degraded_operation(
                "skills.registry.register", error,
                skill_class=skill_class.__name__,
            )
            return False

        if metadata.experimental and not include_experimental:
            return False

        skill_name = metadata.name
        self._skills[skill_name] = skill_class
        self._metadata_cache[skill_name] = metadata

        # Build category index
        self._category_index[metadata.category].append(skill_name)

        # Build trigger index
        for trigger in metadata.triggers:
            self._trigger_index[trigger.lower()].append(skill_name)

        # Build dependency graph
        self._dependency_graph[skill_name] = metadata.dependencies

        return True

    def get_skill(self, name: str) -> Optional[Type[BaseSkill]]:
        """
        Get a skill class by name.

        Args:
            name: Skill name

        Returns:
            Skill class or None if not found

        Examples:
            >>> registry = SkillRegistry()
            >>> skill = registry.get_skill("nonexistent")
            >>> skill is None
            True
        """
        return self._skills.get(name)

    def get_metadata(self, name: str) -> Optional[SkillMetadata]:
        """
        Get skill metadata by name.

        Args:
            name: Skill name

        Returns:
            SkillMetadata or None if not found

        Examples:
            >>> registry = SkillRegistry()
            >>> metadata = registry.get_metadata("nonexistent")
            >>> metadata is None
            True
        """
        return self._metadata_cache.get(name)

    def get_all_skills(self) -> Dict[str, Type[BaseSkill]]:
        """
        Get all registered skills.

        Returns:
            Dictionary of skill name to skill class

        Examples:
            >>> registry = SkillRegistry()
            >>> skills = registry.get_all_skills()
            >>> isinstance(skills, dict)
            True
        """
        return self._skills.copy()

    def find_by_category(self, category: str) -> List[str]:
        """
        Find all skills in a category.

        Args:
            category: Category name (e.g., "core", "core/genome", "design")

        Returns:
            List of skill names in category

        Examples:
            >>> registry = SkillRegistry()
            >>> skills = registry.find_by_category("core")
            >>> isinstance(skills, list)
            True
        """
        # Support both exact match and prefix match
        exact_match = self._category_index.get(category, [])
        if exact_match:
            return exact_match

        # Check for prefix match (e.g., "core" matches "core/genome")
        prefix_matches = []
        for cat, skills in self._category_index.items():
            if cat.startswith(category + "/") or cat == category:
                prefix_matches.extend(skills)

        return prefix_matches

    def find_by_trigger(self, context: str) -> List[str]:
        """
        Find skills that should auto-activate for context.

        Args:
            context: Context string (e.g., user query)

        Returns:
            List of skill names that match triggers

        Examples:
            >>> registry = SkillRegistry()
            >>> skills = registry.find_by_trigger("predict concentration")
            >>> isinstance(skills, list)
            True
        """
        context_lower = context.lower()
        matching_skills = set()

        for trigger, skills in self._trigger_index.items():
            if trigger in context_lower:
                matching_skills.update(skills)

        return list(matching_skills)

    def get_dependencies(self, skill_name: str) -> List[str]:
        """
        Get dependency graph for a skill.

        Args:
            skill_name: Skill name

        Returns:
            List of dependency names

        Examples:
            >>> registry = SkillRegistry()
            >>> deps = registry.get_dependencies("nonexistent")
            >>> deps
            []
        """
        return self._dependency_graph.get(skill_name, [])

    def get_all_dependencies(self, skill_name: str) -> List[str]:
        """
        Get all dependencies recursively (transitive closure).

        Args:
            skill_name: Skill name

        Returns:
            List of all dependency names (including transitive)

        Examples:
            >>> registry = SkillRegistry()
            >>> deps = registry.get_all_dependencies("nonexistent")
            >>> deps
            []
        """
        visited = set()
        to_visit = [skill_name]

        while to_visit:
            current = to_visit.pop()
            if current in visited:
                continue

            visited.add(current)
            deps = self.get_dependencies(current)
            to_visit.extend(deps)

        # Remove the skill itself from the dependency list
        visited.discard(skill_name)
        return list(visited)

    def validate_all(self) -> Dict[str, List[str]]:
        """
        Validate all registered skills.

        Returns:
            Dictionary of skill name to list of validation errors

        Examples:
            >>> registry = SkillRegistry()
            >>> errors = registry.validate_all()
            >>> isinstance(errors, dict)
            True
        """
        errors = {}

        for skill_name, skill_class in self._skills.items():
            skill_errors = []

            # Check metadata completeness
            metadata = self._metadata_cache.get(skill_name)
            if not metadata:
                skill_errors.append("Missing metadata")
            else:
                if not metadata.name:
                    skill_errors.append("Missing skill name")
                if not metadata.description:
                    skill_errors.append("Missing description")
                if not metadata.category:
                    skill_errors.append("Missing category")
                if not metadata.examples:
                    skill_errors.append("Missing examples")

            # Check dependencies exist
            deps = self.get_dependencies(skill_name)
            for dep in deps:
                if dep not in self._skills:
                    skill_errors.append(f"Missing dependency: {dep}")

            if skill_errors:
                errors[skill_name] = skill_errors

        return errors

    def get_stats(self) -> Dict[str, int]:
        """
        Get registry statistics.

        Returns:
            Dictionary with statistics

        Examples:
            >>> registry = SkillRegistry()
            >>> stats = registry.get_stats()
            >>> "total_skills" in stats
            True
        """
        return {
            "total_skills": len(self._skills),
            "categories": len(self._category_index),
            "triggers": len(self._trigger_index),
            "skills_with_dependencies": sum(
                1 for deps in self._dependency_graph.values() if deps
            ),
        }


# Global registry instance
_global_registry: Optional[SkillRegistry] = None


def get_global_registry() -> SkillRegistry:
    """
    Get the global skill registry instance.

    Returns:
        Global SkillRegistry instance

    Examples:
        >>> registry = get_global_registry()
        >>> isinstance(registry, SkillRegistry)
        True
    """
    global _global_registry
    if _global_registry is None:
        _global_registry = SkillRegistry()
        _global_registry.discover_skills()
    return _global_registry
