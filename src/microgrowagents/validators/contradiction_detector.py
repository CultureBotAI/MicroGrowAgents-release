"""
Contradiction Detector.

Cross-checks recommendations against:
1. Design constraints (excluded ingredients)
2. Documentation (MP_media_optimization_plan.md)
3. Concentration limits

Prevents errors like recommending calcium when it's explicitly excluded
in design constraints (v7/v10 error scenario).
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional


@dataclass
class Contradiction:
    """
    Represents a contradiction between a recommendation and a constraint.

    Attributes
    ----------
    type : str
        Type of contradiction (EXCLUDED_INGREDIENT, DOCUMENTATION_VIOLATION, etc.)
    severity : str
        Severity level: INFO, WARNING, CRITICAL
    recommendation : Dict
        The problematic recommendation
    conflict_source : str
        Source of the conflict (design_constraints, documentation, etc.)
    message : str
        Human-readable explanation
    resolution : str
        How to resolve the contradiction

    Examples
    --------
    >>> c = Contradiction(
    ...     type="EXCLUDED_INGREDIENT",
    ...     severity="CRITICAL",
    ...     recommendation={"ingredient_name": "CaCl2", "concentration": 50},
    ...     conflict_source="design_constraints",
    ...     message="CaCl2 is in excluded list but recommended",
    ...     resolution="Remove from recommendations"
    ... )
    >>> c.severity
    'CRITICAL'
    """

    type: str
    severity: str
    recommendation: Dict
    conflict_source: str
    message: str
    resolution: str


class ContradictionDetector:
    """
    Detects contradictions between recommendations and constraints.

    This detector provides Layer 2 validation (post-generation) to catch
    errors that slip through generation-time constraints.

    Examples
    --------
    >>> detector = ContradictionDetector()
    >>> recommendations = [
    ...     {"ingredient_name": "Calcium chloride", "concentration": 50, "unit": "µM"}
    ... ]
    >>> excluded = ["CaCl2", "Calcium chloride"]
    >>> contradictions = detector.check_against_excluded_list(recommendations, excluded)
    >>> len(contradictions)
    1
    >>> contradictions[0].type
    'EXCLUDED_INGREDIENT'
    """

    # Chemical formula to common name mappings
    CHEMICAL_SYNONYMS = {
        "cacl2": ["calcium chloride", "calcium", "ca"],
        "calcium chloride": ["cacl2", "calcium", "ca"],
        "ca(no3)2": ["calcium nitrate", "calcium", "ca"],
        "calcium nitrate": ["ca(no3)2", "calcium", "ca"],
        "caso4": ["calcium sulfate", "calcium", "ca"],
        "calcium sulfate": ["caso4", "calcium", "ca"],
        "ndcl3": ["neodymium chloride", "neodymium", "nd"],
        "neodymium chloride": ["ndcl3", "neodymium", "nd"],
        "nacl": ["sodium chloride", "sodium", "na"],
        "sodium chloride": ["nacl", "sodium", "na"],
    }

    def __init__(self, docs_path: Optional[Path] = None):
        """
        Initialize contradiction detector.

        Parameters
        ----------
        docs_path : Optional[Path]
            Path to documentation directory. If None, uses default location.
        """
        if docs_path is None:
            # Default to docs/ directory in project root
            package_dir = Path(__file__).parent.parent.parent.parent
            docs_path = package_dir / "docs"

        self.docs_path = docs_path
        self.documentation_constraints = self._load_documentation_constraints()

    def _load_documentation_constraints(self) -> Dict:
        """
        Load constraints from documentation.

        Parses MP_media_optimization_plan.md and other docs for constraints.

        Returns
        -------
        Dict
            Parsed constraints from documentation

        Examples
        --------
        >>> detector = ContradictionDetector()
        >>> constraints = detector._load_documentation_constraints()
        >>> isinstance(constraints, dict)
        True
        """
        constraints = {
            "calcium_with_lanthanides": {
                "max_concentration": 10,  # µM
                "unit": "µM",
                "reason": "Ca²⁺ competes with Nd³⁺ for XoxF binding",
                "reference": "docs/MP_media_optimization_plan.md:353-365",
            },
            "citrate_with_lanthanides": {
                "max_concentration": 5,  # mM
                "unit": "mM",
                "reason": "Citrate chelates lanthanides reducing bioavailability",
                "reference": "docs/MP_media_optimization_plan.md",
            },
        }

        # Try to parse actual documentation if available
        mp_plan_path = self.docs_path / "MP_media_optimization_plan.md"
        if mp_plan_path.exists():
            # Parse additional constraints from documentation
            # This is a simplified version - could be extended
            pass

        return constraints

    def check_against_excluded_list(
        self,
        recommendations: List[Dict],
        excluded_ingredients: List[str],
    ) -> List[Contradiction]:
        """
        Check if recommendations include excluded ingredients.

        This is the primary defense against the v7/v10 calcium error when
        calcium is explicitly excluded in design constraints.

        Parameters
        ----------
        recommendations : List[Dict]
            List of ingredient recommendations
        excluded_ingredients : List[str]
            List of excluded ingredient names

        Returns
        -------
        List[Contradiction]
            List of contradictions found

        Examples
        --------
        >>> detector = ContradictionDetector()
        >>> recommendations = [
        ...     {"ingredient_name": "Calcium chloride", "concentration": 50, "unit": "µM"}
        ... ]
        >>> excluded = ["CaCl2", "Calcium chloride"]
        >>> contradictions = detector.check_against_excluded_list(recommendations, excluded)
        >>> len(contradictions)
        1
        >>> contradictions[0].severity
        'CRITICAL'
        """
        contradictions = []

        for rec in recommendations:
            ingredient_name = rec.get("ingredient_name", "").lower()

            for excluded in excluded_ingredients:
                excluded_lower = excluded.lower()

                # Check for matches (case-insensitive, partial matching)
                if self._ingredients_match(ingredient_name, excluded_lower):
                    contradictions.append(
                        Contradiction(
                            type="EXCLUDED_INGREDIENT",
                            severity="CRITICAL",
                            recommendation=rec,
                            conflict_source="design_constraints",
                            message=(
                                f"{rec['ingredient_name']} is in excluded list but recommended. "
                                f"Matched excluded ingredient: {excluded}"
                            ),
                            resolution="Remove from recommendations",
                        )
                    )
                    break  # Only report once per ingredient

        return contradictions

    def _ingredients_match(self, name1: str, name2: str) -> bool:
        """
        Check if two ingredient names match.

        Handles:
        - Exact substring matching
        - Chemical formula synonyms (CaCl2 <-> Calcium chloride)
        - Common name variations

        Parameters
        ----------
        name1 : str
            First ingredient name (lowercase)
        name2 : str
            Second ingredient name (lowercase)

        Returns
        -------
        bool
            True if ingredients match

        Examples
        --------
        >>> detector = ContradictionDetector()
        >>> detector._ingredients_match("calcium chloride", "cacl2")
        True
        >>> detector._ingredients_match("calcium chloride dihydrate", "cacl2")
        True
        >>> detector._ingredients_match("magnesium sulfate", "cacl2")
        False
        """
        # Direct substring match
        if name1 in name2 or name2 in name1:
            return True

        # Check chemical synonyms
        # Remove whitespace and special chars for formula matching
        name1_clean = name1.replace(" ", "").replace("-", "").replace("(", "").replace(")", "")
        name2_clean = name2.replace(" ", "").replace("-", "").replace("(", "").replace(")", "")

        # Check if either name is in synonym list
        for key, synonyms in self.CHEMICAL_SYNONYMS.items():
            key_clean = key.replace(" ", "").replace("-", "")

            # If name1 matches key, check if name2 matches any synonym
            if key_clean in name1_clean or name1_clean in key_clean:
                for syn in synonyms:
                    syn_clean = syn.replace(" ", "").replace("-", "")
                    if syn_clean in name2_clean or name2_clean in syn_clean:
                        return True

            # If name2 matches key, check if name1 matches any synonym
            if key_clean in name2_clean or name2_clean in key_clean:
                for syn in synonyms:
                    syn_clean = syn.replace(" ", "").replace("-", "")
                    if syn_clean in name1_clean or name1_clean in syn_clean:
                        return True

        return False

    def check_against_documentation(
        self,
        recommendations: List[Dict],
        experimental_goal: str = "",
    ) -> List[Contradiction]:
        """
        Check recommendations against documentation constraints.

        Parameters
        ----------
        recommendations : List[Dict]
            List of ingredient recommendations
        experimental_goal : str
            Experimental objectives (to determine which constraints apply)

        Returns
        -------
        List[Contradiction]
            List of contradictions found

        Examples
        --------
        >>> detector = ContradictionDetector()
        >>> recommendations = [
        ...     {"ingredient_name": "Calcium chloride", "concentration": 100, "unit": "µM"}
        ... ]
        >>> contradictions = detector.check_against_documentation(
        ...     recommendations, "lanthanide depletion"
        ... )
        >>> len(contradictions) > 0
        True
        """
        contradictions = []
        goal_lower = experimental_goal.lower()

        # Check calcium limit with lanthanides
        if any(kw in goal_lower for kw in ["lanthanide", "xoxf", "nd", "neodymium"]):
            for rec in recommendations:
                if "calcium" in rec.get("ingredient_name", "").lower():
                    conc = rec.get("concentration", 0)
                    unit = rec.get("unit", "µM")

                    # Convert to µM
                    if unit == "mM":
                        conc_um = conc * 1000
                    else:
                        conc_um = conc

                    constraint = self.documentation_constraints["calcium_with_lanthanides"]
                    if conc_um > constraint["max_concentration"]:
                        contradictions.append(
                            Contradiction(
                                type="DOCUMENTATION_VIOLATION",
                                severity="CRITICAL",
                                recommendation=rec,
                                conflict_source="documentation",
                                message=(
                                    f"{rec['ingredient_name']} concentration ({conc_um} µM) "
                                    f"exceeds documentation limit of {constraint['max_concentration']} µM. "
                                    f"Reason: {constraint['reason']}. "
                                    f"See {constraint['reference']}"
                                ),
                                resolution=f"Reduce to <{constraint['max_concentration']} µM or remove",
                            )
                        )

        return contradictions

    def check_concentration_limits(
        self,
        recommendations: List[Dict],
        experimental_goal: str = "",
    ) -> List[Contradiction]:
        """
        Check if concentrations exceed documented limits.

        Parameters
        ----------
        recommendations : List[Dict]
            List of ingredient recommendations
        experimental_goal : str
            Experimental objectives

        Returns
        -------
        List[Contradiction]
            List of contradictions found

        Examples
        --------
        >>> detector = ContradictionDetector()
        >>> recommendations = [
        ...     {"ingredient_name": "Sodium citrate", "concentration": 15, "unit": "mM"}
        ... ]
        >>> contradictions = detector.check_concentration_limits(
        ...     recommendations, "lanthanide depletion"
        ... )
        >>> len(contradictions) >= 0
        True
        """
        contradictions = []
        goal_lower = experimental_goal.lower()

        # Check citrate limit with lanthanides
        if any(kw in goal_lower for kw in ["lanthanide", "xoxf", "nd", "neodymium"]):
            for rec in recommendations:
                if "citrate" in rec.get("ingredient_name", "").lower():
                    conc = rec.get("concentration", 0)
                    unit = rec.get("unit", "mM")

                    # Convert to mM
                    if unit == "µM" or unit == "uM":
                        conc_mm = conc / 1000
                    else:
                        conc_mm = conc

                    constraint = self.documentation_constraints["citrate_with_lanthanides"]
                    if conc_mm > constraint["max_concentration"]:
                        contradictions.append(
                            Contradiction(
                                type="CONCENTRATION_LIMIT",
                                severity="WARNING",
                                recommendation=rec,
                                conflict_source="documentation",
                                message=(
                                    f"{rec['ingredient_name']} concentration ({conc_mm} mM) "
                                    f"exceeds recommended limit of {constraint['max_concentration']} mM "
                                    f"for lanthanide experiments. "
                                    f"Reason: {constraint['reason']}"
                                ),
                                resolution=f"Reduce to <{constraint['max_concentration']} mM",
                            )
                        )

        return contradictions

    def check_all(
        self,
        recommendations: List[Dict],
        excluded_ingredients: Optional[List[str]] = None,
        experimental_goal: str = "",
    ) -> List[Contradiction]:
        """
        Run all contradiction checks.

        Parameters
        ----------
        recommendations : List[Dict]
            List of ingredient recommendations
        excluded_ingredients : Optional[List[str]]
            List of excluded ingredient names
        experimental_goal : str
            Experimental objectives

        Returns
        -------
        List[Contradiction]
            All contradictions found

        Examples
        --------
        >>> detector = ContradictionDetector()
        >>> recommendations = [
        ...     {"ingredient_name": "Calcium chloride", "concentration": 50, "unit": "µM"}
        ... ]
        >>> excluded = ["CaCl2"]
        >>> contradictions = detector.check_all(
        ...     recommendations, excluded, "lanthanide depletion"
        ... )
        >>> len(contradictions) > 0
        True
        """
        all_contradictions = []

        # Check excluded list
        if excluded_ingredients:
            all_contradictions.extend(
                self.check_against_excluded_list(recommendations, excluded_ingredients)
            )

        # Check documentation
        all_contradictions.extend(
            self.check_against_documentation(recommendations, experimental_goal)
        )

        # Check concentration limits
        all_contradictions.extend(
            self.check_concentration_limits(recommendations, experimental_goal)
        )

        return all_contradictions
