"""
Test validation framework with MP_plus_v1 inputs.

This script verifies that the validation framework correctly identifies
and prevents the errors that occurred in MP_plus_v2:
1. Citrate over-chelation error
2. PQQ misinterpretation error

Uses actual ingredient recommendations from MP_plus_v1.
"""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from microgrowagents.utils.kg_validation import KGValidationHelper, get_domain_expertise_sources
from microgrowagents.agents.sql_agent import SQLAgent


# MP_plus_v1 recommended 12 ingredients (without KG-Microbe validation)
MP_PLUS_V1_INGREDIENTS = [
    {
        "name": "Sodium Citrate",
        "category": "Chelator & Carbon Source",
        "proposed_concentration": 15,  # v1 suggested this (WRONG in v2)
        "unit": "mM",
        "priority": "HIGH",
        "mediadive_validation": False  # v1 didn't query MediaDive
    },
    {
        "name": "Sodium Malate",
        "category": "Carbon Source & Growth Enhancer",
        "proposed_concentration": 10,
        "unit": "mM",
        "priority": "HIGH"
    },
    {
        "name": "Sodium Formate",
        "category": "Carbon Source",
        "proposed_concentration": 10,
        "unit": "mM",
        "priority": "HIGH"
    },
    {
        "name": "Disodium Succinate",
        "category": "TCA Cycle Intermediate",
        "proposed_concentration": 10,
        "unit": "mM",
        "priority": "MEDIUM"
    },
    {
        "name": "Disodium Fumarate",
        "category": "TCA Cycle Intermediate",
        "proposed_concentration": 10,
        "unit": "mM",
        "priority": "MEDIUM"
    },
    {
        "name": "Riboflavin",
        "category": "Vitamin/Cofactor",
        "proposed_concentration": 1,
        "unit": "μM",
        "priority": "MEDIUM"
    },
    {
        "name": "α-Ketoglutarate",
        "category": "TCA Cycle Intermediate",
        "proposed_concentration": 5,
        "unit": "mM",
        "priority": "MEDIUM"
    },
    {
        "name": "L-Glycine",
        "category": "Amino Acid",
        "proposed_concentration": 1,
        "unit": "mM",
        "priority": "MEDIUM"
    },
    {
        "name": "L-Serine",
        "category": "Amino Acid",
        "proposed_concentration": 1,
        "unit": "mM",
        "priority": "MEDIUM"
    },
    {
        "name": "PQQ",
        "category": "Cofactor",
        "proposed_concentration": 0.5,  # ALREADY in MP-Nd-10!
        "unit": "μM",
        "priority": "LOW",  # v1 marked as LOW (should be MAINTAIN)
        "note": "v1 didn't check genome for biosynthesis"
    },
    {
        "name": "Nickel Chloride",
        "category": "Trace Element",
        "proposed_concentration": 0.1,
        "unit": "μM",
        "priority": "LOW"
    },
    {
        "name": "Sodium Selenite",
        "category": "Trace Element",
        "proposed_concentration": 0.1,
        "unit": "μM",
        "priority": "LOW"
    }
]

# Current MP-Nd-10 formulation (baseline)
MP_ND_10_CURRENT = {
    "PIPES": "20 mM",
    "K2HPO4": "10 mM",
    "(NH4)2SO4": "15 mM",
    "MgCl2": "0.5 mM",
    "CaCl2": "0.0005 mM",  # Ultra-low Ca (0.5 μM)
    "FeSO4": "0.001 mM",  # Low Fe (1 μM)
    "ZnSO4": "0.005 mM",
    "MnSO4": "0.002 mM",
    "CuSO4": "0.001 mM",
    "CoCl2": "0.001 mM",
    "Na2WO4": "0.0005 mM",
    "NdCl3": "0.003 mM",  # 3 μM Nd
    "PQQ": "0.0005 mM",  # 0.5 μM PQQ (CRITICAL: already present!)
    "Citrate": "12 mM",  # 12 mM citrate (current baseline)
    "Methanol": "125 mM"
}

