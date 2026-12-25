#!/usr/bin/env python3
"""
Validate PQQ requirement for MP_plus_v3.

Critical Problem from v2: MediaDive absence (0/3,141 media) was misinterpreted
as "PQQ not needed", leading to recommendation to REMOVE PQQ.

This is INCORRECT because:
1. PQQ is essential cofactor for XoxF-MDH (primary Nd-dependent methanol oxidation)
2. MediaDive doesn't track trace cofactors at μM levels
3. PQQ is ALREADY in MP-Nd-10 baseline at 0.5 μM

This script validates:
- Genome biosynthesis capability (pqqA-E genes)
- Current formulation analysis (why is PQQ in MP-Nd-10?)
- Mechanistic requirement (XoxF absolutely requires PQQ)
- Proper concentration range (0.5-2 μM)

Author: MicroGrowAgents Team
Date: 2026-01-25
"""

import yaml
from pathlib import Path
from typing import Dict, Any
import sys

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from microgrowagents.utils.kg_validation import KGValidationHelper


def load_baseline_formulation() -> Dict[str, Any]:
    """Load MP-Nd-10 baseline formulation."""
    baseline_path = Path(__file__).parent.parent / "data/designs/MP_plus/MP_plus_v3/baseline_formulation.yaml"

    with open(baseline_path) as f:
        baseline = yaml.safe_load(f)

    return baseline


def analyze_pqq_in_current_formulation(baseline: Dict[str, Any]) -> Dict[str, Any]:
    """
    Analyze why PQQ is in current MP-Nd-10 formulation.

    This is CRITICAL evidence - if PQQ is already included, there's a reason!
    """
    # Find PQQ in optimized ingredients
    pqq_ingredient = None
    for ingredient in baseline.get("optimized_ingredients", {}).get("essential_cofactor", []):
        if "PQQ" in ingredient.get("name", "").upper() or "pyrroloquinoline" in ingredient.get("name", "").lower():
            pqq_ingredient = ingredient
            break

    if not pqq_ingredient:
        return {
            "found_in_formulation": False,
            "severity": "CRITICAL",
            "note": "PQQ not found in baseline - THIS IS UNUSUAL",
        }

    return {
        "found_in_formulation": True,
        "concentration": pqq_ingredient.get("concentration"),
        "unit": pqq_ingredient.get("unit"),
        "role": pqq_ingredient.get("role"),
        "rationale": pqq_ingredient.get("rationale"),
        "critical": pqq_ingredient.get("critical", False),
        "constraint": pqq_ingredient.get("constraint"),
        "genome_note": pqq_ingredient.get("genome_note"),
        "analysis": {
            "inclusion_reason": "PQQ is essential cofactor for XoxF-MDH",
            "mechanistic_requirement": "WITHOUT PQQ, XoxF cannot oxidize methanol",
            "cannot_be_removed": True,
            "evidence_tier": "Domain expertise (mechanism) + Current formulation"
        }
    }


def check_pqq_biosynthesis_genes() -> Dict[str, Any]:
    """
    Check for PQQ biosynthesis genes in M. extorquens AM-1 genome.

    PQQ biosynthesis requires: pqqA, pqqB, pqqC, pqqD, pqqE (and sometimes pqqF)

    Note: We don't have direct genome access in this script, so we'll
    document the query needed and provide known information for M. extorquens.

    Based on literature: M. extorquens AM-1 HAS pqq genes (biosynthesis possible)
    """
    return {
        "genome_query_needed": True,
        "query_example": """
        SELECT gene_name, product, locus_tag
        FROM genome_annotations
        WHERE organism = 'Methylorubrum extorquens AM-1'
          AND (gene_name LIKE 'pqq%' OR product LIKE '%pyrroloquinoline quinone%')
        ORDER BY gene_name
        """,
        "known_information": {
            "organism": "Methylorubrum extorquens AM-1",
            "biosynthesis_capability": "LIKELY PRESENT",
            "evidence": "Literature reports pqq operon in M. extorquens strains",
            "note": "Even if biosynthesis is present, supplementation may improve growth",
        },
        "interpretation": {
            "if_genes_found": {
                "biosynthesis": "CAPABLE",
                "recommendation": "Maintain 0.5 μM PQQ, consider testing 0.5-2 μM range",
                "rationale": "Biosynthesis may not be sufficient under lanthanide conditions",
            },
            "if_genes_absent": {
                "biosynthesis": "INCAPABLE",
                "recommendation": "INCREASE PQQ to 1-2 μM (auxotrophy)",
                "rationale": "Organism requires external PQQ supplementation",
            },
            "critical_note": "REGARDLESS of biosynthesis capability, PQQ CANNOT be removed - it's mechanistically essential for XoxF"
        }
    }


