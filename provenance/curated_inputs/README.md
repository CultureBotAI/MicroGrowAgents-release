# Curated input distribution

The original [`input_data_manifest.json`](../../input_data_manifest.json) and
[`frozen_baseline.json`](../../frozen_baseline.json) remain unchanged. The separate
[`input_availability.json`](../input_availability.json) selects public originals
and records why five originals are not distributed. It does not re-pin them.

`scripts/hash_input_data.py --verify` distinguishes missing distributable files,
unavailable KEGG-derived files, a private withheld reference, and changed bytes.
Any present original with a wrong hash fails, including restricted originals.
An unexpected file matched by the original patterns also fails. If an original
is absent, the combined fingerprint is reported as not checkable; a successful
partial verification never claims the full original environment is present.

The privacy derivative is
`data/references/redacted/nd_pqq_precipitation_reference.redacted.yaml`. Its
subdirectory keeps it outside the original nonrecursive input globs. It retains
the public scientific quotation exactly and removes identifying correspondence
metadata. `redacted/redaction.json` records the original and derivative hashes
and field keys. The derivative does not substitute for the original frozen
entity or change its expected hash. Existing tracked provenance remains intact.

The reviewed local preparation command is:

```bash
uv run python scripts/redact_nd_pqq_reference.py --source /path/to/pinned-private-reference.yaml --root /path/to/isolated-worktree
```

It refuses a source that differs from the original pin and refuses existing
outputs. The resulting content must be reviewed before publication; preparing it
does not upload a file or alter sharing.

`just download-project` downloads the published `curated_inputs.tar.gz` and
installs it through `scripts/setup_collaborator.py --extract-only`. Its Drive
source and archive hash are recorded in
[`download_ber_cmm_am1.yaml`](../../download_ber_cmm_am1.yaml). The archive uses
full repository-relative member paths and stays under `data/raw/`.
The installer accepts only the exact expected regular-file members and hashes
from tracked metadata. It checks all members and existing destinations before
writing. Identical local files are retained, differing files and symlinks cause
refusal, and absent files are published without replacing a concurrent writer's
file. The downloaded archive remains available after extraction.

[`NOTICE.md`](NOTICE.md) owns per-file attribution and third-party terms.
[`ERRATA.json`](ERRATA.json) records historical wrong values and their documented
corrections; it is informational and changes no frozen input. The citation updates of
the original ingredient sheet follow the same rule. They are in
[`../deposit/ingredient_citation_updates_2026-12-04/`](../deposit/ingredient_citation_updates_2026-12-04/README.md)
and change no frozen input either. Both templates and
the privacy record are separately bound by hashes in the availability metadata.
The four KEGG-derived files and private original must also be excluded from any
later public deposit under issue 83.

The published bundle contains the restored pinned cofactor v1, the other approved
originals, the separately approved privacy derivative, its derivation record and
the notices. Link access is enabled for anonymous readers with discovery off.
The original private reference and KEGG-derived maps remain excluded.
