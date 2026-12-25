"""
Compute bioavailability tables for toxicity and bioavailability reports.

Generates tables showing the impact of precipitation and chelation on
effective (bioavailable) Nd at proposed concentration ranges:

- Table A: Fixed citrate (45.6 µM) — the "reality check"
- Table B: Optimized citrate (10:1 ratio) — citrate requirements
- Table C: Citrate concentration recommendations
- Table D: Malate as alternative chelator (15:1 ratio) — Nd bioavailability
- Table E: Malate vs citrate side-by-side comparison
- Table F: Collateral metal chelation — Fe³⁺ and Ca²⁺ sequestration

Usage:
    uv run python scripts/compute_toxicity_report_bioavailability.py

Output:
    - Prints markdown tables to stdout
    - Saves to outputs/toxicity_bioavailability_tables.md
"""

import sys
from pathlib import Path

# Add project root to path for imports
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root / "src"))

from microgrowagents.chemistry.bioavailability import BioavailabilityPredictor
from microgrowagents.chemistry.chelation import ChelationCalculator

# Configuration matching our media exploration
FIXED_CITRATE_UM = 45.6
PHOSPHATE_MM = 25.0
PH = 7.0

# Nd concentrations to evaluate (µM)
ND_CONCENTRATIONS = [2, 5, 10, 20, 30, 40, 50, 75]

OUTPUT_PATH = project_root / "outputs" / "toxicity_bioavailability_tables.md"


def make_formulation_citrate(nd_um: float, citrate_um: float) -> dict:
    """Build a formulation dict with citrate as chelator."""
    return {
        "Neodymium": {"concentration": nd_um, "unit": "µM"},
        "K2HPO4": {"concentration": PHOSPHATE_MM, "unit": "mM"},
        "Sodium_citrate": {"concentration": citrate_um, "unit": "µM"},
        "pH": PH,
    }


# Backwards compatibility alias
make_formulation = make_formulation_citrate


def make_formulation_malate(nd_um: float, malate_um: float) -> dict:
    """Build a formulation dict with malate as chelator."""
    return {
        "Neodymium": {"concentration": nd_um, "unit": "µM"},
        "K2HPO4": {"concentration": PHOSPHATE_MM, "unit": "mM"},
        "Sodium_malate": {"concentration": malate_um, "unit": "µM"},
        "pH": PH,
    }


def generate_fixed_citrate_table(predictor: BioavailabilityPredictor) -> str:
    """Generate Table A: bioavailability at fixed 45.6 µM citrate.

    Args:
        predictor: BioavailabilityPredictor instance.

    Returns:
        Markdown-formatted table string.

    >>> predictor = BioavailabilityPredictor()
    >>> table = generate_fixed_citrate_table(predictor)
    >>> "| Total Nd" in table
    True
    >>> "45.6" in table
    True
    """
    lines = [
        "### Table A: Bioavailability at Fixed 45.6 µM Citrate",
        "",
        f"**Conditions:** Citrate = {FIXED_CITRATE_UM} µM (fixed), "
        f"Phosphate = {PHOSPHATE_MM} mM, pH = {PH}",
        "",
        "| Total Nd (µM) | Citrate:Nd | Ratio Class | Precip Risk | "
        "Precipitated (µM) | Chelated (µM) | Free Nd (µM) | Bioavail % | "
        "Limiting Factor |",
        "|---:|---:|:---:|:---:|---:|---:|---:|---:|:---:|",
    ]

    chelation_calc = ChelationCalculator()

    for nd in ND_CONCENTRATIONS:
        formulation = make_formulation(nd, FIXED_CITRATE_UM)
        result = predictor.predict_bioavailable_fraction(formulation)

        ratio = FIXED_CITRATE_UM / nd
        ratio_class = chelation_calc.classify_citrate_nd_ratio(ratio)
        risk = result["precipitation_risk"]["risk_level"]
        precip = result["precipitated_nd"]
        chelated = result["chelated_nd"]
        free_nd = result["free_nd"]
        bioavail_pct = result["bioavailable_fraction"] * 100
        limiting = result["limiting_factor"]

        lines.append(
            f"| {nd} | {ratio:.1f}:1 | {ratio_class} | {risk} | "
            f"{precip:.2f} | {chelated:.2f} | {free_nd:.3f} | "
            f"{bioavail_pct:.1f}% | {limiting} |"
        )

    return "\n".join(lines)


