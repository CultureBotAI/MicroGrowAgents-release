#!/usr/bin/env python3
"""
Generate MP_plus_v2 ingredient recommendations with full KG-Microbe validation.

This script analyzes the KG-Microbe query results and generates comprehensive
ingredient recommendations with MediaDive validation sections.
"""

import json
from pathlib import Path
from typing import Dict, Any
import pandas as pd
from datetime import datetime

# Constants
INPUT_FILE = Path("data/designs/MP_plus/MP_plus_v2/kg_microbe_query_results_raw.json")
OUTPUT_DIR = Path("data/designs/MP_plus/MP_plus_v2")


def load_query_results() -> Dict[str, Any]:
    """Load the raw query results from JSON."""
    with open(INPUT_FILE, 'r') as f:
        return json.load(f)


def analyze_ingredient_for_recommendation(ingredient_name: str, query_data: Dict) -> Dict[str, Any]:
    """
    Analyze a single ingredient from query results and extract recommendation metadata.

    Returns dict with:
    - found_in_db: bool
    - concentration_range: tuple (min, max, avg, units) or None
    - num_media: int
    - organism_specific: bool (if found in M. extorquens media)
    - priority_upgrade: bool
    """
    # Check if found in database
    if not query_data.get('found', False):
        return {
            'found_in_db': False,
            'concentration_range': None,
            'num_media': 0,
            'organism_specific': False,
            'priority_upgrade': False,
            'note': 'No MediaDive precedent - FLAGGED as higher risk'
        }

    # Get concentration data (use first entry with most media)
    data_entries = query_data['data']
    if not data_entries:
        return {
            'found_in_db': False,
            'concentration_range': None,
            'num_media': 0,
            'organism_specific': False,
            'priority_upgrade': False
        }

    # Sort by num_media descending to get most common formulation
    sorted_entries = sorted(data_entries, key=lambda x: x['num_media'], reverse=True)
    primary_entry = sorted_entries[0]

    total_media = sum(entry['num_media'] for entry in data_entries)

    return {
        'found_in_db': True,
        'concentration_range': {
            'min': primary_entry['min_conc'],
            'avg': primary_entry['avg_conc'],
            'max': primary_entry['max_conc'],
            'std': primary_entry.get('std_dev'),
            'units': primary_entry['units']
        },
        'num_media': total_media,
        'primary_formulation': primary_entry['ingredient'],
        'organism_specific': False,  # Will be updated based on query 4
        'priority_upgrade': total_media >= 20,
        'note': f'High confidence (found in {total_media} media)' if total_media >= 20 else ''
    }


def generate_kg_microbe_query_results_md(results: Dict) -> str:
    """Generate kg_microbe_query_results.md document."""

    md = f"""# KG-Microbe Query Results for MP_plus_v2

**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

**Database:** {results['metadata']['database_path']}

**Query Count:** {results['metadata']['query_count']}

---

## Query Execution Summary

"""

    # Query 1 summary
    q1 = results['query_1_ingredient_concentrations']
    q1_found = sum(1 for v in q1.values() if v['found'])
    q1_total = len(q1)

    md += f"""### Query 1: Ingredient Concentration Ranges

**Coverage:** {q1_found}/{q1_total} ingredients found ({100*q1_found/q1_total:.1f}%)

**Ingredients Found:**

"""

    for ing_name, ing_data in q1.items():
        if ing_data['found']:
            total_media = ing_data['total_media']
            # Get most common formulation
            if ing_data['data']:
                sorted_data = sorted(ing_data['data'], key=lambda x: x['num_media'], reverse=True)
                primary = sorted_data[0]
                md += f"- **{ing_name}**: {total_media} media, "
                md += f"{primary['min_conc']:.2f}-{primary['max_conc']:.2f} {primary['units']} "
                md += f"(avg: {primary['avg_conc']:.2f})\n"

    md += "\n**Ingredients NOT Found:**\n\n"
    for ing_name, ing_data in q1.items():
        if not ing_data['found']:
            md += f"- {ing_name}\n"

    # Query 2 summary
    q2 = results['query_2_methylotroph_media']
    md += f"""

### Query 2: Methylotroph-Specific Media

**Count:** {q2['count']} media identified

**Sample Media (first 10):**

"""

    for media in q2['media'][:10]:
        md += f"- **{media['name']}** ({media['organism']}): {media['num_ingredients']} ingredients\n"

    # Query 3 summary
    q3 = results['query_3_ingredient_cooccurrence']
    md += f"""

### Query 3: Ingredient Co-occurrence Analysis

**Significant Pairs:** {q3['count']} pairs found

**Top Co-occurring Pairs:**

"""

    for pair in q3['pairs'][:15]:
        md += f"- **{pair['ingredient_a']}** + **{pair['ingredient_b']}**: {pair['co_occurrence_count']} media\n"

    # Query 4 summary
    q4 = results['query_4_m_extorquens_ingredients']
    md += f"""

### Query 4: M. extorquens-Specific Ingredients

**Count:** {q4['count']} ingredients validated in M. extorquens media

**Top Ingredients (by usage):**

"""

    for ing in q4['ingredients'][:20]:
        md += f"- **{ing['ingredient']}**: {ing['usage_count']} uses, "
        md += f"{ing['min_conc']:.2f}-{ing['max_conc']:.2f} {ing['units']} "
        md += f"(avg: {ing['avg_conc']:.2f})\n"

    # Database stats
    stats = results['query_6_database_stats']
    md += f"""

### Query 6: Database Statistics

- **Total media:** {stats.get('total_media', 'N/A')}
- **Total ingredients:** {stats.get('total_ingredients', 'N/A')}
- **Total organisms:** {stats.get('total_organisms', 'N/A')}
- **Methylotroph media:** {stats.get('methylotroph_media', 'N/A')}
- **MediaDive media:** {stats.get('mediadive_media', 'N/A')}

---

## Key Findings

### High-Confidence Ingredients (≥20 media)

"""

    high_conf = [(name, data) for name, data in q1.items()
                 if data['found'] and data['total_media'] >= 20]

    if high_conf:
        for name, data in sorted(high_conf, key=lambda x: x[1]['total_media'], reverse=True):
            md += f"- **{name}**: {data['total_media']} media\n"
    else:
        md += "None found\n"

    md += """

### Synergistic Ingredient Pairs

Top pairs by co-occurrence count:

"""

    for pair in q3['pairs'][:5]:
        md += f"1. **{pair['ingredient_a']}** + **{pair['ingredient_b']}**: "
        md += f"{pair['co_occurrence_count']} co-occurrences\n"

    md += """

---

## Validation Rate Statistics

"""

    q1_validated = sum(1 for v in q1.values() if v['found'])
    q1_total = len(q1)

    # Approximate organism-specific validation
    q4_ingredient_names = set(ing['ingredient'].lower() for ing in q4['ingredients'])
    q1_organism_specific = sum(1 for name, data in q1.items()
                               if data['found'] and any(name.lower() in ing_name for ing_name in q4_ingredient_names))

    md += f"""- **MediaDive evidence:** {q1_validated}/{q1_total} ({100*q1_validated/q1_total:.1f}%)
- **Organism-specific validation:** {q1_organism_specific}/{q1_total} ({100*q1_organism_specific/q1_total:.1f}%)
- **High-confidence (≥20 media):** {len(high_conf)}/{q1_total} ({100*len(high_conf)/q1_total:.1f}%)

---

**END OF QUERY RESULTS**
"""

    return md


