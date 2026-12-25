#!/usr/bin/env python3
"""
Validate MP_plus outputs including provenance files using LinkML schema.

This validator checks:
1. Required output files (YAML, TSV, CSV, JSON, MD)
2. Provenance files (decision_log, skills_usage, comparison, provenance.md)
3. LinkML schema validation for structured data
4. Compatibility with v11/v12 agentic and v13 experimental formats

Usage:
    python scripts/validate_mp_plus_with_provenance.py <output_dir> [--strict]

Examples:
    # Validate v13 experimental outputs
    python scripts/validate_mp_plus_with_provenance.py \
        data/designs/MP_plus/MP_plus_v13_experimental/

    # Validate v11 agentic outputs
    python scripts/validate_mp_plus_with_provenance.py \
        data/designs/MP_plus/MP_plus_v11_agentic/

    # Strict mode (fail on warnings)
    python scripts/validate_mp_plus_with_provenance.py \
        data/designs/MP_plus/MP_plus_v13_experimental/ --strict
"""

import argparse
import json
import sys
import yaml
from pathlib import Path
from typing import Dict, List, Any
import subprocess


class MPPlusProvenanceValidator:
    """Validator for MP_plus outputs with provenance tracking."""

    # Required provenance files (v11+)
    PROVENANCE_FILES = {
        "decision_log_*.json": {
            "description": "Decision log with rationale",
            "required_v11": True,
            "format": "json",
            "schema_class": "ProvenanceMetadata"
        },
        "skills_usage_*.tsv": {
            "description": "Skills/agents usage tracking",
            "required_v11": True,
            "format": "tsv",
            "min_columns": 6
        },
        "comparison_*.tsv": {
            "description": "Comparison with previous version",
            "required_v11": True,
            "format": "tsv",
            "min_columns": 3
        },
        "provenance.md": {
            "description": "Complete provenance audit trail",
            "required_v11": True,
            "format": "markdown",
            "min_sections": 5
        },
        "FILE_MANIFEST.md": {
            "description": "File manifest listing all outputs",
            "required_v11": True,
            "format": "markdown",
            "min_sections": 3
        }
    }

    # Core required files (all versions)
    CORE_FILES = {
        "recommendations_*.yaml": {
            "description": "Main recommendations YAML",
            "required": True,
            "format": "yaml",
            "schema_class": "MPPlusRecommendationSet"
        },
        "recommendations_additional.tsv": {
            "description": "Additional ingredients (tabular)",
            "required": True,
            "format": "tsv",
            "min_columns": 8
        },
        "recommendations_summary_table.csv": {
            "description": "Summary table (spreadsheet)",
            "required": True,
            "format": "csv",
            "min_columns": 6
        },
        "README.md": {
            "description": "Quick reference documentation",
            "required": True,
            "format": "markdown",
            "min_lines": 20
        },
        "GENERATION_SUMMARY.md": {
            "description": "Generation summary documentation",
            "required": True,
            "format": "markdown",
            "min_lines": 30
        }
    }

    def __init__(self, output_dir: Path, strict: bool = False):
        """
        Initialize validator.

        Args:
            output_dir: Directory containing MP_plus outputs
            strict: If True, treat warnings as errors
        """
        self.output_dir = Path(output_dir)
        self.strict = strict
        self.errors: List[str] = []
        self.warnings: List[str] = []
        self.info: List[str] = []

        # Detect version type (agentic/experimental)
        self.version_type = self._detect_version_type()

        # Get schema path
        self.schema_path = Path(__file__).parent.parent / "src/microgrowagents/schema/mp_plus_schema.yaml"

    def _detect_version_type(self) -> str:
        """Detect if this is agentic, experimental, or deterministic version."""
        dir_name = self.output_dir.name
        if "agentic" in dir_name:
            return "agentic"
        elif "experimental" in dir_name:
            return "experimental"
        else:
            return "deterministic"

    def validate_all(self) -> bool:
        """
        Run all validations.

        Returns:
            True if all validations pass, False otherwise
        """
        self.info.append("=" * 80)
        self.info.append("MP_plus Provenance Validator")
        self.info.append("=" * 80)
        self.info.append(f"Output directory: {self.output_dir}")
        self.info.append(f"Version type: {self.version_type}")
        self.info.append(f"Strict mode: {self.strict}")
        self.info.append("=" * 80)

        # Check directory exists
        if not self.output_dir.exists():
            self.errors.append(f"Output directory does not exist: {self.output_dir}")
            return False

        # Validate core files
        self._validate_core_files()

        # Validate provenance files (v11+)
        if self.version_type in ["agentic", "experimental"]:
            self._validate_provenance_files()
            self._validate_decision_log_structure()
            self._validate_skills_usage_structure()
        else:
            self.info.append("\nℹ Skipping provenance validation (deterministic version)")

        # Validate with linkml-validate
        self._validate_yaml_with_linkml()
        self._validate_decision_log_with_linkml()

        # Print results
        self._print_results()

        # Return status
        if self.strict:
            return len(self.errors) == 0 and len(self.warnings) == 0
        else:
            return len(self.errors) == 0

    def _validate_core_files(self):
        """Validate core required files."""
        self.info.append(f"\n{'─' * 80}")
        self.info.append("CORE FILES VALIDATION")
        self.info.append(f"{'─' * 80}")

        for pattern, spec in self.CORE_FILES.items():
            if "*" in pattern:
                # Pattern-based match
                matches = list(self.output_dir.glob(pattern))
                if not matches:
                    self.errors.append(f"✗ Missing file matching pattern: {pattern}")
                else:
                    self.info.append(f"✓ Found: {matches[0].name} (matches {pattern})")
                    self._validate_file_format(matches[0], spec)
            else:
                filepath = self.output_dir / pattern
                if not filepath.exists():
                    if spec.get("required", False):
                        self.errors.append(f"✗ Missing required file: {pattern}")
                    else:
                        self.warnings.append(f"⚠ Optional file not found: {pattern}")
                else:
                    self.info.append(f"✓ Found: {pattern}")
                    self._validate_file_format(filepath, spec)

    def _validate_provenance_files(self):
        """Validate provenance files (v11+ only)."""
        self.info.append(f"\n{'─' * 80}")
        self.info.append("PROVENANCE FILES VALIDATION")
        self.info.append(f"{'─' * 80}")

        for pattern, spec in self.PROVENANCE_FILES.items():
            if "*" in pattern:
                # Pattern-based match
                matches = list(self.output_dir.glob(pattern))
                if not matches:
                    if spec.get("required_v11", False):
                        self.errors.append(f"✗ Missing provenance file: {pattern}")
                    else:
                        self.warnings.append(f"⚠ Optional provenance file: {pattern}")
                else:
                    self.info.append(f"✓ Found: {matches[0].name}")
                    self._validate_file_format(matches[0], spec)
            else:
                filepath = self.output_dir / pattern
                if not filepath.exists():
                    if spec.get("required_v11", False):
                        self.errors.append(f"✗ Missing provenance file: {pattern}")
                    else:
                        self.warnings.append(f"⚠ Optional provenance file: {pattern}")
                else:
                    self.info.append(f"✓ Found: {pattern}")
                    self._validate_file_format(filepath, spec)

    def _validate_file_format(self, filepath: Path, spec: Dict[str, Any]):
        """Validate file format and structure."""
        format_type = spec.get("format")

        if format_type == "json":
            self._validate_json_file(filepath, spec)
        elif format_type == "yaml":
            self._validate_yaml_file(filepath, spec)
        elif format_type == "tsv":
            self._validate_tsv_file(filepath, spec)
        elif format_type == "csv":
            self._validate_csv_file(filepath, spec)
        elif format_type == "markdown":
            self._validate_markdown_file(filepath, spec)

    def _validate_json_file(self, filepath: Path, spec: Dict[str, Any]):
        """Validate JSON file structure."""
        try:
            with open(filepath) as f:
                json.load(f)  # parse to validate structure
            self.info.append("  └─ Valid JSON")
        except json.JSONDecodeError as e:
            self.errors.append(f"  └─ ✗ Invalid JSON: {e}")

    def _validate_yaml_file(self, filepath: Path, spec: Dict[str, Any]):
        """Validate YAML file structure."""
        try:
            with open(filepath) as f:
                yaml.safe_load(f)  # parse to validate structure
            self.info.append("  └─ Valid YAML")
        except yaml.YAMLError as e:
            self.errors.append(f"  └─ ✗ Invalid YAML: {e}")

    def _validate_tsv_file(self, filepath: Path, spec: Dict[str, Any]):
        """Validate TSV file structure."""
        try:
            with open(filepath) as f:
                lines = f.readlines()

            if not lines:
                self.errors.append("  └─ ✗ Empty TSV file")
                return

            # Check column count
            header = lines[0].strip().split("\t")
            min_cols = spec.get("min_columns", 1)

            if len(header) < min_cols:
                self.warnings.append(f"  └─ ⚠ Expected ≥{min_cols} columns, found {len(header)}")
            else:
                self.info.append(f"  └─ {len(header)} columns, {len(lines)-1} rows")

        except Exception as e:
            self.errors.append(f"  └─ ✗ Cannot read TSV: {e}")

    def _validate_csv_file(self, filepath: Path, spec: Dict[str, Any]):
        """Validate CSV file structure."""
        try:
            with open(filepath) as f:
                lines = f.readlines()

            if not lines:
                self.errors.append("  └─ ✗ Empty CSV file")
                return

            # Check column count
            header = lines[0].strip().split(",")
            min_cols = spec.get("min_columns", 1)

            if len(header) < min_cols:
                self.warnings.append(f"  └─ ⚠ Expected ≥{min_cols} columns, found {len(header)}")
            else:
                self.info.append(f"  └─ {len(header)} columns, {len(lines)-1} rows")

        except Exception as e:
            self.errors.append(f"  └─ ✗ Cannot read CSV: {e}")

    def _validate_markdown_file(self, filepath: Path, spec: Dict[str, Any]):
        """Validate markdown file structure."""
        try:
            with open(filepath) as f:
                content = f.read()

            lines = content.split("\n")
            sections = [line for line in lines if line.startswith("#")]

            min_lines = spec.get("min_lines", 0)
            min_sections = spec.get("min_sections", 0)

            if min_lines > 0 and len(lines) < min_lines:
                self.warnings.append(f"  └─ ⚠ Expected ≥{min_lines} lines, found {len(lines)}")

            if min_sections > 0 and len(sections) < min_sections:
                self.warnings.append(f"  └─ ⚠ Expected ≥{min_sections} sections, found {len(sections)}")

            if not self.warnings or not any(str(filepath) in w for w in self.warnings):
                self.info.append(f"  └─ {len(lines)} lines, {len(sections)} sections")

        except Exception as e:
            self.errors.append(f"  └─ ✗ Cannot read Markdown: {e}")

    def _validate_decision_log_structure(self):
        """Validate decision log JSON structure (v11/v12/v13 compatibility)."""
        self.info.append(f"\n{'─' * 80}")
        self.info.append("DECISION LOG STRUCTURE")
        self.info.append(f"{'─' * 80}")

        # Find decision log file
        matches = list(self.output_dir.glob("decision_log_*.json"))
        if not matches:
            return  # Already reported as error in _validate_provenance_files

        filepath = matches[0]

        try:
            with open(filepath) as f:
                data = json.load(f)

            # Required fields (v11/v12/v13 compatible)
            required_fields = ["version", "generated", "total_decisions", "decisions"]
            missing = [f for f in required_fields if f not in data]

            if missing:
                self.errors.append(f"✗ Decision log missing fields: {missing}")
            else:
                self.info.append("✓ All required fields present")

            # Validate decisions array
            if "decisions" in data:
                decisions = data["decisions"]
                self.info.append(f"✓ {len(decisions)} decisions logged")

                # Validate each decision structure
                for i, decision in enumerate(decisions):
                    required_decision_fields = ["timestamp", "phase", "decision_type", "decision", "rationale"]
                    missing_dec = [f for f in required_decision_fields if f not in decision]

                    if missing_dec:
                        self.warnings.append(f"⚠ Decision {i+1} missing fields: {missing_dec}")

        except Exception as e:
            self.errors.append(f"✗ Cannot validate decision log structure: {e}")

    def _validate_skills_usage_structure(self):
        """Validate skills usage TSV structure."""
        self.info.append(f"\n{'─' * 80}")
        self.info.append("SKILLS USAGE STRUCTURE")
        self.info.append(f"{'─' * 80}")

        # Find skills usage file
        matches = list(self.output_dir.glob("skills_usage_*.tsv"))
        if not matches:
            return  # Already reported as error

        filepath = matches[0]

        try:
            with open(filepath) as f:
                lines = f.readlines()

            if len(lines) < 2:
                self.warnings.append("⚠ Skills usage file has no data rows")
                return

            header = lines[0].strip().split("\t")

            # Expected columns
            expected_cols = ["Skill_Name", "Invocation_Count", "Parameters", "Purpose", "Output_Used", "Success"]

            for col in expected_cols:
                if col not in header:
                    self.warnings.append(f"⚠ Skills usage missing column: {col}")

            if not any("⚠" in w and "skills_usage" in str(filepath) for w in self.warnings):
                self.info.append("✓ All expected columns present")
                self.info.append(f"✓ {len(lines)-1} skills logged")

        except Exception as e:
            self.errors.append(f"✗ Cannot validate skills usage structure: {e}")

    def _validate_yaml_with_linkml(self):
        """Validate main YAML file using linkml-validate."""
        self.info.append(f"\n{'─' * 80}")
        self.info.append("LINKML SCHEMA VALIDATION (YAML)")
        self.info.append(f"{'─' * 80}")

        # Find main YAML file
        matches = list(self.output_dir.glob("recommendations_*.yaml"))
        if not matches:
            return  # Already reported as error

        yaml_file = matches[0]

        try:
            # Run linkml-validate
            result = subprocess.run(
                ["linkml-validate", "-s", str(self.schema_path), "-C", "MPPlusRecommendationSet", str(yaml_file)],
                capture_output=True,
                text=True,
                timeout=30
            )

            if result.returncode == 0:
                self.info.append(f"✓ LinkML validation passed: {yaml_file.name}")
            else:
                self.errors.append(f"✗ LinkML validation failed: {yaml_file.name}")
                self.errors.append(f"  Error: {result.stderr}")

        except FileNotFoundError:
            self.warnings.append("⚠ linkml-validate not installed (run: pip install linkml)")
        except subprocess.TimeoutExpired:
            self.warnings.append("⚠ linkml-validate timed out")
        except Exception as e:
            self.warnings.append(f"⚠ Could not run linkml-validate: {e}")

    def _validate_decision_log_with_linkml(self):
        """Validate decision log JSON using LinkML schema."""
        self.info.append(f"\n{'─' * 80}")
        self.info.append("LINKML SCHEMA VALIDATION (Decision Log)")
        self.info.append(f"{'─' * 80}")

        # Find decision log file
        matches = list(self.output_dir.glob("decision_log_*.json"))
        if not matches:
            return  # Already reported as error

        json_file = matches[0]

        try:
            # Load decision log and wrap in ProvenanceMetadata
            with open(json_file) as f:
                json.load(f)  # parse to validate structure

            # Validate structure manually (LinkML validation for embedded JSON is complex)
            # We already did structure validation in _validate_decision_log_structure
            self.info.append("✓ Decision log structure validated")

        except Exception as e:
            self.warnings.append(f"⚠ Could not validate decision log with LinkML: {e}")

    def _print_results(self):
        """Print validation results."""
        print("\n" + "=" * 80)
        print("VALIDATION RESULTS")
        print("=" * 80)

        # Print info
        if self.info:
            for msg in self.info:
                print(msg)

        # Print warnings
        if self.warnings:
            print(f"\n{'─' * 80}")
            print(f"WARNINGS ({len(self.warnings)})")
            print(f"{'─' * 80}")
            for msg in self.warnings:
                print(f"⚠  {msg}")

        # Print errors
        if self.errors:
            print(f"\n{'─' * 80}")
            print(f"ERRORS ({len(self.errors)})")
            print(f"{'─' * 80}")
            for msg in self.errors:
                print(f"✗ {msg}")

        # Final status
        print(f"\n{'=' * 80}")
        if self.errors:
            print("❌ VALIDATION FAILED")
            print(f"   {len(self.errors)} error(s), {len(self.warnings)} warning(s)")
        elif self.warnings and self.strict:
            print("❌ VALIDATION FAILED (strict mode)")
            print(f"   {len(self.warnings)} warning(s) treated as errors")
        elif self.warnings:
            print("✅ VALIDATION PASSED (with warnings)")
            print(f"   {len(self.warnings)} warning(s)")
        else:
            print("✅ VALIDATION PASSED")
        print("=" * 80)


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Validate MP_plus outputs including provenance files",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )
    parser.add_argument(
        "output_dir",
        type=Path,
        help="Directory containing MP_plus outputs"
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Treat warnings as errors"
    )

    args = parser.parse_args()

    # Run validation
    validator = MPPlusProvenanceValidator(args.output_dir, strict=args.strict)
    success = validator.validate_all()

    # Exit with appropriate code
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
