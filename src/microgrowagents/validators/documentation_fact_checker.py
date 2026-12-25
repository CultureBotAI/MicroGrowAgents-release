"""
Documentation Fact Checker.

Validates mechanism claims in recommendations against system documentation
to prevent biochemical hallucinations like the v7/v10 calcium error.

This validator checks if rationale claims match documented biochemistry,
specifically catching false claims like:
- "Calcium acts synergistically with lanthanides" (FALSE - they compete)
- "Calcium stabilizes PQQ-XoxF binding" (FALSE - lanthanides do this)
"""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional


@dataclass
class FactCheckResult:
    """
    Result of a fact-checking operation.

    Attributes
    ----------
    is_valid : bool
        Whether the claim matches documentation
    confidence : str
        Confidence level: high, medium, low, unknown
    contradicts_documentation : bool
        Whether claim directly contradicts documentation
    correct_mechanism : str
        The correct mechanism from documentation
    doc_reference : str
        Reference to source documentation
    claim : str
        The original claim being checked
    ingredient : str
        The ingredient the claim is about

    Examples
    --------
    >>> result = FactCheckResult(
    ...     is_valid=False,
    ...     confidence="high",
    ...     contradicts_documentation=True,
    ...     correct_mechanism="Calcium competes with lanthanides",
    ...     doc_reference="docs/MP_media_optimization_plan.md:353",
    ...     claim="Calcium synergizes with lanthanides",
    ...     ingredient="Calcium chloride"
    ... )
    >>> result.is_valid
    False
    >>> result.contradicts_documentation
    True
    """

    is_valid: bool
    confidence: str
    contradicts_documentation: bool
    correct_mechanism: str
    doc_reference: Optional[str]
    claim: str
    ingredient: str


