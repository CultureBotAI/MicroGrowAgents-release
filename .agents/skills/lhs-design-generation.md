# LHS Design Generation Skill

## Overview
This skill documents the process for generating new Latin Hypercube Sampling (LHS) experimental designs for *Methylorubrum extorquens* AM-1 growth experiments.

## Quick Reference

### Generate a New Design
```bash
# Using justfile recipe (recommended)
just generate-lhs-design v8 generate_lhs_plate_design_v8.py

# Or run script directly
uv run python scripts/generate_lhs_plate_design_v8.py
```

### Package a Design
```bash
just package-lhs-design v8
```

### Complete Missing Files
```bash
uv run python scripts/complete_v8_outputs.py
```

---

## Standard Design Generation Workflow

### Phase 1: Create Generation Script

Create a new generation script in `scripts/`:
```bash
scripts/generate_lhs_plate_design_v8.py
```

**Script must:**
1. Use LHS (Latin Hypercube Sampling) for space-filling design
2. Apply constraints (osmolarity < 800 mOsm, C:N ratio 2-100)
3. Generate formulations for all conditions
4. Create plate layouts (3 × 96-well plates standard)
5. Generate pipetting protocol
6. Create all required output files

**Reference scripts:**
- `scripts/generate_lhs_plate_design_v5_conservative.py` - Complete example
- `scripts/select_subset_v5_to_v7.py` - Subset selection with replication
- `scripts/create_v7_random_from_v7.py` - Randomization example

### Phase 2: Run Generation

```bash
# Method 1: Using justfile (recommended - includes validation)
just generate-lhs-design v8 generate_lhs_plate_design_v8.py

# Method 2: Direct execution
uv run python scripts/generate_lhs_plate_design_v8.py
```

**Output location:** `data/designs/MP_latinhypercube/plate_designs_v8/`

### Phase 3: Verify Standard Outputs

Check that all required files were created:

```bash
ls -1 data/designs/MP_latinhypercube/plate_designs_v8/
```

**Required files (18 minimum, 19 with randomization):**

1. `README_v8.md` ✓
2. `DESIGN_CRITERIA_v8.md` ✓
3. `CONCENTRATION_SUMMARY_v8.md` ✓
4. `DELIVERY_SUMMARY_v8.md` ✓
5. `Plate_1_v8_layout.csv` ✓
6. `Plate_2_v8_layout.csv` ✓
7. `Plate_3_v8_layout.csv` ✓
8. `pipetting_protocol_v8.csv` ✓
9. `transfer_protocol_v8.csv` ✓
10. `complete_formulations_v8.json` ✓
11. `replicate_mapping_v8.csv` ✓
12. `selected_conditions_v8.csv` ✓
13. `phosphate_stock_recipe.tsv` ✓
14. `fixed_components.tsv` ✓
15. `other_stock_solutions.tsv` ✓
16. `lhs_scatterplot_matrix_v8.png` ✓
17. `lhs_scatterplot_matrix_v8.pdf` ✓
18. `randomization_summary.json` (if randomized) ✓

### Phase 4: Complete Missing Files (if needed)

If generation script doesn't create all files, run completion script:

```bash
uv run python scripts/complete_v8_outputs.py
```

**Completion script template:**
```python
# Based on: scripts/complete_v7_random_outputs.py
# Generates:
# - transfer_protocol_v8.csv
# - CONCENTRATION_SUMMARY_v8.md
# - DELIVERY_SUMMARY_v8.md
# - lhs_scatterplot_matrix_v8.png
# - lhs_scatterplot_matrix_v8.pdf
```

### Phase 5: Update Specification File

Create or update design specification:
```
data/designs/MP_latinhypercube/MP_latinhypercube_list_ranges_v8.txt
```

**Must include:**
- Design rationale
- Component ranges
- Constraints
- Replication strategy
- VERSION HISTORY section

### Phase 6: Package Design

```bash
just package-lhs-design v8
```

**Output:** `data/designs/MP_latinhypercube/MP_latinhypercube_v8_YYYYMMDD.tar.gz`

---

## Design Types

### Sequential Replicate Design (like v7)

**Characteristics:**
- All 4 replicates of a condition on same plate
- Control wells at fixed corners (A1, A12, H1, H12)
- Simpler preparation
- Good for exploratory studies

**Example:** v7 (69 conditions × 4 replicates, sequential)

**Generation approach:**
```python
# Assign replicates sequentially
for condition in conditions:
    for replicate in range(1, 5):  # R1-R4
        assign_to_next_available_well(same_plate)
```

### Randomized Replicate Design (like v7_random)

**Characteristics:**
- Replicates randomized across all plates
- Control wells randomized per plate
- Enables variance partitioning
- Publication-quality rigor

**Example:** v7_random (69 conditions × 4 replicates, randomized)