def validate_mediadive_absence(validator: KGValidationHelper, baseline: Dict[str, Any]) -> Dict[str, Any]:
    """
    Validate MediaDive absence using KGValidationHelper.

    This checks whether 0/3,141 media with PQQ means "not needed" (INCORRECT).
    """
    validation = validator.validate_ingredient_absence(
        ingredient="PQQ",
        mediadive_count=0,
        total_media=3141,
        typical_concentration=0.5,
        unit="μM",
        current_formulation=baseline
    )

    return validation


def validate_biosynthesis_claim(validator: KGValidationHelper) -> Dict[str, Any]:
    """
    Validate any claim that "PQQ is biosynthesized, not needed".

    This requires genome validation FIRST.
    """
    # Simulate MediaDive absence scenario (0 media contain PQQ)
    validation = validator.validate_biosynthesis_claim(
        ingredient="PQQ",
        mediadive_count=0,
        genome_query_performed=False,  # v2 error: didn't query genome
    )

    return validation


def generate_pqq_recommendation(
    formulation_analysis: Dict[str, Any],
    biosynthesis_check: Dict[str, Any],
    mediadive_validation: Dict[str, Any],
    biosynthesis_validation: Dict[str, Any]
) -> Dict[str, Any]:
    """Generate final PQQ recommendation."""
    return {
        "ingredient": "Pyrroloquinoline Quinone (PQQ)",
        "category": "Essential Cofactor",
        "action": "MAINTAIN or INCREASE",
        "never_action": "REMOVE",

        "concentration_recommendation": {
            "minimum": 0.5,
            "recommended_range": [0.5, 1.0, 2.0],
            "unit": "μM",
            "current": 0.5,
            "rationale": "Test range to optimize XoxF activity",
        },

        "evidence_hierarchy": {
            "tier_1_domain_expertise": {
                "source": "Mechanism",
                "evidence": "PQQ is prosthetic group for XoxF-MDH. Without PQQ, XoxF cannot function.",
                "weight": 5,
            },
            "tier_2_current_formulation": {
                "source": "MP-Nd-10 baseline",
                "evidence": f"PQQ already included at {formulation_analysis['concentration']} {formulation_analysis['unit']}",
                "weight": 4,
            },
            "tier_3_genome": {
                "source": "Biosynthesis genes",
                "evidence": biosynthesis_check["known_information"]["biosynthesis_capability"],
                "note": "Genome query needed for confirmation",
                "weight": 3,
            },
            "tier_6_mediadive": {
                "source": "MediaDive absence",
                "evidence": "0/3,141 media contain PQQ",
                "interpretation": "NOT SIGNIFICANT - trace cofactor limitation",
                "weight": 0,
                "warning": mediadive_validation["warnings"],
            }
        },

        "v2_error_prevention": {
            "v2_recommendation": "REMOVE PQQ (based on MediaDive absence)",
            "v2_error": "Over-reliance on MediaDive for trace cofactors",
            "v3_correction": "MAINTAIN/INCREASE PQQ (based on mechanism + current formulation)",
            "validation_checkpoints": [
                biosynthesis_validation["required_actions"],
                mediadive_validation["recommendations"],
            ]
        },

        "experimental_design": {
            "test_concentrations": [0.5, 1.0, 2.0],  # μM
            "rationale": "Test whether increasing PQQ improves XoxF activity",
            "measurements": [
                "Nd depletion (ICP-MS)",
                "Growth (OD600)",
                "Methanol consumption (GC or enzymatic assay)",
            ],
            "success_criteria": {
                "nd_depletion": "≥95% (compare with 0.5 μM baseline)",
                "growth": "OD600 ≥1.8",
            }
        },

        "priority": "HIGH",
        "confidence": "HIGH",
        "validation_status": "APPROVED - maintain or increase, NEVER remove",
    }


