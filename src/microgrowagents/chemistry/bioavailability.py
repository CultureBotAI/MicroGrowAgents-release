"""
Bioavailability predictions integrating precipitation and chelation.

Predicts free (bioavailable) Nd³⁺ concentration accounting for:
1. Precipitation as Nd(PO₄) - loss mechanism
2. Chelation by citrate/EDTA - binding mechanism

The bioavailable fraction is the free Nd³⁺ available for cellular uptake after
accounting for both precipitation and chelation equilibria.

Author: MicroGrowAgents Team
Date: 2026-03-18
"""

from typing import Any, Dict, List, Optional, Tuple

from microgrowagents.chemistry.calculations import normalize_concentration
from microgrowagents.chemistry.precipitation import PrecipitationCalculator
from microgrowagents.chemistry.chelation import ChelationCalculator


class BioavailabilityPredictor:
    """
    Predict bioavailable Nd³⁺ fraction integrating precipitation and chelation.

    Examples:
        >>> predictor = BioavailabilityPredictor()
        >>> formulation = {
        ...     "Neodymium": {"concentration": 5.5, "unit": "µM"},
        ...     "K2HPO4": {"concentration": 25, "unit": "mM"},
        ...     "Sodium_citrate": {"concentration": 45.0, "unit": "µM"},
        ...     "pH": 7.0
        ... }
        >>> result = predictor.predict_bioavailable_fraction(formulation)
        >>> result["free_nd"]
        ~0.5  # µM
        >>> result["limiting_factor"]
        'chelation'
    """

    def __init__(
        self,
        precipitation_calc: Optional[PrecipitationCalculator] = None,
        chelation_calc: Optional[ChelationCalculator] = None,
    ):
        """
        Initialize bioavailability predictor.

        Args:
            precipitation_calc: PrecipitationCalculator instance (creates if None)
            chelation_calc: ChelationCalculator instance (creates if None)
        """
        self.precipitation_calc = precipitation_calc or PrecipitationCalculator()
        self.chelation_calc = chelation_calc or ChelationCalculator()

    def predict_bioavailable_fraction(
        self, formulation: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Predict bioavailable (free) Nd³⁺ fraction.

        Process:
        1. Calculate precipitation risk and loss
        2. Calculate chelation and binding
        3. Determine free Nd³⁺ = total - precipitated - chelated
        4. Identify limiting factor

        Args:
            formulation: Dictionary with:
                - "Neodymium": {"concentration": float, "unit": "µM"}
                - "K2HPO4": {"concentration": float, "unit": "mM"}
                - "Sodium_citrate": {"concentration": float, "unit": "µM"}
                - "pH": float

        Returns:
            Dictionary with:
            - total_nd: Total Nd added (µM)
            - precipitated_nd: Lost to Nd(PO₄) precipitation (µM)
            - chelated_nd: Bound to citrate/chelators (µM)
            - free_nd: Bioavailable Nd³⁺ (µM)
            - bioavailable_fraction: Fraction free (0-1)
            - limiting_factor: "precipitation" | "chelation" | "none"
            - precipitation_risk: Precipitation risk assessment
            - chelation_status: Chelation equilibrium details

        Example:
            >>> predictor = BioavailabilityPredictor()
            >>> result = predictor.predict_bioavailable_fraction({
            ...     "Neodymium": {"concentration": 20.0, "unit": "µM"},
            ...     "K2HPO4": {"concentration": 25, "unit": "mM"},
            ...     "Sodium_citrate": {"concentration": 45.0, "unit": "µM"},
            ...     "pH": 7.0
            ... })
            >>> result["limiting_factor"]
            'precipitation'
        """
        # Map formulation lanthanide names to chelation metal ion labels
        _LANTHANIDE_MAP = {
            "Neodymium": "Nd3+",
            "Dysprosium": "Dy3+",
            "Lanthanum": "La3+",
            "Cerium": "Ce3+",
            "Praseodymium": "Pr3+",
        }

        # Find the lanthanide present in the formulation (use the first one found)
        total_nd = 0.0
        metal_ion = "Nd3+"  # default for chelation lookup
        for ln_name, ion_label in _LANTHANIDE_MAP.items():
            if ln_name in formulation:
                raw = formulation[ln_name].get("concentration", 0.0)
                unit = formulation[ln_name].get("unit", "")
                conc = normalize_concentration(ln_name, raw, unit)
                if conc > 0:
                    total_nd = conc
                    metal_ion = ion_label
                    break  # use the first lanthanide with non-zero concentration

        # Handle zero lanthanide (none present at all)
        if total_nd == 0.0:
            return {
                "total_nd": 0.0,
                "precipitated_nd": 0.0,
                "chelated_nd": 0.0,
                "free_nd": 0.0,
                "bioavailable_fraction": 0.0,
                "limiting_factor": "none",
                "precipitation_risk": {},
                "chelation_status": {},
            }

        # Extract chelator concentrations
        # Supports citrate, malate, and other chelators in the Kd database
        chelators: Dict[str, float] = {}

        # Citrate (normalized to canonical µM)
        citrate_conc = 0.0
        if "Sodium_citrate" in formulation:
            raw = formulation["Sodium_citrate"].get("concentration", 0.0)
            unit = formulation["Sodium_citrate"].get("unit", "")
            citrate_conc = normalize_concentration("Sodium_citrate", raw, unit)
        elif "citrate" in formulation:
            raw = formulation["citrate"].get("concentration", 0.0)
            unit = formulation["citrate"].get("unit", "")
            citrate_conc = normalize_concentration("citrate", raw, unit)
        if citrate_conc > 0:
            chelators["citrate"] = citrate_conc

        # Malate (normalized to canonical µM)
        malate_conc = 0.0
        if "Sodium_malate" in formulation:
            raw = formulation["Sodium_malate"].get("concentration", 0.0)
            unit = formulation["Sodium_malate"].get("unit", "")
            malate_conc = normalize_concentration("Sodium_malate", raw, unit)
        elif "malate" in formulation:
            raw = formulation["malate"].get("concentration", 0.0)
            unit = formulation["malate"].get("unit", "")
            malate_conc = normalize_concentration("malate", raw, unit)
        if malate_conc > 0:
            chelators["malate"] = malate_conc

        # Succinate (weak chelator, normalized to canonical µM)
        succinate_conc = 0.0
        if "Sodium_succinate" in formulation:
            raw = formulation["Sodium_succinate"].get("concentration", 0.0)
            unit = formulation["Sodium_succinate"].get("unit", "")
            succinate_conc = normalize_concentration("Sodium_succinate", raw, unit)
        elif "succinate" in formulation:
            raw = formulation["succinate"].get("concentration", 0.0)
            unit = formulation["succinate"].get("unit", "")
            succinate_conc = normalize_concentration("succinate", raw, unit)
        if succinate_conc > 0:
            chelators["succinate"] = succinate_conc

        # Step 1: Calculate precipitation risk
        precip_result = self.precipitation_calc.predict_precipitation_risk(formulation)
        precip_risk_level = precip_result["risk_level"]
        precip_score = precip_result["Q_over_Ksp"]

        # Estimate precipitated Nd based on risk level
        # This is a simplified model - actual precipitation depends on kinetics
        if precip_risk_level == "HIGH":
            # Severe precipitation: lose 40-60% to precipitation
            precipitated_fraction = 0.4 + 0.2 * min(1.0, precip_score - 1.0)
        elif precip_risk_level == "MEDIUM":
            # Moderate precipitation: lose 10-30% to precipitation
            precipitated_fraction = 0.1 + 0.2 * precip_score
        else:  # LOW
            # Minimal precipitation: lose <5% to precipitation
            precipitated_fraction = 0.02 * precip_score

        precipitated_nd = total_nd * min(1.0, precipitated_fraction)
        nd_remaining_after_precip = total_nd - precipitated_nd

        # Step 2: Calculate chelation of remaining Nd
        if nd_remaining_after_precip > 0 and chelators:
            chelation_result = self.chelation_calc.calculate_free_metal(
                total_metal=nd_remaining_after_precip,
                chelators=chelators,
                metal=metal_ion
            )

            free_nd = chelation_result["free_metal"]
            chelated_nd = chelation_result["bound_metal"]
        else:
            # No chelation
            free_nd = nd_remaining_after_precip
            chelated_nd = 0.0
            chelation_result = {}

        # Bioavailable fraction
        bioavailable_fraction = free_nd / total_nd if total_nd > 0 else 0.0

        # Step 3: Identify limiting factor
        # Compare losses: precipitation vs chelation
        if precipitated_nd > chelated_nd and precipitated_nd > free_nd:
            limiting_factor = "precipitation"
        elif chelated_nd > precipitated_nd and chelated_nd > free_nd:
            limiting_factor = "chelation"
        else:
            # Free Nd is dominant, or losses are balanced
            if bioavailable_fraction > 0.5:
                limiting_factor = "none"
            else:
                # Both are limiting
                limiting_factor = "precipitation" if precipitated_nd >= chelated_nd else "chelation"

        return {
            "total_nd": total_nd,
            "precipitated_nd": precipitated_nd,
            "chelated_nd": chelated_nd,
            "free_nd": free_nd,
            "bioavailable_fraction": bioavailable_fraction,
            "limiting_factor": limiting_factor,
            "precipitation_risk": precip_result,
            "chelation_status": chelation_result,
        }

    def generate_formulation_warnings(
        self, formulation: Dict[str, Any]
    ) -> List[str]:
        """
        Generate risk alerts for formulation.

        Args:
            formulation: Formulation dictionary

        Returns:
            List of warning strings

        Examples:
            >>> predictor = BioavailabilityPredictor()
            >>> warnings = predictor.generate_formulation_warnings({
            ...     "Neodymium": {"concentration": 20.0, "unit": "µM"},
            ...     "K2HPO4": {"concentration": 25, "unit": "mM"},
            ...     "Sodium_citrate": {"concentration": 45.0, "unit": "µM"},
            ...     "pH": 7.0
            ... })
            >>> len(warnings) > 0
            True
        """
        warnings = []

        result = self.predict_bioavailable_fraction(formulation)

        # Check precipitation risk
        precip_risk = result["precipitation_risk"]
        if precip_risk.get("risk_level") == "HIGH":
            warnings.append(
                f"HIGH precipitation risk: Q/Ksp = {precip_risk['Q_over_Ksp']:.2f}. "
                f"Nd(PO₄) precipitation WILL occur. "
                f"Predicted loss: {result['precipitated_nd']:.1f} µM "
                f"({result['precipitated_nd']/result['total_nd']*100:.0f}%)."
            )
            warnings.append(
                "Recommendation: Increase citrate to 200-400 µM or reduce phosphate to <20 mM."
            )

        elif precip_risk.get("risk_level") == "MEDIUM":
            warnings.append(
                f"MEDIUM precipitation risk: Q/Ksp = {precip_risk['Q_over_Ksp']:.2f}. "
                f"Precipitation MAY occur over time. "
                f"Predicted loss: {result['precipitated_nd']:.1f} µM "
                f"({result['precipitated_nd']/result['total_nd']*100:.0f}%)."
            )

        # Check over-chelation
        if result["limiting_factor"] == "chelation":
            chelation_status = result.get("chelation_status", {})
            citrate_nd_ratio = chelation_status.get("citrate_nd_ratio", 0.0)

            if citrate_nd_ratio > 20:
                warnings.append(
                    f"Over-chelation detected: Citrate/Nd = {citrate_nd_ratio:.1f}:1 (>20:1). "
                    f"Only {result['bioavailable_fraction']*100:.1f}% bioavailable. "
                    f"Consider reducing citrate concentration."
                )

        # Check severe under-chelation
        if result["limiting_factor"] == "precipitation":
            chelation_status = result.get("chelation_status", {})
            citrate_nd_ratio = chelation_status.get("citrate_nd_ratio", 0.0)

            if 0 < citrate_nd_ratio < 5:
                warnings.append(
                    f"Severe under-chelation: Citrate/Nd = {citrate_nd_ratio:.1f}:1 (<5:1). "
                    f"Insufficient to prevent precipitation."
                )

        # Overall bioavailability warning
        if result["bioavailable_fraction"] < 0.1:
            warnings.append(
                f"WARNING: Only {result['bioavailable_fraction']*100:.1f}% of Nd is bioavailable. "
                f"Formulation needs optimization."
            )

        return warnings

    def recommend_citrate_level(
        self,
        nd_target: float,
        phosphate_range: Tuple[float, float] = (15, 75),
        ph: float = 7.0,
        min_bioavail_fraction: float = 0.01,
    ) -> Dict[str, Any]:
        """
        Recommend citrate concentration for target Nd level.

        Generates candidate citrate levels, scores each with the predictor,
        and returns the best option satisfying precipitation and bioavailability
        constraints.

        Args:
            nd_target: Target Nd concentration (µM)
            phosphate_range: (min_mM, max_mM) phosphate range
            ph: Solution pH (default 7.0)
            min_bioavail_fraction: Minimum acceptable bioavailable fraction (default 0.01 = 1%)

        Returns:
            Dictionary with:
            - optimal_citrate: Recommended citrate (µM)
            - min_citrate: Minimum tested (µM)
            - max_citrate: Maximum tested (µM)
            - predicted_free_nd: Free Nd at optimal citrate (µM)
            - predicted_bioavail_fraction: Bioavailable fraction at optimal
            - predicted_precip_risk: Precipitation risk at optimal
            - rationale: Explanation
            - warning: Optional warning if no candidate satisfies both constraints
            - candidates_tested: Number of candidates evaluated

        Example:
            >>> predictor = BioavailabilityPredictor()
            >>> rec = predictor.recommend_citrate_level(5.5)
            >>> rec["predicted_precip_risk"] != "HIGH"
            True
        """
        if nd_target <= 0:
            return {
                "optimal_citrate": 0.0,
                "min_citrate": 0.0,
                "max_citrate": 0.0,
                "predicted_free_nd": 0.0,
                "predicted_bioavail_fraction": 0.0,
                "predicted_precip_risk": "LOW",
                "rationale": "No Nd target specified.",
                "candidates_tested": 0,
            }

        # Use worst-case (highest) phosphate for conservative assessment
        max_po4 = phosphate_range[1]

        # Generate candidate citrate levels: 0:1 to 30:1 ratio in 31 steps
        candidates = []
        for ratio_x10 in range(0, 310, 10):
            ratio = ratio_x10 / 10.0  # 0.0, 1.0, 2.0, ... 30.0
            citrate = nd_target * ratio

            formulation = {
                "Neodymium": {"concentration": nd_target, "unit": "µM"},
                "K2HPO4": {"concentration": max_po4, "unit": "mM"},
                "Sodium_citrate": {"concentration": citrate, "unit": "µM"},
                "pH": ph,
            }

            result = self.predict_bioavailable_fraction(formulation)

            precip_risk = result.get("precipitation_risk", {}).get("risk_level", "UNKNOWN")
            bioavail = result.get("bioavailable_fraction", 0.0)
            free_nd = result.get("free_nd", 0.0)

            candidates.append({
                "citrate": citrate,
                "ratio": ratio,
                "free_nd": free_nd,
                "bioavail_fraction": bioavail,
                "precip_risk": precip_risk,
                "satisfies_precip": precip_risk != "HIGH",
                "satisfies_bioavail": bioavail >= min_bioavail_fraction,
            })

        # Find candidates satisfying both constraints
        viable = [c for c in candidates if c["satisfies_precip"] and c["satisfies_bioavail"]]

        if viable:
            # Pick the one with highest bioavailability
            best = max(viable, key=lambda c: c["bioavail_fraction"])
            warning = None
        else:
            # No candidate satisfies both — pick best bioavailability among precip-safe
            precip_safe = [c for c in candidates if c["satisfies_precip"]]
            if precip_safe:
                best = max(precip_safe, key=lambda c: c["bioavail_fraction"])
            else:
                # Nothing is precip-safe, pick lowest precip risk
                best = max(candidates, key=lambda c: c["bioavail_fraction"])
            warning = (
                f"No citrate level simultaneously prevents precipitation and maintains "
                f">={min_bioavail_fraction*100:.0f}% bioavailability for {nd_target:.1f} µM Nd "
                f"at {max_po4:.0f} mM phosphate. Best compromise shown."
            )

        result_dict = {
            "optimal_citrate": best["citrate"],
            "min_citrate": candidates[0]["citrate"],
            "max_citrate": candidates[-1]["citrate"],
            "predicted_free_nd": best["free_nd"],
            "predicted_bioavail_fraction": best["bioavail_fraction"],
            "predicted_precip_risk": best["precip_risk"],
            "nd_target": nd_target,
            "phosphate_range": phosphate_range,
            "rationale": (
                f"Tested {len(candidates)} citrate levels (0-{candidates[-1]['ratio']:.0f}:1 ratio) "
                f"for {nd_target:.1f} µM Nd at {max_po4:.0f} mM phosphate (pH {ph:.1f}). "
                f"Optimal: {best['citrate']:.1f} µM citrate ({best['ratio']:.0f}:1 ratio) → "
                f"{best['bioavail_fraction']*100:.1f}% bioavailable, "
                f"precipitation risk: {best['precip_risk']}."
            ),
            "candidates_tested": len(candidates),
        }

        if warning:
            result_dict["warning"] = warning

        return result_dict

    def recommend_phosphate_level(
        self,
        nd_target: float,
        citrate_range: Tuple[float, float] = (50, 400),
    ) -> Dict[str, Any]:
        """
        Recommend maximum safe phosphate concentration.

        Given Nd and citrate levels, calculate max phosphate to avoid precipitation.

        Args:
            nd_target: Target Nd concentration (µM)
            citrate_range: (min_µM, max_µM) citrate range

        Returns:
            Dictionary with:
            - max_phosphate: Maximum safe PO₄ (mM)
            - rationale: Explanation

        Example:
            >>> predictor = BioavailabilityPredictor()
            >>> rec = predictor.recommend_phosphate_level(20.0, citrate_range=(200, 400))
            >>> 10 <= rec["max_phosphate"] <= 75
            True
        """
        min_citrate, max_citrate = citrate_range

        # Higher citrate allows higher phosphate
        # Empirical relationship: higher citrate/Nd ratio → can tolerate more phosphate
        citrate_nd_ratio_min = min_citrate / nd_target if nd_target > 0 else 0
        citrate_nd_ratio_max = max_citrate / nd_target if nd_target > 0 else 0

        # Phosphate limits based on citrate protection:
        # - Citrate/Nd = 10:1 → max PO₄ ~40 mM
        # - Citrate/Nd = 15:1 → max PO₄ ~50 mM
        # - Citrate/Nd = 20:1 → max PO₄ ~60 mM
        # Empirical formula: max_PO₄ = 30 + (citrate/Nd ratio - 10) × 3
        max_phosphate_min = max(15, 30 + (citrate_nd_ratio_min - 10) * 3)
        max_phosphate_max = max(15, 30 + (citrate_nd_ratio_max - 10) * 3)

        # Use conservative (lower) estimate
        max_phosphate = max_phosphate_min

        return {
            "max_phosphate": max_phosphate,
            "citrate_range": citrate_range,
            "rationale": (
                f"For {nd_target:.1f} µM Nd with {min_citrate:.1f}-{max_citrate:.1f} µM citrate:\n"
                f"- Maximum safe phosphate: {max_phosphate:.1f} mM\n"
                f"- Based on citrate/Nd ratio: {citrate_nd_ratio_min:.1f}-{citrate_nd_ratio_max:.1f}:1\n"
                f"- Higher citrate protection allows up to {max_phosphate_max:.1f} mM phosphate"
            ),
        }
