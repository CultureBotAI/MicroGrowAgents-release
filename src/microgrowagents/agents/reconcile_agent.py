"""
ReconcileAgent for comparing experimental growth results against predictions.

Compares and reconciles experimental growth results (OD600 measurements) against
predictions from multiple data sources:
- Genome annotations (auxotrophy predictions)
- FBA metabolic models (growth rates)
- GapMind pathway analysis (biosynthetic gaps)
- Literature expectations (published growth conditions)

The agent produces structured reports identifying discrepancies, proposing
rationales, and suggesting solutions.

Author: MicroGrowAgents Team
"""

import logging
from pathlib import Path
from typing import Any, ClassVar, Dict, Optional

import numpy as np
import pandas as pd

from microgrowagents.agents.base_agent import BaseAgent
from microgrowagents.utils.reconciliation_utils import (
    calculate_agreement_score,
    calculate_confidence_score,
    classify_discrepancy,
    classify_growth,
    generate_rationale,
    load_experimental_data,
)

logger = logging.getLogger(__name__)


# EXPERIMENTAL: excluded from the v1.0.0 manuscript-release capability set —
# defaults to use_real_predictions=False (placeholder inputs) and its real path
# needs the held-back GapMind + GEMsembler auxotrophy; no reconciliation result
# artifact exists. See docs/MANUSCRIPT_RELEASE_FUNCTIONALITY_AUDIT.md. Re-enable post-release.
class ReconcileAgent(BaseAgent):
    """
    Compare and reconcile experimental growth results against predictions
    from genome annotations, metabolic models, pathway analysis, and literature.

    Multi-granularity analysis:
    - Condition-level: Compare 69 media formulations
    - Ingredient-level: Analyze individual ingredient effects
    - Organism-level: Evaluate auxotrophy and pathway predictions

    Example:
        >>> agent = ReconcileAgent()
        >>> result = agent.execute(
        ...     query="comprehensive reconciliation",
        ...     experimental_data_path="outputs/experimental_analysis/v10_results.tsv",
        ...     organism="SAMN31331780"
        ... )
        >>> result["success"]
        True
    """

    #: Held back from the v1.0.0 release; see the # EXPERIMENTAL note above (#792).
    EXPERIMENTAL: ClassVar[bool] = True

    def __init__(
        self,
        db_path: Optional[Path] = None,
        enable_provenance: bool = True,
        use_real_predictions: bool = False
    ):
        """
        Initialize ReconcileAgent.

        Args:
            db_path: Path to DuckDB database
            enable_provenance: Enable provenance tracking
            use_real_predictions: Use real sub-agent predictions instead of placeholders
        """
        super().__init__(db_path, enable_provenance)

        # Initialize sub-agents (lazy loading to avoid circular imports)
        self._genome_agent = None
        self._fba_agent = None
        self._gapmind_agent = None
        self._literature_agent = None
        self._sql_agent = None

        # Cache for experimental data
        self.experimental_data: Optional[pd.DataFrame] = None

        # Control flag for real vs placeholder predictions
        self.use_real_predictions = use_real_predictions

    def _init_subagents(self):
        """Lazy initialization of sub-agents."""
        from microgrowagents.agents.genome_function_agent import GenomeFunctionAgent
        from microgrowagents.agents.gemsembler_agent import GEMsemblerAgent
        from microgrowagents.agents.gapmind_agent import GapMindAgent
        from microgrowagents.agents.literature_agent import LiteratureAgent
        from microgrowagents.agents.sql_agent import SQLAgent

        # Only initialize agents that haven't been set (e.g., for testing)
        if self._genome_agent is None:
            self._genome_agent = GenomeFunctionAgent(self.db_path)
        if self._fba_agent is None:
            self._fba_agent = GEMsemblerAgent(self.db_path)
        if self._gapmind_agent is None:
            self._gapmind_agent = GapMindAgent(self.db_path)
        if self._literature_agent is None:
            self._literature_agent = LiteratureAgent(self.db_path)
        if self._sql_agent is None:
            self._sql_agent = SQLAgent(self.db_path)

    @property
    def genome_agent(self):
        """Get GenomeFunctionAgent (lazy initialization)."""
        self._init_subagents()
        return self._genome_agent

    @property
    def fba_agent(self):
        """Get GEMsemblerAgent (lazy initialization)."""
        self._init_subagents()
        return self._fba_agent

    @property
    def gapmind_agent(self):
        """Get GapMindAgent (lazy initialization)."""
        self._init_subagents()
        return self._gapmind_agent

    @property
    def literature_agent(self):
        """Get LiteratureAgent (lazy initialization)."""
        self._init_subagents()
        return self._literature_agent

    @property
    def sql_agent(self):
        """Get SQLAgent (lazy initialization)."""
        self._init_subagents()
        return self._sql_agent

    def run(self, query: str, **kwargs) -> Dict[str, Any]:
        """
        Route queries to appropriate reconciliation method.

        Args:
            query: Query describing reconciliation type
            **kwargs: Parameters for reconciliation method

        Returns:
            Dictionary with reconciliation results

        Example:
            >>> agent = ReconcileAgent()
            >>> result = agent.execute(
            ...     query="condition level reconciliation",
            ...     experimental_data_path="outputs/experimental_analysis/v10_results.tsv",
            ...     organism="SAMN31331780"
            ... )
        """
        query_lower = query.lower()

        if "condition" in query_lower and "level" in query_lower:
            return self._reconcile_conditions(**kwargs)
        elif "ingredient" in query_lower and "effect" in query_lower:
            return self._reconcile_ingredient_effects(**kwargs)
        elif "organism" in query_lower or "auxotroph" in query_lower:
            return self._reconcile_organism_requirements(**kwargs)
        elif "comprehensive" in query_lower or "full" in query_lower:
            return self._comprehensive_reconciliation(**kwargs)
        else:
            return {
                "success": False,
                "error": (
                    "Unknown reconciliation type. Use: 'condition level', "
                    "'ingredient effects', 'organism requirements', or 'comprehensive'"
                ),
                "query": query
            }

    def _load_experimental_data(
        self,
        experimental_data_path: str,
        source_data_id: Optional[str] = None
    ) -> pd.DataFrame:
        """
        Load and cache experimental data.

        Args:
            experimental_data_path: Path to experimental data file or directory
            source_data_id: Optional source data ID for prefixing

        Returns:
            DataFrame with experimental results
        """
        if self.experimental_data is None:
            self.log(f"Loading experimental data from {experimental_data_path}")
            self.experimental_data = load_experimental_data(
                experimental_data_path,
                source_data_id
            )
            self.log(f"Loaded {len(self.experimental_data)} conditions")

        return self.experimental_data

    def _reconcile_conditions(
        self,
        experimental_data_path: str,
        organism: str,
        source_data_id: Optional[str] = None,
        output_dir: str = "outputs/reconciliation",
        growth_threshold: float = 0.1
    ) -> Dict[str, Any]:
        """
        Compare experimental growth results against predictions for all conditions.

        For each condition (MPOB_001 to MPOB_069):
        1. Load experimental OD600 results
        2. Get FBA growth rate prediction for that media composition
        3. Get genome-based auxotrophy predictions
        4. Get GapMind pathway completeness
        5. Search literature for similar conditions
        6. Compute agreement metrics
        7. Identify discrepancies and propose rationales

        Args:
            experimental_data_path: Path to replicate_statistics.tsv
            organism: Organism ID (SAMN format)
            source_data_id: Source experimental data ID for prefixing
            output_dir: Output directory for results
            growth_threshold: OD600 threshold for growth classification

        Returns:
            Dictionary with:
                - success: True if completed
                - discrepancies: List of condition-level discrepancies
                - agreement_scores: Dict of agreement scores per data source
                - output_files: Dict of output file paths
        """
        try:
            # Load experimental data
            exp_data = self._load_experimental_data(experimental_data_path, source_data_id)

            self.log("Starting condition-level reconciliation")
            self.log(f"Analyzing {len(exp_data)} conditions for organism {organism}")

            discrepancies = []
            predictions_by_source: dict = {
                "FBA": [],
                "Genome": [],
                "GapMind": [],
            }
            observed = []

            # Analyze each condition
            for idx, row in exp_data.iterrows():
                condition_id = row["Condition_ID"]
                max_od = row.get("max_OD600_norm", 0.0)
                obs_growth = classify_growth(max_od, growth_threshold)
                observed.append(obs_growth)

                self.log(f"Analyzing condition {condition_id} (OD={max_od:.3f})")

                # Extract media composition
                media_composition = self._extract_media_composition(row)

                # Get predictions from each source (simplified for now)
                # TODO: Implement actual prediction gathering from sub-agents

                # For now, use placeholder logic
                fba_pred = self._get_fba_prediction(organism, media_composition)
                genome_pred = self._get_genome_prediction(organism, media_composition)
                gapmind_pred = self._get_gapmind_prediction(organism, media_composition)

                predictions_by_source["FBA"].append(fba_pred)
                predictions_by_source["Genome"].append(genome_pred)
                predictions_by_source["GapMind"].append(gapmind_pred)

                # Check for discrepancies
                for source, prediction in [
                    ("FBA", fba_pred),
                    ("Genome", genome_pred),
                    ("GapMind", gapmind_pred)
                ]:
                    if prediction != obs_growth:
                        disc_type, severity = classify_discrepancy(
                            prediction,
                            obs_growth,
                            predicted_value=None,
                            observed_value=max_od
                        )

                        context = {
                            "condition_id": condition_id,
                            "media_composition": media_composition,
                            "organism": organism,
                            "data_source": source
                        }
                        rationale, solution = generate_rationale(disc_type, context)

                        discrepancies.append({
                            "condition_id": condition_id,
                            "experimental_od": max_od,
                            "data_source": source,
                            "predicted_growth": prediction,
                            "observed_growth": obs_growth,
                            "discrepancy_type": disc_type,
                            "severity": severity,
                            "rationale": rationale,
                            "solution": solution
                        })

            # Calculate agreement scores
            agreement_scores = {}
            for source, predictions in predictions_by_source.items():
                scores = calculate_agreement_score(predictions, observed)
                agreement_scores[source] = scores

            self.log(f"Found {len(discrepancies)} discrepancies")
            self.log(f"Agreement scores: {agreement_scores}")

            # Create output directory
            output_path = Path(output_dir)
            output_path.mkdir(parents=True, exist_ok=True)

            # Save discrepancies to TSV
            prefix = source_data_id or "reconciliation"
            disc_file = output_path / f"{prefix}_condition_discrepancies.tsv"
            if discrepancies:
                disc_df = pd.DataFrame(discrepancies)
                disc_df.to_csv(disc_file, sep="\t", index=False)
                self.log(f"Saved discrepancies to {disc_file}")

            return {
                "success": True,
                "discrepancies": discrepancies,
                "discrepancy_count": len(discrepancies),
                "agreement_scores": agreement_scores,
                "output_files": {
                    "condition_discrepancies": str(disc_file)
                }
            }

        except Exception as e:
            logger.exception("Error in condition-level reconciliation")
            return {
                "success": False,
                "error": str(e)
            }

    def _reconcile_ingredient_effects(
        self,
        experimental_data_path: str,
        organism: str,
        ingredient: str,
        source_data_id: Optional[str] = None,
        output_dir: str = "outputs/reconciliation"
    ) -> Dict[str, Any]:
        """
        Analyze ingredient effect predictions vs experimental dose-response.

        Args:
            experimental_data_path: Path to experimental data
            organism: Organism ID
            ingredient: Ingredient name (e.g., "Methanol_mM")
            source_data_id: Source data ID for prefixing
            output_dir: Output directory for results

        Returns:
            Dictionary with ingredient-specific discrepancy analysis
        """
        try:
            exp_data = self._load_experimental_data(experimental_data_path, source_data_id)

            self.log(f"Analyzing ingredient effect for {ingredient}")

            # Extract ingredient concentration vs OD600
            if ingredient not in exp_data.columns:
                return {
                    "success": False,
                    "error": f"Ingredient {ingredient} not found in experimental data"
                }

            # Simple dose-response analysis
            concentrations = exp_data[ingredient].values
            od_values = exp_data["max_OD600_norm"].values

            # Find optimal range (OD > threshold)
            growth_mask = od_values > 0.1
            if np.any(growth_mask):
                optimal_concs = concentrations[growth_mask]
                optimal_range = (np.min(optimal_concs), np.max(optimal_concs))
            else:
                optimal_range = None

            self.log(f"Optimal concentration range: {optimal_range}")

            return {
                "success": True,
                "ingredient": ingredient,
                "optimal_range": optimal_range,
                "dose_response": {
                    "concentrations": concentrations.tolist(),
                    "od_values": od_values.tolist()
                }
            }

        except Exception as e:
            logger.exception("Error in ingredient effects reconciliation")
            return {
                "success": False,
                "error": str(e)
            }

    def _reconcile_organism_requirements(
        self,
        experimental_data_path: str,
        organism: str,
        source_data_id: Optional[str] = None,
        output_dir: str = "outputs/reconciliation"
    ) -> Dict[str, Any]:
        """
        Compare organism-level biosynthetic capability predictions vs growth patterns.

        Args:
            experimental_data_path: Path to experimental data
            organism: Organism ID
            source_data_id: Source data ID for prefixing
            output_dir: Output directory for results

        Returns:
            Dictionary with organism requirement validation report
        """
        try:
            # Load to validate the path/inputs; auxotrophy validation below is a
            # stub (see TODO), so the returned data is not consumed yet.
            self._load_experimental_data(experimental_data_path, source_data_id)

            self.log(f"Analyzing organism requirements for {organism}")

            # Placeholder for auxotrophy validation
            # TODO: Implement actual auxotrophy validation logic

            confirmed_auxotrophies: list = []
            refuted_auxotrophies: list = []

            return {
                "success": True,
                "organism": organism,
                "confirmed_auxotrophies": confirmed_auxotrophies,
                "refuted_auxotrophies": refuted_auxotrophies
            }

        except Exception as e:
            logger.exception("Error in organism requirements reconciliation")
            return {
                "success": False,
                "error": str(e)
            }

    def _comprehensive_reconciliation(
        self,
        experimental_data_path: str,
        organism: str,
        source_data_id: Optional[str] = None,
        output_dir: str = "outputs/reconciliation",
        include_literature: bool = True
    ) -> Dict[str, Any]:
        """
        Execute all three reconciliation analyses and generate integrated report.

        Args:
            experimental_data_path: Path to experimental data
            organism: Organism ID
            source_data_id: Source data ID for prefixing
            output_dir: Output directory for results
            include_literature: Whether to include literature search

        Returns:
            Comprehensive reconciliation report
        """
        try:
            self.log("Starting comprehensive reconciliation")

            # Run all analyses
            condition_result = self._reconcile_conditions(
                experimental_data_path,
                organism,
                source_data_id,
                output_dir
            )

            organism_result = self._reconcile_organism_requirements(
                experimental_data_path,
                organism,
                source_data_id,
                output_dir
            )

            # Calculate data source reliability scores
            agreement_scores = condition_result.get("agreement_scores", {})
            reliability_scores = {}
            for source, scores in agreement_scores.items():
                agreement_rate = scores.get("agreement_rate", 0.0)
                # Cross-validation placeholder
                cross_val = {k: v.get("agreement_rate", 0.0)
                            for k, v in agreement_scores.items() if k != source}
                confidence = calculate_confidence_score(agreement_rate, cross_val)
                reliability_scores[source] = {
                    "agreement_rate": agreement_rate,
                    "confidence_score": confidence,
                    "reliability": self._classify_reliability(confidence)
                }

            self.log("Comprehensive reconciliation complete")
            self.log(f"Reliability scores: {reliability_scores}")

            return {
                "success": True,
                "condition_analysis": condition_result,
                "organism_analysis": organism_result,
                "reliability_scores": reliability_scores,
                "output_dir": output_dir
            }

        except Exception as e:
            logger.exception("Error in comprehensive reconciliation")
            return {
                "success": False,
                "error": str(e)
            }

    # ==================================================================
    # HELPER METHODS
    # ==================================================================

    def _extract_media_composition(self, row: pd.Series) -> Dict[str, float]:
        """
        Extract media composition from experimental data row.

        Args:
            row: Experimental data row

        Returns:
            Dictionary of ingredient name -> concentration
        """
        media_cols = [
            "Total_Phosphate_mM_first",
            "(NH4)2SO4_mM_first",
            "CoCl2_first",
            "Succinate_mM_first",
            "Methanol_mM_first",
            "PQQ_first"
        ]

        composition = {}
        for col in media_cols:
            if col in row:
                # Simplify column names
                simple_name = col.replace("_first", "").replace("_mM", "")
                composition[simple_name] = float(row[col])

        return composition

    def _get_fba_prediction(
        self,
        organism: str,
        media_composition: Dict[str, float]
    ) -> bool:
        """
        Get FBA growth prediction.

        Uses real predictions if use_real_predictions=True, otherwise uses placeholder.

        Args:
            organism: Organism ID
            media_composition: Media ingredient concentrations

        Returns:
            True if growth predicted, False otherwise
        """
        return self._get_fba_prediction_with_fallback(organism, media_composition)

    def _get_genome_prediction(
        self,
        organism: str,
        media_composition: Dict[str, float]
    ) -> bool:
        """
        Get genome-based growth prediction.

        Uses real predictions if use_real_predictions=True, otherwise uses placeholder.

        Args:
            organism: Organism ID
            media_composition: Media ingredient concentrations

        Returns:
            True if growth predicted, False otherwise
        """
        return self._get_genome_prediction_with_fallback(organism, media_composition)

    def _get_gapmind_prediction(
        self,
        organism: str,
        media_composition: Dict[str, float]
    ) -> bool:
        """
        Get GapMind pathway prediction.

        Uses real predictions if use_real_predictions=True, otherwise uses placeholder.

        Args:
            organism: Organism ID
            media_composition: Media ingredient concentrations

        Returns:
            True if growth predicted, False otherwise
        """
        return self._get_gapmind_prediction_with_fallback(organism, media_composition)

    def _classify_reliability(self, confidence: float) -> str:
        """
        Classify reliability based on confidence score.

        Args:
            confidence: Confidence score (0-1)

        Returns:
            Reliability classification: "High", "Medium", or "Low"
        """
        if confidence >= 0.8:
            return "High"
        elif confidence >= 0.5:
            return "Medium"
        else:
            return "Low"

    # ==================================================================
    # REAL PREDICTION METHODS (Phase 2)
    # ==================================================================

    def _get_fba_prediction_real(
        self,
        organism: str,
        media_composition: Dict[str, float]
    ) -> bool:
        """
        Get real FBA growth prediction from GEMsemblerAgent.

        Args:
            organism: Organism ID
            media_composition: Media ingredient concentrations

        Returns:
            True if growth predicted, False otherwise
        """
        try:
            result = self.fba_agent.execute(
                query="predict growth",
                organism=organism,
                media="custom",  # Use custom media
                # TODO: Convert media_composition to FBA format
            )

            if result.get("success"):
                growth_rate = result.get("data", {}).get("growth_rate", 0.0)
                # Threshold: growth_rate > 0.01 1/h
                return growth_rate > 0.01
            else:
                self.log(f"FBA prediction failed: {result.get('error')}", level="WARNING")
                return False

        except Exception as e:
            self.log(f"Error in FBA prediction: {e}", level="ERROR")
            return False

    def _get_genome_prediction_real(
        self,
        organism: str,
        media_composition: Dict[str, float]
    ) -> bool:
        """
        Get real genome-based growth prediction from GenomeFunctionAgent.

        Args:
            organism: Organism ID
            media_composition: Media ingredient concentrations

        Returns:
            True if growth predicted, False otherwise
        """
        try:
            result = self.genome_agent.execute(
                query="detect auxotrophies",
                organism=organism
            )

            if result.get("success"):
                auxotrophies = result.get("data", {}).get("auxotrophies", [])

                # Check if any auxotrophic nutrients are missing from media
                for auxo in auxotrophies:
                    required_nutrients = auxo.get("nutrients", [])

                    # Simplify nutrient names for matching
                    # (e.g., "L-methionine" -> "methionine", "Met")
                    media_ingredients = [k.lower() for k in media_composition.keys()]

                    for nutrient in required_nutrients:
                        nutrient_lower = nutrient.lower()
                        # Check if nutrient or abbreviation is in media
                        found = any(
                            nutrient_lower in ing or ing in nutrient_lower
                            for ing in media_ingredients
                        )

                        if not found:
                            # Required nutrient missing -> predict no growth
                            return False

                # All required nutrients present -> predict growth
                return True
            else:
                self.log(f"Genome prediction failed: {result.get('error')}", level="WARNING")
                return True  # Assume prototroph on failure

        except Exception as e:
            self.log(f"Error in genome prediction: {e}", level="ERROR")
            return True  # Assume prototroph on error

    def _get_gapmind_prediction_real(
        self,
        organism: str,
        media_composition: Dict[str, float]
    ) -> bool:
        """
        Get real GapMind pathway prediction from GapMindAgent.

        Args:
            organism: Organism ID
            media_composition: Media ingredient concentrations

        Returns:
            True if growth predicted, False otherwise
        """
        try:
            # Use analyze_amino_acid_pathways directly
            result = self.gapmind_agent.analyze_amino_acid_pathways(
                organism=organism
            )

            if result.get("success"):
                gaps = result.get("data", {}).get("gaps", [])

                # Check if gap nutrients are provided in media
                media_ingredients = [k.lower() for k in media_composition.keys()]

                for gap_nutrient in gaps:
                    gap_lower = gap_nutrient.lower()
                    # Check if gap nutrient is in media
                    found = any(
                        gap_lower in ing or ing in gap_lower
                        for ing in media_ingredients
                    )

                    if not found:
                        # Gap nutrient missing -> predict no growth
                        return False

                # All gap nutrients provided -> predict growth
                return True
            else:
                self.log(f"GapMind prediction failed: {result.get('error')}", level="WARNING")
                return True  # Assume complete pathways on failure

        except Exception as e:
            self.log(f"Error in GapMind prediction: {e}", level="ERROR")
            return True  # Assume complete pathways on error

    def _get_genome_prediction_with_fallback(
        self,
        organism: str,
        media_composition: Dict[str, float]
    ) -> bool:
        """
        Get genome prediction with fallback to placeholder on error.

        Args:
            organism: Organism ID
            media_composition: Media ingredient concentrations

        Returns:
            True if growth predicted, False otherwise
        """
        if self.use_real_predictions:
            try:
                return self._get_genome_prediction_real(organism, media_composition)
            except Exception as e:
                self.log(f"Real genome prediction failed, using placeholder: {e}", level="WARNING")

        # Fallback to placeholder
        return True  # Assume prototroph

    def _get_fba_prediction_with_fallback(
        self,
        organism: str,
        media_composition: Dict[str, float]
    ) -> bool:
        """
        Get FBA prediction with fallback to placeholder on error.

        Args:
            organism: Organism ID
            media_composition: Media ingredient concentrations

        Returns:
            True if growth predicted, False otherwise
        """
        if self.use_real_predictions:
            try:
                return self._get_fba_prediction_real(organism, media_composition)
            except Exception as e:
                self.log(f"Real FBA prediction failed, using placeholder: {e}", level="WARNING")

        # Fallback to placeholder
        has_carbon = media_composition.get("Methanol", 0) > 0 or \
                     media_composition.get("Succinate", 0) > 0
        return has_carbon

    def _get_gapmind_prediction_with_fallback(
        self,
        organism: str,
        media_composition: Dict[str, float]
    ) -> bool:
        """
        Get GapMind prediction with fallback to placeholder on error.

        Args:
            organism: Organism ID
            media_composition: Media ingredient concentrations

        Returns:
            True if growth predicted, False otherwise
        """
        if self.use_real_predictions:
            try:
                return self._get_gapmind_prediction_real(organism, media_composition)
            except Exception as e:
                self.log(f"Real GapMind prediction failed, using placeholder: {e}", level="WARNING")

        # Fallback to placeholder
        return True  # Assume complete pathways