**Generation approach:**
```python
# Randomize all replicates
all_replicates = create_all_replicates(conditions)
random.seed(42)
random.shuffle(all_replicates)
assign_to_plates(all_replicates, experimental_wells)

# Randomize controls per plate
for plate in plates:
    controls = random.sample(all_96_wells, k=4)
```

### Subset Selection Design (like v5 → v7)

**Characteristics:**
- Select optimal subset from larger design
- Preserve space-filling properties
- Maximize within plate constraint

**Algorithm:** Maximin distance selection

**Example:** v7 selected 69 from v5's 133 using maximin

---

## Common Patterns

### Pattern 1: New Full Design

**Use when:** Creating entirely new parameter space

**Steps:**
1. Define component ranges
2. Generate LHS samples (e.g., 200-300 candidates)
3. Apply constraints (osmolarity, C:N ratio)
4. Select valid subset
5. Assign to plates
6. Generate protocols

**Example scripts:**
- `generate_lhs_plate_design_v5_conservative.py`
- `generate_lhs_plate_design_v4_no_citrate.py`

### Pattern 2: Subset Selection

**Use when:** Need fewer conditions due to plate constraint

**Steps:**
1. Load existing LHS design (e.g., v5)
2. Apply maximin distance selection
3. Select target number of conditions
4. Replicate conditions (if needed)
5. Assign to plates

**Example scripts:**
- `select_subset_v5_to_v7.py`

### Pattern 3: Randomization

**Use when:** Creating randomized version of sequential design

**Steps:**
1. Load existing design with replicates
2. Shuffle all replicates across plates
3. Randomize control positions per plate
4. Generate new plate layouts
5. Update protocols

**Example scripts:**
- `create_v7_random_from_v7.py`

### Pattern 4: Refinement

**Use when:** Adjusting ranges or adding components

**Steps:**
1. Modify component ranges in specification
2. Regenerate LHS with new ranges
3. Apply same constraints
4. Maintain same condition count (if possible)

**Example progression:**
- v4 → v5: Narrowed PQQ range (0-50 µM → 0-5 µM)

---

## CLI Commands

### Justfile Commands

```bash
# Generate new design (validates output)
just generate-lhs-design VERSION SCRIPT_NAME

# Package design with date stamp
just package-lhs-design VERSION

# Test media recommendation system
just test-media-system
```

### Direct Script Execution

```bash
# Generate design
uv run python scripts/generate_lhs_plate_design_vX.py

# Complete missing outputs
uv run python scripts/complete_vX_outputs.py

# Generate scatterplot matrix only
uv run python scripts/generate_lhs_scatterplot_matrix.py

# Generate concentration summary only
uv run python scripts/generate_concentration_summary.py
```

### Verification Commands

```bash
# Count output files
ls -1 data/designs/MP_latinhypercube/plate_designs_vX/ | wc -l

# Check for required files
ls data/designs/MP_latinhypercube/plate_designs_vX/*.md

# Verify tarball contents
tar -tzf data/designs/MP_latinhypercube/MP_latinhypercube_vX_YYYYMMDD.tar.gz | wc -l

# Extract tarball
cd data/designs/MP_latinhypercube
tar -xzf MP_latinhypercube_vX_YYYYMMDD.tar.gz
```

---

## Design Version Numbering

**Version format:** `v{N}[_{descriptor}]`

**Major versions:**
- v1: Initial design
- v2: First refinement
- v3: Phosphate stock approach
- v4: Remove citrate, expand ranges
- v5: Conservative ranges (recommended baseline)
- v6: Initial replication attempt
- v7: Subset with sequential replicates (3 plates)
- v7_random: Subset with randomized replicates (3 plates)

**Descriptors (lowercase in filenames):**
- `_random`: Randomized replicates
- `_sequential`: Sequential replicates (default, can omit)
- `_conservative`: Conservative/safe ranges
- `_exploratory`: Exploratory/wide ranges

**Descriptors (UPPERCASE in specification files):**
- `_REPLICATED`: Design with replicates
- `_CONSERVATIVE`: Conservative ranges
- `_NO_CITRATE`: Citrate excluded
- `_PHOSPHATE_STOCK`: Fixed phosphate ratio approach

---

## Quality Checks

### After Generation

```bash
# 1. File count
FILE_COUNT=$(ls -1 plate_designs_vX/ | wc -l)
echo "Files: $FILE_COUNT (expected: 18-19)"

# 2. Required documentation
for file in README DESIGN_CRITERIA CONCENTRATION_SUMMARY DELIVERY_SUMMARY; do
    test -f "plate_designs_vX/${file}_vX.md" && echo "✓ ${file}" || echo "✗ ${file}"
done

# 3. Timestamp check
grep "Generated:" plate_designs_vX/README_vX.md

# 4. Plate layouts
test -f "plate_designs_vX/Plate_1_vX_layout.csv" && echo "✓ Layouts" || echo "✗ Layouts"

# 5. Protocols
test -f "plate_designs_vX/pipetting_protocol_vX.csv" && echo "✓ Protocols" || echo "✗ Protocols"

# 6. Visualizations
test -f "plate_designs_vX/lhs_scatterplot_matrix_vX.png" && echo "✓ Plots" || echo "✗ Plots"
```

