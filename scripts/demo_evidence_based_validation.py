#!/usr/bin/env python3
"""
Demonstration of Evidence-Based Validation System.

Shows how the new evidence-based validation works compared to hardcoded fallback.

Usage:
    uv run python scripts/demo_evidence_based_validation.py
"""

from microgrowagents.utils.kg_validation import KGValidationHelper
from microgrowagents.services.evidence_retrieval_service import EvidenceRetrievalService
from microgrowagents.agents.genome_function_agent import GenomeFunctionAgent


def demo_cofactor_validation():
    """Demo 1: Cofactor validation with PDF evidence."""
    print("\n" + "="*80)
    print("DEMO 1: Cofactor Validation (PQQ)")
    print("="*80)

    print("\n--- OLD METHOD (Hardcoded) ---")
    validator_old = KGValidationHelper()
    result_old = validator_old.validate_ingredient_absence(
        ingredient="PQQ",
        mediadive_count=0,
        total_media=3141,
        typical_concentration=0.5,
        unit="μM"
    )
    print(f"Trace cofactor: {result_old['is_trace_cofactor']}")
    print(f"Confidence: {result_old['confidence']}")
    print(f"Evidence sources: {result_old.get('evidence_sources', [])}")
    print(f"Warnings: {result_old['warnings'][0][:100]}...")

    print("\n--- NEW METHOD (Evidence-Based) ---")
    evidence_service = EvidenceRetrievalService()
    validator_new = KGValidationHelper(evidence_service=evidence_service)
    result_new = validator_new.validate_ingredient_absence(
        ingredient="PQQ",
        mediadive_count=0,
        total_media=3141,
        typical_concentration=0.5,
        unit="μM"
    )
    print(f"Trace cofactor: {result_new['is_trace_cofactor']}")
    print(f"Confidence: {result_new['confidence']}")
    print(f"Evidence sources: {result_new.get('evidence_sources', [])}")
    if result_new.get('evidence_citations'):
        print(f"Citations found: {len(result_new['evidence_citations'])}")
        print(f"First citation DOI: {result_new['evidence_citations'][0]['doi']}")
        print(f"Snippet: {result_new['evidence_citations'][0]['snippet'][:100]}...")


def demo_chelation_validation():
    """Demo 2: Chelation validation with Kd evidence."""
    print("\n" + "="*80)
    print("DEMO 2: Chelation Validation (Citrate-Nd³⁺)")
    print("="*80)

    print("\n--- OLD METHOD (Hardcoded) ---")
    validator_old = KGValidationHelper()
    result_old = validator_old.validate_chelation_decision(
        ingredient="citrate",
        metal_ion="Nd³⁺",
        proposed_concentration=10.0,
        unit="mM",
        rationale="increase citrate to improve solubility"
    )
    print(f"Approved: {result_old['approved']}")
    print(f"Requires expert review: {result_old['requires_expert_review']}")
    print(f"Evidence sources: {result_old.get('evidence_sources', [])}")
    print(f"Concerns: {len(result_old['concerns'])} warnings")

    print("\n--- NEW METHOD (Evidence-Based) ---")
    evidence_service = EvidenceRetrievalService()
    validator_new = KGValidationHelper(evidence_service=evidence_service)
    result_new = validator_new.validate_chelation_decision(
        ingredient="citrate",
        metal_ion="Nd³⁺",
        proposed_concentration=10.0,
        unit="mM",
        rationale="increase citrate to improve solubility"
    )
    print(f"Approved: {result_new['approved']}")
    print(f"Requires expert review: {result_new['requires_expert_review']}")
    print(f"Evidence sources: {result_new.get('evidence_sources', [])}")
    if result_new.get('citations'):
        print(f"Kd values found: {len(result_new['citations'])}")
        for citation in result_new['citations'][:2]:
            print(f"  - Kd: {citation['value']}, DOI: {citation['doi']}")


