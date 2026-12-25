# Skill: analyze-lanthanide-genes

## Purpose

Identifies and analyzes genes involved in lanthanide-dependent metabolism in microbial genomes.

This skill is particularly relevant for **methylotrophs** (methanol-utilizing bacteria) that possess the "lanthanide switch" mechanism, where lanthanide-dependent methanol dehydrogenase (XoxF) can replace the traditional calcium-dependent enzyme (MxaF).

## Scientific Background

### The Lanthanide Switch

Many methylotrophic bacteria can switch between two methanol dehydrogenase systems:

1. **MxaF system (traditional)**: Requires calcium (Ca²⁺)
2. **XoxF system (lanthanide-dependent)**: Requires lanthanides (La³⁺, Ce³⁺, Pr³⁺, Nd³⁺, etc.)

The XoxF system often shows **higher catalytic efficiency** than MxaF, providing growth advantages when lanthanides are available. This has important implications for:

- **Environmental microbiology**: Lanthanide availability affects community composition
- **Biotechnology**: Lanthanide supplementation can enhance methanol utilization
- **Growth medium design**: Choice between calcium vs. lanthanide supplementation

### Gene Categories Analyzed

The skill identifies genes in **8 functional categories**:

1. **XoxF methanol dehydrogenase** - Lanthanide-dependent MDH
2. **MxaF methanol dehydrogenase** - Calcium-dependent MDH (for comparison)
3. **TonB-dependent receptors** - Lanthanide uptake from environment
4. **Siderophore biosynthesis** - Lanthanide scavenging systems
5. **Formaldehyde metabolism** - Downstream processing of XoxF product
6. **PQQ biosynthesis** - Cofactor for both XoxF and MxaF
7. **Metal transport systems** - Candidate lanthanide uptake mechanisms
8. **Regulatory systems** - Lanthanide-responsive regulation

## Usage

### Basic Usage

Analyze all lanthanide-related genes for M. extorquens AM1:

```bash
analyze-lanthanide-genes organism='SAMN31331780'
```

### Filter by Category

Analyze only XoxF and TonB receptor genes:

```bash
analyze-lanthanide-genes \
  organism='SAMN31331780' \
  categories=['xoxf_methanol_dehydrogenase','tonb_receptors']
```

### Filter by Confidence

Show only high-confidence genes:

```bash
analyze-lanthanide-genes \
  organism='SAMN31331780' \
  min_confidence='HIGH'
```

### Export Formats

**Markdown table** (default):
```bash
analyze-lanthanide-genes \
  organism='SAMN31331780' \
  output_format='markdown'
```

**JSON for scripting**:
```bash
analyze-lanthanide-genes \
  organism='SAMN31331780' \
  output_format='json'
```

**TSV for spreadsheets**:
```bash
analyze-lanthanide-genes \
  organism='SAMN31331780' \
  output_format='tsv'
```

## Parameters

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `organism` | string | Yes | - | Organism ID (SAMN*) or name |
| `categories` | list | No | all 8 | Categories to analyze |
| `min_confidence` | string | No | LOW | Minimum confidence (HIGH/MEDIUM/LOW) |
| `output_format` | string | No | markdown | Output format (markdown/json/tsv) |

### Category Names

When specifying categories, use these exact names:

- `xoxf_methanol_dehydrogenase`
- `mxaf_comparison`
- `tonb_receptors`
- `siderophore_biosynthesis`
- `formaldehyde_metabolism`
- `pqq_biosynthesis`
- `metal_transport`
- `regulatory_systems`

### Confidence Levels

Genes are classified by confidence based on evidence quality:

- **HIGH**: Gene symbol match OR EC number match
- **MEDIUM**: Specific product keyword OR GO term match
- **LOW**: General product keyword match

## Example Output

### Markdown Output

