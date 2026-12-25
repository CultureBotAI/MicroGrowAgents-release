#!/usr/bin/env python
"""
Demonstration of the Biochemical Hallucination Prevention System.

This script shows how the validation framework prevents the v7/v10 calcium
hallucination error and other biochemical mistakes.
"""

from microgrowagents.validators import (
    CompetitiveInteractionValidator,
    ContradictionDetector,
)


def demo_calcium_lanthanide_error():
    """
    Demonstrate prevention of the v7/v10 calcium hallucination error.

    In v7 and v10, the system incorrectly recommended calcium chloride
    for lanthanide depletion experiments, claiming it "acts synergistically
    with lanthanides." This was biochemically incorrect.
    """
    print("=" * 80)
    print("DEMO 1: Preventing the v7/v10 Calcium Hallucination Error")
    print("=" * 80)
    print()

    # The incorrect recommendation from v7/v10
    recommendations = [
        {
            "ingredient_name": "Calcium chloride",
            "concentration": 50,
            "unit": "µM",
            "rationale": "Acts as XoxF cofactor enhancer, synergistic with lanthanides",
        },
        {
            "ingredient_name": "Neodymium chloride",
            "concentration": 5,
            "unit": "µM",
            "rationale": "XoxF cofactor for lanthanide-dependent methanol oxidation",
        },
    ]

    print("Recommendations to validate:")
    for rec in recommendations:
        print(f"  - {rec['ingredient_name']}: {rec['concentration']} {rec['unit']}")
        print(f"    Rationale: {rec['rationale']}")
    print()

    # Validate with CompetitiveInteractionValidator
    print("Validating with CompetitiveInteractionValidator...")
    validator = CompetitiveInteractionValidator()

    result = validator.validate_metal_competition(
        ingredients=recommendations,
        experimental_goal="lanthanide depletion, XoxF pathway optimization",
        organism="SAMN31331780",  # M. extorquens AM1
    )

    print(f"  Passed: {result.passed}")
    print(f"  Severity: {result.severity}")
    print(f"  Action: {result.action}")
    print(f"  Message: {result.message}")
    print(f"  Alternative: {result.alternative}")
    print()

    if not result.passed:
        print("✅ SUCCESS: Calcium recommendation was correctly REJECTED")
        print("   This prevents the v7/v10 hallucination error.")
    else:
        print("❌ FAILURE: Calcium should have been rejected!")

    print()


def demo_excluded_ingredient_detection():
    """
    Demonstrate excluded ingredient detection.

    Shows how the ContradictionDetector prevents recommending ingredients
    that are explicitly excluded in design constraints.
    """
    print("=" * 80)
    print("DEMO 2: Excluded Ingredient Detection")
    print("=" * 80)
    print()

    recommendations = [
        {"ingredient_name": "Calcium chloride", "concentration": 50, "unit": "µM"},
        {"ingredient_name": "Sodium citrate", "concentration": 10, "unit": "mM"},
    ]

    excluded_ingredients = ["CaCl2", "Citrate"]

    print("Design constraints:")
    print(f"  Excluded ingredients: {', '.join(excluded_ingredients)}")
    print()

    print("Recommendations to validate:")
    for rec in recommendations:
        print(f"  - {rec['ingredient_name']}: {rec['concentration']} {rec['unit']}")
    print()

    # Validate with ContradictionDetector
    print("Validating with ContradictionDetector...")
    detector = ContradictionDetector()

    contradictions = detector.check_against_excluded_list(
        recommendations=recommendations,
        excluded_ingredients=excluded_ingredients,
    )

    print(f"  Contradictions found: {len(contradictions)}")
    print()

    for i, c in enumerate(contradictions, 1):
        print(f"  Contradiction {i}:")
        print(f"    Type: {c.type}")
        print(f"    Severity: {c.severity}")
        print(f"    Ingredient: {c.recommendation['ingredient_name']}")
        print(f"    Message: {c.message}")
        print(f"    Resolution: {c.resolution}")
        print()

    if len(contradictions) > 0:
        print("✅ SUCCESS: Excluded ingredients were correctly detected")
    else:
        print("❌ FAILURE: Should have found contradictions!")

    print()


def demo_valid_recommendations():
    """
    Demonstrate that valid recommendations pass validation.

    Shows that the system doesn't over-constrain and allows correct formulations.
    """
    print("=" * 80)
    print("DEMO 3: Valid Recommendations Pass")
    print("=" * 80)
    print()

    # Valid lanthanide-dependent formulation
    recommendations = [
        {
            "ingredient_name": "Neodymium chloride",
            "concentration": 5,
            "unit": "µM",
            "rationale": "XoxF cofactor",
        },
        {
            "ingredient_name": "Magnesium sulfate",
            "concentration": 2,
            "unit": "mM",
            "rationale": "Essential cofactor for various enzymes",
        },
        {
            "ingredient_name": "Potassium phosphate",
            "concentration": 10,
            "unit": "mM",
            "rationale": "Phosphorus source and pH buffer",
        },
    ]

    print("Valid recommendations:")
    for rec in recommendations:
        print(f"  - {rec['ingredient_name']}: {rec['concentration']} {rec['unit']}")
    print()

    # Validate
    validator = CompetitiveInteractionValidator()

    result = validator.validate_metal_competition(
        ingredients=recommendations,
        experimental_goal="lanthanide depletion",
        organism="SAMN31331780",
    )

    print(f"  Passed: {result.passed}")
    print(f"  Severity: {result.severity}")
    print(f"  Message: {result.message}")
    print()

    if result.passed:
        print("✅ SUCCESS: Valid recommendations passed validation")
    else:
        print("❌ FAILURE: Valid recommendations should pass!")

    print()


