# File Naming Conventions Skill

## Overview
This skill defines consistent file naming conventions for the MicroGrowAgents repository, particularly for experimental designs, data files, and documentation.

## Experimental Design Files

### MaxPro vs LHS Design Naming

**IMPORTANT:** Both MaxPro and LHS designs use the **SAME** naming conventions. Do not include algorithm names in file/directory names.

**Design Type Identification:**
- Algorithm used (MaxPro, LHS) is documented in `metadata_v{N}.json` and README files
- File and directory names describe the experimental property (e.g., `_random`, `_replicated`)
- Both design types produce the same standard output file set

**Example v7 MaxPro Design:**
```
Repository root:
├── MP_latinhypercube_v7_random_20260121.tar.gz  ← Tarball at repo root
└── data/
    └── plate_designs_v7_random/                  ← Same naming as LHS
        ├── design_matrix_v7.csv
        ├── complete_formulations_v7.json
        ├── metadata_v7.json                      ← Contains "algorithm": "MaxPro"
        └── README.md                             ← Documents MaxPro approach
```

### Directory Naming
```
plate_designs_v{N}[_{DESCRIPTOR}]
```

**Pattern:**
- `v{N}`: Version number (v2, v3, v5, v7, etc.)
- `_{DESCRIPTOR}`: Optional descriptive suffix (e.g., `_random`, `_sequential`)

**Examples:**
- `plate_designs_v5` ✓ (LHS design)
- `plate_designs_v7_random` ✓ (MaxPro optimal design, fast optimization)
- `plate_designs_v7_long` ✓ (MaxPro optimal design, intensive optimization)
- `plate_designs_v7_sequential` ✓

**Important Notes:**
- Both LHS and MaxPro designs use the same naming convention
- DO NOT use algorithm-specific names like `v7_maxprooptblock` or `v7_lhs`
- The descriptor should describe the experimental property (e.g., `_random`) or optimization level (e.g., `_long`), not the algorithm
- Algorithm details documented in metadata.json, not in directory names

### Design Specification Files
```
MP_latinhypercube_list_ranges_v{N}[_{DESCRIPTOR}].txt
```

**Pattern:**
- Prefix: `MP_latinhypercube_list_ranges_`
- Version: `v{N}`
- Optional descriptor: `_{DESCRIPTOR}` (uppercase, e.g., `_CONSERVATIVE`, `_REPLICATED`)

**Examples:**
- `MP_latinhypercube_list_ranges_v5_CONSERVATIVE.txt` ✓
- `MP_latinhypercube_list_ranges_v6_REPLICATED.txt` ✓
- `MP_latinhypercube_list_ranges_v7_random.txt` ✓

### Tarball Archives
```
MP_latinhypercube_v{N}[_{descriptor}]_YYYYMMDD.tar.gz
```

**Pattern:**
- Prefix: `MP_latinhypercube_`
- Version: `v{N}`
- Optional descriptor: `_{descriptor}` (lowercase for consistency with directory names)
- Date stamp: `_YYYYMMDD` (REQUIRED for all archives)

**Location:**
- **MUST** be placed in the **top level of the repository**
- NOT inside the `plate_designs_v{N}[_{descriptor}]` directory
- NOT inside any subdirectory

**Examples:**
- `MP_latinhypercube_v5_20260121.tar.gz` ✓ (at repo root)
- `MP_latinhypercube_v7_random_20260121.tar.gz` ✓ (at repo root, MaxPro design)
- `MP_latinhypercube_v7_20260121.tar.gz` ✓

**❌ Incorrect (missing date stamp):**
- `MP_latinhypercube_v7_random.tar.gz` ✗

**❌ Incorrect (wrong location):**
- `data/plate_designs_v7_random/MP_latinhypercube_v7_random_20260121.tar.gz` ✗

### Plate Layout Files
```
Plate_{N}_v{V}[_{descriptor}]_layout.csv
```

**Pattern:**
- Prefix: `Plate_{N}_` where N is plate number (1, 2, 3, etc.)
- Version: `v{V}`
- Optional descriptor: `_{descriptor}`
- Suffix: `_layout.csv`

