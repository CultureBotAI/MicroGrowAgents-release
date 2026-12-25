"""
ValidateLinkML skill for schema validation with iterative error fixing.

This skill validates YAML/JSON files against LinkML schemas (MP_plus recommendations,
decision logs, provenance files) and enables iterative error fixing within prompts
like the v13 experimental analysis workflow.

Features:
- Validates any LinkML-structured file (recommendations, decision logs, provenance)
- Parses validation errors into structured, actionable format
- Supports single file, directory, or pattern-based validation
- Enables iterative fix loops: validate → identify errors → fix → re-validate
- Integrates seamlessly with prompts for automated validation checkpoints

Examples:
    >>> from microgrowagents.skills.meta.validate_linkml import ValidateLinkMLSkill
    >>> skill = ValidateLinkMLSkill()
    >>>
    >>> # Validate single file
    >>> result = skill.execute(target="recommendations_v13.yaml")
    >>> print(result["success"])
    True
    >>>
    >>> # Validate directory
    >>> result = skill.execute(target="data/designs/MP_plus/MP_plus_v13/")
    >>> print(f"Validated {result['data']['files_validated']} files")
    Validated 5 files
    >>>
    >>> # Validate with glob pattern
    >>> result = skill.execute(target="data/designs/*/recommendations_*.yaml")
    >>> print(f"Total errors: {result['data']['total_errors']}")
    Total errors: 0
"""

import json

from microgrowagents.failures import report_degraded_operation
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List

from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter


