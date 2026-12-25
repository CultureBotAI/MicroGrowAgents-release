---
name: fba-gene-knockout-lanthanophore
description: FBA single-gene deletion screen to identify knockouts that increase carbon flux toward lanthanophore (methylolanthanin) biosynthesis in M. extorquens AM1
category: analysis
requires_database: false
requires_internet: false
version: 1.0.0
---

# FBA Gene Knockout — Lanthanophore Flux

Uses **COBRApy single-gene deletion analysis** to screen every gene in the
*M. extorquens* AM1 metabolic model and rank those whose knockout redirects
carbon flux toward lanthanophore (methylolanthanin) biosynthesis.

## Scientific Context

**Methylolanthanin** is a peptidic hydroxamate-type lanthanophore secreted by
*M. extorquens* AM1. It chelates lanthanide ions (La³⁺, Ce³⁺, Nd³⁺) and
delivers them to the XoxF methanol dehydrogenase active site.

Key biology:
- Induced by low iron (≤1 µM Fe) — Fe limitation triggers its biosynthesis
- Precursors: glycine, serine, acetyl-CoA (IucA/IucC-type hydroxamate synthase)
- Secreted and then re-imported with bound lanthanide via TonB-dependent receptors
- Methylolanthanin is **not yet in standard metabolic databases** (recently discovered)
  so the skill uses a proxy demand reaction built from known biosynthesis precursors

**Goal:** Identify single gene deletions that:
1. Maintain ≥10% of wild-type growth (viable strains only)
2. Increase flux through the siderophore/hydroxamate branch (lanthanophore proxy)

## Usage

```python
from microgrowagents.skills.analysis.fba_gene_deletion_lanthanophore import (
    FBAGeneDeletionLanthanophoreSkill
)

skill = FBAGeneDeletionLanthanophoreSkill()
result = skill.execute(
    model_path="data/processed/models/cobrapy/SAMN31331780_gapfilled_model.xml",
    medium="MP",
    min_growth_fraction=0.10,
    min_flux_fold=1.1,
    output_tsv="outputs/lanthanophore_ko_candidates.tsv",
)

candidates = result["data"]["candidates"]
for c in candidates[:5]:
    print(f"{c['rank']:2d}. {c['gene_id']:20s}  growth={c['growth_fraction']:.2f}  "
          f"flux_fold={c['flux_fold_change']:.2f}  status={c['status']}")
```

### CLI

```bash
# Default run on MP medium
uv run microgrowagents fba-gene-knockout-lanthanophore

# Iron-limited (induces lanthanophore naturally)
uv run microgrowagents fba-gene-knockout-lanthanophore --medium MP_low_Fe

# Custom model and stricter growth cutoff
uv run microgrowagents fba-gene-knockout-lanthanophore \
  --model_path data/processed/models/cobrapy/SAMN31331780_gapfilled_model.xml \
  --min_growth_fraction 0.25 \
  --min_flux_fold 1.5 \
  --output_tsv outputs/lanthanophore_ko_candidates.tsv
```

## Parameters

| Parameter | Type | Default | Description |
|---|---|---|---|
| `model_path` | str | Auto (gapfilled SAMN31331780) | Path to SBML metabolic model |
| `medium` | str | `"MP"` | `"MP"` or `"MP_low_Fe"` (iron-limited) |
| `min_growth_fraction` | float | `0.10` | Minimum retained growth vs WT (0–1) |
| `min_flux_fold` | float | `1.1` | Minimum lanthanophore flux fold-increase |
| `output_tsv` | str | None | Optional path for ranked TSV output |

### `medium` options

| Value | Description |
|---|---|
| `MP` | Standard MP medium (iron at normal level ~18 µM) |
| `MP_low_Fe` | MP with iron restricted to ~1 µM — mimics lanthanophore-inducing condition |

## Output

```json
{
  "success": true,
  "data": {
    "wt_growth_rate": 0.312,
    "wt_lanthanophore_flux": 0.004,
    "proxy_reaction_added": true,
    "num_genes_screened": 847,
    "num_candidates": 23,
    "candidates": [
      {
        "rank": 1,
        "gene_id": "JKFIOO_14200",
        "gene_name": "fhuA",
        "growth_fraction": 0.82,
        "ko_growth_rate": 0.256,
        "lanthanophore_flux_wt": 0.004,
        "lanthanophore_flux_ko": 0.031,
        "flux_fold_change": 7.75,
        "status": "CANDIDATE"
      }
    ],
    "all_deletions": [...]
  },
  "metadata": {
    "model_path": "...",
    "medium": "MP",
    "min_growth_fraction": 0.10,
    "min_flux_fold": 1.1,
    "proxy_rxn_id": "LANTHANOPHORE_DEMAND"
  }
}
```

### Candidate fields

