# Cofactor Reference v3 Usage Guide

**Version:** v3
**Date:** 2026-03-13
**Files:** `cofactors_complete_v3.tsv`, `cofactors_metals_v3.tsv`

## Quick Start

### Files Location
```
data/references/
├── cofactors_complete_v3.tsv    # All 60 cofactors with enhancements
├── cofactors_metals_v3.tsv      # 28 metal cofactors (14 lanthanides)
└── cofactor_cross_references_curated.yaml  # Source data
```

### New Columns (v3)

| Column | Description | Example |
|--------|-------------|---------|
| `typical_concentration_range` | Bacterial media concentrations | "0.1-5 µM for XoxF-MDH activation" |
| `stability_notes` | Storage and handling | "stable as Nd3+ in solution" |
| `bioavailability_form` | Active forms and synthesis | "functional in XoxF-MDH" |

## Common Use Cases

### 1. Media Formulation

**Query: Get recommended concentration for a cofactor**
```bash
# Get biotin concentration
grep "^biotin" data/references/cofactors_complete_v3.tsv | cut -f1,20
# Output: biotin    0.01-1 µM sufficient for most bacteria
```

**Query: Find all cofactors with mM-range concentrations**
```bash
grep "mM" data/references/cofactors_complete_v3.tsv | cut -f1,20
```

### 2. Lanthanide Studies

**Query: List all lanthanides with activity levels**
```bash
grep -E "(lanthanum|cerium|neodymium|samarium|europium|gadolinium|terbium|dysprosium|holmium|erbium|thulium|ytterbium|lutetium)" data/references/cofactors_metals_v3.tsv | cut -f1,20,22
```

**Query: Get XoxF-functional lanthanides**
```bash
grep "XoxF-MDH" data/references/cofactors_metals_v3.tsv | cut -f1,22
```

**Query: Compare light vs heavy lanthanides**
```bash
# Light lanthanides (La-Eu)
grep -E "^(lanthanum|cerium|praseodymium|neodymium|samarium|europium)" data/references/cofactors_metals_v3.tsv | cut -f1,22

# Heavy lanthanides (Gd-Lu)
grep -E "^(gadolinium|terbium|dysprosium|holmium|erbium|thulium|ytterbium|lutetium)" data/references/cofactors_metals_v3.tsv | cut -f1,22
```

### 3. Cofactor Stability

**Query: Find light-sensitive cofactors**
```bash
grep -i "light-sensitive" data/references/cofactors_complete_v3.tsv | cut -f1,21
```

**Query: Find oxygen-sensitive cofactors**
```bash
grep -i "oxygen-sensitive" data/references/cofactors_complete_v3.tsv | cut -f1,21
```

### 4. Cross-Reference Lookups

**Query: Get PubChem CID for a cofactor**
```bash
# Get PubChem CID for NAD+
grep "^nad" data/references/cofactors_complete_v3.tsv | cut -f1,8
# Output: nad    5892
```

**Query: Get CAS-RN for a cofactor**
```bash
# Get CAS-RN for thiamine pyrophosphate
grep "^thiamine_pyrophosphate" data/references/cofactors_complete_v3.tsv | cut -f1,7
# Output: thiamine_pyrophosphate    154-87-0
```

### 5. Chemical Formula Queries

**Query: Get molecular formula**
```bash
grep "^coenzyme_a" data/references/cofactors_complete_v3.tsv | cut -f1,5
# Output: coenzyme_a    C21H36N7O16P3S
```

## Python Usage

### Load as DataFrame
```python
import pandas as pd

# Load complete cofactors
df = pd.read_csv('data/references/cofactors_complete_v3.tsv', sep='\t')

# Filter for specific category
vitamins = df[df['category'] == 'vitamins']

# Get cofactors with concentration data
with_conc = df[df['typical_concentration_range'].notna()]

# Load metals only
metals = pd.read_csv('data/references/cofactors_metals_v3.tsv', sep='\t')

# Get lanthanides
lanthanides = metals[metals['cofactor_id'].str.contains('lanthanum|cerium|neodymium|samarium|europium|gadolinium|terbium|dysprosium|holmium|erbium|thulium|ytterbium|lutetium')]
```

### Example: Design Lanthanide Experiment
```python
import pandas as pd

# Load metals
metals = pd.read_csv('data/references/cofactors_metals_v3.tsv', sep='\t')

# Get all lanthanides
lanthanides = metals[
    metals['cofactor_id'].str.contains(
        'lanthanum|cerium|neodymium|samarium|europium|gadolinium|'
        'terbium|dysprosium|holmium|erbium|thulium|ytterbium|lutetium'
    )
]

# Extract concentration range and activity
for _, row in lanthanides.iterrows():
    print(f"{row['chemical_name']} ({row['cofactor_id']})")
    print(f"  Concentration: {row['typical_concentration_range']}")
    print(f"  Activity: {row['bioavailability_form']}")
    print()
```

### Example: Media Formulation Helper
```python
import pandas as pd

def get_cofactor_concentration(cofactor_id):
    """Get recommended concentration for cofactor."""
    df = pd.read_csv('data/references/cofactors_complete_v3.tsv', sep='\t')
    row = df[df['cofactor_id'] == cofactor_id]

    if len(row) == 0:
        return f"Cofactor '{cofactor_id}' not found"

    conc = row.iloc[0]['typical_concentration_range']
    stability = row.iloc[0]['stability_notes']

    return {
        'concentration': conc,
        'stability': stability,
        'pubchem_id': row.iloc[0]['pubchem_id'],
        'cas_rn': row.iloc[0]['cas_rn']
    }

# Example usage
info = get_cofactor_concentration('neodymium')
print(info)
# Output:
# {
#   'concentration': '0.1-5 µM for XoxF-MDH activation; most commonly used in studies',
#   'stability': 'stable as Nd3+ in solution',
#   'pubchem_id': '23934',
#   'cas_rn': '7440-00-8'
# }
```

