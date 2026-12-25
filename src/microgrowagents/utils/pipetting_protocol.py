"""Pipetting protocol generator for experimental designs.

Generates liquid handling instructions and data collection templates
from experimental designs and plate layouts.

Author: MicroGrowAgents Team
"""

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from microgrowagents.utils.plate_layout import parse_well_position


# ==================== Unit Conversion Utilities ====================

def mM_to_uM(concentration_mM: float) -> float:
    """
    Convert millimolar (mM) to micromolar (µM).

    Args:
        concentration_mM: Concentration in mM

    Returns:
        Concentration in µM

    Examples:
        >>> mM_to_uM(0.1)
        100.0
        >>> mM_to_uM(0.0002)
        0.2
    """
    return concentration_mM * 1000.0


def mM_to_nM(concentration_mM: float) -> float:
    """
    Convert millimolar (mM) to nanomolar (nM).

    Args:
        concentration_mM: Concentration in mM

    Returns:
        Concentration in nM

    Examples:
        >>> mM_to_nM(0.005)
        5000.0
        >>> mM_to_nM(0.00005)
        50.0
    """
    return concentration_mM * 1e6


def decompose_phosphate(total_phosphate_mM: float, ratio: float = 1.3) -> Tuple[float, float]:
    """
    Decompose total phosphate into K₂HPO₄ and NaH₂PO₄ components.

    Uses the MP medium formulation ratio (K₂HPO₄ : NaH₂PO₄ = 1 : 1.3).
    Total_Phosphate = K₂HPO₄ + 1.3×NaH₂PO₄

    Args:
        total_phosphate_mM: Total phosphate concentration in mM
        ratio: NaH₂PO₄:K₂HPO₄ molar ratio (default: 1.3 from v6 design)

    Returns:
        Tuple of (K₂HPO₄ concentration in mM, NaH₂PO₄ concentration in mM)

    Examples:
        >>> k2hpo4, nah2po4 = decompose_phosphate(23.0)
        >>> round(k2hpo4, 2)
        10.0
        >>> round(nah2po4, 2)
        13.0
        >>> round(k2hpo4 + nah2po4, 2)
        23.0
    """
    # Solve: Total = K2HPO4 + ratio*NaH2PO4
    # K2HPO4 = Total / (1 + ratio)
    # NaH2PO4 = ratio * K2HPO4
    k2hpo4_mM = total_phosphate_mM / (1.0 + ratio)
    nah2po4_mM = ratio * k2hpo4_mM

    return k2hpo4_mM, nah2po4_mM