def generate_optimized_citrate_table(predictor: BioavailabilityPredictor) -> str:
    """Generate Table B: citrate requirements for precipitation control.

    Shows what citrate concentration is needed at each Nd level
    to maintain a 10:1 ratio, and the resulting bioavailability.

    Args:
        predictor: BioavailabilityPredictor instance.

    Returns:
        Markdown-formatted table string.

    >>> predictor = BioavailabilityPredictor()
    >>> table = generate_optimized_citrate_table(predictor)
    >>> "| Total Nd" in table
    True
    >>> "10:1" in table
    True
    """
    lines = [
        "### Table B: Citrate Requirements for Precipitation Control",
        "",
        f"**Conditions:** Citrate = Nd × 10 (10:1 ratio), "
        f"Phosphate = {PHOSPHATE_MM} mM, pH = {PH}",
        "",
        "| Total Nd (µM) | Required Citrate (µM) | Citrate:Nd | "
        "Precip Risk | Precipitated (µM) | Chelated (µM) | Free Nd (µM) | "
        "Bioavail % | Practical? |",
        "|---:|---:|---:|:---:|---:|---:|---:|---:|:---:|",
    ]

    for nd in ND_CONCENTRATIONS:
        citrate_opt = nd * 10.0  # 10:1 ratio
        formulation = make_formulation(nd, citrate_opt)
        result = predictor.predict_bioavailable_fraction(formulation)

        risk = result["precipitation_risk"]["risk_level"]
        precip = result["precipitated_nd"]
        chelated = result["chelated_nd"]
        free_nd = result["free_nd"]
        bioavail_pct = result["bioavailable_fraction"] * 100

        # Practicality assessment
        if citrate_opt <= 100:
            practical = "Yes"
        elif citrate_opt <= 200:
            practical = "Likely"
        elif citrate_opt <= 400:
            practical = "Maybe"
        else:
            practical = "Concerns"

        lines.append(
            f"| {nd} | {citrate_opt:.0f} | 10:1 | {risk} | "
            f"{precip:.2f} | {chelated:.2f} | {free_nd:.3f} | "
            f"{bioavail_pct:.1f}% | {practical} |"
        )

    return "\n".join(lines)


def generate_citrate_recommendation_table(
    predictor: BioavailabilityPredictor,
) -> str:
    """Generate citrate recommendations for each Nd concentration.

    Args:
        predictor: BioavailabilityPredictor instance.

    Returns:
        Markdown-formatted table string.

    >>> predictor = BioavailabilityPredictor()
    >>> table = generate_citrate_recommendation_table(predictor)
    >>> "Min Citrate" in table
    True
    """
    lines = [
        "### Table C: Recommended Citrate Concentrations per Nd Level",
        "",
        "| Target Nd (µM) | Min Citrate (µM) | Optimal Citrate (µM) | "
        "Max Citrate (µM) | Optimize For |",
        "|---:|---:|---:|---:|:---:|",
    ]

    for nd in ND_CONCENTRATIONS:
        rec = predictor.recommend_citrate_level(nd)
        lines.append(
            f"| {nd} | {rec['min_citrate']:.0f} | "
            f"{rec['optimal_citrate']:.0f} | "
            f"{rec['max_citrate']:.0f} | balanced |"
        )

    return "\n".join(lines)


def generate_malate_bioavailability_table(
    predictor: BioavailabilityPredictor,
) -> str:
    """Generate Table D: malate as alternative chelator at 15:1 ratio.

    Args:
        predictor: BioavailabilityPredictor instance.

    Returns:
        Markdown-formatted table string.

    >>> predictor = BioavailabilityPredictor()
    >>> table = generate_malate_bioavailability_table(predictor)
    >>> "Malate" in table
    True
    """
    lines = [
        "### Table D: Malate as Alternative Chelator (15:1 Ratio)",
        "",
        f"**Conditions:** Malate = Nd × 15 (15:1 ratio), "
        f"Phosphate = {PHOSPHATE_MM} mM, pH = {PH}",
        "",
        "Malate Kd for Nd³⁺ = 10⁻⁵ M (10× weaker than citrate's 10⁻⁶ M)",
        "",
        "| Total Nd (µM) | Malate (µM) | Malate:Nd | Precip Risk | "
        "Precipitated (µM) | Chelated (µM) | Free Nd (µM) | Bioavail % | "
        "Limiting Factor |",
        "|---:|---:|---:|:---:|---:|---:|---:|---:|:---:|",
    ]

    for nd in ND_CONCENTRATIONS:
        malate_conc = nd * 15.0
        formulation = make_formulation_malate(nd, malate_conc)
        result = predictor.predict_bioavailable_fraction(formulation)

        risk = result["precipitation_risk"]["risk_level"]
        precip = result["precipitated_nd"]
        chelated = result["chelated_nd"]
        free_nd = result["free_nd"]
        bioavail_pct = result["bioavailable_fraction"] * 100
        limiting = result["limiting_factor"]

        lines.append(
            f"| {nd} | {malate_conc:.0f} | 15:1 | {risk} | "
            f"{precip:.2f} | {chelated:.2f} | {free_nd:.3f} | "
            f"{bioavail_pct:.1f}% | {limiting} |"
        )

    return "\n".join(lines)


