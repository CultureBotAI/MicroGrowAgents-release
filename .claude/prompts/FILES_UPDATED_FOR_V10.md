# Documentation Files Updated for v10

**Date:** 2026-01-28
**Reason:** Reflect v10 changes (control samples, randomized wells, excluded Ca/citrate)

---

## Files Updated

### 1. Skills Files

**File:** `.claude/skills/design-maxpro-optblock.md` (formerly `design-maxpro-optblock-revised.md`)

**Updates:**
- Changed title to "Design MaxPro OptBlock with Replicates and Controls (v10)"
- Added "Latest Version" section comparing v10 (with controls) vs v9 (without)
- Updated Usage section to reference `generate_v10_maxpro_design_long.py`
- Updated all output file names from v9 to v10
- Added `control_mapping_v10.csv` to outputs list
- Updated Example 1 to show 288 total wells (276 exp + 12 ctrl)
- Added control type explanations
- Added new section "1. Randomized Well Positions (v10)"
  - Control wells: Same 4 random positions on all plates
  - Experimental wells: Fully randomized per plate
- Added new section "3. Control Samples (v10)"
- Updated section "5. Automated Validation" to include control validation
- Fixed section numbering (1-6)

### 2. Prompt Files

**File Created:** `.claude/prompts/GENERATE_MAXPRO_OPTBLOCK_DESIGN__ME-AM1__MP_medium_v10.md`

**Source:** Copied from v9 prompt file

**Updates:**
- Global replace: v9 → v10
- Global replace: 2026-01-27 → 2026-01-28
- Updated "Design Method" to include "and Controls"
- Updated Fixed Components to exclude CaCl₂ and citrate
- Added "Excluded Components (NEW in v10)" section
- Updated "Current v10 Implementation" to mark controls as ✅ IMPLEMENTED
- Added "Randomized Well Positions (NEW in v10)" section
  - Control wells strategy explained
  - Experimental wells strategy explained
  - Benefits listed
- Updated "Distribution Strategy" to note randomized well positions
- Updated "Control Samples" section title to "(IMPLEMENTED in v10)"

**File Archived:** `.claude/prompts/ATTIC/GENERATE_MAXPRO_OPTBLOCK_DESIGN__ME-AM1__MP_medium_v9.md`
- Original v9 prompt moved to ATTIC for reference

### 3. Implementation Scripts

**Files Already Created (Previous Session):**
- `scripts/generate_v10_maxpro_design_long.py` ✅
  - Includes `generate_control_samples()` function
  - Includes `assign_randomized_wells()` function
  - Generates all 14 output files

**Files Retained:**
- `scripts/generate_v9_maxpro_design_long.py` (for reference)

### 4. Schema Files

**File:** `src/microgrowagents/schema/experimental_design_schema.yaml`

**Updates (Previous Session):**
- Added `MAXPRO_OPTBLOCK_WITH_CONTROLS` to DesignMethodEnum
- Updated `condition_id` pattern to accept `ctrl_(negative|media|positive|blank)`
- Updated `mpob_condition_number` minimum_value to 0 (for controls)
- Updated `replicate` minimum_value to 0 (for controls)

### 5. Validation Files

**File:** `src/microgrowagents/utils/schema_validation.py`

**Updates (Previous Session):**
- Modified `_validate_metadata()` to handle `n_experimental_runs` and `n_control_runs`
- Updated `_validate_design_run()` patterns for controls
- Updated `_validate_columns()` patterns for controls
- Added `MAXPRO_OPTBLOCK_WITH_CONTROLS` to valid methods

### 6. Utility Files

**File:** `src/microgrowagents/utils/pipetting_protocol.py`

**Updates (Previous Session):**
- Modified `generate_v6_style_pipetting_protocol()` to use `row['Type']` if present
- Falls back to `run_type` parameter if Type column not in DataFrame

---

## Summary of v10 Changes Documented

### Core Features
1. ✅ Control samples (4 types × 3 plates = 12 total)
2. ✅ Randomized well positions
   - Controls: Same 4 positions on all plates
   - Experimental: Random per plate
3. ✅ Excluded components (CaCl₂, citrate)
4. ✅ Schema validation for controls
5. ✅ Complete documentation

### Documentation Coverage
- ✅ Skills file updated
- ✅ v10 prompt file created
- ✅ Output files documented (14 files)
- ✅ Randomization strategy explained
- ✅ Control types explained
- ✅ Examples updated

### Files NOT Updated (Intentionally)
- v9 files retained for reference
- Old prompt files retained for historical record
- Schema supports both v9 and v10 formats

---

## Verification

Run this to verify all documentation is consistent:

```bash
# Check that v10 prompt exists
ls -l .claude/prompts/*v10.md

# Check that skills file mentions v10
grep -n "v10" .claude/skills/design-maxpro-optblock.md | head -5

# Check that control samples are documented
grep -n "ctrl_negative\|ctrl_media\|ctrl_positive\|ctrl_blank" .claude/skills/design-maxpro-optblock.md

# Check randomization is documented
grep -n "Randomized Well" .claude/skills/design-maxpro-optblock.md
```

---

**Status:** ✅ All documentation updated and consistent with v10 implementation

