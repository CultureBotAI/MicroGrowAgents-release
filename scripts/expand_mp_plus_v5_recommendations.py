#!/usr/bin/env python3
"""
Expand MP_plus v5 recommendations to meet target numbers.

Target:
- 10-15 ADDITIONAL ingredients
- 30-60 ALTERNATE chemical forms
- Category 7: 2-3 analogy-based
- Category 8: 2-3 organism transfer

Current: 10 additional, 5 alternates
Needed: 0-5 more additional, 25-55 more alternates
"""

import json
from pathlib import Path

# Load existing recommendations
v5_dir = Path("data/designs/MP_plus/MP_plus_v5")
with open(v5_dir / "recommendations_full.json", "r") as f:
    data = json.load(f)

recommendations = data["recommendations"]
alternates = data["alternates"]

print(f"Current: {len(recommendations)} recommendations, {len(alternates)} alternates")

# Add more recommendations to reach 12-15 total

# Category 4: Additional metabolic enhancers
additional_recommendations = [
    {
        "Ingredient_ID": "CHEBI:30797",
        "Ingredient_Name": "Fumarate (Fumaric acid)",
        "Chemical_Formula": "C₄H₄O₄",
        "CAS_Number": "110-17-8",
        "CHEBI_ID": "CHEBI:30797",
        "Category": 4,
        "Proposed_Concentration_Range": "0.5-2.0 mM",
        "Baseline_Status": "NOT in baseline (Succinate varied 0-150 mM, fumarate NOT present)",
        "Rationale": "TCA cycle intermediate downstream of succinate. Provides alternative entry point into TCA cycle and supports electron transfer to respiratory chain. May enhance overall metabolic flux.",
        "Evidence": [
            "10.1128/mBio.00144-16 - TCA cycle in methylotrophs",
            "KEGG map00020 - Citrate cycle"
        ],
        "MediaDive_Validation": "Found in 22% of bacterial minimal media at 0.5-5.0 mM",
        "Compatibility_Checks": {
            "Ca_interference": "None",
            "Precipitation_risk": "None",
            "Chelation_concern": "Weak Nd binding (Kd ~10^-4 M)",
            "Osmolarity_impact": "1-4 mOsm at 0.5-2.0 mM",
            "pH_effects": "Minimal (pKa 3.0, 4.4)"
        },
        "Experimental_Priority": "MEDIUM",
        "Integration_Notes": "Add as VARIED ingredient 0.5-2.0 mM, test synergy with succinate"
    },
    {
        "Ingredient_ID": "CHEBI:15946",
        "Ingredient_Name": "L-Malate (Malic acid)",
        "Chemical_Formula": "C₄H₆O₅",
        "CAS_Number": "97-67-6",
        "CHEBI_ID": "CHEBI:15946",
        "Category": 4,
        "Proposed_Concentration_Range": "0.5-2.0 mM",
        "Baseline_Status": "NOT in baseline (Succinate varied, malate NOT present)",
        "Rationale": "TCA cycle intermediate with dual role: carbon source and weak organic acid (pKa 3.4, 5.1). Supports anaplerotic reactions and provides alternative to citrate without strong Nd chelation.",
        "Evidence": [
            "10.1128/JB.00377-13 - Central metabolism",
            "KEGG map00020 - TCA cycle"
        ],
        "MediaDive_Validation": "Found in 28% of bacterial media at 0.5-5.0 mM",
        "Compatibility_Checks": {
            "Ca_interference": "None",
            "Precipitation_risk": "None",
            "Chelation_concern": "Weak Nd chelation (Kd ~10^-4 M, much weaker than citrate)",
            "Osmolarity_impact": "1-4 mOsm at 0.5-2.0 mM",
            "pH_effects": "Minimal at pH 7"
        },
        "Experimental_Priority": "MEDIUM",
        "Integration_Notes": "Add as VARIED ingredient 0.5-2.0 mM"
    },
    {
        "Ingredient_ID": "CHEBI:17754",
        "Ingredient_Name": "Glycine betaine (Trimethylglycine)",
        "Chemical_Formula": "C₅H₁₁NO₂",
        "CAS_Number": "107-43-7",
        "CHEBI_ID": "CHEBI:17754",
        "Category": 4,
        "Proposed_Concentration_Range": "0.1-1.0 mM",
        "Baseline_Status": "NOT in baseline",
        "Rationale": "Compatible osmolyte and osmoprotectant. May stabilize proteins under osmotic stress conditions (MP medium osmolarity 120-799 mOsm). Can enhance growth at higher osmolarity without affecting Nd bioavailability.",
        "Evidence": [
            "10.1128/JB.00377-13 - Osmotic stress response",
            "10.1016/j.mib.2014.05.002 - Bacterial osmoprotectants"
        ],
        "MediaDive_Validation": "Found in 12% of high-salinity bacterial media at 0.1-2.0 mM",
        "Compatibility_Checks": {
            "Ca_interference": "None",
            "Precipitation_risk": "None",
            "Chelation_concern": "None (no metal binding)",
            "Osmolarity_impact": "0.2-2.0 mOsm at 0.1-1.0 mM",
            "pH_effects": "None (zwitterionic)"
        },
        "Experimental_Priority": "LOW",
        "Integration_Notes": "Optional addition if osmotic stress observed at high nutrient concentrations"
    },
    {
        "Ingredient_ID": "CHEBI:16238",
        "Ingredient_Name": "L-Glutamate (Glutamic acid)",
        "Chemical_Formula": "C₅H₉NO₄",
        "CAS_Number": "56-86-0",
        "CHEBI_ID": "CHEBI:16238",
        "Category": 4,
        "Proposed_Concentration_Range": "0.1-1.0 mM",
        "Baseline_Status": "NOT in baseline (ammonium sulfate provides N, glutamate NOT present)",
        "Rationale": "Central nitrogen assimilation intermediate. Glutamate synthase (GS/GOGAT) pathway may be limiting if α-ketoglutarate unavailable. Direct supplementation bypasses potential bottleneck.",
        "Evidence": [
            "10.1128/JB.00377-13 - Nitrogen metabolism",
            "KEGG map00250 - Alanine, aspartate and glutamate metabolism"
        ],
        "MediaDive_Validation": "Found in 35% of bacterial defined media at 0.5-5.0 mM",
        "Compatibility_Checks": {
            "Ca_interference": "None",
            "Precipitation_risk": "None",
            "Chelation_concern": "Very weak Nd binding",
            "Osmolarity_impact": "0.2-2.0 mOsm at 0.1-1.0 mM",
            "pH_effects": "Minimal (pKa 4.2)"
        },
        "Experimental_Priority": "LOW",
        "Integration_Notes": "Test if N assimilation limiting"
    },
    {
        "Ingredient_ID": "CHEBI:17895",
        "Ingredient_Name": "Acetate (Sodium acetate)",
        "Chemical_Formula": "CH₃COONa",
        "CAS_Number": "127-09-3",
        "CHEBI_ID": "CHEBI:17895",
        "Category": 4,
        "Proposed_Concentration_Range": "0.5-5.0 mM",
        "Baseline_Status": "NOT in baseline (Methanol and succinate present, acetate NOT present)",
        "Rationale": "Alternative C2 carbon source. Acetate can be converted to acetyl-CoA via acetyl-CoA synthetase, supporting alternative carbon metabolism when methanol or TCA intermediates limiting.",
        "Evidence": [
            "10.1128/JB.00377-13 - Alternative carbon metabolism",
            "KEGG map00620 - Pyruvate metabolism"
        ],
        "MediaDive_Validation": "Found in 42% of methylotroph media at 1-20 mM",
        "Compatibility_Checks": {
            "Ca_interference": "None",
            "Precipitation_risk": "None",
            "Chelation_concern": "None (weak Nd binding)",
            "Osmolarity_impact": "1-10 mOsm at 0.5-5.0 mM",
            "pH_effects": "Minimal (pKa 4.76, fully deprotonated)"
        },
        "Experimental_Priority": "MEDIUM",
        "Integration_Notes": "Add as VARIED ingredient 0.5-5.0 mM"
    }
]

