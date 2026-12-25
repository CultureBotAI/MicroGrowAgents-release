#!/bin/bash
# Package ONLY v7 files (no historical versions)
# Created: 2026-01-21

set -e

echo "=== Packaging LHS Design v7 (v7 files only) ==="
echo ""

# Directories
BASE_DIR="$(cd "$(dirname "$0")/.." && pwd)"
DESIGNS_DIR="$BASE_DIR/data/designs/MP_latinhypercube"
TEMP_DIR=$(mktemp -d)
PACKAGE_DIR="$TEMP_DIR/LHS_design_v7"

# Create package directory structure
mkdir -p "$PACKAGE_DIR/plate_designs_v7"
mkdir -p "$PACKAGE_DIR/scripts"
mkdir -p "$PACKAGE_DIR/provenance"

echo "📦 Copying v7 plate designs..."
cp -r "$DESIGNS_DIR/plate_designs_v7"/* "$PACKAGE_DIR/plate_designs_v7/"

echo "📋 Copying v7 design specification..."
cp "$DESIGNS_DIR/MP_latinhypercube_list_ranges_v7.txt" "$PACKAGE_DIR/"

echo "🔧 Copying v7 generation scripts..."
if [ -f "$BASE_DIR/scripts/select_subset_v5_to_v7.py" ]; then
    cp "$BASE_DIR/scripts/select_subset_v5_to_v7.py" "$PACKAGE_DIR/scripts/"
fi
if [ -f "$BASE_DIR/scripts/generate_lhs_scatterplot_matrix.py" ]; then
    cp "$BASE_DIR/scripts/generate_lhs_scatterplot_matrix.py" "$PACKAGE_DIR/scripts/"
fi
if [ -f "$BASE_DIR/scripts/generate_concentration_summary.py" ]; then
    cp "$BASE_DIR/scripts/generate_concentration_summary.py" "$PACKAGE_DIR/scripts/"
fi

echo "📝 Creating v7 provenance records..."
# Create v7 provenance
cat > "$PACKAGE_DIR/provenance/v7_creation.md" << 'EOF'
# LHS Design v7 - Creation Record

**Created:** 2026-01-21
**Source:** Corrected v6 design with proper plate requirements

## Design Specifications

- **69 unique conditions** (space-filling subset from v5's 133)
- **4 replicates per condition** = 276 experimental wells
- **3 plates** (96-well deep well plates, all at 100% capacity)
- **12 control wells total** (4 per plate at A1, A12, H1, H12)
- **288 total wells** (276 experimental + 12 control)

## Selection Method

- Maximin distance algorithm
- Preserves LHS space-filling properties
- Even coverage of 6D parameter space

## Cost Analysis

- Total cost: ~$494-538
- Cost per measurement: ~$1.79-1.95 per well
- LOWER than v5's $2.04 per well due to economy of scale

## Statistical Power

- 4 replicates enable: mean ± SD, 95% CI, ANOVA
- 80% power to detect 20% differences (10% CV)
- Outlier detection: >2 SD from mean
- Publication-ready reproducibility

## Version Evolution

- v6: Initial replicated design (133 conditions, 6 plates) - revised due to plate constraint
- v7: Optimized design (69 conditions, 3 plates) - corrected plate requirements

## Files Included

All v7-labeled files with correct design specifications.
EOF

echo "📄 Creating README..."
cat > "$PACKAGE_DIR/README.txt" << 'EOF'
# LHS Design v7 - Package Contents

Created: 2026-01-21
Organism: Methylorubrum extorquens AM-1 (SAMN31331780)

## Design Summary

- 69 unique conditions × 4 replicates = 276 experimental wells
- 3 plates (96-well deep well plates, all at 100% capacity)
- 12 control wells (4 per plate)
- Space-filling subset selected from v5's 133 conditions using maximin distance

## Package Contents

### Design Files
- MP_latinhypercube_list_ranges_v7.txt - Complete design specification
- plate_designs_v7/ - All v7 plate layouts and protocols

### Plate Layouts (CSV)
- Plate_1_v7_layout.csv - Plate 1 well assignments
- Plate_2_v7_layout.csv - Plate 2 well assignments
- Plate_3_v7_layout.csv - Plate 3 well assignments

### Protocols (CSV/TSV)
- pipetting_protocol_v7.csv - Exact concentrations for 288 wells
- transfer_protocol_v7.csv - 0.5 ml stamping to backup plates
- phosphate_stock_recipe.tsv - Combined phosphate stocks (5 levels)
- fixed_components.tsv - Fixed components (11 total)
- other_stock_solutions.tsv - Stock preparation recipes

### Data Files (JSON/CSV)
- complete_formulations_v7.json - All 276 replicated formulations
- replicate_mapping_v7.csv - Maps replicates to conditions
- selected_conditions_v7.csv - Maps 69 selected to v5 originals

### Documentation (Markdown)
- README_v7.md - Quick start guide and usage instructions
- DESIGN_CRITERIA_v7.md - Comprehensive design specification
- CONCENTRATION_SUMMARY_v7.md - Detailed concentration tables
- DELIVERY_SUMMARY_v7.md - Complete delivery documentation

### Visualizations
- lhs_scatterplot_matrix_v7.png - Pairwise interactions (300 DPI)
- lhs_scatterplot_matrix_v7.pdf - Vector version for publications

### Scripts
- select_subset_v5_to_v7.py - Generation script (maximin selection)
- generate_lhs_scatterplot_matrix.py - Visualization script
- generate_concentration_summary.py - Summary generation script

### Provenance
- provenance/v7_creation.md - Design creation record

## Quick Start

1. Extract the tarball
2. Review README_v7.md for usage instructions
3. Use pipetting_protocol_v7.csv to prepare media
4. Follow transfer_protocol_v7.csv for backup plates
5. Inoculate and monitor growth

## Cost Estimate

- Total: ~$494-538
- Per measurement: ~$1.79-1.95
- Lower unit cost than v5 ($2.04/well)

## Statistical Power

- 4 replicates enable robust inference
- 80% power to detect 20% differences
- Mean ± SD, 95% CI, ANOVA capable
- Outlier detection (>2 SD)

## Citation

MicroGrowAgents LHS Design v7: Latin Hypercube Sampling experimental design
for Methylorubrum extorquens AM-1 growth characterization.
Generated 2026-01-21. 69 unique conditions with 4 replicates across
6-dimensional nutrient space.

For questions or issues, see documentation files in plate_designs_v7/
EOF

echo ""
echo "📦 Creating tarball: LHS_design_v7_20260121.tar.gz"
cd "$TEMP_DIR"
tar -czf "$BASE_DIR/LHS_design_v7_20260121.tar.gz" LHS_design_v7/

# Cleanup
rm -rf "$TEMP_DIR"

echo ""
echo "✅ Package created successfully!"
echo ""
echo "   File: LHS_design_v7_20260121.tar.gz"
ls -lh "$BASE_DIR/LHS_design_v7_20260121.tar.gz" | awk '{print "   Size: " $5}'
echo ""
echo "To extract:"
echo "   tar -xzf LHS_design_v7_20260121.tar.gz"
