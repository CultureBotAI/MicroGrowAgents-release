#!/usr/bin/env python3
"""
Generate all MP_plus output files from main YAML.

Creates:
- recommendations_additional.tsv
- recommendations_alternates.tsv
- recommendations_summary_table.csv
- analogy_discovery_details.tsv
- prioritization_ranking.tsv
"""

import sys
import yaml
import csv
from pathlib import Path
from typing import Dict, List


def load_recommendations(yaml_path: Path) -> Dict:
    """Load recommendations YAML."""
    with open(yaml_path, 'r') as f:
        docs = list(yaml.safe_load_all(f))
        return docs[0] if docs else {}


def generate_additional_tsv(recommendations: List[Dict], output_path: Path):
    """Generate recommendations_additional.tsv."""

    rows = []
    for rec in recommendations:
        rows.append({
            'id': f"ADD_{len(rows)+1:03d}",
            'ingredient': rec.get('ingredient_name', 'Unknown'),
            'chebi_id': rec.get('chebi_id', ''),
            'category': rec.get('category', ''),
            'discovery_method': rec.get('discovery_method', ''),
            'cosine_similarity': rec.get('cosine_similarity', ''),
            'priority': rec.get('priority', ''),
            'toxicity_warning': rec.get('toxicity_warning', ''),
            'concentration_range': f"{rec.get('concentration_min', 'N/A')}-{rec.get('concentration_max', 'N/A')} {rec.get('concentration_unit', '')}",
            'rationale': rec.get('rationale', rec.get('safety_notes', ''))[:200]  # Truncate
        })

    with open(output_path, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys(), delimiter='\t')
        writer.writeheader()
        writer.writerows(rows)

    print(f"✅ Created recommendations_additional.tsv ({len(rows)} rows)")


def generate_alternates_tsv(recommendations: List[Dict], output_path: Path):
    """Generate recommendations_alternates.tsv (alternate chemical forms)."""

    # For v9, we don't have explicit alternates, but we can create a placeholder
    # In a full implementation, this would contain Category 6 (Alternate Forms)

    rows = []
    # Check if any recommendations are alternate forms (category 6)
    alternates = [r for r in recommendations if r.get('category') == 6]

    if alternates:
        for rec in alternates:
            rows.append({
                'id': f"ALT_{len(rows)+1:03d}",
                'original_ingredient': rec.get('original_ingredient', 'N/A'),
                'alternate_form': rec.get('ingredient_name', 'Unknown'),
                'chebi_id': rec.get('chebi_id', ''),
                'cosine_similarity_to_original': rec.get('cosine_similarity', ''),
                'advantages': rec.get('advantages', 'N/A'),
                'concentration_range': f"{rec.get('concentration_min', 'N/A')}-{rec.get('concentration_max', 'N/A')} {rec.get('concentration_unit', '')}",
                'priority': rec.get('priority', '')
            })
    else:
        # Create placeholder row
        rows.append({
            'id': 'ALT_001',
            'original_ingredient': 'N/A',
            'alternate_form': 'No alternate forms in this version',
            'chebi_id': '',
            'cosine_similarity_to_original': '',
            'advantages': 'Category 6 (Alternate Forms) not included in v9 generation',
            'concentration_range': '',
            'priority': ''
        })

    with open(output_path, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys(), delimiter='\t')
        writer.writeheader()
        writer.writerows(rows)

    print(f"✅ Created recommendations_alternates.tsv ({len(rows)} rows)")


