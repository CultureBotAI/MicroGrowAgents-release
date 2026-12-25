#!/usr/bin/env python
"""
Reconcile Growth Predictions Script.

Standalone CLI script for running growth prediction reconciliation analysis.

Usage:
    # Comprehensive reconciliation
    uv run python scripts/reconcile_growth_predictions.py \
        --data outputs/experimental_analysis \
        --source-data-id v10_maxprooptblock_long__results \
        --organism SAMN31331780 \
        --analysis comprehensive

    # Condition-level only
    uv run python scripts/reconcile_growth_predictions.py \
        --data outputs/experimental_analysis/v10_results_replicate_statistics.tsv \
        --organism SAMN31331780 \
        --analysis condition

    # Organism requirements only (fast)
    uv run python scripts/reconcile_growth_predictions.py \
        --data outputs/experimental_analysis \
        --source-data-id v10_maxprooptblock_long__results \
        --organism SAMN31331780 \
        --analysis organism \
        --no-literature
"""

import argparse
import sys
from pathlib import Path

from microgrowagents.skills.simple.reconcile_growth_predictions import (
    reconcile_growth_predictions
)


def parse_args():
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Reconcile experimental growth results against predictions",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Comprehensive reconciliation
  %(prog)s --data outputs/experimental_analysis \\
      --source-data-id v10_maxprooptblock_long__results \\
      --organism SAMN31331780 \\
      --analysis comprehensive

  # Condition-level only
  %(prog)s --data outputs/experimental_analysis/v10_results.tsv \\
      --organism SAMN31331780 \\
      --analysis condition

  # Organism requirements only (fast, no literature)
  %(prog)s --data outputs/experimental_analysis \\
      --source-data-id v10_maxprooptblock_long__results \\
      --organism SAMN31331780 \\
      --analysis organism \\
      --no-literature
        """
    )

    parser.add_argument(
        "--data",
        type=str,
        required=True,
        help="Path to experimental data (file or directory)"
    )

    parser.add_argument(
        "--source-data-id",
        type=str,
        default=None,
        help="Source experimental data ID for file prefixing"
    )

    parser.add_argument(
        "--organism",
        type=str,
        required=True,
        help="Organism ID (SAMN format, e.g., SAMN31331780)"
    )

    parser.add_argument(
        "--analysis",
        type=str,
        default="comprehensive",
        choices=["comprehensive", "condition", "ingredient", "organism"],
        help="Type of analysis to perform (default: comprehensive)"
    )

    parser.add_argument(
        "--output-dir",
        type=str,
        default="outputs/reconciliation",
        help="Output directory for results (default: outputs/reconciliation)"
    )

    parser.add_argument(
        "--no-literature",
        action="store_true",
        help="Skip literature search (faster, lower accuracy)"
    )

    parser.add_argument(
        "--growth-threshold",
        type=float,
        default=0.1,
        help="OD600 threshold for growth classification (default: 0.1)"
    )

    parser.add_argument(
        "--db-path",
        type=str,
        default=None,
        help="Path to DuckDB database (default: data/processed/microgrow.duckdb)"
    )

    return parser.parse_args()


def main():
    """Main entry point."""
    args = parse_args()

    print("=" * 80)
    print("Growth Prediction Reconciliation Analysis")
    print("=" * 80)
    print()
    print(f"📊 Data path: {args.data}")
    print(f"🧬 Organism: {args.organism}")
    print(f"🔬 Analysis type: {args.analysis}")

    if args.source_data_id:
        print(f"🏷️  Source data ID: {args.source_data_id}")

    print()
    print("Starting reconciliation...")
    print()

    # Convert db_path to Path if provided
    db_path = Path(args.db_path) if args.db_path else None

    # Run reconciliation
    result = reconcile_growth_predictions(
        experimental_data_path=args.data,
        organism=args.organism,
        source_data_id=args.source_data_id,
        analysis_type=args.analysis,
        output_dir=args.output_dir,
        include_literature=not args.no_literature,
        growth_threshold=args.growth_threshold,
        db_path=db_path
    )

    # Print results
    if result.get("success"):
        print("=" * 80)
        print("✅ Reconciliation Complete!")
        print("=" * 80)
        print()

        # Print summary based on analysis type
        if args.analysis == "comprehensive":
            condition_result = result.get("condition_analysis", {})
            organism_result = result.get("organism_analysis", {})
            reliability = result.get("reliability_scores", {})

            print(f"📊 Discrepancies found: {condition_result.get('discrepancy_count', 0)}")
            print()

            if reliability:
                print("Data source reliability:")
                for source, scores in reliability.items():
                    agreement = scores.get("agreement_rate", 0.0)
                    confidence = scores.get("confidence_score", 0.0)
                    rel = scores.get("reliability", "Unknown")
                    print(f"  • {source}: {agreement:.2%} agreement, "
                          f"{confidence:.2f} confidence ({rel})")
                print()

            print(f"Organism: {organism_result.get('organism', args.organism)}")
            print(f"  • Confirmed auxotrophies: {len(organism_result.get('confirmed_auxotrophies', []))}")
            print(f"  • Refuted auxotrophies: {len(organism_result.get('refuted_auxotrophies', []))}")
            print()

        elif args.analysis == "condition":
            disc_count = result.get("discrepancy_count", 0)
            agreement = result.get("agreement_scores", {})

            print(f"📊 Discrepancies found: {disc_count}")
            print()

            if agreement:
                print("Agreement scores:")
                for source, scores in agreement.items():
                    rate = scores.get("agreement_rate", 0.0)
                    print(f"  • {source}: {rate:.2%}")
                print()

        elif args.analysis == "organism":
            organism = result.get("organism", args.organism)
            confirmed = result.get("confirmed_auxotrophies", [])
            refuted = result.get("refuted_auxotrophies", [])

            print(f"Organism: {organism}")
            print(f"  • Confirmed auxotrophies: {len(confirmed)}")
            print(f"  • Refuted auxotrophies: {len(refuted)}")
            print()

        # Print output files
        print(f"📁 Results saved to: {args.output_dir}/")
        print()

        output_files = result.get("output_files", {})
        if output_files:
            print("Generated files:")
            for file_type, file_path in output_files.items():
                print(f"  - {Path(file_path).name}")
            print()

        print("View results:")
        print(f"  cd {args.output_dir}")
        print("  ls -lh")
        print()

        return 0

    else:
        print("=" * 80)
        print("❌ Reconciliation Failed")
        print("=" * 80)
        print()
        print(f"Error: {result.get('error', 'Unknown error')}")
        print()
        return 1


if __name__ == "__main__":
    sys.exit(main())
