#!/usr/bin/env python3
"""
Demonstration of Three-Tier Validation System.

Shows how KG-Microbe structured data + Evidence-based validation work together.

Three Tiers:
1. KG-Microbe structured data (MediaDive, ingredient properties from DuckDB)
2. Evidence-based validation (PDFs, web search with citations)
3. Genome annotations (biosynthesis genes from genome database)

Usage:
    uv run python scripts/demo_three_tier_validation.py
"""

from microgrowagents.agents.sql_agent import SQLAgent
from microgrowagents.services.evidence_retrieval_service import EvidenceRetrievalService
from microgrowagents.agents.genome_function_agent import GenomeFunctionAgent


def demo_tier1_kg_only():
    """
    TIER 1: KG-Microbe Structured Data Only (Old Approach).

    Uses only DuckDB queries for MediaDive and ingredient properties.
    No evidence validation, no citations.
    """
    print("\n" + "="*80)
    print("TIER 1: KG-Microbe Structured Data Only (Old Approach)")
    print("="*80)

    # SQLAgent without evidence service
    agent = SQLAgent()

    # Query MediaDive for PQQ
    print("\n--- Query: How many media contain PQQ? ---")
    result = agent.run("""
        SELECT COUNT(*) as media_count
        FROM media_ingredients
        WHERE ingredient_name LIKE '%PQQ%'
    """)

    if result["success"]:
        media_count = result["data"]["media_count"].iloc[0]
        print(f"MediaDive result: {media_count} media contain PQQ")

        # Validate with old approach
        validation = agent.validator.validate_ingredient_absence(
            ingredient="PQQ",
            mediadive_count=media_count,
            total_media=3141,
            typical_concentration=0.5,
            unit="μM"
        )

        print(f"Validation confidence: {validation['confidence']}")
        print(f"Evidence sources: {validation.get('evidence_sources', [])}")
        print(f"Is trace cofactor: {validation['is_trace_cofactor']}")
        print("\n⚠️  LIMITATION: No citations, no PDF evidence, hardcoded fallback")


def demo_tier2_kg_plus_evidence():
    """
    TIER 2: KG-Microbe + Evidence-Based Validation (Recommended).

    Combines:
    - DuckDB queries for MediaDive statistics
    - PDF evidence for validation with citations
    - Web search fallback
    """
    print("\n" + "="*80)
    print("TIER 2: KG-Microbe + Evidence-Based Validation (Recommended)")
    print("="*80)

    # SQLAgent WITH evidence service
    evidence_service = EvidenceRetrievalService()
    agent = SQLAgent(evidence_service=evidence_service)

    # Query MediaDive for PQQ (same as Tier 1)
    print("\n--- Query: How many media contain PQQ? ---")
    result = agent.run("""
        SELECT COUNT(*) as media_count
        FROM media_ingredients
        WHERE ingredient_name LIKE '%PQQ%'
    """)

    if result["success"]:
        media_count = result["data"]["media_count"].iloc[0]
        print(f"MediaDive result: {media_count} media contain PQQ")

        # Validate with evidence-based approach
        validation = agent.validator.validate_ingredient_absence(
            ingredient="PQQ",
            mediadive_count=media_count,
            total_media=3141,
            typical_concentration=0.5,
            unit="μM"
        )

        print(f"Validation confidence: {validation['confidence']}")
        print(f"Evidence sources: {validation.get('evidence_sources', [])}")
        print(f"Is trace cofactor: {validation['is_trace_cofactor']}")

        if validation.get('evidence_citations'):
            print(f"\n✅ PDF Evidence: {len(validation['evidence_citations'])} citations found")
            print(f"   First citation: {validation['evidence_citations'][0]['doi']}")
            print(f"   Snippet: {validation['evidence_citations'][0]['snippet'][:100]}...")
        else:
            print("\n⚠️  No PDF evidence found (falls back to hardcoded)")


