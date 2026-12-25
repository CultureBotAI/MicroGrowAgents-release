#!/usr/bin/env python3
"""
Validate and enhance cofactors_metals_v1.txt with EC labels.

Validates CHEBI IDs and EC numbers against authoritative sources,
then adds human-readable EC enzyme labels.

Usage:
    uv run python scripts/validate_enhance_cofactors_metals.py
    uv run python scripts/validate_enhance_cofactors_metals.py --refresh-chebi-ids INPUT OUTPUT

The refresh mode (#816) writes a separate TSV and a .provenance.json sidecar, changing
only ChEBI IDs to match the maintained hierarchy. It refuses existing output paths.

Outputs:
    - data/references/cofactors_metals_v2.txt (enhanced TSV)
    - outputs/cofactors_metals_validation_report.md (validation results)
"""

import argparse
import csv
import hashlib
import io
import json
import yaml
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple
from dataclasses import dataclass


HIERARCHY_PATH = Path(__file__).resolve().parents[1] / "src/microgrowagents/data/cofactor_hierarchy.yaml"


def refresh_chebi_ids(input_path: Path, output_path: Path, hierarchy_path: Path = HIERARCHY_PATH) -> dict[str, Any]:
    """Write a validated replacement and hash-based audit record, preserving the input.

    Row order, columns, and all non-ID cell values are retained. Unknown or duplicate
    cofactors and malformed tables fail before any output is written.
    """
    report_path = output_path.with_suffix(output_path.suffix + ".provenance.json")
    protected = {input_path.resolve(), hierarchy_path.resolve()}
    for path in (output_path, report_path):
        if path.resolve() in protected:
            raise ValueError(f"output would overwrite a source: {path}")
        if path.exists() or path.is_symlink():
            raise FileExistsError(f"refusing to overwrite {path}")

    original = input_path.read_bytes()
    hierarchy_bytes = hierarchy_path.read_bytes()
    hierarchy = yaml.safe_load(hierarchy_bytes)
    expected: dict[str, str] = {}
    for category in hierarchy["cofactor_hierarchy"].values():
        for cofactor_id, entry in category.get("cofactors", {}).items():
            if cofactor_id in expected:
                raise ValueError(f"duplicate cofactor in hierarchy: {cofactor_id}")
            expected[cofactor_id] = entry.get("id", "")

    try:
        parsed = list(csv.reader(io.StringIO(original.decode("utf-8"), newline=""), delimiter="\t", strict=True))
    except csv.Error as error:
        raise ValueError(f"malformed TSV: {error}") from error
    if not parsed or not {"cofactor_id", "chebi_id"}.issubset(parsed[0]):
        raise ValueError("table requires cofactor_id and chebi_id columns")
    columns = parsed[0]
    if len(columns) != len(set(columns)) or len(parsed) < 2:
        raise ValueError("table must have unique columns and at least one cofactor")
    rows: list[dict[str, str]] = []
    changes = []
    seen = set()
    for cells in parsed[1:]:
        if len(cells) != len(columns):
            raise ValueError("table row does not match its header")
        row = dict(zip(columns, cells))
        cofactor_id = row["cofactor_id"]
        if cofactor_id not in expected or cofactor_id in seen:
            raise ValueError(f"unknown or duplicate cofactor: {cofactor_id}")
        seen.add(cofactor_id)
        if row["chebi_id"] != expected[cofactor_id]:
            changes.append({"cofactor_id": cofactor_id, "old_chebi_id": row["chebi_id"], "new_chebi_id": expected[cofactor_id]})
            row["chebi_id"] = expected[cofactor_id]
        rows.append(row)

    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=columns, delimiter="\t", lineterminator="\r\n" if b"\r\n" in original else "\n")
    writer.writeheader()
    writer.writerows(rows)
    refreshed = buffer.getvalue().encode("utf-8") if changes else original
    report = {
        "input_path": str(input_path.resolve()), "input_sha256": hashlib.sha256(original).hexdigest(),
        "output_path": str(output_path.resolve()), "output_sha256": hashlib.sha256(refreshed).hexdigest(),
        "hierarchy_path": str(hierarchy_path.resolve()), "hierarchy_sha256": hashlib.sha256(hierarchy_bytes).hexdigest(),
        "row_count": len(rows), "changes": changes,
    }
    # Exclusive creation also protects files created since the preflight checks.
    with output_path.open("xb") as stream:
        stream.write(refreshed)
    with report_path.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    return report


