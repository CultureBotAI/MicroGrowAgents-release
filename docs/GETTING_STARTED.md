# Getting Started with MicroGrowAgents

Guide for new collaborators to set up the repo and start working.

## Prerequisites

- **Python 3.10+** (3.11 or 3.12 recommended)
- **uv** — fast Python package manager (`pip install uv` or `brew install uv`)
- **git** (for the clone-based setup; not needed for the tarball setup)
- **just** — command runner (`brew install just` or `cargo install just`)
- ~20 GB disk space for code + data

## 1. Get the code

Two options — clone (best for development) or download a release tarball (code
only, no data). A tree unpacked from any archive has no `.git`: make it a Git checkout
first, as [described after option 1b](#after-unpacking-an-archive-make-a-git-checkout).

### Option 1a: Clone the repo (recommended for development)

```bash
git clone https://github.com/CultureBotAI/MicroGrowAgents.git
cd MicroGrowAgents
```

> **Optional external tool — GapMind / PaperBLAST.** Not a Python package (Perl +
> reference data), so it isn't managed by `uv`. It's optional — only GapMind
> pathway-analysis workflows use it; core install and tests don't need it. To
> install it, fetch the **pinned snapshot** on demand:
>
> ```bash
> just setup-gapmind   # downloads PaperBLAST at a pinned upstream commit,
>                      # extracts to external_tools/gapmind/PaperBLAST (gitignored)
> ```
>
> The pin lives in `download_gapmind.yaml` (upstream repo + commit SHA); bump the
> SHA there to update. The GapMind wrapper auto-detects the extracted directory
> (or set `GAPMIND_DIR`). GapMind also needs its reference databases at run time —
> see its upstream docs. The repo has **no** registered submodules
> (`--recurse-submodules` / `git submodule update --init` are no-ops here).

> **Other external (non-Python) tools — none required by the base wheel (#19).**
> Python capabilities are selected with extras in step 2. Three workflows also use
> external tools that Python dependency metadata cannot install:
>
> | Tool | Needed by | When absent |
> |---|---|---|
> | **R + gRodon2** (via `rpy2`) | the CUB/GrowthCodon growth-prediction agent — held back from the release (#58) | the wrapper's availability probe fails its try/except and the agent reports unavailable; nothing else touches R |
> | **Bakta** (+ its ~4 GB database) | only *re-annotating* genomes from FASTA | never needed for a fresh clone: the 57 pre-computed GFF3s ship via `bakta_annotations.tar.gz` (`just download`), and `just build-db`'s genome step loads those |
> | **GapMind / PaperBLAST** | pathway-gap analysis — held back from the release (#57) | see the pinned-snapshot block above; core install and tests don't need it |
>
> If you are not deliberately re-enabling a held-back agent (#57–#60) or
> re-annotating genomes, you can ignore all three.

> **Container option (#22).** \`docker build -t microgrowagents .\` builds the
> analysis image (Python 3.13 + uv + just, locked deps; no R/Perl — see the
> table above). Data is mounted, never baked:
>
> ```bash
> docker run --rm -it -v "$PWD/data":/workspace/data \
>     -v "$PWD/outputs":/workspace/outputs microgrowagents
> ```
>
> The image is **linux/amd64-pinned** (grape/ensmallen ships no linux-arm64
> wheel — the #232 platform constraint); Apple-silicon hosts run it under
> emulation, CI-class x86_64 hosts natively. A matching VS Code devcontainer
> lives in `.devcontainer/`.

### Option 1b: Install from a release build artifact (code only, no data)

Use this if you just want the released code without a git checkout. The
**v1.0.0 release** of the private development repository (a public copy has its own releases,
starting at `v1.3.0`, #1603) ships proper `uv build` artifacts (built from a clean tag, so
they report the correct `1.0.0` version):

- `microgrowagents-1.0.0.tar.gz` — **sdist**: full project tree (`src/`,
  `scripts/`, `docs/`, `tests/`, `justfile`, `pyproject.toml`).
- `microgrowagents-1.0.0-py3-none-any.whl` — **wheel**: importable package plus the
  equivalent `microgrowagents` and `MicroGrowAgents` command trees.

Both contain **code and docs only — no MGA data** (data lives on Google Drive;
see step 3) and no `external_tools/gapmind/PaperBLAST` contents (optional, see
the note above).

**Recommended — full project tree (gives you `just` recipes + scripts):**

```bash
# Download and unpack the v1.0.0 sdist (the repository is private, so use an
# authenticated `gh`; an unauthenticated curl of the asset URL returns 404)
gh release download v1.0.0 -R CultureBotAI/MicroGrowAgents -p 'microgrowagents-1.0.0.tar.gz'
tar -xzf microgrowagents-1.0.0.tar.gz
cd microgrowagents-1.0.0
```

Then make the tree a Git checkout, as [below](#after-unpacking-an-archive-make-a-git-checkout),
and continue with step 2. The contributor install enables the dependencies needed by all
`just` recipes; a narrower extra is sufficient for focused use.

**Library / CLI only (no project tree, no `just` recipes):**

```bash
# Download the wheel with an authenticated `gh` (private repository), then install it
gh release download v1.0.0 -R CultureBotAI/MicroGrowAgents -p '*.whl'
uv pip install ./microgrowagents-1.0.0-py3-none-any.whl
MicroGrowAgents --help
```

The lowercase `microgrowagents` executable is equivalent and is the canonical spelling in
new examples. The repository-root `run.py` is only a compatibility wrapper.

> **Building your own?** Version is derived from git tags
> (`uv-dynamic-versioning`). If you run `uv build` from a source tree with no
> `.git` (e.g. an unpacked GitHub *source* tarball), the version falls back to
> `0.0.0`. The release artifacts above avoid this because they were built from a
> clean checkout of the `v1.0.0` tag.

### After unpacking an archive: make a Git checkout

A tree unpacked from an archive has no `.git`. That includes the release build artifact
above and a release source archive, such as the copy Zenodo keeps of a GitHub release.
`just test` needs a Git checkout: some of its checks ask Git for the tracked files, and the
link check also reads the tracked `.gitignore` rules through Git. Without one, those checks
stop and say so (#1867). Make one right after unpacking, before installing anything or
downloading data:

```bash
git init -q
git -c core.autocrlf=false add --force --all
git -c user.name=reader -c user.email=reader-local -c commit.gpgsign=false \
    commit -q --no-verify -m "release archive"
```

`--force` adds the few files of the archive that match `.gitignore` patterns, so the commit
holds exactly what was unpacked. Run before `uv sync` and before any download, it cannot take
in the environment or the data. If you have already installed or downloaded into the tree,
unpack the archive again into a new directory and run these commands there first.

## 2. Install dependencies

```bash
uv sync --all-extras --group dev
```

This contributor install enables all published capabilities and the development tools.
The default wheel is intentionally smaller; choose `analysis`, `kg`, `metabolic`,
`grodon`, `documents`, `gdoc`, or `download` with `uv sync --extra <name>`. Use
`uv sync --extra full` for every runtime capability without contributor tooling, or
`uv sync --only-group docs` for a documentation-only checkout. The `grodon` extra
installs the Python interface only; R and the gRodon2 R package remain external
requirements.

## 3. Download data

The repo tracks code and docs in git but data is stored on Google Drive (~4 GB essential, ~15 GB full).

> **In the public copy of this repository** the Drive IDs of the private downloads are
> withheld (#1602): `download.yaml` and `download_ber_cmm_am1.yaml` carry
> `withheld-1602-NN-not-public` placeholders, so `just download`, `just download-project`
> and a default `setup_collaborator.py` run fail there. Use
> `uv run python scripts/setup_collaborator.py --public-only` or `just download-public`,
> and the data deposit described in [ZENODO_DEPOSIT.md](ZENODO_DEPOSIT.md). Everything
> below about `just download` applies to the development repository. The frozen database
> in particular is not part of the public release, so there `just verify-db` fails until
> a database has been built; see
> [DATABASE_SNAPSHOT.md](DATABASE_SNAPSHOT.md#not-part-of-the-public-release) for what
> the release offers instead.

### Option A: Automated setup (recommended)

```bash
uv run python scripts/setup_collaborator.py
```

This checks your environment, downloads data, builds the database, and runs a smoke test.

### Option B: Manual download

**Public data (no auth):**
```bash
just download-public
```

> **Data sharing policy — link-readable by intent (decided 2026-09-08, issue #135).**
> The manifest data files on Drive are **deliberately readable by anyone with the link**,
> with Drive **discovery off**. That is what makes `just download` work for a reviewer or
> a collaborator who is not a member of the `microgrowagents_drive` shared drive, without
> anyone having to be granted membership first. Shared-drive membership is still the
> supported path and grants everything; link access is the fallback that keeps the setup
> frictionless.
>
> **What "link-readable" does and does not mean here.** Discovery is off on every file, so
> none of them is indexed or searchable — reaching one requires knowing its
> ~33-character id. But those ids are checked into this repository, so anyone who can read
> the repo has every link. **Treat this as "unlisted", not as access control.** The repo
> is private today; if it is ever opened, this policy must be revisited before that
> happens, because the data includes unpublished experimental results.
>
> **The invariant is checked, not just written down.** `#135` found the sharing
> inconsistent under *either* reading — 20 of 23 files link-readable and 3 not, which
> breaks `just download` for a non-member no matter which policy was intended. Run:
>
> ```bash
> just audit-sharing --check      # or: python scripts/audit_manifest_sharing.py --check
> ```
>
> It exits 1 on any manifest file that is not link-readable and has no recorded exemption,
> and on any file that is link-readable *and* discoverable (which the policy does not
> permit). It never changes a permission — granting access to other people's data is an
> owner action and is deliberately not automated.
>
> **The 20/3 split is closed (2026-09-08).** The three files that were restricted —
> `kg_microbe_core_2026-01-24.tar.gz`, the v2 DeepWalk embedding, and
> `mp_medium_ingredient_properties.csv` — were opened to anyone-with-link reader,
> discovery off, to match the other twenty. `just download` now works end to end for a
> non-member, and the audit reports **23 of 23 link-readable, 0 deviations**. Two of the
> three were alternate versions of artifacts already link-readable
> (`kg_microbe_core.tar.gz` and the other DeepWalk embedding), so no new class of data was
> exposed; the split read as accumulated rather than deliberate.
>
> Every one of the twenty-three also carries a **domain** grant, so LBL-domain accounts
> could already read them before any of this. Link access widens the audience beyond that
> domain, which is the change to be aware of.
>
> A citable Zenodo deposit (#83) would eventually supersede link access as the intended
> public path.

**Full data (requires Google Drive access):**

1. **Ask to be added as a member of the `microgrowagents_drive` Google *shared drive*.**
   Contact: Marcin Joachimiak (mjoachimiak@lbl.gov). Membership grants **everything**:
   verified against the Drive API on 2026-08-10 (#18), **all 23 manifest files across
   both `download.yaml` and `download_ber_cmm_am1.yaml` now live on the shared drive**
   (`just check-drive-locations --require-shared` re-verifies this, exiting 1 on any file off the shared drive). ~~Separately, ask for
   `mediadive.tar.gz` and `ingredient_concentrations.tsv` — these two are not on the
   shared drive.~~ *(struck 2026-08-10: those two were moved onto the shared drive; the
   step below is no longer needed.)*
2. Run:
```bash
just download
```

> **Why the wording changed (2026-08-02, issue #18).** This used to say "ask the maintainer
> to share the `MicroGrowAgents-data` folder". Verified against the Drive API, that is not
> where the data is:
>
> - At the time, all 15 files in `download_ber_cmm_am1.yaml` and 6 of the 8 in `download.yaml` lived on a
>   **shared drive** named **`microgrowagents_drive`** (id `withheld-1602-01-not-public`). Shared-drive
>   files have **no per-file owner** — access is by drive *membership*, so "share the folder
>   with me" is not the request that works, and there is no "folder owner" to ask.
> - ~~The remaining **2** files in `download.yaml` are on a **personal My Drive**.~~
>   *(Resolved 2026-08-10, #18: both were moved onto the shared drive — the API audit now
>   shows **23 of 23** manifest files on `microgrowagents_drive`, so membership grants the
>   complete set and the personal-drive single point of failure is gone.)*

The `download` extra uses `kghub-downloader`, which handles Google Drive OAuth
automatically on first run. The contributor and `full` installs include it.

If a database or its `.wal` already exists, extraction keeps it and leaves the
download at `data/raw/microgrow.duckdb`. It compares SHA256 values, so equal sizes
do not imply equal content. To adopt the download, stop database writers, move
the installed database and its `.wal` together outside `data/raw/` and
`data/processed/`, and rerun `uv run python scripts/setup_collaborator.py --extract-only`.
Keep the backup; adopting the prebuilt does not preserve local additions (#1020).

**Upgrading from an earlier prebuilt download.** The downloader skips files that already
exist. If `data/raw/microgrow.duckdb` is left from an earlier `just download`, a new
`just download` keeps those old bytes, and extraction would adopt them. Do one of two things:
- move that file aside first;
- or download with `uv run downloader download.yaml --output-dir data/raw --ignore-cache`.

Before adopting, confirm that `shasum -a 256 data/raw/microgrow.duckdb` prints the SHA256
given under [Download and adoption](DATABASE_SNAPSHOT.md#download-and-adoption) (#1234).

### Option C: Direct Google Drive download

If the automated tools don't work, download the contents of the `microgrowagents_drive` shared drive manually from Google Drive and unpack into `data/`:

```
data/
├── raw/                    # KG-Microbe core, MediaDive, MP properties CSV
├── experimental/           # Plate reader results (v10, asezuran)
├── pdfs/                   # Research papers (PDF + markdown)
├── designs/                # Plate design files (v7-v15)
├── processed/models/       # SBML metabolic models
├── bakta_cmm/              # Bakta genome annotations
└── taxonomy/               # NCBI/LPSN/GTDB taxonomy
```

## 4. Use the database

`just download` installs a prebuilt database at
`data/processed/microgrow.duckdb`. Check that its required tables are populated:

```bash
just verify-db
```

The prebuilt is a [snapshot of the frozen production state](DATABASE_SNAPSHOT.md),
including seventeen sheet tabs: the sixteen tracked bundle tabs and the publications
tab metadata (93 rows). Publication full texts are excluded. All required-table checks
must pass.

**Before adopting a new download:** `just download` retains an existing database
or WAL and leaves the downloaded database in `data/raw/` (#1020). Follow the
[adoption and backup procedure](#option-b-manual-download) to replace the
installed copy deliberately. Keep the backup.

To rebuild from raw source files, first stop database writers and move
`microgrow.duckdb` and any `microgrow.duckdb.wal` together to a backup outside
`data/raw/` and `data/processed/`, then run:

```bash
just build-db
```

A rebuild creates `data/processed/microgrow.duckdb` and can exceed 4 GB. Reserve
space for the retained backup, the rebuilt database and temporary build files.
The build refuses an existing database or WAL, including a partial previous
build. Every loader writes to one private candidate in the destination directory.
The candidate must have all required tables populated and no remaining WAL before
exclusive publication at the final path. A failed stage leaves the final database
absent. Existing or concurrently created destination entries are preserved and
refused (#1023). Publication briefly reserves the final WAL path as an empty
directory, preventing ordinary file creation or truncation at that path (#1098).

Keep other database writers stopped until the build exits. The DB link and WAL
reservation are separate filesystem operations, not an atomic transaction over
both paths. Normal failures clean up the owned candidate and unchanged reservation.
A changed or unremovable reservation is retained and reported as a failure; if the
DB link already succeeded, that verified database is also retained for inspection.
A hard process termination can leave an unpublished `.microgrow-build-*` directory
or an empty WAL reservation. Inspect retained artifacts before attempting recovery.

**Keep the backup.** `just verify-db` checks only that required tables are
populated. A rebuild does not recreate the frozen KG (#435), the legacy
`mediadive_media` table, or runtime and pipeline tables, so passing verification
does not establish that the backup's content was preserved.

The raw-input build uses four chained loads plus two checks (#443): media/organism tables
(DataLoader), the KG tables (KGLoader: kg_nodes/kg_edges/kg_hierarchies —
preceded by a pin check that the two `merged-kg_*.tsv` inputs match
`kg_artifacts_manifest.json`, so the build cannot silently bind a different
graph than the manifest records), the genome tables (`scripts/load_genomes.py`:
genome_metadata + genome_annotations from the Bakta GFF3 files — the tables the
lanthanide-genes and transporter analyses query; added 2026-08-10, #437 F9,
previously undocumented), and the sheet tables (`scripts/load_sheets.py`).
An existing `data/sheets_cmm` directory takes precedence and is loaded as-is,
including when its export manifest is absent. The build never refreshes or merges
that local export. When the directory is absent, the build loads exactly the
sixteen approved TSVs under `provenance/prereg/evidence_v1/sheets` plus the
publications tab under `provenance/sheets_cmm`, verifying their `MANIFEST.json`
sizes and SHA256 pins first (#1039). Missing, changed or unapproved fallback TSVs
fail the build. The publications tab carries bibliographic metadata only; publisher
full texts and derived publication references are excluded from that fallback. A deliberate
live refresh remains the separate `just export-cmm-sheets` action.

Before publication, the candidate receives the same check as `just verify-db`: per-table
row counts, exiting 1 if any REQUIRED table is empty or missing — no more
exit-0 success over a silently partial database. The genome step looks up
organism names against a local biosample cache and falls back to live NCBI
eutils queries on cache misses (~20 s for all 57 genomes; offline it degrades
gracefully to NULL organism fields).

## 5. Verify setup

```bash
just test
```

This runs pytest, mypy type checking, and ruff formatting checks. All tests should pass.

`just test` needs a Git checkout. A tree unpacked from an archive is made one right after
unpacking, [before installing](#after-unpacking-an-archive-make-a-git-checkout) (#1867).

In a disposable checkout, `MGA_CHECKOUT_WRITE_GUARD=1 just test` also checks the
checkout before collection and after final fixture teardown. Keep `TMPDIR` and
captured test logs outside that checkout. CI enables this guard for its pytest
step. It detects net changes to file contents, symlinks, hidden and ignored paths,
and empty directories; it does not intercept writes that are fully undone before
teardown. Only Git metadata, the active Python environment, and the named
`__pycache__`, `.pytest_cache`, `.mypy_cache`, and `.ruff_cache` directories are
exempt; `data/` and `outputs/` remain covered.

## 6. Key files to read

| File | Purpose |
|---|---|
| `STATUS.md` | Current project state and metrics |
| `CLAUDE.md` | Development practices and command reference |
| `docs/AGENTS_SKILLS_TOOLS.md` | Complete reference for the agents and skills (manuscript-release count: 24 agents / 43 skills; full registry 29 / 60 incl. held-back experimental) |
| `docs/OPTIMIZATION_GUIDE.md` | How the optimization pipeline works |
| `outputs/recommendations/proposed_ranges_v15.yaml` | Current experiment design ranges |

## 7. Common workflows

### Run experimental analysis

```bash
# Dual analysis (absolute + relative) on v10 plate data
just analyze-experimental data/experimental/plate_designs_v10_maxprooptblock_long__results

# View results
ls outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis_absolute/
```

### Run tests for a specific module

```bash
uv run pytest tests/chemistry/ -v          # Chemistry tests
uv run pytest tests/test_agents/ -v        # Agent tests
```

### Generate plate designs

```bash
# Generate LHS plate design from factor ranges
just generate-lhs-design --version v15
```

### Literature-API contact address

These scripts send a contact address to literature APIs that ask for one (Unpaywall
requires it): `scripts/doi_validation/validate_failed_dois.py`,
`scripts/doi_validation/find_correct_dois.py`, `scripts/enrichment/run_enrichment_cleaned.py`,
and `download_all_pdfs_automated.py`, `download_all_csv_pdfs.py`,
`download_corrected_dois_pdfs.py`, `retry_failed_dois_with_fallbackpdf.py` and
`test_fallbackpdf_integration.py` under `scripts/pdf_downloads/`. No address is stored in
the repository (#1602): set your own, for example `export MGA_CONTACT_EMAIL=...`. Where a
script takes `--email`, that flag overrides it. Without either, they stop with an error
instead of reporting every paper as having no open-access copy.

## Data architecture

### What's in git (tracked)

- `src/` — Python source code (agents, skills, chemistry, database)
- `tests/` — Test suite
- `scripts/` — Analysis and utility scripts
- `docs/` — Documentation
- `.claude/skills/` — Claude Code skill definitions
- `data/exports/` — Reproducible result artifacts

### What's on Google Drive (downloaded)

- `data/raw/` — Primary source data (KG-Microbe, MediaDive, ingredient properties)
- `data/experimental/` — Plate reader results
- `data/pdfs/` — Research papers
- `data/designs/` — Plate design versions
- `data/processed/models/` — SBML metabolic models
- `data/taxonomy/` — Taxonomy databases

### Downloaded and generated artifacts

| Artifact | How to regenerate | Size |
|---|---|---|
| `data/processed/microgrow.duckdb` | See [database setup and backup guidance](#4-use-the-database) before downloading or rebuilding | Prebuilt: about 3.4 GiB; rebuild: can exceed 4 GB |
| `data/cache/*` | Auto-created on first API call | 2.6 GB |
| `data/embeddings/*` | Auto-created on first KG query (~30 min) | 3.2 GB |
| `data/bakta_db/` | Auto-downloaded by Bakta on first run | 4.0 GB |

## Troubleshooting

### `uv sync` fails with Python version error
Ensure Python 3.10+ is installed. CI smoke-tests the declared minimum (3.10) and
the primary development version (3.13).

### `just download` fails with auth error
You need Google Drive access. Ask to be added as a **member of the `microgrowagents_drive` shared drive** (contact: mjoachimiak@lbl.gov) — not to have a folder shared, which is a different grant and will not work. ~~If `just download` still fails on exactly `mediadive.tar.gz` or `ingredient_concentrations.tsv`, those two are on a personal My Drive and need separate access.~~ *(struck 2026-08-10, #426: both moved onto the shared drive — membership grants all 23 manifest files; run `just check-drive-locations --require-shared` to verify.)*

### Tests fail with missing data
For a fresh checkout, run `just download` to install the prebuilt database and
its distributed inputs, then `just verify-db`. All required-table checks must
pass. Some tests also require project data or local reference files;
check the named missing input before rebuilding the database. Downloads into an
existing checkout retain its database and WAL (#1020); follow the
[backup guidance](#4-use-the-database) before adopting the downloaded copy.

### DuckDB import errors
`just download` provides the prebuilt DuckDB database. If a rebuild is needed,
stop database writers, move `microgrow.duckdb` and any
`microgrow.duckdb.wal` together outside `data/raw/` and `data/processed/`, then run
`just build-db`. Keep the backup: `just verify-db` checks only populated required
tables, and a rebuild does not recreate the frozen KG (#435), legacy
`mediadive_media`, or runtime and pipeline tables.