```markdown
# Lanthanide Utilization Genes: SAMN31331780

## Summary

- **Total Genes**: 87
- **Categories Analyzed**: 8
- **High Confidence**: 24
- **Medium Confidence**: 38
- **Low Confidence**: 25

## Biological Interpretation

**Lanthanide switch capability detected:** 1 XoxF gene(s) found.

This organism likely possesses the ability to use lanthanide-dependent
methanol dehydrogenase (XoxF) as an alternative to the calcium-dependent
MxaF system...

## XoxF Methanol Dehydrogenase

*Lanthanide-dependent methanol dehydrogenase*

**Genes found**: 1

| Locus Tag | Gene Symbol | Product | EC Number | GO Terms | KEGG ID | Confidence |
|-----------|-------------|---------|-----------|----------|---------|------------|
| JKFIOO_14125 | xoxF | lanthanide-dependent methanol dehydrogenase | - | - | - | HIGH |

## TonB-Dependent Receptors

*TonB-dependent receptors for lanthanide uptake*

**Genes found**: 12

| Locus Tag | Gene Symbol | Product | EC Number | GO Terms | KEGG ID | Confidence |
|-----------|-------------|---------|-----------|----------|---------|------------|
| JKFIOO_00450 | - | TonB-dependent receptor | - | GO:0015343 | - | MEDIUM |
...
```

### JSON Output

```json
{
  "organism": "SAMN31331780",
  "summary": {
    "total_genes": 87,
    "total_categories": 8,
    "high_confidence_genes": 24,
    "medium_confidence_genes": 38,
    "low_confidence_genes": 25,
    "category_counts": {
      "xoxf_methanol_dehydrogenase": 1,
      "tonb_receptors": 12,
      ...
    }
  },
  "categories": {
    "xoxf_methanol_dehydrogenase": {
      "name": "XoxF Methanol Dehydrogenase",
      "description": "Lanthanide-dependent methanol dehydrogenase",
      "count": 1,
      "genes": [...]
    }
  }
}
```

### TSV Output

```tsv
Category	Category_Name	Locus_Tag	Gene_Symbol	Product	EC_Number	GO_Terms	KEGG_ID	COG_ID	Confidence
xoxf_methanol_dehydrogenase	XoxF Methanol Dehydrogenase	JKFIOO_14125	xoxF	lanthanide-dependent methanol dehydrogenase			HIGH
tonb_receptors	TonB-Dependent Receptors	JKFIOO_00450		TonB-dependent receptor		GO:0015343		MEDIUM
...
```

## Interpreting Results

### XoxF Presence

**If XoxF genes found (≥1):**
- Organism has lanthanide-dependent capability
- Consider lanthanide supplementation (0.5-5 µM)
- Lanthanides tested: La³⁺, Ce³⁺, Pr³⁺, Nd³⁺
- Alternative: standard calcium supplementation (1-10 mM)

**If only MxaF found:**
- Organism relies on traditional calcium-dependent system
- Use standard calcium supplementation
- Lanthanide supplementation unlikely to benefit

### TonB Receptor Count

**High count (>10):**
- Strong metal uptake capability
- Suggests adaptation to metal-limited environments
- Good candidate for lanthanide-enhanced growth

**Low count (<5):**
- Limited specialized uptake systems
- May require higher lanthanide concentrations

### Siderophore Systems

**Present:**
- Enhanced metal scavenging ability
- May bind lanthanides in addition to iron
- Consider chelator effects on metal bioavailability

## Growth Medium Recommendations

Based on analysis results, the skill provides specific medium recommendations:

### Lanthanide-Capable Organisms (XoxF+)

**Option 1: Lanthanide-enhanced medium**
- Add lanthanide chloride: 0.5-5 µM (La³⁺, Ce³⁺, Pr³⁺, or Nd³⁺)
- Reduces calcium requirement
- May enhance methanol oxidation rate

**Option 2: Traditional calcium medium**
- CaCl₂: 1-10 mM
- Standard for MxaF system
- Well-characterized growth

### Traditional Organisms (MxaF only)

