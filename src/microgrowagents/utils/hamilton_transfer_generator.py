"""Hamilton Vantage transfer instruction generator.

Generates CSV transfer instructions for Hamilton Vantage liquid handling robots
from experimental designs and stock solution definitions.

Author: MicroGrowAgents Team
Date: 2026-01-26
"""

from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd


class HamiltonTransferGenerator:
    """
    Generator for Hamilton Vantage transfer instructions.

    Creates CSV files with transfer volumes from stock solutions to destination
    plates based on experimental design matrices.

    Attributes:
        final_volume_ml: Final volume per well in mL (default: 0.5)
        stock_concentrations: Stock solution concentrations in mM
        source_plate_layout: Mapping of components to source plate positions

    Examples:
        >>> gen = HamiltonTransferGenerator()
        >>> design = pd.DataFrame({
        ...     "Methanol": [100.0, 200.0],
        ...     "Total_Phosphate": [1.0, 2.0]
        ... })
        >>> plates = [{"plate_id": "Plate_1", "layout": {
        ...     "A1": {"condition_id": "Condition_001"},
        ...     "A2": {"condition_id": "Condition_002"}
        ... }}]
        >>> instructions = gen.generate_instructions(design, plates)
        >>> len(instructions) > 0
        True
    """

    def __init__(
        self,
        final_volume_ml: float = 0.5,
        stock_concentrations: Optional[Dict[str, float]] = None,
        source_plate_layout: Optional[Dict[str, Dict[str, str]]] = None
    ):
        """
        Initialize Hamilton transfer generator.

        Args:
            final_volume_ml: Final volume per well in mL (default: 0.5)
            stock_concentrations: Stock concentrations in mM for each component
            source_plate_layout: Source plate positions for each component
        """
        self.final_volume_ml = final_volume_ml

        # Default stock concentrations (10x to 100x for varied components)
        self.stock_concentrations = stock_concentrations or {
            "Total_Phosphate": 500.0,  # 10x max (50 mM)
            "(NH4)2SO4": 1000.0,  # 10x max (100 mM)
            "CoCl2": 1.0,  # 10x max (0.1 mM)
            "Succinate": 1500.0,  # 10x max (150 mM)
            "Methanol": 5000.0,  # 10x max (500 mM)
            "PQQ": 0.05,  # 10x max (0.005 mM)
        }

        # Default source plate layout
        # s1 = Stock plate 1, s2 = Stock plate 2, etc.
        self.source_plate_layout = source_plate_layout or {
            "Total_Phosphate": {"plate": "s1", "well": "A1"},
            "(NH4)2SO4": {"plate": "s1", "well": "A2"},
            "CoCl2": {"plate": "s1", "well": "A3"},
            "Succinate": {"plate": "s1", "well": "A4"},
            "Methanol": {"plate": "s2", "well": "A1"},
            "PQQ": {"plate": "s2", "well": "A2"},
        }

    def calculate_transfer_volume(
        self,
        target_concentration: float,
        stock_concentration: float
    ) -> float:
        """
        Calculate transfer volume in µL.

        Args:
            target_concentration: Target concentration in mM
            stock_concentration: Stock concentration in mM

        Returns:
            Transfer volume in µL

        Examples:
            >>> gen = HamiltonTransferGenerator()
            >>> vol = gen.calculate_transfer_volume(100.0, 1000.0)
            >>> abs(vol - 50.0) < 0.01  # 100/1000 * 500 µL = 50 µL
            True
        """
        # V1 × C1 = V2 × C2
        # V1 = (V2 × C2) / C1
        # V2 = final_volume in µL (500 µL for 0.5 mL)
        final_volume_ul = self.final_volume_ml * 1000  # Convert mL to µL

        if stock_concentration == 0:
            return 0.0

        transfer_vol = (final_volume_ul * target_concentration) / stock_concentration
        return round(transfer_vol, 2)  # Round to 2 decimal places

    def generate_instructions(
        self,
        design: pd.DataFrame,
        plates: List[Dict[str, Any]],
        include_water: bool = True
    ) -> pd.DataFrame:
        """
        Generate Hamilton transfer instructions from design and plates.

        Args:
            design: Design matrix with component concentrations (mM)
            plates: List of plate layout dictionaries
            include_water: Whether to add water transfers to reach final volume

        Returns:
            DataFrame with columns: Source_Plate, Source_Well, Dest_Plate,
            Dest_Well, Transfer_Vol

        Examples:
            >>> gen = HamiltonTransferGenerator()
            >>> design = pd.DataFrame({"Methanol": [100.0]})
            >>> plates = [{
            ...     "plate_id": "Plate_1",
            ...     "layout": {"A1": {"condition_id": "Condition_001"}},
            ...     "controls": {}
            ... }]
            >>> instructions = gen.generate_instructions(design, plates)
            >>> "Source_Plate" in instructions.columns
            True
        """
        instructions = []

        for plate in plates:
            plate_id = plate["plate_id"]

            # Extract plate number for destination plate ID
            # e.g., "Plate_1" -> "dest_1"
            plate_num = plate_id.split("_")[-1]
            dest_plate = f"dest_{plate_num}"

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

                # Get target concentrations for this condition
                row_data = design.iloc[design_row]

                # Track total volume transferred for water calculation
                total_volume = 0.0

                # Generate transfers for each component
                for component in design.columns:
                    if component not in self.source_plate_layout:
                        continue

                    target_conc = row_data[component]
                    stock_conc = self.stock_concentrations[component]

                    # Calculate transfer volume
                    transfer_vol = self.calculate_transfer_volume(
                        target_conc, stock_conc
                    )

                    # Skip if volume is too small (< 0.5 µL)
                    if transfer_vol < 0.5:
                        continue

                    total_volume += transfer_vol

                    # Add instruction
                    source_info = self.source_plate_layout[component]
                    instructions.append({
                        "Source_Plate": source_info["plate"],
                        "Source_Well": source_info["well"],
                        "Dest_Plate": dest_plate,
                        "Dest_Well": well,
                        "Transfer_Vol": transfer_vol,
                        "Component": component,
                        "Target_Conc": target_conc,
                        "Stock_Conc": stock_conc
                    })

                # Add water transfer to reach final volume
                if include_water:
                    final_volume_ul = self.final_volume_ml * 1000
                    water_volume = final_volume_ul - total_volume

                    if water_volume > 0:
                        instructions.append({
                            "Source_Plate": "s_water",
                            "Source_Well": "none",  # Water reservoir
                            "Dest_Plate": dest_plate,
                            "Dest_Well": well,
                            "Transfer_Vol": round(water_volume, 2),
                            "Component": "Water",
                            "Target_Conc": None,
                            "Stock_Conc": None
                        })

        # Convert to DataFrame
        df = pd.DataFrame(instructions)

        # Reorder columns for output
        output_cols = [
            "Source_Plate", "Source_Well", "Dest_Plate", "Dest_Well",
            "Transfer_Vol"
        ]

        # Include optional columns if present
        optional_cols = ["Component", "Target_Conc", "Stock_Conc"]
        for col in optional_cols:
            if col in df.columns:
                output_cols.append(col)

        return df[output_cols]

    def export_to_csv(
        self,
        instructions: pd.DataFrame,
        output_file: Path,
        include_metadata: bool = True
    ) -> None:
        """
        Export transfer instructions to CSV file.

        Args:
            instructions: Transfer instructions DataFrame
            output_file: Path to output CSV file
            include_metadata: Whether to include component and concentration columns

        Examples:
            >>> import tempfile
            >>> gen = HamiltonTransferGenerator()
            >>> instructions = pd.DataFrame({
            ...     "Source_Plate": ["s1"],
            ...     "Source_Well": ["A1"],
            ...     "Dest_Plate": ["dest_1"],
            ...     "Dest_Well": ["A1"],
            ...     "Transfer_Vol": [50.0]
            ... })
            >>> with tempfile.NamedTemporaryFile(suffix='.csv', delete=False) as f:
            ...     gen.export_to_csv(instructions, Path(f.name), include_metadata=False)
        """
        output_file.parent.mkdir(parents=True, exist_ok=True)

        # Select columns for output
        if include_metadata:
            cols = [
                "Source_Plate", "Source_Well", "Dest_Plate", "Dest_Well",
                "Transfer_Vol", "Component", "Target_Conc", "Stock_Conc"
            ]
            # Only include columns that exist
            cols = [c for c in cols if c in instructions.columns]
        else:
            cols = [
                "Source_Plate", "Source_Well", "Dest_Plate", "Dest_Well",
                "Transfer_Vol"
            ]

        instructions[cols].to_csv(output_file, index=False)

    def _well_sort_key(self, well: str) -> tuple:
        """
        Generate sort key for well position.

        Args:
            well: Well position (e.g., "A1", "H12")

        Returns:
            Tuple of (row_index, column_number) for sorting

        Examples:
            >>> gen = HamiltonTransferGenerator()
            >>> gen._well_sort_key("A1")
            (0, 1)
            >>> gen._well_sort_key("H12")
            (7, 12)
        """
        row = well[0]  # Letter (A-H)
        col = int(well[1:])  # Number (1-12)
        row_index = ord(row) - ord('A')  # Convert A-H to 0-7
        return (row_index, col)


