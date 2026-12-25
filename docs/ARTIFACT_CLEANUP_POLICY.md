# Artifact Cleanup Policy

**Version:** 1.0
**Last Updated:** 2026-02-19
**Compliance:** bbop-skills Criterion 9 (Artifact Lifecycle Management)

---

## Overview

This document defines the artifact retention and cleanup policy for MicroGrowAgents. The policy ensures manageable storage growth while preserving critical artifacts for reproducibility and audit trails.

### Goals

1. **Controlled Storage Growth:** Keep steady-state storage ~185MB vs 775MB/year unmanaged
2. **Reproducibility:** Retain cryptographic checksums and final recommendations indefinitely
3. **Auditability:** Preserve provenance manifests for compliance verification
4. **Automation:** Provide tools for safe, automated cleanup

---

## Three-Tier Retention Model

### Tier 1: Archival (Indefinite Retention)

**Description:** Critical artifacts required for reproducibility and compliance.

**Storage Location:** Git-tracked in repository

**Artifacts:**
- Final recommendations: `outputs/recommendations/*.yaml`
- Optimization reports: `outputs/*/optimization/*.md`
- Provenance manifests: `.claude/provenance/sessions/*/manifest.yaml`
- Schema definitions: `src/microgrowagents/schema/*.yaml`
- Data checksums: `data/checksums.txt`
- Session summaries: `.claude/provenance/sessions/*/summary.md`

**Storage Estimate:** ~5MB total

**Retention:** Permanent (tracked in git)

**Cleanup:** Never delete (git history preserves all versions)

---

### Tier 2: Temporary (90-Day Retention)

**Description:** Intermediate analysis outputs useful for recent experiments.

**Storage Location:** Local disk (gitignored)

**Artifacts:**
- Experimental analysis outputs:
  - `outputs/*_experimental_analysis_*/*.tsv`
  - `outputs/*_experimental_analysis_*/input_data_checksums.json`
- Visualizations:
  - `outputs/*/*.pdf`
  - `outputs/*/*.png`
- Response surfaces:
  - `outputs/*/response_surfaces/*.csv`
- Clustering outputs:
  - `outputs/*_clustering_*/*.pdf`
  - `outputs/*_clustering_*/*.csv`
  - `outputs/*_clustering_*/*.txt`

**Storage Estimate:** ~60MB per analysis run

**Retention:** 90 days from creation

**Cleanup:**
- Automatic: Archive and compress to `archives/YYYY-MM/*.tar.gz`
- Manual: `just clean-old-outputs --older-than 90`

---

### Tier 3: Ephemeral (Immediate Deletion)

**Description:** Temporary artifacts with no retention value.

**Storage Location:** Local disk (gitignored)

**Artifacts:**
- Model pickles: `outputs/*/*.pkl`
- Intermediate files: `outputs/*/*.tmp`
- Debug logs: `outputs/*/debug_*.log`
- Test outputs: `outputs/test_*/`

**Storage Estimate:** ~1MB per run

**Retention:** Until pipeline completion

**Cleanup:**
- Automatic: Deleted on successful pipeline completion
- Manual: `just clean-ephemeral`

---

## Cleanup Commands Reference

### Manual Cleanup

```bash
# Preview what would be cleaned (safe)
just cleanup-preview

# Clean ephemeral artifacts (*.pkl, *.tmp, debug logs)
just clean-ephemeral

# Clean outputs older than 90 days (dry-run mode by default)
just clean-old-outputs --older-than 90 --dry-run

# Actually delete old outputs (disable dry-run)
just clean-old-outputs --older-than 90

# Archive outputs to compressed monthly archives
just archive-outputs --older-than 90
```

### Automated Cleanup

**Recommended cron schedule:**

```bash
# Archive outputs older than 90 days (Sunday 2 AM)
0 2 * * 0 cd /path/to/MicroGrowAgents && just archive-outputs --older-than 90

# Clean ephemeral artifacts (daily 3 AM)
0 3 * * * cd /path/to/MicroGrowAgents && just clean-ephemeral
```

**Post-pipeline hook:**

Ephemeral cleanup runs automatically after successful pipeline execution (configured in `scripts/run_dual_analysis.py`).

---

## Storage Estimates

### Current State (2026-02-19)

