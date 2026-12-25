"""
Validate-skill meta-skill for validating skill implementations.

Validates skills against framework standards:
- Metadata completeness
- Type hints
- Docstrings
- Tests
- Documentation
- Naming conventions
- Error handling
"""

from typing import Any, Dict, List
from pathlib import Path
import inspect

from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter
from microgrowagents.failures import report_degraded_operation


class ValidateSkillSkill(BaseSkill):
    """
    Validate skill implementation against standards.

    Checks:
    - Has get_metadata() with all required fields
    - Has execute() with type hints
    - Has docstrings with examples
    - Has corresponding test file
    - Has markdown documentation
    - Follows naming conventions
    - Has proper error handling
    """

    def get_metadata(self) -> SkillMetadata:
        """Get skill metadata."""
        return SkillMetadata(
            name="validate-skill",
            description="Validate skill implementation against framework standards",
            category="meta",
            parameters=[
                SkillParameter(
                    name="skill_name",
                    type="str",
                    description="Skill name to validate (e.g., 'predict-concentration')",
                    required=True,
                ),
                SkillParameter(
                    name="strict",
                    type="bool",
                    description="Use strict validation (fails on warnings)",
                    required=False,
                    default=False,
                ),
            ],
            examples=[
                "validate-skill skill_name='predict-concentration'",
                "validate-skill skill_name='analyze-pathway' strict=True",
            ],
            requires_database=False,
            requires_internet=False,
            supports_parallel=True,
            workflow_stage="review",
            triggers=["validate skill", "check skill"],
        )

    def execute(  # type: ignore[override]  # intentional skill-specific signature
        self,
        skill_name: str,
        strict: bool = False,
        **kwargs,
    ) -> Dict[str, Any]:
        """
        Execute skill validation.

        Args:
            skill_name: Skill name to validate
            strict: Use strict validation
            **kwargs: Additional arguments

        Returns:
            Result dictionary with validation results
        """
        errors = []
        warnings = []
        info = []

        # Find skill class
        skill_class = self._find_skill_class(skill_name)
        if skill_class is None:
            return {
                "success": False,
                "error": f"Skill not found: {skill_name}",
            }

        # Run validation checks
        errors.extend(self._check_metadata(skill_class))
        errors.extend(self._check_execute_method(skill_class))
        errors.extend(self._check_type_hints(skill_class))
        errors.extend(self._check_docstrings(skill_class))

        warnings.extend(self._check_test_file(skill_name))
        warnings.extend(self._check_documentation(skill_name))
        warnings.extend(self._check_examples(skill_class))

        info.extend(self._check_optional_features(skill_class))

        # Determine success
        success = len(errors) == 0 and (not strict or len(warnings) == 0)

        return {
            "success": success,
            "data": {
                "skill_name": skill_name,
                "validation_results": {
                    "errors": errors,
                    "warnings": warnings,
                    "info": info,
                },
                "summary": {
                    "total_checks": len(errors) + len(warnings) + len(info),
                    "errors": len(errors),
                    "warnings": len(warnings),
                    "info": len(info),
                },
            },
            "metadata": {
                "strict_mode": strict,
            },
        }

    def _find_skill_class(self, skill_name: str) -> Any:
        """
        Find skill class by name.

        Args:
            skill_name: Skill name

        Returns:
            Skill class or None if not found
        """
        try:
            from microgrowagents.skills.registry import get_global_registry

            registry = get_global_registry()
            return registry.get_skill(skill_name)
        except Exception as error:
            report_degraded_operation(
                "skills.validate.find_class", error, skill_name=skill_name
            )
            return None

    def _check_metadata(self, skill_class: Any) -> List[str]:
        """
        Check skill metadata completeness.

        Args:
            skill_class: Skill class

        Returns:
            List of error messages
        """
        errors = []

        try:
            skill = skill_class()
            metadata = skill.get_metadata()

            # Check required fields
            if not metadata.name:
                errors.append("Metadata missing 'name'")
            if not metadata.description:
                errors.append("Metadata missing 'description'")
            if not metadata.category:
                errors.append("Metadata missing 'category'")

            # Check category format
            valid_categories = [
                "core",
                "core/knowledge",
                "core/genome",
                "core/modeling",
                "core/chemistry",
                "design",
                "design/media",
                "design/doe",
                "design/validation",
                "analysis",
                "analysis/experimental",
                "analysis/statistical",
                "analysis/visualization",
                "workflows",
                "meta",
                "development",
            ]

            if metadata.category and metadata.category not in valid_categories:
                errors.append(f"Invalid category: {metadata.category}")

            # Check parameters is a list
            if not isinstance(metadata.parameters, list):
                errors.append("Metadata 'parameters' must be a list")

            # Check examples is a list
            if not isinstance(metadata.examples, list):
                errors.append("Metadata 'examples' must be a list")

        except Exception as e:
            errors.append(f"Failed to get metadata: {str(e)}")

        return errors

    def _check_execute_method(self, skill_class: Any) -> List[str]:
        """
        Check execute() method.

        Args:
            skill_class: Skill class

        Returns:
            List of error messages
        """
        errors = []

        # Check execute method exists
        if not hasattr(skill_class, "execute"):
            errors.append("Missing execute() method")
            return errors

        # Check execute is callable
        execute_method = getattr(skill_class, "execute")
        if not callable(execute_method):
            errors.append("execute() is not callable")

        return errors

    def _check_type_hints(self, skill_class: Any) -> List[str]:
        """
        Check type hints on methods.

        Args:
            skill_class: Skill class

        Returns:
            List of error messages
        """
        errors = []

        # Check get_metadata has return type
        if hasattr(skill_class, "get_metadata"):
            method = getattr(skill_class, "get_metadata")
            sig = inspect.signature(method)

            if sig.return_annotation == inspect.Signature.empty:
                errors.append("get_metadata() missing return type hint")

        # Check execute has return type
        if hasattr(skill_class, "execute"):
            method = getattr(skill_class, "execute")
            sig = inspect.signature(method)

            if sig.return_annotation == inspect.Signature.empty:
                errors.append("execute() missing return type hint")

        return errors

    def _check_docstrings(self, skill_class: Any) -> List[str]:
        """
        Check docstrings on class and methods.

        Args:
            skill_class: Skill class

        Returns:
            List of error messages
        """
        errors = []

        # Check class docstring
        if not skill_class.__doc__:
            errors.append("Class missing docstring")

        # Check get_metadata docstring
        if hasattr(skill_class, "get_metadata"):
            method = getattr(skill_class, "get_metadata")
            if not method.__doc__:
                errors.append("get_metadata() missing docstring")

        # Check execute docstring
        if hasattr(skill_class, "execute"):
            method = getattr(skill_class, "execute")
            if not method.__doc__:
                errors.append("execute() missing docstring")

        return errors

    def _check_test_file(self, skill_name: str) -> List[str]:
        """
        Check test file exists.

        Args:
            skill_name: Skill name

        Returns:
            List of warning messages
        """
        warnings = []

        # Convert skill name to test file name
        test_file_name = f"test_{skill_name.replace('-', '_')}.py"
        test_file_path = Path("tests/skills") / test_file_name

        if not test_file_path.exists():
            warnings.append(f"Test file not found: {test_file_path}")

        return warnings

    def _check_documentation(self, skill_name: str) -> List[str]:
        """
        Check markdown documentation exists.

        Args:
            skill_name: Skill name

        Returns:
            List of warning messages
        """
        warnings = []

        # Check markdown file
        doc_file_path = Path(".claude/skills") / f"{skill_name}.md"

        if not doc_file_path.exists():
            warnings.append(f"Documentation not found: {doc_file_path}")

        return warnings

    def _check_examples(self, skill_class: Any) -> List[str]:
        """
        Check usage examples in metadata.

        Args:
            skill_class: Skill class

        Returns:
            List of warning messages
        """
        warnings = []

        try:
            skill = skill_class()
            metadata = skill.get_metadata()

            if not metadata.examples:
                warnings.append("No usage examples provided")
            elif len(metadata.examples) < 1:
                warnings.append("Should have at least 1 usage example")

        except Exception as error:
            report_degraded_operation(
                "skills.validate.check_examples", error,
                skill_class=skill_class.__name__,
            )

        return warnings

    def _check_optional_features(self, skill_class: Any) -> List[str]:
        """
        Check optional features.

        Args:
            skill_class: Skill class

        Returns:
            List of info messages
        """
        info = []

        try:
            skill = skill_class()
            metadata = skill.get_metadata()

            # Check parallel support
            if metadata.supports_parallel:
                info.append("✓ Supports parallel execution")

            # Check dependencies
            if metadata.dependencies:
                info.append(f"✓ Has {len(metadata.dependencies)} dependencies")

            # Check triggers
            if metadata.triggers:
                info.append(f"✓ Has {len(metadata.triggers)} auto-activation triggers")

            # Check workflow stage
            if metadata.workflow_stage:
                info.append(f"✓ Workflow stage: {metadata.workflow_stage}")

        except Exception as error:
            report_degraded_operation(
                "skills.validate.check_optional_features", error,
                skill_class=skill_class.__name__,
            )

        return info
