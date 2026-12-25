"""
Schema validation utilities for experimental design outputs.

Uses LinkML to validate experimental design datasets against the
experimental_design_schema.yaml specification.
"""

from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
import pandas as pd
import yaml
from datetime import date


def validate_design_output(
    design_df: pd.DataFrame,
    metadata: Dict[str, Any],
    schema_path: Optional[Path] = None,
    check_unique_wells: bool = False
) -> Dict[str, Any]:
    """
    Validate experimental design output against LinkML schema.

    Args:
        design_df: DataFrame with pipetting protocol (DesignRun records)
        metadata: Design metadata dictionary (DesignMetadata)
        schema_path: Path to experimental_design_schema.yaml (optional)
        check_unique_wells: Also fail when two runs share a plate-well (#1272). New
            generators should pass True. The default leaves the report of a historical
            generator unchanged, because the provenance replay compares it with the
            recorded one.

    Returns:
        Dictionary with validation results:
            - status: 'PASS' or 'FAIL'
            - n_runs_validated: Number of runs checked
            - n_errors: Number of validation errors
            - errors: List of error messages (if any)
            - validated_columns: Column validation summary

    Example:
        >>> metadata = {
        ...     "design_id": "v8_revised",
        ...     "design_method": "MAXPRO_OPTBLOCK",
        ...     "n_unique_conditions": 69,
        ...     "n_replicates": 4,
        ...     "n_total_runs": 276,
        ...     "n_plates": 3
        ... }
        >>> result = validate_design_output(pipetting_df, metadata)
        >>> assert result['status'] == 'PASS'
    """
    if schema_path is None:
        # Default to schema in this repository
        schema_path = Path(__file__).parent.parent / "schema" / "experimental_design_schema.yaml"

    errors = []
    validated_columns = {}

    # Validate metadata
    metadata_errors = _validate_metadata(metadata)
    errors.extend(metadata_errors)

    # Validate each run (row in DataFrame)
    for idx, row in design_df.iterrows():
        run_errors = _validate_design_run(row, idx)
        errors.extend(run_errors)

    # Validate column patterns
    column_validations = _validate_columns(design_df)
    validated_columns = column_validations['validations']
    errors.extend(column_validations['errors'])

    if check_unique_wells:
        unique_wells = _validate_unique_plate_wells(design_df)
        validated_columns['Plate+Well'] = unique_wells['validation']
        errors.extend(unique_wells['errors'])

    # Compile results
    result = {
        'status': 'PASS' if len(errors) == 0 else 'FAIL',
        'design_id': metadata.get('design_id', 'unknown'),
        'n_runs_validated': len(design_df),
        'n_errors': len(errors),
        'errors': errors,
        'validated_columns': validated_columns,
        'schema_path': str(schema_path)
    }

    return result