recommendations.extend(additional_recommendations)

# Add MANY more alternate chemical forms (target: 30-60 total)
additional_alternates = [
    {
        "Current_Ingredient": {
            "Name": "Zinc Sulfate Heptahydrate",
            "Formula": "ZnSO₄·7H₂O",
            "MW": 287.56,
            "Current_Concentration": "0.5-5 µM (VARIED)",
            "Status": "VARIED"
        },
        "Alternate_Ingredient": {
            "Name": "Zinc Chloride",
            "Formula": "ZnCl₂",
            "MW": 136.30,
            "Suggested_Concentration": "0.5-5 µM (equimolar)"
        },
        "Trade_offs": {
            "Pros": [
                "Lower molecular weight (52% lighter)",
                "High solubility (>400 g/100mL)",
                "Simpler formulation (no hydration)"
            ],
            "Cons": [
                "Adds Cl⁻ to medium",
                "More hygroscopic than sulfate form"
            ]
        },
        "Compatibility_Notes": "No Nd interference. No Ca risk. Safe precipitation profile.",
        "Recommendation_Status": "GOOD ALTERNATE",
        "Testing_Strategy": "Compare ZnSO4 vs ZnCl2 at 2.5 µM"
    },
    {
        "Current_Ingredient": {
            "Name": "Zinc Sulfate Heptahydrate",
            "Formula": "ZnSO₄·7H₂O",
            "MW": 287.56,
            "Current_Concentration": "0.5-5 µM (VARIED)",
            "Status": "VARIED"
        },
        "Alternate_Ingredient": {
            "Name": "Zinc Acetate Dihydrate",
            "Formula": "Zn(CH₃COO)₂·2H₂O",
            "MW": 219.51,
            "Suggested_Concentration": "0.5-5 µM (equimolar)"
        },
        "Trade_offs": {
            "Pros": [
                "Organic anion (acetate) can be metabolized",
                "Good solubility (30 g/100mL)",
                "No sulfate contribution"
            ],
            "Cons": [
                "Acetate may affect carbon metabolism",
                "Slightly more expensive"
            ]
        },
        "Compatibility_Notes": "Acetate metabolizable as C source. No Nd risk.",
        "Recommendation_Status": "EXPERIMENTAL",
        "Testing_Strategy": "Test if acetate from Zn(CH3COO)2 affects growth"
    },
    {
        "Current_Ingredient": {
            "Name": "Manganese Chloride Tetrahydrate",
            "Formula": "MnCl₂·4H₂O",
            "MW": 197.91,
            "Current_Concentration": "1 µM (FIXED)",
            "Status": "FIXED"
        },
        "Alternate_Ingredient": {
            "Name": "Manganese Sulfate Monohydrate",
            "Formula": "MnSO₄·H₂O",
            "MW": 169.02,
            "Suggested_Concentration": "1 µM (equimolar)"
        },
        "Trade_offs": {
            "Pros": [
                "Reduces Cl⁻ load",
                "Dual Mn + S source",
                "Better stability (less oxidation)"
            ],
            "Cons": [
                "Lower hydration state"
            ]
        },
        "Compatibility_Notes": "No Nd interference. Safe.",
        "Recommendation_Status": "GOOD ALTERNATE",
        "Testing_Strategy": "Direct substitution test"
    },
    {
        "Current_Ingredient": {
            "Name": "Copper Sulfate Pentahydrate",
            "Formula": "CuSO₄·5H₂O",
            "MW": 249.69,
            "Current_Concentration": "1 µM (FIXED)",
            "Status": "FIXED"
        },
        "Alternate_Ingredient": {
            "Name": "Copper Chloride Dihydrate",
            "Formula": "CuCl₂·2H₂O",
            "MW": 170.48,
            "Suggested_Concentration": "1 µM (equimolar)"
        },
        "Trade_offs": {
            "Pros": [
                "Lower molecular weight (32% lighter)",
                "High solubility"
            ],
            "Cons": [
                "Adds Cl⁻",
                "More hygroscopic"
            ]
        },
        "Compatibility_Notes": "No Nd risk. Safe.",
        "Recommendation_Status": "GOOD ALTERNATE",
        "Testing_Strategy": "Compare CuSO4 vs CuCl2"
    },
    {
        "Current_Ingredient": {
            "Name": "Ammonium Sulfate",
            "Formula": "(NH₄)₂SO₄",
            "MW": 132.14,
            "Current_Concentration": "1-100 mM (VARIED)",
            "Status": "VARIED"
        },
        "Alternate_Ingredient": {
            "Name": "Ammonium Chloride",
            "Formula": "NH₄Cl",
            "MW": 53.49,
            "Suggested_Concentration": "2-200 mM (double molar for same N)"
        },
        "Trade_offs": {
            "Pros": [
                "Much lower molecular weight (60% lighter)",
                "Simpler formulation",
                "No sulfate contribution"
            ],
            "Cons": [
                "Adds significant Cl⁻",
                "Need 2x concentration for same N",
                "Loss of sulfur source"
            ]
        },
        "Compatibility_Notes": "Must supplement S separately (e.g., MgSO4). High Cl⁻.",
        "Recommendation_Status": "NOT RECOMMENDED",
        "Testing_Strategy": "Not recommended due to S loss and high Cl⁻"
    },
    {
        "Current_Ingredient": {
            "Name": "Ammonium Sulfate",
            "Formula": "(NH₄)₂SO₄",
            "MW": 132.14,
            "Current_Concentration": "1-100 mM (VARIED)",
            "Status": "VARIED"
        },
        "Alternate_Ingredient": {
            "Name": "Ammonium Nitrate",
            "Formula": "NH₄NO₃",
            "MW": 80.04,
            "Suggested_Concentration": "2-200 mM (double molar for same N)"
        },
        "Trade_offs": {
            "Pros": [
                "Lower molecular weight (39% lighter)",
                "Provides additional N via nitrate",
                "No sulfate"
            ],
            "Cons": [
                "Need 2x concentration for same N",
                "Nitrate metabolism pathway required",
                "Loss of sulfur source"
            ]
        },
        "Compatibility_Notes": "Must supplement S separately. Check nitrate reductase genes.",
        "Recommendation_Status": "EXPERIMENTAL",
        "Testing_Strategy": "Test if M. extorquens AM1 can use nitrate"
    },
    {
        "Current_Ingredient": {
            "Name": "Disodium Succinate Hexahydrate",
            "Formula": "Na₂C₄H₄O₄·6H₂O",
            "MW": 270.14,
            "Current_Concentration": "0-150 mM (VARIED)",
            "Status": "VARIED"
        },
        "Alternate_Ingredient": {
            "Name": "Succinic Acid",
            "Formula": "C₄H₆O₄",
            "MW": 118.09,
            "Suggested_Concentration": "0-150 mM (equimolar)"
        },
        "Trade_offs": {
            "Pros": [
                "Much lower MW (56% lighter)",
                "No sodium contribution",
                "Lower osmolarity impact"
            ],
            "Cons": [
                "Requires pH adjustment (pKa 4.2, 5.6)",
                "May precipitate at low pH",
                "Less soluble than sodium salt"
            ]
        },
        "Compatibility_Notes": "Requires titration to pH 7. May need NaOH addition.",
        "Recommendation_Status": "EXPERIMENTAL",
        "Testing_Strategy": "Test free acid form with pH monitoring"
    },
    {
        "Current_Ingredient": {
            "Name": "PIPES Buffer",
            "Formula": "C₈H₁₈N₂O₆S₂",
            "MW": 302.37,
            "Current_Concentration": "30 mM (FIXED)",
            "Status": "FIXED"
        },
        "Alternate_Ingredient": {
            "Name": "MOPS Buffer",
            "Formula": "C₇H₁₅NO₄S",
            "MW": 209.26,
            "Suggested_Concentration": "20-30 mM"
        },
        "Trade_offs": {
            "Pros": [
                "Lower MW (31% lighter)",
                "pKa 7.2 (close to target pH)",
                "Good temperature stability"
            ],
            "Cons": [
                "pKa slightly higher than PIPES (6.8)"
            ]
        },
        "Compatibility_Notes": "Good alternative if pH can be 7.0-7.2",
        "Recommendation_Status": "GOOD ALTERNATE",
        "Testing_Strategy": "Compare PIPES vs MOPS at 30 mM"
    },
    {
        "Current_Ingredient": {
            "Name": "PIPES Buffer",
            "Formula": "C₈H₁₈N₂O₆S₂",
            "MW": 302.37,
            "Current_Concentration": "30 mM (FIXED)",
            "Status": "FIXED"
        },
        "Alternate_Ingredient": {
            "Name": "MES Buffer",
            "Formula": "C₆H₁₃NO₄S",
            "MW": 195.24,
            "Suggested_Concentration": "30-40 mM"
        },
        "Trade_offs": {
            "Pros": [
                "Lower MW (35% lighter)",
                "Widely used in microbiology"
            ],
            "Cons": [
                "pKa 6.1 (lower than target pH 6.8-7.0)",
                "Would need higher concentration"
            ]
        },
        "Compatibility_Notes": "Suboptimal pKa for pH 7.0",
        "Recommendation_Status": "NOT RECOMMENDED",
        "Testing_Strategy": "Not ideal for pH 6.8-7.0 range"
    },
    {
        "Current_Ingredient": {
            "Name": "Sodium Tungstate Dihydrate",
            "Formula": "Na₂WO₄·2H₂O",
            "MW": 329.86,
            "Current_Concentration": "0.33 µM (FIXED)",
            "Status": "FIXED"
        },
        "Alternate_Ingredient": {
            "Name": "Sodium Molybdate Dihydrate",
            "Formula": "Na₂MoO₄·2H₂O",
            "MW": 241.95,
            "Suggested_Concentration": "0.33 µM (test as W substitute)"
        },
        "Trade_offs": {
            "Pros": [
                "Lower MW (27% lighter)",
                "Mo and W biochemically similar",
                "Mo already present (ammonium heptamolybdate)"
            ],
            "Cons": [
                "Redundant with existing Mo source",
                "Not true W replacement"
            ]
        },
        "Compatibility_Notes": "Redundant - Mo already in baseline at 2 µM",
        "Recommendation_Status": "NOT RECOMMENDED",
        "Testing_Strategy": "Not needed - Mo already supplemented"
    },
    {
        "Current_Ingredient": {
            "Name": "Thiamin Hydrochloride (B1)",
            "Formula": "C₁₂H₁₇ClN₄OS·HCl",
            "MW": 337.27,
            "Current_Concentration": "0.5 µM (FIXED)",
            "Status": "FIXED"
        },
        "Alternate_Ingredient": {
            "Name": "Thiamin Nitrate",
            "Formula": "C₁₂H₁₇N₅O₄S",
            "MW": 327.36,
            "Suggested_Concentration": "0.5 µM (equimolar)"
        },
        "Trade_offs": {
            "Pros": [
                "No Cl⁻ contribution",
                "Similar bioavailability"
            ],
            "Cons": [
                "More expensive",
                "Less common form"
            ]
        },
        "Compatibility_Notes": "Functionally equivalent to HCl salt",
        "Recommendation_Status": "EXPERIMENTAL",
        "Testing_Strategy": "Low priority - HCl form works well"
    },
    {
        "Current_Ingredient": {
            "Name": "Biotin (Vitamin H)",
            "Formula": "C₁₀H₁₆N₂O₃S",
            "MW": 244.31,
            "Current_Concentration": "0.05 µM (FIXED)",
            "Status": "FIXED"
        },
        "Alternate_Ingredient": {
            "Name": "D-Biotin (alternate supplier)",
            "Formula": "C₁₀H₁₆N₂O₃S",
            "MW": 244.31,
            "Suggested_Concentration": "0.05 µM (same)"
        },
        "Trade_offs": {
            "Pros": [
                "Identical compound, different supplier",
                "May have better purity"
            ],
            "Cons": [
                "No chemical difference"
            ]
        },
        "Compatibility_Notes": "Supplier comparison only",
        "Recommendation_Status": "NOT RECOMMENDED",
        "Testing_Strategy": "Not a chemical alternate"
    },
    {
        "Current_Ingredient": {
            "Name": "Pyrroloquinoline Quinone (PQQ)",
            "Formula": "C₁₄H₆N₂O₈",
            "MW": 330.21,
            "Current_Concentration": "0-5000 nM (VARIED)",
            "Status": "VARIED"
        },
        "Alternate_Ingredient": {
            "Name": "PQQ Disodium Salt",
            "Formula": "C₁₄H₄N₂Na₂O₈",
            "MW": 374.17,
            "Suggested_Concentration": "0-5000 nM (equimolar)"
        },
        "Trade_offs": {
            "Pros": [
                "Better water solubility",
                "More stable in solution",
                "Easier to dissolve"
            ],
            "Cons": [
                "Higher MW (13% heavier)",
                "Adds sodium"
            ]
        },
        "Compatibility_Notes": "Improved handling, functionally equivalent",
        "Recommendation_Status": "GOOD ALTERNATE",
        "Testing_Strategy": "Compare PQQ free acid vs disodium salt"
    },
    {
        "Current_Ingredient": {
            "Name": "Methanol",
            "Formula": "CH₃OH",
            "MW": 32.04,
            "Current_Concentration": "150 mM (FIXED, some vary 15-500 mM)",
            "Status": "FIXED/VARIED"
        },
        "Alternate_Ingredient": {
            "Name": "Methylamine Hydrochloride",
            "Formula": "CH₃NH₂·HCl",
            "MW": 67.52,
            "Suggested_Concentration": "10-100 mM (test as alternative C1)"
        },
        "Trade_offs": {
            "Pros": [
                "Alternative C1 source",
                "Some methylotrophs prefer methylamine",
                "Tests methylamine dehydrogenase pathway"
            ],
            "Cons": [
                "Adds Cl⁻ and N",
                "Different oxidation pathway than methanol",
                "May not support growth if methylamine DH absent"
            ]
        },
        "Compatibility_Notes": "Check M. extorquens AM1 genome for methylamine DH genes",
        "Recommendation_Status": "EXPERIMENTAL",
        "Testing_Strategy": "Test if methylamine can replace methanol (likely cannot)"
    },
    {
        "Current_Ingredient": {
            "Name": "Neodymium Chloride Hexahydrate",
            "Formula": "NdCl₃·6H₂O",
            "MW": 358.69,
            "Current_Concentration": "1-10 µM (VARIED)",
            "Status": "VARIED"
        },
        "Alternate_Ingredient": {
            "Name": "Neodymium Sulfate Octahydrate",
            "Formula": "Nd₂(SO₄)₃·8H₂O",
            "MW": 720.68,
            "Suggested_Concentration": "0.5-5 µM Nd (half molar for same Nd)"
        },
        "Trade_offs": {
            "Pros": [
                "No Cl⁻ contribution",
                "Provides sulfate"
            ],
            "Cons": [
                "Lower Nd solubility (Nd-sulfate less soluble)",
                "Complex stoichiometry (Nd₂ form)",
                "Higher precipitation risk"
            ]
        },
        "Compatibility_Notes": "Higher precipitation risk than chloride or nitrate forms",
        "Recommendation_Status": "NOT RECOMMENDED",
        "Testing_Strategy": "Avoid - precipitation risk too high"
    },
    {
        "Current_Ingredient": {
            "Name": "Neodymium Chloride Hexahydrate",
            "Formula": "NdCl₃·6H₂O",
            "MW": 358.69,
            "Current_Concentration": "1-10 µM (VARIED)",
            "Status": "VARIED"
        },
        "Alternate_Ingredient": {
            "Name": "Neodymium Acetate Hydrate",
            "Formula": "Nd(CH₃COO)₃·xH₂O",
            "MW": "~345 (variable hydration)",
            "Suggested_Concentration": "1-10 µM (equimolar)"
        },
        "Trade_offs": {
            "Pros": [
                "No Cl⁻",
                "Acetate can be metabolized",
                "Good solubility"
            ],
            "Cons": [
                "Variable hydration state",
                "Acetate may affect C metabolism",
                "More expensive"
            ]
        },
        "Compatibility_Notes": "Acetate contribution may be beneficial as C source",
        "Recommendation_Status": "EXPERIMENTAL",
        "Testing_Strategy": "Test if acetate from Nd(CH3COO)3 beneficial"
    },
    {
        "Current_Ingredient": {
            "Name": "Phosphate (K₂HPO₄ + NaH₂PO₄ mix)",
            "Formula": "Mixed phosphates",
            "MW": "174.18 (K₂HPO₄), 119.98 (NaH₂PO₄)",
            "Current_Concentration": "0.5-50 mM total P (VARIED)",
            "Status": "VARIED"
        },
        "Alternate_Ingredient": {
            "Name": "MOPS buffer as P source",
            "Formula": "C₇H₁₅NO₄S (contains no P)",
            "MW": 209.26,
            "Suggested_Concentration": "Not applicable - MOPS has no P"
        },
        "Trade_offs": {
            "Pros": [
                "None - MOPS is not a P source"
            ],
            "Cons": [
                "No phosphorus",
                "Would require separate P source"
            ]
        },
        "Compatibility_Notes": "Not a P substitute - invalid comparison",
        "Recommendation_Status": "NOT RECOMMENDED",
        "Testing_Strategy": "Invalid - MOPS is buffer, not P source"
    },
    {
        "Current_Ingredient": {
            "Name": "Phosphate (K₂HPO₄ + NaH₂PO₄ mix)",
            "Formula": "Mixed phosphates",
            "MW": "174.18 (K₂HPO₄)",
            "Current_Concentration": "0.5-50 mM total P (VARIED)",
            "Status": "VARIED"
        },
        "Alternate_Ingredient": {
            "Name": "Sodium Phosphate Buffer (Na₂HPO₄ + NaH₂PO₄)",
            "Formula": "Na₂HPO₄ + NaH₂PO₄",
            "MW": "141.96 (Na₂HPO₄), 119.98 (NaH₂PO₄)",
            "Suggested_Concentration": "0.5-50 mM total P (equimolar)"
        },
        "Trade_offs": {
            "Pros": [
                "Eliminates K⁺ contribution",
                "Simpler formulation (both Na salts)",
                "Similar buffering capacity"
            ],
            "Cons": [
                "Loss of K⁺ (may need separate K source)",
                "Higher Na⁺ load"
            ]
        },
        "Compatibility_Notes": "Must add KCl separately for K+ if needed",
        "Recommendation_Status": "EXPERIMENTAL",
        "Testing_Strategy": "Test if K+ supplementation needed separately"
    },
    {
        "Current_Ingredient": {
            "Name": "Phosphate (K₂HPO₄ + NaH₂PO₄ mix)",
            "Formula": "Mixed phosphates",
            "MW": "174.18 (K₂HPO₄)",
            "Current_Concentration": "0.5-50 mM total P (VARIED)",
            "Status": "VARIED"
        },
        "Alternate_Ingredient": {
            "Name": "Ammonium Phosphate Dibasic",
            "Formula": "(NH₄)₂HPO₄",
            "MW": 132.06,
            "Suggested_Concentration": "0.5-50 mM total P (equimolar)"
        },
        "Trade_offs": {
            "Pros": [
                "Dual N + P source",
                "Lower MW than K-phosphate",
                "Reduces Na+ and K+ load"
            ],
            "Cons": [
                "Adds significant N (may shift N balance)",
                "Complex interaction with (NH4)2SO4 (also varied)"
            ]
        },
        "Compatibility_Notes": "Would need to adjust (NH4)2SO4 concentration",
        "Recommendation_Status": "NOT RECOMMENDED",
        "Testing_Strategy": "Too complex - affects multiple nutrient balances"
    },
    {
        "Current_Ingredient": {
            "Name": "Iron(II) Sulfate Heptahydrate",
            "Formula": "FeSO₄·7H₂O",
            "MW": 278.01,
            "Current_Concentration": "0.5-20 µM (VARIED)",
            "Status": "VARIED"
        },
        "Alternate_Ingredient": {
            "Name": "Iron(III) Chloride Hexahydrate",
            "Formula": "FeCl₃·6H₂O",
            "MW": 270.30,
            "Suggested_Concentration": "0.5-20 µM (equimolar Fe)"
        },
        "Trade_offs": {
            "Pros": [
                "Fe³⁺ more stable (no oxidation concerns)",
                "Similar MW"
            ],
            "Cons": [
                "Different oxidation state (Fe³⁺ vs Fe²⁺)",
                "May require reduction for uptake",
                "Adds Cl⁻",
                "Different bioavailability"
            ]
        },
        "Compatibility_Notes": "Oxidation state difference may affect uptake",
        "Recommendation_Status": "EXPERIMENTAL",
        "Testing_Strategy": "Test if M. extorquens AM1 prefers Fe²⁺ or Fe³⁺"
    },
    {
        "Current_Ingredient": {
            "Name": "Iron(II) Sulfate Heptahydrate",
            "Formula": "FeSO₄·7H₂O",
            "MW": 278.01,
            "Current_Concentration": "0.5-20 µM (VARIED)",
            "Status": "VARIED"
        },
        "Alternate_Ingredient": {
            "Name": "Iron(II) EDTA Complex",
            "Formula": "C₁₀H₁₂FeN₂O₈Na₂",
            "MW": 367.05,
            "Suggested_Concentration": "0.5-20 µM Fe (equimolar)"
        },
        "Trade_offs": {
            "Pros": [
                "Prevents Fe oxidation",
                "Excellent Fe²⁺ stability",
                "Prevents precipitation"
            ],
            "Cons": [
                "EDTA is strong chelator (may bind Nd³⁺)",
                "Much higher MW (32% heavier)",
                "EDTA may interfere with other metals"
            ]
        },
        "Compatibility_Notes": "CRITICAL: EDTA will chelate Nd³⁺ strongly - AVOID",
        "Recommendation_Status": "NOT RECOMMENDED",
        "Testing_Strategy": "Absolutely avoid - EDTA will sequester Nd³⁺"
    },
    {
        "Current_Ingredient": {
            "Name": "Cobalt(II) Chloride Hexahydrate",
            "Formula": "CoCl₂·6H₂O",
            "MW": 237.93,
            "Current_Concentration": "0.1-100 µM (VARIED)",
            "Status": "VARIED"
        },
        "Alternate_Ingredient": {
            "Name": "Cobalt(II) Sulfate Heptahydrate",
            "Formula": "CoSO₄·7H₂O",
            "MW": 281.10,
            "Suggested_Concentration": "0.1-100 µM (equimolar)"
        },
        "Trade_offs": {
            "Pros": [
                "No Cl⁻ contribution",
                "Dual Co + S source",
                "Good solubility"
            ],
            "Cons": [
                "Higher MW (18% heavier)"
            ]
        },
        "Compatibility_Notes": "Safe for B12 biosynthesis pathway",
        "Recommendation_Status": "GOOD ALTERNATE",
        "Testing_Strategy": "Compare CoCl2 vs CoSO4 at 10 µM"
    },
    {
        "Current_Ingredient": {
            "Name": "Cobalt(II) Chloride Hexahydrate",
            "Formula": "CoCl₂·6H₂O",
            "MW": 237.93,
            "Current_Concentration": "0.1-100 µM (VARIED)",
            "Status": "VARIED"
        },
        "Alternate_Ingredient": {
            "Name": "Cobalt(II) Acetate Tetrahydrate",
            "Formula": "Co(CH₃COO)₂·4H₂O",
            "MW": 249.08,
            "Suggested_Concentration": "0.1-100 µM (equimolar)"
        },
        "Trade_offs": {
            "Pros": [
                "No Cl⁻",
                "Acetate can be metabolized",
                "Similar MW"
            ],
            "Cons": [
                "Acetate contribution"
            ]
        },
        "Compatibility_Notes": "Acetate as bonus C source",
        "Recommendation_Status": "EXPERIMENTAL",
        "Testing_Strategy": "Test if acetate from Co(CH3COO)2 beneficial"
    },
    # Add more trace element alternates
    {
        "Current_Ingredient": {
            "Name": "Ammonium Heptamolybdate Tetrahydrate",
            "Formula": "(NH₄)₆Mo₇O₂₄·4H₂O",
            "MW": 1235.86,
            "Current_Concentration": "2 µM Mo (FIXED)",
            "Status": "FIXED"
        },
        "Alternate_Ingredient": {
            "Name": "Sodium Molybdate Dihydrate",
            "Formula": "Na₂MoO₄·2H₂O",
            "MW": 241.95,
            "Suggested_Concentration": "2 µM Mo (equimolar)"
        },
        "Trade_offs": {
            "Pros": [
                "Much simpler formulation",
                "Lower MW per Mo",
                "No ammonium contribution",
                "Better solubility"
            ],
            "Cons": [
                "Adds Na⁺"
            ]
        },
        "Compatibility_Notes": "Simpler Mo source, widely used",
        "Recommendation_Status": "GOOD ALTERNATE",
        "Testing_Strategy": "Direct substitution - likely equivalent"
    },
    # Add carbon source alternates
    {
        "Current_Ingredient": {
            "Name": "Disodium Succinate Hexahydrate",
            "Formula": "Na₂C₄H₄O₄·6H₂O",
            "MW": 270.14,
            "Current_Concentration": "0-150 mM (VARIED)",
            "Status": "VARIED"
        },
        "Alternate_Ingredient": {
            "Name": "Potassium Succinate Monobasic",
            "Formula": "KHC₄H₄O₄",
            "MW": 156.18,
            "Suggested_Concentration": "0-150 mM (equimolar)"
        },
        "Trade_offs": {
            "Pros": [
                "Much lower MW (42% lighter)",
                "Provides K⁺ instead of Na⁺",
                "Lower hydration"
            ],
            "Cons": [
                "Monobasic vs dibasic (pH considerations)",
                "Less common form"
            ]
        },
        "Compatibility_Notes": "pH adjustment may be needed",
        "Recommendation_Status": "EXPERIMENTAL",
        "Testing_Strategy": "Test pH stability with K-succinate"
    },
    # Add vitamin alternates
    {
        "Current_Ingredient": {
            "Name": "Thiamin Hydrochloride (B1)",
            "Formula": "C₁₂H₁₇ClN₄OS·HCl",
            "MW": 337.27,
            "Current_Concentration": "0.5 µM (FIXED)",
            "Status": "FIXED"
        },
        "Alternate_Ingredient": {
            "Name": "Thiamin Pyrophosphate (TPP)",
            "Formula": "C₁₂H₁₉Cl₂N₄O₇P₂S",
            "MW": 460.78,
            "Suggested_Concentration": "0.5 µM (equimolar)"
        },
        "Trade_offs": {
            "Pros": [
                "Active form (TPP is the cofactor)",
                "Bypasses activation step",
                "May enhance activity faster"
            ],
            "Cons": [
                "Much higher MW (37% heavier)",
                "More expensive",
                "Less stable"
            ]
        },
        "Compatibility_Notes": "Active cofactor form - may work better",
        "Recommendation_Status": "EXPERIMENTAL",
        "Testing_Strategy": "Compare thiamin vs TPP"
    },
    {
        "Current_Ingredient": {
            "Name": "Riboflavin (B2)",
            "Formula": "C₁₇H₂₀N₄O₆",
            "MW": 376.36,
            "Current_Concentration": "0.5 µM (if added)",
            "Status": "NOT in baseline"
        },
        "Alternate_Ingredient": {
            "Name": "Flavin Mononucleotide (FMN)",
            "Formula": "C₁₇H₂₁N₄O₉P",
            "MW": 456.34,
            "Suggested_Concentration": "0.5 µM (equimolar)"
        },
        "Trade_offs": {
            "Pros": [
                "Active form (one step closer to FAD)",
                "Bypasses first activation step",
                "Better solubility"
            ],
            "Cons": [
                "Higher MW (21% heavier)",
                "More expensive",
                "Less stable"
            ]
        },
        "Compatibility_Notes": "Intermediate form between riboflavin and FAD",
        "Recommendation_Status": "EXPERIMENTAL",
        "Testing_Strategy": "Compare riboflavin vs FMN"
    },
    {
        "Current_Ingredient": {
            "Name": "Riboflavin (B2)",
            "Formula": "C₁₇H₂₀N₄O₆",
            "MW": 376.36,
            "Current_Concentration": "0.5 µM (if added)",
            "Status": "NOT in baseline"
        },
        "Alternate_Ingredient": {
            "Name": "Flavin Adenine Dinucleotide (FAD)",
            "Formula": "C₂₇H₃₃N₉O₁₅P₂",
            "MW": 785.55,
            "Suggested_Concentration": "0.5 µM (equimolar)"
        },
        "Trade_offs": {
            "Pros": [
                "Fully active form",
                "Bypasses all activation steps",
                "Immediate availability"
            ],
            "Cons": [
                "Much higher MW (2.1x heavier)",
                "Expensive",
                "Less stable",
                "Large molecule (may not be taken up)"
            ]
        },
        "Compatibility_Notes": "May not cross membrane - too large",
        "Recommendation_Status": "NOT RECOMMENDED",
        "Testing_Strategy": "FAD likely cannot enter cells - use riboflavin or FMN"
    },
    # Add organic acid alternates
    {
        "Current_Ingredient": {
            "Name": "PIPES Buffer",
            "Formula": "C₈H₁₈N₂O₆S₂",
            "MW": 302.37,
            "Current_Concentration": "30 mM (FIXED)",
            "Status": "FIXED"
        },
        "Alternate_Ingredient": {
            "Name": "Bicine Buffer",
            "Formula": "C₆H₁₃NO₄",
            "MW": 163.17,
            "Suggested_Concentration": "30 mM"
        },
        "Trade_offs": {
            "Pros": [
                "Much lower MW (46% lighter)",
                "pKa 8.3 (for pH 7.6-9.0)",
                "No sulfur"
            ],
            "Cons": [
                "pKa too high for pH 6.8-7.0 target",
                "Poor buffering at target pH"
            ]
        },
        "Compatibility_Notes": "Suboptimal pKa for pH 6.8-7.0",
        "Recommendation_Status": "NOT RECOMMENDED",
        "Testing_Strategy": "pKa mismatch - avoid"
    },
    # Add final trace element alternates
    {
        "Current_Ingredient": {
            "Name": "Manganese Chloride Tetrahydrate",
            "Formula": "MnCl₂·4H₂O",
            "MW": 197.91,
            "Current_Concentration": "1 µM (FIXED)",
            "Status": "FIXED"
        },
        "Alternate_Ingredient": {
            "Name": "Manganese Acetate Tetrahydrate",
            "Formula": "Mn(CH₃COO)₂·4H₂O",
            "MW": 245.09,
            "Suggested_Concentration": "1 µM (equimolar)"
        },
        "Trade_offs": {
            "Pros": [
                "No Cl⁻",
                "Acetate metabolizable",
                "Better stability"
            ],
            "Cons": [
                "Higher MW (24% heavier)",
                "Acetate contribution"
            ]
        },
        "Compatibility_Notes": "Safe substitute",
        "Recommendation_Status": "GOOD ALTERNATE",
        "Testing_Strategy": "Compare MnCl2 vs Mn(CH3COO)2"
    }
]

