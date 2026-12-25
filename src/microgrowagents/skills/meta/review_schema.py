"""Schema review skill for auditing LinkML schema usage.

This skill audits LinkML schemas across the codebase to identify:
- Orphaned schemas (defined but not used)
- Manual reimplementations of schema validation
- Missing input/output validation
- Schema-code gaps

Example:
    >>> from microgrowagents.skills.meta.review_schema import SchemaReviewSkill
    >>> skill = SchemaReviewSkill()
    >>> result = skill.execute(project_root="/path/to/project")
    >>> print(f"Found {len(result['data']['schemas'])} schemas")
    >>> print(f"Total findings: {result['data']['summary']['total_findings']}")
"""

import ast
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter
from microgrowagents.failures import report_degraded_operation


@dataclass
class SchemaRecord:
    """A discovered LinkML schema file.

    Attributes:
        path: Path to the schema YAML file
        name: Schema name (without .yaml extension)
        title: Schema title from metadata
        tree_root_class: The tree_root class if specified
        classes: List of class names in the schema
        has_dataclasses: Whether Python dataclasses exist
        dataclasses_path: Path to dataclasses file if it exists
    """

    path: Path
    name: str
    title: str
    tree_root_class: Optional[str]
    classes: List[str]
    has_dataclasses: bool
    dataclasses_path: Optional[Path]


@dataclass
class ValidationUsage:
    """One observed use (or gap) of schema validation.

    Attributes:
        schema_name: Name of the schema being validated
        file_path: Path to file with validation code
        line_number: Line number of validation
        usage_type: Type of validation usage
        description: Human-readable description
        direction: Data flow direction
        is_gap: Whether this represents a validation gap
    """

    schema_name: str
    file_path: Path
    line_number: int
    usage_type: str  # 'linkml_validate', 'manual_reimplementation', 'schemaview_load', 'no_validation'
    description: str
    direction: str  # 'input', 'output', 'intermediate'
    is_gap: bool


@dataclass
class DataIOPoint:
    """A point where data is read or written.

    Attributes:
        file_path: Path to file with I/O operation
        line_number: Line number of I/O operation
        io_type: Type of I/O operation
        data_format: Format of data being read/written
        likely_schema: Likely schema for this data
        is_validated: Whether validation was found nearby
        evidence: Code snippet showing the I/O operation
    """

    file_path: Path
    line_number: int
    io_type: str  # 'read' or 'write'
    data_format: str  # 'csv', 'tsv', 'yaml', 'json', etc.
    likely_schema: Optional[str]
    is_validated: bool
    evidence: str  # Code snippet


@dataclass
class SchemaReviewFinding:
    """A gap or issue with prioritized recommendation.

    Attributes:
        severity: Severity level
        category: Category of finding
        schema_name: Name of affected schema
        affected_files: List of affected file paths
        description: Human-readable description
        recommendation: Recommended action
        effort: Estimated effort to fix
        priority: Priority ranking (1=highest)
    """

    severity: str  # 'error', 'warning', 'info'
    category: str  # 'missing_validation', 'manual_reimplementation', 'orphan_schema', etc.
    schema_name: str
    affected_files: List[Path]
    description: str
    recommendation: str
    effort: str  # 'low', 'medium', 'high'
    priority: int  # 1-5, lower is more urgent


@dataclass
class SchemaReviewResult:
    """Complete skill output.

    Attributes:
        schemas: List of discovered schemas
        validation_usages: List of validation usages found
        data_io_points: List of data I/O points found
        findings: List of findings with recommendations
        summary: Summary statistics
    """

    schemas: List[SchemaRecord]
    validation_usages: List[ValidationUsage]
    data_io_points: List[DataIOPoint]
    findings: List[SchemaReviewFinding]
    summary: Dict[str, Any]


