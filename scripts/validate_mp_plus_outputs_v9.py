#!/usr/bin/env python3
"""
Validate MP_plus v9 outputs against schema v1.2.

Checks:
1. All recommendations have toxicity_warning field
2. toxicity_warning values are valid (SAFE/CAUTION/WARNING)
3. WARNING compounds have toxicity_classification list
4. All compounds have safety_notes
5. Toxicity flagging report exists and is complete
6. File structure matches v9 specification
"""

import sys
import yaml
import csv
from pathlib import Path
from typing import Dict, List, Tuple
from datetime import datetime


def load_recommendations(yaml_path: Path) -> Dict:
    """Load v9 recommendations YAML."""
    with open(yaml_path, 'r') as f:
        # Handle multiple YAML documents
        docs = list(yaml.safe_load_all(f))
        return docs[0] if docs else {}


def validate_toxicity_fields(recommendations: List[Dict]) -> Tuple[List[str], List[str]]:
    """Validate toxicity-related fields in recommendations."""
    errors = []
    warnings = []

    valid_toxicity_levels = {'SAFE', 'CAUTION', 'WARNING'}

    for i, rec in enumerate(recommendations):
        rec_id = rec.get('ingredient_name') or rec.get('ingredient') or f"Recommendation {i+1}"

        # Check toxicity_warning field exists
        if 'toxicity_warning' not in rec:
            errors.append(f"{rec_id}: Missing 'toxicity_warning' field (required in v9)")
            continue

        # Check toxicity_warning value is valid
        toxicity_warning = rec['toxicity_warning']
        if toxicity_warning not in valid_toxicity_levels:
            errors.append(f"{rec_id}: Invalid toxicity_warning '{toxicity_warning}' (must be SAFE/CAUTION/WARNING)")

        # Check toxicity_classification exists
        if 'toxicity_classification' not in rec:
            warnings.append(f"{rec_id}: Missing 'toxicity_classification' field (recommended)")
        elif not isinstance(rec['toxicity_classification'], list):
            errors.append(f"{rec_id}: toxicity_classification must be a list")

        # WARNING compounds should have non-empty classification
        if toxicity_warning == 'WARNING':
            if not rec.get('toxicity_classification'):
                warnings.append(f"{rec_id}: WARNING compound should have toxicity_classification list")

        # Check safety_notes exists
        if 'safety_notes' not in rec:
            warnings.append(f"{rec_id}: Missing 'safety_notes' field (recommended)")

    return errors, warnings


def validate_toxicity_report(report_path: Path, num_recommendations: int) -> Tuple[List[str], List[str]]:
    """Validate toxicity flagging report."""
    errors = []
    warnings = []

    if not report_path.exists():
        errors.append(f"Missing toxicity flagging report: {report_path}")
        return errors, warnings

    # Read TSV
    with open(report_path, 'r') as f:
        reader = csv.DictReader(f, delimiter='\t')
        rows = list(reader)

    # Check row count matches recommendations
    if len(rows) != num_recommendations:
        errors.append(f"Toxicity report has {len(rows)} rows, expected {num_recommendations}")

    # Check required columns
    required_columns = [
        'ingredient', 'chebi_id', 'toxicity_warning',
        'toxicity_classification', 'action', 'safety_notes'
    ]
    if rows:
        missing_columns = [col for col in required_columns if col not in rows[0]]
        if missing_columns:
            errors.append(f"Toxicity report missing columns: {', '.join(missing_columns)}")

    # Check toxicity_warning values
    valid_levels = {'SAFE', 'CAUTION', 'WARNING'}
    for row in rows:
        if row.get('toxicity_warning') not in valid_levels:
            errors.append(f"Invalid toxicity_warning in report: {row.get('toxicity_warning')}")

    return errors, warnings


