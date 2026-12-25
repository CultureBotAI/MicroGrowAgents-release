
# MicroGrowAgents (MGA)

**Agent-based system for AI-driven microbial cultivation and growth media design**

Part of the [CultureBotAI](https://github.com/CultureBotAI) initiative led by Dr. Marcin Joachimiak at Lawrence Berkeley National Laboratory.

[![Tests](https://github.com/CultureBotAI/MicroGrowAgents/workflows/Tests/badge.svg)](https://github.com/CultureBotAI/MicroGrowAgents/actions)
[![Documentation](https://img.shields.io/badge/docs-latest-blue.svg)](https://CultureBotAI.github.io/MicroGrowAgents)

> **References to the development repository.** Issue and pull-request numbers (`#NNN`)
> and links to `github.com/CultureBotAI/MicroGrowAgents` refer to the private repository in
> which this code was developed. They are kept as provenance; a reader of a public copy may
> not be able to open them. Version tags of a public release continue that repository's own
> sequence: it was tagged `v1.0.0` to `v1.2.0`, and the first public release is `v1.3.0`
> (decisions of 2026-11-17 and 2026-11-20, #1602 and #1603).

**Last updated:** 2026-05-23

### Recent updates

- 🧹 **Repo hygiene pass** (2026-05-23) — untracked 19 large design tarballs
  (`LHS_design_*`, `MP_latinhypercube_*`, `plate_designs_*`), relocated
  misplaced files (`ARCHITECTURE.txt` → `notes/OBSOLETE/`,
  `sensitivity_plot.png` → `notes/`, `organize_files.sh` → `scripts/`),
  removed dangling `.goosehints` symlink. Commit `847f738`.
- 🧬 **v16 (round-3) design generator landed** (2026-05-19) —
  `scripts/generate_v16_maxpro_design_long.py` integrates round-2 kinetic
  data into the MaxPro+OptBlock generator.
- ✅ **DBTL round 2 complete** (May 2026): full analysis pipeline executed
  (3-way Pareto, MC stability, abiotic correction, t2-paired biology,
  kinetic fits, precipitation risk).
- 📍 **t2 (6 h) adopted as canonical analysis endpoint** (2026-05-15) — only
  timepoint with paired abiotic controls. Round-2 scripts default to t2;
  pass `--endpoint-timepoint t3` for legacy behaviour.
- 📑 **Round 3 (v16) plan published** — adopted **Option B: six variable factors**
  (phosphate, (NH₄)₂SO₄, succinate, methanol, PQQ, Nd³⁺) with **CoCl₂ and citrate
  fixed** (an earlier 8-factor proposal that also varied citrate was dropped to honour
  the 6-factor cap); **arsenazo III** primary Nd assay (owner 2026-08-06, #272 — the
  assay-alternatives report recommended LanM, but it was not adopted) +
  cell-pellet ICP-MS subset (attribution to biology requires the paired
  fractionated mass balance — [§Terminology](docs/INSTRUMENT_ASSAY_MAP.md#terminology), #299).

## Table of Contents

- [Overview](#overview)
- [Documentation Quick Links](#documentation-quick-links)
- [DBTL Campaign Status](#dbtl-campaign-status)
  - [Round 1 (Feb–Mar 2026)](#round-1-febmar-2026)
  - [Round 2 (May 2026)](#round-2-may-2026)
  - [Round 3 (ART-guided run; v16 never plated)](#round-3-art-guided-run-v16-never-plated)
- [Installation](#installation)
- [Quick Start](#quick-start)
- [Agents and Skills](#agents-and-skills)
  - [Specialized Agents](#specialized-agents)
  - [Python Skills](#python-skills)
  - [Claude Code Slash Commands (22)](#claude-code-slash-commands-22)
- [Experimental Analysis Pipeline](#experimental-analysis-pipeline)
  - [Round-2 recipes](#round-2-recipes)
  - [Round-1 dual-mode analysis](#round-1-dual-mode-analysis)
  - [Response Surface Modeling](#response-surface-modeling)
  - [Evidence-Based Interpretation](#evidence-based-interpretation)
- [Cofactor and Chemistry Reference](#cofactor-and-chemistry-reference)
  - [Cofactor reference (60 cofactors)](#cofactor-reference-60-cofactors)
  - [Chemistry modules](#chemistry-modules)
  - [Lanthanide chemistry](#lanthanide-chemistry)
- [Data Integrity, Provenance and Audit](#data-integrity-provenance-and-audit)
- [Core Capabilities](#core-capabilities)
- [Advanced Usage](#advanced-usage)
- [Repository Structure](#repository-structure)
- [Development](#development)
- [Tools, APIs and Datasets](#tools-apis-and-datasets)
- [Historical Appendix](#historical-appendix)
- [Contributing / License / Citation / Contact](#contributing)

## Overview

**MicroGrowAgents** bridges the microbial cultivation gap through AI-powered multi-agent systems that integrate knowledge graphs, machine learning, and experimental automation. The platform combines specialized agents (LiteratureAgent, AnalogyReasoningAgent, GenomeFunctionAgent, MediaFormulationAgent, …) operating on **KG-Microbe** (864,000+ validated species) to design optimized growth media for previously uncultured microorganisms, and now drives a multi-round **Design-Build-Test-Learn (DBTL)** campaign for *Methylorubrum extorquens* AM1 ΔmxaF lanthanide-dependent growth.

### Documentation Quick Links

- **Project state:** [STATUS.md](STATUS.md)
- **Round-3 plans:** [outputs/round2_recommendations/v16_design_recommendation.md](outputs/round2_recommendations/v16_design_recommendation.md), [outputs/round3_recommendations/nd_assay_alternatives_report.md](outputs/round3_recommendations/nd_assay_alternatives_report.md)
  ⚠️ **superseded for factor selection** by `v16_revised_recommendation.md`; round-3 does NOT inherit the retracted pairing — see the provenance note in `STATUS.md` §Round-3.
- **Agents / skills:** [docs/AGENTS_SKILLS_TOOLS.md](docs/AGENTS_SKILLS_TOOLS.md)
- **Audit:** [docs/RESEARCH_AUDITOR.md](docs/RESEARCH_AUDITOR.md), [docs/AUDIT_REPORT_BBOP_SKILLS.md](docs/AUDIT_REPORT_BBOP_SKILLS.md)
- **Cofactors / chemistry:** [docs/COFACTOR_REFERENCE.md](docs/COFACTOR_REFERENCE.md), [docs/LANTHANIDE_BIOAVAILABILITY_COMPLETE.md](docs/LANTHANIDE_BIOAVAILABILITY_COMPLETE.md)
- **Optimization pipeline:** [docs/OPTIMIZATION_GUIDE.md](docs/OPTIMIZATION_GUIDE.md), [docs/ENSEMBLE_OPTIMIZATION.md](docs/ENSEMBLE_OPTIMIZATION.md)
- **Analysis pipeline reference:** [docs/EXPERIMENTAL_ANALYSIS_PIPELINE.md](docs/EXPERIMENTAL_ANALYSIS_PIPELINE.md)
- **Architecture diagrams:** [docs/architecture/overview.md](docs/architecture/overview.md)
- **Dev guidance:** [CLAUDE.md](CLAUDE.md)

### Key Features

- 🧪 **DBTL campaign infrastructure** — multi-round analysis pipeline for
  *M. extorquens* AM1 lanthanide-dependent growth, from raw plate-reader CSVs
  through MaxPro+OptBlock design generation to Bayesian-optimisation seeds.
- 🔬 **Advanced chemistry** — osmolarity / water activity, redox potential,
  C:N:P ratios, Gibbs free energy via eQuilibrator, NdPO₄ precipitation,
  citrate/malate chelation.
- 🤖 **Multi-agent media formulation** — literature mining (245+ papers),
  analogy reasoning (208K+ chemical embeddings), genome-guided design (57
  Bakta-annotated genomes), toxicity flagging.
- 🗺️ **Response surface modelling** — Gaussian Process fits, Pareto frontiers,
  expected-improvement Bayesian optimisation, Sobol sensitivity.
- 🛂 **ResearchAuditor** — file / data / provenance / report auditors for
  scientific reproducibility across the analysis pipeline.
- 📚 **Sheet Query System** — entity lookup, cross-reference, publication
  search, evidence-rich reports.

## DBTL Campaign Status

Three DBTL rounds have been run for *M. extorquens* AM1 ΔmxaF under lanthanide stress.
- **Rounds 1 and 2** used the v10 condition IDs (69 designed conditions + `ctrl_media`
  baseline, 4 replicates). Round 1 executed the v10 design. Round 2 executed the 2026-01-29
  matrix, which sets the same IDs at different factor levels (#1216).
- **Round 3** ran ART's 70 recommendations in July 2026; the v16 design was never plated.
  The 42 primary files from the operator's `dbtl2` folder are registered locally under
  gitignored `data/experimental/dbtl2/` (`data/` and `outputs/` are local-only, absent from a
  fresh clone until public deposit at submission, #83); a fresh clone tracks their SHA256
  checksums in `round3_primary_data_manifest.json` (#1314) and the frozen gate/analysis output
  hashes, `RUN_METADATA` files, and headline values in `provenance/round3_frozen_outputs/`
  (#1422) and `provenance/round3_posthoc_counts/` (#1428).
- **Scope:** ART is in the paper (owner, 2026-10-09), and v16 is out (#1282). On 2026-10-12
  the owner decided how round 3 would be reported, subject to its pre-specified 3-part
  inclusion gate (#1314): on ART's own `AUC_740` basis at condition level with explicit
  disclosure alongside 590 nm growth relative to own-plate `ctrl_media`. The gate's outcome is
  in the Round-3 records (#1672).
  *2026-11-16: superseded. The owner took Round 3 out of this release; it belongs to the
  follow-up paper ([release scope](docs/PUBLIC_RELEASE_CLEAN_TREE.md)).*

Full narrative in [STATUS.md §DBTL Campaign Status](STATUS.md).

| Round | Date | Growth assay | Nd assay | Status |
|---|---|---|---|---|
| 1 | Feb–Mar 2026 | OD600 @ 600 nm, 3 timepoints | Arsenazo III @ 660 nm | analysed |
| 2 | May 2026 | Biolog PM08, 740/590 nm, 144 timepoints | Arsenazo III @ 660 nm (15 µM Nd dose) | analysed |
| 3 | Jul 2026 | Biolog Odin, 590/740 nm, 288 timepoints | Arsenazo III @ 650 nm (15 µM Nd spike) | analysed; raw data under local-only `data/experimental/dbtl2/` (tracked checksums in `round3_primary_data_manifest.json`, #1314; frozen output record in `provenance/round3_frozen_outputs/`, #1422) |

### Round 1 (Feb–Mar 2026)

First execution of the v10 design. Two parallel measurement modalities:
OD600 plate-reader and arsenazo III Nd-depletion assay. Key findings
preserved in the [Historical Appendix](#historical-appendix); summary:
peak biomass (MPOB_040, max OD600 0.95) and most stable growth (MPOB_053,
mixed C1+C2 metabolism) identified.

### Round 2 (May 2026)

Re-used the v10 condition IDs (MPOB_001–MPOB_069) at different factor levels. Round 2
executed the 2026-01-29 design matrix, whose methanol bound is 500 mM against round 1's
150 mM; that matrix is byte-identical to `design_matrix_v9.csv`, not the round-1 v10
matrix (#1216; [design-lineage errata](docs/DESIGN_LINEAGE_ERRATA.md)). Switched growth
modality to Biolog PM08 (740 nm + 590 nm biomass OD in parallel — #263), bumped Nd³⁺ dose
to 15 µM, added 48 row-B Nd calibration standards across 4 plates.

**Canonical analysis endpoint: t2 (6 h)** since 2026-05-15 — t2 is the only
timepoint with a paired abiotic control, making it the only timepoint at
⚠️ **CORRECTED 2026-08-03: t1 and t2 BOTH carry paired abiotic controls (340/340 non-null each); only t3 lacks one. t2 is chosen because t1's arsenazo calibration is recorded as unequilibrated and biased. Corrected 2026-08-03; this said t2 was the ONLY paired timepoint.** Superseded text follows: ... at
which chemistry-vs-biology attribution is empirically possible. All
round-2 scripts default to `t2`; pass `--endpoint-timepoint t3` for legacy.

> 🛑 **[RETRACTED 2026-07-26 — the joint growth-vs-Nd result below rests on a
> mismatched pairing.]** The biomass column is Biolog **Abs740** (740 nm) sampled at **24 h**,
> while the Nd column is arsenazo at **6 h** — two different physical plates on
> two different time bases, so these rows describe no culture that ever existed.
> Recomputed on the arsenazo plate's own same-well 600 nm read at t2, MPOB_058
> falls from 0.922 to **0.278** and MPOB_020 rises from 0.076 to **0.871**; the
> quoted "0.99" was stale even on the retracted axis, which reproduces at 0.922.
> The corrected result is itself **endpoint-dependent** — on the increment
> definition of growth nothing reaches the 0.8 stability threshold — so treat the
> *ordering*, not a sole winner, as the finding. See
> `outputs/round2_mc_pareto_samewell/`, `outputs/round2_growth_axis_comparison/`,
> and `STATUS.md`. Table retained for the record:

| Condition | Abs740 t2 *(24 h Biolog — mismatched)* | Abs590 t2 | Nd remaining t2 (µM) | MC freq *(retracted)* |
|---|---|---|---|---|
| ~~**MPOB_058**~~ | 0.241 | 0.300 | 2.58 | ~~**0.99 (stable)**~~ → 0.278 same-well |
| ~~MPOB_008~~ | 0.231 | 0.293 | 2.07 | borderline → 0.667 same-well |
| ~~MPOB_019~~ | 0.208 | 0.251 | 1.70 | borderline → 0.416 same-well |

> 📖 **Terminology:** in these arsenazo-derived round-2 figures, "Nd uptake" is shorthand for
> **soluble-Nd depletion** — **not** confirmed biological uptake, since precipitation (PQQ-Nd),
> cell-surface binding, and plate adsorption also lower soluble Nd. See
> [`docs/INSTRUMENT_ASSAY_MAP.md` §Terminology](docs/INSTRUMENT_ASSAY_MAP.md#terminology) (#292).

**Max improvements vs `ctrl_media` baseline** (Abs740_t2 = 0.205 — Biolog 740 nm growth,
Nd_remaining_t2 = 2.52 µM, initial Nd dose = 15 µM):

- **Growth:** MPOB_058 — Abs740_t2 0.241 → **+17.9 %** over baseline (also the round-2 overall maximum across all 70 conditions; Biolog 740 nm — the standalone manuscript growth axis is reported at 590 nm, #258). *Growth-only figures such as this one are unaffected by the retraction above — what breaks is their use jointly with arsenazo Nd.*
- **Nd depletion:** MPOB_019 — residual Nd 1.70 µM → **32.4 % lower residual** vs control (≈ +6.6 % more Nd uptake than control; also the overall maximum). Note MPOB_019 carries a "late-onset-biology" classification — clean abiotic but MC-fragile, see [`outputs/round2_t2_paired_biology/T2_PAIRED_BIOLOGY_REPORT.md`](outputs/round2_t2_paired_biology/T2_PAIRED_BIOLOGY_REPORT.md) — that directory carries a RETRACTED_PAIRING.md marker and the "late-onset-biology" call is a JOINT growth-vs-Nd reading, so take the classification as provisional; the residual-Nd number itself is arsenazo-only and unaffected (#723).

The five conditions that were t3-only Pareto winners
(MPOB_022/_066/_020/_035/_024) fell off the frontier at t2; their late
depletion happened between t2 and t3, outside the paired-control window
and so cannot be attributed to biology without further measurement — the
round-3 ICP-MS subset licenses that attribution only as a paired fractionated
mass balance ([`docs/INSTRUMENT_ASSAY_MAP.md` §Terminology](docs/INSTRUMENT_ASSAY_MAP.md#terminology), #372).

The PRINCIPAL round-2 analysis outputs — 9 of the 17 directories under
`outputs/round2_*` (the rest are datestamped archives and variants). Corrected
2026-08-05: this said "8 subdirs", which was neither the number listed below nor
the number on disk.

*(Every retracted or retired output directory, its scope and its replacement are listed in [`provenance/retracted_outputs.yaml`](provenance/retracted_outputs.yaml) — the only copy a clone can see, since `outputs/` is gitignored. `just check-advertised-outputs` fails when prose here cites one without a caveat.)*

- ⛔ `outputs/round2_3way_pareto/` — joint Abs740 × Abs590 × Nd Pareto (cross-plate; the biomass column is Abs740_endpoint, #306).
  **RETIRED 2026-07-29; do not cite.** This backs Table S1, which was removed
  from the manuscript: `Abs590` is a Biolog channel and the arsenazo plate has
  no 590 nm read, so every three-way frontier necessarily joins a Biolog
  measurement to arsenazo Nd **across plates**. Its growth axis is 740 nm by
  construction, which is why its biomass column is now named `Abs740_endpoint` (it holds Biolog 740 nm values; relabeled from the `OD600` placeholder, #306).
  See `RETIRED.md` and `RETRACTED_PAIRING.md` in that directory.
- ⛔ `outputs/round2_mc_pareto/` — Monte-Carlo Pareto stability under
  replicate σ. **Computed on the RETRACTED cross-plate axis** (24 h Biolog
  740 nm biomass paired with 6 h arsenazo Nd — two plates, two time bases).
  Superseded by `outputs/round2_mc_pareto_samewell/`; see `RETRACTED_PAIRING.md`.
- ✅ `outputs/round2_mc_pareto_samewell/` — **the adopted analysis.** Biomass
  600 nm and Nd 660 nm from the same source culture at the same timepoints,
  absolute OD600 @ t2 (authors, 2026-07-29). 4 deterministic Pareto winners,
  1 stable: MPOB_020 at 0.871. Figure 8 and Table 1 derive from this.
- `outputs/round2_double_winners/` — same-well cross-cluster join on **observed wells**
  (arsenazo plate's own 600 nm OD600 growth × that plate's arsenazo Nd, joined per well;
  owner, 2026-08-06, #241). Double winners: **MPOB_020, MPOB_063** (strict — all wells in
  both top clusters) + **MPOB_008, MPOB_058, MPOB_068** (majority); overlap with the
  same-well deterministic Pareto winners = MPOB_020, MPOB_008. Supersedes the cross-plate
  result ("only MPOB_008") and a withdrawn synthetic-replicate attempt (#301). Still a
  within-plate co-membership statement (each condition is on one plate). "Nd uptake" =
  soluble-Nd depletion (§Terminology, #292).
- `outputs/round2_abiotic_correction/` — empirical t1→t2 abiotic drift
  per condition.
- `outputs/round2_t2_paired_biology/` — (biotic − abiotic) at t2.
- `outputs/round2_precipitation_risk/` — Q/Ksp NdPO₄ model (refuted by
  the abiotic data).
- `outputs/round2_kinetic_fits/` — per-condition kinetic fits.
- `outputs/round1_vs_round2/` — reproducibility report (Spearman ρ ≈ 0). The
  "measurement-modality drift, not biology drift" reading is **CONTESTED as of
  2026-08-02**: round 2 also changed the media, so the comparison is confounded at the
  design level. See `claim:r2_modality_drift`. *(The generated report itself carried
  the withdrawn attribution until 2026-08-07, when it was regenerated from the
  corrected generator — numbers verified byte-identical, prose-only change; #130.)*

**Abs590 caveat:** *r*(Abs740, Abs590) = 0.982 across all 70 conditions —
the 590 nm channel (a **second biomass OD wavelength**, not redox — standard
plates, #263) adds no independent information beyond the 740 nm biomass in
round 2 and is a candidate to drop in v16 unless the chemistry changes
(e.g., a tetrazolium dye that decouples respiration from growth).

### Round 3 (ART-guided run; v16 never plated)

> *(2026-10-08, #1302; updated 2026-10-12, #1314, #1422)*
> - **The ART-guided round 3 was run in July 2026,** from ART's 70 recipes rather than v16.
>   Its pre-specified 3-part inclusion gate was evaluated on 2026-10-12 (#1314; the outcome is
>   in the Round-3 records, #1672), with raw data registered under local-only `data/experimental/dbtl2/`
>   (tracked checksums in `round3_primary_data_manifest.json`, #1314; frozen output record in
>   `provenance/round3_frozen_outputs/`, #1422).
> - *2026-11-16: superseded in part. Round 3 is outside this release
>   ([release scope](docs/PUBLIC_RELEASE_CLEAN_TREE.md)).*
> - **v16 has not been plated** and is not in the manuscript (#1282).
> - **The 2026-08-06 decisions below came after that round,** so they did not govern it.
>
> See `STATUS.md`, §DBTL Campaign Status.

The **adopted** v16 design is **Option B: six variable factors** (Total_Phosphate,
(NH₄)₂SO₄, succinate, methanol, PQQ, and the newly promoted **Nd³⁺ 0–30 µM**), with
**CoCl₂ (75 µM) and citrate (45.6 µM) fixed**. ⚠️ The frozen v16 artifact keeps
**Nd³⁺ 0–30 µM**; #282 (owner, 2026-08-06) narrows the actual round-3 **run** to the
arsenazo window **~0.1–10 µM** without regenerating v16. Promoting Nd lets the next round
disentangle MxaF-MDH vs XoxF-MDH and chemistry-vs-biology attribution. ⚠️ An earlier
**8-factor proposal** in `v16_design_recommendation.md` also varied citrate (0–300 µM);
that was **superseded** — citrate was dropped to fixed to honour the 6-factor cap (see
`generate_v16_maxpro_design_long.py` and STATUS.md §Round-3). The full proposal history:

- [`v16_design_recommendation.md`](outputs/round2_recommendations/v16_design_recommendation.md) — factor ranges, t2-canonical 13-well anchor allocation (MPOB_058 × 4, MPOB_008 × 3, MPOB_019 × 2, plus 4 t3-only references × 1).
- [`v16_bo_seeds.md`](outputs/round2_recommendations/v16_bo_seeds.md) — 10 Gaussian-Process + Expected-Improvement seed candidates (top predicted **Abs740** = 0.268 vs round-2 best 0.241 — predicted on the Biolog 740 nm axis the BO was fit on, not same-well 600 nm; #306/B6).
  ⚠️ **superseded for factor selection** by `v16_revised_recommendation.md`; round-3 does NOT inherit the retracted pairing — see the provenance note in `STATUS.md` §Round-3.
- [`nd_assay_alternatives_report.md`](outputs/round3_recommendations/nd_assay_alternatives_report.md) + [`nd_assay_alternatives_1pager.md`](outputs/round3_recommendations/nd_assay_alternatives_1pager.md) — recommended **lanmodulin (LanM) fluorescence** as primary HT readout (picomolar Nd affinity, 10⁸× Ca²⁺ selectivity, no per-plate calibration), **cell-pellet ICP-MS** on the 3 t2 Pareto winners + 5 BO seeds (≈ 32 samples) as its proposed confirmation subset (pellet-only ICP-MS does not by itself discriminate biology from precipitation — [§Terminology](docs/INSTRUMENT_ASSAY_MAP.md#terminology), #372), and an optional 1-plate arsenazo III bridge. ⚠️ **NOT ADOPTED: the owner chose arsenazo III for round-3 Nd (2026-08-06, #272), not LanM.**

## Installation

The [new-organism runbook](docs/APPLY_MGA_TO_NEW_ORGANISM.md) provides isolated case
initialization, arbitrary-medium import, reproducible design and scalar-response analysis.
Start with `microgrowagents project-example`; these examples test software and do not
constitute validated cultivation protocols.

> **New collaborator?** See the full [Getting Started Guide](docs/GETTING_STARTED.md) for detailed setup including data downloads, database build, and troubleshooting.

### Prerequisites

- Python 3.10 or higher
- [uv](https://github.com/astral-sh/uv) package manager
- [just](https://github.com/casey/just) command runner

### Quick Install

Working from a release archive instead of a clone? Make the unpacked tree a Git checkout
before installing anything; `just test` needs one. See
[`docs/GETTING_STARTED.md`](docs/GETTING_STARTED.md#after-unpacking-an-archive-make-a-git-checkout).

```bash
# Clone the repository
git clone https://github.com/CultureBotAI/MicroGrowAgents.git
cd MicroGrowAgents

# Install every capability plus contributor tooling
uv sync --all-extras --group dev

# Download framework data (KG-Microbe, MediaDive, embeddings)
just download

# Download BER-CMM-AM1 project data (optional, for AM1 work)
just download-project

# Check that the prebuilt database has populated required tables; do not rebuild.
just verify-db

# Verify installation
just test
```

In the public release the private downloads carry placeholders (#1602) and the frozen
database is not distributed: there `just download` cannot fetch it, and `just verify-db`
fails until a database has been built; see
[`docs/DATABASE_SNAPSHOT.md`](docs/DATABASE_SNAPSHOT.md#not-part-of-the-public-release).

For a library/CLI-only installation, the base wheel intentionally excludes the
compiled analysis, GRAPE, metabolic, R, Google, and document-processing stacks.
MicroGrowAgents is **not published on PyPI**, so install it from GitHub (the
repository is private: use an account with access and Git credentials configured,
e.g. `gh auth setup-git`):

```bash
uv pip install "microgrowagents @ git+https://github.com/CultureBotAI/MicroGrowAgents.git"
```

In the private development repository, the [v1.0.0 release](https://github.com/CultureBotAI/MicroGrowAgents/releases/tag/v1.0.0)
also ships a wheel (`gh release download v1.0.0 -R CultureBotAI/MicroGrowAgents -p '*.whl'`, then
`uv pip install ./microgrowagents-1.0.0-py3-none-any.whl`); it is the manuscript
release and predates later fixes on `main`. A public copy of this repository has its own
releases, starting at `v1.3.0` (#1603); use those instead.

Install only the capabilities you need by adding extras, for example
`uv pip install "microgrowagents[analysis,kg] @ git+https://github.com/CultureBotAI/MicroGrowAgents.git"`:

| Extra | Capability |
|---|---|
| `analysis` | numerical modelling, optimization, sensitivity, plotting |
| `kg` | GRAPE graph algorithms |
| `metabolic` | GEMsembler, COBRApy, and SBML |
| `grodon` | Python interface for gRodon2 (R + gRodon2 are also required) |
| `documents` | PDF, presentation, HTML, and document conversion |
| `gdoc` | Google Docs/Drive clients |
| `download` | repository/data downloader and Google Cloud storage transport |
| `full` | all capabilities above |

In a repository checkout, use the corresponding `uv sync --extra <name>`.
Contributors should use `uv sync --all-extras --group dev`; documentation-only
work can use `uv sync --only-group docs`.

## Quick Start

The installed command tree is available as either `microgrowagents` or
`MicroGrowAgents` (the lowercase spelling is used below):

```bash
uv run microgrowagents --help
```

The root `run.py` file is retained only as a compatibility wrapper for old checkout-based
commands; new usage should invoke the installed CLI.

### DBTL: round-2 analysis (current campaign)

```bash
# Growth (Biolog 740 nm), Nd uptake (arsenazo III), and 2nd biomass OD (Biolog 590 nm)
just analyze-experimental-round2     data/experimental/plate_designs_v10_maxprooptblock_long__round2_results
just analyze-experimental-round2-nd  data/experimental/plate_designs_v10_maxprooptblock_long__round2_results_asezuran
just analyze-experimental-round2-redox data/experimental/plate_designs_v10_maxprooptblock_long__round2_results

# Joint biomass × Nd_uM Pareto at the canonical t2 endpoint
# (defaults = cross-plate Biolog Abs740 × arsenazo Nd; three_way refuses that pairing
#  unless --allow-mismatched-axes. For the canonical same-well 600 nm, pass the
#  --od600 …asezuran_samewell_od600… stats. #306.)
uv run python scripts/three_way_pareto_round2.py --allow-mismatched-axes
uv run python scripts/mc_pareto_round2.py           # MC stability + 2-panel figure

# Round-3 deliverables (local-only under the gitignored outputs/round{2,3}_recommendations/;
# the pinned ones are in frozen_baseline.json; all but ART's index install with
# `just download-project`, which needs CultureBot shared-drive access)
```

### Media concentration prediction

```bash
# Get MP medium concentrations
uv run microgrowagents gen-media-conc "MP medium"

# Custom ingredients
uv run microgrowagents gen-media-conc "glucose,NaCl,KH2PO4" --mode ingredients
```

### Sensitivity analysis

```bash
# Basic pH + salinity sweep
uv run microgrowagents sensitivity "MP medium"

# With all advanced properties
uv run microgrowagents sensitivity "MP medium" \
    --calculate-osmotic --calculate-redox --calculate-nutrients --plot
```

## Agents and Skills

The manuscript release of MicroGrowAgents provides **24 agents** and
**43 skills** for microbial cultivation and media design, and **22 Claude Code
slash commands**. The two release counts are derived from the code, and
`tests/test_doc_counts.py` holds this page to them. The code holds more than
the release, because experimental agents and skills are held back:
[docs/AGENTS_SKILLS_TOOLS.md](docs/AGENTS_SKILLS_TOOLS.md) is the complete
reference and gives both totals.

### Specialized Agents

The list below is of classes in the code, and includes experimental ones that
the release holds back.

**Knowledge & Reasoning:**
- `KGReasoningAgent` — query KG-Microbe (1.5M nodes; 5.17M edges as loaded in the production DB — pinned snapshot holds ~6.3M, see #435)
- `LiteratureAgent` — literature mining and evidence extraction
- `AnalogyReasoningAgent` — chemical similarity search (208K+ embeddings)
- `SheetQueryAgent` — query extended information sheets

**Genome Analysis:**
- `GenomeFunctionAgent` — genome-guided media design (57 genomes, 667K features)
- `LanthanideGenesAgent` — lanthanide-dependent gene analysis
- `TransporterAgent` — nutrient transporter annotation and analysis

**Media Design & Optimization:**
- `MediaFormulationAgent` — multi-source media recommendation
- `GenMediaConcAgent` — ML-based concentration prediction
- `CofactorMediaAgent` — cofactor requirement analysis
- `AlternateIngredientAgent` — alternative ingredient suggestions
- `MediaRoleAgent` — ingredient metabolic role classification
- `MaxProOptBlockAgent` — MaxPro optimal blocking design generation
- `ReconcileAgent` — experimental vs prediction reconciliation
- `EnsembleOptimizationAgent` — response surface modelling and BO
- `DesignRecommendationAgent` — interpret results to recommend next design
- `ExperimentalInterpretationAgent` — evidence-based biological interpretations with inline citations

**Metabolic Modeling:**
- `MetabolicSourceAgent` — metabolic source identification
- `GapMindAgent` — GapMind pathway gap analysis
- `GEMsemblerAgent` — genome-scale metabolic model reconstruction
- `GrowthCodonAgent` — codon usage bias-based growth prediction
- `MediaMatchAgent` — MediaDive database integration

**Chemistry & Properties:**
- `ChemistryAgent` — osmotic, redox, nutrient-ratio calculations
- `SensitivityAnalysisAgent` — parameter sweep and sensitivity analysis

**Audit & Provenance:** *(new)*
- `ResearchAuditor` — orchestrates file / data / provenance / report auditors against the analysis pipeline (`src/microgrowagents/agents/analysis/research_auditor.py`).
- `SchemaReviewAgent` — LinkML schema review helper.

**Data Management:**
- `SQLAgent` — database queries
- `IngredientCooccurrenceAgent`, `IngredientEffectsEnrichmentAgent`, `CSVAllDOIsEnrichmentAgent`
- `PDFEvidenceExtractor`, `EvidenceExtractionOrchestrator` — multi-source evidence orchestration

### Python Skills

A skill is a capability registered with `SkillRegistry`, not a file, so the
count above is of registered skills and not of the modules under
`src/microgrowagents/skills/`. Those modules are grouped as *core*
(chemistry, genome, knowledge, modeling), *design* (doe, media, validation),
*analysis* (experimental, statistical, FBA), *meta* (validate_linkml,
review_schema, …), *development*, *workflows*, *utilities*, *formatters* and
*executors*. See
[docs/AGENTS_SKILLS_TOOLS.md §Skills](docs/AGENTS_SKILLS_TOOLS.md) for
the complete categorical listing.

### Claude Code Slash Commands (22)

Slash commands under `.claude/skills/` callable from Claude Code:

| Command | Purpose |
|---|---|
| `/plot` | Publication-quality plots from data files via natural language. Backed by `scripts/microgrow-plot.py`; 11 plot types, 4 journal style presets (nature/science/minimal/dark), PNG/PDF/SVG output. |
| `/validate-linkml` | Validate a LinkML schema + example pair. Backed by `src/microgrowagents/skills/meta/validate_linkml.py` and `scripts/validate_linkml_cli.py`. |
| `/validate-linkml-example` *(new)* | Validate a single LinkML data example against a schema. Companion to `/validate-linkml`. |
| `/recommend-media` | Multi-agent media formulation recommendation. |
| `/design-maxpro-optblock` | MaxPro+OptBlock experimental design generation. |
| `/lhs-design-generation` | Latin-hypercube design generation. |
| `/predict-concentration` | Predict ingredient concentration ranges. |
| `/predict-growth-cub`, `/predict-growth-hybrid` | Codon-usage-bias and hybrid growth predictors. |
| `/analyze-gaps`, `/analyze-limitations`, `/analyze-lanthanide-genes`, `/analyze-ingredient-cooccurrence` | Analysis utilities. |
| `/check-carbon-sources`, `/compare-gap-fba` | Carbon-source and gap-vs-FBA comparators. |
| `/fba-gene-knockout-lanthanophore` | FBA-based gene-knockout analysis for lanthanophore biosynthesis. |
| `/search-ingredients-hierarchical`, `/search-mediadive` | Search utilities. |
| `/ingredient-report` | Per-ingredient evidence report. |
| `/validate-media`, `/review-schema`, `/file-naming-conventions` | Validation + standards helpers. |

## Experimental Analysis Pipeline

Comprehensive dual-pipeline for analysing experimental growth data with both
absolute (raw OD600) and relative (vs baseline) analysis modes, plus
response surface modelling and Bayesian optimisation.

**Features:**
- 📊 **Dual-mode analysis** (absolute + relative).
- 🔬 **Hierarchical clustering** (276 replicates, 6 clusters).
- 🗺️ **Gaussian Process response surfaces** with multi-objective Pareto.
- 🤖 **Ensemble optimisation** (GP + polynomial + Random Forest).
- 🎯 **Bayesian optimisation** with Expected Improvement acquisition.
- 📈 **ANOVA, main effects, Sobol sensitivity indices**.
- ✅ **Schema-driven validation** of all outputs.
- 🔍 **Evidence-based interpretation** with inline citations.

### Round-2 recipes

The round-2 data ships as Biolog raw CSVs + per-condition rollups + per-well
Nd predictions (a different layout than round-1's flat `plate{1,2,3}.tsv`).
The adapter at `scripts/build_round2_replicate_statistics.py` converts both
into the round-1 schema so all downstream recipes run unchanged:

```bash
# Growth (Biolog 740 nm) — builds outputs/..._round2_results_experimental_analysis_absolute/
just analyze-experimental-round2 data/experimental/plate_designs_v10_maxprooptblock_long__round2_results

# Nd uptake (arsenazo III)
just analyze-experimental-round2-nd  data/experimental/plate_designs_v10_maxprooptblock_long__round2_results_asezuran

# Redox channel (Biolog 590 nm) — note the r=0.982 with the 740 nm biomass (see DBTL §Round 2)
just analyze-experimental-round2-redox data/experimental/plate_designs_v10_maxprooptblock_long__round2_results
```

The following per-analysis scripts accept `--endpoint-timepoint
{t1,t2,t3}`; **default is t2** since 2026-05-15:

- `scripts/three_way_pareto_round2.py`
- `scripts/mc_pareto_round2.py`
- `scripts/compare_round1_vs_round2.py`
- `scripts/analyze_round2_precipitation_risk.py`
- `scripts/plot_pairwise_response_surfaces.py`

The joint Pareto/BO driver (`scripts/analyze_response_surfaces.py`)
auto-detects: tries `t2` first, falls back to `t3`, then to `max_*`
columns — no flag needed.

### Round-1 dual-mode analysis

The original (round-1) flat-file pipeline:

```bash
# Run BOTH absolute and relative analyses (recommended)
just analyze-experimental data/experimental/plate_designs_v10_maxprooptblock_long__results

# Either mode alone
just analyze-experimental-absolute data/experimental/plate_designs_v10_maxprooptblock_long__results
just analyze-experimental-relative data/experimental/plate_designs_v10_maxprooptblock_long__results

# Cluster
just cluster-experimental outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis_absolute/v10_maxprooptblock_long__results_replicate_statistics_absolute.tsv outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis_clustering_absolute absolute

# Validate
just validate-experimental plate_designs_v10_maxprooptblock_long__results
```

**Modes:**
- **Absolute** (raw OD600): "Which conditions grew best overall?"
- **Relative** (fold-change vs control): "Which variations improved over baseline media?"

**Output directories** (per source data ID, e.g.,
`v10_maxprooptblock_long__results`):
- `outputs/{source_data_id}_experimental_analysis_{mode}/`
- `outputs/{source_data_id}_experimental_analysis_clustering_{mode}/`

Every output file is labelled with the source data ID for full traceability
(the auto-generated prefix removes the `plate_designs_` portion of the
directory name and adds a trailing underscore).

### Response Surface Modeling

Optional response surface modelling using Gaussian Processes for
ingredient-measurement relationships and multi-objective optimisation:

```bash
# Runs automatically with analyze-experimental (enabled by default)
just analyze-experimental data/experimental/plate_designs_v13_latinhypercube_long__results

# Faster analysis without surfaces
python scripts/run_dual_analysis.py data/experimental/plate_designs_v10_maxprooptblock_long__results --disable-response-surfaces

# Standalone
python scripts/analyze_response_surfaces.py \
    outputs/plate_designs_v13_latinhypercube_long__results_experimental_analysis_absolute/ \
    --mode absolute --measurements OD600 Nd_uM
```

**Capabilities:** 3D surface plots, Pareto frontiers, predictions over
design space, contour maps.

**Measurement interpretation:**
- **OD600** — biomass; absolute = raw, relative = fold-change vs control.
- **Nd_uM** — Nd remaining in supernatant. In round-2, the absolute value at
  t2 is what the canonical pipeline reports; in the round-1 relative
  framing, negative = more consumption than control baseline. Initial Nd
  dose: 5.5 µM (round-1), 15 µM (round-2).

**Outputs (per mode):**
- `response_surfaces/surface_predictions_{measurement}_{mode}.csv`
- `response_surfaces/surface_3d_{measurement}_{mode}.pdf/png`
- `response_surfaces/pareto_frontier_{mode}.csv/pdf/png`
- `response_surfaces/optimization_report_{mode}.txt`

### Optimization Workflow

```bash
uv run python -m microgrowagents.skills.simple.optimize_growth_conditions \
    --data outputs/experimental_analysis \
    --source-data-id plate_designs_v10_maxprooptblock_long__results \
    --output-dir outputs/optimization \
    --strategy hybrid \
    --n-suggestions 69
```

Trains ensemble models (GP + Polynomial + Random Forest), analyses
ingredient effects + interactions, and uses Bayesian optimisation to
suggest next experiments. Strategies: `bayesian`, `local`, `uncertainty`,
or `hybrid` (70% local + 15% uncertainty + 15% space-filling).

### Evidence-Based Interpretation

Generate publication-ready biological interpretations with inline citations
and bibliography via `ExperimentalInterpretationAgent`:

```python
from microgrowagents.agents.analysis import ExperimentalInterpretationAgent

agent = ExperimentalInterpretationAgent(source_version="v10")
result = agent.run()
```

Produces four artifacts:

1. **INTERPRETATION_REPORT.md** — clean biological interpretation
   (executive summary, factor-by-factor analysis, metabolic insights,
   testable hypotheses, recommendations for next design iteration).
2. **INTERPRETATION_EVIDENCE.md** — evidence companion file with data
   evidence E1–E# (cited file + section + snippet) and literature evidence
   L1–L# (DOIs).
3. **INTERPRETATION_REPORT_evidence.md** — citation-based version with
   inline `[E1]`, `[L2]` markers and a complete bibliography.
4. **interpretation_metadata.json** — execution metadata.

See [docs/EXPERIMENTAL_INTERPRETATION_AGENT.md](docs/EXPERIMENTAL_INTERPRETATION_AGENT.md) for the complete documentation.

## Cofactor and Chemistry Reference

### Cofactor reference (60 cofactors)

The `CofactorMediaAgent` and the `generate_cofactor_reference` script
integrate 6 biological databases (ChEBI, KEGG, BRENDA, ExplorEnz, KG-Microbe,
plus literature) to produce two reference TSVs:

```bash
just generate-cofactor-reference
# emits:
#   data/references/cofactors_complete.tsv  (60 cofactors with CHEBI IDs, EC associations, usage tracking)
#   data/references/cofactors_metals.tsv    (19-cofactor metal/REE subset including 5 lanthanides)
```

**Primary data sources:**
- **[ChEBI](https://www.ebi.ac.uk/chebi/)** — chemical identifiers ([DOI: 10.1093/nar/gkv1031](https://doi.org/10.1093/nar/gkv1031))
- **[KEGG](https://www.genome.jp/kegg/)** — biosynthesis pathways ([DOI: 10.1093/nar/gkac963](https://doi.org/10.1093/nar/gkac963))
- **[BRENDA](https://www.brenda-enzymes.org/)** — EC ↔ cofactor relationships ([DOI: 10.1093/nar/gky1048](https://doi.org/10.1093/nar/gky1048))
- **[ExplorEnz](https://www.enzyme-database.org/)** — Enzyme Commission nomenclature ([DOI: 10.1093/nar/gkn582](https://doi.org/10.1093/nar/gkn582))
- **KG-Microbe** — enzyme-substrate relationships, pathway context.

**Reference files:**
The source YAML definitions are tracked in Git. Files under `data/` are local
artifacts outside Git; the [curated-input distribution policy](provenance/curated_inputs/README.md)
records their availability and reuse restrictions (#1038).

- `src/microgrowagents/data/cofactor_hierarchy.yaml` — 44 cofactors across 5 categories (curated)
- `src/microgrowagents/data/ec_to_cofactor_map.yaml` — 68 EC pattern mappings
- `data/references/cofactors_complete.tsv` — 60 cofactors (generated)
- `data/references/cofactors_metals.tsv` — 19 metals / REEs (generated)
- `data/processed/ingredient_cofactor_mapping.csv` — historical MP medium cofactor mapping ([canonical manifest](provenance/ingredient_cofactor_mapping/manifest.json))

**Docs:**
- [`docs/COFACTOR_REFERENCE.md`](docs/COFACTOR_REFERENCE.md) — data dictionary
- [`docs/COFACTOR_REFERENCE_V3_USAGE.md`](docs/COFACTOR_REFERENCE_V3_USAGE.md) — enrichment workflow
- [`docs/cofactor_data_sources.md`](docs/cofactor_data_sources.md) — methodology and citations

### Chemistry modules

Module: `src/microgrowagents/chemistry/`

**Osmotic Properties** (`osmotic_properties.py`):
- `calculate_osmolarity(ingredients, temperature=25.0)`
- `calculate_water_activity(ingredients, temperature=25.0, method="raoult")`
- `estimate_van_hoff_factor(formula, charge, name)`
- Methods: Raoult's law (dilute), Robinson-Stokes (concentrated), Bromley (high ionic strength).

**Redox Properties** (`redox_properties.py`):
- `calculate_redox_potential(ingredients, ph, temperature=25.0)` — Eh and pE via Nernst.
- `calculate_electron_balance(ingredients)`.

**Nutrient Ratios** (`nutrient_ratios.py`):
- `calculate_cnp_ratios(ingredients)` — C:N:P, limiting-nutrient classification.
- `calculate_trace_metal_ratios(ingredients)` — Fe:P, Mn:P, Zn:P with deficiency / excess flags.
- Redfield ratio comparison (marine: 106:16:1, terrestrial: ~60:7:1).

**Thermodynamic Properties** (`thermodynamic_properties.py`):
- `calculate_gibbs_free_energy(reactants, products, ph=7.0)` — ΔG via eQuilibrator + Component Contribution.
- `calculate_formation_energy(compound)` — ΔGf°.

### Lanthanide chemistry

Specialised modules and docs for Nd³⁺ bioavailability — Ksp-based NdPO₄
precipitation, citrate / malate chelation, bioavailable-fraction
calculation:

- [`src/microgrowagents/chemistry/precipitation.py`](src/microgrowagents/chemistry/precipitation.py) — NdPO₄ Ksp + activity-coefficient model.
- [`src/microgrowagents/chemistry/chelation.py`](src/microgrowagents/chemistry/chelation.py) — citrate / malate Nd chelation.
- [`src/microgrowagents/chemistry/bioavailability.py`](src/microgrowagents/chemistry/bioavailability.py) — bioavailable-fraction calculation.
- [`docs/LANTHANIDE_BIOAVAILABILITY_COMPLETE.md`](docs/LANTHANIDE_BIOAVAILABILITY_COMPLETE.md) — consolidated chemistry reference.
- [`docs/LANTHANIDE_PRECIPITATION_IMPLEMENTATION_STATUS.md`](docs/LANTHANIDE_PRECIPITATION_IMPLEMENTATION_STATUS.md) — Ksp values, activity-coefficient model, validated condition ranges, known limitations.

Cited from the round-3 Nd-assay recommendation
([`nd_assay_alternatives_report.md`](outputs/round3_recommendations/nd_assay_alternatives_report.md))
as the chemistry rationale for the report's proposed LanM + cell-pellet ICP-MS protocol.
⚠️ The soluble-Nd assay recommendation (LanM) was **NOT adopted** — the owner chose
**arsenazo III** for round-3 Nd (2026-08-06, #272). The paired **fractionated** ICP-MS
mass-balance component (input, supernatant, washed pellet, vessel/precipitate; pellet Nd is
cell-associated, not necessarily intracellular) is assay-independent and still applies.

## Data Integrity, Provenance and Audit

### Input Data Checksums

Verify the curated-input and round-2-primary SHA256 manifests against available files:

```bash
just verify-data-integrity
```

This recipe checks the dataset JSON manifests. It does not use the append-only
historical log at `data/checksums.txt`. Analysis checksum records are also stored
in `outputs/*/input_data_checksums.json`; see
[`docs/ARTIFACT_CLEANUP_POLICY.md`](docs/ARTIFACT_CLEANUP_POLICY.md) for the
generation procedure.

To inspect the historical log without changing it:

```bash
uv run python scripts/filter_checksum_log.py data/checksums.txt
```

Add `--output data/checksums.filtered.txt` to create a new derivative and its adjacent
`.provenance.json` sidecar. Existing destinations, including symlinks, are refused.
The filter excludes only complete records whose normalized directory is under `/tmp`,
`/private/tmp`, or the macOS `/var/folders/<component>/<component>/T` temporary root
(including its `/private` form). Relative, unreadable, and ambiguous directories are
retained for review. Retained blocks preserve their original bytes, order, and duplicates;
the sidecar records every source record's ranges, hash, rule, and disposition without
copying its directory value. Malformed framing stops publication.

The original remains the historical audit record. A retained entry does not establish
that a production run occurred. Publication uses exclusive creation for each complete
file, not an atomic transaction for the pair: if a concurrent writer wins, the command
fails and retains any complete file it already published for inspection.

### ResearchAuditor

End-to-end auditing of the analysis pipeline, scored against the
[bbop-skills](https://github.com/biolink/bbop-skills) criteria for
local-first agentic systems. Components:

- **Agent:** [`src/microgrowagents/agents/analysis/research_auditor.py`](src/microgrowagents/agents/analysis/research_auditor.py) — orchestrator.
- **Provenance auditor:** [`src/microgrowagents/provenance/auditor.py`](src/microgrowagents/provenance/auditor.py) — replays a session's action log against actual file/directory state.
- **Utility auditors:** `src/microgrowagents/utils/` — `data_auditor` (input checksums), `file_auditor` (output presence + size + checksums), `audit_report_generator` (markdown rendering), `audit_structures` (shared dataclasses).
- **Schema:** [`src/microgrowagents/schema/audit_outputs_schema.yaml`](src/microgrowagents/schema/audit_outputs_schema.yaml) — LinkML definitions for report objects.
- **Runner:** `scripts/run_research_audit.py` (production), `scripts/demo_research_audit.py` (example).
- **Docs:** [`docs/RESEARCH_AUDITOR.md`](docs/RESEARCH_AUDITOR.md), [`docs/RESEARCH_AUDITOR_IMPLEMENTATION.md`](docs/RESEARCH_AUDITOR_IMPLEMENTATION.md).

```bash
uv run python scripts/run_research_audit.py \
    --session-id <session-uuid> \
    --output outputs/research_audit_<date>/
```

### Artifact Cleanup Policy

Three-tier retention (`docs/ARTIFACT_CLEANUP_POLICY.md`):

**Archival** (keep): published designs (v10, v13, …), validated analysis with interpretations, response surface models.
**Temporary** (30 days): per-run analysis outputs, clustering, intermediate optimisation runs.
**Ephemeral** (7 days): test outputs, debug artifacts, scratch visualisations.

```bash
just archive-outputs      # move to archive/
just clean-old-outputs    # >30 days
just clean-ephemeral      # >7 days
```

Steady-state ~185 MB (with cleanup) vs ~4 GB/year unmanaged (96% reduction).

### Audit Compliance

**Overall:** 78% (7/9 PASS) — full breakdown in [`docs/AUDIT_REPORT_BBOP_SKILLS.md`](docs/AUDIT_REPORT_BBOP_SKILLS.md):

✅ **PASS (7):** provenance tracking, model tracking, reasoning/code separation, validation (LinkML schemas + validators), error-correction (DOI validation + corrections), RAG (KG-Microbe + literature + genomes), artifact cleanup.
⚠️ **PARTIAL (1):** documentation/automation.
❌ **FAIL (1):** MCP integration (under consideration).

Action checklist with implementation steps + target dates:
[`docs/AUDIT_ACTIONS_CHECKLIST.md`](docs/AUDIT_ACTIONS_CHECKLIST.md).

### Citation Coverage

**DOI validation:** 90.5% (143/158 DOIs) — 92 PDFs, 44 abstracts, 15 missing.

```bash
uv run python scripts/doi_validation/validate_failed_dois.py
uv run python scripts/doi_corrections/apply_doi_corrections.py
uv run python scripts/pdf_downloads/download_all_pdfs_automated.py
```

History: `notes/DOI_CORRECTIONS_FINAL_UPDATED.md` (in the development repository; not part of the public release, #1620).

## Core Capabilities

### Media Concentration Generation (`gen-media-conc`)

Predicts LOW, DEFAULT, and HIGH concentration ranges for media ingredients:

```bash
uv run microgrowagents gen-media-conc "MP medium"
uv run microgrowagents gen-media-conc "PIPES,NaCl,glucose" --mode ingredients
```

Output: predicted concentration ranges (mM), molecular weights, chemical
formulas, confidence scores.

### Sensitivity Analysis (`sensitivity`)

```bash
uv run microgrowagents sensitivity "MP medium"
uv run microgrowagents sensitivity "MP medium" --calculate-osmotic --calculate-nutrients
uv run microgrowagents sensitivity "MP medium" --plot --plot-output analysis.png
```

Calculates pH, salinity (TDS + NaCl-equivalent), ionic strength; optionally
osmotic / redox / nutrient ratios.

### Media Comparison (`compare-media`)

```bash
uv run microgrowagents compare-media "MP medium" "LB medium"
```

Common vs unique ingredients, concentration differences.

### Media Formulation Recommendation (`recommend-media`)

```python
from microgrowagents.skills.workflows import RecommendMediaWorkflow

workflow = RecommendMediaWorkflow()
result = workflow.run(
    query="Recommend medium for methanotrophic bacteria",
    organism="Methylococcus capsulatus",
    temperature=42.0, pH=6.8,
    carbon_source="methane", oxygen="aerobic",
    goals="defined,selective",
    output_format="markdown",
)
```

Multi-source evidence integration (KG-Microbe + literature + MP database).
Complete formulation with ingredient list, concentrations, roles, alternatives,
confidence scores. Goal presets: `minimal`, `defined`, `complex`,
`cost_effective`, `high_yield`, `selective`. Full skill docs in
[`.claude/skills/recommend-media.md`](.claude/skills/recommend-media.md).

### Genome Function Interpretation

Organism-specific media design using the annotations in the
[published genome inventory](docs/GENOME_FUNCTION.md#data-source).
EC-number queries with wildcard support (`1.1.*.*`), auxotrophy
detection, cofactor analysis, transporter analysis. Automatically integrated
into `MediaFormulationAgent`, `GenMediaConcAgent`, and `KGReasoningAgent`.
See [`docs/GENOME_FUNCTION.md`](docs/GENOME_FUNCTION.md) for examples.

## Advanced Usage

### Combining Multiple Property Calculations

```bash
uv run microgrowagents sensitivity "MP medium" \
    --calculate-osmotic --calculate-redox --calculate-nutrients \
    --ph 7.0 --temperature 30 \
    --format json --output complete_analysis.json
```

### Pipeline Mode

```bash
uv run microgrowagents gen-media-conc "MP medium" --format json > predictions.json
uv run microgrowagents sensitivity --input-file predictions.json --calculate-osmotic
```

### Python API

```python
from microgrowagents.agents.sensitivity_analysis_agent import SensitivityAnalysisAgent

agent = SensitivityAnalysisAgent(db_path="data/microgrowdb.db")
result = agent.run(
    query="MP medium",
    mode="medium",
    calculate_osmotic=True, calculate_redox=True, calculate_nutrients=True,
    temperature=37.0,
)
print(f"pH: {result['baseline']['ph']}")
print(f"Limiting nutrient: {result['baseline']['nutrient_ratios']['limiting_nutrient']}")
```

## Repository Structure

```
MicroGrowAgents/
├── CLAUDE.md                        # Project instructions for Claude Code
├── README.md                        # this file
├── justfile + project.justfile      # task recipes
├── pyproject.toml + uv.lock         # dependencies (uv)
│
├── src/microgrowagents/
│   ├── agents/                      # specialized agent classes
│   │   ├── analysis/                # research_auditor, schema_review, interpretation, design_recommendation
│   │   └── …
│   ├── skills/                      # skill modules, registered with SkillRegistry
│   │   ├── analysis/{experimental,statistical,visualization}/
│   │   ├── core/{chemistry,genome,knowledge,modeling}/
│   │   ├── design/{doe,media,validation}/
│   │   ├── meta/                    # validate_linkml (new)
│   │   └── workflows/, utilities/, formatters/, executors/, simple/, development/
│   ├── chemistry/                   # osmotic, redox, nutrient_ratios, thermodynamic, precipitation, chelation, bioavailability
│   ├── provenance/                  # auditor (ResearchAuditor backend)
│   ├── utils/                       # audit_{report_generator,structures}, data_auditor, file_auditor, checksums, …
│   └── schema/                      # LinkML schemas including audit_outputs_schema.yaml
│
├── scripts/                         # Integration / analysis scripts
│   ├── build_round2_replicate_statistics.py  # DBTL2 adapter
│   ├── mc_pareto_round2.py, three_way_pareto_round2.py, …
│   ├── generate_v16_maxpro_design_long.py    # v16 (round 3) design generator
│   ├── microgrow-plot.py            # /plot skill backend
│   ├── validate_linkml_cli.py       # /validate-linkml skill CLI
│   ├── run_research_audit.py, demo_research_audit.py
│   ├── generate_cofactor_reference.py + enhance_cofactor_references_v3.py + validate_enhance_cofactors_metals.py
│   ├── generate_ko_to_{ec,go_map_{bakta,uniprot}}.py
│   ├── generate_architecture_diagrams_{simplified,abstract,vivid}.py
│   ├── generate_explanatory_heatmap.py + regenerate_*heatmap.py + generate_provenance_heatmap.py
│   ├── compute_toxicity_report_bioavailability.py, extract_presentation_data.py
│   ├── organize_files.sh            # repo housekeeping (moved from root 2026-05-23)
│   └── doi_validation/, doi_corrections/, pdf_downloads/, enrichment/, schema/
│
├── tests/                           # 1900+ pytest tests across modules
├── data/
│   ├── raw/                         # source data with checksums
│   ├── experimental/
│   │   ├── plate_designs_v10_maxprooptblock_long__results/                       # round 1 OD600
│   │   ├── plate_designs_v10_maxprooptblock_long__results_asezuran/              # round 1 arsenazo III
│   │   ├── plate_designs_v10_maxprooptblock_long__round2_results/                # round 2 Biolog
│   │   └── plate_designs_v10_maxprooptblock_long__round2_results_asezuran/       # round 2 arsenazo III
│   ├── references/                  # cofactors_{complete,metals}.tsv
│   ├── corrections/, results/, sheets_cmm/, pdfs/, designs/
│   └── checksums.txt
│
├── outputs/
│   ├── round1_vs_round2/, round2_mc_pareto_samewell/ (ADOPTED), round2_double_winners/,
│   │   round2_3way_pareto/ + round2_mc_pareto/ (⛔ RETIRED/RETRACTED — see above),
│   ├── round2_abiotic_correction/, round2_t2_paired_biology/, round2_kinetic_fits/,
│   ├── round2_precipitation_risk/   # round-2 analyses (the dirs above are reproducible from scripts/)
│   ├── round2_recommendations/      # v16_design_recommendation.md, v16_bo_seeds.md
│   ├── round3_recommendations/      # nd_assay_alternatives_report.md (+ _1pager.md)
│   ├── cofactor_analysis/, lanthanide_genes/, optimization/, recommendations/, media/
│   └── plate_designs_v10_*_experimental_analysis_{absolute,relative,clustering_*}/
│
├── STATUS.md                        # ⭐ current state + the prioritised GitHub-issue queue
├── NEXT_TASKS.md                    # deferred work with no issue filed
│
├── docs/                            # MkDocs documentation
│   ├── BENCH_GAPS.md, TECHNICAL_GAPS.md,   # generated gap registers — never hand-edit
│   ├── AGENTS_SKILLS_TOOLS.md, RESEARCH_AUDITOR.md, …
│   ├── COFACTOR_REFERENCE.md, LANTHANIDE_BIOAVAILABILITY_COMPLETE.md, …
│   ├── architecture/                # simplified / abstract / vivid diagram variants
│   └── figures/                     # explanatory heatmaps, provenance heatmap
│
├── notes/                           # research notes, DOI corrections, session summaries
│   └── OBSOLETE/                    # archived superseded docs (e.g., ARCHITECTURE.txt)
└── .claude/
    ├── provenance/                  # session manifests + action logs
    └── skills/                      # 22 slash commands (/plot, /validate-linkml, …)
```

## Development

```bash
# All tests + type checking + formatting
just test

# Targeted
uv run pytest tests/test_chemistry/test_osmotic_properties.py -v
uv run pytest --cov=src/microgrowagents --cov-report=html

# Type / format
just mypy
just format

# Documentation
just _serve          # local mkdocs
mkdocs build
```

The test suite covers the agents, skills, chemistry, KG, validators, and
scripts trees; coverage report via `--cov-report=html`.

### Documentation Website

[https://CultureBotAI.github.io/MicroGrowAgents](https://CultureBotAI.github.io/MicroGrowAgents)

## Tools, APIs and Datasets

External tools, APIs, and datasets integrated with MicroGrowAgents.

### External APIs

**Chemical:**
- **[PubChem](https://pubchem.ncbi.nlm.nih.gov/)** — chemical structures, properties, identifiers.
- **[ChEBI](https://www.ebi.ac.uk/chebi/)** — Chemical Entities of Biological Interest ([DOI: 10.1093/nar/gkv1031](https://doi.org/10.1093/nar/gkv1031)).
- **[eQuilibrator](https://equilibrator.weizmann.ac.il/)** — biochemical thermodynamics, ΔG calculations.

**Biological:**
- **[KEGG](https://www.genome.jp/kegg/)** — pathway definitions ([DOI: 10.1093/nar/gkac963](https://doi.org/10.1093/nar/gkac963)).
- **[BRENDA](https://www.brenda-enzymes.org/)** — enzyme info, EC ↔ cofactor ([DOI: 10.1093/nar/gky1048](https://doi.org/10.1093/nar/gky1048)).
- **[ExplorEnz](https://www.enzyme-database.org/)** — EC nomenclature ([DOI: 10.1093/nar/gkn582](https://doi.org/10.1093/nar/gkn582)).
- **[UniProt](https://www.uniprot.org/)** — protein sequences and annotations.
- **[NCBI](https://www.ncbi.nlm.nih.gov/)** — genome sequences, taxonomy, literature.

**Planned:**
- **[NIST WebBook](https://webbook.nist.gov/)** — inorganic thermodynamic data.

### Knowledge Graphs & Datasets

**KG-Microbe** — 1.5M nodes, 5.17M edges as loaded in the production DB (pinned snapshot holds ~6.3M; see #435); 864,363 species (GTDB + LPSN + NCBI).
**Genome annotations** — annotations including *M. extorquens* AM1 and *M. capsulatus*; see the [published inventory and historical count distinction](docs/GENOME_FUNCTION.md#data-source).
**Chemical embeddings** — 208K+ Morgan fingerprints / descriptors for analogy-based reasoning.
**MP Medium database** — 158 ingredients × 68 columns, 158 unique DOIs, 90.5% citation coverage.
**Literature corpus** — 245+ papers with extracted excerpts.

### External Software

**Metabolic modelling:** [GapMind](http://papers.genomics.lbl.gov/gaps/), [GEMsembler](https://github.com/lmquestion/GEMsembler), COBRApy.
**Genome annotation:** [Bakta](https://github.com/oschwengers/bakta), NCBI BLAST.
**Experimental design:** MaxPro+OptBlock (custom), Latin Hypercube Sampling.
**Recommendation:** [ART](https://github.com/JBEI/ART) (Automated Recommendation Tool; Radivojević et al. 2020), run outside this repository in the `jbei/art` Docker container (the runs recorded no tag or digest). The 590 nm run, the one this release reports, imported ART at commit `ac26b2a` from a mounted source checkout with one uncommitted local change; ART's public repository held no commit with that hash when checked on 2026-11-29 (#1787, `gap:r2_art_590_run_not_held`).
**Growth prediction:** GrowthCodon (codon usage bias), MediaDive.

### Python Libraries

**Scientific:** numpy, pandas, scipy, scikit-learn.
**Chemistry:** rdkit, equilibrator-api.
**Visualization:** matplotlib, seaborn, plotly.
**Database / KG:** duckdb, sqlalchemy, linkml.
**Optimization:** scikit-optimize, pymoo, SALib, statsmodels.
**PDF / PPTX:** pypdf, python-pptx.
**Dev:** pytest, mypy, ruff, uv.

### Data Provenance

- `data/raw/mp_medium_ingredient_properties.csv` — ingredient data with DOIs.
- `STATUS.md` — citation coverage metrics.
- `notes/DOI_CORRECTIONS_FINAL_UPDATED.md` — DOI validation history.
- [`docs/cofactor_data_sources.md`](docs/cofactor_data_sources.md) — cofactor source methodology.

## Historical Appendix

### Round 1 key findings (Feb–Mar 2026, v10 design, OD600)

**Top performer: MPOB_040**
- Max OD600: **0.95** (highest overall).
- Strategy: pure C1 methylotrophy (67.9 mM methanol, low succinate).
- Challenge: 98% crash at 48 h due to methanol depletion.
- Crash analysis: `outputs/optimization/MPOB_040_CRASH_ANALYSIS.md`.

**Most stable: MPOB_053**
- Max OD600: **0.66** (sustained growth across all timepoints).
- Strategy: mixed C1+C2 metabolism (19.9 mM methanol, 58.7 mM succinate).
- Key finding: 40–60 mM succinate provides metabolic backup when methanol depletes, preventing culture crash while maintaining high peak growth.

These v10-era results motivated the round-2 design (Biolog dual-channel,
arsenazo III at higher 15 µM Nd dose). Round-2 supersedes round-1 for
foreground decision-making — see [DBTL Campaign Status §Round 2](#round-2-may-2026).

### v13 lanthanide-dependent growth design

**v13** varied Neodymium 0–5 µM to test MxaF vs XoxF-MDH pathways:
- High OD600 at low Nd → lanthanide-independent (MxaF-MDH).
- High OD600 at high Nd → lanthanide-dependent (XoxF-MDH).
- Response surface modelling identifies Pareto-optimal conditions.
- Multi-objective optimisation balances growth AND Nd utilisation.

v16 extends the Nd³⁺ axis to 0–30 µM (5-point grid) and adds citrate
(0–300 µM) so the round-3 experiment can directly probe chemistry-vs-biology
attribution.

### Reproducibility: round-1 vs round-2

Spearman ρ ≈ 0 on OD600 and ≈ −0.17 on Nd across 69 matched conditions;
26 / 69 growth and 42 / 69 Nd conditions disagree at |z| > 2σ. The two
rounds switched instruments (600 nm → Biolog 740 nm) and Nd calibration
(raw abs660 → Miller §5.10 inverse fit) **and also changed the media** — no
designed condition matches its same-ID round-1 counterpart on even one of six
factors. Across IDs, four round-2 conditions share all five non-methanol levels
with a round-1 condition and differ only in methanol (#1216). The
"measurement-modality drift, not biology drift" reading is therefore **CONTESTED
2026-08-02**: the comparison is confounded at the design level and neither cause
can be isolated. v16 anchors on round-2 winners alone. Full
analysis: `outputs/round1_vs_round2/REPRODUCIBILITY_REPORT.md`.

## Contributing

Contributions are welcome:

1. Fork the repository.
2. Create a feature branch.
3. Write tests for new functionality.
4. Ensure all tests pass (`just test`).
5. Submit a pull request.

## License

The root [`LICENSE`](LICENSE) is the authoritative Berkeley Lab Non-Commercial
Use Only license. Contact Berkeley Lab's Intellectual Property Office
(IPO@lbl.gov) for commercial licensing questions.

Seventeen tracked data files, the BER-CMM sheet TSVs, carry terms of their own
(CC BY 4.0, source terms kept); see the `terms` entry of
[`provenance/sheets_cmm/MANIFEST.json`](provenance/sheets_cmm/MANIFEST.json) and
[`docs/LICENSING_MODEL.md`](docs/LICENSING_MODEL.md).

Copyright (c) 2026 Marcin P. Joachimiak, Lawrence Berkeley National Laboratory

## Credits

This project uses the template [monarch-project-copier](https://github.com/monarch-initiative/monarch-project-copier).

## Citation

If you use MicroGrowAgents in your research, please cite the preprint named in
[`CITATION.cff`](CITATION.cff) (GitHub's "Cite this repository" button reads it).

## Contact

**Principal Investigator:** Dr. Marcin P. Joachimiak
- **Institution:** Lawrence Berkeley National Laboratory
- **Project:** CultureBotAI Initiative
- **GitHub:** [CultureBotAI](https://github.com/CultureBotAI)

**For questions or issues:**
- Open an issue on [GitHub Issues](https://github.com/CultureBotAI/MicroGrowAgents/issues)
- See [CLAUDE.md](CLAUDE.md) for development guidance
