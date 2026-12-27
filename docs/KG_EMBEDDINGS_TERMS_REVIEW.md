# Terms of the deposit's KG and embedding members

Review of 2026-11-29 ([#1831](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1831), corrected after its own review [#1845](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1845)). The record, with every count, statement, address and member identity, is [`provenance/deposit/kg_embeddings_terms_review_2026-11-29.json`](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/deposit/kg_embeddings_terms_review_2026-11-29.json).

It covers the eight members of terms profile `kg_and_embeddings` of the 2026-11-26 candidate:
- the current and historical KG-Microbe node and edge files;
- two node embeddings;
- an embedding cache and its metadata.

All eight match the candidate's sizes and SHA-256 hashes.

## What the files hold

- **The graph snapshots.** They are KG-Microbe releases 20260117 and 20260120. Both merge the same 12 sources:
  - NCBI Taxonomy, ChEBI, ENVO, GO, EC numbers, METPO and UniPathway;
  - BacDive, MediaDive, Rhea, Madin et al. and BactoTraits.
- **Other inputs.** Three more inputs reach the graph through those sources' transforms:
  - the API assay metadata (CultureBotAI/assay-metadata);
  - MediaDive's compound mappings (CultureBotAI/MicroMediaParam);
  - Madin et al.'s `environments.csv`.
- **Imported ontologies.** ENVO and the other ontologies bring in UBERON, PATO, FOODON, PO, RO, BFO, IAO, OBI and PCO terms. The 1.35 million edges without a source are those ontologies' own structure.
- **Restricted identifiers.** There are no KEGG, LPSN or UniProt records. The node cross-references do carry identifiers from issuers that restrict them:
  - 30,094 CAS Registry Numbers, all on ChEBI nodes;
  - 24,519 KEGG identifiers: 22,786 on ChEBI nodes and 1,733 on GO nodes;
  - 27,196 Reaxys, Beilstein and Gmelin numbers, all on ChEBI nodes;
  - 12 nodes whose ids are CAS numbers, from MicroMediaParam's mappings.
- **The 2026-02-01 embedding** fits the current snapshot. **The cache** was built from it; its `metadata.json` describes a later build ([#1843](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1843)).
- **The 2026-04-25 (v2) embedding** was trained on a larger graph. That graph adds GTDB identifiers and the GenBank nodes that KG-Microbe's GTDB transform creates.

## The terms each source states

| Source | Terms | Class |
| --- | --- | --- |
| NCBI Taxonomy, GenBank | no NCBI restriction | unrestricted |
| ENVO, RO, PCO | CC0 1.0 | unrestricted |
| ChEBI, GO, EC (ExPASy ENZYME), METPO, MediaDive, Rhea, Madin et al. | CC BY 4.0 | attribution |
| FOODON, PO, IAO, OBI, BFO | CC BY 4.0 (OBO Foundry) | attribution |
| UBERON, PATO | CC BY 3.0 (OBO Foundry) | attribution |
| BacDive | CC BY 4.0; asks commercial users to make contact | attribution, with a request |
| MicroMediaParam (compound mappings) | MIT, per its README | permissive, keep the notice |
| UniPathway | none stated by the source; OBO Foundry label CC BY 3.0 | registry label only |
| assay-metadata; Madin et al.'s `environments.csv` | no licence stated (see decisions 5 and 6) | no stated terms |
| **BactoTraits** | **CC BY-NC-SA 4.0** | non-commercial, share-alike |
| **GTDB** (v2 embedding only) | **CC BY-SA 4.0** | share-alike |
| KG-Microbe (the merged files) | BSD 3-Clause for its repository; no data licence | software licence only |
| CAS Registry Numbers | CAS requires a licence to publish them | identifier policy |
| KEGG; Reaxys, Beilstein and Gmelin | not fetched in this review | not fetched |
| bioMérieux API test names | trademark notice | trademark |

## Owner decisions of 2026-11-29

1. **Keep the graph files, the 2026-02-01 embedding and the cache, under CC BY-NC-SA 4.0,** because BactoTraits is merged into the graphs they come from. Every source's credit goes with them.
2. **The 2026-04-25 v2 embedding leaves the next dated candidate.** GTDB's and BactoTraits' share-alike terms cannot both be met by one licence, and no released result uses it. Its identity stays in `provenance/reproduction/embedding_identity_2026-10-06.json`.
3. **The CAS, KEGG, Reaxys, Beilstein and Gmelin identifiers stay.** They reach these files through CC BY 4.0 data. CAS's policy is named beside them, extending the 2026-11-24 decision on KEGG identifiers in curated inputs.
4. **KG-Microbe states no data licence.** The files' terms are their sources' terms, and KG-Microbe is asked upstream to state a data licence ([Knowledge-Graph-Hub/kg-microbe#1900](https://github.com/Knowledge-Graph-Hub/kg-microbe/issues/1900)).
5. **Licences for the two CultureBotAI inputs:**
   - CC BY 4.0 for assay-metadata ([CultureBotAI/assay-metadata#6](https://github.com/CultureBotAI/assay-metadata/pull/6));
   - the MIT `LICENSE` file that MicroMediaParam's README promises ([CultureBotAI/MicroMediaParam#1](https://github.com/CultureBotAI/MicroMediaParam/pull/1)).

   Merging each is the owner's call.
6. **Madin et al.'s `environments.csv`** is recorded under the project's CC BY 4.0 data, credited with Madin et al. 2020. Its repository states no licence.

These change the next dated candidate, not the 2026-11-26 one. The data record's licence list ([#1779](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1779)) gains CC BY-NC-SA 4.0.

## Credits to carry with the files

- **NCBI Taxonomy:** Schoch et al. 2020.
- **ChEBI:** Malik et al. 2025.
- **Gene Ontology:** Ashburner et al. 2000 and the latest GO update paper; name the GO release.
- **EC numbers:** ExPASy ENZYME, SIB Swiss Institute of Bioinformatics.
- **METPO:** berkeleybop/metpo.
- **BacDive:** "BacDive in 2025: the core database for prokaryotic strain data", Nucleic Acids Research 2025.
- **MediaDive:** DSMZ, doi:10.1093/nar/gkac803.
- **Rhea:** credit Rhea and reproduce its FTP copyright statement.
- **UniPathway:** Morgat et al. 2012.
- **Madin et al. 2020:** Scientific Data, doi:10.1038/s41597-020-0497-4.
- **BactoTraits:** Cébron et al. 2021, doi:10.1016/j.ecolind.2021.108047; dataset doi:10.24396/ORDAR-53.
- **The imported ontologies:** UBERON, PATO, FOODON, PO, IAO, OBI and BFO, each under the licence above.
- **The CultureBotAI inputs:** CultureBotAI/assay-metadata and CultureBotAI/MicroMediaParam.
- **KG-Microbe:** Knowledge-Graph-Hub/kg-microbe.
- **API:** a trademark of bioMérieux.

## Also found

The edge files carry a carriage return inside every Rhea edge row, which many readers mistake for a line end ([#1842](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1842)).
