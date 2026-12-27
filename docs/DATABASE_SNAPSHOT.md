# Frozen database snapshot

The publication snapshot for #1021 copies the reviewed production state into a new
DuckDB file. It does not rebuild the graph or annotations. The source fingerprint
is `6e174600d34ef15c68f7c8ef68ec6e7eb3f661ff606dddae77967edb9707c763`;
the publication commands refuse any other source bytes. Use the locked DuckDB
1.4.3 environment.

## Not part of the public release

The frozen database is not distributed with the public release of this repository
(owner decision of 2026-11-24, [#1779](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1779)). It is not a file of the data
deposit, and the public copy of this repository carries a placeholder in place of its
download location (#1602). There, `just download` cannot fetch it, and `just verify-db`
fails while no database file exists. The rest of this page describes the snapshot and
how it is obtained in the development repository, through the project's shared drive.

What a reader of the public release has instead:

- the result files of the Det-MD ablation, which was computed from the database, are
  deposit members, together with the provenance records of how they were made; its
  `RESULTS.json` ships as a masked copy, which the deposit's views record maps to its
  original;
- the KG-Microbe node and edge tables are deposit members under
  `data/raw/kg_microbe_core/`: those of 2026-01-24 (`historical/`, `ent:kg_microbe_0124`),
  the documented lineage of the database's partially loaded graph, and those of
  2026-01-31; so are the embedding files;
- `just build-db` builds a new database from raw inputs. It is not this snapshot: the
  frozen graph is a partial load with internal additions (see "Included content"), so
  a rebuild does not reproduce it. Whether a build from the released inputs alone
  completes has not been tested.

## Download and adoption

[The download manifest](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/download.yaml) selects the published snapshot: a
3,645,386,752-byte file (about 3.4 GiB) with SHA256
`673248c026312efbf9442d72d9fcc4223d420c795a5eb42bbdb8698077282805`
(Drive ID `withheld-1602-32-not-public`, published 2026-10-07). It
carries the seventeen distributed sheet tabs. Earlier prebuilt files remain
available at their original Drive IDs, recorded beside the entry in the
manifest and in [Publication history](#publication-history). Authenticated and
anonymous readback matched the snapshot's recorded bytes.

`just download` installs it only when no database or WAL occupies the processed
destination. Otherwise, it retains the existing files and leaves the new
download in `data/raw/`. To adopt it, follow the
[database backup procedure](GETTING_STARTED.md#option-b-manual-download).
Keep the backup: the snapshot does not carry a collaborator's local additions.
After installation, `just verify-db` must pass all eleven required-table checks.

**Upgrading from an earlier prebuilt.** The downloader skips files that already
exist, so `just download` can reuse an earlier file in `data/raw/`. Before
adoption, the setup adapter checks the downloaded file's SHA256 against
the `sha256` field beside its URL in `download.yaml` (#1234). A stale cached
download is refused and retained. Move `data/raw/microgrow.duckdb` aside, then
rerun `just download` to fetch the selected snapshot; do not edit the pin to
accept the cache. This identity check applies when installing the download.
Existing databases and WALs remain untouched, including locally modified ones.
`just verify-db` checks populated tables and does not establish snapshot identity.
When publishing a later snapshot, update its URL and SHA256 together after
verifying the published bytes.

## Included content

Seventeen tables retain every source row: `chemical_properties`,
`gapmind_pathway_steps`, `gapmind_results`, `genome_annotations`, `genome_metadata`,
`ingredient_effects`, `ingredients`, `kegg_cofactor_pathways`, `kg_edges`,
`kg_hierarchies`, `kg_nodes`, `kg_predicate_index`, `media`, `media_ingredients`,
`mediadive_media`, `organism_media` and `organisms`.

The frozen graph retains 1,509,463 nodes and 5,173,205 edges. Its documented
partial-load lineage is `ent:kg_microbe_0124`, with internal additions and
unresolved residual rows; it is not an exact copy of either raw archive. The
[load-loss record](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/gaps/kg_edges_production_load_loss.yaml) and
[the final #435 resolution](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/435#issuecomment-5520395259)
own that attribution. What the partial load changes in the Det-MD baseline's outputs is in
[the comparison of 2026-12-23](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/reproduction/det_md_on_complete_kg_load_2026-12-23.json):
one arm's entry counts are lower than a complete load gives, and its selected factors are the same.
The currently downloadable `ent:kg_microbe_0131` raw
archive has members byte-identical to release 20260120 (#448 records its release-report
comparison); that archive identity does not establish a production reload.
No file from the current KG-Microbe checkout supplies this snapshot.

The snapshot also copies the `sheet_tables` and `sheet_data` rows for seventeen
BER-CMM "Data for AI" sheet tabs. Sixteen are the tracked TSVs under
[the preregistration evidence directory](https://github.com/CultureBotAI/MicroGrowAgents-dev/tree/a3b18b2/provenance/prereg/evidence_v1/sheets).
The seventeenth is the publications tab: 93 rows of bibliographic metadata
(URL, title, journal, year, authors, download link and source note). Most rows link to a
public page: 61 doi.org, 22 PubMed, 4 PMC, 2 arXiv, 2 bioRxiv and 1 nature.com address.
One row gives a bare DOI string instead of a link, and the download column is empty in
30 rows. That frozen
evidence directory must stay byte-identical, so the publications tab is tracked
separately in [`provenance/sheets_cmm/`](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/sheets_cmm/MANIFEST.json)
with its SHA256, row count, columns and export record.
Loading the seventeen tracked TSVs with `scripts/load_sheets.py` into a scratch
database must reproduce all 1,746 production rows, including row order and cell
content; the verifier repeats that comparison. Corresponding `sheet_collections`
rows are retained if present; the approved production source has none. The build
does not fabricate collection attribution.

Publication full texts remain excluded: no publisher full text is tracked, loaded
by the fallback or copied into the snapshot. These eleven tables retain their schemas with
zero rows: `sheet_publications`, `sheet_publication_references`,
`provenance_sessions`, `provenance_events`, `provenance_tool_calls`,
`provenance_decisions`, `provenance_transformations`, `provenance_entity_links`,
`media_recommendations`, `hybrid_growth_predictions` and `grodon_predictions`.
Sequences associated with empty tables restart at one. Other sequence counters,
constraints and secondary indexes come from the source.

The previously published snapshot (2026-10-01) excluded the publications tab under the
earlier decision to keep it local (#1039; reversed on 2026-10-07, #1237). It holds the
sixteen bundle tabs (1,653 rows) and none of the publications-tab rows; production has held
the tab since 2026-08-10.
The 2026-10-07 snapshot adds the publications tab's 93 rows (see
[Publication history](#publication-history)).

## Build and verify

First obtain approval for a staging location. Check that production has no open
handles or WAL, make an APFS copy there, set the copy to mode `0444`, and verify
both hashes. Never build from the live maintainer database. The builder requires
a read-only regular source file without a WAL and refuses an existing target or
target WAL, including dangling symlinks.
The build uses a private directory beside the destination and publishes the
completed file exclusively, so a destination created concurrently is preserved.

From the repository worktree, with paths pointing into the approved staging
directory:

```bash
uv run python scripts/build_database_snapshot.py FROZEN_SOURCE NEW_SNAPSHOT SPILL_DIRECTORY
uv run python scripts/verify_database_snapshot.py FROZEN_SOURCE NEW_SNAPSHOT SPILL_DIRECTORY
uv run python scripts/scan_database_snapshot_residue.py NEW_SNAPSHOT
uv run python scripts/verify_db_tables.py --database NEW_SNAPSHOT
```

The builder copies schema into a new file before inserting only approved rows.
It rejects unreviewed table names, extra schemas, user views and macros. Never
substitute a production copy with tables dropped: excluded data can remain in
free blocks.

Verification attaches both databases read-only, checks catalog parity, compares
exact row multisets in both directions, checks all seventeen sheet tabs and empty
tables, and evaluates the frozen graph/annotation invariants. It loads the
seventeen tracked TSVs into a scratch database under the spill directory and
requires production's exact sheet rows, row order and cells. It also checks
sequence behavior and compares index lookups with scans. The byte scan rejects
known publication full-text and runtime markers, which publications-tab titles,
DOIs and URLs do not contain; this supplements the construction and
SQL checks and is not a general proof that arbitrary private bytes are absent.

Run the genome integration tests only against a separate writable copy in a
scratch checkout. Publication additionally requires the eleven required-table
checks, fresh-clone download acceptance, and the user's separate upload and
link-sharing approvals. Upload a new Drive file, retain the previous prebuilt,
and keep the manifest unchanged until the uploaded bytes are verified. #1020's
download safeguard must land before the new manifest is published.

## Publication history

| Published | Drive ID | Bytes | SHA256 | Sheet tabs |
|---|---|---|---|---|
| 2026-10-07 (current) | `withheld-1602-32-not-public` | 3,645,386,752 | `673248c026312efbf9442d72d9fcc4223d420c795a5eb42bbdb8698077282805` | 17: the sixteen bundle tabs and the publications tab metadata (1,746 rows) |
| 2026-10-01 | `withheld-1602-14-not-public` | 3,643,027,456 | `bfc1101ce167e3de6343d393487ab3f66ccd074f723567597050a077ec5d94f9` | 16 (1,653 rows) |
| 2026-05-13 (original prebuilt) | `withheld-1602-03-not-public` | 2,450,796,544 | `1bcf8be0b4312e758d6e9a5eb45f8b175f7d1eb969ba63e8bf28a634771aef84` | none |

Every file stays on the shared drive under its own ID; none was replaced in place. A
direct Drive API check on 2026-10-07 found all three files untrashed under their IDs,
each with a matching size and SHA256, link-readable and with discovery off (#1235).

The 2026-10-07 file was built with the current builder from the same approved frozen
source (SHA256 `6e174600d34ef15c68f7c8ef68ec6e7eb3f661ff606dddae77967edb9707c763`)
in an approved staging directory. Checks on it before publication:
- `verify_database_snapshot.py`: 216 checks passed, 0 failed. That includes the tracked-TSV load, which reproduced all 1,746 production sheet rows.
- The digest of those production rows is recorded in `provenance/sheets_cmm/MANIFEST.json`. CI compares the fallback load from the tracked TSVs against it, so loader drift is caught without the production database (#1236).
- `scan_database_snapshot_residue.py`: every marker found 0 times.
- `verify_db_tables.py`: all eleven required tables populated.

After upload, Drive's size, MD5 and SHA256 matched the local file, and an anonymous
download matched its SHA256.

**Fresh-clone acceptance (2026-10-08 UTC, #1235).** A fresh clone of the publishing branch ran
the documented steps, and the installed database's SHA256 matched
`673248c026312efbf9442d72d9fcc4223d420c795a5eb42bbdb8698077282805`:
- `just install`;
- an unmodified `just download`, which fetched all ten manifest files and installed the
  database into `data/processed/`;
- `just verify-db`, with all eleven required tables populated.