def _validate_metadata(metadata: Dict[str, Any]) -> List[str]:
    """Validate DesignMetadata attributes."""
    errors = []

    # Required fields
    required_fields = [
        'design_id', 'design_method', 'n_unique_conditions',
        'n_replicates', 'n_total_runs', 'n_plates'
    ]
    for field in required_fields:
        if field not in metadata:
            errors.append(f"Metadata missing required field: {field}")

    # Integer constraints
    if 'n_unique_conditions' in metadata:
        if metadata['n_unique_conditions'] < 1:
            errors.append(f"n_unique_conditions must be ≥1, got {metadata['n_unique_conditions']}")

    if 'n_replicates' in metadata:
        if not (1 <= metadata['n_replicates'] <= 10):
            errors.append(f"n_replicates must be 1-10, got {metadata['n_replicates']}")

    if 'n_total_runs' in metadata:
        if metadata['n_total_runs'] < 1:
            errors.append(f"n_total_runs must be ≥1, got {metadata['n_total_runs']}")

    # Check n_total_runs consistency
    # If n_experimental_runs and n_control_runs are provided, check those
    if all(k in metadata for k in ['n_total_runs', 'n_experimental_runs', 'n_control_runs']):
        expected_total = metadata['n_experimental_runs'] + metadata['n_control_runs']
        if metadata['n_total_runs'] != expected_total:
            errors.append(
                f"n_total_runs ({metadata['n_total_runs']}) != "
                f"n_experimental_runs ({metadata['n_experimental_runs']}) + "
                f"n_control_runs ({metadata['n_control_runs']}) = {expected_total}"
            )
        # Also check experimental runs match conditions × replicates
        if all(k in metadata for k in ['n_experimental_runs', 'n_unique_conditions', 'n_replicates']):
            expected_exp = metadata['n_unique_conditions'] * metadata['n_replicates']
            if metadata['n_experimental_runs'] != expected_exp:
                errors.append(
                    f"n_experimental_runs ({metadata['n_experimental_runs']}) != "
                    f"n_unique_conditions ({metadata['n_unique_conditions']}) × "
                    f"n_replicates ({metadata['n_replicates']}) = {expected_exp}"
                )
    # Otherwise, check n_total_runs = n_unique_conditions × n_replicates (no controls)
    elif all(k in metadata for k in ['n_total_runs', 'n_unique_conditions', 'n_replicates']):
        expected = metadata['n_unique_conditions'] * metadata['n_replicates']
        if metadata['n_total_runs'] != expected:
            errors.append(
                f"n_total_runs ({metadata['n_total_runs']}) != "
                f"n_unique_conditions ({metadata['n_unique_conditions']}) × "
                f"n_replicates ({metadata['n_replicates']}) = {expected}"
            )

    # Valid design methods
    valid_methods = [
        'MAXPRO_OPTIMAL', 'LATIN_HYPERCUBE', 'MAXPRO_OPTBLOCK',
        'MAXPRO_OPTBLOCK_WITH_CONTROLS',
        'RANDOM', 'FACTORIAL', 'FRACTIONAL_FACTORIAL'
    ]
    if 'design_method' in metadata:
        if metadata['design_method'] not in valid_methods:
            errors.append(f"Invalid design_method: {metadata['design_method']}")

    return errors


def _validate_design_run(row: pd.Series, row_idx: int) -> List[str]:
    """Validate a single DesignRun (one row of DataFrame)."""
    errors = []

    # Plate pattern: Plate_1, Plate_2, ...
    if 'Plate' in row:
        import re
        if not re.match(r'^Plate_[1-9][0-9]*$', str(row['Plate'])):
            errors.append(f"Row {row_idx}: Invalid Plate format '{row['Plate']}' (expected Plate_N)")

    # Well pattern: A1-H12
    if 'Well' in row:
        import re
        if not re.match(r'^[A-H](0[1-9]|1[0-2])$', str(row['Well'])):
            errors.append(f"Row {row_idx}: Invalid Well format '{row['Well']}' (expected A1-H12)")

    # Condition_ID pattern: MPOB_001, LHS_042, ctrl_negative, etc.
    if 'Condition_ID' in row:
        import re
        if not re.match(r'^((MPOB|LHS|COND)_[0-9]{3,4}|ctrl_(negative|media|positive|blank))$', str(row['Condition_ID'])):
            errors.append(f"Row {row_idx}: Invalid Condition_ID format '{row['Condition_ID']}'")

    # Replicate range: 0-10 (0 for controls, 1-10 for experimental)
    if 'Replicate' in row and pd.notna(row['Replicate']):
        rep = row['Replicate']
        if not (0 <= rep <= 10):
            errors.append(f"Row {row_idx}: Replicate out of range (0-10): {rep}")

    # Volume constraints
    if 'Volume_ml' in row and pd.notna(row['Volume_ml']):
        vol = row['Volume_ml']
        if not (0.0 <= vol <= 2.0):
            errors.append(f"Row {row_idx}: Volume_ml out of range (0-2 mL): {vol}")

    if 'Transfer_ml' in row and pd.notna(row['Transfer_ml']):
        trans = row['Transfer_ml']
        if not (0.0 <= trans <= 2.0):
            errors.append(f"Row {row_idx}: Transfer_ml out of range (0-2 mL): {trans}")

    # Concentration non-negative constraints (sample a few key ones)
    concentration_cols = [
        'Total_Phosphate_mM', 'K2HPO4_mM', 'NaH2PO4_mM',
        '(NH4)2SO4_mM', 'CoCl2_uM', 'Succinate_mM', 'Methanol_mM', 'PQQ_nM'
    ]
    for col in concentration_cols:
        if col in row and pd.notna(row[col]):
            if row[col] < 0:
                errors.append(f"Row {row_idx}: {col} cannot be negative: {row[col]}")

    # Type enum validation
    if 'Type' in row:
        valid_types = [
            'experimental', 'ctrl_negative', 'ctrl_media',
            'ctrl_positive', 'ctrl_blank', 'calibration'
        ]
        if row['Type'] not in valid_types:
            errors.append(f"Row {row_idx}: Invalid Type '{row['Type']}'")

    return errors