**Examples:**
- `Plate_1_v7_random_layout.csv` ✓
- `Plate_2_v5_layout.csv` ✓

### Pipetting Protocol Files
```
pipetting_protocol_v{N}[_{descriptor}].csv
```

**Pattern:**
- Prefix: `pipetting_protocol_`
- Version: `v{N}`
- Optional descriptor: `_{descriptor}`

**Examples:**
- `pipetting_protocol_v7_random.csv` ✓
- `pipetting_protocol_v5.csv` ✓

### Complete Formulations Files
```
complete_formulations_v{N}[_{descriptor}].json
```

**Pattern:**
- Prefix: `complete_formulations_`
- Version: `v{N}`
- Optional descriptor: `_{descriptor}`
- Format: `.json`

**Examples:**
- `complete_formulations_v7_random.json` ✓
- `complete_formulations_v5.json` ✓

## Documentation Files

### README Files
```
README[_v{N}[_{descriptor}]].md
```

**Pattern:**
- Base: `README`
- Optional version: `_v{N}`
- Optional descriptor: `_{descriptor}`

**Must include at top:**
```markdown
# [Title]

**Generated:** YYYY-MM-DD HH:MM:SS
**Design ID:** v{N}[_{descriptor}]
**Status:** [Status indicator]
```

**Examples:**
- `README_v7_random.md` with `**Generated:** 2026-01-21 19:04:00` ✓
- `README.md` (for general/non-versioned content) ✓

### Design Criteria Files
```
DESIGN_CRITERIA_v{N}[_{descriptor}].md
```

**Pattern:**
- Prefix: `DESIGN_CRITERIA_`
- Version: `v{N}`
- Optional descriptor: `_{descriptor}`

**Must include at top:**
```markdown
# [Title]

**Design ID:** v{N}[_{descriptor}]
**Date:** YYYY-MM-DD
**Generated:** YYYY-MM-DD HH:MM:SS (optional but preferred)
```

**Examples:**
- `DESIGN_CRITERIA_v7_random.md` ✓
- `DESIGN_CRITERIA_v5.md` ✓

### Summary/Report Files
```
{TYPE}_SUMMARY_v{N}[_{DESCRIPTOR}].md
{TYPE}_REPORT_v{N}[_{DESCRIPTOR}].md
```

**Pattern:**
- Type: `CONCENTRATION`, `DELIVERY`, `VALIDATION`, etc. (UPPERCASE)
- Separator: `_SUMMARY_` or `_REPORT_`
- Version: `v{N}`
- Optional descriptor: `_{DESCRIPTOR}` (UPPERCASE)

**Examples:**
- `CONCENTRATION_SUMMARY_v7.md` ✓
- `VALIDATION_REPORT_v5.md` ✓
- `DELIVERY_SUMMARY_v7.md` ✓

## Stock Solution Files

### Stock Recipe Files
```
{component}_stock_recipe.tsv
```

**Pattern:**
- Component name (lowercase, underscores for spaces)
- Suffix: `_stock_recipe.tsv`

**Examples:**
- `phosphate_stock_recipe.tsv` ✓
- `other_stock_solutions.tsv` ✓
- `fixed_components.tsv` ✓

## Mapping Files

### Condition Mapping Files
```
selected_conditions_v{N}[_{descriptor}].csv
replicate_mapping_v{N}[_{descriptor}].csv
```

**Examples:**
- `selected_conditions_v7_random.csv` ✓
- `replicate_mapping_v7_random.csv` ✓

## Metadata Files

### Randomization Summary
```
randomization_summary[_v{N}].json
```

**Examples:**
- `randomization_summary.json` ✓
- `randomization_summary_v7_random.json` ✓

## Date and Timestamp Formats

### Date Format
```
YYYY-MM-DD
```
**Example:** `2026-01-21` ✓

### Timestamp Format (with time)
```
YYYY-MM-DD HH:MM:SS
```
**Example:** `2026-01-21 19:04:00` ✓

### Date Stamp in Filenames
```
YYYYMMDD
```
**Example:** `20260121` ✓ (no separators in filenames)

