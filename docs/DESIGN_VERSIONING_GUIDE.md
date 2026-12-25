# Experimental Design Versioning Guide

**Purpose:** How to create new versions of experimental designs (e.g., v12, v13, etc.)

**Audience:** MicroGrowAgents developers and experimentalists

---

## Overview

Each experimental design version (v7, v8, v9, v10, v11, etc.) represents an iteration with:
- Refined concentration ranges based on experimental feedback
- New factors added or removed
- Updated constraints based on biological insights
- Improved design quality or blocking strategies

This guide explains the systematic process for creating the next version.

---

## Process for Creating v12 (or any new version)

### Phase 1: Review and Planning

#### 1.1 Analyze Previous Results

**Input:** Experimental data from previous version (e.g., v11)

```bash
# Check v11 experimental results
ls outputs/experimental_analysis/v11_*_results*.tsv

# Review growth data
uv run python -c "
import pandas as pd
df = pd.read_csv('outputs/experimental_analysis/v11_..._replicate_statistics.tsv', sep='\t')
print(df.describe())
"
```

**Questions to Ask:**
- Which factors showed strong effects on growth?
- Were any factors saturated (no effect at high/low end)?
- Were toxicity thresholds reached?
- What concentration ranges need adjustment?
- Do we need to add/remove any factors?

#### 1.2 Document Design Rationale

**Create:** `.claude/prompts/GENERATE_MAXPRO_OPTBLOCK_DESIGN__ME-AM1__MP_medium_v12.md`

**Template Structure:**
```markdown
# MaxPro OptBlock Design Generation - v12

**Organism:** *Methylorubrum extorquens* AM-1
**Medium Base:** MP medium
**Version:** v12 (YYYY-MM-DD)
**Purpose:** [Brief description of v12 objectives]

## Revision Summary (v12 vs v11)

### Key Changes

1. **[Factor Name] Range Adjustment**
   - Previous (v11): X-Y mM
   - Updated (v12): A-B mM
   - Rationale: [experimental feedback or literature evidence]
   - Impact: [expected outcome]

2. **[New/Removed Factor]**
   - [Details]

## Factor Concentration Ranges

[Table of all factors with min/max/unit]

## Design Constraints

[Osmolarity, C:N ratio, etc.]

## Expected Outputs

[List of files to generate]
```

**Example from v11:**
- See: `.claude/prompts/GENERATE_MAXPRO_OPTBLOCK_DESIGN__ME-AM1__MP_medium_v11.md`
- Documents methanol extension (500→750 mM) and citrate addition (0.5 mM)

---

### Phase 2: Create Design Script

#### 2.1 Copy Previous Version

```bash
# Copy v11 to create v12
cp scripts/generate_v11_maxpro_design_long.py scripts/generate_v12_maxpro_design_long.py
```

#### 2.2 Update Version Numbers

**Replace all instances of "v11" with "v12":**

```bash
# Automated replacement (review before committing!)
sed -i '' 's/v11/v12/g' scripts/generate_v12_maxpro_design_long.py

# Or manual search-replace in your editor
# Find: v11
# Replace: v12
```

**Key locations to update:**
- File docstring header
- Output directory paths (`OUTPUT_DIR`)
- Factor file names (`factors_v12.json`)
- All CSV/TSV/YAML output filenames
- Documentation references
- Tarball name

#### 2.3 Update Header Documentation

```python
#!/usr/bin/env python3
"""
Generate v12 MaxPro Design for M. extorquens AM-1

[Update description with v12 changes]

v12 Changes from v11:
1. [Change 1]
2. [Change 2]
3. [Change 3]

Outputs:
- Design directory: outputs/plate_designs/v12/
- Tarball: MP_latinhypercube_v12_maxprooptblock_long_YYYYMMDD.tar.gz

Author: MicroGrowAgents Team
Date: YYYY-MM-DD
"""
```

#### 2.4 Update Factor Definitions

**Modify the `factors` list:**

```python
factors = [
    {
        "name": "Total_Phosphate",
        "min": 0.5,
        "max": 50.0,  # Update if needed
        "unit": "mM",
        "description": "Total phosphate (K₂HPO₄ + NaH₂PO₄)"
    },
    {
        "name": "Methanol",
        "min": 15.0,
        "max": 750.0,  # Example: adjust based on v11 results
        "unit": "mM",
        "description": "Methanol (primary C1 carbon source)"
    },
    # Add new factors or modify existing ones
]
```