def validate_file_structure(output_dir: Path) -> Tuple[List[str], List[str]]:
    """Validate v9 output file structure."""
    errors = []
    warnings = []

    required_files = [
        'recommendations_v9.yaml',
        'tier_2d_toxicity_flagging_report.tsv',
        'recommendations_additional.tsv',
        'recommendations_alternates.tsv',
        'recommendations_summary_table.csv',
        'analogy_discovery_details.tsv',
        'prioritization_ranking.tsv',
        'README.md',
        'GENERATION_SUMMARY.md',
        'FILE_MANIFEST.md'
    ]

    recommended_files = [
        'TOXICITY_SUMMARY.md',
        'DESIGN_CRITERIA_v9.md',
        'V9_GENERATION_COMPLETE.md'
    ]

    # Check required files
    for filename in required_files:
        filepath = output_dir / filename
        if not filepath.exists():
            errors.append(f"Missing required file: {filename}")

    # Check recommended files
    for filename in recommended_files:
        filepath = output_dir / filename
        if not filepath.exists():
            warnings.append(f"Missing recommended file: {filename}")

    # Check that v8 rejection file does NOT exist (v9 change)
    rejection_file = output_dir / 'recommendations_rejected_safety.tsv'
    if rejection_file.exists():
        errors.append(f"v8 rejection file found: {rejection_file.name} (should not exist in v9)")

    return errors, warnings


def validate_metadata(data: Dict) -> Tuple[List[str], List[str]]:
    """Validate metadata section."""
    errors = []
    warnings = []

    metadata = data.get('metadata', {})

    # Check version
    if metadata.get('version') != 'v9':
        errors.append(f"Incorrect version: {metadata.get('version')} (expected v9)")

    # Check toxicity counts exist
    required_fields = ['safe_count', 'caution_count', 'warning_count']
    for field in required_fields:
        if field not in metadata:
            warnings.append(f"Metadata missing field: {field}")

    # Check v9_change field
    if 'v9_change' not in metadata:
        warnings.append("Metadata missing 'v9_change' explanation")

    return errors, warnings


def generate_report(
    output_dir: Path,
    errors: List[str],
    warnings: List[str],
    stats: Dict
) -> str:
    """Generate validation report."""
    report = f"""# MP_plus v9 Validation Report

**Date:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
**Output Directory:** {output_dir}
**Status:** {'✅ PASSED' if not errors else '❌ FAILED'}

---

## Validation Summary

- **Total Recommendations:** {stats['total_recommendations']}
- **SAFE:** {stats['safe_count']}
- **CAUTION:** {stats['caution_count']}
- **WARNING:** {stats['warning_count']}
- **Errors:** {len(errors)}
- **Warnings:** {len(warnings)}

---

## Results

"""

    if not errors and not warnings:
        report += """✅ **All validations passed!**

All v9 requirements met:
- ✅ All recommendations have toxicity_warning field
- ✅ toxicity_warning values are valid (SAFE/CAUTION/WARNING)
- ✅ Toxicity flagging report complete
- ✅ Required files present
- ✅ No v8 rejection file (correct v9 behavior)
- ✅ Metadata includes toxicity counts

"""
    else:
        if errors:
            report += f"### ❌ Errors ({len(errors)})\n\n"
            for error in errors:
                report += f"- ❌ {error}\n"
            report += "\n"

        if warnings:
            report += f"### ⚠️ Warnings ({len(warnings)})\n\n"
            for warning in warnings:
                report += f"- ⚠️ {warning}\n"
            report += "\n"

    report += """---

## v9 Validation Checklist

### Schema Compliance (v1.2)
- All recommendations have `toxicity_warning` field
- `toxicity_warning` values: SAFE | CAUTION | WARNING
- `toxicity_classification` is a list (empty for SAFE)
- `safety_notes` provides explanation

### File Structure
- `recommendations_v9.yaml` - Main recommendations
- `tier_2d_toxicity_flagging_report.tsv` - Complete toxicity assessment
- `README.md`, `GENERATION_SUMMARY.md`, `FILE_MANIFEST.md` - Documentation
- ❌ NO `recommendations_rejected_safety.tsv` (v9 does not reject)

### Toxicity Transparency
- 100% of recommendations have toxicity assessment
- WARNING compounds included (not excluded)
- Users can filter by toxicity_warning level

---

## Next Steps

"""

    if errors:
        report += """### Fix Errors

1. Review error list above
2. Update recommendations or schema
3. Re-run validation

"""
    else:
        report += """### Ready for Use

1. Review recommendations: `cat recommendations_v9.yaml`
2. Check toxicity distribution: `cat TOXICITY_SUMMARY.md`
3. Test SAFE recommendations first
4. Assess WARNING recommendations for context-specific use

"""

    report += f"""---

**Validation Complete:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
**Schema Version:** v1.2 (toxicity flagging)
**Exit Code:** {1 if errors else 0}
"""

    return report