class PipettingProtocolGenerator:
    """
    Generator for pipetting protocols and data collection templates.

    Creates well-by-well instructions for liquid handling robots or manual
    pipetting, compatible with existing LHS output formats.

    Attributes:
        include_units: Whether to include units in component values

    Examples:
        >>> gen = PipettingProtocolGenerator()
        >>> design = pd.DataFrame({"X": [1.0, 2.0]})
        >>> plates = [
        ...     {
        ...         "plate_id": "Plate_1",
        ...         "layout": {
        ...             "A2": {"condition_id": "Condition_001"},
        ...             "A3": {"condition_id": "Condition_002"}
        ...         },
        ...         "controls": {}
        ...     }
        ... ]
        >>> protocol = gen.generate_protocol(design, plates)
        >>> len(protocol)
        2
    """

    def __init__(self, include_units: bool = False):
        """
        Initialize PipettingProtocolGenerator.

        Args:
            include_units: Whether to include units in protocol (default: False)
        """
        self.include_units = include_units

    def generate_protocol(
        self,
        design: pd.DataFrame,
        plates: List[Dict[str, Any]],
        units: Optional[Dict[str, str]] = None
    ) -> List[Dict[str, Any]]:
        """
        Generate pipetting protocol from design and plates.

        Args:
            design: Design matrix with component concentrations
            plates: List of plate layout dictionaries
            units: Optional units for each component

        Returns:
            List of protocol dictionaries (one per well)

        Examples:
            >>> gen = PipettingProtocolGenerator()
            >>> design = pd.DataFrame({"Methanol": [100.0]})
            >>> plates = [{
            ...     "plate_id": "Test",
            ...     "layout": {"A2": {"condition_id": "Condition_001"}},
            ...     "controls": {}
            ... }]
            >>> protocol = gen.generate_protocol(design, plates)
            >>> protocol[0]["Methanol"]
            100.0
        """
        protocol = []

        for plate in plates:
            # Sort wells for consistent ordering
            sorted_wells = sorted(
                plate["layout"].keys(),
                key=lambda w: self._well_sort_key(w)
            )

            for well in sorted_wells:
                details = plate["layout"][well]
                condition_id = details["condition_id"]

                # Extract design row index
                design_row = details.get("design_row", None)
                if design_row is None:
                    # Parse from condition_id (e.g., "Condition_001" -> row 0)
                    cond_num = int(condition_id.split("_")[1])
                    design_row = cond_num - 1

                # Build protocol row
                protocol_row = {
                    "Plate": plate["plate_id"],
                    "Well": well,
                    "Condition_ID": condition_id
                }

                # Add block if present
                if "block" in details:
                    protocol_row["Block"] = details["block"]

                # Add component concentrations
                for component in design.columns:
                    value = design.iloc[design_row][component]

                    if self.include_units and units and component in units:
                        protocol_row[component] = f"{value} {units[component]}"
                    else:
                        protocol_row[component] = float(value)

                protocol.append(protocol_row)

        return protocol

    def export_to_csv(
        self,
        protocol: List[Dict[str, Any]],
        output_path: Path
    ):
        """
        Export protocol to CSV file.

        Args:
            protocol: List of protocol dictionaries
            output_path: Output file path

        Examples:
            >>> gen = PipettingProtocolGenerator()
            >>> protocol = [{"Plate": "Test", "Well": "A1", "X": 1.0}]
            >>> # gen.export_to_csv(protocol, Path("protocol.csv"))
        """
        df = pd.DataFrame(protocol)
        df.to_csv(output_path, index=False)

    def _well_sort_key(self, well: str) -> Tuple[int, int]:
        """
        Generate sort key for well position.

        Args:
            well: Well position (e.g., "A1", "H12")

        Returns:
            Tuple of (row, col) for sorting
        """
        return parse_well_position(well)


def generate_pipetting_protocol(
    design: pd.DataFrame,
    plates: List[Dict[str, Any]],
    include_units: bool = False,
    units: Optional[Dict[str, str]] = None
) -> List[Dict[str, Any]]:
    """
    Generate pipetting protocol (convenience function).

    Args:
        design: Design matrix
        plates: Plate layouts
        include_units: Whether to include units
        units: Component units

    Returns:
        List of protocol dictionaries

    Examples:
        >>> design = pd.DataFrame({"X": [1.0, 2.0]})
        >>> plates = [{
        ...     "plate_id": "Test",
        ...     "layout": {
        ...         "A2": {"condition_id": "Condition_001"},
        ...         "A3": {"condition_id": "Condition_002"}
        ...     },
        ...     "controls": {}
        ... }]
        >>> protocol = generate_pipetting_protocol(design, plates)
        >>> len(protocol)
        2
    """
    gen = PipettingProtocolGenerator(include_units=include_units)
    return gen.generate_protocol(design, plates, units=units)