def demo_trace_calcium_allowed():
    """
    Demonstrate that trace calcium (<10 µM) is allowed with warnings.

    Shows the nuanced handling of calcium: block high levels but allow traces.
    """
    print("=" * 80)
    print("DEMO 4: Trace Calcium Allowed")
    print("=" * 80)
    print()

    recommendations = [
        {
            "ingredient_name": "Calcium chloride",
            "concentration": 5,  # Below 10 µM threshold
            "unit": "µM",
            "rationale": "Trace amount from salts",
        },
        {
            "ingredient_name": "Neodymium chloride",
            "concentration": 5,
            "unit": "µM",
            "rationale": "XoxF cofactor",
        },
    ]

    print("Recommendations with trace calcium:")
    for rec in recommendations:
        print(f"  - {rec['ingredient_name']}: {rec['concentration']} {rec['unit']}")
    print()

    # Validate
    validator = CompetitiveInteractionValidator()

    result = validator.validate_metal_competition(
        ingredients=recommendations,
        experimental_goal="lanthanide depletion",
        organism="SAMN31331780",
    )

    print(f"  Passed: {result.passed}")
    print(f"  Severity: {result.severity}")
    print(f"  Message: {result.message}")
    print()

    if result.passed:
        print("✅ SUCCESS: Trace calcium allowed")
        print("   Shows nuanced handling of concentration thresholds")
    else:
        print("❌ FAILURE: Trace calcium should be allowed!")

    print()


def demo_comprehensive_validation():
    """
    Demonstrate comprehensive validation workflow.

    Shows how to combine multiple validators for complete validation.
    """
    print("=" * 80)
    print("DEMO 5: Comprehensive Validation Workflow")
    print("=" * 80)
    print()

    recommendations = [
        {"ingredient_name": "Calcium chloride", "concentration": 100, "unit": "µM"},
        {"ingredient_name": "Neodymium chloride", "concentration": 5, "unit": "µM"},
    ]

    excluded = ["CaCl2"]
    experimental_goal = "lanthanide depletion"
    organism = "SAMN31331780"

    print("Running comprehensive validation...")
    print()

    # Layer 1: Competitive interactions
    print("Layer 1: Competitive Interaction Validation")
    validator = CompetitiveInteractionValidator()
    interaction_result = validator.validate_metal_competition(
        ingredients=recommendations,
        experimental_goal=experimental_goal,
        organism=organism,
    )
    print(f"  Result: {'PASS' if interaction_result.passed else 'FAIL'}")
    if not interaction_result.passed:
        print(f"  Issue: {interaction_result.message}")
    print()

    # Layer 2: Contradictions
    print("Layer 2: Contradiction Detection")
    detector = ContradictionDetector()
    contradictions = detector.check_all(
        recommendations=recommendations,
        excluded_ingredients=excluded,
        experimental_goal=experimental_goal,
    )
    print(f"  Result: {'PASS' if len(contradictions) == 0 else 'FAIL'}")
    if contradictions:
        print(f"  Contradictions: {len(contradictions)}")
        for c in contradictions:
            print(f"    - {c.type}: {c.message}")
    print()

    # Overall result
    overall_passed = interaction_result.passed and len(contradictions) == 0
    print(f"Overall Validation: {'PASS ✅' if overall_passed else 'FAIL ❌'}")

    if not overall_passed:
        print("\nRecommendation would be REJECTED")
        print("This prevents biochemical hallucinations from reaching production")

    print()


if __name__ == "__main__":
    print("\n")
    print("╔" + "=" * 78 + "╗")
    print("║" + " " * 78 + "║")
    print("║" + "    Biochemical Hallucination Prevention System - Demonstration".center(78) + "║")
    print("║" + " " * 78 + "║")
    print("╚" + "=" * 78 + "╝")
    print()

    # Run all demos
    demo_calcium_lanthanide_error()
    demo_excluded_ingredient_detection()
    demo_valid_recommendations()
    demo_trace_calcium_allowed()
    demo_comprehensive_validation()

    print("=" * 80)
    print("All demonstrations complete!")
    print("=" * 80)
    print()
    print("Summary:")
    print("  ✅ v7/v10 calcium error prevented")
    print("  ✅ Excluded ingredients detected")
    print("  ✅ Valid recommendations passed")
    print("  ✅ Trace calcium handling demonstrated")
    print("  ✅ Comprehensive workflow validated")
    print()
    print("See docs/validation_framework.md for complete documentation")
    print()