## Documentation Header Requirements

### All Documentation Files Must Include:

```markdown
# [Title]

**Design ID:** v{N}[_{descriptor}]  (if versioned)
**Generated:** YYYY-MM-DD HH:MM:SS  (REQUIRED - use creation timestamp)
**Date:** YYYY-MM-DD  (optional, for display)
**Status:** [Status]  (if applicable)
```

### Generation Timestamp Rules:
1. **REQUIRED** for all README files
2. **REQUIRED** for all design criteria files
3. **REQUIRED** for all validation/summary reports
4. Use the actual file creation timestamp
5. Format: `YYYY-MM-DD HH:MM:SS` (24-hour time)

**Example:**
```markdown
# LHS Design v7_random - Randomized Replicates

**Design ID:** v7_random
**Generated:** 2026-01-21 19:04:00
**Status:** ✅ Complete and Ready for Use
```

## Version Numbering

### Version Format
- Major versions: `v1`, `v2`, `v3`, etc.
- No minor versions in design names (use descriptors instead)
- Descriptors are lowercase in filenames: `_random`, `_sequential`
- Descriptors are UPPERCASE in specification files: `_CONSERVATIVE`, `_REPLICATED`

### Version History Tracking
All specification files must include a VERSION HISTORY section at the end:

```
# VERSION HISTORY
# v1: Initial design (8 varied components)
# v2: Fixed methanol, added Fe/Zn variation (226 conditions)
# v3: Phosphate stock constraint (124 conditions, 8 varied)
# v4: No citrate, expanded ranges (133 conditions, 6 varied)
# v5: Conservative ranges (133 conditions, 6 varied, cost-effective)
# v6: Initial replicated design (133 conditions, 6 plates) - revised
# v7: Space-filling subset (69 conditions, 4 reps, 3 plates, sequential)
# v7_random: Fully randomized v7 (69 conditions, 4 reps, randomized) ⭐ CURRENT
```

## Standard Output File Set for Experimental Designs

Every completed experimental design (LHS or MaxPro) MUST include the following files (v7 standard):

### Required Files (18-19 total)

**Visualizations (2 files):**
1. `lhs_scatterplot_matrix_v{N}[_{descriptor}].png` (300 DPI)
2. `lhs_scatterplot_matrix_v{N}[_{descriptor}].pdf` (vector)

**Documentation (3-4 files):**
3. `README_v{N}[_{descriptor}].md` (with `**Generated:**` timestamp)
4. `DESIGN_CRITERIA_v{N}[_{descriptor}].md` (with `**Generated:**` timestamp)
5. `CONCENTRATION_SUMMARY_v{N}[_{descriptor}].md` (with `**Generated:**` timestamp)
6. `DELIVERY_SUMMARY_v{N}[_{descriptor}].md` (with `**Generated:**` timestamp)

**Plate Layouts (3 files):**
7-9. `Plate_{1-3}_v{N}[_{descriptor}]_layout.csv`

**Protocols (3 files):**
10. `pipetting_protocol_v{N}[_{descriptor}].csv`
11. `transfer_protocol_v{N}[_{descriptor}].csv`
12. `phosphate_stock_recipe.tsv`

**Stock Solutions (2 files):**
13. `fixed_components.tsv`
14. `other_stock_solutions.tsv`

**Data Files (3-4 files):**
15. `complete_formulations_v{N}[_{descriptor}].json`
16. `replicate_mapping_v{N}[_{descriptor}].csv`
17. `selected_conditions_v{N}[_{descriptor}].csv`
18. `randomization_summary.json` (ONLY for randomized designs like v7_random)

**Specification (1 file - outside plate_designs directory):**
19. `MP_latinhypercube_list_ranges_v{N}[_{descriptor}].txt`

### File Generation Checklist

When creating a new design version (LHS or MaxPro):