| Field | Description |
|---|---|
| `rank` | Rank by flux_fold_change descending |
| `gene_id` | NCBI/Bakta gene locus tag |
| `gene_name` | Gene name or locus tag |
| `growth_fraction` | Retained growth / wild-type growth |
| `ko_growth_rate` | Growth rate after deletion (1/h) |
| `lanthanophore_flux_wt` | WT proxy flux (mmol/gDW/h) |
| `lanthanophore_flux_ko` | KO proxy flux (mmol/gDW/h) |
| `flux_fold_change` | ko_flux / wt_flux |
| `status` | `CANDIDATE`, `LETHAL`, `NEUTRAL`, `ANTAGONIST` |

### Status categories

| Status | Meaning |
|---|---|
| `CANDIDATE` | Viable deletion (growth ≥ threshold) AND improves lanthanophore flux |
| `LETHAL` | Deletion abolishes or severely impairs growth |
| `NEUTRAL` | Growth retained, no flux benefit |
| `ANTAGONIST` | Growth retained, but lanthanophore flux decreases |

## Proxy Reaction Design

Because methylolanthanin is not in BIGG/ModelSEED databases, the skill:

1. **Searches for existing siderophore reactions** in the model (by keyword
   matching on reaction ID/name: `siderophore`, `hydroxamate`, `aerobactin`,
   `methylolanthanin`, `iuca`, `iucc`, …).
2. **If none found**, adds a `LANTHANOPHORE_DEMAND` reaction:

```
glycine + serine + acetyl-CoA + ATP
    → CoA + AMP + PPi
    + [methylolanthanin proxy secreted]
```

This captures the key carbon and nitrogen drains of IucA/IucC-type hydroxamate
biosynthesis. The `proxy_reaction_added` field in output confirms whether this
reaction was inserted.

## Workflow Integration

### Step 1 — Reconstruct / verify model

```bash
# Check model exists
ls data/processed/models/cobrapy/SAMN31331780_gapfilled_model.xml

# Reconstruct if missing
uv run microgrowagents reconstruct-model SAMN31331780 --tool carveme
```

### Step 2 — Run the screen

```bash
uv run microgrowagents fba-gene-knockout-lanthanophore \
  --medium MP_low_Fe \
  --output_tsv outputs/lanthanophore_ko_candidates.tsv
```

### Step 3 — Prioritise candidates for wetlab

High-priority deletions should have:
- `growth_fraction` ≥ 0.50 (minimal growth penalty)
- `flux_fold_change` ≥ 2.0 (strong flux redirection)
- Confirmed connection to competing pathways (check with `analyze-lanthanide-genes`)

### Step 4 — Cross-validate with lanthanide gene analysis

```python
from microgrowagents.agents.lanthanide_genes_agent import LanthanideGenesAgent

agent = LanthanideGenesAgent()
result = agent.find_lanthanide_genes(organism="SAMN31331780")
# Cross-reference candidate gene IDs with lanthanide pathway genes
```

## Biological Interpretation

Gene deletions that increase lanthanophore flux typically act by one of three mechanisms:

1. **Competing pathway removal** — Delete a gene that draws carbon away from the
   glycine/serine/acetyl-CoA pool (e.g., a competing hydroxamate consumer).

2. **Regulatory relief** — Delete a repressor that normally limits siderophore
   gene expression under iron-replete conditions.

3. **Iron recycling disruption** — Delete a ferrous iron importer so the cell
   perceives chronic iron limitation, constitutively activating lanthanophore
   biosynthesis (similar to the known low-Fe induction).

**Note on `MP_low_Fe`:** Running the screen under iron-limited medium (`MP_low_Fe`)
simulates the natural lanthanophore-induction state and typically reveals a
different, more relevant set of candidates than under normal iron.

## Limitations

- Methylolanthanin is modelled via a **proxy reaction**. Flux through this proxy
  correlates with, but does not directly equal, actual methylolanthanin titre.
- The current SBML models were reconstructed from sequence alone (CarveMe) and
  may lack lanthanophore-specific reactions. Gapfilling from literature is
  recommended before interpreting results.
- Single-gene deletions only; combinatorial effects not screened. Use the
  output as a shortlist for more detailed double-knockout or overexpression
  analyses.

## Related Skills

- `analyze-lanthanide-genes` — Identify XoxF, siderophore, and TonB genes
- `validate-media` — FBA growth validation on MP and variants
- `predict-growth-hybrid` — CUB+FBA growth rate before/after deletion
- `recommend-next-design` — Feed candidate gene deletions into next experiment

---

**Skill Type:** Analysis
**Implementation:** `src/microgrowagents/skills/analysis/fba_gene_deletion_lanthanophore.py`
**Tests:** `tests/test_agents/test_fba_gene_deletion_lanthanophore.py`
**Version:** 1.0.0
**Date:** 2026-04-14
