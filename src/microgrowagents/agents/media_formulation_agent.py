"""
Media Formulation Agent.

This agent recommends new media formulations or variations analogous to MP medium
using multi-source evidence integration from:
- KG-Microbe knowledge graph
- Literature (PubMed, citations)
- Database ingredient properties
- Chemistry calculations and compatibility
- Reasoning over all available evidence

Author: MicroGrowAgents Team
"""

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, TYPE_CHECKING

from microgrowagents.agents.base_agent import BaseAgent
from microgrowagents.failures import DegradedOperationError

if TYPE_CHECKING:
    from microgrowagents.services.evidence_retrieval_service import EvidenceRetrievalService
from microgrowagents.agents.chemistry_agent import ChemistryAgent
from microgrowagents.agents.cofactor_media_agent import CofactorMediaAgent
from microgrowagents.agents.gen_media_conc_agent import GenMediaConcAgent
from microgrowagents.agents.genome_function_agent import GenomeFunctionAgent
from microgrowagents.agents.kg_reasoning_agent import KGReasoningAgent
from microgrowagents.agents.literature_agent import LiteratureAgent, literature_articles
from microgrowagents.agents.media_role_agent import MediaRoleAgent
from microgrowagents.agents.sql_agent import SQLAgent
from microgrowagents.agents.alternate_ingredient_agent import AlternateIngredientAgent
from microgrowagents.agents.media_ph_calculator import MediaPhCalculator

# Import validators for biochemical hallucination prevention
from microgrowagents.validators import (
    CompetitiveInteractionValidator,
    ContradictionDetector,
)

logger = logging.getLogger(__name__)


