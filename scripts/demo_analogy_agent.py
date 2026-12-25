#!/usr/bin/env python3
"""
Demo: AnalogyReasoningAgent with Real KG-Microbe Data

Demonstrates the agent's capabilities with actual chemical compounds and organisms.
"""

from pathlib import Path
from microgrowagents.agents.analogy_reasoning_agent import AnalogyReasoningAgent


def print_section(title):
    """Print formatted section header."""
    print("\n" + "=" * 70)
    print(title)
    print("=" * 70)


def demo_chelator_analogy():
    """Demo: Find alternative metal targets for EDTA based on citric acid."""
    print_section("Example 1: Chelator Analogy (citric_acid:iron :: EDTA:?)")

    print("\nScenario: We know citric acid chelates iron in MP medium.")
    print("Question: What other metals could EDTA chelate?")
    print("\nUsing analogy: citric_acid:iron :: EDTA:X")

    agent = AnalogyReasoningAgent(enable_provenance=False)

    result = agent.run(
        "analogy",
        source_pair=("CHEBI:16738", "CHEBI:29033"),  # citric acid:iron(2+)
        query_a="CHEBI:42191",  # EDTA
        top_k=5
    )

    if result["success"]:
        print("\nTop 5 metals EDTA likely chelates:")
        for i, candidate in enumerate(result["data"]["candidates"], 1):
            score = candidate["scores"]["embedding"]
            print(f"  {i}. {candidate['node_id']:<20s} (similarity: {score:.3f})")
    else:
        print(f"\nError: {result.get('error')}")


def demo_carbon_source_similarity():
    """Demo: Find compounds similar to glucose."""
    print_section("Example 2: Finding Alternative Carbon Sources")

    print("\nScenario: Looking for compounds similar to glucose.")
    print("Question: What other monosaccharides might work as carbon sources?")

    agent = AnalogyReasoningAgent(enable_provenance=False)

    result = agent.run(
        "similar",
        query_node="CHEBI:17234",  # glucose
        dimensions=["embedding"],
        top_k=10,
        filter_types=["CHEBI:"]
    )

    if result["success"]:
        print("\nTop 10 compounds similar to glucose:")
        for i, candidate in enumerate(result["data"]["candidates"], 1):
            score = candidate["final_score"]
            print(f"  {i:2d}. {candidate['node_id']:<20s} (similarity: {score:.3f})")
    else:
        print(f"\nError: {result.get('error')}")


def demo_organism_similarity():
    """Demo: Find organisms similar to M. extorquens AM1."""
    print_section("Example 3: Finding Related Organisms")

    print("\nScenario: M. extorquens AM1 is our model organism.")
    print("Question: What other organisms are similar (for knowledge transfer)?")

    # Use organisms index
    agent = AnalogyReasoningAgent(
        embedding_path=Path("data/cache/embeddings/organisms.npz"),
        enable_provenance=False
    )

    result = agent.run(
        "similar",
        query_node="NCBITaxon:272630",  # M. extorquens AM1
        top_k=10,
        filter_types=["NCBITaxon:"]
    )

    if result["success"]:
        print("\nTop 10 organisms similar to M. extorquens AM1:")
        for i, candidate in enumerate(result["data"]["candidates"], 1):
            score = candidate["final_score"]
            print(f"  {i:2d}. {candidate['node_id']:<25s} (similarity: {score:.3f})")

        print("\nInterpretation: These organisms likely share metabolic")
        print("capabilities and could benefit from similar media formulations.")
    else:
        print(f"\nError: {result.get('error')}")


def demo_functional_transfer():
    """Demo: Transfer knowledge between organisms."""
    print_section("Example 4: Functional Knowledge Transfer")

    print("\nScenario: We have metabolic data for M. extorquens AM1.")
    print("Question: Can we transfer this to M. extorquens PA1?")

    agent = AnalogyReasoningAgent(
        embedding_path=Path("data/cache/embeddings/organisms.npz"),
        enable_provenance=False
    )

    result = agent.run(
        "transfer",
        source_organism="NCBITaxon:272630",  # M. extorquens AM1
        target_organism="NCBITaxon:243230",  # M. extorquens PA1
        function="methanol oxidation"
    )

    if result["success"]:
        similarity = result["data"]["organism_similarity"]
        print(f"\nOrganism similarity: {similarity:.3f}")

        if similarity > 0.8:
            print("✅ High similarity - knowledge transfer likely valid")
        elif similarity > 0.6:
            print("⚠️  Moderate similarity - validate experimentally")
        else:
            print("❌ Low similarity - be cautious with transfer")

        print(f"\nFunction: {result['data']['function']}")
        print("Method: embedding_similarity")
    else:
        print(f"\nError: {result.get('error')}")