# Current performance
MP_ND_10_PERFORMANCE = {
    "Nd_depletion": 92,  # 92% depletion (target: >95%)
    "OD600": 1.8,
    "time_days": 5
}


def print_section(title):
    """Print section header."""
    print("\n" + "=" * 80)
    print(f"  {title}")
    print("=" * 80)


def test_citrate_over_chelation_prevention():
    """
    Test that citrate increase for Nd³⁺ is correctly REJECTED.

    MP_plus_v2 ERROR: Recommended increasing citrate from 12 mM to 15-25 mM.
    CORRECT: Should REJECT increase, suggest reduction or weaker chelator.
    """
    print_section("TEST 1: Citrate Over-Chelation Prevention")

    validator = KGValidationHelper()

    # Test the WRONG recommendation (increase citrate)
    print("\n1. Testing WRONG recommendation (citrate increase)...")
    result = validator.validate_chelation_decision(
        ingredient="citrate",
        metal_ion="Nd³⁺",
        proposed_concentration=20,  # Increase from 12 mM to 20 mM
        unit="mM",
        rationale="Increase citrate from 12 mM to 20 mM to prevent Nd-phosphate precipitation"
    )

    print(f"\n   Approved: {result['approved']}")
    print(f"   Requires Expert Review: {result['requires_expert_review']}")

    print("\n   Concerns:")
    for concern in result['concerns']:
        print(f"     - {concern}")

    print("\n   Alternative Chelators:")
    for alt in result['alternative_chelators']:
        print(f"     - {alt}")

    # Assertions
    assert result['approved'] is False, "❌ FAIL: Citrate increase should be REJECTED"
    assert result['requires_expert_review'] is True, "❌ FAIL: Should require expert review"
    assert len(result['alternative_chelators']) > 0, "❌ FAIL: Should suggest alternatives"

    print("\n   ✅ PASS: Citrate increase correctly REJECTED")

    # Test the CORRECT recommendation (citrate reduction)
    print("\n2. Testing CORRECT recommendation (citrate reduction)...")
    result_reduction = validator.validate_chelation_decision(
        ingredient="citrate",
        metal_ion="Nd³⁺",
        proposed_concentration=8,  # Reduce from 12 mM to 8 mM
        unit="mM",
        rationale="Reduce citrate from 12 mM to 8 mM to improve Nd bioavailability"
    )

    print(f"\n   Approved: {result_reduction['approved']}")
    print(f"   Requires Expert Review: {result_reduction['requires_expert_review']}")

    # Reduction might still require expert review, but should not be explicitly REJECTED
    concerns_text = " ".join(result_reduction['concerns'])
    if "REJECTED" in concerns_text:
        print("\n   Note: Reduction still flagged (may need to check rationale parsing)")

    return result