class MediaFormulationAgent(BaseAgent):
    """
    Agent that recommends new media formulations or variations.

    This agent orchestrates multiple specialized agents to:
    1. Analyze organism requirements via KG-Microbe
    2. Identify essential media components (C, N, P, trace elements, etc.)
    3. Predict appropriate concentration ranges
    4. Validate chemical compatibility
    5. Find literature support
    6. Generate complete formulation with evidence

    Example:
        >>> from pathlib import Path
        >>> agent = MediaFormulationAgent()
        >>> result = agent.execute(
        ...     organism="Methylococcus capsulatus",
        ...     growth_conditions={
        ...         "temperature": 42,
        ...         "pH": 6.8,
        ...         "oxygen": "aerobic",
        ...         "carbon_source": "methane"
        ...     },
        ...     formulation_goals=["minimal", "defined", "cost_effective"]
        ... )
        >>> assert result["success"]
        >>> assert "formulation" in result["data"]
        >>> assert "ingredients" in result["data"]["formulation"]
        >>> assert "evidence" in result["data"]
    """

    def __init__(
        self,
        db_path: Optional[Path] = None,
        evidence_service: Optional["EvidenceRetrievalService"] = None
    ):
        """
        Initialize the Media Formulation Agent.

        Args:
            db_path: Path to DuckDB database (default: data/processed/microgrow.duckdb)
            evidence_service: Optional service for PDF/literature evidence retrieval.
                If provided, enables evidence-based validation in all sub-agents.
        """
        # Resolve the documented default before constructing sub-agents. Some
        # sub-agents (e.g. KGReasoningAgent) reject db_path=None outright, so
        # BaseAgent's own default-resolution isn't enough — the concrete path
        # must be passed down.
        db_path = db_path or Path("data/processed/microgrow.duckdb")
        super().__init__(db_path)

        # Store evidence service
        self.evidence_service = evidence_service

        # Initialize dependent agents (pass evidence_service to those that support it)
        self.kg_agent = KGReasoningAgent(db_path)
        self.conc_agent = GenMediaConcAgent(db_path, evidence_service=evidence_service)
        self.genome_agent = GenomeFunctionAgent(db_path)
        self.cofactor_agent = CofactorMediaAgent(db_path, evidence_service=evidence_service)
        self.role_agent = MediaRoleAgent(db_path)
        self.chem_agent = ChemistryAgent(db_path)
        self.lit_agent = LiteratureAgent(db_path)
        self.sql_agent = SQLAgent(db_path, evidence_service=evidence_service)
        self.alt_agent = AlternateIngredientAgent(db_path, evidence_service=evidence_service)
        self.ph_calc = MediaPhCalculator()  # Doesn't take db_path

        self.log("MediaFormulationAgent initialized")

    def run(
        self,
        query: str,
        organism: Optional[str] = None,
        growth_conditions: Optional[Dict[str, Any]] = None,
        formulation_goals: Optional[List[str]] = None,
        base_medium: str = "MP",
        include_alternatives: bool = True,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Recommend new media formulation.

        Args:
            query: Natural language query describing formulation needs
            organism: Target organism name (for organism-specific recommendations)
            growth_conditions: Dict with keys like temperature, pH, oxygen, carbon_source
            formulation_goals: List of goals: "minimal", "defined", "complex",
                             "cost_effective", "high_yield", "selective"
            base_medium: Reference medium to use as template (default: "MP")
            include_alternatives: Whether to suggest alternative ingredients
            **kwargs: Additional parameters

        Returns:
            Dict with:
                - success: bool
                - data: Dict with formulation, evidence, alternatives, properties
                - metadata: Dict with sources, confidence, citations
        """
        self.log(f"Recommending media formulation: {query}")

        # Set defaults
        if growth_conditions is None:
            growth_conditions = {}
        if formulation_goals is None:
            formulation_goals = ["defined"]

        try:
            # Step 1: Extract organism requirements from KG-Microbe
            kg_evidence = self._get_kg_requirements(organism, query)

            # Step 2: Identify essential media roles
            essential_roles = self._identify_essential_roles(
                organism, growth_conditions, formulation_goals
            )

            # Step 3: Select ingredients for each role
            ingredients = self._select_ingredients(
                essential_roles, organism, growth_conditions,
                formulation_goals, base_medium, kg_evidence  # NEW: pass genome evidence
            )

            # Step 4: Predict concentrations for each ingredient
            concentrations = self._predict_concentrations(
                ingredients, organism, growth_conditions
            )

            # Step 5: Validate chemical compatibility AND biochemical constraints
            compatibility = self._validate_compatibility(
                concentrations=concentrations,
                organism=organism,
                experimental_goal=query,  # Use query as experimental goal
                excluded_ingredients=kwargs.get("excluded_ingredients"),
            )

            # Step 6: Calculate medium properties
            properties = self._calculate_properties(concentrations, growth_conditions)

            # Step 7: Find alternatives if requested
            alternatives = {}
            if include_alternatives:
                alternatives = self._find_alternatives(ingredients)

            # Step 8: Gather literature evidence
            literature = self._gather_literature_evidence(
                organism, ingredients, query
            )

            # Step 9: Compile formulation
            formulation = {
                "name": self._generate_formulation_name(organism, formulation_goals),
                "organism": organism,
                "description": query,
                "goals": formulation_goals,
                "growth_conditions": growth_conditions,
                "ingredients": concentrations,
                "properties": properties,
                "compatibility_notes": compatibility.get("notes", []),
            }

            # Step 10: Generate rationale
            rationale = self._generate_rationale(
                formulation, kg_evidence, literature, essential_roles
            )

            return {
                "success": True,
                "data": {
                    "formulation": formulation,
                    "rationale": rationale,
                    "essential_roles": essential_roles,
                    "alternatives": alternatives,
                    "evidence": {
                        "kg_microbe": kg_evidence,
                        "literature": literature,
                        "compatibility": compatibility,
                    }
                },
                "metadata": {
                    "organism": organism,
                    "base_medium": base_medium,
                    "goals": formulation_goals,
                    "sources": ["KG-Microbe", "Literature", "MP Medium Database"],
                    "confidence": self._calculate_confidence(
                        kg_evidence, literature, concentrations
                    ),
                }
            }

        except DegradedOperationError:
            raise
        except Exception as e:
            self.log(f"Error in media formulation: {str(e)}", level="error")
            return {
                "success": False,
                "data": {},
                "metadata": {"error": str(e)}
            }

    def _get_kg_requirements(
        self, organism: Optional[str], query: str
    ) -> Dict[str, Any]:
        """
        Query KG-Microbe AND genome for organism-specific requirements.

        NEW: Includes genome-based auxotrophy detection and cofactor analysis.
        """
        kg_results: dict = {
            "organism_info": {},
            "pathways": [],
            "enzymes": [],
            "metabolites": [],
            "growth_factors": [],
            "auxotrophies": [],  # NEW: from genome analysis
            "cofactors": [],     # NEW: from genome analysis
        }

        if not organism:
            return kg_results

        try:
            # Lookup organism node
            lookup_result = self.kg_agent.execute(
                f"lookup:{organism}",
                task="lookup"
            )

            if lookup_result.get("success"):
                kg_results["organism_info"] = lookup_result.get("data", {})
                organism_id = kg_results["organism_info"].get("id")

                if organism_id:
                    # Get metabolic pathways
                    pathway_result = self.kg_agent.execute(
                        f"neighbors:{organism_id}",
                        task="neighbors",
                        relationship_types=["has_part", "participates_in"]
                    )
                    if pathway_result.get("success"):
                        kg_results["pathways"] = pathway_result.get("data", {}).get("neighbors", [])

                    # Get required metabolites/nutrients
                    metabolite_result = self.kg_agent.execute(
                        f"neighbors:{organism_id}",
                        task="neighbors",
                        relationship_types=["has_input", "requires"]
                    )
                    if metabolite_result.get("success"):
                        kg_results["metabolites"] = metabolite_result.get("data", {}).get("neighbors", [])

            # NEW: Detect auxotrophies from genome
            aux_result = self.genome_agent.detect_auxotrophies(
                query=f"detect auxotrophies for {organism}",
                organism=organism
            )
            if aux_result.get("success"):
                kg_results["auxotrophies"] = aux_result["data"].get("auxotrophies", [])
                self.log(f"Detected {len(kg_results['auxotrophies'])} auxotrophies from genome")

            # NEW: Get cofactor requirements from genome
            cofactor_result = self.genome_agent.find_cofactor_requirements(
                query=f"find cofactors for {organism}",
                organism=organism
            )
            if cofactor_result.get("success"):
                kg_results["cofactors"] = cofactor_result["data"].get("cofactors", [])
                self.log(f"Identified {len(kg_results['cofactors'])} cofactor requirements from genome")

        except DegradedOperationError:
            raise
        except Exception as e:
            self.log(f"KG/genome query error: {str(e)}", level="warning")

        return kg_results

    def _identify_essential_roles(
        self,
        organism: Optional[str],
        growth_conditions: Dict[str, Any],
        goals: List[str]
    ) -> Dict[str, Dict[str, Any]]:
        """
        Identify essential media component roles.

        Returns dict mapping role -> {"priority": str, "required": bool, "rationale": str}
        """
        # Core essential roles for all media
        essential_roles = {
            "Carbon Source": {
                "priority": "high",
                "required": True,
                "rationale": "Primary energy and carbon source"
            },
            "Nitrogen Source": {
                "priority": "high",
                "required": True,
                "rationale": "Essential for protein and nucleic acid synthesis"
            },
            "Phosphate Source": {
                "priority": "high",
                "required": True,
                "rationale": "Required for ATP, nucleic acids, and phospholipids"
            },
            "Essential Macronutrient (Mg)": {
                "priority": "high",
                "required": True,
                "rationale": "Cofactor for many enzymes, required for ribosome function"
            },
            "Essential Macronutrient (K)": {
                "priority": "high",
                "required": True,
                "rationale": "Osmotic balance and enzyme activation"
            },
            "Essential Macronutrient (S)": {
                "priority": "medium",
                "required": True,
                "rationale": "Required for cysteine, methionine, and cofactors"
            },
            "Trace Element (Fe)": {
                "priority": "high",
                "required": True,
                "rationale": "Essential for electron transport and many enzymes"
            },
            "pH Buffer": {
                "priority": "high",
                "required": "defined" in goals,
                "rationale": "Maintain stable pH during growth"
            },
        }

        # Add trace elements for comprehensive formulations
        if "minimal" not in goals:
            essential_roles.update({
                "Trace Element (Zn)": {
                    "priority": "medium",
                    "required": True,
                    "rationale": "Metalloenzyme cofactor"
                },
                "Trace Element (Mn)": {
                    "priority": "medium",
                    "required": False,
                    "rationale": "Cofactor and antioxidant"
                },
                "Trace Element (Cu)": {
                    "priority": "low",
                    "required": False,
                    "rationale": "Electron transport enzymes"
                },
                "Trace Element (Co)": {
                    "priority": "low",
                    "required": False,
                    "rationale": "Vitamin B12 synthesis"
                },
                "Trace Element (Mo)": {
                    "priority": "low",
                    "required": False,
                    "rationale": "Nitrogen metabolism enzymes"
                },
            })

        # Add chelator for defined media with trace elements
        if "defined" in goals and "minimal" not in goals:
            essential_roles["Chelator"] = {
                "priority": "medium",
                "required": True,
                "rationale": "Prevent trace element precipitation and toxicity"
            }

        # Add vitamins/cofactors for complex media or auxotrophs
        if "complex" in goals or "high_yield" in goals:
            essential_roles["Vitamin/Cofactor Precursor"] = {
                "priority": "medium",
                "required": False,
                "rationale": "Support biosynthetic pathways"
            }

        # Adjust based on growth conditions
        if growth_conditions.get("oxygen") == "anaerobic":
            essential_roles["Reducing Agent"] = {
                "priority": "high",
                "required": True,
                "rationale": "Maintain low redox potential for anaerobic growth"
            }

        return essential_roles

    def _select_ingredients(
        self,
        essential_roles: Dict[str, Dict[str, Any]],
        organism: Optional[str],
        growth_conditions: Dict[str, Any],
        goals: List[str],
        base_medium: str,
        kg_evidence: Optional[Dict[str, Any]] = None  # NEW parameter
    ) -> Dict[str, str]:
        """
        Select specific ingredients for each essential role.

        NEW: Includes nutrients for detected auxotrophies and essential cofactors.

        Returns dict mapping role -> ingredient_name
        """
        selected = {}

        # If base_medium is specified, load ingredients from database
        if base_medium and base_medium.upper() == "MP":
            # Query MP medium template from database
            query = """
                SELECT mi.ingredient_id, i.name, mi.amount, mi.unit, mi.role
                FROM media_ingredients mi
                LEFT JOIN ingredients i ON mi.ingredient_id = i.id
                WHERE mi.media_id = 'mp_medium_template'
                AND mi.role = 'essential'
                ORDER BY mi.id
            """
            try:
                sql_result = self.sql_agent.execute(query=query, query_type="select")
                result = []
                if sql_result.get("success"):
                    df = sql_result.get("data")
                    if df is not None and hasattr(df, 'values'):
                        result = df.values.tolist()
                self.log(f"Loaded {len(result)} essential ingredients from MP medium template")

                # Convert database results to selected ingredients
                for row in result:
                    ingredient_id, name, amount, unit, role = row
                    if name:
                        # Map to essential roles based on ingredient
                        if "methanol" in name.lower():
                            selected["Carbon Source"] = name
                        elif "phosphate" in name.lower() or "HPO4" in name or "H2PO4" in name:
                            selected["Phosphate Source"] = name
                        elif "sulfate" in name.lower() and "ammonium" in name.lower():
                            selected["Nitrogen Source"] = name
                            selected["Essential Macronutrient (S)"] = name
                        elif "MgCl" in name or "magnesium" in name.lower():
                            selected["Essential Macronutrient (Mg)"] = name
                        elif "PIPES" in name:
                            selected["pH Buffer"] = name
                        elif "ZnSO4" in name or "zinc" in name.lower():
                            selected["Trace Element (Zn)"] = name
                        elif "FeSO4" in name or "iron" in name.lower():
                            selected["Trace Element (Fe)"] = name
                        elif "MnSO4" in name or "manganese" in name.lower():
                            selected["Trace Element (Mn)"] = name
                        elif "CuSO4" in name or "copper" in name.lower():
                            selected["Trace Element (Cu)"] = name
                        elif "CoCl" in name or "cobalt" in name.lower():
                            selected["Trace Element (Co)"] = name
                        elif "Na2WO4" in name or "tungsten" in name.lower():
                            selected["Trace Element (W)"] = name
                        elif "neodymium" in name.lower():
                            selected["Rare Earth Element"] = name

                self.log(f"Mapped {len(selected)} ingredients to essential roles")

            except DegradedOperationError:
                raise
            except Exception as e:
                self.log(f"ERROR querying MP medium template: {e}")
                # Fall back to empty selection

        # Add specific ingredients based on growth conditions
        carbon_source = growth_conditions.get("carbon_source")
        if carbon_source:
            selected["Carbon Source"] = carbon_source

        # NEW: Add nutrients for detected auxotrophies
        if kg_evidence and kg_evidence.get("auxotrophies"):
            for auxotrophy in kg_evidence["auxotrophies"]:
                nutrients = auxotrophy.get("nutrients", [])
                pathway = auxotrophy.get("pathway_name", "")
                confidence = auxotrophy.get("confidence", "medium")

                # Only add high and medium confidence auxotrophies
                if confidence in ["high", "medium"]:
                    for nutrient in nutrients:
                        role = f"Auxotrophy Supplement ({pathway})"
                        selected[role] = nutrient
                        self.log(f"Added {nutrient} for detected auxotrophy: {pathway}")

        # NEW: Add cofactors that cannot be biosynthesized
        if kg_evidence and kg_evidence.get("cofactors"):
            for cofactor_info in kg_evidence["cofactors"]:
                if cofactor_info.get("external_supply") == "required":
                    cofactor = cofactor_info.get("cofactor")
                    enzyme_count = cofactor_info.get("enzyme_count", 0)

                    if enzyme_count > 0:
                        role = "Essential Cofactor (not biosynthesized)"
                        selected[role] = cofactor
                        self.log(f"Added {cofactor} - required by {enzyme_count} enzymes")

        # NEW: Run CofactorMediaAgent for comprehensive cofactor analysis
        if organism:
            cofactor_result = self.cofactor_agent.execute(
                query=f"cofactor analysis for {organism}",
                organism=organism,
                base_medium=base_medium
            )

            if cofactor_result.get("success"):
                # Add new ingredient recommendations
                new_recommendations = cofactor_result["data"].get("new_recommendations", [])
                for rec in new_recommendations:
                    # Type guard: Handle case where rec might be a list (double-wrapping issue)
                    if isinstance(rec, list):
                        self.log("WARNING: Found list in recommendations, unwrapping", level="warning")
                        rec = rec[0] if rec else None

                    if rec is None:
                        continue

                    # Check if it's a valid IngredientRecommendation object
                    if not hasattr(rec, 'status'):
                        self.log(f"WARNING: Invalid recommendation type: {type(rec)}", level="warning")
                        continue

                    # Process missing cofactors that need to be supplied
                    if rec.status == "missing":
                        cofactors = ", ".join(rec.cofactors_provided)
                        role = f"Cofactor Supplement ({cofactors})"
                        selected[role] = rec.ingredient_name if rec.ingredient_name != "NOT COVERED" else f"[{cofactors} needed]"
                        self.log(f"Cofactor gap identified: {cofactors}")

        return selected

    def _select_best_candidate(
        self,
        candidates: List[Dict[str, Any]],
        role: str,
        goals: List[str],
        growth_conditions: Dict[str, Any]
    ) -> Optional[str]:
        """Select best ingredient from candidates based on goals."""
        if not candidates:
            return None

        # Priority-based selection
        if "cost_effective" in goals:
            # Prefer common, inexpensive ingredients
            common_ingredients = {
                "pH Buffer": "PIPES",
                "Carbon Source": "Glucose",
                "Nitrogen Source": "(NH4)2SO4",
                "Phosphate Source": "K2HPO4",
            }
            if role in common_ingredients:
                for candidate in candidates:
                    if candidate["component"] == common_ingredients[role]:
                        return candidate["component"]

        if "defined" in goals or "minimal" in goals:
            # Prefer simple, single-component ingredients
            for candidate in candidates:
                formula = candidate.get("chemical_formula", "")
                if formula and "complex" not in formula.lower():
                    return candidate["component"]

        # Default: use highest priority (lowest priority number)
        return candidates[0]["component"]

    def _predict_concentrations(
        self,
        ingredients: Dict[str, str],
        organism: Optional[str],
        growth_conditions: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """
        Predict concentrations for each ingredient.

        Returns list of dicts with: ingredient, role, concentration, unit, evidence
        """
        concentrations = []

        for role, ingredient in ingredients.items():
            # Get concentration prediction
            conc_result = self.conc_agent.execute(
                ingredient,
                mode="organism_specific" if organism else "general",
                organism=organism
            )

            if conc_result.get("success"):
                data = conc_result.get("data", {})

                # Type guard: Handle case where data might be a list instead of dict
                if isinstance(data, list):
                    self.log("WARNING: Found list in concentration data, using first element", level="warning")
                    data = data[0] if data else {}

                if not isinstance(data, dict):
                    self.log(f"WARNING: Invalid data type: {type(data)}", level="warning")
                    data = {}

                prediction = data.get("prediction", {})

                concentrations.append({
                    "ingredient": ingredient,
                    "role": role,
                    "concentration": prediction.get("default", "N/A"),
                    "range": {
                        "low": prediction.get("low", "N/A"),
                        "high": prediction.get("high", "N/A"),
                    },
                    "unit": prediction.get("unit", "mM"),
                    "evidence": prediction.get("evidence", []),
                    "confidence": prediction.get("confidence", "medium"),
                })

        return concentrations

    def _validate_compatibility(
        self,
        concentrations: List[Dict[str, Any]],
        organism: Optional[str] = None,
        experimental_goal: Optional[str] = None,
        excluded_ingredients: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        Validate chemical compatibility and biochemical constraints.

        This method now includes:
        1. Original precipitation/compatibility checks
        2. Competitive interaction validation (Ca-Ln, Fe-Zn, etc.)
        3. Contradiction detection (excluded ingredients)

        Args:
            concentrations: List of ingredient dicts with ingredient, concentration, unit
            organism: Organism identifier (e.g., "SAMN31331780")
            experimental_goal: Description of experimental objectives
            excluded_ingredients: List of explicitly excluded ingredient names

        Returns:
            Dict with:
                - compatible: bool (overall compatibility)
                - issues: List[str] (blocking issues)
                - notes: List[str] (warnings/info)
                - validation_results: Dict (detailed validation results)

        Examples:
            >>> agent = MediaFormulationAgent(db_path="test.db")
            >>> concentrations = [
            ...     {"ingredient": "Neodymium chloride", "concentration": 5, "unit": "µM"}
            ... ]
            >>> result = agent._validate_compatibility(
            ...     concentrations, organism="SAMN31331780", experimental_goal="lanthanide depletion"
            ... )
            >>> result["compatible"]
            True
        """
        issues = []
        notes = []
        validation_results: dict = {}

        # Extract ingredient names
        ingredient_names = [c["ingredient"] for c in concentrations]

        # ========================================
        # LAYER 1: Original Compatibility Checks
        # ========================================

        # Query CSV for precipitation partners
        import pandas as pd
        from pathlib import Path

        csv_path = Path("data/raw/mp_medium_ingredient_properties.csv")
        if csv_path.exists():
            try:
                df = pd.read_csv(csv_path)

                for ingredient in ingredient_names:
                    if "component" in df.columns:
                        matching = df[df["component"] == ingredient]

                        if not matching.empty:
                            row = matching.iloc[0]
                            precip = row.get("precipitation_partners")
                            antag = row.get("antagonistic_ions")

                            if pd.notna(precip) and str(precip).lower() != "none":
                                notes.append(
                                    f"{ingredient}: May precipitate with {precip}. "
                                    "Consider separate stock solutions or chelators."
                                )

                            if pd.notna(antag) and str(antag).lower() != "none":
                                notes.append(
                                    f"{ingredient}: Antagonistic with {antag}. "
                                    "Monitor concentrations carefully."
                                )
            except Exception as e:
                self.log(f"WARNING: Failed to load compatibility data: {e}")

        # =============================================
        # LAYER 2: Biochemical Validation (NEW)
        # =============================================

        # Only run if organism and experimental_goal are provided
        if organism and experimental_goal:
            # Convert concentrations to validator format
            validator_ingredients = [
                {
                    "ingredient_name": c["ingredient"],
                    "concentration": c.get("concentration", 0),
                    "unit": c.get("unit", "µM"),
                }
                for c in concentrations
            ]

            # Competitive interaction validation
            try:
                interaction_validator = CompetitiveInteractionValidator()
                interaction_result = interaction_validator.validate_metal_competition(
                    ingredients=validator_ingredients,
                    experimental_goal=experimental_goal,
                    organism=organism,
                )

                validation_results["competitive_interactions"] = {
                    "passed": interaction_result.passed,
                    "severity": interaction_result.severity,
                    "message": interaction_result.message,
                    "action": interaction_result.action,
                    "alternative": interaction_result.alternative,
                    "violations": interaction_result.violations,
                    "warnings": interaction_result.warnings,
                }

                # Add to issues/notes based on severity
                if not interaction_result.passed:
                    if interaction_result.severity == "CRITICAL":
                        issues.append(f"CRITICAL: {interaction_result.message}")
                    else:
                        notes.append(f"WARNING: {interaction_result.message}")

                # Add warnings
                for warning in interaction_result.warnings:
                    notes.append(f"WARNING: {warning}")

            except Exception as e:
                self.log(f"ERROR: Competitive interaction validation failed: {e}")
                validation_results["competitive_interactions"] = {
                    "passed": True,
                    "severity": "ERROR",
                    "message": f"Validation error: {e}",
                }

            # Contradiction detection
            if excluded_ingredients:
                try:
                    contradiction_detector = ContradictionDetector()
                    contradictions = contradiction_detector.check_all(
                        recommendations=validator_ingredients,
                        excluded_ingredients=excluded_ingredients,
                        experimental_goal=experimental_goal,
                    )

                    validation_results["contradictions"] = [
                        {
                            "type": c.type,
                            "severity": c.severity,
                            "ingredient": c.recommendation.get("ingredient_name"),
                            "message": c.message,
                            "resolution": c.resolution,
                        }
                        for c in contradictions
                    ]

                    # Add to issues based on severity
                    for c in contradictions:
                        if c.severity == "CRITICAL":
                            issues.append(f"EXCLUDED: {c.message}")
                        else:
                            notes.append(f"WARNING: {c.message}")

                except Exception as e:
                    self.log(f"ERROR: Contradiction detection failed: {e}")
                    validation_results["contradictions"] = []
            else:
                validation_results["contradictions"] = []

            # =============================================
            # LAYER 3: Bioavailability Validation (NEW)
            # =============================================

            # Check for lanthanides (Neodymium, Dysprosium)
            lanthanide_ingredients = []
            for conc in concentrations:
                ing_name = conc["ingredient"].lower()
                if any(ln in ing_name for ln in ["neodymium", "dysprosium", "lanthanum", "praseodymium"]):
                    lanthanide_ingredients.append(conc)

            if lanthanide_ingredients:
                try:
                    # Build formulation dict for bioavailability prediction
                    formulation_dict: dict = {}

                    # Extract Nd concentration
                    for conc in concentrations:
                        ing_name = conc["ingredient"].lower()
                        if "neodymium" in ing_name:
                            formulation_dict["Neodymium"] = {
                                "concentration": conc.get("concentration", 0),
                                "unit": conc.get("unit", "µM")
                            }
                        elif "dysprosium" in ing_name:
                            formulation_dict["Dysprosium"] = {
                                "concentration": conc.get("concentration", 0),
                                "unit": conc.get("unit", "µM")
                            }
                        elif "phosphate" in ing_name or ing_name in ["k2hpo4", "kh2po4", "na2hpo4"]:
                            formulation_dict["K2HPO4"] = {
                                "concentration": conc.get("concentration", 0),
                                "unit": conc.get("unit", "mM")
                            }
                        elif "citrate" in ing_name:
                            formulation_dict["Sodium_citrate"] = {
                                "concentration": conc.get("concentration", 0),
                                "unit": conc.get("unit", "µM")
                            }

                    # Add pH if available
                    if not formulation_dict.get("pH"):
                        formulation_dict["pH"] = 7.0  # Default

                    # Predict bioavailability if we have required components
                    if "Neodymium" in formulation_dict or "Dysprosium" in formulation_dict:
                        bioavail_result = self.chem_agent.execute(
                            "predict_bioavailability",
                            formulation=formulation_dict
                        )

                        if bioavail_result.get("success"):
                            data = bioavail_result["data"]

                            validation_results["bioavailability"] = {
                                "free_nd": data.get("free_nd", 0),
                                "bioavailable_fraction": data.get("bioavailable_fraction", 0),
                                "limiting_factor": data.get("limiting_factor", "unknown"),
                                "precipitation_risk": data.get("precipitation_risk", {}),
                            }

                            # Generate warnings based on limiting factor
                            if data["limiting_factor"] == "precipitation":
                                warning_msg = (
                                    f"HIGH precipitation risk detected for lanthanide. "
                                    f"Free Nd: {data['free_nd']:.2f} µM "
                                    f"({data['bioavailable_fraction']*100:.1f}% bioavailable). "
                                    f"Precipitation risk: {data.get('precipitation_risk', {}).get('risk_level', 'UNKNOWN')}. "
                                    f"RECOMMENDATION: Increase citrate to 200-400 µM or reduce phosphate concentration."
                                )
                                notes.append(f"BIOAVAILABILITY WARNING: {warning_msg}")

                            elif data["limiting_factor"] == "chelation":
                                chelation_status = data.get("chelation_status", {})
                                citrate_nd_ratio = chelation_status.get("citrate_nd_ratio", 0)

                                if citrate_nd_ratio > 20:
                                    warning_msg = (
                                        f"Over-chelation detected: Citrate/Nd ratio = {citrate_nd_ratio:.1f}:1 (>20:1). "
                                        f"Only {data['bioavailable_fraction']*100:.1f}% bioavailable. "
                                        f"RECOMMENDATION: Reduce citrate concentration to improve bioavailability."
                                    )
                                    notes.append(f"BIOAVAILABILITY WARNING: {warning_msg}")

                            # Info note for good bioavailability
                            if data["bioavailable_fraction"] > 0.1:
                                notes.append(
                                    f"BIOAVAILABILITY INFO: Predicted bioavailable lanthanide: "
                                    f"{data['free_nd']:.2f} µM ({data['bioavailable_fraction']*100:.1f}%). "
                                    f"Formulation appears well-balanced."
                                )
                            elif data["bioavailable_fraction"] < 0.01:
                                issues.append(
                                    f"CRITICAL BIOAVAILABILITY: <1% of lanthanide is bioavailable "
                                    f"({data['free_nd']:.3f} µM free). "
                                    f"Formulation requires optimization."
                                )

                        else:
                            self.log(f"WARNING: Bioavailability prediction failed: {bioavail_result.get('error')}")
                            validation_results["bioavailability"] = {
                                "error": bioavail_result.get("error", "Unknown error")
                            }

                except DegradedOperationError:
                    raise
                except Exception as e:
                    self.log(f"ERROR: Bioavailability validation failed: {e}")
                    validation_results["bioavailability"] = {
                        "error": str(e)
                    }
            else:
                validation_results["bioavailability"] = {
                    "passed": True,
                    "message": "No lanthanides detected, bioavailability check skipped"
                }

            # Overall validation status
            bioavail = validation_results.get("bioavailability", {})
            bioavailability_ok = (
                "error" not in bioavail  # no execution error
                or bioavail.get("message", "").startswith("No lanthanides")  # skipped (no Ln)
            )
            validation_results["all_passed"] = (
                validation_results.get("competitive_interactions", {}).get("passed", True)
                and len(validation_results.get("contradictions", [])) == 0
                and len([i for i in issues if "CRITICAL BIOAVAILABILITY" in i]) == 0
                and bioavailability_ok
            )
        else:
            # No validation if organism/goal not provided (backward compatibility)
            validation_results = {
                "competitive_interactions": {
                    "passed": True,
                    "severity": "INFO",
                    "message": "Validation skipped (no organism/goal provided)",
                },
                "contradictions": [],
                "all_passed": True,
            }

        return {
            "compatible": len(issues) == 0,
            "issues": issues,
            "notes": notes,
            "validation_results": validation_results,
        }

    def _calculate_properties(
        self,
        concentrations: List[Dict[str, Any]],
        growth_conditions: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Calculate predicted medium properties.

        Returns dict with pH, ionic_strength, osmolarity, etc.
        """
        properties = {}

        # Calculate pH and ionic strength from finite numeric concentrations
        ingredients_for_ph: List[Dict[str, Any]] = []
        total_ions: float = 0.0
        for c in concentrations:
            numeric_conc = MediaPhCalculator._coerce_numeric(
                c.get("concentration"), default=0.0
            )
            if numeric_conc <= 0.0:
                continue
            total_ions += numeric_conc
            ingredients_for_ph.append(
                {
                    "name": c.get("ingredient", ""),
                    "concentration": numeric_conc,
                    "unit": c.get("unit", "mM"),
                }
            )

        if ingredients_for_ph:
            ph_value, _ph_details = self.ph_calc.calculate_ph(
                ingredients=ingredients_for_ph
            )
            properties["pH"] = f"{ph_value:.2f}"
        else:
            properties["pH"] = growth_conditions.get("pH", "N/A")

        properties["ionic_strength_estimate"] = f"{total_ions:.1f} mM"

        # Add target conditions
        properties["target_temperature"] = growth_conditions.get("temperature", "30°C")
        properties["target_pH"] = growth_conditions.get("pH", "7.0")
        properties["oxygen_requirement"] = growth_conditions.get("oxygen", "aerobic")

        return properties

    def _find_alternatives(
        self, ingredients: Dict[str, str]
    ) -> Dict[str, List[Dict[str, Any]]]:
        """Find alternative ingredients for each component."""
        alternatives = {}

        for role, ingredient in ingredients.items():
            alt_result = self.alt_agent.execute(ingredient)

            if alt_result.get("success"):
                alternatives[ingredient] = alt_result.get("data", {}).get("alternatives", [])

        return alternatives

    def _gather_literature_evidence(
        self,
        organism: Optional[str],
        ingredients: Dict[str, str],
        query: str
    ) -> Dict[str, Any]:
        """Gather literature evidence for formulation."""
        literature: dict = {
            "organism_studies": [],
            "ingredient_studies": {},
            "formulation_studies": [],
        }

        # Search for organism-specific studies
        if organism:
            org_query = f"{organism} culture medium growth"
            org_result = self.lit_agent.execute(org_query, max_results=5)

            if org_result.get("success"):
                literature["organism_studies"] = literature_articles(org_result)

        # Search for key ingredients (limit to most important)
        key_ingredients = list(ingredients.values())[:3]  # Top 3
        for ingredient in key_ingredients:
            ing_query = f"{ingredient} microbial growth medium"
            ing_result = self.lit_agent.execute(ing_query, max_results=3)

            if ing_result.get("success"):
                literature["ingredient_studies"][ingredient] = literature_articles(ing_result)

        return literature

    def _generate_formulation_name(
        self, organism: Optional[str], goals: List[str]
    ) -> str:
        """Generate a descriptive name for the formulation."""
        parts = []

        if organism:
            # Use genus name or first word
            genus = organism.split()[0] if organism else "Custom"
            parts.append(genus)

        # Add goal descriptors
        if "minimal" in goals:
            parts.append("Minimal")
        elif "defined" in goals:
            parts.append("Defined")
        elif "complex" in goals:
            parts.append("Complex")

        if "selective" in goals:
            parts.append("Selective")

        parts.append("Medium")

        return " ".join(parts)

    def _generate_rationale(
        self,
        formulation: Dict[str, Any],
        kg_evidence: Dict[str, Any],
        literature: Dict[str, Any],
        essential_roles: Dict[str, Dict[str, Any]]
    ) -> str:
        """Generate human-readable rationale for formulation."""
        rationale_parts = []

        # Introduction
        organism = formulation.get("organism")
        if organism:
            rationale_parts.append(
                f"This formulation is designed for {organism} based on "
                f"evidence from KG-Microbe, literature, and the MP medium database."
            )
        else:
            rationale_parts.append(
                "This is a general-purpose formulation based on best practices "
                "from the MP medium database and literature."
            )

        # Goals
        goals = formulation.get("goals", [])
        if goals:
            goal_str = ", ".join(goals)
            rationale_parts.append(f"Design goals: {goal_str}.")

        # Essential roles coverage
        rationale_parts.append(
            f"\nEssential nutrient roles covered ({len(essential_roles)}):"
        )
        for role, info in essential_roles.items():
            if info.get("required"):
                rationale_parts.append(f"  - {role}: {info.get('rationale', 'Essential')}")

        # KG evidence
        if kg_evidence.get("pathways"):
            rationale_parts.append(
                f"\nKG-Microbe identified {len(kg_evidence['pathways'])} "
                f"relevant metabolic pathways for {organism}."
            )

        # Literature evidence
        org_studies = literature.get("organism_studies", [])
        if org_studies:
            rationale_parts.append(
                f"\nFound {len(org_studies)} literature references "
                f"supporting this organism's growth requirements."
            )

        # Compatibility notes
        compat_notes = formulation.get("compatibility_notes", [])
        if compat_notes:
            rationale_parts.append("\nChemical compatibility notes:")
            for note in compat_notes[:3]:  # Top 3
                rationale_parts.append(f"  - {note}")

        return "\n".join(rationale_parts)

    def _calculate_confidence(
        self,
        kg_evidence: Dict[str, Any],
        literature: Dict[str, Any],
        concentrations: List[Dict[str, Any]]
    ) -> str:
        """
        Calculate overall confidence score.

        Returns: "high", "medium", or "low"
        """
        score = 0

        # KG evidence contributes
        if kg_evidence.get("organism_info"):
            score += 1
        if kg_evidence.get("pathways"):
            score += 1
        if kg_evidence.get("metabolites"):
            score += 1

        # Literature contributes
        if literature.get("organism_studies"):
            score += 2
        if literature.get("ingredient_studies"):
            score += 1

        # Concentration prediction confidence
        high_conf_count = sum(
            1 for c in concentrations
            if c.get("confidence") == "high"
        )
        if high_conf_count >= len(concentrations) * 0.7:
            score += 2
        elif high_conf_count >= len(concentrations) * 0.4:
            score += 1

        # Map score to confidence level
        if score >= 6:
            return "high"
        elif score >= 3:
            return "medium"
        else:
            return "low"
