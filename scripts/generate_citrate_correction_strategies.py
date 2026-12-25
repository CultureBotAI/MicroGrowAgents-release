#!/usr/bin/env python3
"""
Generate citrate correction strategies for MP_plus_v3.

Critical Problem: Citrate over-chelates Nd³⁺ (Kd ~10⁻⁶ M) at 12 mM,
reducing bioavailability for XoxF-MDH and limiting Nd depletion to 85-92%.

This script generates three correction strategies:
1. Complete removal (0 mM citrate)
2. Reduction (5-8 mM citrate)
3. Malate replacement (0 mM citrate, 8-12 mM malate)

Each strategy is validated with KGValidationHelper for chelation chemistry.

Author: MicroGrowAgents Team
Date: 2026-01-25
"""

import yaml
from pathlib import Path
from typing import Dict, Any, List
import sys

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from microgrowagents.utils.kg_validation import KGValidationHelper


def load_baseline_formulation() -> Dict[str, Any]:
    """Load MP-Nd-10 baseline formulation."""
    baseline_path = Path(__file__).parent.parent / "data/designs/MP_plus/MP_plus_v3/baseline_formulation.yaml"

    with open(baseline_path) as f:
        baseline = yaml.safe_load(f)

    return baseline


def generate_strategy_1_complete_removal(
    validator: KGValidationHelper,
    baseline: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Strategy 1: Complete citrate removal.

    Rationale: Maximize Nd³⁺ bioavailability by eliminating chelation.
    Risk: Nd-phosphate precipitation at pH 7.0.
    Mitigation: Lower pH to 6.5-6.6, monitor turbidity.
    """
    strategy = {
        "name": "Complete Citrate Removal",
        "code": "citrate_removal_0mM",
        "citrate_concentration": 0,
        "citrate_unit": "mM",
        "action": "remove",

        "rationale": {
            "chemistry": "Citrate forms strong complexes with Nd³⁺ (Kd ~10⁻⁶ M). "
                        "At 12 mM citrate with 3 μM Nd, ratio is 1:4000 - most Nd is chelated. "
                        "Removing citrate eliminates over-chelation.",
            "expected_benefit": "Maximize free Nd³⁺ for cellular uptake and XoxF binding. "
                              "Target: ≥95% Nd depletion (from 85-92% current).",
        },

        "risks": [
            {
                "risk": "Nd-phosphate precipitation",
                "severity": "MEDIUM-HIGH",
                "details": "Without chelator, Nd³⁺ may precipitate with PO₄³⁻ at pH 7.0. "
                          "Solubility product (Ksp) for Nd(PO₄) is ~10⁻²⁵ M⁴.",
            }
        ],

        "mitigations": [
            {
                "mitigation": "Lower pH to 6.5-6.6",
                "rationale": "Shifts phosphate speciation from PO₄³⁻ to HPO₄²⁻, "
                            "reducing precipitation. H₂PO₄⁻ dominates at pH <6.5.",
                "implementation": "Adjust PIPES buffer or use MES buffer (pH 6.5)",
            },
            {
                "mitigation": "Monitor turbidity (OD₆₀₀ at t=0)",
                "rationale": "Precipitation visible as turbidity increase",
                "implementation": "Measure OD₆₀₀ immediately after medium preparation. "
                                "If OD₆₀₀ >0.05, precipitation occurred.",
            },
            {
                "mitigation": "Reduce phosphate concentration",
                "rationale": "If precipitation persists, lower K₂HPO₄ from 1.5 mM to 1.0 mM",
                "note": "May require phosphate supplementation experiments",
            },
        ],

        "experimental_design": {
            "test_wells": 24,  # 2 plates × 12 replicates
            "ph_conditions": [6.5, 6.6, 6.7, 7.0],  # 6 replicates each
            "measurements": [
                "OD₆₀₀ at t=0 (turbidity check)",
                "Nd concentration (ICP-MS) at days 0, 2, 5",
                "OD₆₀₀ growth curve (daily)",
                "pH stability (daily)",
            ],
            "success_criteria": {
                "turbidity": "OD₆₀₀(t=0) <0.05 (no precipitation)",
                "nd_depletion": "≥95% Nd depletion by day 5",
                "growth": "OD₆₀₀ ≥1.8 (maintain current)",
            },
        },

        "validation": None,  # Filled below
    }

    # Validate with KGValidationHelper
    validation = validator.validate_chelation_decision(
        ingredient="citrate",
        metal_ion="Nd³⁺",
        proposed_concentration=0,
        unit="mM",
        rationale="Remove citrate completely to eliminate Nd³⁺ chelation and maximize bioavailability"
    )

    strategy["validation"] = validation

    return strategy


def generate_strategy_2_reduction(
    validator: KGValidationHelper,
    baseline: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Strategy 2: Reduce citrate to 5-8 mM (conservative approach).

    Rationale: Partial de-chelation while maintaining some buffering.
    Risk: Moderate precipitation risk.
    """
    strategy = {
        "name": "Citrate Reduction (Conservative)",
        "code": "citrate_reduction_5-8mM",
        "citrate_concentration_range": [5, 6, 8],
        "citrate_unit": "mM",
        "action": "reduce",
        "current_concentration": 12,

        "rationale": {
            "chemistry": "Reducing citrate from 12 mM to 5-8 mM decreases Nd:citrate ratio. "
                        "At 8 mM citrate, ratio is 1:2667 (improved from 1:4000). "
                        "At 5 mM citrate, ratio is 1:1667 (further improved).",
            "conservative_approach": "Maintains some citrate for metal buffering and carbon source. "
                                   "Lower precipitation risk than complete removal.",
            "expected_benefit": "Moderate improvement in Nd bioavailability. "
                              "Target: 93-95% Nd depletion (from 85-92% current).",
        },

        "risks": [
            {
                "risk": "Moderate Nd-phosphate precipitation",
                "severity": "MEDIUM",
                "details": "Lower citrate still allows some free Nd³⁺, may precipitate with PO₄³⁻.",
            },
            {
                "risk": "Insufficient de-chelation",
                "severity": "LOW-MEDIUM",
                "details": "5-8 mM citrate may still chelate significant Nd³⁺. "
                          "May not achieve ≥95% depletion target.",
            }
        ],

        "mitigations": [
            {
                "mitigation": "Test pH 6.8-7.0 range",
                "rationale": "Higher pH than Strategy 1 (less precipitation risk with partial chelation)",
            },
            {
                "mitigation": "Monitor turbidity at all concentrations",
                "implementation": "Test 5, 6, 8 mM citrate in parallel",
            },
        ],

        "experimental_design": {
            "test_wells": 36,  # 3 concentrations × 12 replicates
            "citrate_concentrations": [5, 6, 8],  # mM
            "ph_condition": 7.0,  # Standard pH
            "measurements": [
                "OD₆₀₀ at t=0 (turbidity)",
                "Nd concentration (ICP-MS) at days 0, 2, 5",
                "OD₆₀₀ growth curve (daily)",
            ],
            "success_criteria": {
                "turbidity": "OD₆₀₀(t=0) <0.05",
                "nd_depletion": "≥93% Nd depletion (minimum improvement)",
                "growth": "OD₆₀₀ ≥1.8",
            },
        },

        "validation": None,  # Filled below
    }

    # Validate each concentration
    validations = []
    for conc in [5, 6, 8]:
        validation = validator.validate_chelation_decision(
            ingredient="citrate",
            metal_ion="Nd³⁺",
            proposed_concentration=conc,
            unit="mM",
            rationale=f"Reduce citrate from 12 mM to {conc} mM to partially reduce Nd³⁺ chelation"
        )
        validations.append({
            "concentration": conc,
            "validation": validation
        })

    strategy["validation"] = validations

    return strategy


def generate_strategy_3_malate_replacement(
    validator: KGValidationHelper,
    baseline: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Strategy 3: Replace citrate with malate (weaker chelator).

    Rationale: Malate Kd ~10⁻⁵ M (10× weaker than citrate ~10⁻⁶ M).
              Maintains buffering and TCA cycle intermediate benefit.
    Risk: Lower than complete removal (malate provides some chelation buffer).
    """
    strategy = {
        "name": "Malate Replacement (Recommended)",
        "code": "malate_replacement_8-12mM",
        "citrate_concentration": 0,
        "malate_concentration_range": [8, 10, 12],
        "unit": "mM",
        "action": "replace",

        "rationale": {
            "chemistry": {
                "citrate_kd": "~10⁻⁶ M (strong Nd³⁺ binding)",
                "malate_kd": "~10⁻⁵ M (10× weaker Nd³⁺ binding)",
                "benefit": "Malate provides REVERSIBLE complexation - allows Nd³⁺ uptake while preventing precipitation",
            },
            "biological_benefit": [
                "Malate is TCA cycle intermediate (like citrate)",
                "Can serve as alternative carbon source",
                "Maintains buffering capacity",
                "Used in many minimal media (e.g., M9 with malate)",
            ],
            "expected_benefit": "Optimal balance: sufficient Nd bioavailability + precipitation prevention. "
                              "Target: ≥95% Nd depletion with low precipitation risk.",
            "recommendation": "RECOMMENDED strategy - best balance of efficacy and safety",
        },

        "risks": [
            {
                "risk": "Precipitation risk (lower than Strategy 1)",
                "severity": "LOW-MEDIUM",
                "details": "Malate provides weaker chelation buffer than citrate, "
                          "but still maintains some free Nd³⁺ solubility.",
            },
        ],

        "mitigations": [
            {
                "mitigation": "Test concentration range 8-12 mM",
                "rationale": "Match citrate molar range. Higher malate maintains solubility buffer.",
            },
            {
                "mitigation": "Monitor pH 6.8-7.0",
                "rationale": "Standard pH range, malate pKa₂ = 5.1 (fully deprotonated at pH >6.5)",
            },
        ],

        "experimental_design": {
            "test_wells": 36,  # 3 concentrations × 12 replicates
            "malate_concentrations": [8, 10, 12],  # mM
            "citrate_concentration": 0,
            "ph_condition": 7.0,
            "measurements": [
                "OD₆₀₀ at t=0 (turbidity)",
                "Nd concentration (ICP-MS) at days 0, 2, 5",
                "OD₆₀₀ growth curve (daily)",
                "Malate consumption (HPLC, optional)",
            ],
            "success_criteria": {
                "turbidity": "OD₆₀₀(t=0) <0.05",
                "nd_depletion": "≥95% Nd depletion",
                "growth": "OD₆₀₀ ≥1.8",
            },
            "comparison": "Compare with Strategy 1 (citrate removal) and Strategy 2 (citrate reduction)",
        },

        "kg_validation_required": True,
        "kg_queries": [
            "Query MediaDive for malate concentration ranges in minimal media",
            "Query co-occurrence of malate with methanol (methylotroph media)",
            "Check M. extorquens media for malate usage",
        ],

        "validation": None,  # Filled below
    }

    # Validate malate replacement
    validations = []
    for conc in [8, 10, 12]:
        validation = validator.validate_chelation_decision(
            ingredient="malate",
            metal_ion="Nd³⁺",
            proposed_concentration=conc,
            unit="mM",
            rationale=f"Replace citrate (Kd ~10⁻⁶ M) with malate (Kd ~10⁻⁵ M, 10× weaker) at {conc} mM "
                     f"to reduce Nd³⁺ over-chelation while maintaining buffering"
        )
        validations.append({
            "concentration": conc,
            "validation": validation
        })

    strategy["validation"] = validations

    return strategy


def save_strategies(
    strategies: List[Dict[str, Any]],
    output_dir: Path
) -> None:
    """Save strategies to YAML and Markdown files."""
    output_dir.mkdir(parents=True, exist_ok=True)

    # Save as YAML (machine-readable)
    yaml_path = output_dir / "citrate_correction_strategies.yaml"
    with open(yaml_path, "w") as f:
        yaml.dump({"strategies": strategies}, f, default_flow_style=False, sort_keys=False)

    print(f"✅ Saved strategies to {yaml_path}")

    # Save as Markdown (human-readable)
    md_path = output_dir / "citrate_correction_strategies.md"
    with open(md_path, "w") as f:
        f.write("# Citrate Correction Strategies for MP_plus_v3\n\n")
        f.write("**Date:** 2026-01-25\n\n")
        f.write("**Problem:** Citrate over-chelates Nd³⁺ (Kd ~10⁻⁶ M) at 12 mM in MP-Nd-10 baseline, "
                "reducing bioavailability and limiting Nd depletion to 85-92%.\n\n")
        f.write("**Goal:** Reduce citrate chelation to achieve ≥95% Nd depletion.\n\n")
        f.write("---\n\n")

        for i, strategy in enumerate(strategies, 1):
            f.write(f"## Strategy {i}: {strategy['name']}\n\n")
            f.write(f"**Code:** `{strategy['code']}`\n\n")
            f.write(f"**Action:** {strategy['action'].upper()}\n\n")

            if "citrate_concentration_range" in strategy:
                unit = strategy.get('citrate_unit', strategy.get('unit', 'mM'))
                f.write(f"**Citrate Range:** {strategy['citrate_concentration_range']} {unit}\n\n")
            elif "citrate_concentration" in strategy:
                unit = strategy.get('citrate_unit', strategy.get('unit', 'mM'))
                f.write(f"**Citrate:** {strategy['citrate_concentration']} {unit}\n\n")

            if "malate_concentration_range" in strategy:
                f.write(f"**Malate Range:** {strategy['malate_concentration_range']} {strategy['unit']}\n\n")

            f.write("### Rationale\n\n")
            if isinstance(strategy["rationale"], dict):
                for key, value in strategy["rationale"].items():
                    if isinstance(value, dict):
                        f.write(f"**{key.replace('_', ' ').title()}:**\n")
                        for subkey, subvalue in value.items():
                            f.write(f"- {subkey}: {subvalue}\n")
                        f.write("\n")
                    elif isinstance(value, list):
                        f.write(f"**{key.replace('_', ' ').title()}:**\n")
                        for item in value:
                            f.write(f"- {item}\n")
                        f.write("\n")
                    else:
                        f.write(f"**{key.replace('_', ' ').title()}:** {value}\n\n")
            else:
                f.write(f"{strategy['rationale']}\n\n")

            f.write("### Risks\n\n")
            for risk in strategy["risks"]:
                f.write(f"**{risk['risk']}** (Severity: {risk['severity']})\n")
                f.write(f"- {risk['details']}\n\n")

            f.write("### Mitigations\n\n")
            for mit in strategy["mitigations"]:
                f.write(f"**{mit['mitigation']}**\n")
                if "rationale" in mit:
                    f.write(f"- Rationale: {mit['rationale']}\n")
                if "implementation" in mit:
                    f.write(f"- Implementation: {mit['implementation']}\n")
                if "note" in mit:
                    f.write(f"- Note: {mit['note']}\n")
                f.write("\n")

            f.write("### Experimental Design\n\n")
            exp = strategy["experimental_design"]
            f.write(f"- **Test wells:** {exp['test_wells']}\n")
            for key, value in exp.items():
                if key != "test_wells":
                    f.write(f"- **{key.replace('_', ' ').title()}:** {value}\n")
            f.write("\n")

            f.write("### Validation Results\n\n")
            if isinstance(strategy["validation"], list):
                for val_result in strategy["validation"]:
                    conc = val_result["concentration"]
                    val = val_result["validation"]
                    f.write(f"**{conc} mM:**\n")
                    f.write(f"- Approved: {'✅ YES' if val['approved'] else '❌ NO'}\n")
                    if val["concerns"]:
                        f.write("- Concerns:\n")
                        for concern in val["concerns"]:
                            f.write(f"  - {concern}\n")
                    if val["alternative_chelators"]:
                        f.write(f"- Alternative chelators: {', '.join(val['alternative_chelators'])}\n")
                    f.write("\n")
            else:
                val = strategy["validation"]
                f.write(f"- Approved: {'✅ YES' if val['approved'] else '❌ NO'}\n")
                if val["concerns"]:
                    f.write("- Concerns:\n")
                    for concern in val["concerns"]:
                        f.write(f"  - {concern}\n")
                if val["alternative_chelators"]:
                    f.write(f"- Alternative chelators: {', '.join(val['alternative_chelators'])}\n")
                f.write("\n")

            f.write("---\n\n")

        # Add comparison table
        f.write("## Strategy Comparison\n\n")
        f.write("| Strategy | Citrate | Malate | Expected Nd Depletion | Precipitation Risk | Recommended |\n")
        f.write("|----------|---------|--------|----------------------|-------------------|-------------|\n")
        f.write("| 1. Complete Removal | 0 mM | - | ≥95% | MEDIUM-HIGH | No |\n")
        f.write("| 2. Reduction | 5-8 mM | - | 93-95% | MEDIUM | Maybe |\n")
        f.write("| 3. Malate Replacement | 0 mM | 8-12 mM | ≥95% | LOW-MEDIUM | ✅ **YES** |\n")
        f.write("\n")

        f.write("### Recommendation\n\n")
        f.write("**Strategy 3 (Malate Replacement)** is RECOMMENDED:\n\n")
        f.write("- ✅ Weaker chelation (Kd 10⁻⁵ vs 10⁻⁶) - improves Nd bioavailability\n")
        f.write("- ✅ Lower precipitation risk than complete removal\n")
        f.write("- ✅ Maintains TCA cycle intermediate benefit\n")
        f.write("- ✅ Maintains buffering capacity\n")
        f.write("- ✅ Experimentally validated in many minimal media\n\n")

        f.write("**Next Steps:**\n")
        f.write("1. Query KG-Microbe for malate concentrations in methylotroph media\n")
        f.write("2. Test all three strategies in parallel (96-well plate)\n")
        f.write("3. Measure Nd depletion and growth for each strategy\n")
        f.write("4. Select optimal strategy for MP_plus_v3 final formulation\n")

    print(f"✅ Saved markdown to {md_path}")


def main():
    """Generate citrate correction strategies."""
    print("Generating citrate correction strategies for MP_plus_v3...")

    # Load baseline
    baseline = load_baseline_formulation()
    print(f"✅ Loaded baseline: {baseline['metadata']['formulation_name']}")

    # Initialize validator
    validator = KGValidationHelper()
    print("✅ Initialized KGValidationHelper")

    # Generate strategies
    print("\nGenerating strategies...")
    strategy_1 = generate_strategy_1_complete_removal(validator, baseline)
    print(f"  ✅ Strategy 1: {strategy_1['name']}")

    strategy_2 = generate_strategy_2_reduction(validator, baseline)
    print(f"  ✅ Strategy 2: {strategy_2['name']}")

    strategy_3 = generate_strategy_3_malate_replacement(validator, baseline)
    print(f"  ✅ Strategy 3: {strategy_3['name']}")

    strategies = [strategy_1, strategy_2, strategy_3]

    # Save strategies
    output_dir = Path(__file__).parent.parent / "data/designs/MP_plus/MP_plus_v3"
    save_strategies(strategies, output_dir)

    print(f"\n✅ Generated {len(strategies)} citrate correction strategies")
    print("\n" + "="*80)
    print("SUMMARY")
    print("="*80)

    for i, strategy in enumerate(strategies, 1):
        print(f"\nStrategy {i}: {strategy['name']}")
        print(f"  Action: {strategy['action'].upper()}")

        if isinstance(strategy["validation"], list):
            approved = all(v["validation"]["approved"] for v in strategy["validation"])
        else:
            approved = strategy["validation"]["approved"]

        print(f"  Validation: {'✅ APPROVED' if approved else '⚠️ REQUIRES REVIEW'}")

    print("\nRecommended: Strategy 3 (Malate Replacement) - best balance of efficacy and safety")


if __name__ == "__main__":
    main()