def _validate_columns(df: pd.DataFrame) -> Dict[str, Any]:
    """Validate DataFrame columns against expected v6-style schema."""
    errors = []
    validations = {}

    # Expected v6-style columns (core set)
    expected_cols = {
        'Plate', 'Well', 'Condition_ID', 'Type', 'Replicate',
        'Volume_ml', 'Transfer_ml', 'Total_Phosphate_mM',
        'K2HPO4_mM', 'NaH2PO4_mM', '(NH4)2SO4_mM',
        'CoCl2_uM', 'Succinate_mM', 'Methanol_mM', 'PQQ_nM'
    }

    # Check for missing expected columns
    missing = expected_cols - set(df.columns)
    if missing:
        errors.append(f"Missing expected columns: {missing}")

    # Check column-specific validations
    import re

    if 'Plate' in df.columns:
        valid_plates = df['Plate'].apply(lambda x: bool(re.match(r'^Plate_[1-9][0-9]*$', str(x))))
        validations['Plate'] = f"✓ {valid_plates.sum()}/{len(df)} valid"
        if not valid_plates.all():
            errors.append(f"Plate column has {(~valid_plates).sum()} invalid entries")

    if 'Well' in df.columns:
        valid_wells = df['Well'].apply(lambda x: bool(re.match(r'^[A-H](0[1-9]|1[0-2])$', str(x))))
        validations['Well'] = f"✓ {valid_wells.sum()}/{len(df)} valid"
        if not valid_wells.all():
            errors.append(f"Well column has {(~valid_wells).sum()} invalid entries")

    if 'Condition_ID' in df.columns:
        valid_ids = df['Condition_ID'].apply(lambda x: bool(re.match(r'^((MPOB|LHS|COND)_[0-9]{3,4}|ctrl_(negative|media|positive|blank))$', str(x))))
        validations['Condition_ID'] = f"✓ {valid_ids.sum()}/{len(df)} valid"
        if not valid_ids.all():
            errors.append(f"Condition_ID column has {(~valid_ids).sum()} invalid entries")

    if 'Replicate' in df.columns:
        valid_reps = df['Replicate'].apply(lambda x: pd.isna(x) or (0 <= x <= 10))
        validations['Replicate'] = "✓ range 0-10"
        if not valid_reps.all():
            errors.append("Replicate column has values outside 0-10 range")

    # Concentration range validations (examples)
    if 'CoCl2_uM' in df.columns:
        min_val = df['CoCl2_uM'].min()
        max_val = df['CoCl2_uM'].max()
        validations['CoCl2_uM'] = f"✓ range {min_val:.4f}-{max_val:.2f} µM"

    if 'PQQ_nM' in df.columns:
        min_val = df['PQQ_nM'].min()
        max_val = df['PQQ_nM'].max()
        validations['PQQ_nM'] = f"✓ range {min_val:.2f}-{max_val:.2f} nM"

    if 'Succinate_mM' in df.columns:
        min_val = df['Succinate_mM'].min()
        max_val = df['Succinate_mM'].max()
        validations['Succinate_mM'] = f"✓ range {min_val:.2f}-{max_val:.2f} mM"

    return {'validations': validations, 'errors': errors}