class SchemaReviewSkill(BaseSkill):
    """Audit LinkML schemas for usage gaps and manual reimplementations.

    This skill scans the codebase to:
    1. Discover all LinkML schema files
    2. Find validation usage (linkml-validate, manual code)
    3. Find data I/O points (reads/writes)
    4. Identify gaps and generate recommendations

    The skill does NOT require a database connection.
    """

    def get_metadata(self) -> SkillMetadata:
        """Return skill metadata.

        Returns:
            SkillMetadata with skill configuration
        """
        return SkillMetadata(
            name="review-schema",
            description="Audit LinkML schemas for usage gaps and manual reimplementations",
            category="meta",
            # Stated, not defaulted (#224): this was the one skill of 60 that
            # never mentioned it — parallel-unsafe by silence. False kept as
            # the explicit decision to preserve executor behavior; the skill
            # is read-only, so True is likely defensible if ever needed.
            supports_parallel=False,
            parameters=[
                SkillParameter(
                    name="project_root",
                    type="str",
                    required=False,
                    default=".",
                    description="Root directory of the project",
                ),
                SkillParameter(
                    name="schema_dir",
                    type="str",
                    required=False,
                    description="Directory containing LinkML schemas",
                ),
                SkillParameter(
                    name="src_dir",
                    type="str",
                    required=False,
                    description="Directory containing source code",
                ),
                SkillParameter(
                    name="scripts_dir",
                    type="str",
                    required=False,
                    description="Directory containing scripts",
                ),
                SkillParameter(
                    name="strict",
                    type="bool",
                    required=False,
                    default=False,
                    description="Strict mode: promote warnings to errors",
                ),
            ],
            requires_database=False,
            requires_internet=False,
            version="1.0.0",
            workflow_stage="review",
            triggers=["review schemas", "audit schemas", "schema gaps"],
            examples=[
                "review-schema",
                "review-schema schema_dir='src/microgrowagents/schema' strict=True",
            ],
        )

    def execute(
        self,
        project_root: str = ".",
        schema_dir: Optional[str] = None,
        src_dir: Optional[str] = None,
        scripts_dir: Optional[str] = None,
        strict: bool = False,
        **kwargs,
    ) -> Dict[str, Any]:
        """Run complete schema review.

        Args:
            project_root: Root directory of the project
            schema_dir: Directory containing LinkML schemas (default: project_root/src/microgrowagents/schema)
            src_dir: Directory containing source code (default: project_root/src/microgrowagents)
            scripts_dir: Directory containing scripts (default: project_root/scripts)
            strict: Strict mode - promote warnings to errors
            **kwargs: Additional parameters (ignored)

        Returns:
            Dict with success status, data, and metadata

        Example:
            >>> skill = SchemaReviewSkill()
            >>> result = skill.execute(project_root="/path/to/project")
            >>> print(result['data']['summary']['total_findings'])
        """
        try:
            # Resolve paths
            project_path = Path(project_root).resolve()

            if schema_dir is None:
                schema_path = project_path / "src" / "microgrowagents" / "schema"
            else:
                schema_path = Path(schema_dir).resolve()

            if src_dir is None:
                src_path = project_path / "src" / "microgrowagents"
            else:
                src_path = Path(src_dir).resolve()

            if scripts_dir is None:
                scripts_path = project_path / "scripts"
            else:
                scripts_path = Path(scripts_dir).resolve()

            # Check if schema directory exists
            if not schema_path.exists():
                return {
                    "success": False,
                    "error": f"Schema directory not found: {schema_path}",
                    "data": {
                        "schemas": [],
                        "validation_usages": [],
                        "data_io_points": [],
                        "findings": [],
                        "summary": {},
                    },
                    "metadata": {
                        "skill": "review-schema",
                        "version": "1.0.0",
                        "timestamp": datetime.now().isoformat(),
                    },
                }

            # Step 1: Discover schemas
            schemas = self._discover_schemas(schema_path)

            # Step 2: Scan validation usages
            validation_usages = self._scan_validation_usages(src_path, scripts_path, schemas)

            # Step 3: Scan data I/O points
            data_io_points = self._scan_data_io_points(src_path, scripts_path)

            # Step 4: Correlate validations to I/O
            data_io_points = self._correlate_validations_to_io(data_io_points, validation_usages)

            # Step 5: Identify findings
            findings = self._identify_findings(schemas, validation_usages, data_io_points)

            # Apply strict mode
            if strict:
                findings = self._apply_strict_mode(findings)

            # Step 6: Build summary
            summary = self._build_summary(schemas, validation_usages, data_io_points, findings)

            # Convert to dicts for JSON serialization
            result_data = SchemaReviewResult(
                schemas=schemas,
                validation_usages=validation_usages,
                data_io_points=data_io_points,
                findings=findings,
                summary=summary,
            )

            return {
                "success": True,
                "data": self._to_dict(result_data),
                "metadata": {
                    "skill": "review-schema",
                    "version": "1.0.0",
                    "timestamp": datetime.now().isoformat(),
                    "project_root": str(project_path),
                    "schema_dir": str(schema_path),
                    "src_dir": str(src_path),
                    "scripts_dir": str(scripts_path),
                    "strict": strict,
                },
            }

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "data": {
                    "schemas": [],
                    "validation_usages": [],
                    "data_io_points": [],
                    "findings": [],
                    "summary": {},
                },
                "metadata": {
                    "skill": "review-schema",
                    "version": "1.0.0",
                    "timestamp": datetime.now().isoformat(),
                },
            }

    def _discover_schemas(self, schema_dir: Path) -> List[SchemaRecord]:
        """Find all LinkML YAML files in schema_dir.

        Args:
            schema_dir: Directory to search for schemas

        Returns:
            List of SchemaRecord objects
        """
        schemas: list = []

        if not schema_dir.exists():
            return schemas

        for yaml_file in schema_dir.glob("*.yaml"):
            try:
                with open(yaml_file) as f:
                    schema_data = yaml.safe_load(f)

                # Only treat as schema if it has 'classes' key
                if not schema_data or "classes" not in schema_data:
                    continue

                name = schema_data.get("id", yaml_file.stem)
                title = schema_data.get("title", schema_data.get("name", name))
                classes = list(schema_data.get("classes", {}).keys())

                # Check for tree_root annotation
                tree_root = None
                for class_name, class_def in schema_data.get("classes", {}).items():
                    if class_def and class_def.get("tree_root"):
                        tree_root = class_name
                        break

                # Check for dataclasses file
                dataclasses_file = schema_dir / f"{yaml_file.stem}_dataclasses.py"
                has_dataclasses = dataclasses_file.exists()

                schemas.append(
                    SchemaRecord(
                        path=yaml_file,
                        name=name,
                        title=title,
                        tree_root_class=tree_root,
                        classes=classes,
                        has_dataclasses=has_dataclasses,
                        dataclasses_path=dataclasses_file if has_dataclasses else None,
                    )
                )

            except Exception as error:
                # Skip files that can't be parsed as YAML schemas
                report_degraded_operation(
                    "skills.schema_review.parse_schema", error, path=str(yaml_file)
                )
                continue

        return schemas

    def _scan_validation_usages(
        self, src_dir: Path, scripts_dir: Path, schemas: List[SchemaRecord]
    ) -> List[ValidationUsage]:
        """Find schema validation usage via AST.

        Args:
            src_dir: Source code directory
            scripts_dir: Scripts directory
            schemas: List of discovered schemas

        Returns:
            List of ValidationUsage objects
        """
        usages = []

        # Scan both src and scripts
        for base_dir in [src_dir, scripts_dir]:
            if not base_dir.exists():
                continue

            for py_file in base_dir.rglob("*.py"):
                try:
                    content = py_file.read_text()
                    tree = ast.parse(content)

                    # Look for validation-related imports and calls
                    for node in ast.walk(tree):
                        # Check for linkml-validate usage
                        if isinstance(node, ast.ImportFrom):
                            if node.module and "linkml" in node.module:
                                usages.append(
                                    ValidationUsage(
                                        schema_name="",
                                        file_path=py_file,
                                        line_number=node.lineno,
                                        usage_type="linkml_validate",
                                        description=f"Imports linkml: {node.module}",
                                        direction="intermediate",
                                        is_gap=False,
                                    )
                                )

                        # Check for manual validation functions
                        if isinstance(node, ast.FunctionDef):
                            if "validate" in node.name.lower() and "schema" in py_file.name.lower():
                                usages.append(
                                    ValidationUsage(
                                        schema_name="",
                                        file_path=py_file,
                                        line_number=node.lineno,
                                        usage_type="manual_reimplementation",
                                        description=f"Manual validation function: {node.name}",
                                        direction="intermediate",
                                        is_gap=True,
                                    )
                                )

                except Exception as error:
                    # Skip files that can't be parsed
                    report_degraded_operation(
                        "skills.schema_review.scan_validation", error,
                        path=str(py_file),
                    )
                    continue

        return usages

    def _scan_data_io_points(self, src_dir: Path, scripts_dir: Path) -> List[DataIOPoint]:
        """Find all data read/write points via AST.

        Args:
            src_dir: Source code directory
            scripts_dir: Scripts directory

        Returns:
            List of DataIOPoint objects
        """
        io_points = []

        for base_dir in [src_dir, scripts_dir]:
            if not base_dir.exists():
                continue

            for py_file in base_dir.rglob("*.py"):
                try:
                    content = py_file.read_text()
                    tree = ast.parse(content)

                    for node in ast.walk(tree):
                        # Look for pd.read_csv, pd.read_table, etc.
                        if isinstance(node, ast.Call):
                            if isinstance(node.func, ast.Attribute):
                                func_name = node.func.attr

                                # CSV/TSV reads
                                if func_name in ["read_csv", "read_table"]:
                                    io_points.append(
                                        DataIOPoint(
                                            file_path=py_file,
                                            line_number=node.lineno,
                                            io_type="read",
                                            data_format="csv",
                                            likely_schema=None,
                                            is_validated=False,
                                            evidence=f"Line {node.lineno}: {func_name}()",
                                        )
                                    )

                                # YAML/JSON reads
                                elif func_name in ["safe_load", "load"]:
                                    io_points.append(
                                        DataIOPoint(
                                            file_path=py_file,
                                            line_number=node.lineno,
                                            io_type="read",
                                            data_format="yaml",
                                            likely_schema=None,
                                            is_validated=False,
                                            evidence=f"Line {node.lineno}: {func_name}()",
                                        )
                                    )

                                # CSV/TSV writes
                                elif func_name in ["to_csv"]:
                                    io_points.append(
                                        DataIOPoint(
                                            file_path=py_file,
                                            line_number=node.lineno,
                                            io_type="write",
                                            data_format="csv",
                                            likely_schema=None,
                                            is_validated=False,
                                            evidence=f"Line {node.lineno}: {func_name}()",
                                        )
                                    )

                except Exception as error:
                    # Skip files that can't be parsed
                    report_degraded_operation(
                        "skills.schema_review.scan_data_io", error,
                        path=str(py_file),
                    )
                    continue

        return io_points

    def _correlate_validations_to_io(
        self, io_points: List[DataIOPoint], usages: List[ValidationUsage]
    ) -> List[DataIOPoint]:
        """Mark DataIOPoints as validated if validation found nearby.

        'Nearby' = same file AND within 20 lines.

        Args:
            io_points: List of I/O points
            usages: List of validation usages

        Returns:
            Updated list of I/O points
        """
        for io_point in io_points:
            for usage in usages:
                if usage.file_path == io_point.file_path:
                    # Check if validation is within 20 lines
                    if abs(usage.line_number - io_point.line_number) <= 20:
                        io_point.is_validated = True
                        break

        return io_points

    def _identify_findings(
        self,
        schemas: List[SchemaRecord],
        usages: List[ValidationUsage],
        io_points: List[DataIOPoint],
    ) -> List[SchemaReviewFinding]:
        """Generate prioritized findings.

        Args:
            schemas: List of schemas
            usages: List of validation usages
            io_points: List of I/O points

        Returns:
            List of findings
        """
        findings = []

        # 1. Check for orphaned schemas
        for schema in schemas:
            # Check if any code references this schema
            schema_referenced = any(
                schema.name in str(usage.file_path) or schema.name in usage.description
                for usage in usages
            )

            if not schema_referenced:
                findings.append(
                    SchemaReviewFinding(
                        severity="warning",
                        category="orphan_schema",
                        schema_name=schema.name,
                        affected_files=[schema.path],
                        description=f"Schema '{schema.name}' is defined but not used in any code",
                        recommendation="Either use this schema for validation or remove it",
                        effort="low",
                        priority=3,
                    )
                )

        # 2. Check for manual reimplementations
        manual_usages = [u for u in usages if u.usage_type == "manual_reimplementation"]
        for usage in manual_usages:
            findings.append(
                SchemaReviewFinding(
                    severity="error",
                    category="manual_reimplementation",
                    schema_name=usage.schema_name or "unknown",
                    affected_files=[usage.file_path],
                    description=f"Manual schema validation at {usage.file_path}:{usage.line_number}",
                    recommendation="Replace with linkml-validate for consistency",
                    effort="medium",
                    priority=1,
                )
            )

        # 3. Check for missing validation on I/O
        unvalidated_reads = [p for p in io_points if p.io_type == "read" and not p.is_validated]
        for io_point in unvalidated_reads:
            findings.append(
                SchemaReviewFinding(
                    severity="warning",
                    category="missing_validation",
                    schema_name=io_point.likely_schema or "unknown",
                    affected_files=[io_point.file_path],
                    description=f"Data read at {io_point.file_path}:{io_point.line_number} without validation",
                    recommendation="Add linkml-validate call before loading data",
                    effort="low",
                    priority=2,
                )
            )

        # 4. Check for missing Python dataclasses
        for schema in schemas:
            if not schema.has_dataclasses and len(schema.classes) > 0:
                findings.append(
                    SchemaReviewFinding(
                        severity="info",
                        category="missing_dataclasses",
                        schema_name=schema.name,
                        affected_files=[schema.path],
                        description=f"Schema '{schema.name}' has no Python dataclasses",
                        recommendation="Run gen-python to generate dataclasses for type safety",
                        effort="low",
                        priority=4,
                    )
                )

        return findings

    def _apply_strict_mode(self, findings: List[SchemaReviewFinding]) -> List[SchemaReviewFinding]:
        """Promote warnings to errors in strict mode.

        Args:
            findings: List of findings

        Returns:
            Updated list of findings
        """
        for finding in findings:
            if finding.severity == "warning":
                finding.severity = "error"

        return findings

    def _build_summary(
        self,
        schemas: List[SchemaRecord],
        usages: List[ValidationUsage],
        io_points: List[DataIOPoint],
        findings: List[SchemaReviewFinding],
    ) -> Dict[str, Any]:
        """Build summary statistics.

        Args:
            schemas: List of schemas
            usages: List of validation usages
            io_points: List of I/O points
            findings: List of findings

        Returns:
            Summary dict
        """
        return {
            "total_schemas": len(schemas),
            "total_validation_usages": len(usages),
            "total_data_io_points": len(io_points),
            "total_findings": len(findings),
            "findings_by_severity": {
                "error": sum(1 for f in findings if f.severity == "error"),
                "warning": sum(1 for f in findings if f.severity == "warning"),
                "info": sum(1 for f in findings if f.severity == "info"),
            },
            "findings_by_category": {
                category: sum(1 for f in findings if f.category == category)
                for category in set(f.category for f in findings)
            },
            "schemas_with_dataclasses": sum(1 for s in schemas if s.has_dataclasses),
            "unvalidated_io_points": sum(1 for p in io_points if not p.is_validated),
        }

    def _to_dict(self, result: SchemaReviewResult) -> Dict[str, Any]:
        """Convert SchemaReviewResult to dict for JSON serialization.

        Args:
            result: SchemaReviewResult object

        Returns:
            Dict representation
        """
        return {
            "schemas": [
                {
                    "path": str(s.path),
                    "name": s.name,
                    "title": s.title,
                    "tree_root_class": s.tree_root_class,
                    "classes": s.classes,
                    "has_dataclasses": s.has_dataclasses,
                    "dataclasses_path": str(s.dataclasses_path) if s.dataclasses_path else None,
                }
                for s in result.schemas
            ],
            "validation_usages": [
                {
                    "schema_name": u.schema_name,
                    "file_path": str(u.file_path),
                    "line_number": u.line_number,
                    "usage_type": u.usage_type,
                    "description": u.description,
                    "direction": u.direction,
                    "is_gap": u.is_gap,
                }
                for u in result.validation_usages
            ],
            "data_io_points": [
                {
                    "file_path": str(p.file_path),
                    "line_number": p.line_number,
                    "io_type": p.io_type,
                    "data_format": p.data_format,
                    "likely_schema": p.likely_schema,
                    "is_validated": p.is_validated,
                    "evidence": p.evidence,
                }
                for p in result.data_io_points
            ],
            "findings": [
                {
                    "severity": f.severity,
                    "category": f.category,
                    "schema_name": f.schema_name,
                    "affected_files": [str(p) for p in f.affected_files],
                    "description": f.description,
                    "recommendation": f.recommendation,
                    "effort": f.effort,
                    "priority": f.priority,
                }
                for f in result.findings
            ],
            "summary": result.summary,
        }