**Common Changes:**
- Adjust min/max ranges based on experimental results
- Add new factors (e.g., temperature, rare earth elements)
- Remove factors that showed no effect
- Update descriptions

#### 2.5 Update Fixed Components

```python
print("\nFixed components (not varied):")
print("  - MgSO₄·7H₂O: 1 mM")
print("  - FeSO₄·7H₂O: 0.01 mM (10 µM)")
print("  - Sodium citrate: 0.5 mM")  # Update as needed
# Add/remove fixed components
```

#### 2.6 Update Constraints

**Osmolarity Constraint:**

```python
# If adding new osmotically active ingredients
osm_constraint = OsmolarityConstraint(
    max_osmolarity=798.5,  # Adjust if needed
    factor_map={
        "Total_Phosphate": 0,
        "(NH4)2SO4": 1,
        "Succinate": 3,
        "Methanol": 4,
        # Add new factors
    },
    coefficients=[3, 3, 3, 1, ...]  # Update coefficients
)
```

**Other Constraints:**

```python
# C:N Ratio
cn_constraint = CNRatioConstraint(
    min_ratio=2.0,   # Update if needed
    max_ratio=100.0,
    carbon_factors=["Methanol", "Succinate"],
    nitrogen_factors=["(NH4)2SO4"]
)

# Add custom constraints if needed
```

#### 2.7 Update Stock Solution Recipes

If adding new ingredients:

```python
# Add to generate_stock_recipes() or similar function
new_stock = {
    "ingredient": "New_Ingredient",
    "stock_conc_mM": factor_max * 10,  # 10× stock
    "mw_g_mol": 123.45,
    "formula": "ABC"
}
```

---

### Phase 3: Test and Validate

#### 3.1 Dry Run Test

```bash
# Test the script (add --dry-run flag if available, or review code first)
uv run python scripts/generate_v12_maxpro_design_long.py
```

**Check:**
- Script runs without errors
- Correct number of files generated
- Version numbers are all v12 (no v11 remnants)
- Concentration ranges match expectations

#### 3.2 Validate Outputs

```bash
# Check design matrix
head data/designs/MP_latinhypercube/plate_designs_v12_maxprooptblock_long/design_matrix_v12.csv

# Verify concentration ranges
uv run python -c "
import pandas as pd
df = pd.read_csv('data/designs/MP_latinhypercube/plate_designs_v12_maxprooptblock_long/pipetting_protocol_v12.csv')
print('Experimental runs:', len(df[df['Type']=='experimental']))
print('\nConcentration ranges:')
for col in ['Methanol_mM', 'Succinate_mM', '(NH4)2SO4_mM']:
    exp = df[df['Type']=='experimental'][col]
    print(f'{col}: {exp.min():.2f} - {exp.max():.2f}')
"

# Check schema validation
cat data/designs/MP_latinhypercube/plate_designs_v12_maxprooptblock_long/validation_report_v12.yaml
```

**Validation Checklist:**
- [ ] All output files present (15-17 files expected)
- [ ] pipetting_protocol_v12.csv has correct number of runs
- [ ] Concentration ranges within expected bounds
- [ ] Schema validation PASS
- [ ] MaxPro criterion reasonable (>0.5)
- [ ] Osmolarity constraint satisfied for all conditions
- [ ] No v11 references in any output files

#### 3.3 Generate Visualizations

```bash
# Generate scatterplot matrix (if working)
uv run python scripts/generate_scatterplot_for_existing_design.py \
    data/designs/MP_latinhypercube/plate_designs_v12_maxprooptblock_long

# Generate concentration range plots
uv run python scripts/plot_concentration_ranges_v12.py
```

---

### Phase 4: Documentation

#### 4.1 Update README and DESIGN_CRITERIA

**Files auto-generated by script:**
- `README_v12.md`
- `DESIGN_CRITERIA_v12.md`
- `GENERATION_SUMMARY.md`

**Review and enhance:**
- Add experimental rationale
- Link to v11 results that motivated changes
- Highlight key differences from v11

#### 4.2 Create Changelog Entry

