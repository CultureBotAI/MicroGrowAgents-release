# Local deposit staging

Issue #1411 adds local, exact-byte preparation for the declared deposit candidate.
The candidate contains 76 selected files. Its metadata source commit is
`866fb21b326c75b4101b646c7ffb775b4107e0fb`. This preparation does not upload files,
change sharing, assign licences, run analyses, rebuild caches, or complete the
publication decisions under #83 and #972.

## Inputs and ownership

The helper `scripts/adhoc/stage_deposit_candidate_1411.py` reads a
candidate JSON (schema 1, or schema 2 from 2026-11-16 on) and an explicit
source-map JSON. It never searches for replacement payloads. Each candidate member specifies its repository path, deposit path,
SHA256, and byte length. Deposit paths have the form
`repository_files/<repository-path>`. Excluded originals cannot be selected.

The source map has this structure; its `files` object must name every candidate
member, including members whose bytes have not yet been acquired:

```json
{
  "schema_version": 1,
  "candidate_sha256": "<SHA256 of the exact candidate JSON bytes>",
  "files": {
    "<repository-path>": {
      "root": "<absolute source directory>",
      "relative_path": "<actual source path below that directory>",
      "source_commit": "<full source commit, or null for delivered data>",
      "ownership_evidence": "<receipt or explicit ownership record>"
    }
  }
}
```

The helper `scripts/adhoc/prepare_deposit_sources_1411.py`
can join the explicit source locations and Round-3 delivery metadata. That join
checks metadata associations. Only reading and hashing the acquired bytes verifies
payload identity. A declared source commit describes the source record and is not
an additional claim that this helper reconstructed historical execution.

Use an owned destination outside every selected source file. The destination must
be absent on the first attempt. A resumed destination must retain its matching
`.deposit-binding.json`. Sources, destination ancestors, and payload entries must
be regular files or directories as appropriate; symlinks are refused. Existing
payload files are reused only when their pinned identities match. They are never
overwritten. Receipts must use new paths outside the stage.

A missing or approval-pending acquisition, including `well_assignment.xlsx`, stays
in the declared candidate. Do not reduce the candidate to make an incomplete stage
appear complete. Predeclare the acquisition location in the immutable source map,
then acquire the authorized bytes there before selecting that member.

## Canary and resumable batches

Inspect available disk space first. The helper reserves room for the remaining
uncompressed copies and the final uncompressed archive. Use an owned parent
directory for the stage, receipts, and archive. The first canary selects the ART
recommendation CSV, the approved redacted ART index, and its shared derivation
record by their exact `repository_path` values from the candidate:

```bash
uv run python scripts/adhoc/stage_deposit_candidate_1411.py stage \
  --candidate /absolute/candidate.json \
  --source-map /absolute/source-map.json \
  --destination /absolute/owned/stage \
  --receipt /absolute/owned/canary.json \
  --select '<ART recommendation repository_path>' \
  --select '<redacted ART index repository_path>' \
  --select '<shared derivation record repository_path>'
```

Inspect that receipt and the actual disk changes before continuing. The receipt
retains the full candidate count and pending members. A successful partial batch
exits 2 with `status: incomplete`; it does not claim a complete candidate. A full
successful stage exits 0. Failures remain visible as exceptions and, once staging
has begun, a failed receipt. An exit code alone is not a completed receipt.

Resume with a new receipt and explicit remaining selections, or omit `--select`
to verify/copy every member:

```bash
uv run python scripts/adhoc/stage_deposit_candidate_1411.py stage \
  --candidate /absolute/candidate.json \
  --source-map /absolute/source-map.json \
  --destination /absolute/owned/stage \
  --receipt /absolute/owned/remaining.json \
  --resume
```

Each selected source is hashed before and after copying and checked for stable
file identity and metadata. Copies stream through newly created private scratch
files and are published exclusively. Matching existing payloads remain unchanged.
Failed or interrupted private copies remain under `.deposit-scratch`; moved paths
and competing entries are also retained for inspection. No automatic failure
cleanup removes those entries. A failure may leave verified earlier members in
place for a later explicit resume.

## Bindings and execution records

The stage binds the exact candidate JSON, source-map JSON, staging-helper bytes,
and exclusive-publication-helper bytes. Changing any of those requires a new
stage. Newly acquired files may appear at their already declared locations without
changing the map. The initial and current code commits are recorded separately.
A later code commit can resume the stage when both helper hashes are identical;
this preserves the initial execution record rather than silently rebinding it.
The CLI obtains its own checkout commit with inherited Git overrides removed.
Helper hashes also identify an implementation used before its source commit exists.