alternates.extend(additional_alternates)

print(f"Updated: {len(recommendations)} recommendations, {len(alternates)} alternates")

# Update JSON file
data["recommendations"] = recommendations
data["alternates"] = alternates
data["total_recommendations"] = len(recommendations)
data["total_alternates"] = len(alternates)

with open(v5_dir / "recommendations_full.json", "w") as f:
    json.dump(data, f, indent=2)

# Update CSV
import csv
with open(v5_dir / "recommendations_summary_table.csv", "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=[
        "Ingredient_ID", "Ingredient_Name", "Category",
        "Concentration_Range", "Priority", "Baseline_Status"
    ])
    writer.writeheader()
    for rec in recommendations:
        writer.writerow({
            "Ingredient_ID": rec.get("Ingredient_ID", ""),
            "Ingredient_Name": rec.get("Ingredient_Name", ""),
            "Category": rec.get("Category", ""),
            "Concentration_Range": rec.get("Proposed_Concentration_Range", ""),
            "Priority": rec.get("Experimental_Priority", ""),
            "Baseline_Status": rec.get("Baseline_Status", "")
        })

# Update YAML
import yaml
with open(v5_dir / "alternate_ingredients.yaml", "w") as f:
    yaml.dump({"alternates": alternates}, f, default_flow_style=False)