@dataclass
class ValidationResult:
    """Results from validating a single cofactor entry"""
    cofactor_id: str
    chebi_valid: bool
    chebi_msg: str
    ec_valid: bool
    ec_msg: str
    invalid_ec: List[str]
    status: str  # VALID | CHEBI_MISMATCH | EC_MISMATCH | WARNING


def load_cofactor_hierarchy() -> Dict:
    """
    Load authoritative cofactor reference.

    Returns:
        dict: Cofactor hierarchy data from YAML

    Example:
        >>> data = load_cofactor_hierarchy()
        >>> 'cofactor_hierarchy' in data
        True
        >>> 'metals' in data['cofactor_hierarchy']
        True
    """
    yaml_path = Path("src/microgrowagents/data/cofactor_hierarchy.yaml")
    with open(yaml_path) as f:
        return yaml.safe_load(f)


def load_ec_to_cofactor_map() -> Dict:
    """
    Load EC pattern mappings.

    Returns:
        dict: EC to cofactor mapping data from YAML

    Example:
        >>> data = load_ec_to_cofactor_map()
        >>> 'ec_cofactor_mapping' in data
        True
    """
    yaml_path = Path("src/microgrowagents/data/ec_to_cofactor_map.yaml")
    with open(yaml_path) as f:
        return yaml.safe_load(f)


def load_ec_nomenclature() -> Dict:
    """
    Load EC label mappings.

    Returns:
        dict: EC nomenclature data from YAML

    Example:
        >>> data = load_ec_nomenclature()
        >>> 'ec_nomenclature' in data
        True
        >>> '1.1.2.7' in data['ec_nomenclature']
        True
    """
    yaml_path = Path("data/references/ec_nomenclature.yaml")
    with open(yaml_path) as f:
        return yaml.safe_load(f)


def validate_chebi_id(
    cofactor_id: str,
    chebi_id: str,
    hierarchy: Dict
) -> Tuple[bool, str]:
    """
    Validate CHEBI ID against hierarchy.yaml.

    Args:
        cofactor_id: Cofactor identifier (e.g., 'iron_ion')
        chebi_id: CHEBI ID to validate (e.g., 'CHEBI:18248')
        hierarchy: Cofactor hierarchy data

    Returns:
        (is_valid, message): Validation result and message

    Example:
        >>> hierarchy = load_cofactor_hierarchy()
        >>> valid, msg = validate_chebi_id('iron_ion', 'CHEBI:18248', hierarchy)
        >>> valid
        True
        >>> 'matches' in msg
        True
    """
    # Search hierarchy for matching cofactor_id
    for category, cat_data in hierarchy.get('cofactor_hierarchy', {}).items():
        for cof_id, cof_data in cat_data.get('cofactors', {}).items():
            if cof_id == cofactor_id:
                expected_chebi = cof_data.get('id', '')
                if chebi_id == expected_chebi:
                    return (True, "CHEBI ID matches hierarchy.yaml")
                else:
                    return (
                        False,
                        f"CHEBI mismatch: expected {expected_chebi}, got {chebi_id}"
                    )

    return (False, f"Cofactor ID '{cofactor_id}' not found in hierarchy.yaml")


def matches_ec_pattern(ec_number: str, ec_map: Dict) -> bool:
    """
    Check if EC number matches any pattern in ec_to_cofactor_map.

    Args:
        ec_number: EC number to check (e.g., '1.1.2.7')
        ec_map: EC to cofactor mapping data

    Returns:
        bool: True if EC number matches a pattern in the map

    Example:
        >>> ec_map = load_ec_to_cofactor_map()
        >>> matches_ec_pattern('1.1.2.7', ec_map)
        True
        >>> matches_ec_pattern('9.9.9.9', ec_map)
        False
    """
    mapping = ec_map.get('ec_cofactor_mapping', {})

    # Direct match
    if ec_number in mapping:
        return True

    # Wildcard pattern matching (4-level -> 3-level -> 2-level -> 1-level)
    parts = ec_number.split('.')
    for level in range(4, 0, -1):
        # Build pattern by taking first 'level' parts and padding with '-'
        if level <= len(parts):
            pattern_parts = parts[:level] + ['-'] * (4 - level)
            pattern = '.'.join(pattern_parts)
            if pattern in mapping:
                return True

    return False