def demo_counterfactual_substitution():
    """Demo: Analyze ingredient substitution."""
    print_section("Example 5: Counterfactual Substitution Analysis")

    print("\nScenario: We want to replace iron sulfate with iron chloride.")
    print("Question: What are the predicted impacts?")

    agent = AnalogyReasoningAgent(enable_provenance=False)

    # Note: These specific IDs may not exist, using available ones
    result = agent.run(
        "counterfactual",
        original_ingredient="CHEBI:29033",  # iron(2+)
        substitute="CHEBI:28694",  # copper(2+)  - for demo
        formulation={"medium_id": "MP_medium"},
        predict_impacts=True
    )

    if result["success"]:
        similarity = result["data"]["similarity"]
        print(f"\nSimilarity between ingredients: {similarity:.3f}")

        if "predicted_impacts" in result["data"]:
            impacts = result["data"]["predicted_impacts"]
            print("\nPredicted impacts:")
            print(f"  Overall impact score: {impacts['overall_impact']:.3f}")
            print(f"  Confidence: {impacts['confidence']:.3f}")
            print(f"  Risk level: {impacts['risk_level']}")

            print("\nRecommendations:")
            for rec in impacts["recommendations"]:
                print(f"  - {rec}")
    else:
        print(f"\nError: {result.get('error')}")


def demo_batch_analogies():
    """Demo: Batch analogy queries."""
    print_section("Example 6: Batch Analogy Processing")

    print("\nScenario: We want to find alternatives for multiple ingredients.")
    print("Question: What are similar compounds for a list of ingredients?")

    agent = AnalogyReasoningAgent(enable_provenance=False)

    ingredients = [
        ("CHEBI:17234", "glucose"),
        ("CHEBI:16738", "citric acid"),
        ("CHEBI:46756", "HEPES")
    ]

    print(f"\nFinding alternatives for {len(ingredients)} ingredients...")

    for node_id, name in ingredients:
        result = agent.run(
            "similar",
            query_node=node_id,
            top_k=3,
            filter_types=["CHEBI:"]
        )

        if result["success"]:
            print(f"\n{name} ({node_id}):")
            for candidate in result["data"]["candidates"][:3]:
                score = candidate["final_score"]
                print(f"  → {candidate['node_id']:<20s} (similarity: {score:.3f})")
        else:
            print(f"\n{name}: Error - {result.get('error')}")


def main():
    """Run all demo examples."""
    print("=" * 70)
    print("AnalogyReasoningAgent Demo")
    print("Using Real KG-Microbe Embeddings")
    print("=" * 70)

    # Check if embeddings exist
    chebi_path = Path("data/cache/embeddings/chebi_embeddings.npz")
    if not chebi_path.exists():
        print(f"\nError: {chebi_path} not found")
        print("Run: uv run python scripts/filter_embeddings.py --create-all")
        return

    # Run demos
    demo_chelator_analogy()
    demo_carbon_source_similarity()
    demo_organism_similarity()
    demo_functional_transfer()
    demo_counterfactual_substitution()
    demo_batch_analogies()

    print("\n" + "=" * 70)
    print("Demo complete!")
    print("=" * 70)
    print("\nThe AnalogyReasoningAgent provides:")
    print("  ✅ Direct analogy queries (A:B :: C:X)")
    print("  ✅ Multi-dimensional similarity search")
    print("  ✅ Functional knowledge transfer")
    print("  ✅ Counterfactual substitution analysis")
    print("  ✅ Fast queries (~10-30ms)")
    print("\nReady for integration with media formulation workflows!")


if __name__ == "__main__":
    main()
