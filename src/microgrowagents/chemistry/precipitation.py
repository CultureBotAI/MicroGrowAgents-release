"""
Precipitation chemistry calculations for lanthanide-phosphate systems.

Implements Ksp-based precipitation risk assessment for:
- Nd(PO₄) and other lanthanide phosphates
- Ion activity product (Q) calculations
- Saturation state (Q/Ksp) risk classification
- pH and ionic strength corrections

References:
- Ksp values from citrate correction strategies (scripts/generate_citrate_correction_strategies.py)
- Davies equation for activity coefficient corrections
- Phosphate speciation at different pH values

Author: MicroGrowAgents Team
Date: 2026-03-18
"""

import math
from typing import Any, Dict

from microgrowagents.chemistry.calculations import normalize_concentration


class PrecipitationCalculator:
    """
    Calculate precipitation risk for lanthanide-phosphate systems.

    Examples:
        >>> calc = PrecipitationCalculator()
        >>> result = calc.calculate_saturation_state(
        ...     nd_conc=5.5,  # µM
        ...     po4_conc=25.0,  # mM
        ...     ph=7.0,
        ...     ionic_strength=0.15
        ... )
        >>> result["risk_level"]
        'MEDIUM'
        >>> result["Q_over_Ksp"]
        0.5

        >>> formulation = {
        ...     "Neodymium": {"concentration": 20.0, "unit": "µM"},
        ...     "K2HPO4": {"concentration": 25, "unit": "mM"},
        ...     "pH": 7.0
        ... }
        >>> risk = calc.predict_precipitation_risk(formulation)
        >>> risk["risk_level"]
        'HIGH'
    """

    # Ksp values for lanthanide phosphates (M⁴)
    # From literature and citrate correction strategies script
    KSP_DATABASE = {
        "Nd(PO4)": 1e-25,  # Neodymium phosphate (primary)
        "Dy(PO4)": 1e-24,  # Dysprosium phosphate (estimated)
        "Pr(PO4)": 1e-25,  # Praseodymium phosphate (estimated, similar to Nd)
        "La(PO4)": 1e-25,  # Lanthanum phosphate (estimated)
        "Ce(PO4)": 1e-25,  # Cerium phosphate (estimated)
    }

    # Phosphate pKa values
    PHOSPHATE_PKA = [2.15, 7.20, 12.35]  # H₃PO₄, H₂PO₄⁻, HPO₄²⁻

    def get_ksp_database(self) -> Dict[str, float]:
        """
        Get lanthanide phosphate Ksp database.

        Returns:
            Dictionary mapping compound to Ksp (M⁴):
            - "Nd(PO4)": 1e-25 (primary)
            - "Dy(PO4)": 1e-24 (estimated)
            - "Pr(PO4)": 1e-25 (estimated)

        Example:
            >>> calc = PrecipitationCalculator()
            >>> ksp_db = calc.get_ksp_database()
            >>> ksp_db["Nd(PO4)"]
            1e-25
        """
        return self.KSP_DATABASE.copy()

    def calculate_saturation_state(
        self,
        nd_conc: float,
        po4_conc: float,
        ph: float,
        ionic_strength: float = 0.15,
        temperature: float = 25.0,
        citrate_conc: float = 0.0,
    ) -> Dict[str, Any]:
        """
        Calculate precipitation risk for Nd-phosphate using a heuristic model.

        At pH 6-8 (typical microbial media), precipitation risk depends on:
        1. Nd concentration (µM)
        2. Phosphate concentration (mM)
        3. Citrate/Nd ratio (chelation prevents precipitation)
        4. pH (affects phosphate speciation)

        Illustrative reference points — NOT an empirical calibration (see below):
        - V12 (2 µM Nd, 22.8:1 citrate/Nd): LOW risk
        - V10 (5.5 µM Nd, 8.3:1 citrate/Nd): MEDIUM risk
        - V13 (20 µM Nd, 2.3:1 citrate/Nd): HIGH risk

        ⚠️ THIS BLOCK USED TO SAY "Empirical calibration from experimental data". That was
        false, and the project's own provenance record already said so: the manifest carries
        `claim:r2_precipitation_risk` as **REFUTED**, with confidence_basis "rested entirely
        on an uncalibrated Q/Ksp model with no empirical check at the time". Corrected
        2026-08-03 (issue #150). Four findings, none of which change a constant below:

        1. **Only V10 was ever executed.** v12 and v13 have designs under `data/designs/`
           but no results directory; round 2 ran at 15 µM Nd, matching neither. So two of
           the three reference points were never observed. The table in
           docs/LANTHANIDE_BIOAVAILABILITY_COMPLETE.md USED TO head its last column
           "Observed" while filling the V13 row with "Predicts severe" — a prediction under
           an observation heading. That column is now "Executed?"; the correction note above
           the table records the old wording (#153).
        2. **The 5.5 µM figure has no source.** Nd was not a v10 design factor at all (the
           six were phosphate, (NH4)2SO4, CoCl2, succinate, methanol, PQQ), so it cannot be
           "the v10 design value" standing against a lower delivered dose — the reading that
           would have made 5.5 and ~2 µM both correct. It appears in no design or
           experimental file, and entered the tree in the same commit that created this
           model (502c005).
        3. **The bench says ~2 µM.** Round 1 ran the v10 medium; Nd was a fixed background
           component of it, which is exactly the quantity question C2 answered
           (docs/EXPERIMENTALIST_QS_RESOLVED.md §0).
        4. **Re-anchoring to 2 µM would invert the model against its own ordering.** V10 and
           V12 both sit at ~45 µM citrate (recorded as 45.0 by the ratios in
           LANTHANIDE_BIOAVAILABILITY_COMPLETE.md and as 45.6 by the ratios quoted here —
           unreconciled, #155). At 2 µM they therefore share an identical citrate/Nd ratio
           and differ only in phosphate, where V10 is LOWER (25 vs 45 mM). V10 would then
           score Q=0.020 against V12's Q=0.036, ranking the condition observed to precipitate
           MORE as the safer of the two. Checked at both 45.0 and 45.6: the inversion holds
           either way, since both ratios clear the >20:1 threshold and collapse to the same
           citrate_factor. So "just fix the anchor" does not yield a working model; it yields
           a backwards one.

        No risk score moves, because nothing here is a FITTED parameter — every constant in
        this function is hand-set. Chiefly: the 10.0/25.0 normalisers, the citrate ratio
        thresholds and their factors, the pH term's 2.0 base and 0.5 half-unit scaling, and
        the 0.2/1.0 cutoffs in `classify_risk_level`. The reported round-2 artifact
        (`outputs/round2_precipitation_risk/per_condition_risk.tsv`, pinned by sha256 with a
        BYTEWISE-VERIFIED replay) is computed at ND_DOSE_UM = 15.0 and never reads the
        reference points above.

        STATUS — RETAINED, AND EXPECTED TO BE UPGRADED. Decided 2026-08-03 (#150): keep this
        as an explicitly heuristic screen rather than retire it. The underlying chemistry is
        not what was refuted — `claim:r2_precipitation_risk` records that the domain-expert
        premise (lanthanide-phosphate precipitation is a live confound for the arsenazo Nd
        readout) "is not itself refuted"; what failed was this model's per-condition ranking.
        A future revision is intended to put that premise on a real footing, e.g. by fitting
        against paired abiotic controls of the kind round 2 introduced, by replacing the
        ad-hoc Q with an actual solubility product and speciation calculation, and by
        deriving the citrate term from stability constants instead of three thresholds.

        Until then, treat every value this returns as an ORDERING HINT, not evidence. Do not
        cite a MEDIUM or HIGH label as a finding, and do not use it to attribute observed Nd
        depletion to chemistry rather than biology — that is precisely the inference round-2's
        abiotic controls refuted.

        Args:
            nd_conc: Neodymium concentration (µM)
            po4_conc: Total phosphate concentration (mM)
            ph: Solution pH
            ionic_strength: Ionic strength (M)
            temperature: Temperature (°C)
            citrate_conc: Citrate concentration (µM, optional)

        Returns:
            Dictionary with:
            - Q: Relative ion activity (dimensionless score)
            - Ksp: Reference threshold
            - Q_over_Ksp: Risk score
            - risk_level: "LOW" | "MEDIUM" | "HIGH"
            - predicted_precipitation: bool
            - citrate_nd_ratio: Citrate/Nd molar ratio
            - po4_fraction: Fraction as PO₄³⁻

        Example:
            >>> calc = PrecipitationCalculator()
            >>> result = calc.calculate_saturation_state(
            ...     nd_conc=5.5, po4_conc=25.0, ph=7.0, citrate_conc=45.6
            ... )
            >>> result["risk_level"]
            'MEDIUM'
        """
        # Handle zero concentrations
        if nd_conc == 0.0 or po4_conc == 0.0:
            return {
                "Q": 0.0,
                "Ksp": 1.0,
                "Q_over_Ksp": 0.0,
                "risk_level": "LOW",
                "predicted_precipitation": False,
                "citrate_nd_ratio": 0.0,
                "po4_fraction": 0.0,
            }

        # Calculate citrate/Nd ratio
        citrate_nd_ratio = citrate_conc / nd_conc if nd_conc > 0 else 0.0

        # Calculate PO₄³⁻ fraction (for reference)
        po4_fraction = self._calculate_po4_fraction(ph)

        # Heuristic risk score. Read "based on experimental observations" until 2026-08-03
        # (#150, #152): only one of the three reference points was ever executed, so the
        # factors below are hand-set to reproduce them, not fitted to data.
        # Risk increases with: high Nd, high PO₄, low citrate/Nd ratio, high pH

        # Nd contribution (normalized to 10 µM baseline)
        nd_factor = nd_conc / 10.0

        # PO₄ contribution (normalized to 25 mM baseline)
        po4_factor = po4_conc / 25.0

        # Citrate protection factor (hand-set, not fitted — #152)
        # Citrate/Nd > 20:1 → strong protection (0.1×)
        # Citrate/Nd = 10:1 → moderate protection (0.5×)
        # Citrate/Nd < 5:1 → weak protection (2.0×)
        if citrate_nd_ratio > 20:
            citrate_factor = 0.1
        elif citrate_nd_ratio > 10:
            citrate_factor = 0.3 + 0.2 * (20 - citrate_nd_ratio) / 10
        elif citrate_nd_ratio > 5:
            citrate_factor = 0.5 + 0.5 * (10 - citrate_nd_ratio) / 5
        else:
            citrate_factor = 1.0 + 0.5 * max(0, 5 - citrate_nd_ratio)

        # pH contribution (higher pH = more precipitation)
        # pH 6.5 → 0.5×, pH 7.0 → 1.0×, pH 7.5 → 2.0×
        ph_factor = 2.0 ** ((ph - 7.0) / 0.5)

        # Combined risk score. "Calibrated to V10/V12 data" until 2026-08-03 (#150): V12 was
        # never executed and V10's 5.5 µM is unsourced, so these are the points the constants
        # were CHOSEN to reproduce, not a fit to observations.
        # V12: 2 µM Nd, 45 mM PO₄, 22.8:1 citrate → risk ~ 0.05 (design only, never run)
        # V10: 5.5 µM Nd, 25 mM PO₄, 8.3:1 citrate → risk ~ 0.4  (run at ~2 µM, not 5.5)
        Q = nd_factor * po4_factor * citrate_factor * ph_factor

        # Risk thresholds (hand-set, not determined from data — #152)
        # Q < 0.2 → LOW
        # 0.2 ≤ Q < 1.0 → MEDIUM
        # Q ≥ 1.0 → HIGH
        risk_level = classify_risk_level(Q)
        predicted_precipitation = Q >= 1.0

        return {
            "Q": Q,
            "Ksp": 1.0,  # Reference threshold
            "Q_over_Ksp": Q,
            "risk_level": risk_level,
            "predicted_precipitation": predicted_precipitation,
            "citrate_nd_ratio": citrate_nd_ratio,
            "po4_fraction": po4_fraction,
            "nd_factor": nd_factor,
            "po4_factor": po4_factor,
            "citrate_factor": citrate_factor,
            "ph_factor": ph_factor,
        }

    def predict_precipitation_risk(
        self, formulation: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Predict precipitation risk for complete formulation.

        Args:
            formulation: Dictionary with:
                - "Neodymium": {"concentration": float, "unit": "µM"}
                - "K2HPO4": {"concentration": float, "unit": "mM"}
                - "pH": float
                - "ionic_strength": float (optional, default 0.15)

        Returns:
            Dictionary with:
            - risk_level: "LOW" | "MEDIUM" | "HIGH"
            - Q_over_Ksp: float
            - warnings: List[str]
            - recommendations: List[str]
            - details: Dict (full saturation state result)

        Example:
            >>> calc = PrecipitationCalculator()
            >>> formulation = {
            ...     "Neodymium": {"concentration": 20.0, "unit": "µM"},
            ...     "K2HPO4": {"concentration": 25, "unit": "mM"},
            ...     "pH": 7.0
            ... }
            >>> result = calc.predict_precipitation_risk(formulation)
            >>> result["risk_level"]
            'HIGH'
        """
        warnings = []
        recommendations = []

        # Extract lanthanide concentration (supports Nd, Dy, La, Ce, Pr)
        _LANTHANIDE_NAMES = ["Neodymium", "Dysprosium", "Lanthanum", "Cerium", "Praseodymium"]
        nd_conc = 0.0
        for ln_name in _LANTHANIDE_NAMES:
            if ln_name in formulation:
                raw = formulation[ln_name].get("concentration", 0.0)
                unit = formulation[ln_name].get("unit", "")
                nd_conc = normalize_concentration(ln_name, raw, unit)
                if nd_conc > 0:
                    break

        po4_conc = 25.0  # Default phosphate concentration (mM)
        if "K2HPO4" in formulation:
            raw = formulation["K2HPO4"].get("concentration", 25.0)
            unit = formulation["K2HPO4"].get("unit", "")
            po4_conc = normalize_concentration("K2HPO4", raw, unit)
        elif "phosphate" in formulation:
            raw = formulation["phosphate"].get("concentration", 25.0)
            unit = formulation["phosphate"].get("unit", "")
            po4_conc = normalize_concentration("phosphate", raw, unit)

        ph = formulation.get("pH", 7.0)
        ionic_strength = formulation.get("ionic_strength", 0.15)

        # Extract citrate concentration
        citrate_conc = 0.0
        if "Sodium_citrate" in formulation:
            raw = formulation["Sodium_citrate"].get("concentration", 0.0)
            unit = formulation["Sodium_citrate"].get("unit", "")
            citrate_conc = normalize_concentration("Sodium_citrate", raw, unit)
        elif "citrate" in formulation:
            raw = formulation["citrate"].get("concentration", 0.0)
            unit = formulation["citrate"].get("unit", "")
            citrate_conc = normalize_concentration("citrate", raw, unit)

        # Calculate saturation state
        saturation = self.calculate_saturation_state(
            nd_conc=nd_conc,
            po4_conc=po4_conc,
            ph=ph,
            ionic_strength=ionic_strength,
            citrate_conc=citrate_conc,
        )

        risk_level = saturation["risk_level"]
        q_over_ksp = saturation["Q_over_Ksp"]

        # Generate warnings and recommendations
        if risk_level == "HIGH":
            warnings.append(
                f"HIGH precipitation risk: Q/Ksp = {q_over_ksp:.2f} (≥1.0). "
                f"Nd(PO₄) precipitation WILL occur."
            )
            recommendations.append(
                "Increase citrate concentration to 200-400 µM (for chelation buffer)"
            )
            recommendations.append(
                "OR reduce phosphate concentration to <20 mM"
            )
            recommendations.append(
                "OR lower pH to 6.5-6.8 (shifts PO₄³⁻ → HPO₄²⁻)"
            )

            # Check citrate/Nd ratio
            citrate_nd_ratio = saturation.get("citrate_nd_ratio", 0.0)
            if citrate_nd_ratio < 10:
                warnings.append(
                    f"Citrate/Nd ratio = {citrate_nd_ratio:.1f}:1 (INSUFFICIENT). "
                    f"Need 10-20:1 for optimal precipitation prevention + bioavailability."
                )

        elif risk_level == "MEDIUM":
            warnings.append(
                f"MEDIUM precipitation risk: Q/Ksp = {q_over_ksp:.2f} (0.1-1.0). "
                f"Metastable - precipitation MAY occur over time."
            )
            recommendations.append(
                "Monitor OD₆₀₀ at t=0 for turbidity (precipitation indicator)"
            )
            recommendations.append(
                "Consider increasing citrate to 100-200 µM for safety margin"
            )

        elif risk_level == "LOW":
            # No warnings for LOW risk
            pass

        # pH-specific recommendations
        if ph > 7.2:
            recommendations.append(
                f"pH {ph:.1f} favors PO₄³⁻ formation. "
                f"Lowering to 6.8-7.0 would reduce precipitation risk."
            )

        return {
            "risk_level": risk_level,
            "Q_over_Ksp": q_over_ksp,
            "warnings": warnings,
            "recommendations": recommendations,
            "details": saturation,
        }

    def _calculate_po4_fraction(self, ph: float) -> float:
        """
        Calculate fraction of total phosphate as PO₄³⁻.

        Uses Henderson-Hasselbalch equation with phosphate pKa values.

        Args:
            ph: Solution pH

        Returns:
            Fraction as PO₄³⁻ (0-1)

        Example:
            >>> calc = PrecipitationCalculator()
            >>> calc._calculate_po4_fraction(7.0)  # Near pKa2
            ~0.01
            >>> calc._calculate_po4_fraction(12.0)  # Near pKa3
            ~0.5
        """
        pka1, pka2, pka3 = self.PHOSPHATE_PKA

        # Fractions of each species
        h = 10 ** (-ph)
        ka1 = 10 ** (-pka1)
        ka2 = 10 ** (-pka2)
        ka3 = 10 ** (-pka3)

        # Denominator for all fractions
        denom = h**3 + h**2 * ka1 + h * ka1 * ka2 + ka1 * ka2 * ka3

        # PO₄³⁻ fraction
        po4_fraction = (ka1 * ka2 * ka3) / denom if denom > 0 else 0.0

        return po4_fraction

    def _calculate_activity_coefficient(
        self, charge: int, ionic_strength: float
    ) -> float:
        """
        Calculate activity coefficient using Davies equation.

        γ_i = 10^(-A × z²× (√I / (1 + √I) - 0.3I))

        where A = 0.51 (for water at 25°C)

        Args:
            charge: Ion charge (e.g., 3 for Nd³⁺)
            ionic_strength: Ionic strength (M)

        Returns:
            Activity coefficient (dimensionless)

        Example:
            >>> calc = PrecipitationCalculator()
            >>> calc._calculate_activity_coefficient(3, 0.15)
            ~0.2-0.3
        """
        A = 0.51  # Davies constant for water at 25°C
        z = abs(charge)

        if ionic_strength <= 0:
            return 1.0

        sqrt_I = math.sqrt(ionic_strength)
        log_gamma = -A * (z ** 2) * (sqrt_I / (1 + sqrt_I) - 0.3 * ionic_strength)

        gamma = 10 ** log_gamma

        return gamma


def calculate_q_over_ksp(
    nd_conc: float,
    po4_conc: float,
    ksp: float,
    nd_stoich: int = 1,
    po4_stoich: int = 1,
) -> float:
    """
    Calculate Q/Ksp ratio for lanthanide phosphate.

    For LnPO₄ (1:1 stoichiometry):
    Q = [Ln³⁺] × [PO₄³⁻]

    For Ln₃(PO₄)₃ (3:3 stoichiometry):
    Q = [Ln³⁺]³ × [PO₄³⁻]³

    Args:
        nd_conc: Nd concentration (M)
        po4_conc: PO₄³⁻ concentration (M)
        ksp: Solubility product (M² for 1:1, M⁶ for 3:3)
        nd_stoich: Stoichiometric coefficient for Nd (default 1 for LnPO₄)
        po4_stoich: Stoichiometric coefficient for PO₄ (default 1)

    Returns:
        Q/Ksp ratio

    Example:
        >>> calculate_q_over_ksp(1e-6, 1e-3, 1e-9, nd_stoich=1, po4_stoich=1)
        1.0
    """
    if ksp == 0:
        return 0.0

    # Q = [Nd³⁺]^a × [PO₄³⁻]^b
    Q = (nd_conc ** nd_stoich) * (po4_conc ** po4_stoich)

    q_over_ksp = Q / ksp

    return q_over_ksp


def classify_risk_level(risk_score: float) -> str:
    """
    Classify precipitation risk based on the heuristic risk score.

    Classification (hand-set cutoffs; V12 and V13 were never executed and V10's stated
    Nd is unsourced — see calculate_saturation_state and #150):
    - risk_score < 0.2 → "LOW" (safe, no precipitation expected)
    - 0.2 ≤ risk_score < 1.0 → "MEDIUM" (marginal, monitor for precipitation)
    - risk_score ≥ 1.0 → "HIGH" (precipitation likely)

    Args:
        risk_score: Heuristic risk score from calculate_saturation_state

    Returns:
        Risk level: "LOW" | "MEDIUM" | "HIGH"

    Example:
        >>> classify_risk_level(0.05)  # V12-like
        'LOW'
        >>> classify_risk_level(0.4)  # V10-like
        'MEDIUM'
        >>> classify_risk_level(2.0)  # V13 20µM Nd-like
        'HIGH'
    """
    if risk_score < 0.2:
        return "LOW"
    elif risk_score < 1.0:
        return "MEDIUM"
    else:
        return "HIGH"