def validate_ec_numbers(
    cofactor_id: str,
    ec_associations: str,
    hierarchy: Dict,
    ec_map: Dict
) -> Tuple[bool, str, List[str]]:
    """
    Validate EC numbers against hierarchy.yaml and ec_to_cofactor_map.yaml.

    Args:
        cofactor_id: Cofactor identifier
        ec_associations: Semicolon-separated EC numbers
        hierarchy: Cofactor hierarchy data
        ec_map: EC to cofactor mapping data

    Returns:
        (is_valid, message, invalid_ec_list): Validation result

    Example:
        >>> hierarchy = load_cofactor_hierarchy()
        >>> ec_map = load_ec_to_cofactor_map()
        >>> valid, msg, invalid = validate_ec_numbers(
        ...     'iron_ion',
        ...     '1.11.1.-; 1.13.11.-; 1.14.11.-',
        ...     hierarchy,
        ...     ec_map
        ... )
        >>> valid
        True
    """
    if not ec_associations.strip():
        # Empty EC associations (e.g., cobalt_ion)
        return (True, "No EC associations (expected for precursor)", [])

    ec_numbers = [ec.strip() for ec in ec_associations.split(';')]

    # Get expected EC numbers from hierarchy
    for category, cat_data in hierarchy.get('cofactor_hierarchy', {}).items():
        for cof_id, cof_data in cat_data.get('cofactors', {}).items():
            if cof_id == cofactor_id:
                expected_ec = cof_data.get('ec_associations', [])

                # Check if all EC numbers are in expected set or match patterns
                invalid_ec = []
                for ec in ec_numbers:
                    if ec not in expected_ec:
                        # Check if it matches a pattern in ec_to_cofactor_map
                        if not matches_ec_pattern(ec, ec_map):
                            invalid_ec.append(ec)

                if invalid_ec:
                    return (
                        False,
                        f"Invalid EC numbers: {', '.join(invalid_ec)}",
                        invalid_ec
                    )
                else:
                    return (True, "All EC numbers validated", [])

    return (
        False,
        f"Cofactor ID '{cofactor_id}' not found in hierarchy.yaml",
        ec_numbers
    )


def get_ec_labels(ec_associations: str, nomenclature: Dict) -> str:
    """
    Get semicolon-separated EC labels for EC associations.

    Args:
        ec_associations: Semicolon-separated EC numbers
        nomenclature: EC nomenclature data

    Returns:
        str: Semicolon-separated labels matching ec_associations order

    Example:
        >>> nomenclature = load_ec_nomenclature()
        >>> labels = get_ec_labels('1.1.2.7; 1.1.2.8', nomenclature)
        >>> 'methanol dehydrogenase' in labels
        True
        >>> labels.count(';') == 1  # Two labels, one semicolon
        True
    """
    if not ec_associations.strip():
        return ""

    ec_numbers = [ec.strip() for ec in ec_associations.split(';')]
    labels = []

    ec_nomenclature = nomenclature.get('ec_nomenclature', {})
    for ec in ec_numbers:
        ec_data = ec_nomenclature.get(ec, {})
        label = ec_data.get('label', f"MISSING_LABEL_{ec}")
        labels.append(label)

    return '; '.join(labels)


