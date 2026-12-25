#!/usr/bin/env python
"""
Generate lanthanide utilization genes table for M. extorquens AM1.

This script generates comprehensive lanthanide gene analysis in three formats:
- Markdown: Human-readable report with biological interpretation
- JSON: Structured data for programmatic analysis
- TSV: Spreadsheet-compatible table

Usage:
    uv run python scripts/generate_am1_lanthanide_genes.py
"""

import json
from pathlib import Path

from microgrowagents.skills.core.genome.analyze_lanthanide_genes import AnalyzeLanthanideGenesSkill


def main():
    """Generate lanthanide genes table for M. extorquens AM1."""
    # Create output directory
    output_dir = Path("outputs/lanthanide_genes")
    output_dir.mkdir(parents=True, exist_ok=True)

    # Initialize skill
    skill = AnalyzeLanthanideGenesSkill()

    # M. extorquens AM1 canonical genome ID
    organism = "SAMN02604258"

    print(f"Analyzing lanthanide utilization genes for M. extorquens AM1 ({organism})...")
    print()

    # Generate markdown report
    print("Generating markdown report...")
    result_md = skill.execute(
        organism=organism,
        categories=None,  # All categories
        min_confidence="LOW",  # Include all genes
        output_format="markdown"
    )

    if result_md["success"]:
        output_file = output_dir / "lanthanide_genes_am1.md"
        with open(output_file, 'w') as f:
            f.write(result_md["formatted_output"])
        print(f"  ✓ Saved to {output_file}")

        # Print summary
        summary = result_md["data"]["summary"]
        print(f"  Total genes: {summary['total_genes']}")
        print(f"  High confidence: {summary['high_confidence_genes']}")
        print(f"  Medium confidence: {summary['medium_confidence_genes']}")
        print(f"  Low confidence: {summary['low_confidence_genes']}")
        print()
    else:
        print(f"  ✗ Error: {result_md.get('error', 'Unknown error')}")
        return

    # Generate JSON export
    print("Generating JSON export...")
    result_json = skill.execute(
        organism=organism,
        categories=None,
        min_confidence="LOW",
        output_format="json"
    )

    if result_json["success"]:
        output_file = output_dir / "lanthanide_genes_am1.json"
        # Parse and re-format for pretty printing
        json_data = json.loads(result_json["formatted_output"])
        with open(output_file, 'w') as f:
            json.dump(json_data, f, indent=2)
        print(f"  ✓ Saved to {output_file}")
        print()
    else:
        print(f"  ✗ Error: {result_json.get('error', 'Unknown error')}")
        return

    # Generate TSV export
    print("Generating TSV export...")
    result_tsv = skill.execute(
        organism=organism,
        categories=None,
        min_confidence="LOW",
        output_format="tsv"
    )

    if result_tsv["success"]:
        output_file = output_dir / "lanthanide_genes_am1.tsv"
        with open(output_file, 'w') as f:
            f.write(result_tsv["formatted_output"])
        print(f"  ✓ Saved to {output_file}")
        print()
    else:
        print(f"  ✗ Error: {result_tsv.get('error', 'Unknown error')}")
        return

    # Print category breakdown
    print("Category breakdown:")
    print()
    for cat_name, cat_data in result_md["data"]["categories"].items():
        print(f"  {cat_data['name']}: {cat_data['count']} genes")
        conf_dist = cat_data['confidence_distribution']
        if cat_data['count'] > 0:
            print(f"    HIGH: {conf_dist['HIGH']}, MEDIUM: {conf_dist['MEDIUM']}, LOW: {conf_dist['LOW']}")

    print()
    print("✓ Analysis complete!")
    print()
    print(f"Output files saved to: {output_dir}/")


if __name__ == "__main__":
    main()