def generate_malate_vs_citrate_table(
    predictor: BioavailabilityPredictor,
) -> str:
    """Generate Table E: side-by-side comparison of malate vs citrate.

    Both at 15:1 chelator:Nd ratio.

    Args:
        predictor: BioavailabilityPredictor instance.

    Returns:
        Markdown-formatted table string.

    >>> predictor = BioavailabilityPredictor()
    >>> table = generate_malate_vs_citrate_table(predictor)
    >>> "Citrate Free" in table
    True
    """
    lines = [
        "### Table E: Malate vs Citrate Side-by-Side (Both at 15:1 Ratio)",
        "",
        f"**Conditions:** Chelator = Nd × 15 (15:1 ratio), "
        f"Phosphate = {PHOSPHATE_MM} mM, pH = {PH}",
        "",
        "| Total Nd (µM) | Chelator (µM) | "
        "Citrate Free Nd (µM) | Citrate Bioavail % | "
        "Malate Free Nd (µM) | Malate Bioavail % | "
        "Malate Advantage |",
        "|---:|---:|---:|---:|---:|---:|---:|",
    ]

    for nd in ND_CONCENTRATIONS:
        chelator_conc = nd * 15.0

        result_c = predictor.predict_bioavailable_fraction(
            make_formulation_citrate(nd, chelator_conc)
        )
        result_m = predictor.predict_bioavailable_fraction(
            make_formulation_malate(nd, chelator_conc)
        )

        c_free = result_c["free_nd"]
        c_pct = result_c["bioavailable_fraction"] * 100
        m_free = result_m["free_nd"]
        m_pct = result_m["bioavailable_fraction"] * 100

        if c_free > 0:
            advantage = f"{m_free / c_free:.1f}×"
        else:
            advantage = "N/A"

        lines.append(
            f"| {nd} | {chelator_conc:.0f} | "
            f"{c_free:.4f} | {c_pct:.2f}% | "
            f"{m_free:.4f} | {m_pct:.2f}% | "
            f"{advantage} |"
        )

    return "\n".join(lines)


def generate_collateral_chelation_table(
    chelation_calc: ChelationCalculator,
) -> str:
    """Generate Table F: Fe³⁺ and Ca²⁺ sequestration by citrate vs malate.

    This is critical: high citrate needed for Nd precipitation control
    also sequesters essential Fe³⁺ (18 µM in MP medium) and Ca²⁺ (3 µM).

    Args:
        chelation_calc: ChelationCalculator instance.

    Returns:
        Markdown-formatted table string.

    >>> calc = ChelationCalculator()
    >>> table = generate_collateral_chelation_table(calc)
    >>> "Fe³⁺" in table
    True
    """
    fe_total = 18.0  # µM in MP medium
    ca_total = 3.0  # µM, ultra-low for XoxF pathway

    # Test at chelator concentrations corresponding to Nd designs
    chelator_levels = [50, 100, 200, 300, 450, 600]

    lines = [
        "### Table F: Collateral Metal Chelation — Fe³⁺ and Ca²⁺ Sequestration",
        "",
        f"**MP Medium:** Fe³⁺ = {fe_total} µM, Ca²⁺ = {ca_total} µM (ultra-low for XoxF)",
        "",
        "| Chelator (µM) | Nd Design | "
        "Citrate: Free Fe (µM) | Citrate: Free Ca (µM) | "
        "Malate: Free Fe (µM) | Malate: Free Ca (µM) | "
        "Fe Advantage | Ca Advantage |",
        "|---:|:---:|---:|---:|---:|---:|---:|---:|",
    ]

    nd_labels = {
        50: "5 µM Nd (10:1)",
        100: "10 µM Nd (10:1)",
        200: "20 µM Nd (10:1)",
        300: "20 µM Nd (15:1)",
        450: "30 µM Nd (15:1)",
        600: "40 µM Nd (15:1)",
    }

    for chelator_conc in chelator_levels:
        # Iron
        fe_citrate = chelation_calc.calculate_free_metal(
            total_metal=fe_total, chelators={"citrate": chelator_conc}, metal="Fe3+"
        )
        fe_malate = chelation_calc.calculate_free_metal(
            total_metal=fe_total, chelators={"malate": chelator_conc}, metal="Fe3+"
        )

        # Calcium
        ca_citrate = chelation_calc.calculate_free_metal(
            total_metal=ca_total, chelators={"citrate": chelator_conc}, metal="Ca2+"
        )
        ca_malate = chelation_calc.calculate_free_metal(
            total_metal=ca_total, chelators={"malate": chelator_conc}, metal="Ca2+"
        )

        fe_adv = (
            f"{fe_malate['free_metal'] / fe_citrate['free_metal']:.1f}×"
            if fe_citrate["free_metal"] > 0
            else "N/A"
        )
        ca_adv = (
            f"{ca_malate['free_metal'] / ca_citrate['free_metal']:.1f}×"
            if ca_citrate["free_metal"] > 0
            else "N/A"
        )

        lines.append(
            f"| {chelator_conc} | {nd_labels[chelator_conc]} | "
            f"{fe_citrate['free_metal']:.3f} | {ca_citrate['free_metal']:.4f} | "
            f"{fe_malate['free_metal']:.3f} | {ca_malate['free_metal']:.4f} | "
            f"{fe_adv} | {ca_adv} |"
        )

    return "\n".join(lines)


