# Cofactor Reference

## Overview

The MicroGrowAgents framework tracks 60 distinct cofactors across 5 functional categories used in enzymatic catalysis and metabolic pathways.

## Generating Reference Files

```bash
just generate-cofactor-reference
```

This produces two TSV files:
- `data/references/cofactors_complete.tsv` - All 60 cofactors with complete metadata
- `data/references/cofactors_metals.tsv` - 19 metal cofactors (including 5 rare earth elements)

## TSV Columns

| Column | Description |
|--------|-------------|
| `cofactor_id` | Internal identifier from cofactor_hierarchy.yaml |
| `category` | One of: vitamins, metals, nucleotides, energy_cofactors, other |
| `chemical_name` | Primary chemical name |
| `synonyms` | Semicolon-separated list of alternative names |
| `chemical_formula` | Molecular formula (where available) |
| `chebi_id` | ChEBI ontology identifier (all 56 have this - 100% coverage) |
| `cas_rn` | Chemical Abstracts Service Registry Number (where available) |
| `pubchem_id` | PubChem compound identifier (where available) |
| `mediadive_id` | MediaDive database identifier (future enhancement) |
| `ec_associations` | Semicolon-separated EC numbers for enzymes using this cofactor |
| `kegg_pathways` | Semicolon-separated KEGG pathway IDs |
| `metal_requirement` | Required metal ion (Fe, Zn, Cu, etc.) for metalloenzymes |
| `precursor_id` | ChEBI ID of biosynthetic precursor |
| `precursor_name` | Name of biosynthetic precursor (e.g., thiamine→TPP) |
| `skills_using` | Skills that use this cofactor in analysis |
| `agents_using` | Agents that use this cofactor for media design |
| `tools_using` | Tools/data files that reference this cofactor |
| `mp_medium_providers` | MP medium ingredients that provide this cofactor |
| `enzyme_examples` | Example enzymes requiring this cofactor |

## Cofactor Categories

### Vitamins and Vitamin-Derived Cofactors (14)
Organic compounds essential for enzyme function, often serving as coenzymes:
- **Thiamine pyrophosphate (TPP)** - Decarboxylation reactions
- **Biotin** - Carboxylation reactions
- **Cobalamin (B12)** - Methylation and rearrangement reactions
- **Pyridoxal phosphate (PLP)** - Amino acid metabolism
- **Riboflavin, FMN, FAD** - Redox reactions
- **Niacin** - NAD+/NADH precursor
- **Pantothenic acid** - Coenzyme A precursor
- **Folate, Tetrahydrofolate** - One-carbon transfer
- **Menaquinone (K2)** - Electron transport
- **Ubiquinone (CoQ)** - Electron transport
- **Lipoic acid** - Acyl transfer

### Metal Cofactors and Metalloenzymes (19)
Metal ions and metal-containing prosthetic groups:
- **Iron cofactors (5):** Fe-S clusters, heme variants (a, b, c, o), iron ion
- **Essential trace metals (5):** Zinc ion, Copper ion, Magnesium ion, Calcium ion, Manganese ion
- **Specialized metals (4):** Molybdenum cofactor, Cobalt ion, Nickel ion, Tungsten ion
- **Lanthanides (5):** Individual rare earth elements:
  - Lanthanum (La) - CHEBI:33336
  - Cerium (Ce) - CHEBI:33369
  - Neodymium (Nd) - CHEBI:33372
  - Praseodymium (Pr) - CHEBI:49828
  - Dysprosium (Dy) - CHEBI:33377

### Nucleotide-Based Cofactors (8)
Nucleotide-derived cofactors in redox and energy transfer:
- **NAD+, NADH** - Redox reactions
- **NADP+, NADPH** - Reductive biosynthesis
- **ATP, ADP** - Energy transfer
- **GTP, CTP, UTP** - Biosynthetic reactions

### Energy Transfer Cofactors (6)
Group transfer and energy metabolism:
- **Coenzyme A, Acetyl-CoA** - Acyl group transfer
- **S-adenosylmethionine (SAM)** - Methyl group transfer
- **PAPS** - Sulfate transfer
- **cAMP, cGMP** - Signaling molecules