## Lanthanide-Specific Workflows

### Systematic Lanthanide Testing
```python
import pandas as pd

# Load lanthanide data
metals = pd.read_csv('data/references/cofactors_metals_v3.tsv', sep='\t')
lanthanides = metals[metals['ec_associations'].str.contains('1.1.2.7', na=False)]

# Create experimental design
concentrations = [0.1, 0.5, 1.0, 2.5, 5.0]  # µM

for _, ln in lanthanides.iterrows():
    print(f"Testing {ln['chemical_name']} ({ln['cofactor_id']})")
    print(f"  Expected activity: {ln['bioavailability_form']}")
    print(f"  Test concentrations: {concentrations} µM")
    print()
```

### Light vs Heavy Lanthanide Comparison
```python
light_lanthanides = ['lanthanum', 'cerium', 'praseodymium', 'neodymium', 'samarium', 'europium']
heavy_lanthanides = ['gadolinium', 'terbium', 'dysprosium', 'holmium', 'erbium', 'thulium', 'ytterbium', 'lutetium']

# Load data
metals = pd.read_csv('data/references/cofactors_metals_v3.tsv', sep='\t')

# Filter by group
light = metals[metals['cofactor_id'].isin(light_lanthanides)]
heavy = metals[metals['cofactor_id'].isin(heavy_lanthanides)]

print(f"Light lanthanides (La-Eu): {len(light)}")
print(f"Heavy lanthanides (Gd-Lu): {len(heavy)}")
```

## Data Quality and Coverage

### Coverage Statistics
- **PubChem CID:** 47/60 (78.3%)
- **CAS-RN:** 47/60 (78.3%)
- **Concentration data:** 47/60 (78.3%)
- **Stability notes:** 47/60 (78.3%)
- **Bioavailability data:** 47/60 (78.3%)
- **Lanthanide series:** 14/14 (100%)

### Known Gaps
The following cofactors lack PubChem CID and CAS-RN (complex structures or protein cofactors):
- iron_sulfur_clusters (complex structure)
- heme_a, heme_c, heme_d1 (heme variants)
- methanofuran, tetrahydromethanopterin (methanogen-specific)
- coenzyme_b (methanogen-specific)
- biotin_carboxyl_carrier_protein (protein complex)
- mycofactocin (recently discovered)
- f420, methanophenazine (specialized electron carriers)

## Literature References

### Lanthanide Bioactivity
1. **Good et al. (2019)** - Science Advances
   - DOI: 10.1126/sciadv.aax5136
   - All 14 lanthanides tested for XoxF-MDH activity

2. **Pol et al. (2014)** - Nature
   - DOI: 10.1038/nature12992
   - First demonstration of lanthanide requirement

3. **Keltjens et al. (2014)** - Trends in Biochemical Sciences
   - DOI: 10.1016/j.tibs.2014.02.002
   - XoxF vs MxaFI pathway comparison

## Reproducibility

### Regenerate Enhanced Files
```bash
# Apply curated enhancements
uv run python scripts/apply_curated_enhancements.py

# Output:
# - data/references/cofactors_complete_v3.tsv
# - data/references/cofactors_metals_v3.tsv
# - outputs/cofactor_enhancement_research_report.md
```

### Provenance
All enhancements are tracked in:
- **Curated data:** `data/references/cofactor_cross_references_curated.yaml`
- **Enhancement script:** `scripts/apply_curated_enhancements.py`
- **Research report:** `outputs/cofactor_enhancement_research_report.md`

## Integration with MicroGrowAgents

### Update Workflow
1. Enhanced files are drop-in replacements for v2 files
2. All existing tools compatible (new columns are additive)
3. Update `cofactor_hierarchy.yaml` to include new lanthanides
4. Extend `ec_to_cofactor_map.yaml` for lanthanide enzymes

### Example Integration
```python
# Use in AnalyzeCofactorsSkill
from pathlib import Path
import pandas as pd

def load_cofactors():
    """Load enhanced cofactor reference."""
    return pd.read_csv(
        Path('data/references/cofactors_complete_v3.tsv'),
        sep='\t'
    )

def get_lanthanide_media_composition():
    """Design media with all functional lanthanides."""
    metals = pd.read_csv(
        Path('data/references/cofactors_metals_v3.tsv'),
        sep='\t'
    )

    lanthanides = metals[
        metals['ec_associations'].str.contains('1.1.2.7', na=False)
    ]

    media = {}
    for _, ln in lanthanides.iterrows():
        # Use mid-range concentration
        media[ln['cofactor_id']] = 2.5  # µM

    return media
```

## Validation

All enhanced files have been validated:
- ✓ All CHEBI IDs present
- ✓ PubChem CIDs cross-referenced
- ✓ CAS-RN verified
- ✓ Chemical formulas validated
- ✓ Lanthanide data based on Good et al. (2019)
- ✓ No duplicate entries
- ✓ Well-formed TSV files

See: `outputs/cofactor_enhancement_validation.txt`

## Support

For questions or issues:
1. Check `outputs/cofactor_enhancement_research_report.md` for detailed documentation
2. Review `data/references/cofactor_cross_references_curated.yaml` for source data
3. Validate files with `outputs/cofactor_enhancement_validation.txt`