def demo_tier3_full_validation():
    """
    TIER 3: Full Three-Tier Validation (Complete System).

    Combines:
    - DuckDB queries for MediaDive statistics
    - PDF evidence for validation with citations
    - Genome queries for biosynthesis validation
    """
    print("\n" + "="*80)
    print("TIER 3: Full Three-Tier Validation (Complete System)")
    print("="*80)

    # SQLAgent WITH evidence service AND genome agent
    evidence_service = EvidenceRetrievalService()
    genome_agent = GenomeFunctionAgent()
    agent = SQLAgent(
        evidence_service=evidence_service,
        genome_agent=genome_agent
    )

    # Query MediaDive for PQQ
    print("\n--- Step 1: Query KG-Microbe (MediaDive) ---")
    result = agent.run("""
        SELECT COUNT(*) as media_count
        FROM media_ingredients
        WHERE ingredient_name LIKE '%PQQ%'
    """)

    if result["success"]:
        media_count = result["data"]["media_count"].iloc[0]
        print(f"✅ KG Result: {media_count} media contain PQQ")

        # Step 2: PDF evidence validation
        print("\n--- Step 2: PDF Evidence Validation ---")
        validation = agent.validator.validate_ingredient_absence(
            ingredient="PQQ",
            mediadive_count=media_count,
            total_media=3141,
            typical_concentration=0.5,
            unit="μM"
        )

        if validation.get('evidence_citations'):
            print(f"✅ PDF Evidence: {len(validation['evidence_citations'])} citations")
        else:
            print("⚠️  PDF Evidence: None found (using hardcoded fallback)")

        # Step 3: Genome biosynthesis validation
        print("\n--- Step 3: Genome Biosynthesis Validation ---")
        try:
            biosynthesis = agent.validator.validate_biosynthesis_claim(
                ingredient="PQQ",
                organism="Methylobacterium extorquens",
                mediadive_count=media_count,
                auto_query_genome=True
            )

            if biosynthesis.get('genome_validated'):
                print(f"✅ Genome Validated: {biosynthesis['claim_valid']}")
                if biosynthesis.get('biosynthesis_genes'):
                    print(f"   Genes found: {len(biosynthesis['biosynthesis_genes'])}")
                print(f"   Confidence: {biosynthesis['confidence']}")
            else:
                print("⚠️  Genome validation not available")
        except Exception as e:
            print(f"⚠️  Genome validation error: {e}")

        # Summary
        print("\n--- VALIDATION SUMMARY ---")
        print(f"KG Data:      {'✅' if media_count >= 0 else '❌'} MediaDive queried")
        print(f"PDF Evidence: {'✅' if validation.get('evidence_citations') else '⚠️ '} Citations: {len(validation.get('evidence_citations', []))}")
        print(f"Genome Data:  {'✅' if biosynthesis.get('genome_validated') else '⚠️ '} Biosynthesis validated")
        print(f"Overall Confidence: {validation['confidence'].upper()}")


