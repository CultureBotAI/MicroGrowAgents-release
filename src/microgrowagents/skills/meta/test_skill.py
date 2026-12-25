"""
Test-skill meta-skill for running comprehensive skill tests.

Executes multiple test types:
- Pytest unit tests
- Doctests
- Type checking (mypy)
- Linting (ruff)
- Documentation validation
"""

from typing import Any, Dict, List
from pathlib import Path
import subprocess
import sys

from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter
from microgrowagents.failures import report_degraded_operation


class TestSkillSkill(BaseSkill):
    """
    Run comprehensive tests for a skill.

    Executes:
    - Pytest unit tests
    - Doctests
    - Type checking (mypy)
    - Linting (ruff)
    - Documentation validation

    Returns: Test results with pass/fail per check
    """

    # Public API name is intentionally TestSkillSkill; this is production code,
    # not a pytest container.
    __test__ = False

    def get_metadata(self) -> SkillMetadata:
        """Get skill metadata."""
        return SkillMetadata(
            name="test-skill",
            description="Run comprehensive tests for a skill",
            category="meta",
            parameters=[
                SkillParameter(
                    name="skill_name",
                    type="str",
                    description="Skill name to test (e.g., 'predict-concentration')",
                    required=True,
                ),
                SkillParameter(
                    name="test_types",
                    type="List[str]",
                    description="Types of tests to run (pytest, doctest, mypy, ruff, docs)",
                    required=False,
                    options=["pytest", "doctest", "mypy", "ruff", "docs", "all"],
                ),
                SkillParameter(
                    name="verbose",
                    type="bool",
                    description="Show verbose output",
                    required=False,
                    default=False,
                ),
            ],
            examples=[
                "test-skill skill_name='predict-concentration'",
                "test-skill skill_name='analyze-pathway' test_types=['pytest', 'doctest']",
                "test-skill skill_name='validate-media' verbose=True",
            ],
            requires_database=False,
            requires_internet=False,
            supports_parallel=True,
            workflow_stage="testing",
            triggers=["test skill", "run tests"],
        )

    def execute(  # type: ignore[override]  # intentional skill-specific signature
        self,
        skill_name: str,
        test_types: List[str] | None = None,
        verbose: bool = False,
        **kwargs,
    ) -> Dict[str, Any]:
        """
        Execute skill tests.

        Args:
            skill_name: Skill name to test
            test_types: Types of tests to run (defaults to all)
            verbose: Show verbose output
            **kwargs: Additional arguments

        Returns:
            Result dictionary with test results
        """
        if test_types is None or "all" in test_types:
            test_types = ["pytest", "doctest", "mypy", "ruff", "docs"]

        # Find skill files
        skill_module = skill_name.replace("-", "_")
        test_file = Path("tests/skills") / f"test_{skill_module}.py"

        results = {}

        # Run pytest
        if "pytest" in test_types:
            results["pytest"] = self._run_pytest(test_file, verbose)

        # Run doctests
        if "doctest" in test_types:
            results["doctest"] = self._run_doctest(skill_name, verbose)

        # Run mypy
        if "mypy" in test_types:
            results["mypy"] = self._run_mypy(skill_name, verbose)

        # Run ruff
        if "ruff" in test_types:
            results["ruff"] = self._run_ruff(skill_name, verbose)

        # Check documentation
        if "docs" in test_types:
            results["docs"] = self._check_docs(skill_name)

        # Determine overall success
        all_passed = all(result["passed"] for result in results.values())

        return {
            "success": all_passed,
            "data": {
                "skill_name": skill_name,
                "test_results": results,
                "summary": {
                    "total_checks": len(results),
                    "passed_checks": sum(1 for r in results.values() if r["passed"]),
                    "failed_checks": sum(1 for r in results.values() if not r["passed"]),
                },
            },
            "metadata": {
                "test_types": test_types,
                "verbose": verbose,
            },
        }

    def _run_pytest(self, test_file: Path, verbose: bool) -> Dict[str, Any]:
        """
        Run pytest for skill.

        Args:
            test_file: Path to test file
            verbose: Verbose output

        Returns:
            Test result dictionary
        """
        if not test_file.exists():
            return {
                "passed": False,
                "message": f"Test file not found: {test_file}",
                "count": 0,
            }

        try:
            # Run pytest
            cmd = [sys.executable, "-m", "pytest", str(test_file), "-v"]
            if not verbose:
                cmd.append("-q")

            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=60,
            )

            passed = result.returncode == 0
            output = result.stdout if verbose else ""

            # Count tests from output
            count = 0
            if "passed" in result.stdout:
                try:
                    # Parse "X passed" from output
                    parts = result.stdout.split()
                    for i, part in enumerate(parts):
                        if part == "passed" and i > 0:
                            count = int(parts[i - 1])
                            break
                except (ValueError, IndexError):
                    # Pytest output format differed; the command verdict remains valid.
                    count = 0

            return {
                "passed": passed,
                "message": "All tests passed" if passed else "Some tests failed",
                "count": count,
                "output": output,
            }

        except subprocess.TimeoutExpired:
            return {
                "passed": False,
                "message": "Tests timed out",
                "count": 0,
            }
        except Exception as e:
            return {
                "passed": False,
                "message": f"Error running pytest: {str(e)}",
                "count": 0,
            }

    def _run_doctest(self, skill_name: str, verbose: bool) -> Dict[str, Any]:
        """
        Run doctests for skill.

        Args:
            skill_name: Skill name
            verbose: Verbose output

        Returns:
            Test result dictionary
        """
        # Find skill module
        skill_class = self._find_skill_class(skill_name)
        if skill_class is None:
            return {
                "passed": False,
                "message": "Skill not found",
                "count": 0,
            }

        try:
            import doctest
            import importlib

            # Get module path
            module_path = skill_class.__module__
            module = importlib.import_module(module_path)

            # Run doctests
            results = doctest.testmod(module, verbose=verbose)

            passed = results.failed == 0
            count = results.attempted

            return {
                "passed": passed,
                "message": f"{results.attempted} doctests, {results.failed} failed",
                "count": count,
            }

        except Exception as e:
            return {
                "passed": False,
                "message": f"Error running doctests: {str(e)}",
                "count": 0,
            }

    def _run_mypy(self, skill_name: str, verbose: bool) -> Dict[str, Any]:
        """
        Run mypy type checking for skill.

        Args:
            skill_name: Skill name
            verbose: Verbose output

        Returns:
            Test result dictionary
        """
        # Find skill file
        skill_class = self._find_skill_class(skill_name)
        if skill_class is None:
            return {
                "passed": False,
                "message": "Skill not found",
                "count": 0,
            }

        try:
            import importlib.util

            # Get module file path
            module_path = skill_class.__module__
            spec = importlib.util.find_spec(module_path)
            if spec is None or spec.origin is None:
                return {
                    "passed": False,
                    "message": "Could not find skill module",
                    "count": 0,
                }

            skill_file = Path(spec.origin)

            # Run mypy
            cmd = [sys.executable, "-m", "mypy", str(skill_file)]
            if not verbose:
                cmd.append("--no-error-summary")

            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=30,
            )

            passed = result.returncode == 0
            output = result.stdout if verbose else ""

            return {
                "passed": passed,
                "message": "Type checking passed" if passed else "Type errors found",
                "count": 1,
                "output": output,
            }

        except subprocess.TimeoutExpired:
            return {
                "passed": False,
                "message": "Type checking timed out",
                "count": 0,
            }
        except Exception as e:
            return {
                "passed": False,
                "message": f"Error running mypy: {str(e)}",
                "count": 0,
            }

    def _run_ruff(self, skill_name: str, verbose: bool) -> Dict[str, Any]:
        """
        Run ruff linting for skill.

        Args:
            skill_name: Skill name
            verbose: Verbose output

        Returns:
            Test result dictionary
        """
        # Find skill file
        skill_class = self._find_skill_class(skill_name)
        if skill_class is None:
            return {
                "passed": False,
                "message": "Skill not found",
                "count": 0,
            }

        try:
            import importlib.util

            # Get module file path
            module_path = skill_class.__module__
            spec = importlib.util.find_spec(module_path)
            if spec is None or spec.origin is None:
                return {
                    "passed": False,
                    "message": "Could not find skill module",
                    "count": 0,
                }

            skill_file = Path(spec.origin)

            # Run ruff
            cmd = [sys.executable, "-m", "ruff", "check", str(skill_file)]
            if not verbose:
                cmd.append("--quiet")

            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=30,
            )

            passed = result.returncode == 0
            output = result.stdout if verbose else ""

            return {
                "passed": passed,
                "message": "Linting passed" if passed else "Linting issues found",
                "count": 1,
                "output": output,
            }

        except subprocess.TimeoutExpired:
            return {
                "passed": False,
                "message": "Linting timed out",
                "count": 0,
            }
        except Exception as e:
            return {
                "passed": False,
                "message": f"Error running ruff: {str(e)}",
                "count": 0,
            }

    def _check_docs(self, skill_name: str) -> Dict[str, Any]:
        """
        Check documentation exists.

        Args:
            skill_name: Skill name

        Returns:
            Test result dictionary
        """
        doc_file = Path(".claude/skills") / f"{skill_name}.md"

        if not doc_file.exists():
            return {
                "passed": False,
                "message": f"Documentation not found: {doc_file}",
                "count": 0,
            }

        # Check doc file is not empty
        content = doc_file.read_text()
        if len(content.strip()) == 0:
            return {
                "passed": False,
                "message": "Documentation file is empty",
                "count": 0,
            }

        return {
            "passed": True,
            "message": f"Documentation found ({len(content)} bytes)",
            "count": 1,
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
                "skills.test.find_class", error, skill_name=skill_name
            )
            return None