The before/after preservation fields include device, inode, mode, link count,
owner, size, modification time, and change time. Access time is excluded because
reading can update it. Receipts distinguish selected-source verification from the
full staged inventory. Complete local byte preparation leaves the candidate's
item-specific terms and attribution decisions pending.

## Deterministic archive

Only a complete stage can produce an archive:

```bash
uv run python scripts/adhoc/stage_deposit_candidate_1411.py archive \
  --candidate /absolute/candidate.json \
  --source-map /absolute/source-map.json \
  --destination /absolute/owned/stage \
  --archive-output /absolute/owned/candidate.tar \
  --receipt /absolute/owned/archive.json
```

The format is an uncompressed POSIX PAX tar containing exactly the selected regular
payload files in sorted deposit-path order. It contains no ownership file, scratch
files, symlinks, hard links, or unlisted files. Member UID, GID, and modification
time are zero; user and group names are empty; mode is `0644`. Long names may use
a PAX path header. This avoids recompressing already compressed large inputs.

The helper rechecks staged members, verifies every archive member against its pin,
and hashes the complete archive before exclusive publication. Stable metadata
binds the member proof to that checksum (#1414). It then rechecks the published
archive's members, whole-file identity, and canonical parent. Directory descriptors are
closed as each walk or archive member finishes (#1413), so archive construction
does not retain one set of descriptors for every file. The final receipt records
the archive hash, size, exact member inventory, and code/candidate bindings.

Local archive completion is not deposit readiness or authorization to publish.
The full candidate specification, notices, item-specific terms matrix, DOI scope,
and publication decisions still govern any later deposit. The manifest-sharing
checkpoint is a separate preparation check and does not establish these payloads'
licensing or scientific execution history.

## Pinned source acquisition

For an already authorized source, `scripts/adhoc/materialize_deposit_source_1411.sh`
accepts the destination, an existing owned private directory, expected SHA256, and
expected byte length. Pass the transfer URL only on standard input. The helper
suppresses ambient curl configuration and omits transfer URLs from its output.
Metadata joins identify the selected source; only the acquired bytes' exact hash
and size establish the candidate identity.

The helper opens destination ancestors and private files through held directory
descriptors, verifies the streamed bytes, and publishes exclusively. It checks the
published bytes and directory identities again before reporting success. Existing
files are refused. Successful private hard links remain as transfer evidence and
share storage with their acquired payload. Failed transfers and any entries already
published before a subsequent verification failure remain for inspection. Initial
locators are included in failure messages; a renamed directory can make a locator
stale. No cleanup unlinks a name after a separate inode check (#1415, #1416).
A nonzero exit is a failed acquisition even when a destination entry remains, and
that entry must not be represented as a verified acquisition or overwritten.

Transfers are HTTPS-only by default; `--allow-file-uri` admits a local `file://`
source and is used by tests and by the Drive acquisition below. Curl runs with URL
globbing disabled, `--max-filesize` set to the pinned byte length, connect and stall
limits, and a total `--max-time` scaled to the pinned size (#1417, #1419). A declared
oversized length is refused before transfer; curl 8.4 and later also stop an
undeclared-length response once it exceeds the limit. The final size and hash check
still governs publication.

## Round-3 Drive acquisition

`scripts/adhoc/acquire_round3_rclone_1411.py` acquires the Round-3 members listed in
the reviewed Drive join through an rclone Drive remote. Before downloading, it lists
the one authorized root folder and requires each member's live file ID, Drive path,
parent ID, MIME type, and size to match the join, and the join pin to match the
candidate. Each file is downloaded by ID into a new private directory and published
into the declared acquisition root through the materializer above, so hash, size,
and no-overwrite checks are unchanged. Batches are size-ordered and bounded with
a positive `--limit`; a batch stops at its first failure or error, existing matching
regular files with no symlinked ancestor are reported as reused, and every run that
passes argument checks claims a new receipt path before any transfer and atomically
replaces it with the finished JSON receipt (including runs that stop on an error or
interrupt; an empty claimed receipt indicates a process killed before completion).
Join paths must be normalized relative paths. Duplicate Drive paths are refused as
ambiguous, shortcuts are skipped, and ambient `RCLONE_*` overrides other than
`RCLONE_CONFIG`, `RCLONE_PASSWORD_COMMAND`, and `RCLONE_CONFIG_*` are not inherited.
Nothing is deleted, and unselected entries are never downloaded.

`scripts/adhoc/verify_full_stage_1411.py` independently re-hashes every staged
member against the candidate and reports missing, mismatched, symlinked, unlisted,
or duplicated entries and a non-empty private scratch directory. An unreadable
directory raises an error instead of being skipped.