def create_hamilton_instructions(
    design: pd.DataFrame,
    plates: List[Dict[str, Any]],
    output_file: Path,
    final_volume_ml: float = 0.5,
    stock_concentrations: Optional[Dict[str, float]] = None,
    source_plate_layout: Optional[Dict[str, Dict[str, str]]] = None
) -> pd.DataFrame:
    """
    Convenience function to create and export Hamilton transfer instructions.

    Args:
        design: Design matrix with component concentrations
        plates: List of plate layout dictionaries
        output_file: Path to output CSV file
        final_volume_ml: Final volume per well in mL
        stock_concentrations: Stock concentrations in mM
        source_plate_layout: Source plate positions

    Returns:
        DataFrame with transfer instructions

    Examples:
        >>> import tempfile
        >>> design = pd.DataFrame({"Methanol": [100.0]})
        >>> plates = [{
        ...     "plate_id": "Plate_1",
        ...     "layout": {"A1": {"condition_id": "Condition_001"}},
        ...     "controls": {}
        ... }]
        >>> with tempfile.NamedTemporaryFile(suffix='.csv', delete=False) as f:
        ...     instructions = create_hamilton_instructions(
        ...         design, plates, Path(f.name)
        ...     )
        >>> len(instructions) > 0
        True
    """
    generator = HamiltonTransferGenerator(
        final_volume_ml=final_volume_ml,
        stock_concentrations=stock_concentrations,
        source_plate_layout=source_plate_layout
    )

    instructions = generator.generate_instructions(design, plates)
    generator.export_to_csv(instructions, output_file)

    return instructions
