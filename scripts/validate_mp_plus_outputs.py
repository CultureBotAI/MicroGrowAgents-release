#!/usr/bin/env python3
"""
Validate MP_plus output files against the output manifest specification.

Usage:
    python scripts/validate_mp_plus_outputs.py <output_dir> [--verbose]

Example:
    python scripts/validate_mp_plus_outputs.py data/designs/MP_plus/MP_plus_v7/
"""

import argparse
import json
import sys
import yaml
from pathlib import Path
from typing import Dict


class MPPlusOutputValidator:
    """Validator for MP_plus output files."""

    def __init__(self, output_dir: Path, manifest_path: Path = None):
        """
        Initialize validator.

        Args:
            output_dir: Directory containing MP_plus outputs
            manifest_path: Path to output manifest YAML (optional)
        """
        self.output_dir = Path(output_dir)
        self.errors = []
        self.warnings = []
        self.info = []

        # Load manifest
        if manifest_path is None:
            manifest_path = Path(__file__).parent.parent / "src/microgrowagents/schema/mp_plus_output_manifest.yaml"

        with open(manifest_path) as f:
            self.manifest = yaml.safe_load(f)

    def validate_all(self) -> bool:
        """
        Run all validations.

        Returns:
            True if all validations pass, False otherwise
        """
        self.info.append(f"Validating outputs in: {self.output_dir}")

        # Check directory exists
        if not self.output_dir.exists():
            self.errors.append(f"Output directory does not exist: {self.output_dir}")
            return False

        # Validate required files
        self._validate_required_files()

        # Validate file formats
        self._validate_file_formats()

        # Validate v7 requirements
        self._validate_v7_requirements()

        # Validate Category 7 minimum
        self._validate_category_7_minimum()

        # Validate Category 6 similarity
        self._validate_category_6_similarity()

        # Validate reference compounds
        self._validate_reference_compounds()

        # Print results
        return len(self.errors) == 0

    def _validate_required_files(self):
        """Check that all required files exist."""
        files = self.manifest['files']
        required_files = [name for name, spec in files.items() if spec.get('required', False)]

        self.info.append(f"\nChecking {len(required_files)} required files...")

        for filename in required_files:
            filepath = self.output_dir / filename
            if not filepath.exists():
                # Check if this is a versioned requirement
                spec = files[filename]
                version_req = spec.get('version_required', None)
                if version_req:
                    self.warnings.append(f"File {filename} not found (required for {version_req})")
                else:
                    self.errors.append(f"Required file missing: {filename}")
            else:
                self.info.append(f"✓ Found: {filename}")

    def _validate_file_formats(self):
        """Validate file formats (YAML, JSON, TSV)."""
        self.info.append("\nValidating file formats...")

        for filename, spec in self.manifest['files'].items():
            filepath = self.output_dir / filename
            if not filepath.exists():
                continue  # Already reported in required files check

            file_format = spec.get('format', '').lower()

            try:
                if file_format == 'yaml':
                    with open(filepath) as f:
                        data = yaml.safe_load(f)
                    self._validate_yaml_structure(filename, data, spec)

                elif file_format == 'json':
                    with open(filepath) as f:
                        data = json.load(f)
                    self.info.append(f"✓ Valid JSON: {filename}")

                elif file_format == 'tsv':
                    self._validate_tsv_structure(filepath, spec)

                elif file_format == 'markdown':
                    # Just check it's readable
                    with open(filepath) as f:
                        f.read()
                    self.info.append(f"✓ Valid Markdown: {filename}")

                elif file_format == 'csv':
                    self._validate_csv_structure(filepath, spec)

            except Exception as e:
                self.errors.append(f"Invalid {file_format.upper()} format in {filename}: {str(e)}")

    def _validate_yaml_structure(self, filename: str, data: Dict, spec: Dict):
        """Validate YAML structure."""
        if filename == 'recommendations_v7.yaml':
            # Check required top-level keys
            required_keys = ['metadata', 'additional_ingredients', 'alternate_forms']
            for key in required_keys:
                if key not in data:
                    self.errors.append(f"{filename}: Missing required key '{key}'")

            # Check metadata
            if 'metadata' in data:
                meta_required = ['version', 'prompt', 'organism', 'generation_date']
                for key in meta_required:
                    if key not in data['metadata']:
                        self.errors.append(f"{filename}: metadata missing '{key}'")

            self.info.append(f"✓ Valid YAML structure: {filename}")

    def _validate_tsv_structure(self, filepath: Path, spec: Dict):
        """Validate TSV structure and columns."""
        with open(filepath) as f:
            lines = f.readlines()

        if not lines:
            self.errors.append(f"{filepath.name}: Empty file")
            return

        # Check header
        header = lines[0].strip().split('\t')
        expected_columns = spec.get('columns', [])

        if expected_columns:
            missing_columns = set(expected_columns) - set(header)
            if missing_columns:
                self.errors.append(f"{filepath.name}: Missing columns: {missing_columns}")

            extra_columns = set(header) - set(expected_columns)
            if extra_columns:
                self.warnings.append(f"{filepath.name}: Extra columns: {extra_columns}")

        # Check data rows
        for i, line in enumerate(lines[1:], start=2):
            if not line.strip():
                continue
            fields = line.strip().split('\t')
            if len(fields) != len(header):
                self.warnings.append(f"{filepath.name} line {i}: Expected {len(header)} columns, got {len(fields)}")

        self.info.append(f"✓ Valid TSV structure: {filepath.name} ({len(lines)-1} rows)")

    def _validate_csv_structure(self, filepath: Path, spec: Dict):
        """Validate CSV structure."""
        with open(filepath) as f:
            lines = f.readlines()

        if not lines:
            self.errors.append(f"{filepath.name}: Empty file")
            return

        header = lines[0].strip().split(',')
        expected_columns = spec.get('columns', [])

        if expected_columns:
            # CSV column names might have quotes, strip them
            header_clean = [col.strip('"').strip() for col in header]
            expected_clean = [col.strip() for col in expected_columns]

            missing = set(expected_clean) - set(header_clean)
            if missing:
                self.errors.append(f"{filepath.name}: Missing columns: {missing}")

        self.info.append(f"✓ Valid CSV structure: {filepath.name} ({len(lines)-1} rows)")

    def _validate_v7_requirements(self):
        """Validate v7 MANDATORY requirements."""
        self.info.append("\nValidating v7 MANDATORY requirements...")

        yaml_file = self.output_dir / 'recommendations_v7.yaml'
        if not yaml_file.exists():
            self.errors.append("Cannot validate v7 requirements: recommendations_v7.yaml missing")
            return

        with open(yaml_file) as f:
            data = yaml.safe_load(f)

        # Check additional ingredients
        additional = data.get('additional_ingredients', [])
        for ing in additional:
            ing_id = ing.get('id', 'unknown')
            category = ing.get('category', 0)

            # Category 6/7 MUST have cosine_similarity
            if category in [6, 7]:
                if 'cosine_similarity' not in ing:
                    self.errors.append(f"{ing_id} (Category {category}): Missing cosine_similarity")
                else:
                    sim = ing['cosine_similarity']
                    if not (0.0 <= sim <= 1.0):
                        self.errors.append(f"{ing_id}: cosine_similarity {sim} out of range [0,1]")

                # Category 6/7 MUST have reference_compounds
                if 'reference_compounds' not in ing or not ing['reference_compounds']:
                    self.errors.append(f"{ing_id} (Category {category}): Missing reference_compounds")
                elif len(ing['reference_compounds']) < 2:
                    self.errors.append(f"{ing_id} (Category {category}): Need ≥2 reference_compounds, got {len(ing['reference_compounds'])}")

                # Category 6/7 MUST have novelty_assessment
                if 'novelty_assessment' not in ing:
                    self.errors.append(f"{ing_id} (Category {category}): Missing novelty_assessment")

        # Check alternate forms
        alternates = data.get('alternate_forms', [])
        for alt in alternates:
            alt_id = alt.get('id', 'unknown')

            # MUST have cosine_similarity_to_original
            if 'cosine_similarity_to_original' not in alt:
                self.errors.append(f"{alt_id}: Missing cosine_similarity_to_original")
            else:
                sim = alt['cosine_similarity_to_original']
                if sim < 0.70:
                    self.errors.append(f"{alt_id}: cosine_similarity_to_original {sim:.3f} < 0.70")

        if not self.errors:
            self.info.append("✓ All v7 MANDATORY requirements met")

    def _validate_category_7_minimum(self):
        """Validate Category 7 has minimum 3 ingredients."""
        self.info.append("\nValidating Category 7 minimum (≥3 ingredients)...")

        yaml_file = self.output_dir / 'recommendations_v7.yaml'
        if not yaml_file.exists():
            return

        with open(yaml_file) as f:
            data = yaml.safe_load(f)

        additional = data.get('additional_ingredients', [])
        cat7 = [ing for ing in additional if ing.get('category') == 7]

        if len(cat7) < 3:
            self.errors.append(f"Category 7 has {len(cat7)} ingredients, need ≥3")
        else:
            self.info.append(f"✓ Category 7 has {len(cat7)} ingredients (≥3 requirement met)")

        # Check analogy_discovery_details.tsv
        details_file = self.output_dir / 'analogy_discovery_details.tsv'
        if details_file.exists():
            with open(details_file) as f:
                lines = f.readlines()
            data_rows = len(lines) - 1  # Subtract header

            if data_rows < 3:
                self.errors.append(f"analogy_discovery_details.tsv has {data_rows} rows, need ≥3")
            else:
                self.info.append(f"✓ analogy_discovery_details.tsv has {data_rows} rows")

    def _validate_category_6_similarity(self):
        """Validate Category 6 similarity >0.70."""
        self.info.append("\nValidating Category 6 similarity (>0.70)...")

        tsv_file = self.output_dir / 'recommendations_alternates.tsv'
        if not tsv_file.exists():
            self.warnings.append("recommendations_alternates.tsv not found")
            return

        with open(tsv_file) as f:
            lines = f.readlines()

        if len(lines) < 2:
            self.warnings.append("recommendations_alternates.tsv has no data rows")
            return

        header = lines[0].strip().split('\t')
        sim_col = None
        for i, col in enumerate(header):
            if 'cosine_similarity_to_original' in col:
                sim_col = i
                break

        if sim_col is None:
            self.errors.append("recommendations_alternates.tsv: Missing cosine_similarity_to_original column")
            return

        fail_count = 0
        for i, line in enumerate(lines[1:], start=2):
            if not line.strip():
                continue
            fields = line.strip().split('\t')
            if len(fields) <= sim_col:
                continue

            try:
                sim = float(fields[sim_col])
                if sim < 0.70:
                    ing_name = fields[1] if len(fields) > 1 else f"row {i}"
                    self.errors.append(f"Alternate {ing_name}: similarity {sim:.3f} < 0.70")
                    fail_count += 1
            except ValueError:
                self.warnings.append(f"Line {i}: Cannot parse similarity value")

        if fail_count == 0:
            self.info.append("✓ All Category 6 alternates have similarity >0.70")

    def _validate_reference_compounds(self):
        """Validate ≥2 reference compounds."""
        self.info.append("\nValidating reference compounds (≥2)...")

        tsv_file = self.output_dir / 'similarity_validation_report.tsv'
        if not tsv_file.exists():
            self.warnings.append("similarity_validation_report.tsv not found")
            return

        with open(tsv_file) as f:
            lines = f.readlines()

        if len(lines) < 2:
            self.warnings.append("similarity_validation_report.tsv has no data rows")
            return

        header = lines[0].strip().split('\t')
        ref_col = None
        for i, col in enumerate(header):
            if 'num_references_above_0.7' in col:
                ref_col = i
                break

        if ref_col is None:
            self.errors.append("similarity_validation_report.tsv: Missing num_references_above_0.7 column")
            return

        fail_count = 0
        for i, line in enumerate(lines[1:], start=2):
            if not line.strip():
                continue
            fields = line.strip().split('\t')
            if len(fields) <= ref_col:
                continue

            try:
                num_refs = int(fields[ref_col])
                if num_refs < 2:
                    ing_name = fields[2] if len(fields) > 2 else f"row {i}"
                    self.errors.append(f"{ing_name}: {num_refs} references, need ≥2")
                    fail_count += 1
            except ValueError:
                self.warnings.append(f"Line {i}: Cannot parse num_references value")

        if fail_count == 0:
            self.info.append("✓ All recommendations have ≥2 reference compounds")

    def print_results(self, verbose: bool = False):
        """Print validation results."""
        print("\n" + "="*70)
        print("MP_plus Output Validation Results")
        print("="*70)

        if verbose and self.info:
            print(f"\nINFO ({len(self.info)} messages):")
            for msg in self.info:
                print(f"  {msg}")

        if self.warnings:
            print(f"\nWARNINGS ({len(self.warnings)}):")
            for msg in self.warnings:
                print(f"  ⚠️  {msg}")

        if self.errors:
            print(f"\nERRORS ({len(self.errors)}):")
            for msg in self.errors:
                print(f"  ❌ {msg}")
        else:
            print("\n✅ ALL VALIDATIONS PASSED")

        print("\n" + "="*70)
        print(f"Summary: {len(self.errors)} errors, {len(self.warnings)} warnings")
        print("="*70)


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Validate MP_plus output files",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python scripts/validate_mp_plus_outputs.py data/designs/MP_plus/MP_plus_v7/
  python scripts/validate_mp_plus_outputs.py data/designs/MP_plus/MP_plus_v7/ --verbose
        """
    )
    parser.add_argument('output_dir', help='Directory containing MP_plus outputs')
    parser.add_argument('--verbose', '-v', action='store_true', help='Show detailed info messages')
    parser.add_argument('--manifest', help='Path to output manifest YAML (optional)')

    args = parser.parse_args()

    # Validate
    validator = MPPlusOutputValidator(
        output_dir=args.output_dir,
        manifest_path=Path(args.manifest) if args.manifest else None
    )

    success = validator.validate_all()
    validator.print_results(verbose=args.verbose)

    # Exit with appropriate code
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()
