#!/usr/bin/env python3
"""Write the terms review of the deposit's KG and embedding members (#1831).

Purpose: assemble `provenance/deposit/kg_embeddings_terms_review_2026-11-29.json` from the
inventory outputs and from the terms each source states. It covers the eight members of the
terms profile `kg_and_embeddings` in `provenance/deposit/candidate_2026-11-26.json`.
- The counts come from count_kg_sources_1831.py, scan_kg_columns_1831.py and
  count_embedding_prefixes_1831.py; the member identities from verify_kg_members_1831.py.
  Their JSON outputs are this script's inputs.
- Each source's statement below was taken verbatim from its own page (or, where marked, its
  OBO Foundry registry page), fetched on 2026-11-29. Copies of the fetched pages are kept
  outside the repository.
- The owner's six decisions of 2026-11-29 are recorded as given (#1831, #1845).

Inputs:  --sources, --columns, --embeddings, --cache, --members: the five inventory outputs;
         --output: the record.
Output:  the record (JSON). It refuses to overwrite an existing file unless --replace.
Serves:  #1831, #1845. Date: 2026-11-29.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

RETRIEVED = "2026-11-29"
OBO_NOTE = "Licence as given on the OBO Foundry registry page; the ontology's own repository was not checked."
CLASSES = {
    "unrestricted": "No restriction on use or redistribution stated, or a public-domain dedication.",
    "attribution": "Redistribution and derivatives allowed with attribution (CC BY 3.0 or 4.0).",
    "attribution_with_request": "As attribution, plus a request the licence text does not make a condition.",
    "permissive_notice": "A permissive software licence (MIT): redistribution allowed if its notice is kept.",
    "attribution_sharealike": "Attribution; adaptations must carry the same licence (CC BY-SA 4.0).",
    "attribution_noncommercial_sharealike": "Attribution; no commercial use; adaptations under the same licence (CC BY-NC-SA 4.0).",
    "registry_label_only": "The source states no terms; only a registry label names a licence.",
    "no_stated_terms": "The source states no licence.",
    "software_licence_only": "Only a software licence is stated; no data licence.",
    "identifier_policy": "The issuer restricts publishing its identifiers; they reach these files through another source.",
    "trademark_notice": "A trademark notice; no terms for naming the product.",
    "not_fetched": "The issuer's own terms were not fetched in this review.",
}
NEEDS_CREDIT = {
    "attribution",
    "attribution_with_request",
    "permissive_notice",
    "attribution_sharealike",
    "attribution_noncommercial_sharealike",
    "registry_label_only",
}


def obo(source_id: str, name: str, appears_in: str, licence: str, klass: str) -> dict[str, Any]:
    """An ontology whose licence is taken from its OBO Foundry page."""
    return {
        "id": source_id,
        "name": name,
        "appears_in": appears_in,
        "terms": licence,
        "class": klass,
        "statement": f"License {licence}",
        "url": f"https://obofoundry.org/ontology/{source_id}.html",
        "attribution": f"{name} ({licence})" if klass in NEEDS_CREDIT else "",
        "notes": OBO_NOTE,
    }


SOURCES: list[dict[str, Any]] = [
    {
        "id": "kg_microbe",
        "name": "KG-Microbe (the merged graph)",
        "appears_in": "both graph snapshots; the graphs both embeddings were trained on",
        "terms": "BSD 3-Clause (repository); no data licence for the graph files",
        "class": "software_licence_only",
        "statement": "Redistribution and use in source and binary forms, with or without modification, are permitted provided that the following conditions are met:",
        "url": "https://github.com/Knowledge-Graph-Hub/kg-microbe/blob/master/LICENSE.txt",
        "attribution": "KG-Microbe, Knowledge-Graph-Hub/kg-microbe.",
        "notes": 'The README, documentation pages, 14 release notes and the 2025-03-07 core tarball state no terms for the data. At commit a194c1b72 (2026-01-30) pyproject.toml said license = "MIT". Asked upstream to state a data licence: Knowledge-Graph-Hub/kg-microbe#1900.',
    },
    {
        "id": "ncbitaxon",
        "name": "NCBI Taxonomy",
        "appears_in": "883,097 nodes; 882,440 subclass_of edges",
        "terms": "NCBI data-usage policy; the OBO conversion is CC0 1.0",
        "class": "unrestricted",
        "statement": "Therefore, NCBI itself places no restrictions on the use or distribution of the data contained therein. Nor do we accept data when the submitter has requested restrictions on reuse or redistribution.",
        "url": "https://www.ncbi.nlm.nih.gov/home/about/policies/",
        "attribution": "Schoch et al. 2020, NCBI Taxonomy: a comprehensive update on curation, resources and tools.",
    },
    {
        "id": "chebi",
        "name": "ChEBI",
        "appears_in": "224,106 nodes, their cross-references and about 379,000 edges",
        "terms": "CC BY 4.0",
        "class": "attribution",
        "statement": "The data on this website is available under the Creative Commons License (CC BY 4.0), and governed by EMBL-EBI's terms of use and Long-term data preservation policy.",
        "url": "https://www.ebi.ac.uk/chebi/about",
        "attribution": "Malik et al. 2025 (Nucleic Acids Research).",
        "notes": 'The same page: "All data in the ChEBI database is non-proprietary or is derived from a non-proprietary source."',
    },
    {
        "id": "envo",
        "name": "Environment Ontology (ENVO)",
        "appears_in": "4,366 nodes; it imports terms of UBERON, PATO, FOODON, PO, RO, BFO, IAO, OBI and PCO, which carry their own licences (entries below)",
        "terms": "CC0 1.0",
        "class": "unrestricted",
        "statement": "License CC0 1.0",
        "url": "https://obofoundry.org/ontology/envo.html",
    },
    obo("uberon", "Uberon", "599 nodes, through ENVO and Madin et al.", "CC BY 3.0", "attribution"),
    obo(
        "pato",
        "Phenotype And Trait Ontology (PATO)",
        "410 nodes, through ENVO and Madin et al.",
        "CC BY 3.0",
        "attribution",
    ),
    obo("foodon", "FoodOn", "443 nodes, through ENVO", "CC BY 4.0", "attribution"),
    obo(
        "po",
        "Plant Ontology (PO)",
        "49 nodes, through ENVO and Madin et al.",
        "CC BY 4.0",
        "attribution",
    ),
    obo(
        "iao",
        "Information Artifact Ontology (IAO)",
        "33 nodes, through the merged ontologies",
        "CC BY 4.0",
        "attribution",
    ),
    obo(
        "obi",
        "Ontology for Biomedical Investigations (OBI)",
        "6 nodes, through the merged ontologies",
        "CC BY 4.0",
        "attribution",
    ),
    obo(
        "bfo",
        "Basic Formal Ontology (BFO)",
        "34 nodes, through the merged ontologies",
        "CC BY 4.0",
        "attribution",
    ),
    obo(
        "ro",
        "Relation Ontology (RO)",
        "171 nodes and the relation column",
        "CC0 1.0",
        "unrestricted",
    ),
    obo(
        "pco",
        "Population and Community Ontology (PCO)",
        "8 nodes, through ENVO",
        "CC0 1.0",
        "unrestricted",
    ),
    {
        "id": "go",
        "name": "Gene Ontology",
        "appears_in": "51,842 nodes; about 77,000 edges",
        "terms": "CC BY 4.0",
        "class": "attribution",
        "statement": "Gene Ontology Consortium data and data products are licensed under the Creative Commons Attribution 4.0 Unported License.",
        "url": "https://geneontology.org/docs/go-citation-policy/",
        "attribution": "Ashburner et al. 2000 and the latest GO update paper; name the GO release.",
        "notes": "Redistributors must provide creator identification, a copyright notice, a licence notice, a disclaimer notice and a URI.",
    },
    {
        "id": "ec",
        "name": "EC numbers (biopragmatics eccode, built from ExPASy ENZYME)",
        "appears_in": "8,848 nodes; 11,770 edges",
        "terms": "CC BY 4.0 (the resource and ExPASy ENZYME)",
        "class": "attribution",
        "statement": "Copyrighted by the SIB Swiss Institute of Bioinformatics and distributed under the Creative Commons Attribution (CC BY 4.0) License",
        "url": "https://ftp.expasy.org/databases/enzyme/enzyme.dat",
        "attribution": "ExPASy ENZYME, SIB Swiss Institute of Bioinformatics (CC BY 4.0).",
        "notes": "The eccode file states <terms:license>CC-BY-4.0</terms:license>. IUBMB states copyright only, with no reuse terms.",
    },
    {
        "id": "metpo",
        "name": "METPO",
        "appears_in": "362 nodes; about 3,300 edges",
        "terms": "CC BY 4.0",
        "class": "attribution",
        "statement": "Attribution 4.0 International",
        "url": "https://github.com/berkeleybop/metpo/blob/main/LICENSE",
        "attribution": "METPO, berkeleybop/metpo (CC BY 4.0).",
        "notes": "The LICENSE file was added on 2026-06-02; the OWL file of the snapshot's time already carried dcterms:license CC BY 4.0.",
    },
    {
        "id": "bacdive",
        "name": "BacDive",
        "appears_in": "about 4.22 million edges and 252,156 strain nodes",
        "terms": "CC BY 4.0, with a request about commercial use",
        "class": "attribution_with_request",
        "statement": "This work is licensed under a Creative Commons Attribution 4.0 International License. If you wish to use BacDive commercially contact us.",
        "url": "https://bacdive.dsmz.de/about",
        "attribution": "BacDive in 2025: the core database for prokaryotic strain data (Nucleic Acids Research 2025).",
    },
    {
        "id": "assay_metadata",
        "name": "API assay metadata (CultureBotAI/assay-metadata)",
        "appears_in": "503 assay nodes; 563 edges (assay to CHEBI, EC and GO), built in KG-Microbe's BacDive transform",
        "terms": "no licence stated; CC BY 4.0 proposed by its owner",
        "class": "no_stated_terms",
        "statement": "",
        "url": "https://github.com/CultureBotAI/assay-metadata",
        "attribution": "CultureBotAI/assay-metadata.",
        "notes": "Decision 5: a CC BY 4.0 licence is proposed in CultureBotAI/assay-metadata#6; until it merges the repository states no terms. Its well codes were curated from bioMérieux package inserts.",
    },
    {
        "id": "mediadive",
        "name": "MediaDive",
        "appears_in": "about 9,500 nodes; 88,837 edges",
        "terms": "CC BY 4.0",
        "class": "attribution",
        "statement": "MediaDive © 2022 by DSMZ is licensed under CC BY 4.0.",
        "url": "https://mediadive.dsmz.de/imprint",
        "attribution": "DSMZ; doi:10.1093/nar/gkac803.",
    },
    {
        "id": "micromediaparam",
        "name": "MediaDive compound mappings (CultureBotAI/MicroMediaParam)",
        "appears_in": "the compound mappings MediaDive's transform consults first, including the 12 CAS-RN node ids",
        "terms": "MIT, per its README",
        "class": "permissive_notice",
        "statement": "This project is licensed under the MIT License - see the LICENSE file for details.",
        "url": "https://github.com/CultureBotAI/MicroMediaParam",
        "attribution": "CultureBotAI/MicroMediaParam (MIT).",
        "notes": "The README's LICENSE file did not exist; decision 5 (as corrected): add it, CultureBotAI/MicroMediaParam#1.",
    },
    {
        "id": "rhea",
        "name": "Rhea (including its mapping files)",
        "appears_in": "73,398 nodes; 190,505 edges (current), 425,974 (historical)",
        "terms": "CC BY 4.0",
        "class": "attribution",
        "statement": "Rhea is available under the Creative Commons Attribution 4.0 International (CC BY 4.0) License. This means that you are free to copy, distribute, display and make commercial use of the database in all legislations, provided you credit Rhea.",
        "url": "https://www.rhea-db.org/help/license-disclaimer",
        "attribution": "Rhea (www.rhea-db.org); reproduce the Rhea FTP copyright statement with each copy.",
        "notes": 'Its FTP licence: "All files in the Rhea FTP directory may be copied and redistributed freely, without advance permission, provided that this copyright statement is reproduced with each copy." (https://ftp.expasy.org/databases/rhea/LICENSE.txt)',
    },
    {
        "id": "upa",
        "name": "UniPathway (geneontology/unipathway upa.owl)",
        "appears_in": "1,086 nodes; 2,746 edges",
        "terms": "no statement by the source; OBO Foundry label CC BY 3.0",
        "class": "registry_label_only",
        "statement": "License CC BY 3.0",
        "url": "https://obofoundry.org/ontology/upa.html",
        "attribution": "Morgat et al. 2012, UniPathway: a resource for the exploration and annotation of metabolic pathways (Nucleic Acids Research).",
        "notes": "The repository has no licence and the original site is gone; archived 2015 pages carry only a citation request.",
    },
    {
        "id": "madin_etal",
        "name": "Madin et al. 2020 (bacterial and archaeal phenotypic traits)",
        "appears_in": "182,889 edges (current), 173,796 plus 9,093 shared with BactoTraits (historical); the 73 pathways nodes",
        "terms": "CC BY 4.0 (the figshare data record and the article)",
        "class": "attribution",
        "statement": "Open Access This article is licensed under a Creative Commons Attribution 4.0 International License, which permits use, sharing, adaptation, distribution and reproduction in any medium or format, as long as you give appropriate credit to the original author(s) and the source, provide a link to the Creative Commons license, and indicate if changes were made.",
        "url": "https://www.nature.com/articles/s41597-020-0497-4",
        "attribution": "Madin et al. 2020, Scientific Data, doi:10.1038/s41597-020-0497-4.",
        "notes": "figshare's metadata gives CC BY 4.0 for condensed_traits_NCBI v1.2.0 (https://figshare.com/articles/dataset/condensed_traits_NCBI_v1_2_0/13557827); the CSV KG-Microbe downloads is byte-identical to it.",
    },
    {
        "id": "madin_environments",
        "name": "Madin et al.'s environments.csv (bacteria-archaea-traits repository)",
        "appears_in": "the environment terms of Madin et al.'s edges",
        "terms": "no licence stated by the repository; recorded under the project's CC BY 4.0 data",
        "class": "no_stated_terms",
        "statement": "",
        "url": "https://github.com/bacteria-archaea-traits/bacteria-archaea-traits",
        "attribution": "Madin et al. 2020, Scientific Data, doi:10.1038/s41597-020-0497-4.",
        "notes": "Decision 6: recorded as from the same project whose trait data is CC BY 4.0 on figshare; the repository itself has no licence and the file is not in the figshare collection.",
    },
    {
        "id": "bactotraits",
        "name": "BactoTraits",
        "appears_in": "90,768 edges (current), 81,675 plus 9,093 shared (historical); both embeddings and the cache by derivation",
        "terms": "CC BY-NC-SA 4.0 (the dataset)",
        "class": "attribution_noncommercial_sharealike",
        "statement": "Creative Commons Attribution Non Commercial Share Alike 4.0 International",
        "url": "https://api.datacite.org/dois/10.24396/ORDAR-53",
        "attribution": "Cébron et al. 2021, Ecological Indicators, doi:10.1016/j.ecolind.2021.108047; dataset doi:10.24396/ORDAR-53.",
        "notes": 'The live landing page returned HTTP 503 on 2026-11-29; a Wayback capture of 2026-03-25 reads "License: Creative commons Attribution + Noncommercial + ShareAlike".',
    },
    {
        "id": "gtdb",
        "name": "GTDB",
        "appears_in": "the April v2 embedding only (181,959 identifiers)",
        "terms": "CC BY-SA 4.0",
        "class": "attribution_sharealike",
        "statement": "This work is licensed under a Creative Commons Attribution-ShareAlike 4.0 International License",
        "url": "https://gtdb.ecogenomic.org/downloads",
        "attribution": "Parks et al. 2025 (Nucleic Acids Research).",
    },
    {
        "id": "genbank",
        "name": "GenBank accessions",
        "appears_in": "the April v2 embedding only (732,475 identifiers)",
        "terms": "NCBI data-usage policy",
        "class": "unrestricted",
        "statement": "Therefore, NCBI places no restrictions on the use or distribution of the GenBank data. However, some submitters may claim patent, copyright, or other intellectual property rights in all or a portion of the data they have submitted.",
        "url": "https://www.ncbi.nlm.nih.gov/genbank/about/",
        "notes": "KG-Microbe's GTDB transform creates these GenBank nodes, so in the v2 embedding they come with GTDB's CC BY-SA 4.0 data.",
    },
    {
        "id": "cas",
        "name": "CAS Registry Numbers",
        "appears_in": "30,094 cross-references on ChEBI nodes; 12 node ids, from MicroMediaParam's mappings",
        "terms": "a CAS licence is required to publish CAS RNs",
        "class": "identifier_policy",
        "statement": 'A CAS Registry Number license is required anytime an organization will "publish" CAS Registry Numbers to the public or use them to support features of a platform that is publicly or commercially available (i.e., as a "search by CAS RN" feature), even if the CAS Registry Number is not displayed as part of the answer.',
        "url": "https://www.cas.org/support/documentation/chemical-substances/cas-rn-verified-partner-program",
        "notes": "CAS's information-use policy (https://www.cas.org/sites/default/files/documents/info-use-policy.pdf) lets a user download and retain no more than 5,000 records; it governs information obtained from CAS. These numbers were obtained through ChEBI and MicroMediaParam, not from CAS.",
    },
    {
        "id": "kegg",
        "name": "KEGG identifiers",
        "appears_in": "24,519 cross-references: 22,786 on ChEBI nodes (compound, drug, glycan) and 1,733 on GO nodes (KEGG_REACTION, KEGG_PATHWAY, module)",
        "terms": "not fetched in this review",
        "class": "not_fetched",
        "statement": "",
        "url": "",
        "notes": "Identifiers only. The owner accepted KEGG identifiers in curated inputs on 2026-11-24; decision 3 keeps these.",
    },
    {
        "id": "reaxys",
        "name": "Reaxys, Beilstein and Gmelin registry numbers",
        "appears_in": "27,196 cross-references on ChEBI nodes: Reaxys 17,789, Beilstein 5,947, Gmelin 3,460",
        "terms": "not fetched in this review",
        "class": "not_fetched",
        "statement": "",
        "url": "",
        "notes": "Identifiers only; Beilstein and Gmelin numbers are Reaxys content. Decision 3 keeps them.",
    },
    {
        "id": "api_tests",
        "name": "bioMérieux API test names",
        "appears_in": "the names of the 503 assay nodes",
        "terms": "trademark notice",
        "class": "trademark_notice",
        "statement": "The following signs (non-exhaustive list) are used, registered and/or recorded trademarks belonging to bioMérieux SA, to one of its subsidiaries or to one of its companies: [...] API, APIWEB, [...]",
        "url": "https://www.biomerieux.com/corp/en/legal-notice.html",
        "notes": "No terms on naming tests were found; the names are used to identify the tests.",
    },
]

# Every value of the edge files' primary_knowledge_source, mapped to the source it names.
KNOWLEDGE_SOURCE_MAP = {
    "infores:bacdive": "bacdive",
    "bacdive": "bacdive",
    "bacdive:<record id>": "bacdive",
    "infores:rhea": "rhea",
    "Rhea2*": "rhea",
    "infores:madin_etal": "madin_etal",
    "infores:bactotraits": "bactotraits",
    "['infores:madin_etal', 'infores:bactotraits']": "madin_etal+bactotraits",
    "infores:mediadive": "mediadive",
    "MediaDive": "mediadive",
    "ec.json": "ec",
    "infores:metpo": "metpo",
    "['infores:metpo', 'infores:metpo']": "metpo",
    "upa.json": "upa",
    "infores:upa": "upa",
    "infores:chebi": "chebi",
    "['infores:chebi', 'infores:chebi']": "chebi",
    "infores:assay-metadata": "assay_metadata",
    "(empty)": "the merged ontologies' structure (see unsourced_edges)",
}

DECISIONS = [
    {
        "id": 1,
        "question": "BactoTraits (CC BY-NC-SA 4.0) is merged into both graph snapshots; both embeddings and the cache derive from graphs that include it.",
        "answer": "Keep the graph files, the 2026-02-01 embedding and the cache, labelled CC BY-NC-SA 4.0, with every source's credit.",
    },
    {
        "id": 2,
        "question": "The 2026-04-25 v2 embedding adds GTDB (CC BY-SA 4.0) to BactoTraits (CC BY-NC-SA 4.0); no single licence meets both share-alike terms, and no released result uses it.",
        "answer": "Leave it out of the next dated candidate; its size and SHA-256 stay recorded in provenance/reproduction/embedding_identity_2026-10-06.json.",
    },
    {
        "id": 3,
        "question": "CAS, KEGG and Reaxys-family identifiers appear as node cross-references (from ChEBI and GO) and 12 node ids are CAS numbers; CAS requires a licence to publish CAS RNs.",
        "answer": "Keep them, relying on the CC BY 4.0 data they come through; the record names CAS's policy, extending the owner's 2026-11-24 precedent for KEGG identifiers.",
    },
    {
        "id": 4,
        "question": "KG-Microbe states no data licence for its merged graph files.",
        "answer": "Record the files' terms as their sources' terms (in effect CC BY-NC-SA 4.0) and ask KG-Microbe upstream to state a data licence: Knowledge-Graph-Hub/kg-microbe#1900.",
    },
    {
        "id": 5,
        "question": "CultureBotAI/assay-metadata and CultureBotAI/MicroMediaParam feed the graph; the first states no licence, the second's README says MIT but had no LICENSE file.",
        "answer": "Add a CC BY 4.0 licence to assay-metadata (CultureBotAI/assay-metadata#6) and the MIT LICENSE file MicroMediaParam's README promises (CultureBotAI/MicroMediaParam#1); merging each is the owner's call.",
    },
    {
        "id": 6,
        "question": "Madin et al.'s environments.csv comes from a repository with no licence and is not in the figshare collection.",
        "answer": "Record it under the project's CC BY 4.0 data, saying plainly that its repository has no licence; credit Madin et al. 2020.",
    },
]


def main() -> None:
    """Assemble the record."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for name in ("sources", "columns", "embeddings", "cache", "members", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--replace", action="store_true")
    args = parser.parse_args()
    if args.output.exists() and not args.replace:
        raise FileExistsError(f"refusing to overwrite {args.output}")
    counts = json.loads(args.sources.read_text())
    columns = json.loads(args.columns.read_text())
    embeddings = json.loads(args.embeddings.read_text())
    cache = json.loads(args.cache.read_text())["cache_combined_ingredients"]
    members = json.loads(args.members.read_text())
    if not members["all_match"]:
        raise SystemExit("a member does not match the candidate; the review does not hold")
    for source in SOURCES:
        source.setdefault("attribution", "")
        source.setdefault("notes", "")
        source["retrieved"] = RETRIEVED if source["url"] else ""
        assert source["class"] in CLASSES, source["id"]
        assert source["attribution"] or source["class"] not in NEEDS_CREDIT, source["id"]
    edges = {}
    for label in ("current_edges", "historical_edges"):
        values = counts[label]["sources"]["primary_knowledge_source"]
        named = {k: n for k, n in values.items() if not k.startswith("bacdive:")}
        records = [k for k in values if k.startswith("bacdive:")]
        unmapped = sorted(set(named) - set(KNOWLEDGE_SOURCE_MAP))
        if unmapped:
            raise SystemExit(f"knowledge-source values with no source: {unmapped}")
        edges[label] = {
            "rows": counts[label]["rows"],
            "primary_knowledge_source": named,
            "bacdive_record_values": {
                "distinct": len(records),
                "rows": sum(values[k] for k in records),
            },
        }
    record = {
        "schema_version": 2,
        "record": "Terms review of the deposit's KG and embedding members",
        "issue": "#1831",
        "date": RETRIEVED,
        "candidate": "provenance/deposit/candidate_2026-11-26.json",
        "scope": "The eight members of terms profile kg_and_embeddings in the candidate; each matched the candidate's size_bytes and sha256 on 2026-11-29 (scripts/adhoc/verify_kg_members_1831.py).",
        "members": [
            {k: m[k] for k in ("repository_path", "size_bytes", "sha256")}
            for m in members["members"]
        ],
        "graph_sources": {
            "basis": "The snapshots are KG-Microbe releases 20260117 (the 2026-01-24 download) and 20260120 (the 2026-01-31 download), per docs/ZENODO_DEPOSIT.md. KG-Microbe's merge.yaml lists the same 12 sources at commits a2737f121 (2026-01-17) and a194c1b72 (2026-01-30).",
            "merged": [
                "ncbitaxon",
                "chebi",
                "envo",
                "go",
                "ec",
                "metpo",
                "bacdive",
                "mediadive",
                "rhea_mappings",
                "upa",
                "madin_etal",
                "bactotraits",
            ],
            "other_inputs": ["assay_metadata", "micromediaparam", "madin_environments"],
        },
        "nodes": {
            label: {"rows": counts[label]["rows"], "id_prefixes": counts[label]["prefixes"]["id"]}
            for label in ("current_nodes", "historical_nodes")
        },
        "edges": edges,
        "knowledge_source_map": KNOWLEDGE_SOURCE_MAP,
        "unsourced_edges": {
            "rows": columns["current_edges"]["unsourced_edges_total"],
            "note": "The same in both snapshots: the merged ontologies' own structure, chiefly subclass_of and related_to within NCBITaxon, ChEBI, GO, ENVO, UBERON, FOODON, PATO and METPO.",
            "top": dict(
                list(
                    columns["current_edges"]["unsourced_edges_by_subject_predicate_object"].items()
                )[:12]
            ),
        },
        "restricted_identifiers_by_carrier": {
            label: columns[label]["watched_prefixes_by_carrier"]
            for label in ("current_nodes", "historical_nodes")
        },
        "embeddings": {
            "2026-02-01": {
                "rows": embeddings["emb_20260201"]["rows"],
                "note": "Its prefixes fit the current snapshot (release 20260120); the review of #1844 (#1845) found its 1,449,336 ids to be exactly that snapshot's connected nodes.",
                "id_prefixes": embeddings["emb_20260201"]["prefixes"],
            },
            "2026-04-25_v2": {
                "rows": embeddings["emb_20260425_v2"]["rows"],
                "note": "Trained on a larger graph: it adds GTDB identifiers and the GenBank nodes KG-Microbe's GTDB transform creates. Whether that graph also merged metatraits is not established.",
                "id_prefixes": embeddings["emb_20260425_v2"]["prefixes"],
            },
            "cache_combined_ingredients": {
                "rows": cache["rows"],
                "arrays": cache["arrays"],
                "id_prefixes": cache["prefixes"],
                "note": "Built from the 2026-02-01 embedding. The metadata.json beside it describes a later v2 build (#1843).",
            },
        },
        "classes": CLASSES,
        "sources": SOURCES,
        "decisions": {
            "date": RETRIEVED,
            "by": "the owner, choosing the recommended option each time (decision 5 re-asked once its facts were corrected)",
            "items": DECISIONS,
        },
        "for_the_next_dated_candidate": [
            "Leave out data/embeddings/DeepWalkSkipGramEnsmallen_degreenorm_embedding_512_v2_2026-04-25_20_44_08.tsv.gz (decision 2).",
            "Give the kg_and_embeddings members CC BY-NC-SA 4.0 and the attribution of every source in sources (decision 1).",
            "Name CAS's policy beside the cross-references (decision 3).",
            "Cite assay-metadata and MicroMediaParam under the licences their PRs add, once merged (decision 5).",
            "Say how to read the edge files, or replace them (#1842); settle what metadata.json describes (#1843).",
        ],
        "related": [
            "#1779",
            "#1842",
            "#1843",
            "#1845",
            "Knowledge-Graph-Hub/kg-microbe#1900",
            "CultureBotAI/assay-metadata#6",
            "CultureBotAI/MicroMediaParam#1",
        ],
        "scripts": [
            "scripts/adhoc/count_kg_sources_1831.py",
            "scripts/adhoc/scan_kg_columns_1831.py",
            "scripts/adhoc/count_embedding_prefixes_1831.py",
            "scripts/adhoc/verify_kg_members_1831.py",
            "scripts/adhoc/build_kg_terms_review_1831.py",
        ],
    }
    args.output.write_text(
        json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
