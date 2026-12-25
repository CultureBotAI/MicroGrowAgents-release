# Curated input sources and reuse terms

These inputs preserve historical bytes. Corrections are recorded in `ERRATA.json`;
they have not been applied to the source files. The private Nd-PQQ original is
withheld. Its separate privacy derivative retains the scientific quotation and
removes identifying correspondence metadata; `redacted/redaction.json` records
that derivation using hashes and field keys.

MGA code uses the Berkeley Lab Non-Commercial Use Only License v2.0 in
[`LICENSE`](../../LICENSE), with a separate commercial licence available from
Berkeley Lab. CC BY 4.0 is the planned post-submission licence for project data,
subject to third-party review. This notice does not declare that future licence
or override the third-party terms below.

Paths in this table are relative to `data/`. The original frozen input manifest
remains authoritative for original-file identity.

| File | Sources and applicable terms |
| --- | --- |
| `corrections/additional_corrections_found.yaml` | Project curation of DOI facts; Crossref metadata. |
| `corrections/doi_correction_suggestions.json` | Project curation of DOI facts; Crossref metadata. |
| `corrections/doi_corrections.yaml` | Project worksheet of DOI facts. |
| `corrections/doi_corrections_17_invalid.yaml` | Project curation of DOI facts; Crossref metadata. |
| `corrections/replacement_dois_researched.yaml` | Project curation of DOI facts; Crossref metadata. |
| `raw/mp_medium_ingredient_properties_original.csv` | Original project-owned BER CMM MP medium sheet export; source column attributions remain in the file. |
| `references/cofactor_cross_references_curated.yaml` | ChEBI (CC BY 4.0), NCBI/PubChem and CAS Common Chemistry (CAS-derived fields: CC BY-NC 4.0). |
| `references/cofactors_complete.tsv` | Historical project cofactor table containing chemical identifiers; retain ChEBI attribution. |
| `references/cofactors_complete_v3.tsv` | Historical enhanced cofactor table; ChEBI, NCBI/PubChem and CAS Common Chemistry. CAS-derived fields remain CC BY-NC 4.0. |
| `references/cofactors_metals.tsv` | Historical project metals table containing chemical identifiers; retain ChEBI attribution. |
| `references/cofactors_metals_v1.txt` | Historical projection of the metals table; retain ChEBI attribution. |
| `references/cofactors_metals_v2.tsv` | Historical metals table with EC labels; retain ChEBI, BRENDA and ENZYME attribution (CC BY 4.0 for their data). |
| `references/cofactors_metals_v3.tsv` | Historical enhanced metals table; ChEBI, BRENDA, ENZYME, NCBI/PubChem and CAS Common Chemistry. CAS-derived fields remain CC BY-NC 4.0. |
| `references/ec_nomenclature.yaml` | BRENDA and ENZYME (CC BY 4.0); six IUBMB class-name/short-note entries have no identified licence grant. Their inclusion follows the recorded assessment of factual material, not a grant of IUBMB rights. |
| `references/ko_to_go_map_bakta.tsv` | Identifier relationships from Bakta v1.12.0 (GPL-3.0 software) and Gene Ontology (CC BY 4.0 data). No Bakta software is bundled. |
| `references/ko_to_go_map_bakta.yaml` | Same Bakta and Gene Ontology sources as the TSV. |
| `references/redacted/nd_pqq_precipitation_reference.redacted.yaml` | Lumpe et al. (2020), Chemistry—A European Journal, [doi:10.1002/chem.202002653](https://doi.org/10.1002/chem.202002653). The unchanged quotation is from the article's graphical abstract, under CC BY-NC 4.0; identifying project correspondence metadata has been redacted. |

Source notices and attribution:

- [ChEBI](https://www.ebi.ac.uk/chebi/about): EMBL-EBI chemical identifiers and
  related data, under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- [BRENDA](https://www.brenda-enzymes.org/license.php): enzyme data under CC BY 4.0.
- [ENZYME](https://enzyme.expasy.org/enzuser.txt): SIB Swiss Institute of
  Bioinformatics enzyme nomenclature data; retain its CC BY 4.0 attribution.
- [IUBMB enzyme nomenclature](https://iubmb.qmul.ac.uk/enzyme/): copyrighted
  entries without an identified redistribution licence grant. No additional
  permission is asserted by this notice.
- [NCBI/PubChem](https://www.ncbi.nlm.nih.gov/home/about/policies/): NCBI does not
  impose reuse restrictions on its data, but original submitters may retain rights.
- [CAS Common Chemistry](https://commonchemistry.cas.org/): CAS-derived data
  remains under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/).
- [Gene Ontology Consortium](https://geneontology.org/docs/go-citation-policy/):
  GO data is under CC BY 4.0 and provided without warranty. These files retain the
  historical identifiers; an upstream GO release date was not recorded for them.
- [Bakta v1.12.0](https://github.com/oschwengers/bakta/tree/v1.12.0): rRNA
  identifier cross-references came from this GPL-3.0 software release.
- [Crossref metadata](https://www.crossref.org/documentation/retrieve-metadata/rest-api/rest-api-metadata-license-information/):
  the DOI-correction worksheets preserve factual metadata and project curation.

The four KEGG-derived maps, `ko_to_ec_map.tsv`, `ko_to_ec_map.yaml`,
`ko_to_go_map_uniprot.tsv` and `ko_to_go_map_uniprot.yaml`, are excluded. Their
names do not imply UniProt provenance; they were derived from KEGG. The pinned
private Nd-PQQ original is also excluded. Neither excluded category is relicensed
or replaced by this bundle. The same exclusions and non-commercial notices apply
to any later public deposit under issue 83.
