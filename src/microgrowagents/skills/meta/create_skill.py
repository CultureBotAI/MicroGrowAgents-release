"""
Create-skill meta-skill for scaffolding new skills.

Automates skill creation following best practices:
- Generates BaseSkill subclass with proper structure
- Creates test file with doctests
- Generates skill markdown documentation
- Adds to skill registry
"""

from typing import Any, Dict, List
from pathlib import Path
import os
import re

from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter
from microgrowagents.failures import report_degraded_operation


class CreateSkillSkill(BaseSkill):
    """
    Scaffold a new MicroGrowAgents skill following best practices.

    Workflow:
    1. Prompt for skill metadata (name, category, description)
    2. Generate BaseSkill subclass with proper structure
    3. Create test file with doctests
    4. Generate skill markdown documentation
    5. Add to skill registry

    Enforces:
    - Type hints on all methods
    - Comprehensive docstrings with examples
    - Test-first approach (creates test file before implementation)
    """

    def get_metadata(self) -> SkillMetadata:
        """Get skill metadata."""
        return SkillMetadata(
            name="create-skill",
            description="Scaffold a new skill following best practices",
            category="meta",
            parameters=[
                SkillParameter(
                    name="skill_name",
                    type="str",
                    description="Skill name (kebab-case, e.g., 'predict-concentration')",
                    required=True,
                ),
                SkillParameter(
                    name="description",
                    type="str",
                    description="Short description of skill functionality",
                    required=True,
                ),
                SkillParameter(
                    name="category",
                    type="str",
                    description="Skill category (e.g., 'core/genome', 'design/media')",
                    required=True,
                    options=[
                        "core/knowledge",
                        "core/genome",
                        "core/modeling",
                        "core/chemistry",
                        "design/media",
                        "design/doe",
                        "design/validation",
                        "analysis/experimental",
                        "analysis/statistical",
                        "analysis/visualization",
                        "workflows",
                        "meta",
                        "development",
                    ],
                ),
                SkillParameter(
                    name="parameters",
                    type="List[Dict]",
                    description="List of parameter definitions",
                    required=False,
                    default=[],
                ),
                SkillParameter(
                    name="supports_parallel",
                    type="bool",
                    description="Whether skill supports parallel execution",
                    required=False,
                    default=False,
                ),
            ],
            examples=[
                "create-skill skill_name='analyze-pathway' description='Analyze metabolic pathways' category='core/modeling'",
            ],
            requires_database=False,
            requires_internet=False,
            triggers=["create skill", "scaffold skill", "new skill", "generate skill"],
            dependencies=[],
            supports_parallel=False,
            workflow_stage="implementation",
        )

    def execute(  # type: ignore[override]  # intentional skill-specific signature
        self,
        skill_name: str,
        description: str,
        category: str,
        parameters: List[Dict[str, Any]] | None = None,
        supports_parallel: bool = False,
        **kwargs,
    ) -> Dict[str, Any]:
        """
        Execute skill scaffolding.

        Args:
            skill_name: Skill name (kebab-case)
            description: Skill description
            category: Skill category
            parameters: Optional parameter definitions
            supports_parallel: Whether skill supports parallel execution
            **kwargs: Additional arguments

        Returns:
            Result dictionary with created files
        """
        if parameters is None:
            parameters = []

        # Validate skill name format
        if not re.match(r"^[a-z][a-z0-9-]*$", skill_name):
            return {
                "success": False,
                "error": "Skill name must be kebab-case (lowercase letters, numbers, hyphens)",
            }

        # Convert skill name to class name
        class_name = self._to_class_name(skill_name)

        # Determine file paths
        category_path = category.replace("/", os.sep)
        skill_dir = Path("src/microgrowagents/skills") / category_path
        skill_file = skill_dir / f"{skill_name.replace('-', '_')}.py"
        test_file = Path("tests/skills") / f"test_{skill_name.replace('-', '_')}.py"
        doc_file = Path(".claude/skills") / f"{skill_name}.md"

        # Check if skill already exists
        if skill_file.exists():
            return {
                "success": False,
                "error": f"Skill file already exists: {skill_file}",
            }

        # Ensure directories exist
        skill_dir.mkdir(parents=True, exist_ok=True)
        test_file.parent.mkdir(parents=True, exist_ok=True)
        doc_file.parent.mkdir(parents=True, exist_ok=True)

        # Generate skill code
        skill_code = self._generate_skill_code(
            class_name=class_name,
            skill_name=skill_name,
            description=description,
            category=category,
            parameters=parameters,
            supports_parallel=supports_parallel,
        )

        # Generate test code
        test_code = self._generate_test_code(
            class_name=class_name,
            skill_name=skill_name,
            category_path=category_path,
        )

        # Generate documentation
        doc_content = self._generate_documentation(
            skill_name=skill_name,
            description=description,
            category=category,
            parameters=parameters,
        )

        # Write files
        created_files = []

        try:
            # Write skill file
            skill_file.write_text(skill_code)
            created_files.append(str(skill_file))

            # Write test file
            test_file.write_text(test_code)
            created_files.append(str(test_file))

            # Write documentation
            doc_file.write_text(doc_content)
            created_files.append(str(doc_file))

            return {
                "success": True,
                "data": {
                    "skill_name": skill_name,
                    "class_name": class_name,
                    "created_files": created_files,
                    "category": category,
                },
                "metadata": {
                    "files_created": len(created_files),
                },
            }

        except Exception as e:
            # Clean up on failure
            for file_path in created_files:
                try:
                    Path(file_path).unlink()
                except Exception as cleanup_error:
                    report_degraded_operation(
                        "skills.create.cleanup", cleanup_error, path=file_path
                    )

            return {
                "success": False,
                "error": f"Failed to create skill files: {str(e)}",
            }

    def _to_class_name(self, skill_name: str) -> str:
        """
        Convert kebab-case skill name to PascalCase class name.

        Args:
            skill_name: Skill name in kebab-case

        Returns:
            Class name in PascalCase

        Examples:
            >>> skill = CreateSkillSkill()
            >>> skill._to_class_name("predict-concentration")
            'PredictConcentrationSkill'
        """
        parts = skill_name.split("-")
        return "".join(word.capitalize() for word in parts) + "Skill"

    def _generate_skill_code(
        self,
        class_name: str,
        skill_name: str,
        description: str,
        category: str,
        parameters: List[Dict[str, Any]],
        supports_parallel: bool,
    ) -> str:
        """
        Generate skill Python code.

        Args:
            class_name: Class name
            skill_name: Skill name
            description: Skill description
            category: Skill category
            parameters: Parameter definitions
            supports_parallel: Parallel execution support

        Returns:
            Python code as string
        """
        # Generate parameter objects
        param_code = []
        for param in parameters:
            param_code.append(
                f"""                SkillParameter(
                    name="{param.get('name', 'param')}",
                    type="{param.get('type', 'str')}",
                    description="{param.get('description', 'TODO')}",
                    required={param.get('required', True)},
                ),"""
            )

        params_str = "\n".join(param_code) if param_code else "                # TODO: Add parameters"

        # Generate execute signature
        execute_params = []
        for param in parameters:
            param_name = param.get("name", "param")
            param_type = param.get("type", "str")
            is_required = param.get("required", True)

            if is_required:
                execute_params.append(f"{param_name}: {param_type}")
            else:
                default_val = param.get("default", "None")
                execute_params.append(f"{param_name}: {param_type} = {default_val}")

        execute_sig = ",\n        ".join(execute_params) if execute_params else ""
        if execute_sig:
            execute_sig = f"\n        {execute_sig},\n        "

        return f'''"""
{description}

TODO: Add detailed module docstring
"""

from typing import Any, Dict, List, Optional

from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter


class {class_name}(BaseSkill):
    """
    {description}

    TODO: Add detailed class docstring with:
    - Workflow description
    - Usage examples
    - Scientific context
    """

    def get_metadata(self) -> SkillMetadata:
        """Get skill metadata."""
        return SkillMetadata(
            name="{skill_name}",
            description="{description}",
            category="{category}",
            parameters=[
{params_str}
            ],
            examples=[
                # TODO: Add usage examples
                "{skill_name}",
            ],
            requires_database=True,  # TODO: Set appropriately
            requires_internet=False,
            supports_parallel={supports_parallel},
            triggers=[
                # TODO: Add trigger patterns
            ],
            dependencies=[
                # TODO: Add dependencies
            ],
        )

    def execute(self,{execute_sig}**kwargs) -> Dict[str, Any]:
        """
        Execute {skill_name} logic.

        Args:{self._generate_param_docs(parameters)}
            **kwargs: Additional arguments

        Returns:
            Result dictionary with:
            - success: bool
            - data: Dict with results
            - metadata: Optional execution metadata

        Examples:
            >>> skill = {class_name}()
            >>> result = skill.execute()
            >>> result["success"]
            True
        """
        # TODO: Implement skill logic

        return {{
            "success": True,
            "data": {{
                # TODO: Add result data
            }},
            "metadata": {{
                "skill": "{skill_name}",
            }},
        }}
'''

    def _generate_param_docs(self, parameters: List[Dict[str, Any]]) -> str:
        """Generate parameter documentation for docstring."""
        if not parameters:
            return ""

        docs = []
        for param in parameters:
            name = param.get("name", "param")
            desc = param.get("description", "TODO")
            docs.append(f"            {name}: {desc}")

        return "\n" + "\n".join(docs)

    def _generate_test_code(
        self,
        class_name: str,
        skill_name: str,
        category_path: str,
    ) -> str:
        """
        Generate test code.

        Args:
            class_name: Class name
            skill_name: Skill name
            category_path: Category path

        Returns:
            Test code as string
        """
        module_name = skill_name.replace("-", "_")
        import_path = f"microgrowagents.skills.{category_path.replace(os.sep, '.')}.{module_name}"

        return f'''"""
Tests for {skill_name} skill.
"""

import pytest
from {import_path} import {class_name}


def test_{module_name}_initialization():
    """Test skill can be initialized."""
    skill = {class_name}()
    assert skill is not None


def test_{module_name}_metadata():
    """Test skill metadata is complete."""
    skill = {class_name}()
    metadata = skill.get_metadata()

    assert metadata.name == "{skill_name}"
    assert metadata.description
    assert metadata.category
    assert metadata.parameters is not None
    assert metadata.examples


def test_{module_name}_execute():
    """Test skill execution."""
    skill = {class_name}()
    result = skill.execute()

    assert result["success"] is True
    assert "data" in result


def test_{module_name}_doctests():
    """Run doctests for {skill_name}."""
    import doctest
    import {import_path}

    results = doctest.testmod({import_path})
    assert results.failed == 0, f"{{results.failed}} doctests failed"


# TODO: Add more comprehensive tests
# - Test with different parameter values
# - Test error conditions
# - Test edge cases
# - Test scientific correctness
'''

    def _generate_documentation(
        self,
        skill_name: str,
        description: str,
        category: str,
        parameters: List[Dict[str, Any]],
    ) -> str:
        """
        Generate markdown documentation.

        Args:
            skill_name: Skill name
            description: Skill description
            category: Skill category
            parameters: Parameter definitions

        Returns:
            Markdown documentation
        """
        # Generate parameter table
        param_rows = []
        for param in parameters:
            name = param.get("name", "param")
            ptype = param.get("type", "str")
            required = "Yes" if param.get("required", True) else "No"
            default = param.get("default", "-")
            desc = param.get("description", "TODO")

            param_rows.append(f"| {name} | {ptype} | {required} | {default} | {desc} |")

        param_table = "\n".join(param_rows) if param_rows else "| - | - | - | - | - |"

        return f'''# Skill: {skill_name}

## Category
{category}

## Workflow Stage
implementation

## Description
{description}

TODO: Add comprehensive description with:
- What the skill does
- Scientific context
- Use cases
- Limitations

## Auto-Activation Triggers
TODO: Add trigger patterns

## Dependencies
TODO: List required agents/skills

## Parameters
| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
{param_table}

## Returns
```json
{{
  "success": bool,
  "data": {{
    // TODO: Document return structure
  }},
  "metadata": {{
    "skill": "{skill_name}"
  }}
}}
```

## Examples

### Basic Usage
```python
from microgrowagents.skills.{category.replace("/", ".")}.{skill_name.replace("-", "_")} import {self._to_class_name(skill_name)}

skill = {self._to_class_name(skill_name)}()
result = skill.execute()
```

### Advanced Usage
TODO: Add advanced examples

## Verification Checklist
- [ ] Tests written first (TDD)
- [ ] All tests pass (pytest + doctests)
- [ ] Type checking passes (mypy)
- [ ] Scientific validation (units, ranges)
- [ ] Documentation complete

## Related Skills
TODO: List related skills

## Notes
TODO: Add important notes, caveats, or usage tips
'''