def main() -> None:
    """Generate all bioavailability tables and save to output file."""
    predictor = BioavailabilityPredictor()

    chelation_calc = ChelationCalculator()

    table_a = generate_fixed_citrate_table(predictor)
    table_b = generate_optimized_citrate_table(predictor)
    table_c = generate_citrate_recommendation_table(predictor)
    table_d = generate_malate_bioavailability_table(predictor)
    table_e = generate_malate_vs_citrate_table(predictor)
    table_f = generate_collateral_chelation_table(chelation_calc)

    report = "\n".join([
        "# Neodymium Bioavailability Tables for Toxicity and Bioavailability Reports",
        "",
        "**Generated:** 2026-03-26",
        f"**Conditions:** Phosphate = {PHOSPHATE_MM} mM, pH = {PH}",
        "",
        "These tables provide the quantitative basis for updating the "
        "neodymium toxicity upper bound report and the bioavailability report "
        "to account for NdPO₄ precipitation, chelation effects, and the "
        "malate alternative.",
        "",
        "## Part 1: Citrate Analysis",
        "",
        "---",
        "",
        table_a,
        "",
        "---",
        "",
        table_b,
        "",
        "---",
        "",
        table_c,
        "",
        "## Part 2: Malate as Alternative Chelator",
        "",
        "---",
        "",
        table_d,
        "",
        "---",
        "",
        table_e,
        "",
        "---",
        "",
        table_f,
        "",
        "## Key Findings",
        "",
        "**Citrate:** At fixed 45.6 µM citrate, Nd concentrations above "
        "~10 µM have SEVERE citrate:Nd ratios (<5:1) leading to HIGH "
        "precipitation risk.",
        "",
        "**Malate advantage:** At equivalent chelator:Nd ratios, malate "
        "provides ~10× higher free Nd³⁺ than citrate (Kd 10⁻⁵ vs 10⁻⁶ M). "
        "Critically, malate also sequesters ~10× less Fe³⁺ and Ca²⁺.",
        "",
        "**Collateral chelation:** At 300 µM chelator (needed for 20 µM Nd "
        "at 15:1), citrate leaves <0.006 µM free Fe³⁺ from 18 µM total, "
        "while malate leaves ~0.06 µM — a 10× improvement in iron "
        "availability.",
        "",
        "**Recommendation:** Use malate (not citrate) as the primary chelator "
        "for designs with Nd >5 µM. This was already validated in the v3 "
        "media design (8-12 mM malate, all APPROVED).",
        "",
        "**Model:** Predictions from `BioavailabilityPredictor` integrating "
        "`PrecipitationCalculator` (Ksp-based) and `ChelationCalculator` "
        "(Kd-based) with empirical calibration to V10/V12/V13 data.",
        "",
        "**Source:** `scripts/compute_toxicity_report_bioavailability.py`",
    ])

    # Print to stdout
    print(report)

    # Save to file
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(report)
    print(f"\n\nSaved to: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
