# Protein structure, sequence-search and coevolution tools for MicroGrowAgents — Research & Recommendation

**Date:** 2026-10-07 · **Status:** research / design input · **Audience:** MGA maintainers

This report asks which of these tools would be useful for MicroGrowAgents (MGA):
- AlphaFold 2 / AlphaFold-Multimer
- AlphaFold 3
- ColabFold / LocalColabFold
- OpenFold / OpenFold3
- Boltz-1 / Boltz-2
- Chai-1
- RoseTTAFold / RoseTTAFold All-Atom
- Protenix
- HHblits / HH-suite
- JackHMMER / HMMER
- MMseqs2 (standalone)
- coevolution / DCA analysis

It combines two research threads:
1. A read-only map of how MGA identifies genes and proteins today. Where the map makes a database claim, it was checked on a read-only copy of the frozen database.
2. Current facts about each tool, taken from primary sources: capabilities, ion and cofactor support, licences of code and weights, compute needs, and data privacy.

An independent review checked the claims; its findings and corrections are in #1215.

Related research reports are open as pull requests #75 (task managers) and #73 (long-term memory).

> **Caveat on sources.** Tool facts were checked against official repositories, licence files,
> documentation and papers on 2026-10-07. Licences and weight terms change; re-check before
> adopting a tool. Statements that rest on inference rather than a primary source say so.
> Repository citations refer to `main` at 7a363e3.

---

## TL;DR / verdict

**MGA's weak point is identifying proteins, not modelling their structure.**
- Every agent finds genes by matching gene symbols, product keywords and EC/GO substrings in annotation rows.
- No protein sequences reach the database. No agent runs a sequence search, HMM, multiple sequence alignment (MSA) or structure prediction directly for gene identification:
  - GEMsemblerAgent calls `blastp`, and CarveMe runs DIAMOND, but only inside model reconstruction.

So the profile-HMM and sequence-search tools are worth having. HMMER first, then MMseqs2 or the already-installed DIAMOND. The structure predictors and coevolution tools mostly do not answer media-design questions.

**Pick one in each group:**

| Group | Pick | Why |
|---|---|---|
| Sequence search | HMMER (via pyhmmer), with MMseqs2 or the installed DIAMOND | Domain-level calls; permissive licences; native on Apple silicon |
| MSA builders | jackhmmer, not HHblits | Smaller databases; BSD licence |
| Co-folding | Boltz-2, if any | MIT code and weights; takes ligands by CCD code or SMILES, including lanthanide and cobalamin codes; runs (slowly) on this Mac |
| Apo structures | AlphaFold Database download, then ColabFold | Cheapest first |
| DCA | none | No path to a media recommendation |