### Other Specialized Cofactors (13)
Unique prosthetic groups for specialized pathways:
- **PQQ (pyrroloquinoline quinone)** - Bacterial dehydrogenases
- **Methanogen cofactors:** MFR, H4MPT, CoM, CoB, F420, methanophenazine
- **BCCP** - Biotin carboxyl carrier protein
- **Retinal** - Light sensing
- **Heme d1, Siroheme** - Specialized redox reactions
- **Mycofactocin** - Mycobacterial metabolism

## Usage in Framework

### Agents
- **CofactorMediaAgent**: Main agent for cofactor requirement analysis
  - Loads cofactor hierarchy
  - Maps EC numbers to cofactors
  - Identifies missing cofactors in media formulations
  - Recommends ingredient supplements

- **GenomeFunctionAgent**: Integrates cofactor requirements with genome annotations
  - Links predicted enzyme functions to cofactor needs
  - Identifies gaps in cofactor supply for predicted metabolic pathways

### Skills
- **AnalyzeCofactorsSkill**: Wraps CofactorMediaAgent for high-level analysis
  - Extracts EC numbers from genome annotations
  - Maps to required cofactors
  - Identifies gaps in MP medium

### Data Files
- `src/microgrowagents/data/cofactor_hierarchy.yaml` - Primary source (56 cofactors)
- `src/microgrowagents/data/ec_to_cofactor_map.yaml` - EC-to-cofactor mappings (68 patterns)
- `data/processed/ingredient_cofactor_mapping.csv` - MP medium ingredient mapping

## Rare Earth Elements (Lanthanides)

Lanthanides are increasingly recognized as essential cofactors for methylotrophic bacteria. The framework includes 5 individual lanthanide elements:
| Element | Symbol | CHEBI ID | MP Medium Provider |
|---------|--------|----------|-------------------|
| Lanthanum | La | CHEBI:33336 | - |
| Cerium | Ce | CHEBI:33369 | - |
| Neodymium | Nd | CHEBI:33372 | Neodymium (III) chloride hexahydrate |
| Praseodymium | Pr | CHEBI:49828 | Praseodymium (III) chloride hexahydrate |
| Dysprosium | Dy | CHEBI:33377 | - |

All individual lanthanides share the same EC associations (1.1.2.7, 1.1.2.8, 1.1.2.9) as they function interchangeably in XoxF-MDH enzymes.

### Why Lanthanides Matter

Methylotrophic bacteria like *Methylorubrum extorquens* AM1 have dual methanol dehydrogenase (MDH) systems:
1. **MxaF-MDH**: Calcium-dependent, uses PQQ as cofactor (lanthanide-independent)
2. **XoxF-MDH**: Lanthanide-dependent, uses PQQ and rare earth elements (Ln³⁺)

The XoxF-MDH pathway typically shows:
- Higher catalytic efficiency
- Enhanced growth rates in presence of lanthanides
- Competitive advantage when lanthanides available

This dual pathway makes lanthanide availability a key experimental variable in the MicroGrowAgents v13+ designs.

## Data Sources

### Primary Sources
1. **ChEBI** - Chemical Entities of Biological Interest
   - Citation: Hastings J, et al. (2016) Nucleic Acids Research. 44(D1):D1214-D1219
   - DOI: 10.1093/nar/gkv1031
   - URL: https://www.ebi.ac.uk/chebi/

2. **KEGG** - Kyoto Encyclopedia of Genes and Genomes
   - Citation: Kanehisa M, et al. (2023) Nucleic Acids Research. 51(D1):D587-D592
   - DOI: 10.1093/nar/gkac963
   - URL: https://www.genome.jp/kegg/

3. **EC Nomenclature** - Enzyme Commission
   - Citation: McDonald AG, et al. (2009) Nucleic Acids Research. 37:D593-D597
   - DOI: 10.1093/nar/gkn582
   - URL: https://www.qmul.ac.uk/sbcs/iubmb/enzyme/

4. **BRENDA** - BRaunschweig ENzyme DAtabase
   - Citation: Jeske L, et al. (2019) Nucleic Acids Research. 47(D1):D542-D549
   - DOI: 10.1093/nar/gky1048
   - URL: https://www.brenda-enzymes.org/

### Supporting Sources
- **MetaCyc**: Pathway-cofactor relationships
- **UniProt**: Enzyme examples and cofactor annotations
- **Reactome**: Cofactor reaction roles

## Example Queries

### Find all vitamin-derived cofactors:
```bash
awk -F'\t' '$2 == "vitamins"' data/references/cofactors_complete.tsv | cut -f1,3
```

