# Private frozen originals and separate public views

The [availability policy](availability.json) records the decision to keep selected
originals private. It names each original's unchanged frozen hash and a separately
hashed view plus derivation record. Original paths and hashes in
[`frozen_baseline.json`](../../frozen_baseline.json) and
[`round2_primary_data_manifest.json`](../../round2_primary_data_manifest.json) stay
unchanged. Views live under `data/redacted/frozen/`; an installer never puts a view
at its original's path.

The views remove identifying metadata from the delivered workbook, artifact index
and design archive. The derivation record names the altered metadata fields or
coordinates and binds the original and resulting hashes. Numeric cells, formulas
and scientific payloads are retained. The independently supplied Nd-PQQ view is
governed by the existing [curated-input policy](../input_availability.json).

The [sidecar selection](round2_primary_manifest.json) obtains member hashes and
sizes from the unchanged round-2 primary manifest. It excludes the private
workbook. The [view selection](redacted_manifest.json) obtains member hashes from
the privacy policy and requires every named view and its derivation record.
Both selections pin their compressed archives separately.

In the public clean tree, the policy and the view selection are shipped without their
entries for the artifact index and its redacted view (#1759), which are not in the public
release. The view selection there names three members (two views and the derivation
record) and no longer describes the
redacted-views archive, so the installer there refuses that archive. The public tree also
withholds the archive's download location (#1602).

`scripts/setup_collaborator.py --extract-only`, also used by `just download-project`,
recognizes `round2_primary_sidecars.tar.gz` and `frozen_redacted_views.tar.gz`.
Each archive and all of its members are checked before creating destinations.
Matching files retain their bytes and modification times; differing files and
symlinks are refused. A late concurrent filesystem change can leave already
published pinned members in place. No published files are removed as rollback,
and a retry safely resumes. Nested archives and binary artifacts are installed as
opaque bytes, without executing or deserializing them.

Verify an installed round-2 delivery with:

```bash
uv run python scripts/hash_input_data.py --dataset round2-primary --verify
just verify-frozen-baseline
```

The primary-data check requires the private workbook's derivative and derivation
record, verifies their hashes, and reports the original as withheld. Its original
dataset fingerprint is not checkable when original bytes are withheld. A present
but changed original still fails, as does a missing or changed required view.

The default frozen-baseline check keeps its allowance for absent local data in
fresh development worktrees. It reports missing views explicitly and fails drift;
an exit code of zero alone does not prove delivery completeness. Distribution
acceptance separately requires every selected original, every view and the
derivation record at their recorded hashes, with no unexplained missing entity.
The original manifests must never be rewritten to accommodate private originals
or missing downloads.