def demo_chelation_validation_three_tier():
    """
    Demo chelation validation with three-tier approach.

    Shows:
    1. KG query for citrate concentration in MediaDive
    2. PDF/web search for Kd values
    3. Chemical property validation
    """
    print("\n" + "="*80)
    print("CHELATION VALIDATION: Three-Tier Approach")
    print("="*80)

    evidence_service = EvidenceRetrievalService()
    agent = SQLAgent(evidence_service=evidence_service)

    # Tier 1: Query KG for citrate usage
    print("\n--- Tier 1: KG Data (MediaDive) ---")
    result = agent.run("""
        SELECT
            COUNT(*) as media_count,
            AVG(concentration) as avg_concentration
        FROM media_ingredients
        WHERE ingredient_name LIKE '%citrate%'
    """)

    if result["success"] and len(result["data"]) > 0:
        media_count = result["data"]["media_count"].iloc[0]
        avg_conc = result["data"]["avg_concentration"].iloc[0]
        print(f"✅ Citrate used in {media_count} media")
        print(f"   Average concentration: {avg_conc:.2f} mM" if avg_conc else "   (concentration data not available)")

    # Tier 2: PDF/web evidence for Kd values
    print("\n--- Tier 2: Evidence-Based (Kd values) ---")
    validation = agent.validator.validate_chelation_decision(
        ingredient="citrate",
        metal_ion="Nd³⁺",
        proposed_concentration=10.0,
        unit="mM",
        rationale="increase citrate to improve lanthanide solubility"
    )

    print(f"Decision: {'❌ REJECTED' if not validation['approved'] else '✅ APPROVED'}")
    print(f"Requires expert review: {validation['requires_expert_review']}")

    if validation.get('citations'):
        print(f"\n✅ Kd Evidence: {len(validation['citations'])} values found")
        for citation in validation['citations'][:2]:
            print(f"   - Kd: {citation['value']}, DOI: {citation['doi']}")
    else:
        print("\n⚠️  Kd Evidence: Using hardcoded knowledge")

    print("\nConcerns:")
    for concern in validation['concerns'][:3]:
        print(f"  - {concern[:100]}...")


def demo_comparison_summary():
    """Show side-by-side comparison of three approaches."""
    print("\n" + "="*80)
    print("COMPARISON SUMMARY")
    print("="*80)

    print("""
┌────────────────────────┬─────────────┬──────────────┬──────────────────┐
│ Feature                │ Tier 1      │ Tier 2       │ Tier 3 (Full)    │
│                        │ (KG Only)   │ (KG+Evidence)│ (KG+Evid+Genome) │
├────────────────────────┼─────────────┼──────────────┼──────────────────┤
│ MediaDive queries      │ ✅          │ ✅           │ ✅               │
│ Ingredient properties  │ ✅          │ ✅           │ ✅               │
│ PDF evidence           │ ❌          │ ✅           │ ✅               │
│ Web search fallback    │ ❌          │ ✅           │ ✅               │
│ Citation tracking      │ ❌          │ ✅           │ ✅               │
│ Genome biosynthesis    │ ❌          │ ❌           │ ✅               │
│ Confidence level       │ LOW         │ MEDIUM-HIGH  │ HIGH             │
│ Traceability           │ ❌          │ ✅           │ ✅               │
└────────────────────────┴─────────────┴──────────────┴──────────────────┘

RECOMMENDED: Use Tier 2 (KG + Evidence) or Tier 3 (Full) for production.
Tier 1 (KG only) is backwards compatible but has lower confidence.
    """)


def main():
    """Run all demos."""
    print("\n" + "="*80)
    print("THREE-TIER VALIDATION SYSTEM DEMONSTRATION")
    print("="*80)
    print("\nThis demonstrates how KG-Microbe structured data combines with")
    print("evidence-based validation for higher confidence results.\n")

    # Run demos
    demo_tier1_kg_only()
    demo_tier2_kg_plus_evidence()
    demo_tier3_full_validation()
    demo_chelation_validation_three_tier()
    demo_comparison_summary()

    print("\n" + "="*80)
    print("KEY TAKEAWAYS")
    print("="*80)
    print("""
1. ✅ TIER 1 (KG Only): Uses MediaDive/ingredient properties
   - Fast, structured queries
   - No citations, lower confidence
   - Backwards compatible

2. ✅ TIER 2 (KG + Evidence): Combines KG data with PDF validation
   - MediaDive statistics + PDF citations
   - Medium-high confidence
   - RECOMMENDED for most use cases

3. ✅ TIER 3 (Full): KG + Evidence + Genome
   - Complete validation pipeline
   - Highest confidence
   - Best for critical decisions

All three tiers use the SAME KGValidationHelper - just pass different services!
    """)


if __name__ == "__main__":
    main()