def generate_recommendations_summary_csv(results: Dict) -> pd.DataFrame:
    """Generate recommendations_summary_table.csv."""

    rows = []

    # Extract relevant ingredients for recommendations (those found in DB)
    q1 = results['query_1_ingredient_concentrations']
    q4_ingredient_names = set(ing['ingredient'].lower() for ing in results['query_4_m_extorquens_ingredients']['ingredients'])

    for ing_name, ing_data in q1.items():
        if not ing_data['found']:
            # Still include not-found ingredients
            rows.append({
                'Ingredient': ing_name,
                'MediaDive_Found': 'no',
                'Num_Media': 0,
                'Observed_Range_mM': 'N/A',
                'Organism_Specific': 'no',
                'Priority': 'LOW',
                'Note': 'No MediaDive precedent'
            })
            continue

        # Get primary formulation
        sorted_data = sorted(ing_data['data'], key=lambda x: x['num_media'], reverse=True)
        primary = sorted_data[0]

        # Check if organism-specific
        organism_specific = any(ing_name.lower() in ing_lower for ing_lower in q4_ingredient_names)

        # Determine priority
        total_media = ing_data['total_media']
        if organism_specific and total_media >= 5:
            priority = 'HIGH'
        elif total_media >= 20:
            priority = 'MEDIUM-HIGH'
        elif total_media >= 5:
            priority = 'MEDIUM'
        else:
            priority = 'MEDIUM-LOW'

        # Format concentration range
        if primary['units'] in ['g/L', 'g']:
            # Convert to mM (approximate, would need MW for exact conversion)
            conc_range = f"{primary['min_conc']:.2f}-{primary['max_conc']:.2f} {primary['units']}"
        else:
            conc_range = f"{primary['min_conc']:.2f}-{primary['max_conc']:.2f} {primary['units']}"

        rows.append({
            'Ingredient': ing_name,
            'MediaDive_Found': 'yes',
            'Num_Media': total_media,
            'Observed_Range_mM': conc_range,
            'Organism_Specific': 'yes' if organism_specific else 'no',
            'Priority': priority,
            'Note': 'High confidence' if total_media >= 20 else ''
        })

    return pd.DataFrame(rows)


def main():
    """Generate all output files."""

    print("=" * 80)
    print("MP_plus_v2 Recommendations Generation")
    print("=" * 80)

    # Load query results
    print("\nLoading query results...")
    results = load_query_results()
    print("✓ Query results loaded")

    # Generate kg_microbe_query_results.md
    print("\nGenerating kg_microbe_query_results.md...")
    kg_md = generate_kg_microbe_query_results_md(results)
    output_file = OUTPUT_DIR / "kg_microbe_query_results.md"
    with open(output_file, 'w') as f:
        f.write(kg_md)
    print(f"✓ Saved to: {output_file}")

    # Generate recommendations_summary_table.csv
    print("\nGenerating recommendations_summary_table.csv...")
    summary_df = generate_recommendations_summary_csv(results)
    csv_file = OUTPUT_DIR / "recommendations_summary_table.csv"
    summary_df.to_csv(csv_file, index=False)
    print(f"✓ Saved to: {csv_file}")
    print("\nSummary:")
    print(summary_df.to_string(index=False))

    print("\n✓ Recommendations generation complete")


if __name__ == "__main__":
    main()
