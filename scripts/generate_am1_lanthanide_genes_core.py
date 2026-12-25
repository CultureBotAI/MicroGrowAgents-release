#!/usr/bin/env python
"""
Generate CORE lanthanide utilization genes table for M. extorquens AM1.

This script generates analysis of only the core lanthanide genes with direct
experimental evidence for lanthanide involvement:
1. XoxF operon (XoxF, XoxG, XoxJ) - Lanthanide-dependent MDH
2. Lanthanide-dependent ADH (ExaF, LanD) - Other Ln-dependent dehydrogenases
3. Lanthanide regulatory proteins (LanCL, LanM, LanR) - Ln-binding regulators
4. Siderophore production & uptake - Lanthanide binding and scavenging
5. MxaF system (comparison) - Calcium-dependent MDH

This is a refined set focusing on genes with direct experimental validation
in the literature (Nakagawa 2012, Good 2016, Wehrmann 2017, etc.)

Usage:
    uv run python scripts/generate_am1_lanthanide_genes_core.py
"""

import json
from pathlib import Path

from microgrowagents.skills.core.genome.analyze_lanthanide_genes import AnalyzeLanthanideGenesSkill


def main():
    """Generate core lanthanide genes table for M. extorquens AM1."""
    # Create output directory
    output_dir = Path("outputs/lanthanide_genes")
    output_dir.mkdir(parents=True, exist_ok=True)

    # Initialize skill
    skill = AnalyzeLanthanideGenesSkill()

    # M. extorquens AM1 genome ID
    organism = "SAMN02604258"

    print(f"Analyzing CORE lanthanide genes for M. extorquens AM1 ({organism})...")
    print()
    print("NOTE: Core mode includes only genes with direct experimental evidence")
    print("      for lanthanide involvement (5 categories vs 8 in full mode)")
    print()

    # Generate markdown report
    print("Generating markdown report (core genes)...")
    result_md = skill.execute(
        organism=organism,
        core_only=True,
        min_confidence="LOW",  # Include all genes
        output_format="markdown"
    )

    if result_md["success"]:
        output_file = output_dir / "lanthanide_genes_am1_core.md"
        with open(output_file, 'w') as f:
            f.write(result_md["formatted_output"])
        print(f"  ✓ Saved to {output_file}")

        # Print summary
        summary = result_md["data"]["summary"]
        print(f"  Mode: {summary['mode']}")
        print(f"  Total genes: {summary['total_genes']}")
        print(f"  High confidence: {summary['high_confidence_genes']}")
        print(f"  Medium confidence: {summary['medium_confidence_genes']}")
        print(f"  Low confidence: {summary['low_confidence_genes']}")
        print()
    else:
        print(f"  ✗ Error: {result_md.get('error', 'Unknown error')}")
        return

    # Generate JSON export
    print("Generating JSON export (core genes)...")
    result_json = skill.execute(
        organism=organism,
        core_only=True,
        min_confidence="LOW",
        output_format="json"
    )

    if result_json["success"]:
        output_file = output_dir / "lanthanide_genes_am1_core.json"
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
    print("Generating TSV export (core genes)...")
    result_tsv = skill.execute(
        organism=organism,
        core_only=True,
        min_confidence="LOW",
        output_format="tsv"
    )

    if result_tsv["success"]:
        output_file = output_dir / "lanthanide_genes_am1_core.tsv"
        with open(output_file, 'w') as f:
            f.write(result_tsv["formatted_output"])
        print(f"  ✓ Saved to {output_file}")
        print()
    else:
        print(f"  ✗ Error: {result_tsv.get('error', 'Unknown error')}")
        return

    # Print category breakdown
    print("Core category breakdown:")
    print()
    for cat_name, cat_data in result_md["data"]["categories"].items():
        print(f"  {cat_data['name']}: {cat_data['count']} genes")
        conf_dist = cat_data['confidence_distribution']
        if cat_data['count'] > 0:
            print(f"    HIGH: {conf_dist['HIGH']}, MEDIUM: {conf_dist['MEDIUM']}, LOW: {conf_dist['LOW']}")

    print()
    print("✓ Core analysis complete!")
    print()
    print(f"Output files saved to: {output_dir}/")
    print()
    print("CORE vs FULL comparison:")
    print("  CORE: 5 categories, genes with experimental lanthanide evidence")
    print("  FULL: 8 categories, includes associated metabolic pathways")
    print()
    print("Core categories:")
    print("  1. XoxF operon (XoxF, XoxG, XoxJ)")
    print("  2. Lanthanide-dependent ADH (ExaF, LanD)")
    print("  3. Lanthanide regulatory proteins (LanCL, LanM, LanR)")
    print("  4. Siderophore production & uptake")
    print("  5. MxaF system (calcium-dependent, for comparison)")


if __name__ == "__main__":
    main()
