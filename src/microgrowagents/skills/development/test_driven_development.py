"""
Test-driven development skill for enforcing RED-GREEN-REFACTOR cycle.

Enforces TDD workflow:
1. RED: Write failing test first
2. GREEN: Implement minimal code to pass
3. REFACTOR: Improve code quality
4. VERIFY: Run full test suite
"""

from typing import Any, Dict
import subprocess
import sys
from pathlib import Path

from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter


class TestDrivenDevelopmentSkill(BaseSkill):
    """
    Enforce RED-GREEN-REFACTOR cycle.

    Workflow:
    1. RED: Write failing test first
    2. GREEN: Implement minimal code to pass
    3. REFACTOR: Improve code quality
    4. Verify: Run full test suite

    Enforces:
    - No production code written before tests
    - Tests must fail initially
    - All tests must pass after implementation
    """

    def get_metadata(self) -> SkillMetadata:
        """Get skill metadata."""
        return SkillMetadata(
            name="test-driven-development",
            description="Enforce RED-GREEN-REFACTOR test-driven development cycle",
            category="development",
            parameters=[
                SkillParameter(
                    name="phase",
                    type="str",
                    description="TDD phase (red, green, refactor, verify)",
                    required=True,
                    options=["red", "green", "refactor", "verify"],
                ),
                SkillParameter(
                    name="test_file",
                    type="str",
                    description="Path to test file",
                    required=True,
                ),
                SkillParameter(
                    name="implementation_file",
                    type="str",
                    description="Path to implementation file",
                    required=False,
                ),
            ],
            examples=[
                "test-driven-development phase='red' test_file='tests/test_new_feature.py'",
                "test-driven-development phase='green' test_file='tests/test_new_feature.py' implementation_file='src/new_feature.py'",
                "test-driven-development phase='verify' test_file='tests/test_new_feature.py'",
            ],
            requires_database=False,
            requires_internet=False,
            supports_parallel=False,
            workflow_stage="implementation",
            triggers=["tdd", "red green refactor", "write test first"],
        )

    def execute(  # type: ignore[override]  # intentional skill-specific signature
        self,
        phase: str,
        test_file: str,
        implementation_file: str | None = None,
        **kwargs,
    ) -> Dict[str, Any]:
        """
        Execute TDD phase.

        Args:
            phase: TDD phase (red, green, refactor, verify)
            test_file: Path to test file
            implementation_file: Path to implementation file
            **kwargs: Additional arguments

        Returns:
            Result dictionary with phase results
        """
        test_path = Path(test_file)

        if phase == "red":
            return self._phase_red(test_path)
        elif phase == "green":
            return self._phase_green(test_path, implementation_file)
        elif phase == "refactor":
            return self._phase_refactor(test_path, implementation_file)
        elif phase == "verify":
            return self._phase_verify(test_path)
        else:
            return {
                "success": False,
                "error": f"Invalid phase: {phase}",
            }

    def _phase_red(self, test_path: Path) -> Dict[str, Any]:
        """
        Phase RED: Verify test fails.

        Args:
            test_path: Path to test file

        Returns:
            Result dictionary
        """
        if not test_path.exists():
            return {
                "success": False,
                "error": f"Test file not found: {test_path}",
            }

        # Run test and verify it fails
        try:
            result = subprocess.run(
                [sys.executable, "-m", "pytest", str(test_path), "-v"],
                capture_output=True,
                text=True,
                timeout=60,
            )

            test_failed = result.returncode != 0

            if not test_failed:
                return {
                    "success": False,
                    "error": "Test should fail in RED phase but it passed!",
                    "data": {
                        "phase": "RED",
                        "message": "Test passed when it should fail - write a failing test first",
                    },
                }

            return {
                "success": True,
                "data": {
                    "phase": "RED",
                    "message": "✓ Test fails as expected - ready to implement",
                    "next_step": "Move to GREEN phase: implement minimal code to pass",
                },
            }

        except Exception as e:
            return {
                "success": False,
                "error": f"Error running test: {str(e)}",
            }

    def _phase_green(self, test_path: Path, implementation_file: str | None) -> Dict[str, Any]:
        """
        Phase GREEN: Verify test passes after implementation.

        Args:
            test_path: Path to test file
            implementation_file: Path to implementation

        Returns:
            Result dictionary
        """
        if not test_path.exists():
            return {
                "success": False,
                "error": f"Test file not found: {test_path}",
            }

        # Run test and verify it passes
        try:
            result = subprocess.run(
                [sys.executable, "-m", "pytest", str(test_path), "-v"],
                capture_output=True,
                text=True,
                timeout=60,
            )

            test_passed = result.returncode == 0

            if not test_passed:
                return {
                    "success": False,
                    "data": {
                        "phase": "GREEN",
                        "message": "Test still failing - continue implementation",
                        "details": result.stdout[:500],
                    },
                }

            return {
                "success": True,
                "data": {
                    "phase": "GREEN",
                    "message": "✓ Test passes - ready to refactor",
                    "next_step": "Move to REFACTOR phase: improve code quality",
                },
            }

        except Exception as e:
            return {
                "success": False,
                "error": f"Error running test: {str(e)}",
            }

    def _phase_refactor(self, test_path: Path, implementation_file: str | None) -> Dict[str, Any]:
        """
        Phase REFACTOR: Improve code while maintaining tests.

        Args:
            test_path: Path to test file
            implementation_file: Path to implementation

        Returns:
            Result dictionary
        """
        checklist = [
            "Remove code duplication",
            "Improve variable/function names",
            "Simplify complex logic",
            "Add docstrings and comments",
            "Optimize performance if needed",
            "Ensure code follows style guide",
        ]

        # Run tests to ensure refactoring didn't break anything
        try:
            result = subprocess.run(
                [sys.executable, "-m", "pytest", str(test_path), "-v"],
                capture_output=True,
                text=True,
                timeout=60,
            )

            test_passed = result.returncode == 0

            if not test_passed:
                return {
                    "success": False,
                    "data": {
                        "phase": "REFACTOR",
                        "message": "⚠ Refactoring broke tests - revert changes",
                        "details": result.stdout[:500],
                    },
                }

            return {
                "success": True,
                "data": {
                    "phase": "REFACTOR",
                    "message": "✓ Tests still pass after refactoring",
                    "checklist": checklist,
                    "next_step": "Move to VERIFY phase: run full test suite",
                },
            }

        except Exception as e:
            return {
                "success": False,
                "error": f"Error running test: {str(e)}",
            }

    def _phase_verify(self, test_path: Path) -> Dict[str, Any]:
        """
        Phase VERIFY: Run full test suite.

        Args:
            test_path: Path to test file

        Returns:
            Result dictionary
        """
        # Run full test suite
        try:
            result = subprocess.run(
                [sys.executable, "-m", "pytest", "tests/", "-v"],
                capture_output=True,
                text=True,
                timeout=120,
            )

            all_passed = result.returncode == 0

            if not all_passed:
                return {
                    "success": False,
                    "data": {
                        "phase": "VERIFY",
                        "message": "⚠ Full test suite has failures",
                        "details": result.stdout[:500],
                    },
                }

            return {
                "success": True,
                "data": {
                    "phase": "VERIFY",
                    "message": "✓ All tests pass - TDD cycle complete!",
                    "next_step": "Commit changes and start next feature",
                },
            }

        except Exception as e:
            return {
                "success": False,
                "error": f"Error running test suite: {str(e)}",
            }
