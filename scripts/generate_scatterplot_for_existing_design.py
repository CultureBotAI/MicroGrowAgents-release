#!/usr/bin/env python3
"""
Generate scatterplot matrix visualization for an existing design.

This script creates PNG and PDF scatterplot matrices from an existing design
directory. Works with any design version (v7, v8, etc.) and both MaxPro
(design_matrix_v*.csv) and LHS (complete_formulations_*.json) designs.

Usage:
    uv run python scripts/generate_scatterplot_for_existing_design.py <design_dir>

Examples:
    uv run python scripts/generate_scatterplot_for_existing_design.py data/designs/MP_latinhypercube/plate_designs_v7_maxprooptblock
    uv run python scripts/generate_scatterplot_for_existing_design.py data/designs/MP_latinhypercube/plate_designs_v8_maxprooptblock_long
    uv run python scripts/generate_scatterplot_for_existing_design.py data/designs/MP_latinhypercube/plate_designs_v7_random
"""

import sys
import json
from pathlib import Path
import pandas as pd


def load_design_from_json(json_file: Path) -> pd.DataFrame:
    """Load design matrix from complete_formulations JSON file.

    Handles two formats:
    - Old format: [{"varied_components": {...}}, ...]
    - New format: [{"Total_Phosphate": 1.0, "CoCl2": 0.001, ...}, ...]
    """
    with open(json_file, 'r') as f:
        formulations = json.load(f)

    if not formulations:
        raise ValueError("Empty formulations file")

    # Check format by examining first formulation
    first_formulation = formulations[0]

    if 'varied_components' in first_formulation:
        # Old format: nested structure with varied_components
        rows = []
        for formulation in formulations:
            row = {}
            for component, data in formulation['varied_components'].items():
                # Clean up unicode characters in component names
                clean_name = component.replace('\u2084', '4').replace('\u2082', '2').replace('\u00b7', '·').replace('\u00b6', '6')
                row[clean_name] = data['concentration']
            rows.append(row)
        return pd.DataFrame(rows)
    else:
        # New format: flat structure with concentrations as direct keys
        # Just convert to DataFrame, excluding metadata columns
        df = pd.DataFrame(formulations)
        # Remove metadata columns like 'run_id', 'block', 'condition_id'
        exclude_cols = ['run_id', 'block', 'condition_id', 'Condition_ID', 'plate_id', 'well_position']
        factor_cols = [col for col in df.columns if col not in exclude_cols]
        return df[factor_cols]