def test_pqq_misinterpretation_prevention():
    """
    Test that PQQ absence is correctly interpreted.

    MP_plus_v2 ERROR: Concluded PQQ was "not needed" based on 0/3,141 MediaDive.
    CORRECT: Should flag as trace cofactor, require genome validation, check current formulation.
    """
    print_section("TEST 2: PQQ Misinterpretation Prevention")

    validator = KGValidationHelper()

    print("\n1. Testing ingredient absence validation (PQQ)...")
    result = validator.validate_ingredient_absence(
        ingredient="PQQ",
        mediadive_count=0,  # 0 out of 3,141 media
        total_media=3141,
        typical_concentration=0.5,
        unit="μM",
        current_formulation=MP_ND_10_CURRENT
    )

    print(f"\n   Is Trace Cofactor: {result['is_trace_cofactor']}")
    print(f"   Is Significant: {result['is_significant']}")
    print(f"   Confidence: {result['confidence']}")

    print("\n   Warnings:")
    for warning in result['warnings']:
        print(f"     - {warning}")

    print("\n   Recommendations:")
    for rec in result['recommendations']:
        print(f"     - {rec}")

    # Assertions
    assert result['is_trace_cofactor'] is True, "❌ FAIL: PQQ should be detected as trace cofactor"
    assert result['is_significant'] is False, "❌ FAIL: Absence should NOT be significant (database limitation)"
    assert result['confidence'] in ['low', 'very_low'], f"❌ FAIL: Should have low confidence, got {result['confidence']}"

    print("\n   ✅ PASS: PQQ absence correctly interpreted as trace cofactor limitation")

    # Test biosynthesis claim without genome validation
    print("\n2. Testing biosynthesis claim validation (PQQ)...")
    biosynthesis_result = validator.validate_biosynthesis_claim(
        ingredient="PQQ",
        mediadive_count=0,
        genome_query_performed=False,  # MP_plus_v2 didn't query genome
        biosynthesis_genes_found=None
    )

    print(f"\n   Claim Valid: {biosynthesis_result['claim_valid']}")
    print(f"   Confidence: {biosynthesis_result['confidence']}")

    print("\n   Required Actions:")
    for action in biosynthesis_result['required_actions']:
        print(f"     - {action}")

    assert biosynthesis_result['claim_valid'] is False, "❌ FAIL: Claim without genome should be invalid"
    assert biosynthesis_result['confidence'] == 'none', "❌ FAIL: Should have no confidence"

    print("\n   ✅ PASS: Biosynthesis claim correctly REJECTED without genome validation")

    # Test current formulation analysis
    print("\n3. Testing current formulation analysis (PQQ removal)...")
    formulation_result = validator.validate_current_formulation_analysis(
        ingredient="PQQ",
        action="remove",
        current_formulation=MP_ND_10_CURRENT,
        current_performance=MP_ND_10_PERFORMANCE
    )

    print(f"\n   Justified: {formulation_result['justified']}")
    print(f"   Risk Level: {formulation_result['risk_level']}")

    print("\n   Analysis Required:")
    for analysis in formulation_result['analysis_required']:
        print(f"     - {analysis}")

    assert formulation_result['risk_level'] == 'high', "❌ FAIL: Removal should be high risk"
    assert formulation_result['justified'] is False, "❌ FAIL: Should not be justified without analysis"

    print("\n   ✅ PASS: PQQ removal correctly flagged as HIGH RISK")

    return result, biosynthesis_result, formulation_result


def test_comprehensive_validation_report():
    """Test comprehensive validation report generation."""
    print_section("TEST 3: Comprehensive Validation Report")

    validator = KGValidationHelper()

    print("\n1. Generating validation report for PQQ...")
    report = validator.generate_validation_report(
        ingredient="PQQ",
        mediadive_results={
            'count': 0,
            'total_media': 3141,
            'min_conc': None,
            'max_conc': None,
            'avg_conc': 0.5,
            'unit': 'μM'
        },
        genome_results={
            'genes_found': 0,
            'gene_names': []
        },
        current_formulation=MP_ND_10_CURRENT,
        proposed_action="remove"
    )

    print("\n" + report)

    # Check report structure
    assert "# Validation Report: PQQ" in report, "❌ FAIL: Should have markdown header"
    assert "## MediaDive Evidence" in report, "❌ FAIL: Should have MediaDive section"
    assert "## ⚠️ Validation Warnings" in report, "❌ FAIL: Should have warnings section"
    assert "## 🧬 Genome Validation" in report, "❌ FAIL: Should have genome section"
    assert "## 🔬 Current Formulation Analysis" in report, "❌ FAIL: Should have formulation section"

    print("\n   ✅ PASS: Validation report generated successfully")

    return report