All new capabilities belong in the post-submission release (see [Constraints](#constraints-manuscript-freeze-and-preregistration)).

---

## How MGA identifies proteins today

### Annotation-only identification

**Lookups only.** Agents identify proteins by looking up Bakta-derived annotation rows. Homology search happens only in:
- Bakta itself;
- the genome-scale metabolic model (GEM) builders;
- the GapMind wrapper, which has never run end to end. It lists HMMER 3 and DIAMOND as requirements (`src/microgrowagents/utils/gapmind_wrapper.py:197-201`), its reference databases are not installed, and the `gapmind_results` table is empty.

**Annotation vintages:**
- **The 57 CMM genomes** were annotated with Bakta v1.9.4 and database v5.1 *full*. That database is not on disk.
- **AM1 (SAMN02604258),** the study organism, was annotated with Bakta 1.12.0 and the local database v6.0 *light*. Light skips the UPS/IPS steps that assign most functional terms.
  - Only 3 of AM1's 6,484 coding sequences carry an EC number, and none carries GO, KO or COG terms.
  - About a third of AM1's coding sequences are hypothetical proteins.

**The AM1 import** (`scripts/import_am1_bakta_annotations.py:54-88`):
- keeps gene symbols, products and EC/GO/KEGG/COG terms;
- never fills `protein_id` or `dbxref`, so it drops the Pfam hits (501 coding sequences) and the UniRef50 cross-references (4,660) that the Bakta JSON holds.

### Lanthanide and PQQ gene calls

**Pattern defects in `LanthanideGenesAgent`.** These are configuration errors, fixable without any new tool:
- EC 1.3.5.1 is used as the "PQQ synthase" pattern (`src/microgrowagents/agents/lanthanide_genes_agent.py:266`). It is succinate dehydrogenase; PQQ synthase is EC 1.3.3.11.
- GO:0008718, a D-amino-acid dehydrogenase term, is used as a methanol-dehydrogenase pattern (`lanthanide_genes_agent.py:97`).
- EC 1.1.99.8 is used for the XoxF, ExaF and MxaF categories. It is a transferred entry, now EC 1.1.2.7 and 1.1.2.8.
- The `lanM` symbol also names type-2 lanthipeptide synthetases. The database has 10 such rows, and a symbol match is scored HIGH (`lanthanide_genes_agent.py:659-660`).

**Misses verified by sequence.** Exact sequence matches between AM1 Bakta proteins and UniProt locate three proteins that match no agent pattern:
- lanmodulin at MEAM_01755 (UniProt C5B164, annotated "hypothetical protein");
- ExaF at MEAM_01112 (C5AXV8);
- MxaF at MEAM_04411 (P16027).

The agent does list both XoxF paralogs, MEAM_01710 and MEAM_02673.

**The curated table.** `outputs/lanthanide_genes/lanthanide_genes_am1_curated.tsv`, separate from the agent:
- maps XoxF2 and ExaF to the XoxF1 locus (MEAM_01710);
- maps lanmodulin to an unrelated EF-hand protein (MEAM_01272).

**The EC→cofactor map** (`src/microgrowagents/data/ec_to_cofactor_map.yaml:105-107`):
- assigns "lanthanides" to EC 1.1.2.7, the calcium-dependent MxaF methanol dehydrogenase;
- has no entry for EC 1.1.2.10, the lanthanide-dependent methanol dehydrogenase.

The repository cites the lanthanide biochemistry (`src/microgrowagents/data/cofactor_hierarchy.yaml:34-35`), but no code checks the sequence marker discussed below.

### Curated AM1 model gene identifiers

`scripts/build_am1_curated_v1.py` hand-types `META1_` identifiers. Checked against RefSeq GCF_000022685.1 via the old locus tags, 8 of its 10 gene rules point to the wrong gene:
- **The PQQ-operon rule (:268)** points to six unrelated loci: three ribosomal-protein genes, an AAA+ ATPase, a Nudix hydrolase and a MarR regulator.
- **The "mxaF" rule (:278)** names `META1_4534`, the MoxR-like regulator MxaR. The real MxaF is `META1_4538`.

An identifier or sequence crosswalk with the installed DIAMOND or BLAST would have caught this.

### Fixes that need no new tool

Several of the worst errors are plain code or configuration fixes:
- the GO-prefix mismatch: the GFF3 parser stores GO IDs without the `GO:` prefix, while the agents query with it;
- misrouted EC queries in `GenomeFunctionAgent`;
- EC substring over-matching (`1.1.1.1` also matches `1.1.1.10`);
- the substrate keyword in `TransporterAgent`, which is ORed where it should be required;
- the wrong EC/GO patterns above;
- the hand-typed AM1 model gene identifiers.

These are tracked as issues (see [Follow-up issues](#follow-up-issues)).

---

## Recommendations

### Tier 1: high value (post-submission release)

**1. HMMER (hmmsearch, hmmalign, jackhmmer) through pyhmmer**
- **What it would do:** replace the keyword categories in `LanthanideGenesAgent` with HMM searches on each proteome.
  - Use the Pfam 37.2 HMMs in the local Bakta database.
  - Add curated HMMs for the XoxF clades, MxaF, ExaF, lanmodulin, PqqA–E and the lanthanophore-uptake proteins.
  - Proteomes come first. Only AM1 and a few other genomes have a protein FASTA on disk, so the CMM proteins must be translated from GFF3 files with their embedded genome sequence.
- **Lanthanide vs calcium:** use `hmmalign` to check for the extra aspartate proposed as an indicator of lanthanide-dependent type-I PQQ alcohol dehydrogenases.
  - Origin: Keltjens et al. 2014, https://doi.org/10.1007/s00253-014-5766-8; supporting evidence in https://doi.org/10.1128/jb.00478-16.
  - It is the established, structure-free heuristic. No study compares it with co-folding.
- **Also unblocks:** half of the GapMind pipeline's needs (#57).
- **Licence and compute:**
  - HMMER is BSD-3 and pyhmmer is MIT.
  - HMMER 3.4 supports Apple silicon natively (https://github.com/EddyRivasLab/hmmer/blob/master/release-notes/RELEASE-3.4.md).
  - HMMER, including `hmmalign`, is already installed in several local conda environments, though not on `PATH`. The "not installed" note in `docs/MANUSCRIPT_RELEASE_FUNCTIONALITY_AUDIT.md` is out of date.
- **Caveat:** curated HMMs need hand-checked seed sequences.

**2. MMseqs2 (standalone), or the installed DIAMOND**
- **What it would do:**
  - Crosswalk the `META1_`, `WP_` and `MEAM_` identifiers. This fixes the curated AM1 model.
  - Cluster the proteins of the 58 genomes into families that work for any organism.
  - Search Swiss-Prot or UniRef90 to restore AM1's missing EC/GO terms.
- **Licence and compute:**
  - MMseqs2 is MIT since 2024-11-10 (https://github.com/soedinglab/MMseqs2/commit/fc28a05); its server app is still GPL-3.
  - It ships as a universal macOS binary and is already present in some local conda environments.
  - DIAMOND and BLAST are on `PATH`, so MMseqs2 is a convenience, not a requirement.

### Tier 2: useful for specific questions

**3. Evolutionary analysis: phylogeny and gene neighbourhoods (not DCA)**
- **What it would do:**
  - Call XoxF5 / XoxF4 / MxaF / ExaF / PedH clades from a tree of the PQQ-dependent dehydrogenases.
  - Check gene neighbourhoods, for example lanmodulin (MEAM_01755) next to a TonB-dependent receptor (MEAM_01754).
  - This is the principled fix for the EC→cofactor map entries above.
- **Caveat:** `hmmalign` and MMseqs2 are available, but no multiple-sequence aligner or tree tool was found: no MAFFT, MUSCLE, Clustal Omega, FAMSA, IQ-TREE, FastTree or RAxML-NG.

**4. Co-folding (pick Boltz-2, if any)**
- **What it would do:** form structural hypotheses for a handful of proteins, such as lanmodulin, or an XoxF variant with PQQ plus La³⁺ or Nd³⁺.
- **Why Boltz-2 rather than the other co-folding models:**
  - MIT licence for code *and* weights.
  - Takes ligands by Chemical Component Dictionary (CCD) code or SMILES (https://github.com/jwohlwend/boltz/blob/main/docs/prediction.md). Its constants list lanthanide and cobalamin codes. PQQ can be supplied by its CCD code or as SMILES; I did not run a test.
  - Runs on CPU on this Mac, slowly. The CPU precision fix merged on 2026-05-29, after the last PyPI release, so use the GitHub main branch (https://github.com/jwohlwend/boltz/issues/662).
- **Alternatives:**
  - **Local AlphaFold 3** is the widely used reference. Protenix's README claims to outperform it.
    - Its weights require non-commercial *use* by non-commercial organisations. The terms name research institutes and government bodies, and the outputs fall under separate Output Terms that bar training structure-prediction models (https://github.com/google-deepmind/alphafold3/blob/main/WEIGHTS_TERMS_OF_USE.md).
    - Whether LBNL use qualifies is a question for legal counsel.
    - CPU-only mode is not officially supported, and the install guide is Linux-only.
  - **AlphaFold Server** cannot take lanthanides or PQQ.
  - **Chai-1** needs Linux and CUDA.
  - **Protenix** falls back to CPU, but its packaging is Linux-only (manylinux, triton, deepspeed). It also sends sequences to its MSA server by default, and its README contradicts itself on whether the newest weights are proprietary.
- **Main caveat:** read the next section before trusting any co-folded metal site.

**5. Apo structures: AlphaFold 2, ColabFold / LocalColabFold, OpenFold**
- **Pick:** download existing models from the AlphaFold Database, then add AlphaFill if ion or cofactor placement is needed.
  - The 57 CMM genomes carry UniRef100, UniParc and RefSeq identifiers in `dbxref`.
  - AM1's light annotation holds only UniRef50 cluster identifiers, which name a cluster representative rather than the AM1 protein, and the import drops even those. AM1 loci must first be mapped to UniProt accessions, by sequence or via the RefSeq old locus tag.
- **Only if predicting:** use ColabFold with locally precomputed MSAs. Its default MSA server sends sequences off the machine; the genomes are public, but run it anonymously. Local batch MSA searches need about 128 GB RAM, twice this Mac's memory.
- **OpenFold** adds nothing over ColabFold for MGA.

### Tier 3: low value for MGA
- **HH-suite (HHblits):**
  - Could give remote homology for AM1's hypothetical proteins.
  - But it is GPL-3, not installed, and its UniRef30/BFD databases are large.
  - HMMER/jackhmmer plus Pfam covers the realistic cases.
- **DCA / coevolution:** predicts residue contacts, for example XoxF–XoxG. It says nothing about ligands or metals and has no path to a medium recommendation.
- **Do not use:**
  - RoseTTAFold (2021), whose weights are non-commercial and which is dormant.
  - RoseTTAFold All-Atom. Its install routes are a CUDA 11.8 Mamba environment or a GPU Docker image, and its metal placement was reported as poor (https://doi.org/10.1101/2024.05.28.596236).
  - OpenFold3. It does not document ion support, and by default it sends sequences to the ColabFold MSA server.
  - AlphaFold-Multimer, unless a specific complex question comes up.

---

## Lanthanide vs calcium: what structure tools can and cannot show

**The question that matters for media design is selectivity:** does an enzyme need La³⁺/Nd³⁺, or Ca²⁺? Co-folding is not evidence either way.
- **No benchmark.** I found no published benchmark of any listed co-folding model on lanthanide sites (Europe PMC, 2024–2026). A search cannot prove one is absent.
- **Pose memorisation.**
  - Co-folding models can keep a ligand's original pose after every binding-site residue is mutated to glycine. This was shown for small molecules (ATP–CDK2 and an inhibitor–MEK1), not for ions (https://doi.org/10.1038/s41467-025-63947-5).
  - Lanthanides also bind calcium-binding loops in vitro (https://doi.org/10.1039/d5sc02315g).
  - So a modelled Ln³⁺ in a Ca²⁺ site is not evidence of selectivity.
  - One study found AlphaFold 3's metal placements consistent with expected physico-chemical trends (https://doi.org/10.1101/2024.05.28.596236). It did not test lanthanide-versus-calcium selectivity.
- **Training overlap.**
  - Eight PDB entries pair PQQ with a lanthanide:
    - seven dehydrogenase structures (4MAE, 6FKW, 6DAM, 6OC6, 6ZCV, 6ZCW, 7O6Z), released 2013–2021;
    - 9B1V, PqqT with PQQ and Gd³⁺, released 2024.
  - The seven dehydrogenase structures predate the training cutoffs of AlphaFold 3 and the default Protenix v1 model (2021-09-30) and of Boltz-2 (PDB entries before 2023-06-01).
  - By release date, 9B1V could be in the training data of models with 2025 cutoffs, such as a Protenix model with a 2025-06-30 cutoff and OpenFold3's OpenBind-0 weights. That is an inference from dates, not a confirmed inclusion.
  - So good results on XoxF homologs would not show that a model generalises.
- **Published precedent.** A 2026 preprint searching for lanthanide-dependent PQQ enzymes used AlphaFold 3 co-folding plus coordination-sphere comparison. The Ln³⁺-versus-Ca²⁺ selectivity came from a quantum-mechanical step (https://doi.org/10.64898/2026.07.14.738520).
- **Affinity outputs.** Boltz-2's affinity head is documented only for small molecules binding protein targets, and is called unreliable for co-factor targets. Metals are not mentioned, so applying it to them is unsupported.
- **Sequence alternative.** The aspartate marker can be checked from an HMMER or MMseqs2 alignment without any structure prediction.

---

## Licences: code versus weights

| Tool | Code | Weights | Commercial use |
|---|---|---|---|
| AlphaFold 2 | Apache-2.0 | CC BY 4.0 | yes |
| AlphaFold 3 | Apache-2.0 (since 2026-06-09) | AF3 Model Parameters Terms | no — non-commercial use by non-commercial organisations |
| AlphaFold Server | n/a | n/a | non-commercial only |
| ColabFold / LocalColabFold | MIT | AlphaFold 2 (CC BY 4.0) | yes |
| OpenFold / OpenFold3 | Apache-2.0 | CC BY 4.0 / Apache-2.0 | yes |
| Boltz-1 / Boltz-2 | MIT | MIT | yes |
| Chai-1 | Apache-2.0 | Apache-2.0 | yes |
| RoseTTAFold (2021) | MIT | Rosetta-DL, non-commercial | no |
| RoseTTAFold All-Atom | BSD | BSD | yes |
| Protenix v0.5 / v1 | Apache-2.0 | Apache-2.0 | yes |
| Protenix v2 | Apache-2.0 | README contradicts itself (proprietary vs Apache) | unclear |
| HH-suite | GPL-3.0 | n/a | yes (copyleft) |
| HMMER / pyhmmer | BSD-3 / MIT | n/a | yes |
| MMseqs2 | MIT (since 2024-11-10) | n/a | yes |
| DCA tools | mostly permissive; CCMpred is AGPL-3 | n/a | mostly yes |

MGA's own code licence is non-commercial (`pyproject.toml`). A tool's licence still has to be compatible with how MGA redistributes outputs.

---

## What runs on this Mac, and data privacy

- **The machine:** Apple M1 Max, 64 GB unified memory, no NVIDIA GPU, about 340 GiB free disk on 2026-10-07.
- **Runs natively:**
  - HMMER 3.4;
  - MMseqs2;
  - HH-suite (bioconda osx-arm64);
  - ColabFold, on CPU at roughly 5–10× slower than a GPU;
  - OpenFold3, with Apple GPU (MPS) support;
  - Boltz, on CPU.
- **Unsupported, but possible:** AlphaFold 3 on CPU, roughly 100× slower than a GPU, or with an experimental Apple-GPU backend that is about 3× faster than CPU.
- **Does not run here:**
  - Chai-1, which needs CUDA;
  - Protenix, whose packaging is Linux-only;
  - RoseTTAFold All-Atom, which needs CUDA;
  - official AlphaFold 2, which is Linux-only.
- **Database sizes:**
  - AlphaFold 3: about 630 GB;
  - ColabFold: about 940 GB;
  - full AlphaFold 2: about 2.6 TB;
  - OpenFold3: about 330 GB or more.

  Full local MSAs therefore need external storage, a Linux host, or smaller databases such as UniRef90.
- **What sends sequences off the machine by default:** ColabFold and OpenFold3, both through the ColabFold MSA server, and Protenix, through its own server. Everything else is local once its downloads are done. The MGA genomes are public, so this is a reproducibility and etiquette concern more than a confidentiality one.

---

## Where none of these help

None of these tools predicts:
- ingredient concentrations;
- growth outcomes;
- nutrient-uptake rates;
- which medium components are essential.

Their value to MGA is indirect: finding the right proteins, such as lanthanide-dependent dehydrogenases, PQQ biosynthesis, transporters and cofactor pathways, so that the agents' genome evidence is correct. Structure tools are worth using only after that.

---

## Constraints: manuscript freeze and preregistration

- **Release timing:** everything above belongs in the post-submission release. New capabilities may ship earlier only if they leave every frozen result unchanged, for example as separate, non-default outputs that do not feed the lanthanide, cofactor or GEM paths.
- **Preregistered evidence:**
  - The preregistered agent arms bind the AM1 product strings through `provenance/prereg/evidence_v1/MANIFEST.json`, and the registered regexes through `provenance/prereg/d1_rules_v1.yaml`.
  - Any new genome evidence for them needs a new preregistration version.
- **No re-annotation:**
  - AM1's frozen rows came from the local Bakta database v6.0 light. Re-annotating AM1 with a full database would change them.
  - The CMM genomes' database, v5.1 full, is not on disk.
- **Packaging:**
  - Add Python bindings such as pyhmmer as a `uv` optional dependency with lazy imports (`AGENTS.md` requires lazy imports at optional boundaries).
  - HMMER, MMseqs2 and DIAMOND are binaries, so pin them as external tools.
  - Canary one genome (AM1) before running all 58.
- **KEGG terms:** EC/GO terms derived from KofamScan or KEGG would fall under the not-distributed rule (`provenance/input_availability.json`). Pfam, NCBIfam and InterPro terms avoid that.

---

## Follow-up issues

The code defects found while preparing this report are filed as issues. Each is for the post-submission release unless the owner decides otherwise, because fixing it changes agent outputs or database content:
- [#1207](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1207): curated AM1 model gene rules point to the wrong genes (8 of 10, including the PQQ operon and mxaF). Verified against RefSeq and fixed in `scripts/build_am1_curated_v1.py` (without regenerating local ignored SBML outputs during the freeze).
- [#1208](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1208): `LanthanideGenesAgent` uses wrong EC/GO patterns and a colliding `lanM` symbol, and misses lanmodulin, ExaF and MxaF. #1215 corrects its XoxF statement: the collapse is in the curated table, not in the agent.
- [#1209](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1209): the EC→cofactor map gives lanthanides to EC 1.1.2.7 and lacks EC 1.1.2.10.
- [#1210](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1210): GO lookups never match, because of the `GO:` prefix mismatch.
- [#1211](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1211): `GenomeFunctionAgent` misroutes queries containing "ec" and over-matches EC numbers.
- [#1212](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1212): `TransporterAgent` ORs the substrate instead of requiring it.
- [#1213](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1213): the AM1 Bakta import drops Pfam and UniRef cross-references.
- [#1215](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1215): review findings for this report, all addressed here.
- Related existing issues: #57 (GapMind), #680 (read-write connections), #1043 (AM1 lowercase `cds`).