def main():
    """Main validation function."""
    if len(sys.argv) < 2:
        print("Usage: python scripts/validate_mp_plus_outputs_v9.py <output_dir> [--report <report_path>]")
        sys.exit(1)

    output_dir = Path(sys.argv[1])
    report_path = None

    if '--report' in sys.argv:
        report_path = Path(sys.argv[sys.argv.index('--report') + 1])

    if not output_dir.exists():
        print(f"Error: Output directory not found: {output_dir}")
        sys.exit(1)

    print(f"Validating MP_plus v9 outputs in: {output_dir}")
    print("="*70)

    all_errors = []
    all_warnings = []

    # 1. Validate file structure
    print("\n1. Validating file structure...")
    errors, warnings = validate_file_structure(output_dir)
    all_errors.extend(errors)
    all_warnings.extend(warnings)
    print(f"   Errors: {len(errors)}, Warnings: {len(warnings)}")

    # 2. Load and validate recommendations
    print("\n2. Validating recommendations YAML...")
    yaml_path = output_dir / 'recommendations_v9.yaml'
    if not yaml_path.exists():
        print("   ❌ recommendations_v9.yaml not found")
        all_errors.append("recommendations_v9.yaml not found")
        sys.exit(1)

    data = load_recommendations(yaml_path)
    recommendations = data.get('recommendations', [])

    print(f"   Found {len(recommendations)} recommendations")

    # 3. Validate metadata
    print("\n3. Validating metadata...")
    errors, warnings = validate_metadata(data)
    all_errors.extend(errors)
    all_warnings.extend(warnings)
    print(f"   Errors: {len(errors)}, Warnings: {len(warnings)}")

    # 4. Validate toxicity fields
    print("\n4. Validating toxicity fields...")
    errors, warnings = validate_toxicity_fields(recommendations)
    all_errors.extend(errors)
    all_warnings.extend(warnings)
    print(f"   Errors: {len(errors)}, Warnings: {len(warnings)}")

    # 5. Validate toxicity report
    print("\n5. Validating toxicity flagging report...")
    report_tsv_path = output_dir / 'tier_2d_toxicity_flagging_report.tsv'
    errors, warnings = validate_toxicity_report(report_tsv_path, len(recommendations))
    all_errors.extend(errors)
    all_warnings.extend(warnings)
    print(f"   Errors: {len(errors)}, Warnings: {len(warnings)}")

    # Compute statistics
    stats = {
        'total_recommendations': len(recommendations),
        'safe_count': sum(1 for r in recommendations if r.get('toxicity_warning') == 'SAFE'),
        'caution_count': sum(1 for r in recommendations if r.get('toxicity_warning') == 'CAUTION'),
        'warning_count': sum(1 for r in recommendations if r.get('toxicity_warning') == 'WARNING'),
    }

    # Generate report
    report_content = generate_report(output_dir, all_errors, all_warnings, stats)

    # Print summary
    print("\n" + "="*70)
    print("VALIDATION SUMMARY")
    print("="*70)
    print(f"Total Recommendations: {stats['total_recommendations']}")
    print(f"  SAFE: {stats['safe_count']}")
    print(f"  CAUTION: {stats['caution_count']}")
    print(f"  WARNING: {stats['warning_count']}")
    print(f"\nErrors: {len(all_errors)}")
    print(f"Warnings: {len(all_warnings)}")

    if all_errors:
        print("\n❌ VALIDATION FAILED")
        print("\nErrors:")
        for error in all_errors[:10]:  # Show first 10
            print(f"  - {error}")
        if len(all_errors) > 10:
            print(f"  ... and {len(all_errors) - 10} more")
    else:
        print("\n✅ VALIDATION PASSED")

    # Write report
    if report_path:
        with open(report_path, 'w') as f:
            f.write(report_content)
        print(f"\nValidation report written to: {report_path}")

    print("="*70)

    # Exit with error code if validation failed
    sys.exit(1 if all_errors else 0)


if __name__ == '__main__':
    main()