### Find cofactors with EC associations:
```bash
awk -F'\t' '$10 != ""' data/references/cofactors_complete.tsv | cut -f1,10
```

### List all metal cofactors:
```bash
cut -f1,3 data/references/cofactors_metals.tsv
```

### Find cofactors provided by MP medium:
```bash
awk -F'\t' '$18 != ""' data/references/cofactors_complete.tsv | cut -f1,18
```

### Get lanthanide cofactor details:
```bash
grep -i lanthanide data/references/cofactors_complete.tsv | cut -f1-6
```

## Regenerating References

The reference files are reproducible from source data:

```bash
# Regenerate from source YAML and mappings
just generate-cofactor-reference

# Verify output
head data/references/cofactors_complete.tsv
wc -l data/references/cofactors_complete.tsv  # Should be 61 (60 + header)
wc -l data/references/cofactors_metals.tsv     # Should be 20 (19 + header)

# Check CHEBI coverage (should be 100%)
cut -f6 data/references/cofactors_complete.tsv | grep -c "CHEBI:"  # Should be 60

# Verify all lanthanides in metals subset (should be 5)
grep -E "(lanthanum|cerium|neodymium|praseodymium|dysprosium)" data/references/cofactors_metals.tsv
```

### Refreshing a legacy metal reference

**Freeze warning (#968, #1036):** keep the pinned reference files and retained validation
report unchanged before submission. The refresh below changes identifiers; defer installing
its output, regenerating related tables, or changing any input-manifest hash until the
post-submission release. Use an isolated working directory for validation. The default
enhancement command refuses to replace an existing validation report (#1035).

An older `cofactors_metals_v1.txt` may retain IDs corrected in the maintained hierarchy
(#816). Create a separate replacement without regenerating other reference data:

```bash
uv run python scripts/validate_enhance_cofactors_metals.py \
  --refresh-chebi-ids data/references/cofactors_metals_v1.txt /tmp/cofactors_metals_refreshed.tsv
```

The command changes only ChEBI IDs, retaining row order, columns, and other cell values.
It validates every cofactor against `src/microgrowagents/data/cofactor_hierarchy.yaml`
and refuses unknown or duplicate cofactors, malformed tables, and existing output paths.
The adjacent `.provenance.json` records input, hierarchy, and output hashes and each ID
change. Review that record and preserve the original table before installing the verified
replacement. An already current input produces no ID changes and retains its bytes.

## Coverage Statistics

**Current Coverage (as of generation):**
- **CHEBI IDs:** 60/60 (100.0%)
- **CAS-RN:** 0/60 (0.0%) - Future enhancement
- **PubChem IDs:** 0/60 (0.0%) - Future enhancement
- **EC Associations:** ~50/60 (83.3%) - Where applicable
- **KEGG Pathways:** ~45/60 (75.0%) - Where applicable
- **MP Medium Providers:** ~27/60 (45.0%) - Where ingredients provide cofactor
- **Lanthanides:** 5 individual elements (La, Ce, Nd, Pr, Dy)

## Future Enhancements

1. **MediaDive Integration**: Add mediadive_id column when MediaDive ontology mappings available
2. **CAS-RN Coverage**: Expand CAS-RN coverage via PubChem API or ChEBI downloads
3. **Formula Extraction**: Parse ChEBI API for missing chemical formulas
4. **Usage Tracking**: More sophisticated code analysis to track cofactor usage across all agents/skills
5. **Biosynthesis Pathways**: Link to pathway visualization for cofactor biosynthesis
6. **Concentration Ranges**: Add typical concentration ranges for each cofactor in bacterial media
7. **Organism-Specific Requirements**: Annotate which cofactors are essential vs facultative for different organisms

## Related Documentation

- [AGENTS_SKILLS_TOOLS.md](AGENTS_SKILLS_TOOLS.md) - Complete agent/skill/tool reference
- [OPTIMIZATION_GUIDE.md](OPTIMIZATION_GUIDE.md) - Experimental design optimization
- [Project status](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/STATUS.md)

## Citation

If using this cofactor reference in publications, please cite:

```
MicroGrowAgents Cofactor Reference (2026)
Generated from ChEBI, KEGG, and EC databases
Available at: https://github.com/CultureBotAI/MicroGrowAgents-release
```

And cite the primary databases used (ChEBI, KEGG, EC, BRENDA - see Data Sources above).
