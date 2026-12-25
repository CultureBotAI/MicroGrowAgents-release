"""
Competitive Interaction Validator.

Validates media formulations against biochemical constraints to prevent errors like:
- Calcium-lanthanide competition (v7/v10 hallucination)
- Chelator over-saturation
- Pathway-incompatible ingredients

This validator implements Layer 1 (generation-time constraints) and Layer 2
(post-generation validation) of the biochemical hallucination prevention system.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import yaml


@dataclass
class ValidationResult:
    """
    Result of a validation check.

    Attributes
    ----------
    passed : bool
        Whether validation passed
    severity : str
        Severity level: INFO, WARNING, CRITICAL
    message : str
        Human-readable explanation
    violations : List[Dict]
        List of specific violations found
    warnings : List[str]
        Non-critical warnings
    action : str
        Recommended action: ACCEPT, WARN, REJECT
    alternative : Optional[str]
        Suggested alternative if rejected

    Examples
    --------
    >>> result = ValidationResult(
    ...     passed=False,
    ...     severity="CRITICAL",
    ...     message="Calcium competes with lanthanides",
    ...     violations=[{"type": "competitive_interaction", "ingredient": "CaCl2"}],
    ...     warnings=[],
    ...     action="REJECT",
    ...     alternative="Remove calcium or reduce to <10 µM"
    ... )
    >>> result.passed
    False
    >>> result.action
    'REJECT'
    """

    passed: bool
    severity: str
    message: str
    violations: List[Dict] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    action: str = "ACCEPT"
    alternative: Optional[str] = None


class CompetitiveInteractionValidator:
    """
    Validator for competitive metal interactions and biochemical constraints.

    This validator checks:
    1. Metal competition (Ca vs Ln, Fe vs Zn, etc.)
    2. Pathway exclusions (XoxF requires Ln, not Ca)
    3. Chelation balance (citrate + Ln, EDTA + Fe)
    4. Precipitation risks

    Examples
    --------
    >>> validator = CompetitiveInteractionValidator()
    >>> ingredients = [
    ...     {"ingredient_name": "Calcium chloride", "concentration": 50, "unit": "µM"},
    ...     {"ingredient_name": "Neodymium chloride", "concentration": 5, "unit": "µM"}
    ... ]
    >>> result = validator.validate_metal_competition(
    ...     ingredients=ingredients,
    ...     experimental_goal="lanthanide depletion",
    ...     organism="SAMN31331780"
    ... )
    >>> result.passed
    False
    >>> result.action
    'REJECT'
    """

    def __init__(self, constraints_file: Optional[Path] = None):
        """
        Initialize validator with biochemical constraints.

        Parameters
        ----------
        constraints_file : Optional[Path]
            Path to YAML constraints file. If None, uses default location.
        """
        if constraints_file is None:
            # Default location
            package_dir = Path(__file__).parent.parent
            constraints_file = package_dir / "knowledge" / "biochemical_constraints.yaml"

        self.constraints = self._load_constraints(constraints_file)

    def _load_constraints(self, filepath: Path) -> Dict[str, Any]:
        """
        Load biochemical constraints from YAML file.

        Parameters
        ----------
        filepath : Path
            Path to constraints YAML file

        Returns
        -------
        Dict[str, Any]
            Parsed constraints dictionary

        Examples
        --------
        >>> validator = CompetitiveInteractionValidator()
        >>> "competitive_interactions" in validator.constraints
        True
        >>> "calcium_lanthanide" in validator.constraints["competitive_interactions"]
        True
        """
        with open(filepath) as f:
            return yaml.safe_load(f)

    def validate_metal_competition(
        self,
        ingredients: List[Dict],
        experimental_goal: str,
        organism: str,
    ) -> ValidationResult:
        """
        Check for competitive metal interactions.

        This is the primary method for preventing the v7/v10 calcium hallucination.

        Parameters
        ----------
        ingredients : List[Dict]
            List of ingredient dictionaries with keys:
            - ingredient_name: str
            - concentration: float
            - unit: str
        experimental_goal : str
            Description of experimental objectives
        organism : str
            Organism identifier or name

        Returns
        -------
        ValidationResult
            Validation result with passed/failed status and details

        Examples
        --------
        >>> validator = CompetitiveInteractionValidator()
        >>> ingredients = [
        ...     {"ingredient_name": "Calcium chloride", "concentration": 100, "unit": "µM"}
        ... ]
        >>> result = validator.validate_metal_competition(
        ...     ingredients=ingredients,
        ...     experimental_goal="lanthanide depletion",
        ...     organism="SAMN31331780"
        ... )
        >>> result.passed
        False
        >>> "competes with lanthanides" in result.message.lower()
        True
        """
        violations = []
        warnings = []

        # Check calcium-lanthanide competition
        ca_ln_result = self._check_calcium_lanthanide_conflict(
            ingredients, experimental_goal, organism
        )
        if ca_ln_result["violation"]:
            violations.append(ca_ln_result)

        # Check iron-zinc competition
        fe_zn_result = self._check_iron_zinc_competition(ingredients)
        if fe_zn_result.get("warning"):
            warnings.append(fe_zn_result["message"])

        # Check pathway exclusions
        pathway_result = self.validate_pathway_exclusions(
            ingredients, organism, experimental_goal
        )
        if not pathway_result.passed:
            violations.extend(pathway_result.violations)

        # Aggregate results
        if violations:
            # Find most severe violation
            critical = [v for v in violations if v.get("severity") == "CRITICAL"]
            most_severe = critical[0] if critical else violations[0]

            return ValidationResult(
                passed=False,
                severity=most_severe.get("severity", "WARNING"),
                message=most_severe.get("message", "Validation failed"),
                violations=violations,
                warnings=warnings,
                action=most_severe.get("action", "REJECT"),
                alternative=most_severe.get("alternative"),
            )

        # All checks passed
        return ValidationResult(
            passed=True,
            severity="INFO",
            message="No competitive interaction violations detected",
            violations=[],
            warnings=warnings,
            action="ACCEPT",
            alternative=None,
        )

    def _check_calcium_lanthanide_conflict(
        self,
        ingredients: List[Dict],
        experimental_goal: str,
        organism: str,
    ) -> Dict:
        """
        Check for calcium-lanthanide competition.

        This is the specific check that prevents the v7/v10 error.

        Parameters
        ----------
        ingredients : List[Dict]
            Ingredient list
        experimental_goal : str
            Experimental objectives
        organism : str
            Organism identifier

        Returns
        -------
        Dict
            Violation details or empty dict if no violation

        Examples
        --------
        >>> validator = CompetitiveInteractionValidator()
        >>> ingredients = [
        ...     {"ingredient_name": "Calcium chloride", "concentration": 50, "unit": "µM"},
        ...     {"ingredient_name": "Neodymium chloride", "concentration": 5, "unit": "µM"}
        ... ]
        >>> result = validator._check_calcium_lanthanide_conflict(
        ...     ingredients, "lanthanide depletion", "SAMN31331780"
        ... )
        >>> result["violation"]
        True
        >>> result["severity"]
        'CRITICAL'
        """
        # Extract calcium concentration
        calcium_conc = self._get_metal_concentration(ingredients, ["calcium", "CaCl2"])

        if calcium_conc is None:
            return {"violation": False}

        # Check if lanthanides are present
        lanthanide_present = self._has_lanthanides(ingredients)

        # Check if organism has XoxF genes
        organism_data = self.constraints.get("organism_pathway_mapping", {}).get(
            organism, {}
        )
        has_xoxf = organism_data.get("has_xoxF_genes", False)

        # Check if experimental goal mentions lanthanides or XoxF
        goal_lower = experimental_goal.lower()
        goal_mentions_lanthanides = any(
            keyword in goal_lower
            for keyword in ["lanthanide", "xoxf", "nd", "neodymium", "la", "lanthanum"]
        )

        # Apply rule
        constraint = self.constraints["competitive_interactions"]["calcium_lanthanide"]
        threshold = constraint["threshold"]["max_calcium_with_lanthanides"]

        if (lanthanide_present or has_xoxf or goal_mentions_lanthanides) and calcium_conc > threshold:
            return {
                "violation": True,
                "type": "competitive_interaction",
                "interaction": "calcium_lanthanide",
                "severity": "CRITICAL",
                "ingredient_name": "Calcium",
                "concentration": calcium_conc,
                "unit": "µM",
                "threshold": threshold,
                "message": (
                    f"Ca²⁺ concentration ({calcium_conc} µM) exceeds {threshold} µM limit. "
                    f"High calcium competes with lanthanides for XoxF binding sites "
                    f"and suppresses XoxF expression. "
                    f"See {constraint['references'][0]}"
                ),
                "action": "REJECT",
                "alternative": constraint.get("alternative"),
                "mechanism": constraint["mechanism"],
            }

        return {"violation": False}

    def _check_iron_zinc_competition(self, ingredients: List[Dict]) -> Dict:
        """
        Check for iron-zinc competition.

        Parameters
        ----------
        ingredients : List[Dict]
            Ingredient list

        Returns
        -------
        Dict
            Warning details or empty dict

        Examples
        --------
        >>> validator = CompetitiveInteractionValidator()
        >>> ingredients = [
        ...     {"ingredient_name": "Ferrous sulfate", "concentration": 100, "unit": "µM"},
        ...     {"ingredient_name": "Zinc sulfate", "concentration": 0.5, "unit": "µM"}
        ... ]
        >>> result = validator._check_iron_zinc_competition(ingredients)
        >>> result.get("warning")
        True
        """
        fe_conc = self._get_metal_concentration(ingredients, ["iron", "Fe", "ferrous"])
        zn_conc = self._get_metal_concentration(ingredients, ["zinc", "Zn"])

        if fe_conc is None or zn_conc is None:
            return {}

        constraint = self.constraints["competitive_interactions"]["iron_zinc"]
        max_ratio = constraint["threshold"]["max_fe_zn_ratio"]

        if fe_conc > 50 and zn_conc < 1:
            ratio = fe_conc / zn_conc if zn_conc > 0 else float("inf")
            return {
                "warning": True,
                "type": "competitive_interaction",
                "interaction": "iron_zinc",
                "severity": "WARNING",
                "message": (
                    f"High Fe:Zn ratio ({ratio:.1f}:1). "
                    f"Iron and zinc compete for transporters. "
                    f"Consider increasing zinc to maintain ratio < {max_ratio}:1"
                ),
            }

        return {}

    def validate_pathway_exclusions(
        self,
        ingredients: List[Dict],
        organism: str,
        experimental_goal: str,
    ) -> ValidationResult:
        """
        Check if ingredients violate pathway exclusions.

        NOTE: For calcium, this only flags concentrations > 10 µM.
        Trace amounts are handled by _check_calcium_lanthanide_conflict.

        Parameters
        ----------
        ingredients : List[Dict]
            Ingredient list
        organism : str
            Organism identifier
        experimental_goal : str
            Experimental objectives

        Returns
        -------
        ValidationResult
            Validation result

        Examples
        --------
        >>> validator = CompetitiveInteractionValidator()
        >>> ingredients = [
        ...     {"ingredient_name": "Calcium chloride", "concentration": 100, "unit": "µM"}
        ... ]
        >>> result = validator.validate_pathway_exclusions(
        ...     ingredients, "SAMN31331780", "XoxF activation"
        ... )
        >>> result.passed
        False
        """
        violations = []
        pathway_exclusions = self.constraints.get("pathway_exclusions", {})

        # Check XoxF pathway (lanthanide-dependent)
        xoxf_exclusion = pathway_exclusions.get("xoxF_lanthanide_dependent", {})
        if self._should_enforce_pathway_exclusion(xoxf_exclusion, organism, experimental_goal):
            excluded = xoxf_exclusion.get("exclude", [])
            for ingredient in ingredients:
                if self._ingredient_matches_exclusion(ingredient, excluded):
                    # Special handling for calcium: allow trace amounts (<10 µM)
                    if "calcium" in ingredient["ingredient_name"].lower():
                        conc = self._get_metal_concentration([ingredient], ["calcium"])
                        if conc and conc < 10:
                            # Allow trace amounts, skip violation
                            continue

                    violations.append({
                        "type": "pathway_exclusion",
                        "pathway": "xoxF_lanthanide_dependent",
                        "ingredient_name": ingredient["ingredient_name"],
                        "severity": xoxf_exclusion.get("severity", "CRITICAL"),
                        "message": (
                            f"{ingredient['ingredient_name']} is excluded for XoxF pathway. "
                            f"Reason: {xoxf_exclusion.get('reason')}"
                        ),
                        "action": "REJECT",
                    })

        # Check MxaF pathway (calcium-dependent)
        mxaf_exclusion = pathway_exclusions.get("mxaF_calcium_dependent", {})
        if self._should_enforce_pathway_exclusion(mxaf_exclusion, organism, experimental_goal):
            excluded = mxaf_exclusion.get("exclude", [])
            for ingredient in ingredients:
                if self._ingredient_matches_exclusion(ingredient, excluded):
                    violations.append({
                        "type": "pathway_exclusion",
                        "pathway": "mxaF_calcium_dependent",
                        "ingredient_name": ingredient["ingredient_name"],
                        "severity": mxaf_exclusion.get("severity", "WARNING"),
                        "message": (
                            f"{ingredient['ingredient_name']} is excluded for MxaF pathway. "
                            f"Reason: {mxaf_exclusion.get('reason')}"
                        ),
                        "action": "WARN",
                    })

        if violations:
            return ValidationResult(
                passed=False,
                severity=violations[0].get("severity", "WARNING"),
                message=violations[0].get("message", "Pathway exclusion violated"),
                violations=violations,
                warnings=[],
                action=violations[0].get("action", "REJECT"),
                alternative=None,
            )

        return ValidationResult(
            passed=True,
            severity="INFO",
            message="No pathway exclusions violated",
            violations=[],
            warnings=[],
            action="ACCEPT",
            alternative=None,
        )

    def validate_chelation_balance(
        self,
        chelators: List[Tuple[str, float]],
        metals: List[Tuple[str, float]],
    ) -> ValidationResult:
        """
        Check stoichiometric chelation balance.

        Parameters
        ----------
        chelators : List[Tuple[str, float]]
            List of (chelator_name, concentration_mM) tuples
        metals : List[Tuple[str, float]]
            List of (metal_name, concentration_mM) tuples

        Returns
        -------
        ValidationResult
            Validation result

        Examples
        --------
        >>> validator = CompetitiveInteractionValidator()
        >>> chelators = [("Sodium citrate", 10.0)]
        >>> metals = [("Neodymium", 0.005)]
        >>> result = validator.validate_chelation_balance(chelators, metals)
        >>> result.passed
        False
        """
        violations = []
        warnings: list = []

        # Check citrate-lanthanide
        citrate_conc = next((c[1] for c in chelators if "citrate" in c[0].lower()), None)
        lanthanide_conc = next(
            (m[1] for m in metals if m[0].lower() in ["neodymium", "lanthanum", "cerium", "praseodymium"]),
            None
        )

        if citrate_conc and lanthanide_conc:
            threshold = self.constraints["chelation_thresholds"]["citrate_lanthanide"]
            max_citrate = threshold["max_citrate_with_lanthanides"]

            if citrate_conc > max_citrate:
                violations.append({
                    "type": "over_chelation",
                    "chelator": "citrate",
                    "metal": "lanthanide",
                    "severity": threshold["severity"],
                    "message": (
                        f"Citrate concentration ({citrate_conc} mM) exceeds {max_citrate} mM limit "
                        f"with lanthanides present. High citrate chelates Ln³⁺ reducing bioavailability."
                    ),
                })

        if violations:
            return ValidationResult(
                passed=False,
                severity=violations[0].get("severity", "WARNING"),
                message=str(violations[0].get("message") or "Validation failed"),
                violations=violations,
                warnings=warnings,
                action="WARN",
                alternative="Reduce citrate to <5 mM or use non-chelating carbon source",
            )

        return ValidationResult(
            passed=True,
            severity="INFO",
            message="Chelation balance is acceptable",
            violations=[],
            warnings=warnings,
            action="ACCEPT",
            alternative=None,
        )

    def _get_metal_concentration(
        self, ingredients: List[Dict], keywords: List[str]
    ) -> Optional[float]:
        """
        Extract metal concentration from ingredients list.

        Converts all concentrations to µM for consistency.

        Parameters
        ----------
        ingredients : List[Dict]
            Ingredient list
        keywords : List[str]
            Keywords to search for in ingredient names

        Returns
        -------
        Optional[float]
            Concentration in µM, or None if not found

        Examples
        --------
        >>> validator = CompetitiveInteractionValidator()
        >>> ingredients = [
        ...     {"ingredient_name": "Calcium chloride", "concentration": 1, "unit": "mM"}
        ... ]
        >>> validator._get_metal_concentration(ingredients, ["calcium"])
        1000
        """
        for ingredient in ingredients:
            name = ingredient.get("ingredient_name", "").lower()
            if any(keyword.lower() in name for keyword in keywords):
                conc = ingredient.get("concentration", 0)
                unit = ingredient.get("unit", "µM")

                # Convert to µM
                if unit == "mM":
                    return conc * 1000
                elif unit == "µM" or unit == "uM":
                    return conc
                elif unit == "M":
                    return conc * 1_000_000
                else:
                    return conc  # Assume µM

        return None

    def _has_lanthanides(self, ingredients: List[Dict]) -> bool:
        """
        Check if lanthanides are present in ingredients.

        Parameters
        ----------
        ingredients : List[Dict]
            Ingredient list

        Returns
        -------
        bool
            True if lanthanides found

        Examples
        --------
        >>> validator = CompetitiveInteractionValidator()
        >>> ingredients = [
        ...     {"ingredient_name": "Neodymium chloride", "concentration": 5, "unit": "µM"}
        ... ]
        >>> validator._has_lanthanides(ingredients)
        True
        """
        lanthanide_keywords = ["neodymium", "lanthanum", "cerium", "praseodymium", "Nd", "La", "Ce", "Pr"]
        for ingredient in ingredients:
            name = ingredient.get("ingredient_name", "").lower()
            if any(keyword.lower() in name for keyword in lanthanide_keywords):
                return True
        return False

    def _should_enforce_pathway_exclusion(
        self, exclusion: Dict, organism: str, experimental_goal: str
    ) -> bool:
        """
        Check if pathway exclusion should be enforced.

        Parameters
        ----------
        exclusion : Dict
            Pathway exclusion rule
        organism : str
            Organism identifier
        experimental_goal : str
            Experimental objectives

        Returns
        -------
        bool
            True if exclusion should be enforced

        Examples
        --------
        >>> validator = CompetitiveInteractionValidator()
        >>> exclusion = {
        ...     "enforce_when": {
        ...         "organism_has_xoxF_genes": True,
        ...         "experimental_goals": ["lanthanide depletion"]
        ...     }
        ... }
        >>> validator._should_enforce_pathway_exclusion(
        ...     exclusion, "SAMN31331780", "lanthanide depletion"
        ... )
        True
        """
        enforce_when = exclusion.get("enforce_when", {})

        # Check organism
        organism_data = self.constraints.get("organism_pathway_mapping", {}).get(organism, {})

        if enforce_when.get("organism_has_xoxF_genes"):
            if not organism_data.get("has_xoxF_genes"):
                return False

        if enforce_when.get("organism_lacks_xoxF_genes"):
            if organism_data.get("has_xoxF_genes"):
                return False

        # Check experimental goal
        goal_keywords = enforce_when.get("experimental_goals", [])
        if goal_keywords:
            goal_lower = experimental_goal.lower()
            if not any(keyword.lower() in goal_lower for keyword in goal_keywords):
                return False

        return True

    def _ingredient_matches_exclusion(
        self, ingredient: Dict, excluded_list: List[str]
    ) -> bool:
        """
        Check if ingredient matches any excluded name.

        Parameters
        ----------
        ingredient : Dict
            Ingredient dictionary
        excluded_list : List[str]
            List of excluded ingredient names

        Returns
        -------
        bool
            True if ingredient matches

        Examples
        --------
        >>> validator = CompetitiveInteractionValidator()
        >>> ingredient = {"ingredient_name": "Calcium chloride"}
        >>> excluded = ["CaCl2", "Calcium chloride"]
        >>> validator._ingredient_matches_exclusion(ingredient, excluded)
        True
        """
        name = ingredient.get("ingredient_name", "").lower()
        return any(excluded.lower() in name or name in excluded.lower() for excluded in excluded_list)