def generate_scatterplot(design_dir: Path, design_id: str = None):
    """Generate scatterplot matrix for a design directory."""
    import numpy as np  # Import early for block label handling

    # Check design directory exists
    if not design_dir.exists():
        print(f"❌ ERROR: Design directory not found: {design_dir}")
        return 1

    # Load design matrix (try multiple formats)
    design = None

    # Try 1: MaxPro CSV format (design_matrix_v*.csv - any version)
    csv_files = list(design_dir.glob("design_matrix_v*.csv"))
    if csv_files:
        csv_file = csv_files[0]
        print(f"Loading design matrix from: {csv_file.name}")
        design = pd.read_csv(csv_file)

    # Try 2: LHS JSON format (complete_formulations_*.json)
    if design is None:
        json_files = list(design_dir.glob("complete_formulations_*.json"))
        if json_files:
            json_file = json_files[0]
            print(f"Loading design matrix from: {json_file.name}")
            design = load_design_from_json(json_file)

    if design is None:
        print(f"❌ ERROR: No design data found in {design_dir}")
        print("   Looked for:")
        print("     - design_matrix_v*.csv (MaxPro format)")
        print("     - complete_formulations_*.json (LHS format)")
        return 1

    # Load candidate points if available (any version)
    candidates_files = list(design_dir.glob("candidate_points_v*.csv"))
    candidates = None
    if candidates_files:
        candidates_file = candidates_files[0]
        print(f"Loading candidate points from: {candidates_file.name}")
        candidates = pd.read_csv(candidates_file)
        print(f"Loaded {len(candidates)} candidate points")
    else:
        print("No candidate points file found (will plot selected points only)")

    # Load block assignments if available (any version)
    block_files = list(design_dir.glob("block_assignments_v*.csv"))
    block_labels = None
    if block_files:
        block_file = block_files[0]
        print(f"Loading block assignments from: {block_file.name}")
        block_df = pd.read_csv(block_file)

        # Check if this is a replicated design (more rows in block_df than design)
        if len(block_df) > len(design):
            print(f"  Detected replicated design: {len(block_df)} runs vs {len(design)} unique conditions")
            print("  Expanding design matrix to include replicates...")

            # Try to load pipetting protocol which has all runs with concentrations
            protocol_files = list(design_dir.glob("pipetting_protocol_v*.csv"))
            if protocol_files:
                protocol_file = protocol_files[0]
                print(f"  Loading full design from: {protocol_file.name}")
                protocol_df = pd.read_csv(protocol_file)

                # Filter out control wells if Type column exists
                if 'Type' in protocol_df.columns:
                    exp_mask = protocol_df['Type'] == 'experimental'
                    print(f"  Filtering to experimental runs only: {exp_mask.sum()} runs")
                    protocol_df = protocol_df[exp_mask].copy()

                # Map concentration columns back to base names for consistency
                # CoCl2_uM → CoCl2, PQQ_nM → PQQ (convert to mM)
                cols_to_drop = []
                for col in protocol_df.columns:
                    if col.endswith('_uM'):
                        base_name = col.replace('_uM', '')
                        # Convert µM to mM
                        protocol_df[base_name] = protocol_df[col] / 1000.0
                        cols_to_drop.append(col)
                    elif col.endswith('_nM'):
                        base_name = col.replace('_nM', '')
                        # Convert nM to mM
                        protocol_df[base_name] = protocol_df[col] / 1e6
                        cols_to_drop.append(col)

                # Drop the original _uM and _nM columns
                protocol_df = protocol_df.drop(columns=cols_to_drop)

                # Use expanded design with all replicates
                design = protocol_df.copy()

                # Use Plate column for block labels if available
                if 'Plate' in protocol_df.columns:
                    # Convert Plate_1, Plate_2, etc. to 0, 1, 2
                    block_labels = protocol_df['Plate'].str.replace('Plate_', '').astype(int).values - 1
                    print(f"  Using Plate assignments for coloring: {len(np.unique(block_labels))} plates")
                elif 'block' in block_df.columns:
                    # Fall back to block column
                    block_labels = block_df['block'].values[:len(protocol_df)]
            else:
                # No protocol file, try to match by replicating design matrix
                print("  WARNING: No pipetting_protocol found, block assignments may not match")
                if 'block' in block_df.columns:
                    # Use first n rows that match design length
                    block_labels = block_df['block'].values[:len(design)]
        elif 'block' in block_df.columns:
            block_labels = block_df['block'].values

    # Determine design ID from directory name if not provided
    if design_id is None:
        dir_name = design_dir.name
        # Extract design ID from directory name
        # plate_designs_v7_maxprooptblock -> v7_maxprooptblock
        # plate_designs_v7_random -> v7_random
        if dir_name.startswith('plate_designs_'):
            design_id = dir_name.replace('plate_designs_', '')
        else:
            design_id = dir_name

    print(f"Design ID: {design_id}")
    print(f"Design matrix shape: {design.shape}")
    print(f"Number of samples: {len(design)}")

    # Get factor columns (exclude metadata columns)
    metadata_cols = ['condition_id', 'block', 'Condition_ID', 'Plate', 'Well',
                     'MPOB_Condition_Number', 'Type', 'Replicate', 'Volume_ml',
                     'Transfer_ml', 'Run_ID', 'plate_id', 'well_position',
                     'K2HPO4_mM', 'NaH2PO4_mM']  # Exclude decomposed phosphate (we have Total_Phosphate_mM)
    factor_cols = [col for col in design.columns
                   if col not in metadata_cols and design[col].dtype in ['float64', 'int64']]

    print(f"Factors: {', '.join(factor_cols)}")

    # Generate scatterplot matrix
    try:
        import matplotlib
        matplotlib.use('Agg')  # Non-interactive backend
        import matplotlib.pyplot as plt
        from scipy import stats
        import numpy as np

        print("\nGenerating scatterplot matrix...")
        print(f"Selected design points: {len(design)}")
        if candidates is not None:
            print(f"Candidate points: {len(candidates)}")

        # Calculate global axis ranges for consistent scaling across subplots
        # This ensures points at same concentration appear aligned across rows/columns
        factor_ranges = {}
        for col in factor_cols:
            if candidates is not None:
                # Include both design and candidate points
                combined = pd.concat([design[col], candidates[col]])
                vmin, vmax = combined.min(), combined.max()
            else:
                vmin, vmax = design[col].min(), design[col].max()

            # Add 5% padding to avoid points at exact edges
            padding = max((vmax - vmin) * 0.05, 0.001)  # At least 0.001 units

            # For concentration factors, don't go below 0 (concentrations can't be negative)
            # This ensures y=0 is aligned across all plots
            range_min = max(0, vmin - padding)  # Don't go below 0
            range_max = vmax + padding

            factor_ranges[col] = (range_min, range_max)

        print("Factor ranges (with 5% padding):")
        for col, (vmin, vmax) in factor_ranges.items():
            print(f"  {col}: [{vmin:.3f}, {vmax:.3f}]")

        # Custom color palette: purple, orange, green
        custom_colors = ['#9467bd', '#ff7f0e', '#2ca02c']  # purple, orange, green

        # Create figure and axes manually
        n_factors = len(factor_cols)
        fig, axes = plt.subplots(n_factors, n_factors, figsize=(15, 15))

        # Determine number of blocks
        n_blocks = len(np.unique(block_labels)) if block_labels is not None else 1

        # Plot each subplot
        for i in range(n_factors):
            for j in range(n_factors):
                ax = axes[i, j] if n_factors > 1 else axes

                if i == j:
                    # Diagonal: histogram with gray base + colored plate overlays
                    if block_labels is not None:
                        # IMPORTANT: Use same bin edges for all histograms to ensure proper alignment

                        # Calculate bin edges once from all data
                        all_data = design[factor_cols[i]].values
                        counts_total, bin_edges = np.histogram(all_data, bins=20)

                        # Plot gray base showing all points
                        ax.hist(all_data, bins=bin_edges, alpha=0.5,
                               color='#d3d3d3', edgecolor='#808080', linewidth=0.5,
                               label='All plates' if i == 0 else None)

                        # Then: colored overlays for each plate (using SAME bin edges)
                        for block_idx in range(n_blocks):
                            mask = [bl == block_idx for bl in block_labels]
                            block_data = design[factor_cols[i]].values[mask]
                            ax.hist(block_data, bins=bin_edges, alpha=0.6,
                                   color=custom_colors[block_idx % len(custom_colors)],
                                   label=f"Plate {block_idx+1}" if i == 0 else None)

                        if i == 0:
                            ax.legend(loc='upper right', fontsize=8)
                    else:
                        # No blocks: just show gray histogram
                        ax.hist(design[factor_cols[i]].values, bins=20, alpha=0.7,
                               color='#d3d3d3', edgecolor='#808080', linewidth=0.5)

                    ax.set_ylabel('Count')

                else:
                    # Off-diagonal: scatterplot
                    x_factor = factor_cols[j]
                    y_factor = factor_cols[i]

                    # Plot candidates first (background, 50% opacity, gray) if available
                    if candidates is not None:
                        ax.scatter(candidates[x_factor], candidates[y_factor],
                                 alpha=0.5, s=10, c='#cccccc', edgecolor='none',
                                 label='Candidates' if (i == 1 and j == 0) else None)

                    # Plot selected points (foreground, 80% opacity, colored by block)
                    if block_labels is not None:
                        for block_idx in range(n_blocks):
                            mask = [bl == block_idx for bl in block_labels]
                            block_x = design[x_factor].values[mask]
                            block_y = design[y_factor].values[mask]

                            # Add slight jitter to avoid perfect overlap of replicates
                            # Jitter is ~0.5% of the range, different per block
                            x_range = factor_ranges[x_factor][1] - factor_ranges[x_factor][0]
                            y_range = factor_ranges[y_factor][1] - factor_ranges[y_factor][0]
                            np.random.seed(42 + block_idx)  # Reproducible jitter, different per block
                            x_jitter = np.random.normal(0, x_range * 0.005, size=len(block_x))
                            y_jitter = np.random.normal(0, y_range * 0.005, size=len(block_y))

                            # Debug output for first subplot only
                            if i == 1 and j == 0:
                                print(f"  Plotting block {block_idx}: {len(block_x)} points, color={custom_colors[block_idx % len(custom_colors)]}")

                            ax.scatter(block_x + x_jitter, block_y + y_jitter,
                                     alpha=0.8, s=30,
                                     c=custom_colors[block_idx % len(custom_colors)],
                                     edgecolor='none',
                                     label=f"Plate {block_idx+1}" if (i == 1 and j == 0) else None)
                    else:
                        # No blocks, just plot all selected points
                        ax.scatter(design[x_factor], design[y_factor],
                                 alpha=0.8, s=30, c=custom_colors[0], edgecolor='none')

                    # Calculate R² for selected points
                    x_data = design[x_factor].values
                    y_data = design[y_factor].values
                    r_value, p_value = stats.pearsonr(x_data, y_data)
                    r_squared = r_value ** 2

                    # Add R² text to upper right corner
                    ax.text(0.95, 0.95, f'R²={r_squared:.3f}',
                           transform=ax.transAxes,
                           fontsize=9,
                           verticalalignment='top',
                           horizontalalignment='right',
                           bbox=dict(boxstyle='round', facecolor='white', alpha=0.8))

                    # Add legend to first off-diagonal plot
                    if i == 1 and j == 0 and (candidates is not None or block_labels is not None):
                        ax.legend(loc='lower left', fontsize=8)

                # Apply consistent axis limits based on factor ranges
                # For histograms (diagonal), only set x-axis limits
                # For scatterplots (off-diagonal), set both x and y limits
                if i == j:
                    # Histogram: set xlim only (y-axis is count, auto-scales)
                    ax.set_xlim(factor_ranges[factor_cols[i]])
                else:
                    # Scatterplot: set both xlim and ylim
                    ax.set_xlim(factor_ranges[factor_cols[j]])
                    ax.set_ylim(factor_ranges[factor_cols[i]])

                # Set labels
                if i == n_factors - 1:
                    ax.set_xlabel(factor_cols[j])
                if j == 0:
                    ax.set_ylabel(factor_cols[i])

        # Create title
        title = f'MaxPro Design {design_id} - Factor Space Coverage'
        if candidates is not None:
            title += f'\nSelected: {len(design)} points (80% opacity) | Candidates: {len(candidates)} points (50% opacity)'
        else:
            title += f'\nSelected: {len(design)} points'

        plt.suptitle(title, fontsize=16, y=0.995)
        plt.tight_layout(rect=[0, 0, 1, 0.99])

        # Save as PNG (300 DPI)
        png_file = design_dir / f"lhs_scatterplot_matrix_{design_id}.png"
        plt.savefig(png_file, dpi=300, bbox_inches='tight')
        print(f"✓ Saved: {png_file.name}")

        # Save as PDF (vector)
        pdf_file = design_dir / f"lhs_scatterplot_matrix_{design_id}.pdf"
        plt.savefig(pdf_file, format='pdf', bbox_inches='tight')
        print(f"✓ Saved: {pdf_file.name}")

        plt.close('all')

        print("\n✅ Scatterplot matrix generated successfully!")
        print(f"   Location: {design_dir}")

        return 0

    except ImportError as e:
        print("❌ ERROR: Required packages not installed")
        print(f"   {e}")
        print("\nInstall with: uv add matplotlib seaborn")
        return 1
    except Exception as e:
        print("❌ ERROR: Failed to generate scatterplot matrix")
        print(f"   {e}")
        import traceback
        traceback.print_exc()
        return 1


def main():
    """Main entry point."""
    if len(sys.argv) < 2:
        print("Usage: uv run python scripts/generate_scatterplot_for_existing_design.py <design_dir>")
        print("\nExamples:")
        print("  uv run python scripts/generate_scatterplot_for_existing_design.py data/designs/MP_latinhypercube/plate_designs_v7_maxprooptblock")
        print("  uv run python scripts/generate_scatterplot_for_existing_design.py data/designs/MP_latinhypercube/plate_designs_v7_random")
        return 1

    design_dir = Path(sys.argv[1])

    # Optional design_id argument
    design_id = sys.argv[2] if len(sys.argv) > 2 else None

    return generate_scatterplot(design_dir, design_id)


if __name__ == "__main__":
    sys.exit(main())
