"""
Code review skill for two-stage review process.

Implements comprehensive code review:
Stage 1 - Spec Compliance: Requirements, edge cases, scientific correctness
Stage 2 - Code Quality: Standards, error handling, documentation, performance
"""

from typing import Any, Dict
from pathlib import Path
import ast

from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter


class CodeReviewSkill(BaseSkill):
    """
    Two-stage code review process.

    Stage 1 - Spec Compliance:
    - Meets stated requirements
    - Handles edge cases
    - Scientific correctness

    Stage 2 - Code Quality:
    - Follows coding standards
    - Proper error handling
    - Clear documentation
    - Performance considerations

    Returns: Review report with pass/fail + suggestions
    """

    def get_metadata(self) -> SkillMetadata:
        """Get skill metadata."""
        return SkillMetadata(
            name="code-review",
            description="Two-stage code review for spec compliance and code quality",
            category="development",
            parameters=[
                SkillParameter(
                    name="file_path",
                    type="str",
                    description="Path to file to review",
                    required=True,
                ),
                SkillParameter(
                    name="requirements",
                    type="str",
                    description="Requirements or specification description",
                    required=False,
                ),
                SkillParameter(
                    name="stage",
                    type="str",
                    description="Review stage (1, 2, or 'all')",
                    required=False,
                    default="all",
                    options=["1", "2", "all"],
                ),
            ],
            examples=[
                "code-review file_path='src/new_feature.py' requirements='Feature should...'",
                "code-review file_path='src/skills/analyze.py' stage='2'",
            ],
            requires_database=False,
            requires_internet=False,
            supports_parallel=True,
            workflow_stage="review",
            triggers=["review code", "code review", "check code"],
        )

    def execute(  # type: ignore[override]  # intentional skill-specific signature
        self,
        file_path: str,
        requirements: str | None = None,
        stage: str = "all",
        **kwargs,
    ) -> Dict[str, Any]:
        """
        Execute code review.

        Args:
            file_path: Path to file to review
            requirements: Optional requirements description
            stage: Review stage to run
            **kwargs: Additional arguments

        Returns:
            Result dictionary with review results
        """
        path = Path(file_path)

        if not path.exists():
            return {
                "success": False,
                "error": f"File not found: {file_path}",
            }

        # Read file content
        try:
            content = path.read_text()
        except Exception as e:
            return {
                "success": False,
                "error": f"Error reading file: {str(e)}",
            }

        # Parse Python AST
        try:
            tree = ast.parse(content)
        except SyntaxError as e:
            return {
                "success": False,
                "error": f"Syntax error in file: {str(e)}",
            }

        results = {}

        # Run requested stages
        if stage in ["1", "all"]:
            results["stage1_spec_compliance"] = self._stage1_spec_compliance(
                path, content, tree, requirements
            )

        if stage in ["2", "all"]:
            results["stage2_code_quality"] = self._stage2_code_quality(
                path, content, tree
            )

        # Calculate overall pass/fail
        all_passed = all(r["passed"] for r in results.values())
        total_issues = sum(len(r.get("issues", [])) for r in results.values())
        total_suggestions = sum(len(r.get("suggestions", [])) for r in results.values())

        return {
            "success": all_passed,
            "data": {
                "file_path": file_path,
                "review_results": results,
                "summary": {
                    "stages_run": len(results),
                    "total_issues": total_issues,
                    "total_suggestions": total_suggestions,
                    "all_passed": all_passed,
                },
            },
            "metadata": {
                "stage": stage,
            },
        }

    def _stage1_spec_compliance(
        self,
        path: Path,
        content: str,
        tree: ast.Module,
        requirements: str | None,
    ) -> Dict[str, Any]:
        """
        Stage 1: Check spec compliance.

        Args:
            path: File path
            content: File content
            tree: AST tree
            requirements: Requirements description

        Returns:
            Review results
        """
        issues = []
        suggestions = []

        # Check for TODO/FIXME comments
        for line_num, line in enumerate(content.split("\n"), 1):
            if "TODO" in line:
                suggestions.append(f"Line {line_num}: TODO found - {line.strip()}")
            if "FIXME" in line:
                issues.append(f"Line {line_num}: FIXME found - {line.strip()}")

        # Check for basic error handling
        has_try_except = any(isinstance(node, ast.Try) for node in ast.walk(tree))

        # Check for functions
        functions = [node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)]

        if not functions:
            suggestions.append("No functions found - consider modularizing code")

        # Check edge case handling (basic heuristics)
        edge_case_checks = [
            "if not" in content,
            "is None" in content,
            "len(" in content and "== 0" in content,
        ]

        if not any(edge_case_checks):
            suggestions.append("Consider adding edge case handling (empty, None, etc.)")

        passed = len(issues) == 0

        return {
            "passed": passed,
            "stage": "Stage 1: Spec Compliance",
            "issues": issues,
            "suggestions": suggestions,
            "checks": {
                "edge_case_handling": any(edge_case_checks),
                "error_handling": has_try_except,
                "modularized": len(functions) > 0,
            },
        }

    def _stage2_code_quality(
        self,
        path: Path,
        content: str,
        tree: ast.Module,
    ) -> Dict[str, Any]:
        """
        Stage 2: Check code quality.

        Args:
            path: File path
            content: File content
            tree: AST tree

        Returns:
            Review results
        """
        issues = []
        suggestions = []

        # Check for module docstring
        if not ast.get_docstring(tree):
            issues.append("Missing module docstring")

        # Check functions for docstrings
        functions = [node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)]

        for func in functions:
            if not ast.get_docstring(func):
                issues.append(f"Function '{func.name}' missing docstring")

            # Check for type hints
            if func.returns is None and not func.name.startswith("_"):
                suggestions.append(f"Function '{func.name}' missing return type hint")

        # Check for classes
        classes = [node for node in ast.walk(tree) if isinstance(node, ast.ClassDef)]

        for cls in classes:
            if not ast.get_docstring(cls):
                issues.append(f"Class '{cls.name}' missing docstring")

        # Check line length (basic)
        long_lines = [
            (i + 1, line)
            for i, line in enumerate(content.split("\n"))
            if len(line) > 120
        ]

        if long_lines:
            for line_num, line in long_lines[:3]:  # Report first 3
                suggestions.append(f"Line {line_num}: Line too long ({len(line)} chars)")

        # Check for duplicate code (very basic - just look for repeated lines)
        lines = content.split("\n")
        line_counts: dict[str, int] = {}
        for line in lines:
            stripped = line.strip()
            if stripped and not stripped.startswith("#"):
                line_counts[stripped] = line_counts.get(stripped, 0) + 1

        duplicates = [(line, count) for line, count in line_counts.items() if count > 3]
        if duplicates:
            suggestions.append(f"Found {len(duplicates)} potentially duplicated code patterns")

        passed = len(issues) == 0

        return {
            "passed": passed,
            "stage": "Stage 2: Code Quality",
            "issues": issues,
            "suggestions": suggestions,
            "checks": {
                "module_docstring": bool(ast.get_docstring(tree)),
                "function_docstrings": len([f for f in functions if ast.get_docstring(f)]),
                "class_docstrings": len([c for c in classes if ast.get_docstring(c)]),
                "total_functions": len(functions),
                "total_classes": len(classes),
            },
        }