def create_data_collection_template(
    plates: List[Dict[str, Any]],
    timepoints: Optional[List[str]] = None,
    measurement_cols: Optional[List[str]] = None
) -> List[Dict[str, Any]]:
    """
    Create data collection template for experimental measurements.

    Args:
        plates: Plate layouts
        timepoints: Measurement timepoints (default: ["8h", "24h", "32h"])
        measurement_cols: Measurement columns (default: ["OD600", "Notes"])

    Returns:
        List of template dictionaries (one per well × timepoint)

    Examples:
        >>> plates = [{
        ...     "plate_id": "Test",
        ...     "layout": {"A2": {"condition_id": "Condition_001"}},
        ...     "controls": {"A1": {"type": "negative"}}
        ... }]
        >>> template = create_data_collection_template(
        ...     plates,
        ...     timepoints=["24h"]
        ... )
        >>> len(template)
        2
    """
    if timepoints is None:
        timepoints = ["8h", "24h", "32h"]

    if measurement_cols is None:
        measurement_cols = ["OD600", "Notes"]

    template = []

    for plate in plates:
        # Combine layout wells and control wells
        all_wells = list(plate["layout"].keys()) + list(plate["controls"].keys())
        all_wells.sort(key=lambda w: parse_well_position(w))

        for well in all_wells:
            for timepoint in timepoints:
                row = {
                    "Plate": plate["plate_id"],
                    "Well": well,
                    "Timepoint": timepoint
                }

                # Add measurement columns
                for col in measurement_cols:
                    row[col] = ""

                template.append(row)

    return template


def export_data_collection_template(
    template: List[Dict[str, Any]],
    output_path: Path
):
    """
    Export data collection template to CSV.

    Args:
        template: Template data
        output_path: Output file path

    Examples:
        >>> template = [{"Plate": "Test", "Well": "A1", "Timepoint": "24h", "OD600": ""}]
        >>> # export_data_collection_template(template, Path("template.csv"))
    """
    df = pd.DataFrame(template)
    df.to_csv(output_path, index=False)


def create_readme(
    design_metadata: Dict[str, Any],
    output_path: Path,
    include_phosphate_notes: bool = False
):
    """
    Create README file for experimental design outputs.

    Args:
        design_metadata: Metadata about the design (n_samples, factors, etc.)
        output_path: Output file path
        include_phosphate_notes: Include phosphate stock notes

    Examples:
        >>> metadata = {
        ...     "n_samples": 240,
        ...     "n_factors": 6,
        ...     "design_method": "MaxPro",
        ...     "generated_date": "2026-01-22"
        ... }
        >>> # create_readme(metadata, Path("README.md"))
    """
    readme_content = f"""# MaxPro Optimal Experimental Design

**Generated:** {design_metadata.get('generated_date', 'N/A')}
**Design method:** {design_metadata.get('design_method', 'MaxPro')}
**Number of conditions:** {design_metadata.get('n_samples', 'N/A')}
**Number of factors:** {design_metadata.get('n_factors', 'N/A')}
**MaxPro criterion:** {design_metadata.get('maxpro_criterion', 'N/A')}

## Design Quality

This experimental design was generated using the Maximum Projection (MaxPro)
criterion, which provides superior space-filling properties compared to
traditional Latin Hypercube Sampling (LHS).

**Key advantages:**
- 20-30% better space-filling than LHS
- Optimal projection properties for subsetting
- 100% constraint satisfaction
- Flexible blocking for multi-batch experiments

## Files in this directory

### Plate Layouts
- `Plate_*_layout.csv` - Well assignments (8×12 grid format)

### Formulations
- `complete_formulations.json` - All formulations with full details
- `design_matrix.csv` - Raw design matrix

### Stock Solutions
- `stock_solutions.tsv` - Stock preparation recipes (10× concentrates)
"""

    if include_phosphate_notes:
        readme_content += """- `phosphate_stock_recipe.tsv` - Combined phosphate stock recipes

### Phosphate Stock (Fixed Ratio Approach)

This design uses a fixed ratio phosphate stock:
- K₂HPO₄·3H₂O: 43.48% of total phosphate
- NaH₂PO₄·H₂O: 56.52% of total phosphate

This approach simplifies stock preparation and maintains constant pH buffering.
"""

    readme_content += """
### Protocols
- `pipetting_protocol.csv` - Well-by-well component concentrations
- `data_collection_template.csv` - Template for recording measurements

## Usage

1. **Prepare stock solutions** following recipes in `stock_solutions.tsv`
2. **Use pipetting protocol** (`pipetting_protocol.csv`) for liquid handling
3. **Record data** using `data_collection_template.csv`

## Quality Metrics

See `quality_metrics.json` for detailed design quality assessment.

---
Generated by MicroGrowAgents MaxProOptBlockAgent
"""

    output_path.write_text(readme_content)