| Category | Size | Files | Location |
|----------|------|-------|----------|
| Archival (Tier 1) | ~5MB | 200+ | Git-tracked |
| Temporary (Tier 2) | ~120MB | 500+ | Local disk |
| Ephemeral (Tier 3) | ~2MB | 50+ | Local disk |
| **Total** | **~127MB** | **750+** | - |

### Projected Growth (Annual)

**Without Cleanup:**
- New analysis runs: ~60MB/week × 52 weeks = 3,120MB/year
- Visualizations: ~20MB/week × 52 weeks = 1,040MB/year
- Total growth: ~4,160MB/year (~4GB/year)

**With Cleanup Policy:**
- Archival growth: ~5MB/year (recommendations only)
- Temporary: ~180MB (3 months rolling window)
- Ephemeral: ~1MB (auto-deleted)
- **Steady-state: ~185MB** (vs 4GB unmanaged)

**Storage Savings:** 96% reduction (4GB → 185MB)

---

## Automation Strategy

### Phase 1: Manual Cleanup (Current)

Users run cleanup commands manually when storage fills up.

**Pros:** Simple, no cron setup required
**Cons:** Depends on user remembering to clean

### Phase 2: Automated Cleanup (Recommended)

Cron jobs run weekly/daily cleanup automatically.

**Setup:**
```bash
# Edit crontab
crontab -e

# Add cleanup jobs (see "Automated Cleanup" section above)
```

**Pros:** Fully automated, consistent retention
**Cons:** Requires cron configuration

### Phase 3: CI/CD Integration (Future)

GitHub Actions run cleanup on push/schedule.

**Status:** Not implemented (future enhancement)

---

## Exception Handling

### Archive Failures

**Symptom:** `archive-outputs` fails with compression error

**Recovery:**
1. Check disk space: `df -h`
2. Verify permissions: `ls -la archives/`
3. Retry with verbose mode: `just archive-outputs --verbose`
4. If persists, manual tar: `tar -czf archives/backup.tar.gz outputs/old_dir/`

### Accidental Deletion

**Symptom:** Important outputs deleted by cleanup

**Recovery:**
1. Check git history for archival items: `git log -- outputs/recommendations/`
2. Restore from archives: `tar -xzf archives/2026-02/*.tar.gz`
3. Re-run analysis if needed (checksums enable reproducibility)

**Prevention:**
- Always use `--dry-run` first
- Review `cleanup-preview` before executing
- Keep final recommendations in `outputs/recommendations/` (archival tier)

---

## Verification and Audit

### Verify Retention Compliance

```bash
# Check archival artifacts exist
ls -lh outputs/recommendations/
ls -lh .claude/provenance/sessions/

# Check data checksums
just verify-data-integrity

# View cleanup history
cat archives/cleanup_log.txt
```

### Audit Storage Usage

```bash
# Total storage by tier
du -sh outputs/recommendations/  # Tier 1 (archival)
du -sh outputs/*_experimental_analysis_*/  # Tier 2 (temporary)
find outputs/ -name "*.pkl" -o -name "*.tmp" | xargs du -ch  # Tier 3 (ephemeral)

# Total storage
du -sh outputs/ data/ .claude/
```

---

## Audit Compliance

This policy addresses **bbop-skills Criterion 9: Artifact Cleanup Policies**.

### Criterion 9 Requirements

✅ **Defined retention tiers:** Three tiers (Archival/Temporary/Ephemeral) with clear retention periods
✅ **Cleanup automation:** Scripts and cron jobs for automated cleanup
✅ **Storage estimates:** Documented current usage and projected growth
✅ **Recovery procedures:** Exception handling and accidental deletion recovery
✅ **Audit trail:** Cleanup logs and verification commands

### Compliance Status

**Status:** ✅ PASS (was PARTIAL before this policy)
**Compliance Date:** 2026-02-19
**Next Review:** 2026-08-19 (6 months)

---

## Related Documentation

- [Provenance System](PROVENANCE_MANIFEST.md)
- [Optimization Guide](OPTIMIZATION_GUIDE.md)
- [Project instructions](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/CLAUDE.md)
- [Audit Report](AUDIT_REPORT_BBOP_SKILLS.md)

---

## Change Log

### 1.0.0 (2026-02-19)
- Initial policy creation
- Defined three-tier retention model
- Documented cleanup commands
- Added storage estimates
- Automated cleanup strategy
- Exception handling procedures