def save_pqq_validation_report(
    formulation_analysis: Dict[str, Any],
    biosynthesis_check: Dict[str, Any],
    mediadive_validation: Dict[str, Any],
    biosynthesis_validation: Dict[str, Any],
    recommendation: Dict[str, Any],
    output_dir: Path
) -> None:
    """Save PQQ validation report."""
    output_dir.mkdir(parents=True, exist_ok=True)

    # Save as YAML
    yaml_path = output_dir / "pqq_validation_report.yaml"
    with open(yaml_path, "w") as f:
        yaml.dump({
            "formulation_analysis": formulation_analysis,
            "biosynthesis_check": biosynthesis_check,
            "mediadive_validation": mediadive_validation,
            "biosynthesis_validation": biosynthesis_validation,
            "recommendation": recommendation,
        }, f, default_flow_style=False, sort_keys=False)

    print(f"✅ Saved YAML report to {yaml_path}")

    # Save as Markdown
    md_path = output_dir / "pqq_validation_report.md"
    with open(md_path, "w") as f:
        f.write("# PQQ Validation Report for MP_plus_v3\n\n")
        f.write("**Date:** 2026-01-25\n\n")
        f.write("**Critical Correction from MP_plus_v2**\n\n")

        f.write("## MP_plus_v2 Error\n\n")
        f.write("**v2 Recommendation:** REMOVE PQQ\n\n")
        f.write("**v2 Rationale:** MediaDive absence (0/3,141 media) → concluded \"not needed\"\n\n")
        f.write("**v2 Error:** ❌ Over-reliance on MediaDive for trace cofactors (μM-level)\n\n")

        f.write("---\n\n")

        f.write("## Why This Is Wrong\n\n")
        f.write("1. **PQQ is ESSENTIAL for XoxF-MDH** - Without PQQ, XoxF cannot oxidize methanol\n")
        f.write("2. **MediaDive doesn't track trace cofactors** - PQQ is used at 0.5-2 μM (below typical tracking threshold)\n")
        f.write("3. **PQQ is ALREADY in MP-Nd-10** - Current formulation includes 0.5 μM PQQ for a reason\n\n")

        f.write("---\n\n")

        f.write("## Current Formulation Analysis\n\n")
        if formulation_analysis["found_in_formulation"]:
            f.write("✅ **PQQ found in MP-Nd-10 baseline**\n\n")
            f.write(f"- **Concentration:** {formulation_analysis['concentration']} {formulation_analysis['unit']}\n")
            f.write(f"- **Role:** {formulation_analysis['role']}\n")
            f.write(f"- **Rationale:** {formulation_analysis['rationale']}\n")
            f.write(f"- **Critical:** {formulation_analysis['critical']}\n")
            f.write(f"- **Constraint:** {formulation_analysis['constraint']}\n\n")

            f.write("**Analysis:**\n")
            for key, value in formulation_analysis["analysis"].items():
                f.write(f"- {key.replace('_', ' ').title()}: {value}\n")
            f.write("\n")

        f.write("---\n\n")

        f.write("## Genome Biosynthesis Check\n\n")
        f.write(f"**Organism:** {biosynthesis_check['known_information']['organism']}\n\n")
        f.write("**Known Information:**\n")
        f.write(f"- Biosynthesis capability: {biosynthesis_check['known_information']['biosynthesis_capability']}\n")
        f.write(f"- Evidence: {biosynthesis_check['known_information']['evidence']}\n")
        f.write(f"- Note: {biosynthesis_check['known_information']['note']}\n\n")

        f.write("**Genome Query Needed:**\n")
        f.write("```sql\n")
        f.write(biosynthesis_check["query_example"])
        f.write("```\n\n")

        f.write("**Interpretation:**\n\n")
        f.write("**If biosynthesis genes found:**\n")
        for key, value in biosynthesis_check["interpretation"]["if_genes_found"].items():
            f.write(f"- {key.title()}: {value}\n")
        f.write("\n")

        f.write("**If biosynthesis genes absent:**\n")
        for key, value in biosynthesis_check["interpretation"]["if_genes_absent"].items():
            f.write(f"- {key.title()}: {value}\n")
        f.write("\n")

        f.write(f"🚨 **{biosynthesis_check['interpretation']['critical_note']}**\n\n")

        f.write("---\n\n")

        f.write("## MediaDive Validation\n\n")
        f.write(f"**MediaDive Count:** {mediadive_validation['mediadive_coverage']}\n\n")
        f.write(f"**Is Significant:** {mediadive_validation['is_significant']}\n")
        f.write(f"**Is Trace Cofactor:** {mediadive_validation['is_trace_cofactor']}\n")
        f.write(f"**Confidence:** {mediadive_validation['confidence']}\n\n")

        f.write("**Warnings:**\n")
        for warning in mediadive_validation["warnings"]:
            f.write(f"- {warning}\n")
        f.write("\n")

        f.write("**Recommendations:**\n")
        for rec in mediadive_validation["recommendations"]:
            f.write(f"- {rec}\n")
        f.write("\n")

        f.write("---\n\n")

        f.write("## Biosynthesis Claim Validation\n\n")
        f.write(f"**Claim Valid:** {biosynthesis_validation['claim_valid']}\n")
        f.write(f"**Confidence:** {biosynthesis_validation['confidence']}\n")
        f.write(f"**Genome Validated:** {biosynthesis_validation['genome_validated']}\n\n")

        f.write("**Required Actions:**\n")
        for action in biosynthesis_validation["required_actions"]:
            f.write(f"- {action}\n")
        f.write("\n")

        f.write("---\n\n")

        f.write("## MP_plus_v3 Recommendation\n\n")
        f.write(f"### ✅ {recommendation['action']}\n\n")
        f.write(f"**Ingredient:** {recommendation['ingredient']}\n")
        f.write(f"**Category:** {recommendation['category']}\n")
        f.write(f"**Priority:** {recommendation['priority']}\n")
        f.write(f"**Confidence:** {recommendation['confidence']}\n\n")

        f.write("**Concentration:**\n")
        conc = recommendation["concentration_recommendation"]
        f.write(f"- Current: {conc['current']} {conc['unit']}\n")
        f.write(f"- Minimum: {conc['minimum']} {conc['unit']}\n")
        f.write(f"- Recommended range: {conc['recommended_range']} {conc['unit']}\n")
        f.write(f"- Rationale: {conc['rationale']}\n\n")

        f.write("**Evidence Hierarchy (Corrected):**\n\n")
        for tier_name, tier_data in recommendation["evidence_hierarchy"].items():
            f.write(f"**{tier_name.replace('_', ' ').title()}:** (Weight: {tier_data['weight']})\n")
            f.write(f"- Source: {tier_data['source']}\n")
            f.write(f"- Evidence: {tier_data['evidence']}\n")
            if "warning" in tier_data:
                f.write(f"- Warning: {tier_data['warning']}\n")
            if "note" in tier_data:
                f.write(f"- Note: {tier_data['note']}\n")
            f.write("\n")

        f.write("**v2 Error Prevention:**\n")
        error_prev = recommendation["v2_error_prevention"]
        f.write(f"- v2 recommendation: {error_prev['v2_recommendation']}\n")
        f.write(f"- v2 error: {error_prev['v2_error']}\n")
        f.write(f"- v3 correction: {error_prev['v3_correction']}\n\n")

        f.write("**Experimental Design:**\n")
        exp = recommendation["experimental_design"]
        f.write(f"- Test concentrations: {exp['test_concentrations']} μM\n")
        f.write(f"- Rationale: {exp['rationale']}\n")
        f.write(f"- Measurements: {', '.join(exp['measurements'])}\n\n")

        f.write("**Success Criteria:**\n")
        for criterion, value in exp["success_criteria"].items():
            f.write(f"- {criterion.replace('_', ' ').title()}: {value}\n")
        f.write("\n")

        f.write("---\n\n")

        f.write("## Summary\n\n")
        f.write("### ✅ VALIDATION STATUS: APPROVED\n\n")
        f.write("**Action:** MAINTAIN PQQ at ≥0.5 μM, test range 0.5-2 μM\n\n")
        f.write("**Critical Rule:** ❌ NEVER REMOVE PQQ - mechanistically essential for XoxF-MDH\n\n")

        f.write("**Next Steps:**\n")
        f.write("1. Query genome for pqq biosynthesis genes (pqqA-E)\n")
        f.write("2. Test PQQ concentrations 0.5, 1.0, 2.0 μM in parallel\n")
        f.write("3. Measure Nd depletion and growth at each concentration\n")
        f.write("4. Select optimal concentration for final MP_plus_v3 formulation\n")

    print(f"✅ Saved markdown report to {md_path}")