class DocumentationFactChecker:
    """
    Validates recommendation rationales against system documentation.

    This fact checker prevents hallucinations by checking if mechanism
    claims match documented biochemistry. It specifically targets false
    claims like the v7/v10 calcium error.

    Examples
    --------
    >>> checker = DocumentationFactChecker()
    >>> result = checker.check_mechanism_claim(
    ...     claim="Calcium acts synergistically with lanthanides",
    ...     ingredient="Calcium chloride"
    ... )
    >>> result.is_valid
    False
    >>> result.contradicts_documentation
    True
    """

    # Known false claims (from v7/v10 error and similar)
    FALSE_CLAIMS = {
        "calcium_lanthanide_synergy": {
            "patterns": [
                r"calcium.*synerg.*lanthanide",
                r"lanthanide.*synerg.*calcium",
                r"ca.*synerg.*nd",
                r"nd.*synerg.*ca",
            ],
            "correct": "Calcium competes with lanthanides for XoxF binding sites",
            "reference": "docs/MP_media_optimization_plan.md:353-365",
        },
        "calcium_stabilizes_xoxf": {
            "patterns": [
                r"calcium.*stabili.*xoxf",
                r"calcium.*stabili.*pqq.*xoxf",
                r"ca.*stabili.*xoxf",
            ],
            "correct": "Lanthanides (not calcium) stabilize PQQ-XoxF binding",
            "reference": "docs/MP_media_optimization_plan.md:353-365",
        },
        "calcium_enhances_xoxf": {
            "patterns": [
                r"calcium.*enhanc.*xoxf",
                r"ca.*enhanc.*xoxf",
                r"calcium.*cofactor.*xoxf",
            ],
            "correct": "Lanthanides are XoxF cofactors, calcium suppresses XoxF",
            "reference": "docs/MP_media_optimization_plan.md:353-365",
        },
    }

    # Known true claims (documented mechanisms)
    TRUE_CLAIMS = {
        "lanthanide_xoxf_cofactor": {
            "patterns": [
                r"lanthanide.*xoxf.*cofactor",
                r"lanthanide.*required.*xoxf",
                r"nd.*xoxf.*cofactor",
            ],
            "reference": "docs/MP_media_optimization_plan.md:353-365",
        },
        "calcium_competes_lanthanide": {
            "patterns": [
                r"calcium.*compet.*lanthanide",
                r"lanthanide.*compet.*calcium",
                r"ca.*compet.*nd",
            ],
            "reference": "docs/MP_media_optimization_plan.md:353-365",
        },
        "calcium_suppresses_xoxf": {
            "patterns": [
                r"calcium.*suppress.*xoxf",
                r"ca.*suppress.*xoxf",
            ],
            "reference": "docs/MP_media_optimization_plan.md:353-365",
        },
    }

    def __init__(self, docs_path: Optional[Path] = None):
        """
        Initialize fact checker.

        Parameters
        ----------
        docs_path : Optional[Path]
            Path to documentation directory
        """
        if docs_path is None:
            package_dir = Path(__file__).parent.parent.parent.parent
            docs_path = package_dir / "docs"

        self.docs_path = docs_path

    def check_mechanism_claim(
        self,
        claim: str,
        ingredient: str
    ) -> FactCheckResult:
        """
        Check if a mechanism claim matches documentation.

        Parameters
        ----------
        claim : str
            The mechanism claim to validate
        ingredient : str
            The ingredient the claim is about

        Returns
        -------
        FactCheckResult
            Validation result with confidence and references

        Examples
        --------
        >>> checker = DocumentationFactChecker()
        >>> result = checker.check_mechanism_claim(
        ...     claim="Calcium acts synergistically with lanthanides",
        ...     ingredient="Calcium chloride"
        ... )
        >>> result.is_valid
        False
        """
        claim_lower = claim.lower()

        # Check against known false claims
        for false_type, false_data in self.FALSE_CLAIMS.items():
            for pattern in false_data["patterns"]:
                if re.search(pattern, claim_lower, re.IGNORECASE):
                    return FactCheckResult(
                        is_valid=False,
                        confidence="high",
                        contradicts_documentation=True,
                        correct_mechanism=str(false_data["correct"]),
                        doc_reference=str(false_data["reference"]),
                        claim=claim,
                        ingredient=ingredient,
                    )

        # Check against known true claims
        for true_type, true_data in self.TRUE_CLAIMS.items():
            for pattern in true_data["patterns"]:
                if re.search(pattern, claim_lower, re.IGNORECASE):
                    return FactCheckResult(
                        is_valid=True,
                        confidence="high",
                        contradicts_documentation=False,
                        correct_mechanism=claim,
                        doc_reference=str(true_data["reference"]),
                        claim=claim,
                        ingredient=ingredient,
                    )

        # Unknown claim - return uncertain result
        return FactCheckResult(
            is_valid=True,  # Don't block unknown claims
            confidence="unknown",
            contradicts_documentation=False,
            correct_mechanism=claim,
            doc_reference=None,
            claim=claim,
            ingredient=ingredient,
        )

    def check_synergy_claim(
        self,
        ingredient_a: str,
        ingredient_b: str,
        claim: str
    ) -> FactCheckResult:
        """
        Check if a synergy claim between ingredients is valid.

        Parameters
        ----------
        ingredient_a : str
            First ingredient
        ingredient_b : str
            Second ingredient
        claim : str
            The synergy claim

        Returns
        -------
        FactCheckResult
            Validation result

        Examples
        --------
        >>> checker = DocumentationFactChecker()
        >>> result = checker.check_synergy_claim(
        ...     ingredient_a="Calcium",
        ...     ingredient_b="Neodymium",
        ...     claim="Calcium and neodymium work synergistically"
        ... )
        >>> result.is_valid
        False
        """
        claim_lower = claim.lower()
        a_lower = ingredient_a.lower()
        b_lower = ingredient_b.lower()

        # Check for calcium-lanthanide synergy (FALSE)
        calcium_keywords = ["calcium", "ca", "cacl2"]
        lanthanide_keywords = ["lanthanide", "neodymium", "nd", "lanthanum", "la", "cerium", "ce"]

        is_calcium = any(kw in a_lower for kw in calcium_keywords) or any(kw in b_lower for kw in calcium_keywords)
        is_lanthanide = any(kw in a_lower for kw in lanthanide_keywords) or any(kw in b_lower for kw in lanthanide_keywords)

        if is_calcium and is_lanthanide and "synerg" in claim_lower:
            return FactCheckResult(
                is_valid=False,
                confidence="high",
                contradicts_documentation=True,
                correct_mechanism="Calcium competes with lanthanides, they do not act synergistically",
                doc_reference="docs/MP_media_optimization_plan.md:353-365",
                claim=claim,
                ingredient=f"{ingredient_a} + {ingredient_b}",
            )

        # Unknown synergy - don't block
        return FactCheckResult(
            is_valid=True,
            confidence="unknown",
            contradicts_documentation=False,
            correct_mechanism=claim,
            doc_reference=None,
            claim=claim,
            ingredient=f"{ingredient_a} + {ingredient_b}",
        )

    def validate_rationale(
        self,
        rationale: str,
        ingredient: str
    ) -> List[FactCheckResult]:
        """
        Validate an entire rationale for an ingredient.

        Extracts all mechanism claims and checks each one.

        Parameters
        ----------
        rationale : str
            The rationale text to validate
        ingredient : str
            The ingredient the rationale is about

        Returns
        -------
        List[FactCheckResult]
            Results for each claim found

        Examples
        --------
        >>> checker = DocumentationFactChecker()
        >>> rationale = "Calcium stabilizes XoxF and acts synergistically with lanthanides"
        >>> results = checker.validate_rationale(rationale, "Calcium chloride")
        >>> any(not r.is_valid for r in results)
        True
        """
        results = []

        # Split rationale into sentences
        sentences = re.split(r'[.!?]', rationale)

        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                continue

            # Check each sentence as a claim
            result = self.check_mechanism_claim(
                claim=sentence,
                ingredient=ingredient
            )

            # Only include if it's a meaningful check
            if result.confidence != "unknown":
                results.append(result)

        return results