def write_validation_report(
    results: List[ValidationResult],
    output_dir: Path
) -> None:
    """
    Write detailed validation report.

    Args:
        results: List of validation results
        output_dir: Output directory for report

    Example:
        >>> # Normally called by validate_and_enhance()
        >>> pass  # doctest: +SKIP
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    report_path = output_dir / "cofactors_metals_validation_report.md"

    # Count validation outcomes
    total = len(results)
    valid = sum(1 for r in results if r.status == 'VALID')
    chebi_mismatch = sum(1 for r in results if r.status == 'CHEBI_MISMATCH')
    ec_mismatch = sum(1 for r in results if r.status == 'EC_MISMATCH')

    with open(report_path, 'x') as f:
        f.write("# Cofactors Metals Validation Report\n\n")
        f.write(f"**Total Entries:** {total}\n\n")
        f.write("## Validation Summary\n\n")
        f.write(f"- **VALID:** {valid}/{total} ({valid/total*100:.1f}%)\n")
        f.write(f"- **CHEBI_MISMATCH:** {chebi_mismatch}/{total}\n")
        f.write(f"- **EC_MISMATCH:** {ec_mismatch}/{total}\n\n")

        f.write("## Detailed Results\n\n")
        for result in results:
            f.write(f"### {result.cofactor_id}\n\n")
            f.write(f"**Status:** {result.status}\n\n")

            f.write("**CHEBI Validation:**\n")
            f.write(f"- Valid: {result.chebi_valid}\n")
            f.write(f"- Message: {result.chebi_msg}\n\n")

            f.write("**EC Validation:**\n")
            f.write(f"- Valid: {result.ec_valid}\n")
            f.write(f"- Message: {result.ec_msg}\n")
            if result.invalid_ec:
                f.write(f"- Invalid EC numbers: {', '.join(result.invalid_ec)}\n")
            f.write("\n")

    print(f"✅ Validation report written to: {report_path}")


def validate_and_enhance() -> None:
    """
    Main validation and enhancement logic.

    Reads cofactors_metals_v1.txt, validates CHEBI and EC data,
    adds EC labels, and writes cofactors_metals_v2.txt.

    Example:
        >>> # Run the enhancement
        >>> validate_and_enhance()  # doctest: +SKIP
    """
    report_path = Path("outputs/cofactors_metals_validation_report.md")
    if report_path.exists() or report_path.is_symlink():
        raise FileExistsError(
            f"Refusing to overwrite retained validation report: {report_path}. "
            "Keep the original and run validation in an isolated working directory."
        )

    # Load data sources
    hierarchy = load_cofactor_hierarchy()
    ec_map = load_ec_to_cofactor_map()
    nomenclature = load_ec_nomenclature()

    # Load input file
    input_path = Path("data/references/cofactors_metals_v1.txt")
    output_path = Path("data/references/cofactors_metals_v2.txt")
    output_dir = Path("outputs")

    enhanced_rows = []
    validation_results = []

    print(f"📖 Reading {input_path}...")

    with open(input_path) as f:
        reader = csv.DictReader(f, delimiter='\t')

        for row in reader:
            cofactor_id = row['cofactor_id']
            chebi_id = row['chebi_id']
            ec_associations = row['ec_associations']

            # Validate CHEBI
            chebi_valid, chebi_msg = validate_chebi_id(
                cofactor_id, chebi_id, hierarchy
            )

            # Validate EC numbers
            ec_valid, ec_msg, invalid_ec = validate_ec_numbers(
                cofactor_id, ec_associations, hierarchy, ec_map
            )

            # Get EC labels
            ec_labels = get_ec_labels(ec_associations, nomenclature)

            # Determine validation status
            if chebi_valid and ec_valid:
                validation_status = "VALID"
            elif not chebi_valid:
                validation_status = "CHEBI_MISMATCH"
            else:
                validation_status = "EC_MISMATCH"

            # Create enhanced row
            enhanced_row = row.copy()
            enhanced_row['ec_labels'] = ec_labels
            enhanced_row['validation_status'] = validation_status
            enhanced_rows.append(enhanced_row)

            # Track validation results
            validation_results.append(ValidationResult(
                cofactor_id=cofactor_id,
                chebi_valid=chebi_valid,
                chebi_msg=chebi_msg,
                ec_valid=ec_valid,
                ec_msg=ec_msg,
                invalid_ec=invalid_ec,
                status=validation_status
            ))

    # Write enhanced TSV
    print(f"✍️  Writing enhanced file to {output_path}...")
    fieldnames = [
        'cofactor_id', 'category', 'chemical_name', 'synonyms',
        'chebi_id', 'ec_associations', 'ec_labels', 'validation_status'
    ]
    with open(output_path, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter='\t')
        writer.writeheader()
        writer.writerows(enhanced_rows)

    # Write validation report
    write_validation_report(validation_results, output_dir)

    # Summary statistics
    total = len(validation_results)
    valid = sum(1 for r in validation_results if r.status == 'VALID')

    print(f"\n{'='*60}")
    print("✅ Enhancement complete!")
    print(f"{'='*60}")
    print(f"📊 Validation Results: {valid}/{total} VALID ({valid/total*100:.1f}%)")
    print(f"📄 Enhanced file: {output_path}")
    print("📋 Validation report: outputs/cofactors_metals_validation_report.md")


def main(argv: Sequence[str] | None = None) -> int:
    """Run enhancement, or explicitly refresh a legacy table into a separate output."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh-chebi-ids", nargs=2, type=Path, metavar=("INPUT", "OUTPUT"))
    args = parser.parse_args(argv)
    if args.refresh_chebi_ids:
        report = refresh_chebi_ids(*args.refresh_chebi_ids)
        print(f"{len(report['changes'])} ChEBI IDs updated across {report['row_count']} rows; input preserved")
        print(f"wrote {report['output_path']} and its .provenance.json audit record")
    else:
        validate_and_enhance()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
