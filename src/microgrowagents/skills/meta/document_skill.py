"""
Document-skill meta-skill for auto-generating skill documentation.

Extracts skill information and generates markdown documentation:
- Skill metadata (name, description, category)
- Parameter definitions with types and descriptions
- Usage examples from doctests
- Return value structure
- Integration notes
"""

from typing import Any, Dict
from pathlib import Path
import inspect

from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter
from microgrowagents.failures import report_degraded_operation


class DocumentSkillSkill(BaseSkill):
    """
    Auto-generate markdown documentation for skills.

    Extracts:
    - Skill metadata (name, description, category)
    - Parameter definitions with types and descriptions
    - Usage examples from doctests
    - Return value structure
    - Integration notes

    Generates: .claude/skills/{skill-name}.md
    """

    def get_metadata(self) -> SkillMetadata:
        """Get skill metadata."""
        return SkillMetadata(
            name="document-skill",
            description="Auto-generate markdown documentation for a skill",
            category="meta",
            parameters=[
                SkillParameter(
                    name="skill_name",
                    type="str",
                    description="Skill name to document (e.g., 'predict-concentration')",
                    required=True,
                ),
                SkillParameter(
                    name="output_path",
                    type="str",
                    description="Optional output path (defaults to .claude/skills/)",
                    required=False,
                ),
            ],
            examples=[
                "document-skill skill_name='predict-concentration'",
                "document-skill skill_name='analyze-pathway' output_path='docs/skills/'",
            ],
            requires_database=False,
            requires_internet=False,
            supports_parallel=True,
            workflow_stage="implementation",
            triggers=["document skill", "generate docs"],
        )

    def execute(  # type: ignore[override]  # intentional skill-specific signature
        self,
        skill_name: str,
        output_path: str | None = None,
        **kwargs,
    ) -> Dict[str, Any]:
        """
        Execute skill documentation generation.

        Args:
            skill_name: Skill name to document
            output_path: Optional output directory path
            **kwargs: Additional arguments

        Returns:
            Result dictionary with documentation info
        """
        # Find skill class
        skill_class = self._find_skill_class(skill_name)
        if skill_class is None:
            return {
                "success": False,
                "error": f"Skill not found: {skill_name}",
            }

        # Get skill metadata
        try:
            skill_instance = skill_class()
            metadata = skill_instance.get_metadata()
        except Exception as e:
            return {
                "success": False,
                "error": f"Failed to get skill metadata: {str(e)}",
            }

        # Determine output path
        if output_path is None:
            output_path = ".claude/skills"

        output_dir = Path(output_path)
        output_dir.mkdir(parents=True, exist_ok=True)

        doc_file = output_dir / f"{skill_name}.md"

        # Generate documentation
        doc_content = self._generate_documentation(
            skill_name=skill_name,
            metadata=metadata,
            skill_class=skill_class,
        )

        # Write documentation
        try:
            doc_file.write_text(doc_content)

            return {
                "success": True,
                "data": {
                    "skill_name": skill_name,
                    "output_file": str(doc_file),
                    "size_bytes": len(doc_content),
                },
                "metadata": {
                    "lines": len(doc_content.split("\n")),
                },
            }

        except Exception as e:
            return {
                "success": False,
                "error": f"Failed to write documentation: {str(e)}",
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
                "skills.document.find_class", error, skill_name=skill_name
            )
            return None

    def _generate_documentation(
        self,
        skill_name: str,
        metadata: SkillMetadata,
        skill_class: Any,
    ) -> str:
        """
        Generate markdown documentation.

        Args:
            skill_name: Skill name
            metadata: Skill metadata
            skill_class: Skill class

        Returns:
            Markdown documentation as string
        """
        # Extract components
        category = metadata.category
        description = metadata.description
        parameters = metadata.parameters
        examples = metadata.examples
        triggers = metadata.triggers
        dependencies = metadata.dependencies
        workflow_stage = metadata.workflow_stage or "implementation"
        supports_parallel = metadata.supports_parallel
        requires_database = metadata.requires_database
        requires_internet = metadata.requires_internet

        # Class docstring
        class_doc = inspect.getdoc(skill_class) or "TODO: Add detailed description"

        # Execute method signature
        # Build documentation
        doc = f"""# Skill: {skill_name}

## Category
{category}

## Workflow Stage
{workflow_stage}

## Description
{description}

{class_doc}

## Auto-Activation Triggers
"""

        if triggers:
            for trigger in triggers:
                doc += f"- Pattern: \"{trigger}\"\n"
        else:
            doc += "- No auto-activation triggers configured\n"

        doc += "\n## Dependencies\n"

        if dependencies:
            for dep in dependencies:
                doc += f"- {dep}\n"
        else:
            doc += "- No dependencies\n"

        doc += "\n## Requirements\n"
        doc += f"- Database: {'Yes' if requires_database else 'No'}\n"
        doc += f"- Internet: {'Yes' if requires_internet else 'No'}\n"
        # Say WHAT is parallel. "Parallel Execution: Supported" reads as a claim that the
        # skill parallelises its own work internally; the flag means only that this skill
        # is safe to run CONCURRENTLY WITH OTHER SKILLS (base_skill.py:114, consumed by
        # can_run_parallel). That ambiguity put a wrong claim into a review and then into
        # a filed issue before anyone checked the definition (#213).
        doc += (
            f"- Safe to run concurrently with other skills: "
            f"{'Yes' if supports_parallel else 'No'}\n"
        )

        doc += "\n## Parameters\n"
        doc += "| Name | Type | Required | Default | Description |\n"
        doc += "|------|------|----------|---------|-------------|\n"

        if parameters:
            for param in parameters:
                name = param.name
                ptype = param.type
                required = "Yes" if param.required else "No"
                default = str(param.default) if not param.required and param.default is not None else "-"
                desc = param.description

                doc += f"| {name} | {ptype} | {required} | {default} | {desc} |\n"
        else:
            doc += "| - | - | - | - | No parameters |\n"

        doc += "\n## Returns\n"
        doc += "```json\n"
        doc += "{\n"
        doc += '  "success": bool,\n'
        doc += '  "data": {\n'
        doc += "    // Skill-specific data\n"
        doc += "  },\n"
        doc += '  "metadata": {\n'
        doc += '    "skill": "' + skill_name + '"\n'
        doc += "  }\n"
        doc += "}\n"
        doc += "```\n"

        doc += "\n## Examples\n\n"

        if examples:
            doc += "### Command Line\n"
            for i, example in enumerate(examples, 1):
                doc += f"```bash\n{example}\n```\n\n"

        doc += "### Python\n"
        doc += "```python\n"
        doc += f"from microgrowagents.skills.{category.replace('/', '.')}.{skill_name.replace('-', '_')} import {self._to_class_name(skill_name)}\n\n"
        doc += f"skill = {self._to_class_name(skill_name)}()\n"

        if parameters:
            # Generate example with first required parameter
            first_param = next((p for p in parameters if p.required), None)
            if first_param:
                example_val = "example_value"
                if first_param.type == "str":
                    example_val = f'"{example_val}"'
                elif first_param.type == "int":
                    example_val = "42"
                elif first_param.type == "bool":
                    example_val = "True"

                doc += f"result = skill.execute({first_param.name}={example_val})\n"
            else:
                doc += "result = skill.execute()\n"
        else:
            doc += "result = skill.execute()\n"

        doc += "```\n"

        doc += "\n## Verification Checklist\n"
        doc += "- [ ] Tests written first (TDD)\n"
        doc += "- [ ] All tests pass (pytest + doctests)\n"
        doc += "- [ ] Type checking passes (mypy)\n"
        doc += "- [ ] Scientific validation (units, ranges)\n"
        doc += "- [ ] Documentation complete\n"

        doc += "\n## Related Skills\n"
        doc += "TODO: List related skills\n"

        doc += "\n## Notes\n"
        doc += "TODO: Add important notes, caveats, or usage tips\n"

        return doc

    def _to_class_name(self, skill_name: str) -> str:
        """
        Convert kebab-case skill name to PascalCase class name.

        Args:
            skill_name: Skill name in kebab-case

        Returns:
            Class name in PascalCase
        """
        parts = skill_name.split("-")
        return "".join(word.capitalize() for word in parts) + "Skill"