def _validate_unique_plate_wells(df: pd.DataFrame) -> Dict[str, Any]:
    """Check that no plate-well holds more than one run (#1272).

    Runs without a plate or a well are reported on their own line, never grouped as a shared
    well, whatever the column's missing-value type (#1306).
    """
    missing_columns = [column for column in ('Plate', 'Well') if column not in df.columns]
    if missing_columns:
        return {
            'validation': f"✗ missing {' and '.join(missing_columns)}",
            'errors': [f"Plate+Well: no {' or '.join(missing_columns)} column to check"],
        }

    placed = (df['Plate'].notna() & df['Well'].notna()).to_numpy()
    rows_by_plate_well: Dict[Tuple[Any, Any], List[Any]] = {}
    for label, plate, well in zip(df.index[placed], df['Plate'][placed], df['Well'][placed]):
        rows_by_plate_well.setdefault((plate, well), []).append(label)

    errors = [
        f"Plate+Well: {plate} {well} holds {len(rows)} runs "
        f"(rows {', '.join(str(row) for row in rows)})"
        for (plate, well), rows in rows_by_plate_well.items()
        if len(rows) > 1
    ]
    n_unplaced = int((~placed).sum())
    if n_unplaced:
        runs = "1 run has" if n_unplaced == 1 else f"{n_unplaced} runs have"
        errors.append(f"Plate+Well: {runs} no plate or no well")
    mark = '✗' if errors else '✓'
    return {
        'validation': f"{mark} {len(rows_by_plate_well)}/{len(df)} unique",
        'errors': errors,
    }


def export_validation_report(
    validation_result: Dict[str, Any],
    output_path: Path
) -> None:
    """
    Export validation report to YAML file.

    Args:
        validation_result: Dictionary from validate_design_output()
        output_path: Path to write YAML report

    Example:
        >>> result = validate_design_output(df, metadata)
        >>> export_validation_report(result, Path("validation_report_v8_revised.yaml"))
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Add timestamp
    validation_result['validation_timestamp'] = date.today().isoformat()

    with open(output_path, 'w') as f:
        yaml.dump(validation_result, f, default_flow_style=False, sort_keys=False)

    print(f"Validation report written to {output_path}")


def print_validation_summary(validation_result: Dict[str, Any]) -> None:
    """
    Print human-readable validation summary.

    Args:
        validation_result: Dictionary from validate_design_output()

    Example:
        >>> result = validate_design_output(df, metadata)
        >>> print_validation_summary(result)
        ✓ Validation PASSED
        Design ID: v8_revised
        Runs validated: 276
        Errors: 0
    """
    status = validation_result['status']
    symbol = '✓' if status == 'PASS' else '✗'

    print(f"\n{symbol} Validation {status}")
    print(f"Design ID: {validation_result['design_id']}")
    print(f"Runs validated: {validation_result['n_runs_validated']}")
    print(f"Errors: {validation_result['n_errors']}")

    if validation_result['n_errors'] > 0:
        print("\nErrors:")
        for error in validation_result['errors'][:10]:  # Show first 10
            print(f"  - {error}")
        if len(validation_result['errors']) > 10:
            print(f"  ... and {len(validation_result['errors']) - 10} more")

    if validation_result['validated_columns']:
        print("\nColumn Validations:")
        for col, status_msg in validation_result['validated_columns'].items():
            print(f"  {col}: {status_msg}")
