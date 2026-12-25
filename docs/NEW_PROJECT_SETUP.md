# Setting Up MGA for a New Project / Organism

A focused, **minimal** path to get MicroGrowAgents (MGA) running for a *new
target organism* — install the code, populate only the data the agents actually
need, add your organism's genome, and run the first recommendation.

For the full collaborator setup (entire AM1/CMM dataset), see
[`GETTING_STARTED.md`](GETTING_STARTED.md). This guide is the lean version.

---

## 0. Prerequisites

- **Python 3.10+**, [`uv`](https://github.com/astral-sh/uv), [`just`](https://github.com/casey/just)
- **git** (only for the clone install)
- *(Only if you must annotate a brand-new genome yourself)* [Bakta](https://github.com/oschwengers/bakta) + its DB (~4 GB).
  If you already have a Bakta GFF3 for your organism, you can skip this.

---

## 1. Install the code

**Option A — clone (for development):**
```bash
git clone https://github.com/CultureBotAI/MicroGrowAgents-release.git
cd MicroGrowAgents-release
uv sync --all-extras --group dev
```

**Option B — release artifact (code only, no data):**
```bash
# source archive of the v1.3.0 release = full project tree, no data
curl -L -o microgrowagents-1.3.0.tar.gz https://github.com/CultureBotAI/MicroGrowAgents-release/archive/refs/tags/v1.3.0.tar.gz
tar -xzf microgrowagents-1.3.0.tar.gz && cd MicroGrowAgents-release-1.3.0
uv sync --all-extras --group dev
```
(See [`GETTING_STARTED.md`](GETTING_STARTED.md) §1 for the wheel / version notes.)

---

## 2. Populate the data directories (minimal)

MGA reads from a DuckDB database (`data/processed/microgrow.duckdb`) plus a few
reference tables. You need the **framework data** (shared knowledge, organism-
independent) once; then add **your organism** (§3).

### 2a. Public reference data (no auth)
```bash
just download-public
```
Fetches the MP medium ingredient properties + compound→ChEBI mappings into
`data/raw/`. Needed for concentration prediction. Small.

### 2b. Framework knowledge + database (needs shared-drive access)

> **In the public copy of this repository** the Drive IDs of the private downloads are
> withheld (#1602), so `just download` and `just download-project` fail there, even for
> someone with Drive access. The prebuilt database is not part of the public release. Use
> `just download-public` (2a), take the KG-Microbe tables and the embeddings from the data
> deposit described in [ZENODO_DEPOSIT.md](ZENODO_DEPOSIT.md), and build a database with
> `just build-db`. That build is not the prebuilt snapshot, and whether it completes from the
> released inputs alone has not been tested; see
> [DATABASE_SNAPSHOT.md](DATABASE_SNAPSHOT.md#not-part-of-the-public-release). The rest of
> this section applies to the development repository.

The knowledge graph, MediaDive, embeddings, precomputed genomes, and a
**prebuilt database** live on the CultureBot shared Google Drive (service
account `culturebot-data-downloader@…`). Ask the maintainer for access, then:
```bash
just download      # KG-Microbe core, MediaDive, Bakta annotations, embeddings, prebuilt microgrow.duckdb
```
This already includes a built `microgrow.duckdb`, so you can skip the build step.

**If you only pulled raw sources (no prebuilt DB), build it:**
```bash
just build-db      # loads compound mappings + MP template + KG-Microbe core + MediaDive into microgrow.duckdb
```
> ⚠️ `build-db` does **not** load genomes — that's §3.

### Minimal data checklist

| Data | Needed for | How | Size |
|---|---|---|---|
| `data/processed/microgrow.duckdb` (KG-Microbe + MediaDive + MP) | **everything** (all agents query it) | `just download` (prebuilt) **or** `just build-db` | Prebuilt: ~3.4 GiB |
| MP ingredient properties + compound mappings | concentration prediction | `just download-public` | small |
| Your organism's Bakta GFF3 (loaded into DB) | **genome-guided design** (auxotrophy, cofactor, transporter) | §3 below | small |
| Graph embeddings (`data/embeddings/`) | analogy / similarity search | `just download` | ~5.3 GB *(optional)* |
| Bakta DB (`data/bakta_db/`) | annotating new genomes yourself | Bakta auto-downloads | ~4 GB *(optional)* |
| Literature PDFs | evidence enrichment / citations | project download | varies *(optional)* |
| BER-CMM-AM1 project data | reproducing the AM1 campaign only | `just download-project` | varies *(optional)* |

**Truly minimal to recommend media for a new organism:** `microgrow.duckdb`
+ public reference tables + your organism's genome (§3). Embeddings, the Bakta
DB, PDFs, and the AM1 project data are all optional — the system degrades
gracefully without them (e.g., analogy search is skipped without embeddings).

---

## 3. Add your organism's genome

Genome annotations are GFF3 files in `data/bakta_cmm/`, named
`<GENOME_ID>.bakta.gff3` (the ID is the text before the first dot, e.g.
`SAMN00114986.bakta.gff3` → genome_id `SAMN00114986`).

1. **Get a Bakta GFF3** for your organism:
   - already have one → just rename it `<GENOME_ID>.bakta.gff3`; **or**
   - annotate the genome FASTA: `bakta --db data/bakta_db genome.fna --output out/`
     then use `out/*.gff3`.
2. **Place it** in `data/bakta_cmm/`:
   ```bash
   cp my_organism.bakta.gff3 data/bakta_cmm/<GENOME_ID>.bakta.gff3
   ```
3. **Load it into the database:**
   ```bash
   uv run python scripts/load_genomes.py
   ```
   This loads every `*.gff3` in `data/bakta_cmm/` into `microgrow.duckdb`
   (cached, so re-running only ingests new files).

> Skip §3 if you only want KG- and literature-based recommendations; genome-
> guided steps (auxotrophy / cofactor / transporter analysis) will just be
> unavailable.

---

## 4. Verify

```bash
just test                                   # tests + type/format checks
uv run microgrowagents gen-media-conc "MP medium"   # smoke test: prints concentration ranges
```

---

## 5. Start the project

From inside the repo (so Claude Code picks up `.claude/skills/` and `CLAUDE.md`):

```bash
claude "Start a new MGA project for cultivating <ORGANISM>.
Goal: a defined, selective medium for the first DBTL round.
1. Pull organism context from KG-Microbe and mine the literature.
2. Run genome-guided design (auxotrophies, cofactors, transporters).
3. Recommend a complete medium (concentrations, roles, alternatives, toxicity, citations).
4. Generate a MaxPro+OptBlock round-1 design and save under outputs/."
```

Or drive it with slash commands: `/recommend-media`, `/design-maxpro-optblock`,
`/predict-concentration`.

For a new design, `/design-maxpro-optblock` starts from
`scripts/TEMPLATE_generate_vXX_maxpro_design_long.py`. The template and `DesignMaxProOptBlockSkill`
compute the MaxPro criterion on each factor scaled to [0, 1] by its bounds
(`criterion_scale='unit'`), as `microgrowagents design` does. A factor with a small range in mM
then counts as much as one with a large range.

The archived generators, `scripts/generate_v*_maxpro_design_long.py` (Round 2's is v10), keep
`criterion_scale='raw'`, native units, so their designs reproduce. In the matrix Round 2 executed,
the criterion's fixed epsilon set PQQ's term in a third of all pairs (#1924, #1932).

---

## Troubleshooting

- **`just download` auth error** — you need access to the CultureBot shared
  Google Drive; ask the maintainer to grant it.
- **Empty / missing recommendations** — check the database with `just verify-db`.
  For a fresh checkout, `just download` installs the prebuilt; follow the
  [backup guidance](GETTING_STARTED.md#4-use-the-database) before downloading or rebuilding
  in an existing checkout.
- **Genome queries return nothing** — the GFF3 wasn't loaded: confirm the file is
  in `data/bakta_cmm/` and re-run `scripts/load_genomes.py`.
- **DuckDB import errors** — first check the database with `just verify-db`.
  If rebuilding is necessary, stop writers and move the database and its `.wal`
  together outside `data/raw/` and `data/processed/` before `just build-db`. Keep
  the backup; see [database setup](GETTING_STARTED.md#4-use-the-database).