def generate_summary_csv(recommendations: List[Dict], output_path: Path):
    """Generate recommendations_summary_table.csv (spreadsheet format)."""

    rows = []
    for i, rec in enumerate(recommendations):
        rows.append({
            'ID': f"ADD_{i+1:03d}",
            'Ingredient': rec.get('ingredient_name', 'Unknown'),
            'ChEBI_ID': rec.get('chebi_id', ''),
            'Category': rec.get('category', ''),
            'Discovery_Method': rec.get('discovery_method', ''),
            'Cosine_Similarity': f"{rec.get('cosine_similarity', 0):.3f}" if rec.get('cosine_similarity') else '',
            'Literature_Confidence': f"{rec.get('literature_confidence', 0):.2f}" if rec.get('literature_confidence') else '',
            'Priority': rec.get('priority', ''),
            'Toxicity_Warning': rec.get('toxicity_warning', ''),
            'Toxicity_Classification': '|'.join(rec.get('toxicity_classification', [])),
            'Concentration_Min': rec.get('concentration_min', ''),
            'Concentration_Max': rec.get('concentration_max', ''),
            'Concentration_Unit': rec.get('concentration_unit', ''),
            'Safety_Notes': rec.get('safety_notes', '')[:100]  # Truncate for CSV
        })

    with open(output_path, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    print(f"✅ Created recommendations_summary_table.csv ({len(rows)} rows)")


def generate_analogy_details_tsv(recommendations: List[Dict], output_path: Path):
    """Generate analogy_discovery_details.tsv (Category 7 details)."""

    # Filter to analogy-based discoveries (Category 7)
    analogy_recs = [r for r in recommendations if r.get('category') == 7]

    rows = []
    for rec in analogy_recs:
        rows.append({
            'ingredient': rec.get('ingredient_name', 'Unknown'),
            'chebi_id': rec.get('chebi_id', ''),
            'discovery_method': rec.get('discovery_method', ''),
            'analogy_pattern': rec.get('discovery_method', '').replace('analogy', '').strip('()'),
            'cosine_similarity': rec.get('cosine_similarity', ''),
            'source_compound': rec.get('source_compound', 'N/A'),
            'target_compound': rec.get('target_compound', 'N/A'),
            'analogy_score': rec.get('analogy_score', rec.get('cosine_similarity', '')),
            'reference_compounds': ', '.join([
                f"{ref.get('compound', 'N/A')} ({ref.get('similarity', 'N/A')})"
                for ref in rec.get('reference_similarities', [])[:3]
            ]) if rec.get('reference_similarities') else 'N/A',
            'toxicity_warning': rec.get('toxicity_warning', ''),
            'priority': rec.get('priority', ''),
            'novelty': rec.get('novelty', 'N/A')
        })

    if not rows:
        # Create placeholder if no analogy discoveries
        rows.append({
            'ingredient': 'N/A',
            'chebi_id': '',
            'discovery_method': 'No analogy discoveries',
            'analogy_pattern': '',
            'cosine_similarity': '',
            'source_compound': '',
            'target_compound': '',
            'analogy_score': '',
            'reference_compounds': '',
            'toxicity_warning': '',
            'priority': '',
            'novelty': ''
        })

    with open(output_path, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys(), delimiter='\t')
        writer.writeheader()
        writer.writerows(rows)

    print(f"✅ Created analogy_discovery_details.tsv ({len(rows)} rows)")


def generate_prioritization_ranking_tsv(recommendations: List[Dict], output_path: Path):
    """Generate prioritization_ranking.tsv (priority scores and ranking)."""

    rows = []
    for i, rec in enumerate(recommendations):
        # Compute priority score (simplified)
        sim_score = rec.get('cosine_similarity', 0) * 0.4
        lit_score = rec.get('literature_confidence', 0) * 0.4

        # Toxicity penalty
        toxicity_penalty = {
            'SAFE': 0,
            'CAUTION': 0.1,
            'WARNING': 0.3
        }.get(rec.get('toxicity_warning', 'SAFE'), 0)

        priority_score = max(0, (sim_score + lit_score) - toxicity_penalty)

        rows.append({
            'rank': i + 1,
            'ingredient': rec.get('ingredient_name', 'Unknown'),
            'chebi_id': rec.get('chebi_id', ''),
            'category': rec.get('category', ''),
            'priority_level': rec.get('priority', ''),
            'priority_score': f"{priority_score:.3f}",
            'cosine_similarity': f"{rec.get('cosine_similarity', 0):.3f}" if rec.get('cosine_similarity') else '',
            'literature_confidence': f"{rec.get('literature_confidence', 0):.2f}" if rec.get('literature_confidence') else '',
            'toxicity_warning': rec.get('toxicity_warning', ''),
            'toxicity_penalty': f"{toxicity_penalty:.2f}",
            'recommendation': 'Test immediately' if rec.get('toxicity_warning') == 'SAFE' and rec.get('priority') == 'HIGH' else
                             'Test with care' if rec.get('toxicity_warning') == 'CAUTION' else
                             'Assess risk/benefit' if rec.get('toxicity_warning') == 'WARNING' else
                             'Standard testing'
        })

    # Sort by priority score
    rows.sort(key=lambda x: float(x['priority_score']), reverse=True)

    # Update ranks
    for i, row in enumerate(rows):
        row['rank'] = i + 1

    with open(output_path, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys(), delimiter='\t')
        writer.writeheader()
        writer.writerows(rows)

    print(f"✅ Created prioritization_ranking.tsv ({len(rows)} rows)")


def main():
    """Main function."""
    if len(sys.argv) < 2:
        print("Usage: python scripts/generate_mp_plus_output_files.py <yaml_path> [output_dir]")
        sys.exit(1)

    yaml_path = Path(sys.argv[1])
    output_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else yaml_path.parent

    if not yaml_path.exists():
        print(f"Error: YAML file not found: {yaml_path}")
        sys.exit(1)

    print("="*70)
    print("Generating MP_plus Output Files")
    print("="*70)
    print(f"Input: {yaml_path}")
    print(f"Output: {output_dir}")
    print()

    # Load recommendations
    data = load_recommendations(yaml_path)
    recommendations = data.get('recommendations', [])

    print(f"Loaded {len(recommendations)} recommendations")
    print()

    # Generate files
    generate_additional_tsv(recommendations, output_dir / 'recommendations_additional.tsv')
    generate_alternates_tsv(recommendations, output_dir / 'recommendations_alternates.tsv')
    generate_summary_csv(recommendations, output_dir / 'recommendations_summary_table.csv')
    generate_analogy_details_tsv(recommendations, output_dir / 'analogy_discovery_details.tsv')
    generate_prioritization_ranking_tsv(recommendations, output_dir / 'prioritization_ranking.tsv')

    print()
    print("="*70)
    print("✅ All output files generated")
    print("="*70)


if __name__ == '__main__':
    main()
