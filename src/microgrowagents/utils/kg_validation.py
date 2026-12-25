"""
KG-Microbe Validation Utilities.

Provides validation helpers to prevent over-trusting database results
and ensure proper domain expertise integration.

Critical Lessons (from MP_plus_v2 corrections):
1. MediaDive doesn't track trace cofactors (μM levels)
2. Database absence ≠ ingredient not needed
3. Chelation decisions require chemistry expertise
4. Biosynthesis claims need genome validation
5. Current formulation analysis is critical

Author: MicroGrowAgents Team
Date: 2026-01-24
"""

from typing import Any, Dict, List, Optional, TYPE_CHECKING
from pathlib import Path
import logging
from microgrowagents.failures import DegradedOperationError

# Type checking imports to avoid circular dependencies
if TYPE_CHECKING:
    from microgrowagents.services.evidence_retrieval_service import EvidenceRetrievalService
    from microgrowagents.agents.genome_function_agent import GenomeFunctionAgent

logger = logging.getLogger(__name__)


class KGValidationHelper:
    """
    Helper class for validating KG-Microbe query results and preventing common pitfalls.

    Examples:
        >>> validator = KGValidationHelper()
        >>> # Check if ingredient absence is significant
        >>> result = validator.validate_ingredient_absence(
        ...     ingredient="PQQ",
        ...     mediadive_count=0,
        ...     total_media=3141,
        ...     typical_concentration=0.5,
        ...     unit="μM"
        ... )
        >>> result["is_significant"]  # False - trace cofactor
        False
        >>> result["warnings"]  # Contains warning about trace tracking
        ['MediaDive may not track trace cofactors at μM concentrations...']
    """

    # Trace concentration thresholds
    TRACE_CONCENTRATION_THRESHOLD = 10  # μM
    MICROMOLAR_UNITS = {"μM", "uM", "µM", "micromolar"}

    # Known trace cofactors that may not be well-tracked
    TRACE_COFACTORS = {
        "PQQ", "pyrroloquinoline quinone",
        "biotin", "thiamine", "riboflavin",
        "cobalamin", "vitamin B12",
        "nickel", "cobalt", "molybdenum",
        "selenium", "tungsten"
    }

    # Strong chelators that affect bioavailability
    STRONG_CHELATORS = {
        "EDTA": {"Kd_range": "1e-10 to 1e-18", "concern": "Very strong, may sequester metals"},
        "DTPA": {"Kd_range": "1e-14 to 1e-20", "concern": "Extremely strong"},
        "citrate": {"Kd_range": "1e-5 to 1e-7", "concern": "Medium strength, affects lanthanides"},
        "NTA": {"Kd_range": "1e-8 to 1e-12", "concern": "Strong, affects Ca, Mg, Fe"},
    }

    # Weak complexing agents (safer alternatives)
    WEAK_CHELATORS = {
        "malate": {"Kd_range": "1e-4 to 1e-6", "benefit": "Weaker than citrate"},
        "succinate": {"Kd_range": "1e-4 to 1e-5", "benefit": "Weak, reversible"},
        "acetate": {"Kd_range": "1e-3 to 1e-4", "benefit": "Very weak"},
    }

    def __init__(
        self,
        evidence_service: Optional["EvidenceRetrievalService"] = None,
        genome_agent: Optional["GenomeFunctionAgent"] = None
    ):
        """
        Initialize validation helper.

        Args:
            evidence_service: Optional service for PDF/web evidence retrieval
            genome_agent: Optional agent for genome-based validation

        Note:
            Services are optional for backwards compatibility.
            Without services, validator uses hardcoded knowledge (DEPRECATED).
        """
        self.warnings: List[str] = []
        self.recommendations: List[str] = []

        # Evidence-based validation (NEW)
        self.evidence_service = evidence_service
        self.genome_agent = genome_agent

    def validate_ingredient_absence(
        self,
        ingredient: str,
        mediadive_count: int,
        total_media: int,
        typical_concentration: Optional[float] = None,
        unit: Optional[str] = None,
        current_formulation: Optional[Dict[str, Any]] = None,
        hierarchical_breakdown: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Validate whether ingredient absence in MediaDive is significant.

        Critical: MediaDive may not track trace cofactors (μM levels).
        Absence does NOT mean "not needed" for essential cofactors.

        NEW: Accepts hierarchical_breakdown to report ingredients found via solutions.

        Args:
            ingredient: Ingredient name
            mediadive_count: Number of media containing this ingredient
            total_media: Total media in MediaDive
            typical_concentration: Typical concentration (if known)
            unit: Concentration unit
            current_formulation: Current medium formulation (e.g., MP-Nd-10)
            hierarchical_breakdown: Dict with direct/via_solutions/solutions breakdown

        Returns:
            Dict with:
                - is_significant: bool (True if absence is meaningful)
                - warnings: List[str] (validation warnings)
                - recommendations: List[str] (next steps)
                - confidence: str (high/medium/low)
                - evidence_sources: List[str] (sources used for validation)
                - evidence_citations: List[Dict] (optional DOI citations)
                - hierarchical_info: Dict (if hierarchical search used)
        """
        self.warnings = []
        self.recommendations = []

        # NEW: Query PDFs for evidence if evidence_service available
        pdf_evidence = None
        evidence_sources = []
        evidence_citations = []

        if self.evidence_service:
            try:
                organism_name = current_formulation.get("organism") if current_formulation else None
                pdf_evidence = self.evidence_service.query_pdfs_for_cofactor_evidence(
                    ingredient,
                    organism=organism_name
                )
                if pdf_evidence["evidence_found"]:
                    evidence_sources.extend(pdf_evidence["sources"])
                    # Add citations from snippets
                    for snippet in pdf_evidence["snippets"]:
                        evidence_citations.append({
                            "doi": snippet["doi"],
                            "snippet": snippet["text"],
                            "confidence": snippet["confidence"]
                        })
            except DegradedOperationError:
                raise
            except Exception as e:
                logger.warning(f"Error querying PDF evidence: {e}")

        # Check 1: Is this a trace cofactor?
        is_trace = self._is_trace_ingredient_with_evidence(
            ingredient, pdf_evidence, typical_concentration, unit
        )

        if is_trace:
            # Include PDF evidence in warning if available
            if pdf_evidence and pdf_evidence["evidence_found"]:
                snippet = pdf_evidence["snippets"][0]
                self.warnings.append(
                    f"⚠️ PDF evidence suggests {ingredient} is trace cofactor: "
                    f"\"{snippet['text']}\" (DOI: {snippet['doi']})"
                )
                confidence = "high" if pdf_evidence["confidence"] > 0.8 else "medium"
            else:
                self.warnings.append(
                    f"MediaDive may not track trace cofactors at {unit} concentrations. "
                    f"Absence (0/{total_media} media) does NOT mean '{ingredient}' is not needed."
                )
                confidence = "low"

            self.recommendations.append(
                f"Query genome for {ingredient} biosynthesis genes before claiming 'not needed'"
            )
            is_significant = False

        # Check 2: Is it in current formulation?
        if current_formulation:
            if ingredient in str(current_formulation):
                self.warnings.append(
                    f"⚠️ CRITICAL: {ingredient} is ALREADY in current formulation. "
                    f"MediaDive absence likely means database doesn't track it, NOT that it's unnecessary."
                )
                self.recommendations.append(
                    f"Analyze WHY {ingredient} is in current formulation before removing"
                )
                confidence = "very_low"
                is_significant = False

        # Check 3: High absence rate (but not trace)
        if not is_trace and mediadive_count == 0:
            self.warnings.append(
                f"{ingredient} not found in any of {total_media} media. "
                f"May be rare, specialized, or truly not needed."
            )
            self.recommendations.append(
                f"Check organism-specific literature for {ingredient} requirements"
            )
            confidence = "medium"
            is_significant = True

        # Check 4: Moderate presence
        if mediadive_count > 0:
            percentage = (mediadive_count / total_media) * 100
            if percentage < 1:
                warning = (
                    f"{ingredient} found in only {mediadive_count}/{total_media} media ({percentage:.2f}%). "
                    f"May be organism-specific or specialized."
                )

                # NEW: Add hierarchical context to warning
                if hierarchical_breakdown:
                    direct = hierarchical_breakdown.get("direct", 0)
                    via_solutions = hierarchical_breakdown.get("via_solutions", 0)
                    solutions = hierarchical_breakdown.get("solutions", [])

                    if via_solutions > 0:
                        warning += (
                            f"\n  Hierarchical search: {direct} direct + {via_solutions} via solutions"
                        )
                        if solutions:
                            solution_names = ", ".join(solutions[:3])  # First 3 solutions
                            if len(solutions) > 3:
                                solution_names += f" (+{len(solutions) - 3} more)"
                            warning += f"\n  Solutions: {solution_names}"

                        # Add interpretation for trace ingredients
                        if is_trace:
                            warning += (
                                "\n  ✅ This is EXPECTED for trace vitamins/cofactors - "
                                "often defined in vitamin/trace element solutions"
                            )

                self.warnings.append(warning)
            confidence = "high"
            is_significant = True

        # Prepare return dict
        result = {
            "is_significant": is_significant,
            "warnings": self.warnings,
            "recommendations": self.recommendations,
            "confidence": confidence,
            "is_trace_cofactor": is_trace,
            "mediadive_coverage": f"{mediadive_count}/{total_media}",
            "evidence_sources": evidence_sources,
            "evidence_citations": evidence_citations
        }

        # NEW: Include hierarchical info if provided
        if hierarchical_breakdown:
            result["hierarchical_info"] = hierarchical_breakdown

        return result

    def validate_chelation_decision(
        self,
        ingredient: str,
        metal_ion: str,
        proposed_concentration: float,
        unit: str,
        rationale: str
    ) -> Dict[str, Any]:
        """
        Validate chelation decisions for metal bioavailability.

        Critical: Kd values must be interpreted in biological context.
        Trade-off: solubility vs. bioavailability for cellular uptake.

        Args:
            ingredient: Chelator name (e.g., "citrate")
            metal_ion: Metal being chelated (e.g., "Nd³⁺", "Fe³⁺")
            proposed_concentration: Proposed concentration
            unit: Concentration unit
            rationale: Proposed rationale for decision

        Returns:
            Dict with:
                - approved: bool
                - concerns: List[str]
                - requires_expert_review: bool
                - alternative_chelators: List[str]
                - evidence_sources: List[str] (sources used)
                - citations: List[Dict] (Kd value citations)
        """
        concerns = []
        requires_expert_review = False
        alternative_chelators = []
        evidence_sources = []
        citations = []

        # NEW: Query for Kd values if evidence_service available
        kd_evidence = None
        if self.evidence_service:
            try:
                kd_evidence = self.evidence_service.query_pdfs_for_kd_values(
                    ingredient, metal_ion
                )
                if kd_evidence.get("kd_values"):
                    evidence_sources.append(kd_evidence["source"])
                    citations = kd_evidence["kd_values"]

                    # Add concern with evidence
                    kd_value = kd_evidence["kd_values"][0]["value"]
                    concerns.append(
                        f"📚 PDF Evidence: Kd value for {ingredient}-{metal_ion}: {kd_value} "
                        f"(DOI: {kd_evidence['kd_values'][0]['doi']})"
                    )
            except DegradedOperationError:
                raise
            except Exception as e:
                logger.warning(f"Error querying Kd evidence: {e}")

        # Check if this is a known strong chelator (hardcoded fallback)
        if ingredient.lower() in [c.lower() for c in self.STRONG_CHELATORS]:
            chelator_info = self.STRONG_CHELATORS.get(
                ingredient.lower(),
                next(v for k, v in self.STRONG_CHELATORS.items() if k.lower() == ingredient.lower())
            )

            concerns.append(
                f"⚠️ {ingredient} is a STRONG CHELATOR (Kd {chelator_info['Kd_range']}). "
                f"Concern: {chelator_info['concern']}"
            )

            # Specific warning for lanthanides
            if "lanthanide" in metal_ion.lower() or metal_ion in ["Nd³⁺", "La³⁺", "Ce³⁺", "Pr³⁺"]:
                concerns.append(
                    f"🚨 CRITICAL: {ingredient} chelates lanthanides ({metal_ion}), "
                    f"making them UNAVAILABLE for cellular uptake. "
                    f"Consider REDUCING concentration or using weaker chelator."
                )
                requires_expert_review = True

                # Suggest alternatives
                alternative_chelators = [
                    f"malate ({self.WEAK_CHELATORS['malate']['Kd_range']}) - weaker binding",
                    f"succinate ({self.WEAK_CHELATORS['succinate']['Kd_range']}) - weaker binding",
                ]

        # Check for "increase" in rationale with strong chelator
        if "increase" in rationale.lower() and ingredient.lower() == "citrate":
            if "lanthanide" in metal_ion.lower() or "Nd" in metal_ion:
                concerns.append(
                    f"❌ REJECTED: Increasing {ingredient} will WORSEN over-chelation of {metal_ion}. "
                    f"This reduces bioavailability. Consider DECREASING instead."
                )
                requires_expert_review = True

        # Bioavailability vs. solubility trade-off
        if "precipitation" in rationale.lower() and "solubility" in rationale.lower():
            concerns.append(
                f"⚙️ Trade-off detected: Preventing precipitation vs. maintaining bioavailability. "
                f"Current {ingredient} concentration may be a COMPROMISE. "
                f"Test LOWER concentrations to optimize bioavailability."
            )

        approved = not requires_expert_review

        return {
            "approved": approved,
            "concerns": concerns,
            "requires_expert_review": requires_expert_review,
            "alternative_chelators": alternative_chelators,
            "recommendation": "Reduce concentration or use weaker chelator" if not approved else "Proceed with caution",
            "evidence_sources": evidence_sources,
            "citations": citations
        }

    def validate_biosynthesis_claim(
        self,
        ingredient: str,
        mediadive_count: int,
        genome_query_performed: bool = False,
        biosynthesis_genes_found: Optional[List[str]] = None,
        organism: Optional[str] = None,
        auto_query_genome: bool = False
    ) -> Dict[str, Any]:
        """
        Validate claims that ingredient is "biosynthesized, not needed".

        Critical: Must query genome for biosynthesis genes before claiming.

        Args:
            ingredient: Ingredient name
            mediadive_count: Number of media containing ingredient
            genome_query_performed: Whether genome was queried
            biosynthesis_genes_found: List of genes found (if any)
            organism: Organism name (optional, for auto genome query)
            auto_query_genome: If True, automatically query genome using genome_agent

        Returns:
            Dict with:
                - claim_valid: bool
                - required_actions: List[str]
                - confidence: str
                - genome_validated: bool
                - biosynthesis_genes: List[str] (if genome queried)
                - evidence: str (description of findings)
        """
        required_actions = []
        claim_valid = False

        # NEW: Automatic genome validation
        if auto_query_genome and self.genome_agent and organism:
            logger.info(f"Automatically querying genome for {ingredient} biosynthesis genes")
            try:
                # Query genome for biosynthesis genes
                genome_result = self.genome_agent.find_enzymes(
                    query=f"find {ingredient} biosynthesis enzymes",
                    organism=organism,
                    substrate=ingredient
                )

                if genome_result.get("success"):
                    genes_found = genome_result.get("data", {}).get("enzymes", [])

                    if genes_found:
                        gene_names = [g.get("gene_name", "unknown") for g in genes_found]
                        return {
                            "claim_valid": True,
                            "confidence": "high",
                            "genome_validated": True,
                            "biosynthesis_genes": gene_names,
                            "evidence": f"Found {len(genes_found)} biosynthesis genes in genome: {', '.join(gene_names)}",
                            "citations": [{"source": "genome", "genes": genes_found}],
                            "required_actions": [
                                f"✅ Genome query performed: Found {len(genes_found)} {ingredient} biosynthesis genes"
                            ]
                        }
                    else:
                        return {
                            "claim_valid": False,
                            "confidence": "high",
                            "genome_validated": True,
                            "biosynthesis_genes": [],
                            "evidence": f"NO {ingredient} biosynthesis genes found in genome - supplementation REQUIRED",
                            "required_actions": [
                                f"⚠️ Genome query performed: NO {ingredient} biosynthesis genes found. "
                                f"Organism CANNOT biosynthesize {ingredient} - supplementation REQUIRED."
                            ]
                        }
                else:
                    logger.warning(f"Genome query failed: {genome_result.get('error')}")
            except DegradedOperationError:
                raise
            except Exception as e:
                logger.error(f"Error querying genome: {e}")

        # Fallback to old behavior if genome agent not available or auto_query disabled
        if not genome_query_performed:
            required_actions.append(
                f"❌ MISSING VALIDATION: Must query genome for {ingredient} biosynthesis genes"
            )
            required_actions.append(
                f"Example SQL: SELECT * FROM genome_annotations "
                f"WHERE function LIKE '%{ingredient}%' OR function LIKE '%biosynthesis%'"
            )
            confidence = "none"
            claim_valid = False

        elif biosynthesis_genes_found is not None:
            if len(biosynthesis_genes_found) > 0:
                required_actions.append(
                    f"✅ Genome query performed: Found {len(biosynthesis_genes_found)} "
                    f"{ingredient} biosynthesis genes"
                )
                confidence = "high"
                claim_valid = True
            else:
                required_actions.append(
                    f"⚠️ Genome query performed: NO {ingredient} biosynthesis genes found. "
                    f"Organism CANNOT biosynthesize {ingredient} - supplementation REQUIRED."
                )
                confidence = "high"
                claim_valid = False

        # Additional check: Low MediaDive count doesn't mean biosynthesis
        if mediadive_count == 0:
            required_actions.append(
                "⚠️ WARNING: 0 MediaDive occurrences does NOT prove biosynthesis. "
                "May indicate trace cofactor not tracked in database."
            )

        return {
            "claim_valid": claim_valid,
            "required_actions": required_actions,
            "confidence": confidence,
            "genome_validated": genome_query_performed
        }

    def validate_current_formulation_analysis(
        self,
        ingredient: str,
        action: str,
        current_formulation: Dict[str, Any],
        current_performance: Optional[Dict[str, float]] = None
    ) -> Dict[str, Any]:
        """
        Validate that changes to current formulation are justified.

        Critical: Analyze WHY ingredient is in current formulation before changing.

        Args:
            ingredient: Ingredient to modify
            action: Proposed action ("add", "remove", "increase", "decrease")
            current_formulation: Current medium composition
            current_performance: Current performance metrics (e.g., {"Nd_depletion": 92})

        Returns:
            Dict with:
                - justified: bool
                - analysis_required: List[str]
                - risk_level: str (low/medium/high)
        """
        analysis_required = []
        justified = True
        risk_level = "low"

        # Check if ingredient is in current formulation
        ingredient_in_current = ingredient in str(current_formulation)

        if action == "remove" and ingredient_in_current:
            analysis_required.append(
                f"⚠️ HIGH RISK: Removing {ingredient} from current formulation. "
                f"Analyze WHY it was included originally."
            )
            risk_level = "high"
            justified = False

        if action == "increase" and ingredient_in_current:
            if current_performance and current_performance.get("Nd_depletion", 100) < 95:
                analysis_required.append(
                    f"⚙️ INVESTIGATE: Current performance is {current_performance.get('Nd_depletion')}% Nd depletion. "
                    f"Is current {ingredient} concentration a LIMITATION (too high/low)?"
                )
                analysis_required.append(
                    "Consider: Current level may be a COMPROMISE. Test both INCREASE and DECREASE."
                )
            risk_level = "medium"

        if action == "add" and not ingredient_in_current:
            analysis_required.append(
                f"✅ LOW RISK: Adding new ingredient {ingredient} not in current formulation."
            )
            risk_level = "low"
            justified = True

        return {
            "justified": justified,
            "analysis_required": analysis_required,
            "risk_level": risk_level,
            "ingredient_in_current": ingredient_in_current
        }

    def validate_with_cooccurrence(
        self,
        ingredient: str,
        current_formulation: Dict[str, str],
        cooccurrence_agent: Optional[Any] = None
    ) -> Dict[str, Any]:
        """
        Validate ingredient recommendation using co-occurrence statistics.

        Args:
            ingredient: Ingredient being recommended
            current_formulation: Current medium composition
            cooccurrence_agent: Optional IngredientCooccurrenceAgent instance (creates if None)

        Returns:
            {
                "cooccurrence_supported": bool,
                "evidence": [
                    {
                        "other_ingredient": str,
                        "co_occurrence": int,
                        "tfidf_score": float,
                        "significance": str
                    }
                ],
                "warnings": [str],
                "recommendations": [str],
                "confidence": str
            }

        Examples:
            >>> validator = KGValidationHelper()
            >>> result = validator.validate_with_cooccurrence(
            ...     "biotin",
            ...     current_formulation={"PQQ": "0.5 μM", "methanol": "100 mM"}
            ... )
            >>> result["cooccurrence_supported"]
            True
        """
        if not cooccurrence_agent:
            try:
                from microgrowagents.agents.ingredient_cooccurrence_agent import IngredientCooccurrenceAgent
                cooccurrence_agent = IngredientCooccurrenceAgent()
            except Exception as e:
                logger.warning(f"Could not create IngredientCooccurrenceAgent: {e}")
                return {
                    "cooccurrence_supported": False,
                    "evidence": [],
                    "warnings": ["Co-occurrence analysis not available"],
                    "recommendations": [],
                    "confidence": "none"
                }

        # For each ingredient in current formulation, check co-occurrence
        evidence = []
        for current_ingredient in current_formulation.keys():
            validation = cooccurrence_agent.validate_ingredient_pair(
                current_ingredient,
                ingredient,
                current_formulation
            )
            if validation["supported"]:
                evidence.append({
                    "other_ingredient": current_ingredient,
                    "co_occurrence": validation["co_occurrence"],
                    "tfidf_score": validation["tfidf_score"],
                    "significance": validation.get("confidence", "medium")
                })

        # Determine if recommendation is supported
        supported = len(evidence) > 0
        high_confidence_evidence = [e for e in evidence if e["tfidf_score"] > 0.5]

        warnings = []
        recommendations = []

        if not supported:
            warnings.append(
                f"⚠️ {ingredient} has LOW co-occurrence with ingredients in current formulation. "
                f"May be an unusual combination."
            )
            recommendations.append(
                f"Validate {ingredient} recommendation with literature or genome analysis"
            )
        else:
            # List supporting evidence
            for ev in evidence[:3]:  # Top 3
                recommendations.append(
                    f"✅ {ingredient} co-occurs with {ev['other_ingredient']} "
                    f"in {ev['co_occurrence']} media (TF-IDF: {ev['tfidf_score']:.2f})"
                )

        confidence = "high" if len(high_confidence_evidence) > 0 else "medium" if supported else "low"

        return {
            "cooccurrence_supported": supported,
            "evidence": evidence,
            "warnings": warnings,
            "recommendations": recommendations,
            "confidence": confidence
        }

    def generate_validation_report(
        self,
        ingredient: str,
        mediadive_results: Dict[str, Any],
        genome_results: Optional[Dict[str, Any]] = None,
        current_formulation: Optional[Dict[str, Any]] = None,
        proposed_action: Optional[str] = None,
        include_cooccurrence: bool = False
    ) -> str:
        """
        Generate comprehensive validation report for ingredient recommendation.

        Args:
            ingredient: Ingredient name
            mediadive_results: Results from MediaDive query
            genome_results: Results from genome query (optional)
            current_formulation: Current medium (optional)
            proposed_action: Proposed action (add/remove/increase/decrease)
            include_cooccurrence: Include co-occurrence validation (default: False for backwards compatibility)

        Returns:
            Markdown-formatted validation report

        Examples:
            >>> validator = KGValidationHelper()
            >>> report = validator.generate_validation_report(
            ...     ingredient="biotin",
            ...     mediadive_results={"count": 25, "total_media": 3317},
            ...     current_formulation={"PQQ": "0.5 μM"},
            ...     include_cooccurrence=True
            ... )
            >>> print(report)
        """
        report_lines = [
            f"# Validation Report: {ingredient}",
            "",
            "## MediaDive Evidence",
            f"- Found in: {mediadive_results.get('count', 0)} media",
            f"- Concentration range: {mediadive_results.get('min_conc', 'N/A')}-{mediadive_results.get('max_conc', 'N/A')} {mediadive_results.get('unit', '')}",
            "",
        ]

        # Trace cofactor check
        absence_validation = self.validate_ingredient_absence(
            ingredient=ingredient,
            mediadive_count=mediadive_results.get('count', 0),
            total_media=mediadive_results.get('total_media', 3141),
            typical_concentration=mediadive_results.get('avg_conc'),
            unit=mediadive_results.get('unit'),
            current_formulation=current_formulation
        )

        if absence_validation['warnings']:
            report_lines.append("## ⚠️ Validation Warnings")
            for warning in absence_validation['warnings']:
                report_lines.append(f"- {warning}")
            report_lines.append("")

        # Genome validation
        if genome_results:
            report_lines.append("## 🧬 Genome Validation")
            report_lines.append(f"- Biosynthesis genes found: {genome_results.get('genes_found', 0)}")
            if genome_results.get('genes_found', 0) > 0:
                report_lines.append(f"  - Genes: {', '.join(genome_results.get('gene_names', []))}")
                report_lines.append("  - ✅ Organism CAN biosynthesize")
            else:
                report_lines.append("  - ❌ Organism CANNOT biosynthesize - supplementation required")
            report_lines.append("")

        # Current formulation analysis
        if current_formulation and proposed_action:
            formulation_validation = self.validate_current_formulation_analysis(
                ingredient=ingredient,
                action=proposed_action,
                current_formulation=current_formulation
            )
            report_lines.append("## 🔬 Current Formulation Analysis")
            report_lines.append(f"- Risk level: {formulation_validation['risk_level'].upper()}")
            for analysis in formulation_validation['analysis_required']:
                report_lines.append(f"- {analysis}")
            report_lines.append("")

        # NEW: Co-occurrence validation (optional)
        if include_cooccurrence and current_formulation:
            try:
                cooccurrence_validation = self.validate_with_cooccurrence(
                    ingredient, current_formulation
                )

                report_lines.append("## 📊 Co-occurrence Evidence")
                if cooccurrence_validation['cooccurrence_supported']:
                    report_lines.append("- ✅ **Supported by co-occurrence data**")
                    for ev in cooccurrence_validation['evidence'][:5]:  # Top 5
                        report_lines.append(
                            f"  - {ingredient} co-occurs with **{ev['other_ingredient']}** "
                            f"in {ev['co_occurrence']} media (TF-IDF: {ev['tfidf_score']:.2f}, "
                            f"significance: {ev['significance']})"
                        )
                else:
                    report_lines.append("- ⚠️ **Weak co-occurrence support**")
                    for warning in cooccurrence_validation['warnings']:
                        report_lines.append(f"  - {warning}")

                report_lines.append("")
            except Exception as e:
                logger.warning(f"Co-occurrence validation failed: {e}")

        # Recommendations
        if absence_validation['recommendations']:
            report_lines.append("## 📋 Recommendations")
            for rec in absence_validation['recommendations']:
                report_lines.append(f"- {rec}")
            report_lines.append("")

        report_lines.append(f"**Overall Confidence:** {absence_validation.get('confidence', 'unknown').upper()}")

        return "\n".join(report_lines)

    def _is_trace_ingredient(
        self,
        ingredient: str,
        concentration: Optional[float],
        unit: Optional[str]
    ) -> bool:
        """
        Determine if ingredient is a trace cofactor that may not be well-tracked.

        Args:
            ingredient: Ingredient name
            concentration: Typical concentration
            unit: Concentration unit

        Returns:
            True if ingredient is likely a trace cofactor
        """
        # Check by name
        ingredient_lower = ingredient.lower()
        if any(cofactor.lower() in ingredient_lower for cofactor in self.TRACE_COFACTORS):
            return True

        # Check by concentration and unit
        if unit and concentration:
            if unit in self.MICROMOLAR_UNITS and concentration < self.TRACE_CONCENTRATION_THRESHOLD:
                return True

        return False

    def _is_trace_ingredient_with_evidence(
        self,
        ingredient: str,
        pdf_evidence: Optional[Dict[str, Any]],
        concentration: Optional[float],
        unit: Optional[str]
    ) -> bool:
        """
        Determine if ingredient is trace using evidence + fallback.

        Uses PDF evidence if available, otherwise falls back to
        concentration check and hardcoded list.

        Args:
            ingredient: Ingredient name
            pdf_evidence: PDF evidence result (or None)
            concentration: Typical concentration
            unit: Concentration unit

        Returns:
            True if ingredient is likely a trace cofactor
        """
        # Priority 1: Use PDF evidence
        if pdf_evidence and pdf_evidence["evidence_found"]:
            snippets_text = " ".join(s["text"] for s in pdf_evidence["snippets"])
            # Check for micromolar mentions
            if "μM" in snippets_text or "micromolar" in snippets_text.lower():
                return True
            # Check for trace/cofactor keywords
            if "trace" in snippets_text.lower() or "cofactor" in snippets_text.lower():
                return True

        # Priority 2: Concentration check
        if concentration and unit:
            if unit in self.MICROMOLAR_UNITS and concentration < self.TRACE_CONCENTRATION_THRESHOLD:
                return True

        # Priority 3: Hardcoded list (backwards compatibility)
        return self._is_trace_ingredient(ingredient, concentration, unit)


def get_domain_expertise_sources() -> Dict[str, Any]:
    """
    Get available sources for domain expertise validation.

    Returns:
        Dict with available sources:
        - papers_repository: Path to local papers
        - web_search: Whether web search is available
        - expert_contacts: Expert review process
    """
    return {
        "papers_repository": Path("data/pdfs"),
        "web_search_available": True,
        "expert_review_process": "Submit chelation decisions for domain expert review",
        "recommended_sources": [
            "Local PDF repository for lanthanide/methylotroph literature",
            "Web search for specific chemistry questions (Kd values, bioavailability)",
            "Domain expert consultation for critical decisions (chelation, biosynthesis)"
        ]
    }