### Design Quality Metrics

```python
# Check correlation matrix
import pandas as pd
import numpy as np

df = pd.read_csv('pipetting_protocol_vX.csv')
exp_df = df[df['Type'] == 'Experimental']

# Calculate correlations
components = ['Total_Phosphate_mM', 'NH4SO4_mM', 'CoCl2_uM',
              'Succinate_mM', 'Methanol_mM', 'PQQ_nM']
corr_matrix = exp_df[components].corr()

# Check for high correlations (|r| > 0.5)
high_corr = (corr_matrix.abs() > 0.5) & (corr_matrix.abs() < 1.0)
if high_corr.sum().sum() > 0:
    print("⚠️  High correlations found")
    print(corr_matrix[high_corr])
else:
    print("✓ Good space-filling (all |r| < 0.5)")
```

---

## Troubleshooting

### Issue: Missing Files

**Solution:**
```bash
# Run completion script
uv run python scripts/complete_vX_outputs.py

# Or generate missing files individually
uv run python scripts/generate_lhs_scatterplot_matrix.py vX
uv run python scripts/generate_concentration_summary.py vX
```

### Issue: Script Not Found

**Solution:**
```bash
# List available scripts
ls -1 scripts/generate_lhs*.py

# Check script naming
# Should be: generate_lhs_plate_design_vX.py
# Or: generate_lhs_plate_design_vX_descriptor.py
```

### Issue: Tarball Name Missing Date

**Solution:**
```bash
# Use justfile command (adds date automatically)
just package-lhs-design vX

# Or manually add date
DATE=$(date +"%Y%m%d")
mv MP_latinhypercube_vX.tar.gz MP_latinhypercube_vX_${DATE}.tar.gz
```

### Issue: File Count Mismatch

**Expected counts:**
- 18 files for non-randomized designs
- 19 files for randomized designs (includes randomization_summary.json)

**Check:**
```bash
ls -1 plate_designs_vX/ | wc -l
diff <(ls -1 plate_designs_v7/) <(ls -1 plate_designs_vX/)
```

---

## Best Practices

1. **Always use version numbers** in filenames and directories
2. **Include generation timestamp** in all documentation files
3. **Generate all required files** before packaging
4. **Test tarball extraction** before distribution
5. **Update VERSION HISTORY** in specification file
6. **Use consistent naming** (follow file-naming-conventions.md)
7. **Validate design quality** (check correlations, space-filling)
8. **Document design rationale** in DESIGN_CRITERIA
9. **Include example conditions** in CONCENTRATION_SUMMARY
10. **Create visualization** (scatterplot matrix)

---

## Examples

### Example 1: Create v8 with New Ranges

```bash
# 1. Create generation script
cp scripts/generate_lhs_plate_design_v5_conservative.py scripts/generate_lhs_plate_design_v8.py

# 2. Edit ranges in v8 script
# ... modify component ranges ...

# 3. Generate design
just generate-lhs-design v8 generate_lhs_plate_design_v8.py

# 4. Complete missing files if needed
uv run python scripts/complete_v8_outputs.py

# 5. Package design
just package-lhs-design v8
```

### Example 2: Create v7_sequential from v7_random

```bash
# 1. Create conversion script
cat > scripts/create_v7_sequential_from_v7_random.py << 'EOF'
# Load v7_random
# Remove randomization (group replicates on same plate)
# Update control positions to corners
# Save as v7_sequential
EOF

# 2. Run conversion
uv run python scripts/create_v7_sequential_from_v7_random.py

# 3. Package
just package-lhs-design v7_sequential
```

### Example 3: Quick Validation

```bash
# After generation, quickly validate
cd data/designs/MP_latinhypercube/plate_designs_v8

# Check file count
echo "Files: $(ls -1 | wc -l)"

# Check timestamps
grep "Generated:" *.md

# Check plate layouts exist
ls Plate_*.csv

# Check protocols exist
ls *protocol*.csv

# Check visualizations exist
ls *.png *.pdf
```

---

## References

- **File Naming Conventions:** `.claude/skills/file-naming-conventions.md`
- **v7 Standard:** `data/designs/MP_latinhypercube/plate_designs_v7/`
- **v7_random Standard:** `data/designs/MP_latinhypercube/plate_designs_v7_random/`
- **Generation Scripts:** `scripts/generate_lhs*.py`
- **Justfile Commands:** `project.justfile`