class ValidateLinkMLSkill(BaseSkill):
    """
    Validate YAML/JSON files against LinkML schemas with iterative error fixing.

    This skill wraps linkml-validate to provide structured error reporting,
    auto-detection of target classes, and actionable fix suggestions for LLMs.
    """

    def get_metadata(self) -> SkillMetadata:
        """Return skill metadata."""
        return SkillMetadata(
            name="validate-linkml",
            description="Validate YAML/JSON files against LinkML schemas with iterative error fixing",
            category="meta",
            parameters=[
                SkillParameter(
                    name="target",
                    type="str",
                    description="File path, directory, or glob pattern to validate",
                    required=True,
                ),
                SkillParameter(
                    name="schema_path",
                    type="str",
                    description="Path to LinkML schema YAML file",
                    required=False,
                    default="src/microgrowagents/schema/mp_plus_schema.yaml",
                ),
                SkillParameter(
                    name="target_class",
                    type="str",
                    description="LinkML class to validate against (auto-detect if not specified)",
                    required=False,
                    default="MPPlusRecommendationSet",
                    options=["MPPlusRecommendationSet", "ProvenanceMetadata", "Decision"],
                ),
                SkillParameter(
                    name="strict",
                    type="bool",
                    description="Fail on warnings (not just errors)",
                    required=False,
                    default=False,
                ),
                SkillParameter(
                    name="include_context",
                    type="bool",
                    description="Include additional context in error reports",
                    required=False,
                    default=True,
                ),
            ],
            examples=[
                "validate-linkml --target recommendations_v13.yaml",
                "validate-linkml --target data/designs/MP_plus/MP_plus_v13/",
                "validate-linkml --target 'data/designs/*/recommendations_*.yaml'",
                "validate-linkml --target decision_log.json --target_class ProvenanceMetadata --strict",
            ],
            requires_database=False,
            requires_internet=False,
            version="1.0.0",
            workflow_stage="testing",
            requires_verification=True,
            supports_parallel=True,
            triggers=[
                "validate linkml",
                "validate yaml",
                "validate schema",
                "check mp_plus",
                "validate recommendations",
            ],
        )

    def execute(  # type: ignore[override]  # intentional skill-specific signature
        self,
        target: str,
        schema_path: str = "src/microgrowagents/schema/mp_plus_schema.yaml",
        target_class: str = "MPPlusRecommendationSet",
        strict: bool = False,
        include_context: bool = True,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        """
        Execute LinkML validation.

        Args:
            target: File path, directory, or glob pattern to validate
            schema_path: Path to LinkML schema YAML file
            target_class: LinkML class to validate against (auto-detect if not specified)
            strict: Fail on warnings (not just errors)
            include_context: Include additional context in error reports
            **kwargs: Additional arguments (ignored)

        Returns:
            {
                "success": bool,
                "data": {
                    "files_validated": int,
                    "total_errors": int,
                    "total_warnings": int,
                    "validation_results": [
                        {
                            "file": str,
                            "valid": bool,
                            "error_count": int,
                            "errors": [
                                {
                                    "file": str,
                                    "line": int,
                                    "field": str,
                                    "constraint": str,
                                    "message": str,
                                    "fix_suggestion": str
                                }
                            ]
                        }
                    ]
                },
                "metadata": {
                    "schema_path": str,
                    "target_class": str,
                    "strict_mode": bool
                }
            }
        """
        # 1. Resolve target to list of files
        files_to_validate = self._resolve_target(target)

        if not files_to_validate:
            return {"success": False, "error": f"No files found: {target}"}

        # 2. Validate schema exists
        schema_path_obj = Path(schema_path)
        if not schema_path_obj.exists():
            return {"success": False, "error": f"Schema not found: {schema_path}"}

        # 3. Validate the files over a bounded pool (#222): each validation is
        # a linkml-validate subprocess whose cost is interpreter start plus
        # schema compile, so serial N-file runs cost N x ~1.2 s (the 10-file
        # glob test measured 11.8 s). Threads suffice — the work is waiting on
        # subprocesses — and executor.map preserves INPUT ORDER, which several
        # tests assert positionally. The bound (4) keeps subprocess fan-out
        # polite alongside concurrent pytest/DuckDB activity (the #222 caveat).
        from concurrent.futures import ThreadPoolExecutor

        def _validate_one(file_path: Path) -> Dict[str, Any]:
            detected_class = self._detect_target_class(file_path, target_class)
            return self._validate_file(
                file_path, str(schema_path_obj), detected_class, include_context
            )

        max_workers = min(4, len(files_to_validate))
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            results = list(pool.map(_validate_one, files_to_validate))

        total_errors = sum(r["error_count"] for r in results)
        total_warnings = sum(r.get("warning_count", 0) for r in results)

        # 4. Determine success
        success = total_errors == 0 and (not strict or total_warnings == 0)

        # 5. Return results
        return {
            "success": success,
            "data": {
                "files_validated": len(files_to_validate),
                "total_errors": total_errors,
                "total_warnings": total_warnings,
                "validation_results": results,
            },
            "metadata": {
                "schema_path": schema_path,
                "target_class": target_class,
                "strict_mode": strict,
            },
        }

    def _resolve_target(self, target: str) -> List[Path]:
        """
        Resolve target to list of file paths.

        Args:
            target: File path, directory, or glob pattern

        Returns:
            List of Path objects to validate
        """
        target_path = Path(target)

        # Single file
        if target_path.is_file():
            return [target_path]

        # Directory - find all YAML/JSON files
        if target_path.is_dir():
            yaml_files = list(target_path.glob("*.yaml")) + list(target_path.glob("*.yml"))
            json_files = list(target_path.glob("*.json"))
            return sorted(yaml_files + json_files)

        # Glob pattern
        if "*" in target:
            # Get parent directory and pattern
            parts = target.split("/")
            pattern_parts = []
            base_parts = []

            # Find where the glob starts
            for i, part in enumerate(parts):
                if "*" in part:
                    pattern_parts = parts[i:]
                    base_parts = parts[:i]
                    break

            if base_parts:
                base_path = Path("/".join(base_parts))
            else:
                base_path = Path(".")

            pattern = "/".join(pattern_parts)

            # Use rglob if pattern contains **
            if "**" in pattern:
                pattern = pattern.replace("**/", "")
                return sorted(base_path.rglob(pattern))
            else:
                return sorted(base_path.glob(pattern))

        return []

    def _detect_target_class(self, file_path: Path, default_class: str) -> str:
        """
        Auto-detect LinkML target class from file content.

        Args:
            file_path: Path to file to inspect
            default_class: Default class if detection fails

        Returns:
            Detected LinkML class name
        """
        try:
            # For YAML files
            if file_path.suffix in [".yaml", ".yml"]:
                with open(file_path) as f:
                    content = f.read(500)  # First 500 chars

                    # Check for MPPlusRecommendationSet markers
                    if "metadata:" in content and "additional_ingredients:" in content:
                        return "MPPlusRecommendationSet"

                    # Check for ProvenanceMetadata markers
                    if "decisions:" in content and "skills_used:" in content:
                        return "ProvenanceMetadata"

            # For JSON files
            if file_path.suffix == ".json":
                with open(file_path) as f:
                    data = json.load(f)

                    # Check for ProvenanceMetadata
                    if "decisions" in data and "total_decisions" in data:
                        return "ProvenanceMetadata"

                    # Check for MPPlusRecommendationSet
                    if "metadata" in data and "additional_ingredients" in data:
                        return "MPPlusRecommendationSet"

        except Exception as error:
            # If detection fails, use default
            report_degraded_operation(
                "skills.linkml.detect_target_class", error,
                path=str(file_path), fallback=default_class,
            )

        return default_class

    def _validate_file(
        self,
        file_path: Path,
        schema_path: str,
        target_class: str,
        include_context: bool,
    ) -> Dict[str, Any]:
        """
        Validate single file with linkml-validate.

        Args:
            file_path: Path to file to validate
            schema_path: Path to schema file
            target_class: LinkML class to validate against
            include_context: Include additional context in errors

        Returns:
            {
                "file": str,
                "valid": bool,
                "error_count": int,
                "warning_count": int,
                "errors": List[Dict[str, Any]]
            }
        """
        try:
            cmd = [
                "linkml-validate",
                "-s",
                schema_path,
                "-C",
                target_class,
                str(file_path),
            ]

            # Note: linkml-validate doesn't have a -D flag for detailed output
            # We'll parse whatever output it provides

            # Run validation with 30s timeout
            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=30
            )

            if result.returncode == 0:
                return {
                    "file": str(file_path),
                    "valid": True,
                    "error_count": 0,
                    "warning_count": 0,
                    "errors": [],
                }
            else:
                # Parse errors from stderr or stdout (linkml-validate writes to stdout)
                error_output = result.stderr if result.stderr else result.stdout
                errors = self._parse_validation_errors(error_output, str(file_path))

                return {
                    "file": str(file_path),
                    "valid": False,
                    "error_count": len(errors),
                    "warning_count": 0,  # linkml-validate doesn't distinguish warnings
                    "errors": errors,
                }

        except FileNotFoundError:
            return {
                "file": str(file_path),
                "valid": False,
                "error_count": 1,
                "warning_count": 0,
                "errors": [
                    {
                        "file": str(file_path),
                        "constraint": "tool_missing",
                        "message": "linkml-validate not installed",
                        "fix_suggestion": "Install linkml: uv add linkml",
                    }
                ],
            }

        except subprocess.TimeoutExpired:
            return {
                "file": str(file_path),
                "valid": False,
                "error_count": 1,
                "warning_count": 0,
                "errors": [
                    {
                        "file": str(file_path),
                        "constraint": "timeout",
                        "message": "Validation timed out (>30s)",
                        "fix_suggestion": "Check for circular references or very large file size",
                    }
                ],
            }

    def _parse_validation_errors(self, error_output: str, file_path: str) -> List[Dict[str, Any]]:
        """
        Parse linkml-validate error output into structured errors.

        Args:
            error_output: Error output from linkml-validate (stdout or stderr)
            file_path: Path to file being validated

        Returns:
            List of error dicts with:
            - file: str
            - line: int (optional)
            - field: str (optional)
            - constraint: str
            - message: str
            - fix_suggestion: str
        """
        errors = []

        # Parse error output line by line
        lines = error_output.strip().split("\n")

        for line in lines:
            if not line.strip():
                continue

            error: Dict[str, Any] = {
                "file": file_path,
                "message": line.strip(),
            }

            # Extract field name if present (pattern: 'field_name')
            field_match = re.search(r"'([^']+)'", line)
            if field_match:
                error["field"] = field_match.group(1)

            # Detect constraint type and provide fix suggestions
            line_lower = line.lower()

            if "required" in line_lower and ("missing" in line_lower or "expected" in line_lower or "property" in line_lower):
                error["constraint"] = "required"
                field_name = error.get("field", "field")
                error["fix_suggestion"] = f"Add missing required field: {field_name}"

            elif "minimum" in line_lower or "must be >=" in line_lower:
                error["constraint"] = "minimum_value"
                error["fix_suggestion"] = "Increase value to meet minimum constraint"

            elif "maximum" in line_lower or "must be <=" in line_lower:
                error["constraint"] = "maximum_value"
                error["fix_suggestion"] = "Decrease value to meet maximum constraint"

            elif "pattern" in line_lower or "regex" in line_lower or "format" in line_lower:
                error["constraint"] = "pattern"
                error["fix_suggestion"] = "Update value to match required pattern/format"

            elif "permissible" in line_lower or "enum" in line_lower or "allowed" in line_lower:
                error["constraint"] = "permissible_values"
                error["fix_suggestion"] = "Change value to one of the allowed options"

            elif "type" in line_lower and ("mismatch" in line_lower or "expected" in line_lower):
                error["constraint"] = "type"
                error["fix_suggestion"] = "Change value to correct data type"

            elif "unique" in line_lower or "duplicate" in line_lower:
                error["constraint"] = "unique"
                error["fix_suggestion"] = "Remove duplicate value or ensure uniqueness"

            else:
                # Generic error
                error["constraint"] = "validation_error"
                error["fix_suggestion"] = "Review validation message and fix according to schema requirements"

            errors.append(error)

        return errors