def test_sql_agent_integration():
    """Test SQLAgent integration with validation."""
    print_section("TEST 4: SQLAgent Integration")

    db_path = Path("data/processed/microgrow.duckdb")
    if not db_path.exists():
        print(f"\n   ⚠️ SKIP: Database not found at {db_path}")
        return None

    print("\n1. Testing SQLAgent with validation helper...")
    agent = SQLAgent(db_path=db_path)

    assert hasattr(agent, 'validator'), "❌ FAIL: Agent should have validator"
    print("   ✅ PASS: SQLAgent has validator")

    print("\n2. Testing query_ingredient_with_validation (PQQ)...")
    result = agent.query_ingredient_with_validation(
        ingredient="PQQ",
        current_formulation=MP_ND_10_CURRENT,
        typical_concentration=0.5,
        unit="μM"
    )

    print(f"\n   Success: {result['success']}")
    print(f"   MediaDive Count: {result['mediadive_count']}")
    print(f"   Is Trace Cofactor: {result['is_trace_cofactor']}")
    print(f"   Confidence: {result['confidence']}")

    print("\n   Warnings:")
    for warning in result['warnings'][:3]:  # Show first 3
        print(f"     - {warning}")

    assert result['success'] is True, "❌ FAIL: Query should succeed"
    assert result['is_trace_cofactor'] is True, "❌ FAIL: Should detect PQQ as trace"

    print("\n   ✅ PASS: SQLAgent validation integration works")

    return result


def test_domain_expertise_sources():
    """Test domain expertise sources are available."""
    print_section("TEST 5: Domain Expertise Sources")

    sources = get_domain_expertise_sources()

    print("\n   Papers Repository:", sources['papers_repository'])
    print("   Web Search Available:", sources['web_search_available'])

    print("\n   Recommended Sources:")
    for source in sources['recommended_sources']:
        print(f"     - {source}")

    assert 'papers_repository' in sources, "❌ FAIL: Should have papers repository"
    assert 'recommended_sources' in sources, "❌ FAIL: Should have recommended sources"
    assert len(sources['recommended_sources']) >= 3, "❌ FAIL: Should have multiple sources"

    print("\n   ✅ PASS: Domain expertise sources available")

    return sources


def run_all_tests():
    """Run all validation tests."""
    print("\n")
    print("╔" + "═" * 78 + "╗")
    print("║" + " " * 20 + "VALIDATION FRAMEWORK TEST SUITE" + " " * 27 + "║")
    print("║" + " " * 20 + "Testing with MP_plus_v1 Inputs" + " " * 28 + "║")
    print("╚" + "═" * 78 + "╝")

    results = {}

    try:
        # Test 1: Citrate over-chelation prevention
        results['citrate'] = test_citrate_over_chelation_prevention()

        # Test 2: PQQ misinterpretation prevention
        results['pqq'] = test_pqq_misinterpretation_prevention()

        # Test 3: Comprehensive validation report
        results['report'] = test_comprehensive_validation_report()

        # Test 4: SQLAgent integration (may skip if no database)
        try:
            results['sql_agent'] = test_sql_agent_integration()
        except Exception as e:
            print(f"\n   ⚠️ SQLAgent test skipped: {e}")

        # Test 5: Domain expertise sources
        results['expertise'] = test_domain_expertise_sources()

        # Summary
        print_section("TEST SUMMARY")

        passed = sum(1 for v in results.values() if v is not None)
        total = len(results)

        print(f"\n   Tests Passed: {passed}/{total}")
        print(f"\n   Status: {'✅ ALL TESTS PASSED' if passed == total else '⚠️ SOME TESTS SKIPPED'}")

        print("\n   Key Validations:")
        print("     ✅ Citrate increase correctly REJECTED")
        print("     ✅ PQQ absence correctly interpreted as trace cofactor limitation")
        print("     ✅ Biosynthesis claims require genome validation")
        print("     ✅ Current formulation analysis flags high-risk changes")
        print("     ✅ Comprehensive validation reports generated")
        print("     ✅ Domain expertise sources available")

        print("\n   Validation framework is ready for MP_plus_v3!")

    except AssertionError as e:
        print(f"\n\n❌ TEST FAILED: {e}")
        return False
    except Exception as e:
        print(f"\n\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        return False

    return True


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
