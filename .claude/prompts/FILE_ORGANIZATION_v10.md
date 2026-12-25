# File Organization for v10 Implementation

**Date:** 2026-01-28
**Purpose:** Clean up documentation structure by versioning files and archiving old versions

---

## Changes Made

### 1. Skills Files

**Moved to ATTIC:**
- `design-maxpro-optblock.md` → `ATTIC/design-maxpro-optblock-v1.md`
  - Original v8 implementation (no replicates, no controls)

**Renamed:**
- `design-maxpro-optblock-revised.md` → `design-maxpro-optblock.md`
  - Current v10 implementation (with controls and randomization)

**Updated:**
- `design-maxpro-optblock.md`:
  - Removed "-revised" from command examples
  - Updated version from v9 to v10
  - Updated last modified date to 2026-01-28

### 2. Prompt Files

**Moved to ATTIC:**
- `GENERATE_MAXPRO_OPTBLOCK_DESIGN__ME-AM1__MP_medium_v9.md`
  - v9 implementation (experimental only, no controls)

**Current Version:**
- `GENERATE_MAXPRO_OPTBLOCK_DESIGN__ME-AM1__MP_medium_v10.md`
  - v10 implementation (with controls and randomization)

### 3. ATTIC Documentation

**Created:**
- `.claude/skills/ATTIC/README.md` - Documents archived skills
- `.claude/prompts/ATTIC/README.md` - Documents archived prompts

**Purpose of ATTIC:**
- Historical reference for old versions
- Clear separation between current and superseded implementations
- Maintains version history without cluttering main directories

---

## File Naming Convention

**Adopted Standard:**
- Current/active files: No version suffix (e.g., `design-maxpro-optblock.md`)
- Archived files: Version suffix (e.g., `design-maxpro-optblock-v1.md`)
- Prompt files: Version in filename (e.g., `GENERATE_..._v10.md`)

**Eliminated:**
- "_revised" suffix (replaced with version numbers)
- Multiple "current" files with different names

---

## Current File Structure

```
.claude/
├── skills/
│   ├── design-maxpro-optblock.md (v10 - CURRENT)
│   └── ATTIC/
│       ├── README.md
│       └── design-maxpro-optblock-v1.md (v8 - archived)
│
└── prompts/
    ├── GENERATE_MAXPRO_OPTBLOCK_DESIGN__ME-AM1__MP_medium_v10.md (CURRENT)
    └── ATTIC/
        ├── README.md
        └── GENERATE_MAXPRO_OPTBLOCK_DESIGN__ME-AM1__MP_medium_v9.md (archived)
```

---

## Version History

| Version | Date | Features | Status |
|---------|------|----------|--------|
| v1 (v8) | 2026-01-27 | MaxPro optimal, no controls | Archived |
| v9 | 2026-01-27 | Added replicates, no controls | Archived |
| v10 | 2026-01-28 | Controls + randomization | Current |

---

## Verification

All file moves completed successfully:
- ✅ Original skills file archived as v1
- ✅ Revised skills file renamed to main
- ✅ v9 prompt moved to ATTIC
- ✅ ATTIC README files created
- ✅ No broken references
- ✅ Version information updated

---

**Status:** File organization complete
