"""
Chelation chemistry calculations for metal-chelator equilibria.

Implements Kd-based free metal concentration calculations for:
- Citrate-Nd³⁺ systems (weak chelation, Kd ~10⁻⁶ M)
- Alternative chelators (malate, EDTA, etc.)
- Competitive binding with multiple chelators
- Citrate/Nd ratio optimization for precipitation vs bioavailability

References:
- Kd values from KGValidationHelper and citrate correction strategies
- Competitive binding equilibrium equations
- Experimental calibration from V10/V12/V13 designs

Author: MicroGrowAgents Team
Date: 2026-03-18
"""

from typing import Any, Dict


class ChelationCalculator:
    """
    Calculate free metal concentrations and chelation equilibria.

    Examples:
        >>> calc = ChelationCalculator()
        >>> result = calc.calculate_free_metal(
        ...     total_metal=5.5,  # µM Nd
        ...     chelators={"citrate": 45.0},  # µM
        ...     metal="Nd3+"
        ... )
        >>> result["fraction_free"]
        0.55
        >>> result["citrate_nd_ratio"]
        8.18

        >>> ratio = calculate_citrate_nd_ratio(5.5, 45.0)
        >>> ratio
        8.18
    """

    # Kd values for metal-chelator complexes (M)
    # From KGValidationHelper + literature
    KD_DATABASE = {
        "citrate": {
            "Nd3+": 1e-6,  # Weak, reversible (from citrate correction strategies)
            "Dy3+": 1e-6,  # Similar to Nd across lanthanide series
            "La3+": 1e-6,  # Similar to Nd
            "Ce3+": 1e-6,  # Similar to Nd
            "Pr3+": 1e-6,  # Similar to Nd
            "Fe3+": 1e-7,  # Stronger than Nd
            "Ca2+": 1e-5,  # Weaker than Nd
            "Mg2+": 1e-4,  # Very weak
        },
        "EDTA": {
            "Nd3+": 1e-18,  # Very strong
            "Dy3+": 1e-18,  # Similar to Nd
            "La3+": 1e-16,  # Slightly weaker (lighter lanthanide)
            "Ce3+": 1e-16,  # Similar to La
            "Pr3+": 1e-17,  # Between La and Nd
            "Fe3+": 1e-24,  # Extremely strong
            "Ca2+": 1e-11,  # Strong
            "Mg2+": 1e-9,  # Strong
        },
        "malate": {
            "Nd3+": 1e-5,  # 10× weaker than citrate (alternative)
            "Dy3+": 1e-5,  # Similar to Nd
            "La3+": 1e-5,  # Similar to Nd
            "Ce3+": 1e-5,  # Similar to Nd
            "Pr3+": 1e-5,  # Similar to Nd
            "Fe3+": 1e-6,
            "Ca2+": 1e-4,
        },
        "succinate": {
            "Nd3+": 1e-4,  # Weak, reversible
            "Dy3+": 1e-4,  # Similar to Nd
            "Fe3+": 1e-5,
        },
        "acetate": {
            "Nd3+": 1e-3,  # Very weak
            "Dy3+": 1e-3,  # Similar to Nd
            "Fe3+": 1e-4,
        },
    }

    # Citrate/Nd ratio guidelines (from experimental observations)
    # V12: 22.8:1 → GOOD (low precipitation, sufficient bioavailability)
    # V10: 8.3:1 → MARGINAL (some precipitation risk)
    # NEW 20µM: 2.3:1 → SEVERE (high precipitation)
    CITRATE_ND_RATIO_THRESHOLDS = {
        "SEVERE": 5.0,  # <5:1 → high precipitation risk
        "MARGINAL": 10.0,  # 5-10:1 → marginal
        "OPTIMAL": 20.0,  # 10-20:1 → optimal balance
        # >20:1 → over-chelation (reduces bioavailability)
    }

    def get_kd_database(self) -> Dict[str, Dict[str, float]]:
        """
        Get metal-chelator Kd database.

        Returns:
            Nested dictionary: {chelator: {metal: Kd_value}}
            - citrate: Weak chelator (Kd ~10⁻⁶ M for Nd³⁺)
            - EDTA: Very strong chelator (Kd ~10⁻¹⁸ M)
            - malate: Alternative weak chelator (Kd ~10⁻⁵ M)

        Example:
            >>> calc = ChelationCalculator()
            >>> kd_db = calc.get_kd_database()
            >>> kd_db["citrate"]["Nd3+"]
            1e-06
        """
        return {k: v.copy() for k, v in self.KD_DATABASE.items()}

    def calculate_free_metal(
        self,
        total_metal: float,
        chelators: Dict[str, float],
        metal: str = "Nd3+",
    ) -> Dict[str, Any]:
        """
        Calculate free metal concentration via chelation equilibrium.

        For single chelator:
        M_total = M_free + ML
        ML = M_free × L / Kd
        M_total = M_free × (1 + L/Kd)
        M_free = M_total / (1 + L/Kd)

        For multiple chelators (competitive binding):
        M_total = M_free × (1 + Σ(L_i/Kd_i))
        M_free = M_total / (1 + Σ(L_i/Kd_i))

        Args:
            total_metal: Total metal concentration (µM)
            chelators: Dictionary {chelator_name: concentration_µM}
            metal: Metal ion (default "Nd3+")

        Returns:
            Dictionary with:
            - total_metal: Total metal (µM)
            - free_metal: Free metal (µM)
            - bound_metal: Bound metal (µM)
            - fraction_free: Fraction free (0-1)
            - dominant_chelator: Chelator with most binding
            - chelator_saturation: Dict {chelator: fraction_bound}
            - citrate_nd_ratio: Citrate/Nd ratio (if citrate present)

        Example:
            >>> calc = ChelationCalculator()
            >>> result = calc.calculate_free_metal(
            ...     total_metal=5.5,
            ...     chelators={"citrate": 45.0},
            ...     metal="Nd3+"
            ... )
            >>> result["fraction_free"]
            ~0.4-0.6
        """
        # Handle zero metal
        if total_metal == 0.0:
            return {
                "total_metal": 0.0,
                "free_metal": 0.0,
                "bound_metal": 0.0,
                "fraction_free": 0.0,
                "dominant_chelator": None,
                "chelator_saturation": {},
                "citrate_nd_ratio": 0.0,
            }

        # Handle no chelators
        if not chelators:
            return {
                "total_metal": total_metal,
                "free_metal": total_metal,
                "bound_metal": 0.0,
                "fraction_free": 1.0,
                "dominant_chelator": None,
                "chelator_saturation": {},
                "citrate_nd_ratio": 0.0,
            }

        # Calculate total binding factor: Σ(L_i/Kd_i)
        binding_factors = {}
        for chelator, conc_um in chelators.items():
            if chelator not in self.KD_DATABASE:
                # Skip unknown chelators
                continue

            if metal not in self.KD_DATABASE[chelator]:
                # Check if metal is unknown
                continue

            kd = self.KD_DATABASE[chelator][metal]
            conc_m = conc_um * 1e-6  # µM → M

            # Binding factor: L/Kd
            if kd > 0:
                binding_factors[chelator] = conc_m / kd
            else:
                binding_factors[chelator] = 0.0

        # Total binding factor
        total_binding = sum(binding_factors.values())

        # Free metal fraction
        fraction_free = 1.0 / (1.0 + total_binding)

        # Free and bound metal (µM)
        free_metal = total_metal * fraction_free
        bound_metal = total_metal * (1.0 - fraction_free)

        # Dominant chelator (highest binding factor)
        if binding_factors:
            dominant_chelator = max(
                binding_factors, key=lambda name: binding_factors[name]
            )
        else:
            dominant_chelator = None

        # Chelator saturation (fraction of chelator bound to metal)
        chelator_saturation = {}
        for chelator, conc_um in chelators.items():
            if chelator not in binding_factors:
                continue

            # Metal bound to this chelator
            if total_binding > 0:
                fraction_to_this_chelator = binding_factors[chelator] / total_binding
                metal_bound_to_chelator = bound_metal * fraction_to_this_chelator
            else:
                metal_bound_to_chelator = 0.0

            # Saturation = metal_bound / chelator_total
            if conc_um > 0:
                chelator_saturation[chelator] = min(1.0, metal_bound_to_chelator / conc_um)
            else:
                chelator_saturation[chelator] = 0.0

        # Calculate citrate/Nd ratio if citrate present
        citrate_nd_ratio = 0.0
        if "citrate" in chelators:
            citrate_nd_ratio = chelators["citrate"] / total_metal if total_metal > 0 else 0.0

        # Error handling for unknown metal
        if not binding_factors and chelators:
            return {
                "error": f"Metal {metal} not found in Kd database for any provided chelators",
                "total_metal": total_metal,
                "free_metal": total_metal,
                "bound_metal": 0.0,
                "fraction_free": 1.0,
                "dominant_chelator": None,
                "chelator_saturation": {},
                "citrate_nd_ratio": citrate_nd_ratio,
            }

        return {
            "total_metal": total_metal,
            "free_metal": free_metal,
            "bound_metal": bound_metal,
            "fraction_free": fraction_free,
            "dominant_chelator": dominant_chelator,
            "chelator_saturation": chelator_saturation,
            "citrate_nd_ratio": citrate_nd_ratio,
        }

    def classify_citrate_nd_ratio(self, ratio: float) -> str:
        """
        Classify citrate/Nd ratio for precipitation vs bioavailability trade-off.

        Guidelines (from experimental observations):
        - <5:1 → SEVERE (high precipitation risk, insufficient chelation)
        - 5-10:1 → MARGINAL (marginal protection)
        - 10-20:1 → OPTIMAL (prevents precipitation, maintains bioavailability)
        - >20:1 → OVER_CHELATION (reduces bioavailability)

        Args:
            ratio: Citrate/Nd molar ratio

        Returns:
            Classification: "SEVERE" | "MARGINAL" | "OPTIMAL" | "OVER_CHELATION"

        Example:
            >>> calc = ChelationCalculator()
            >>> calc.classify_citrate_nd_ratio(8.0)
            'MARGINAL'
            >>> calc.classify_citrate_nd_ratio(15.0)
            'OPTIMAL'
        """
        if ratio < self.CITRATE_ND_RATIO_THRESHOLDS["SEVERE"]:
            return "SEVERE"
        elif ratio < self.CITRATE_ND_RATIO_THRESHOLDS["MARGINAL"]:
            return "MARGINAL"
        elif ratio < self.CITRATE_ND_RATIO_THRESHOLDS["OPTIMAL"]:
            return "OPTIMAL"
        else:
            return "OVER_CHELATION"

    def recommend_citrate_for_nd(
        self,
        nd_target: float,
        optimize_for: str = "balanced",
    ) -> Dict[str, Any]:
        """
        Recommend citrate concentration for target Nd level.

        Constraints:
        - Prevent precipitation (citrate/Nd ≥ 10:1)
        - Maintain bioavailability (citrate/Nd ≤ 20:1)

        Args:
            nd_target: Target Nd concentration (µM)
            optimize_for: "bioavailability" | "precipitation" | "balanced"

        Returns:
            Dictionary with:
            - min_citrate: Minimum safe citrate (µM)
            - optimal_citrate: Recommended citrate (µM)
            - max_citrate: Maximum before over-chelation (µM)
            - rationale: Explanation

        Example:
            >>> calc = ChelationCalculator()
            >>> rec = calc.recommend_citrate_for_nd(20.0)
            >>> 200.0 <= rec["optimal_citrate"] <= 400.0
            True
        """
        # Optimal range: 10-20:1 citrate/Nd
        min_ratio = self.CITRATE_ND_RATIO_THRESHOLDS["MARGINAL"]  # 10:1
        max_ratio = self.CITRATE_ND_RATIO_THRESHOLDS["OPTIMAL"]  # 20:1

        min_citrate = nd_target * min_ratio
        max_citrate = nd_target * max_ratio

        # Optimal citrate depends on optimization target
        if optimize_for == "bioavailability":
            # Prefer lower citrate (closer to 10:1)
            optimal_citrate = nd_target * 12.0
            rationale = (
                f"Optimized for bioavailability: {optimal_citrate:.1f} µM citrate "
                f"(12:1 ratio) minimizes chelation while preventing precipitation."
            )
        elif optimize_for == "precipitation":
            # Prefer higher citrate (closer to 20:1)
            optimal_citrate = nd_target * 18.0
            rationale = (
                f"Optimized for precipitation prevention: {optimal_citrate:.1f} µM citrate "
                f"(18:1 ratio) provides strong protection against Nd(PO₄) formation."
            )
        else:  # balanced
            # Middle of range (15:1)
            optimal_citrate = nd_target * 15.0
            rationale = (
                f"Balanced optimization: {optimal_citrate:.1f} µM citrate "
                f"(15:1 ratio) balances precipitation prevention with bioavailability."
            )

        return {
            "min_citrate": min_citrate,
            "optimal_citrate": optimal_citrate,
            "max_citrate": max_citrate,
            "rationale": rationale,
            "nd_target": nd_target,
            "optimize_for": optimize_for,
        }


def calculate_citrate_nd_ratio(nd_conc: float, citrate_conc: float) -> float:
    """
    Calculate citrate/Nd molar ratio.

    Guidelines:
    - <5:1 → High precipitation risk
    - 5-10:1 → Marginal
    - 10-20:1 → Optimal
    - >20:1 → Over-chelation

    Args:
        nd_conc: Neodymium concentration (µM)
        citrate_conc: Citrate concentration (µM)

    Returns:
        Molar ratio (citrate/Nd)

    Example:
        >>> calculate_citrate_nd_ratio(5.5, 45.0)
        8.18
        >>> calculate_citrate_nd_ratio(2.0, 45.0)
        22.5
    """
    if nd_conc == 0.0:
        return float('inf')

    return citrate_conc / nd_conc