- [ ] All 18-19 files generated (see list above)
- [ ] Scatterplot matrix created (PNG + PDF)
- [ ] All 4 documentation files have `**Generated:** YYYY-MM-DD HH:MM:SS` headers
- [ ] Transfer protocol includes 0.5 ml stamping instructions
- [ ] Pipetting protocol includes all wells (experimental + control)
- [ ] CONCENTRATION_SUMMARY shows statistics for all 6 varied components
- [ ] DELIVERY_SUMMARY lists all files and design specifications
- [ ] Randomization_summary.json present IF design is randomized
- [ ] All files follow naming convention patterns
- [ ] Tarball includes date stamp (`_YYYYMMDD.tar.gz`)
- [ ] Version history updated in specification file

## Consistency Checklist

Before finalizing any design output:

- [ ] All files follow the naming convention patterns
- [ ] Tarball includes date stamp (`_YYYYMMDD.tar.gz`)
- [ ] README includes `**Generated:** YYYY-MM-DD HH:MM:SS`
- [ ] DESIGN_CRITERIA includes `**Generated:** YYYY-MM-DD HH:MM:SS`
- [ ] CONCENTRATION_SUMMARY includes `**Generated:** YYYY-MM-DD HH:MM:SS`
- [ ] DELIVERY_SUMMARY includes `**Generated:** YYYY-MM-DD HH:MM:SS`
- [ ] All versioned files have consistent `v{N}[_{descriptor}]` format
- [ ] Version history is updated in specification file
- [ ] Status indicators present where applicable
- [ ] **File count matches standard: 18 files (or 19 with randomization_summary.json)**

## Common Mistakes to Avoid

❌ **Missing timestamp in tarball:**
- `MP_latinhypercube_v7_random.tar.gz` → Should be `MP_latinhypercube_v7_random_20260121.tar.gz`

❌ **Inconsistent date format in docs:**
- `**Date:** 2026-01-21` → Should be `**Generated:** 2026-01-21 19:04:00`

❌ **Mixed case in descriptors:**
- `plate_designs_v7_Random` → Should be `plate_designs_v7_random`

❌ **Missing version in filenames:**
- `pipetting_protocol.csv` → Should be `pipetting_protocol_v7_random.csv`

## Quick Reference: MaxPro Designs

### v7_random (Fast Optimization - 2 minutes)
```
MicroGrowAgents/                                              ← Repository root
├── MP_latinhypercube_v7_random_20260122.tar.gz              ← Tarball HERE (repo root)
└── data/designs/MP_latinhypercube/
    └── plate_designs_v7_random/                             ← Design outputs
        ├── README_v7_random.md
        ├── DESIGN_CRITERIA_v7_random.md
        ├── complete_formulations_v7_random.json
        ├── Plate_1_v7_random_layout.csv
        ├── pipetting_protocol_v7_random.csv
        ├── metadata_v7.json                                 ← Algorithm: MaxPro, 5 iterations
        └── ...
```

### v7_long (Intensive Optimization - 20 minutes)
```
MicroGrowAgents/                                              ← Repository root
├── MP_latinhypercube_v7_long_20260122.tar.gz                ← Tarball HERE (repo root)
└── data/designs/MP_latinhypercube/
    └── plate_designs_v7_long/                               ← Design outputs
        ├── README_v7_long.md
        ├── DESIGN_CRITERIA_v7_long.md
        ├── complete_formulations_v7_long.json
        ├── Plate_1_v7_long_layout.csv
        ├── pipetting_protocol_v7_long.csv
        ├── metadata_v7.json                                 ← Algorithm: MaxPro, 50 iterations
        └── ...
```

**Key Points:**
- Output directory: `data/designs/MP_latinhypercube/plate_designs_v7_{descriptor}/`
- Tarball name: `MP_latinhypercube_v7_{descriptor}_YYYYMMDD.tar.gz`
- Tarball location: Repository root (NOT inside subdirectories)
- Algorithm documented in: `metadata_v7.json` and README files
- Descriptor indicates optimization level (`_random` = fast, `_long` = intensive)
- Naming pattern: Same for LHS and MaxPro designs

## Updates and Maintenance

When creating new versions:
1. Follow the established patterns
2. Update VERSION HISTORY in specification file
3. Include generation timestamp in all documentation
4. Add date stamp to tarball archive
5. Maintain consistency across all files in the design package
6. Place tarball at repository root (not in subdirectories)