**Add to:** `data/designs/MP_latinhypercube/CHANGELOG.md` (create if doesn't exist)

```markdown
## v12 (YYYY-MM-DD)

### Changes from v11
- **Methanol range:** Adjusted to X-Y mM based on v11 toxicity data
- **New factor:** Added [Factor] to explore [objective]
- **Removed:** [Factor] showed no effect in v11

### Results from v11 that motivated v12
- Growth peaked at ~X mM methanol
- Factor Y showed saturation above Z mM
- Need to explore lower range of [Factor]

### Design Quality
- MaxPro criterion: 0.XXX
- Unique conditions: 69
- Total runs: 276

### Files
- Location: `plate_designs_v12_maxprooptblock_long/`
- Tarball: `MP_latinhypercube_v12_maxprooptblock_long_YYYYMMDD.tar.gz`
```

#### 4.3 Update Project Documentation

**Add v12 to:**
- Main README.md (if tracking design versions)
- Lab notebook or experimental plan
- Any tracking spreadsheets

---

### Phase 5: Quality Control

#### 5.1 Peer Review

**Have another team member review:**
- Factor ranges (biologically reasonable?)
- Constraint logic (correct osmolarity calculation?)
- Documentation clarity
- No copy-paste errors from v11

#### 5.2 Compare with Previous Version

```bash
# Compare factor ranges
diff \
    <(jq -S . data/designs/.../v11/factors_v11.json) \
    <(jq -S . data/designs/.../v12/factors_v12.json)

# Compare file counts
ls data/designs/.../v11/ | wc -l
ls data/designs/.../v12/ | wc -l

# Check for unintended changes
diff -r \
    data/designs/.../v11/stock_solutions_v11.tsv \
    data/designs/.../v12/stock_solutions_v12.tsv
```

#### 5.3 Archive and Commit

```bash
# Create tarball
cd data/designs/MP_latinhypercube
tar -czf ../../../MP_latinhypercube_v12_maxprooptblock_long_$(date +%Y%m%d).tar.gz \
    plate_designs_v12_maxprooptblock_long/

# Git commit
git add scripts/generate_v12_maxpro_design_long.py
git add .claude/prompts/GENERATE_MAXPRO_OPTBLOCK_DESIGN__ME-AM1__MP_medium_v12.md
git add data/designs/MP_latinhypercube/plate_designs_v12_maxprooptblock_long/
git add data/designs/MP_latinhypercube/CHANGELOG.md

git commit -m "Add v12 MaxPro design with [key changes]

- Factor ranges adjusted based on v11 experimental results
- [Specific change 1]
- [Specific change 2]
- Schema validation: PASS
- MaxPro criterion: 0.XXX"
```

---

## Common Modifications for New Versions

### Adjusting Concentration Ranges

**Based on experimental results:**

```python
# v11 showed growth saturation above 600 mM methanol
# v12: reduce max to focus on interesting range
{
    "name": "Methanol",
    "min": 15.0,
    "max": 600.0,  # Was 750.0 in v11
    "unit": "mM",
    "description": "Focusing on pre-toxicity range based on v11 data"
}
```

### Adding a New Factor

```python
# Example: Adding temperature as a factor
{
    "name": "Temperature",
    "min": 25.0,
    "max": 37.0,
    "unit": "°C",
    "description": "Incubation temperature (NEW in v12)"
}
```

**Also update:**
- Constraint filters (if temperature affects osmolarity, etc.)
- Stock solution recipes (if applicable)
- Documentation

### Removing a Factor

```python
# If Factor X showed no effect in v11, remove it
# Just delete from factors list

# Add to fixed components if still needed:
print("  - FactorX: Y mM (fixed, no effect observed in v11)")
```

### Changing Number of Conditions

```python
# Default: 69 conditions × 4 replicates = 276 runs
N_UNIQUE_CONDITIONS = 92  # Change to 92 if exploring more space
N_REPLICATES = 3          # Or reduce replicates to 3

# Adjust plate count if needed
N_PLATES = 3  # May need 4 plates if increasing total runs
```

---

## Checklist for v12 Creation

### Planning Phase
- [ ] Analyze v11 experimental results
- [ ] Identify factors to adjust/add/remove
- [ ] Document rationale in prompt file
- [ ] Get team consensus on changes

### Script Creation
- [ ] Copy v11 script to v12
- [ ] Replace all v11 → v12 references
- [ ] Update factor definitions
- [ ] Update constraints
- [ ] Update documentation strings
- [ ] Update output paths

### Testing
- [ ] Script runs without errors
- [ ] Correct number of conditions
- [ ] Concentration ranges validated
- [ ] Schema validation passes
- [ ] MaxPro quality metrics reasonable
- [ ] All output files generated

### Documentation
- [ ] README_v12.md complete
- [ ] DESIGN_CRITERIA_v12.md complete
- [ ] Changelog entry added
- [ ] Prompt file created
- [ ] Key changes highlighted

### Quality Control
- [ ] Peer review completed
- [ ] No v11 remnants in outputs
- [ ] Biologically reasonable ranges
- [ ] Tarball created
- [ ] Git commit with clear message

---

## Tips and Best Practices

### 1. Use Descriptive Version Comments

```python
# v12: Reduced methanol max based on v11 toxicity at 691 mM
"max": 600.0,  # Was 750.0 in v11
```

### 2. Keep Track of Motivation

Document WHY each change was made:
```python
# v12 Change Rationale:
# - v11 showed growth plateau at 400-600 mM methanol
# - No growth above 650 mM
# - Therefore: reduce max to 600 mM to focus sampling on active range
```

### 3. Preserve Reproducibility

Always use fixed random seeds:
```python
SEED = 42  # Keep consistent across versions unless intentionally changing
```

### 4. Version Control Everything

```bash
# Commit both script AND outputs
git add scripts/generate_v12_*
git add data/designs/.../v12/
git add .claude/prompts/*v12*
```

### 5. Test Before Running Full Experiment

```python
# Optional: Add a --test flag for smaller designs
if args.test:
    N_UNIQUE_CONDITIONS = 10  # Quick test with 10 conditions
    print("TEST MODE: Generating small design for validation")
```

---

## Example Workflow: v11 → v12

```bash
# 1. Review v11 results
uv run python scripts/analyze_v11_results.py

# 2. Create v12 prompt file
cp .claude/prompts/GENERATE_*_v11.md .claude/prompts/GENERATE_*_v12.md
# Edit with v12 changes

# 3. Create v12 script
cp scripts/generate_v11_maxpro_design_long.py scripts/generate_v12_maxpro_design_long.py
# Edit: Replace v11→v12, update factors

# 4. Generate design
uv run python scripts/generate_v12_maxpro_design_long.py

# 5. Validate
cat data/designs/.../v12/validation_report_v12.yaml
head data/designs/.../v12/pipetting_protocol_v12.csv

# 6. Create tarball
cd data/designs/MP_latinhypercube
tar -czf ../../../MP_latinhypercube_v12_maxprooptblock_long_$(date +%Y%m%d).tar.gz v12/

# 7. Commit
git add -A
git commit -m "Add v12 design: adjusted methanol range based on v11 results"
git tag v12-design
```

---

## Troubleshooting

### Issue: Script fails with "File not found"

**Cause:** Incorrect output directory path

**Fix:**
```python
# Check OUTPUT_DIR is correct
OUTPUT_DIR = INPUT_DIR / "plate_designs_v12_maxprooptblock_long"  # Not v11!
```

### Issue: Validation fails

**Cause:** Schema changes or constraint violations

**Fix:**
```bash
# Check validation report
cat validation_report_v12.yaml

# Common issues:
# - Concentration out of range → Adjust factor min/max
# - Osmolarity violation → Adjust constraint or factor ranges
# - Column name mismatch → Check new factor names match schema
```

### Issue: MaxPro criterion very low

**Cause:** Too many constraints or infeasible factor combinations

**Fix:**
```python
# Increase candidate pool size
N_CANDIDATES_MULTIPLIER = 30  # Was 20

# Or relax constraints slightly
max_osmolarity=805  # Was 798.5
```

---

## References

- MaxPro criterion: Joseph & Hung (2008) Biometrika
- Existing designs: `data/designs/MP_latinhypercube/plate_designs_v*/`
- Example scripts: `scripts/generate_v{7,8,9,10,11}_maxpro_design_long.py`
- Prompt files: `.claude/prompts/GENERATE_MAXPRO_OPTBLOCK_DESIGN__ME-AM1__MP_medium_v*.md`

---

**Last Updated:** 2026-02-11
**Maintainer:** MicroGrowAgents Team