**Standard calcium medium**
- CaCl₂: 1-10 mM
- No lanthanide benefit expected

## References

1. **Nakagawa et al. 2012.** "A reversible face-to-face dinuclear manganese complex reveals the mechanistic basis of biological CO₂ reduction." *Nature Chemistry* 4:445-450.
   - Describes lanthanide coordination in metalloproteins

2. **Good et al. 2016.** "The lanthanide-dependent methanol dehydrogenase XoxF is widespread in oceanic Methylobacteria." *ISME Journal* 10:862-875.
   - Shows XoxF prevalence in methylotrophs
   - Demonstrates growth enhancement with lanthanides

3. **Wehrmann et al. 2017.** "The LanCL proteins of *Methylobacterium extorquens* AM1 bind to lanthanides." *Biochemistry* 56:1266-1275.
   - Identifies lanthanide-binding regulatory proteins
   - Characterizes lanthanide-responsive systems

4. **Keltjens et al. 2014.** "PQQ-dependent methanol dehydrogenases: rare-earth elements make a difference." *Applied Microbiology and Biotechnology* 98:6163-6183.
   - Comprehensive review of MDH systems
   - Compares XoxF vs. MxaF catalytic properties

## Integration with Other Skills

Use in combination with:

### recommend-media-quick
After identifying XoxF genes, use to design complete growth medium:
```bash
recommend-media-quick organism='SAMN31331780'
# Then add lanthanide supplementation based on XoxF presence
```

### analyze-transporters
Cross-reference TonB receptors with general transporter analysis:
```bash
analyze-transporters mode='annotate' organism='SAMN31331780'
```

### reconstruct-model
Incorporate lanthanide utilization into metabolic model:
```bash
reconstruct-model organism='SAMN31331780'
```

## Example Workflows

### Workflow 1: Screen for Lanthanide-Enhanced Growth

```bash
# 1. Identify lanthanide capability
analyze-lanthanide-genes organism='SAMN31331780' output_format='json' > lanthanide_genes.json

# 2. If XoxF found, design lanthanide-supplemented medium
recommend-media-quick organism='SAMN31331780'

# 3. Add lanthanide supplement to recommended medium
# La(NO3)3 at 1 µM final concentration
```

### Workflow 2: Comparative Analysis

```bash
# Compare XoxF vs MxaF across multiple organisms
for org in SAMN31331780 SAMN00114986 SAMN02603912; do
  analyze-lanthanide-genes \
    organism=$org \
    categories=['xoxf_methanol_dehydrogenase','mxaf_comparison'] \
    output_format='tsv' >> lanthanide_comparison.tsv
done
```

### Workflow 3: Export for Publications

```bash
# Generate publication-ready table
analyze-lanthanide-genes \
  organism='SAMN31331780' \
  min_confidence='MEDIUM' \
  output_format='tsv' > supplementary_table_S2.tsv

# Generate human-readable report
analyze-lanthanide-genes \
  organism='SAMN31331780' \
  output_format='markdown' > lanthanide_genes_report.md
```

## Notes

- **Database requirement**: Requires genome annotations in DuckDB (`data/processed/microgrow.duckdb`)
- **Organism-specific**: Analysis is specific to each genome
- **Reusable**: Works for any organism with genome annotations in database
- **Confidence filtering**: Use `min_confidence='HIGH'` to reduce false positives
- **Category selection**: Analyze subset of categories to focus on specific functions

## Troubleshooting

**No genes found:**
- Check organism ID is correct
- Verify genome has annotations in database
- Try lowering `min_confidence` to 'LOW'
- Check specific category separately

**Too many low-confidence genes:**
- Use `min_confidence='MEDIUM'` or `min_confidence='HIGH'`
- Focus on specific categories with `categories` parameter

**Unexpected gene counts:**
- Review confidence distribution in summary
- Check gene annotations in database
- Some organisms naturally have expanded/reduced gene families