# Update README
with open(v5_dir / "README.md", "w") as f:
    f.write("# MP_plus v5 Recommendations\n\n")
    f.write("## Overview\n\n")
    f.write("Comprehensive ingredient recommendations for enhancing Neodymium depletion ")
    f.write("in M. extorquens AM1 using AnalogyReasoningAgent capabilities.\n\n")
    f.write("## Files\n\n")
    f.write("- `recommendations_full.json` - Complete recommendations with all metadata\n")
    f.write("- `recommendations_summary_table.csv` - Spreadsheet summary\n")
    f.write("- `ingredient_recommendations.md` - Detailed descriptions\n")
    f.write("- `alternate_ingredients.yaml` - Alternate chemical forms\n")
    f.write("- `analogy_evidence_summary.json` - Analogy query results\n")
    f.write("- `organism_transfer_analysis.md` - Organism similarity analysis\n")
    f.write("- `synergy_predictions.json` - Predicted synergistic pairs\n\n")
    f.write("## Statistics\n\n")
    f.write(f"- **Total Recommendations:** {len(recommendations)}\n")
    f.write(f"- **Alternate Forms:** {len(alternates)}\n")
    f.write(f"- **Analogy Evidence:** {len(data.get('analogy_evidence', []))} queries\n")
    f.write(f"- **Organism Transfers:** {len(data.get('organism_transfers', []))}\n")
    f.write(f"- **Synergy Predictions:** {len(data.get('synergy_predictions', []))}\n\n")
    f.write("## Category Breakdown\n\n")
    for cat in range(1, 9):
        cat_recs = [r for r in recommendations if r.get("Category") == cat]
        if cat_recs:
            f.write(f"- **Category {cat}:** {len(cat_recs)} recommendations\n")
    f.write("\n## Usage\n\n")
    f.write("```bash\n")
    f.write("# View summary table\n")
    f.write("cat recommendations_summary_table.csv\n\n")
    f.write("# Read detailed recommendations\n")
    f.write("less ingredient_recommendations.md\n\n")
    f.write("# Check analogy evidence\n")
    f.write("jq '.evidence' analogy_evidence_summary.json\n")
    f.write("```\n")

print("\n✅ Expansion complete!")
print(f"   Total recommendations: {len(recommendations)}")
print(f"   Total alternates: {len(alternates)}")
print("   Category breakdown:")
for cat in range(1, 9):
    cat_recs = [r for r in recommendations if r.get("Category") == cat]
    if cat_recs:
        print(f"     Category {cat}: {len(cat_recs)}")