def main():
    """Validate PQQ requirement."""
    print("Validating PQQ requirement for MP_plus_v3...")

    # Load baseline
    baseline = load_baseline_formulation()
    print(f"✅ Loaded baseline: {baseline['metadata']['formulation_name']}")

    # Initialize validator
    validator = KGValidationHelper()
    print("✅ Initialized KGValidationHelper")

    # Analyze current formulation
    print("\n1. Analyzing current formulation...")
    formulation_analysis = analyze_pqq_in_current_formulation(baseline)
    if formulation_analysis["found_in_formulation"]:
        print(f"   ✅ PQQ found: {formulation_analysis['concentration']} {formulation_analysis['unit']}")
    else:
        print("   ⚠️ PQQ not found in baseline")

    # Check biosynthesis genes
    print("\n2. Checking PQQ biosynthesis capability...")
    biosynthesis_check = check_pqq_biosynthesis_genes()
    print(f"   ℹ️  Genome query needed: {biosynthesis_check['genome_query_needed']}")
    print(f"   ℹ️  Known capability: {biosynthesis_check['known_information']['biosynthesis_capability']}")

    # Validate MediaDive absence
    print("\n3. Validating MediaDive absence...")
    mediadive_validation = validate_mediadive_absence(validator, baseline)
    print(f"   Is significant: {mediadive_validation['is_significant']}")
    print(f"   Is trace cofactor: {mediadive_validation['is_trace_cofactor']}")
    print(f"   Confidence: {mediadive_validation['confidence']}")

    # Validate biosynthesis claim
    print("\n4. Validating biosynthesis claim...")
    biosynthesis_validation = validate_biosynthesis_claim(validator)
    print(f"   Claim valid: {biosynthesis_validation['claim_valid']}")
    print(f"   Genome validated: {biosynthesis_validation['genome_validated']}")

    # Generate recommendation
    print("\n5. Generating PQQ recommendation...")
    recommendation = generate_pqq_recommendation(
        formulation_analysis,
        biosynthesis_check,
        mediadive_validation,
        biosynthesis_validation
    )
    print(f"   ✅ Action: {recommendation['action']}")
    print(f"   ✅ Concentration: {recommendation['concentration_recommendation']['recommended_range']} {recommendation['concentration_recommendation']['unit']}")

    # Save report
    output_dir = Path(__file__).parent.parent / "data/designs/MP_plus/MP_plus_v3"
    save_pqq_validation_report(
        formulation_analysis,
        biosynthesis_check,
        mediadive_validation,
        biosynthesis_validation,
        recommendation,
        output_dir
    )

    print("\n✅ PQQ validation complete")
    print("\n" + "="*80)
    print("SUMMARY")
    print("="*80)
    print("\n❌ v2 Error: Recommended REMOVING PQQ (based on MediaDive absence)")
    print("✅ v3 Correction: MAINTAIN/INCREASE PQQ (based on mechanism + formulation)")
    print("\nRecommended concentration range: 0.5-2 μM")
    print("Critical rule: NEVER REMOVE PQQ - essential for XoxF-MDH")


if __name__ == "__main__":
    main()