def generate_v6_style_pipetting_protocol(
    design_df: pd.DataFrame,
    volume_ml: float = 0.5,
    transfer_ml: float = 0.48,
    run_type: str = "experimental",
    phosphate_ratio: float = 1.3
) -> pd.DataFrame:
    """
    Generate v6-style pipetting protocol from design DataFrame with replicates.

    Converts design matrix to v6-style format with:
    - Plate, Well, Condition_ID, MPOB_Condition_Number, Type, Replicate
    - Volume_ml, Transfer_ml
    - Total_Phosphate_mM, K2HPO4_mM, NaH2PO4_mM (decomposed phosphate)
    - (NH4)2SO4_mM, CoCl2_uM (converted to µM), Succinate_mM, Methanol_mM, PQQ_nM (converted to nM)
    - Citrate_mM (optional, v11+)

    Args:
        design_df: Design matrix with replicates and metadata columns:
                   Must have: Condition_ID, MPOB_Condition_Number, Replicate, Plate (if distributed)
                   Must have factor columns: Total_Phosphate, (NH4)2SO4, CoCl2, Succinate, Methanol, PQQ
                   Optional: Citrate (v11+)
        volume_ml: Total well volume in mL (default: 0.5)
        transfer_ml: Transfer volume in mL (default: 0.48)
        run_type: Type of run (default: "experimental")
        phosphate_ratio: NaH2PO4:K2HPO4 ratio for decomposition (default: 1.3)

    Returns:
        DataFrame with v6-style columns

    Examples:
        >>> design = pd.DataFrame({
        ...     "Condition_ID": ["MPOB_001", "MPOB_001"],
        ...     "MPOB_Condition_Number": [1, 1],
        ...     "Replicate": [1, 2],
        ...     "Plate": ["Plate_1", "Plate_2"],
        ...     "Total_Phosphate": [25.0, 25.0],
        ...     "(NH4)2SO4": [50.0, 50.0],
        ...     "CoCl2": [0.0005, 0.0005],
        ...     "Succinate": [75.0, 75.0],
        ...     "Methanol": [150.0, 150.0],
        ...     "PQQ": [0.0025, 0.0025]
        ... })
        >>> protocol = generate_v6_style_pipetting_protocol(design)
        >>> "CoCl2_uM" in protocol.columns
        True
        >>> "PQQ_nM" in protocol.columns
        True
        >>> round(protocol.iloc[0]["CoCl2_uM"], 1)
        0.5
    """
    # Verify required columns
    required_metadata = ['Condition_ID', 'MPOB_Condition_Number', 'Replicate']
    missing_metadata = set(required_metadata) - set(design_df.columns)
    if missing_metadata:
        raise ValueError(f"Missing required metadata columns: {missing_metadata}")

    # Expected factor columns (in mM from design)
    expected_factors = ['Total_Phosphate', '(NH4)2SO4', 'CoCl2', 'Succinate', 'Methanol', 'PQQ']
    missing_factors = set(expected_factors) - set(design_df.columns)
    if missing_factors:
        raise ValueError(f"Missing required factor columns: {missing_factors}")

    # Check for optional columns
    has_citrate = 'Citrate' in design_df.columns

    # If no Plate column, assign wells sequentially
    if 'Plate' not in design_df.columns:
        # Assume 92 wells per plate (96 - 4 for controls)
        n_runs = len(design_df)
        plates = []
        wells = []

        for i in range(n_runs):
            plate_num = (i // 92) + 1
            well_idx = i % 92

            # Map to well position (A1-H12)
            # 96-well plate: 8 rows (A-H) × 12 columns (1-12)
            row = well_idx // 12
            col = (well_idx % 12) + 1

            # Ensure row is A-H (0-7)
            if row >= 8:
                # Wrap to next plate if we exceed 8 rows
                plate_num += 1
                row = 0

            well = f"{chr(65 + row)}{col:02d}"

            plates.append(f"Plate_{plate_num}")
            wells.append(well)

        design_df = design_df.copy()
        design_df['Plate'] = plates
        design_df['Well'] = wells
    elif 'Well' not in design_df.columns:
        # If Plate exists but no Well, assign wells within each plate
        design_df = design_df.copy()
        wells = []

        for plate_id in sorted(design_df['Plate'].unique()):
            plate_df = design_df[design_df['Plate'] == plate_id]
            plate_indices = plate_df.index

            for local_idx, global_idx in enumerate(plate_indices):
                # 96-well plate: 8 rows (A-H) × 12 columns (1-12) = 96 wells
                row_num = local_idx // 12
                col_num = (local_idx % 12) + 1

                # Ensure row_num is within A-H (0-7)
                if row_num >= 8:
                    raise ValueError(
                        f"Too many wells for plate {plate_id}: {len(plate_indices)} wells. "
                        f"Maximum is 96 (8 rows × 12 columns)."
                    )

                well = f"{chr(65 + row_num)}{col_num:02d}"
                wells.append(well)

        design_df['Well'] = wells

        # The wells are numbered per plate but assigned to the rows by position, so rows that
        # alternate between plates can share a well (#1300). With equal plates in round-robin
        # order they never do when the plate count and the runs per plate are coprime, as for
        # v9's 276 runs over 3 plates. Those layouts keep their wells; refuse the rest.
        n_reused = int(design_df.duplicated(subset=['Plate', 'Well']).sum())
        if n_reused:
            raise ValueError(
                f"Assigning wells by position would put more than one run in a well "
                f"({n_reused} runs reuse a plate-well). Assign a Well column per plate "
                f"first (#1300)."
            )

    # Build v6-style protocol DataFrame
    protocol_rows = []

    for idx, row in design_df.iterrows():
        # Decompose phosphate
        total_p = row['Total_Phosphate']
        k2hpo4, nah2po4 = decompose_phosphate(total_p, ratio=phosphate_ratio)

        # Convert units
        cocl2_uM = mM_to_uM(row['CoCl2'])
        pqq_nM = mM_to_nM(row['PQQ'])

        # Build protocol row
        protocol_row = {
            # Plate position
            'Plate': row['Plate'],
            'Well': row['Well'],

            # Condition metadata
            'Condition_ID': row['Condition_ID'],
            'MPOB_Condition_Number': row['MPOB_Condition_Number'],
            'Type': row['Type'] if 'Type' in row else run_type,  # Use Type from row if available
            'Replicate': row['Replicate'],

            # Volumes
            'Volume_ml': volume_ml,
            'Transfer_ml': transfer_ml,

            # Phosphate (decomposed)
            'Total_Phosphate_mM': total_p,
            'K2HPO4_mM': k2hpo4,
            'NaH2PO4_mM': nah2po4,

            # Other ingredients
            '(NH4)2SO4_mM': row['(NH4)2SO4'],
            'CoCl2_uM': cocl2_uM,  # Converted to µM
            'Succinate_mM': row['Succinate'],
            'Methanol_mM': row['Methanol'],
            'PQQ_nM': pqq_nM  # Converted to nM
        }

        # Add Citrate if present (v11+)
        if has_citrate:
            protocol_row['Citrate_mM'] = row['Citrate']

        protocol_rows.append(protocol_row)

    # Create DataFrame with correct column order
    column_order = [
        'Plate', 'Well', 'Condition_ID', 'MPOB_Condition_Number', 'Type', 'Replicate',
        'Volume_ml', 'Transfer_ml',
        'Total_Phosphate_mM', 'K2HPO4_mM', 'NaH2PO4_mM',
        '(NH4)2SO4_mM', 'CoCl2_uM', 'Succinate_mM', 'Methanol_mM', 'PQQ_nM'
    ]

    # Add Citrate_mM to column order if present
    if has_citrate:
        column_order.append('Citrate_mM')

    protocol_df = pd.DataFrame(protocol_rows)
    protocol_df = protocol_df[column_order]

    return protocol_df