def demo_biosynthesis_validation():
    """Demo 3: Biosynthesis validation with genome query."""
    print("\n" + "="*80)
    print("DEMO 3: Biosynthesis Validation (PQQ)")
    print("="*80)

    print("\n--- OLD METHOD (Manual) ---")
    validator_old = KGValidationHelper()
    result_old = validator_old.validate_biosynthesis_claim(
        ingredient="PQQ",
        mediadive_count=0,
        genome_query_performed=False
    )
    print(f"Claim valid: {result_old['claim_valid']}")
    print(f"Genome validated: {result_old['genome_validated']}")
    print(f"Confidence: {result_old['confidence']}")
    print(f"Required actions: {len(result_old['required_actions'])}")

    print("\n--- NEW METHOD (Auto Genome Query) ---")
    try:
        genome_agent = GenomeFunctionAgent()
        validator_new = KGValidationHelper(genome_agent=genome_agent)
        result_new = validator_new.validate_biosynthesis_claim(
            ingredient="PQQ",
            organism="Methylobacterium extorquens",
            mediadive_count=0,
            auto_query_genome=True
        )
        print(f"Claim valid: {result_new['claim_valid']}")
        print(f"Genome validated: {result_new['genome_validated']}")
        print(f"Confidence: {result_new['confidence']}")
        if result_new.get('biosynthesis_genes'):
            print(f"Biosynthesis genes: {', '.join(result_new['biosynthesis_genes'])}")
        if result_new.get('evidence'):
            print(f"Evidence: {result_new['evidence']}")
    except Exception as e:
        print(f"Note: Genome query requires database setup: {e}")
        print("This is expected if genome database is not populated yet.")


def demo_web_search_fallback():
    """Demo 4: Web search fallback for Kd values."""
    print("\n" + "="*80)
    print("DEMO 4: Web Search Fallback (EDTA-Fe³⁺)")
    print("="*80)

    evidence_service = EvidenceRetrievalService()

    print("\n--- Searching PDFs first ---")
    result = evidence_service.query_pdfs_for_kd_values("EDTA", "Fe3+", use_web_fallback=False)
    print(f"Source: {result['source']}")
    print(f"Kd values from PDFs: {len(result['kd_values'])}")

    print("\n--- With web search fallback enabled ---")
    result_with_web = evidence_service.query_pdfs_for_kd_values("EDTA", "Fe3+", use_web_fallback=True)
    print(f"Source: {result_with_web['source']}")
    print(f"Kd values total: {len(result_with_web['kd_values'])}")
    if result_with_web['kd_values']:
        print(f"First Kd value: {result_with_web['kd_values'][0]['value']}")
        print(f"Source type: {result_with_web['kd_values'][0].get('source_type', 'unknown')}")


def demo_pdf_statistics():
    """Demo 5: Show PDF evidence statistics."""
    print("\n" + "="*80)
    print("DEMO 5: PDF Evidence Statistics")
    print("="*80)

    evidence_service = EvidenceRetrievalService()
    stats = evidence_service.doi_mapper.get_statistics()

    print(f"\nTotal PDFs available: {stats['total']}")
    print(f"  - Full PDFs: {stats['pdf']}")
    print(f"  - Abstracts: {stats['abstract']}")
    print(f"  - Missing: {stats['missing']}")

    # Test a few ingredients
    test_ingredients = ["PQQ", "biotin", "thiamine", "phosphate", "nickel"]
    print("\nTesting cofactor evidence for common ingredients:")
    for ingredient in test_ingredients:
        result = evidence_service.query_pdfs_for_cofactor_evidence(ingredient)
        status = "✅ Found" if result["evidence_found"] else "❌ Not found"
        snippets = len(result["snippets"])
        confidence = result["confidence"]
        print(f"  {ingredient:12s}: {status:12s} ({snippets} snippets, confidence: {confidence:.2f})")


def main():
    """Run all demos."""
    print("\n" + "="*80)
    print("EVIDENCE-BASED VALIDATION SYSTEM DEMONSTRATION")
    print("="*80)
    print("\nThis script demonstrates the new evidence-based validation system")
    print("compared to the old hardcoded approach.\n")

    # Run all demos
    demo_pdf_statistics()
    demo_cofactor_validation()
    demo_chelation_validation()
    demo_biosynthesis_validation()
    demo_web_search_fallback()

    print("\n" + "="*80)
    print("DEMONSTRATION COMPLETE")
    print("="*80)
    print("\nKey Takeaways:")
    print("1. ✅ PDF evidence provides citations and higher confidence")
    print("2. ✅ Kd values extracted from literature with DOI tracking")
    print("3. ✅ Genome queries automate biosynthesis validation")
    print("4. ✅ Web search fallback when local PDFs insufficient")
    print("5. ✅ Backwards compatible - old code still works")
    print("\nSee EVIDENCE_BASED_VALIDATION_IMPLEMENTATION.md for full details.\n")


if __name__ == "__main__":
    main()
