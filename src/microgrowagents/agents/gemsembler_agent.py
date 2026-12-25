"""GEMsembler Agent for genome-scale metabolic modeling.

This agent enables constraint-based quantitative metabolic modeling using:
- Model reconstruction (CarveMe, ModelSEED, gapseq)
- Consensus model assembly
- FBA-based growth prediction
- Auxotrophy detection (quantitative)
- Media optimization

Author: MicroGrowAgents Team
"""

from __future__ import annotations

import logging
import math
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

from microgrowagents._optional import import_optional
from microgrowagents.agents.base_agent import BaseAgent
from microgrowagents.utils.model_cache import ModelCache
from microgrowagents.utils.fasta_extraction import FastaExtractor
from microgrowagents.utils.media_conversion import MediaConverter

logger = logging.getLogger(__name__)


def _cobra():
    """Load COBRApy only when a metabolic-model operation needs it."""
    return import_optional("cobra", "metabolic")


class EssentialityResult(list[str]):
    """List of essential exchange reaction IDs with indeterminate tracking."""

    def __init__(
        self,
        essential: Optional[List[str]] = None,
        *,
        status: str = "complete",
        indeterminate: Optional[List[str]] = None,
        status_by_nutrient: Optional[Dict[str, str]] = None,
    ) -> None:
        super().__init__(essential or [])
        self.status = status
        self.indeterminate: List[str] = list(indeterminate or [])
        self.status_by_nutrient: Dict[str, str] = dict(status_by_nutrient or {})


class GEMsemblerAgent(BaseAgent):
    """
    Agent for genome-scale metabolic modeling using GEMsembler framework.

    Capabilities:
    1. Reconstruct GEMs (CarveMe, ModelSEED, gapseq)
    2. Assemble consensus models
    3. Predict growth via FBA
    4. Detect auxotrophies (FBA-based)
    5. Optimize media formulations
    6. Compare models across tools

    Example:
        >>> agent = GEMsemblerAgent()  # doctest: +SKIP
        >>> result = agent.reconstruct_model(  # doctest: +SKIP
        ...     organism="SAMN31331780",
        ...     tool="carveme"
        ... )
        >>> result["success"]  # doctest: +SKIP
        True
    """

    # Supported reconstruction tools
    SUPPORTED_TOOLS = ["carveme", "modelseed", "gapseq"]

    def __init__(self, db_path: Optional[Path] = None):
        """
        Initialize GEMsembler Agent.

        Args:
            db_path: Path to DuckDB database

        Raises:
            RuntimeError: If BLAST is not installed (required dependency)
        """
        super().__init__(db_path)

        # Initialize utilities
        self.model_cache = ModelCache(db_path=self.db_path)
        self.fasta_extractor = FastaExtractor(db_path=self.db_path)
        self.media_converter = MediaConverter(db_path=self.db_path)

        # Check BLAST installation (REQUIRED)
        if not self._check_blast_installed():
            raise RuntimeError(
                "BLAST is required for GEMsembler Agent. Please install:\n"
                "  macOS:        brew install blast\n"
                "  Ubuntu:       sudo apt-get install ncbi-blast+\n"
                "  Conda:        conda install -c bioconda blast"
            )

        self.log("GEMsemblerAgent initialized successfully")

    def _check_blast_installed(self) -> bool:
        """
        Check if BLAST is installed.

        Returns:
            True if BLAST is available, False otherwise
        """
        try:
            result = subprocess.run(
                ["blastp", "-version"],
                capture_output=True,
                text=True,
                timeout=5
            )
            if result.returncode == 0:
                version = result.stdout.split("\n")[0]
                self.log(f"BLAST found: {version}")
                return True
        except (FileNotFoundError, subprocess.TimeoutExpired):
            pass

        return False

    def run(self, query: str, **kwargs) -> Dict[str, Any]:
        """
        Execute GEMsembler agent query.

        Routes query to appropriate handler based on query type.

        Args:
            query: Query string describing task
            **kwargs: Query-specific parameters

        Returns:
            Dict with success status, data, and metadata

        Example:
            >>> agent = GEMsemblerAgent()  # doctest: +SKIP
            >>> result = agent.run(  # doctest: +SKIP
            ...     "reconstruct metabolic model for SAMN31331780",
            ...     tool="carveme"
            ... )
        """
        # Parse query type from query string or kwargs
        query_lower = query.lower()

        if "reconstruct" in query_lower or "build" in query_lower:
            return self.reconstruct_model(query, **kwargs)
        elif "predict" in query_lower and "growth" in query_lower:
            return self.predict_growth(query, **kwargs)
        elif "consensus" in query_lower or "assemble" in query_lower:
            return self.assemble_consensus(query, **kwargs)
        elif "auxotroph" in query_lower:
            return self.detect_auxotrophies(query, **kwargs)
        elif "compare" in query_lower:
            return self.compare_models(query, **kwargs)
        elif "optimize" in query_lower and "media" in query_lower:
            return self.optimize_media(query, **kwargs)
        else:
            return {
                "success": False,
                "error": f"Unknown query type: {query}. Supported: reconstruct, "
                        f"predict growth, assemble consensus, detect auxotrophy, "
                        f"compare models, optimize media",
                "query": query
            }

    # ==================================================================
    # CORE METHODS - Implement in Phase 2-5
    # ==================================================================

    def reconstruct_model(
        self,
        query: str = "",
        organism: Optional[str] = None,
        tool: str = "carveme",
        universe: Optional[str] = None,
        gapfill: bool = True,
        force: bool = False,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Reconstruct genome-scale metabolic model.

        Args:
            query: Query description (optional)
            organism: Organism name or genome ID
            tool: Reconstruction tool (carveme, modelseed, gapseq)
            universe: Metabolic universe/database (tool-specific)
            gapfill: Enable gap-filling (default: True)
            force: Force reconstruction even if cached model exists

        Returns:
            Dict with:
                success: bool
                data: {
                    model_id: str
                    model_path: Path
                    num_reactions: int
                    num_metabolites: int
                    num_genes: int
                    fba_feasible: bool
                }
                error: Optional error message

        Example:
            >>> agent = GEMsemblerAgent()  # doctest: +SKIP
            >>> result = agent.reconstruct_model(  # doctest: +SKIP
            ...     organism="SAMN31331780",
            ...     tool="carveme"
            ... )
        """
        try:
            # Validate inputs
            if not organism:
                return {
                    "success": False,
                    "error": "organism parameter is required",
                    "query": query
                }

            if tool not in self.SUPPORTED_TOOLS:
                return {
                    "success": False,
                    "error": f"Unsupported tool: {tool}. Supported: {self.SUPPORTED_TOOLS}",
                    "query": query
                }

            # Phase 2: Only CarveMe is implemented
            if tool != "carveme":
                return {
                    "success": False,
                    "error": f"Tool {tool} not yet implemented. Phase 2 supports only CarveMe.",
                    "query": query
                }

            self.log(f"Reconstructing model for {organism} using {tool}")

            # Check cache unless force=True
            if not force and self.model_cache.model_exists(organism, tool):
                self.log(f"Model already exists in cache for {organism}/{tool}")
                metadata = self.model_cache.get_model_metadata(organism, tool)
                if metadata:
                    return {
                        "success": True,
                        "data": {
                            "model_id": metadata["model_id"],
                            "model_path": Path(metadata["file_path"]),
                            "num_reactions": metadata["num_reactions"],
                            "num_metabolites": metadata["num_metabolites"],
                            "num_genes": metadata["num_genes"],
                            "fba_feasible": metadata["fba_feasible"],
                            "max_growth_rate": metadata.get("max_growth_rate", 0.0),
                            "cached": True
                        },
                        "query": query
                    }

            # Extract genome FASTA
            self.log(f"Extracting genome FASTA for {organism}")
            try:
                fasta_path = self.fasta_extractor.extract_genome_fasta(organism)
            except FileNotFoundError as e:
                return {
                    "success": False,
                    "error": f"Genome not found: {str(e)}",
                    "query": query
                }

            # Run CarveMe reconstruction
            self.log("Running CarveMe reconstruction...")
            model_path = self.model_cache.get_model_path(organism, tool)
            model_path.parent.mkdir(parents=True, exist_ok=True)

            result = self._run_carveme(
                fasta_path=fasta_path,
                output_path=model_path,
                universe=universe,
                gapfill=gapfill
            )

            if not result["success"]:
                return {
                    "success": False,
                    "error": f"CarveMe reconstruction failed: {result.get('error', 'Unknown error')}",
                    "query": query
                }

            # Load and validate model
            self.log(f"Loading model from {model_path}")
            try:
                model = _cobra().io.read_sbml_model(str(model_path))
            except Exception as e:
                return {
                    "success": False,
                    "error": f"Failed to load SBML model: {str(e)}",
                    "query": query
                }

            # Get model statistics
            num_reactions = len(model.reactions)
            num_metabolites = len(model.metabolites)
            num_genes = len(model.genes)

            # Validate with FBA
            self.log("Validating model with FBA...")
            fba_result = self._validate_model_fba(model)

            # Save metadata to cache
            model_id = self.model_cache.save_model_metadata(
                genome_id=organism,
                tool=tool,
                file_path=model_path,
                num_reactions=num_reactions,
                num_metabolites=num_metabolites,
                num_genes=num_genes,
                fba_feasible=fba_result["feasible"],
                max_growth_rate=fba_result["growth_rate"],
                reconstruction_params={
                    "universe": universe,
                    "gapfill": gapfill
                }
            )

            self.log(f"✓ Model reconstruction complete: {model_id}")

            return {
                "success": True,
                "data": {
                    "model_id": model_id,
                    "model_path": model_path,
                    "num_reactions": num_reactions,
                    "num_metabolites": num_metabolites,
                    "num_genes": num_genes,
                    "fba_feasible": fba_result["feasible"],
                    "max_growth_rate": fba_result["growth_rate"],
                    "cached": False
                },
                "query": query
            }

        except Exception as e:
            self.log(f"Reconstruction failed: {str(e)}", level="ERROR")
            return {
                "success": False,
                "error": f"Unexpected error: {str(e)}",
                "query": query
            }

    def predict_growth(
        self,
        query: str = "",
        organism: Optional[str] = None,
        media: str = "MP",
        model_id: Optional[str] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Predict growth rate via FBA.

        Args:
            query: Query description (optional)
            organism: Organism name or genome ID
            media: Medium name (e.g., "MP")
            model_id: Specific model ID to use (optional)

        Returns:
            Dict with:
                success: bool
                data: {
                    growth_rate: float (1/h)
                    growth_feasible: bool
                    essential_nutrients: List[str]
                    model_id: str
                    media: str
                }
                error: Optional error message

        Example:
            >>> agent = GEMsemblerAgent()  # doctest: +SKIP
            >>> result = agent.predict_growth(  # doctest: +SKIP
            ...     organism="SAMN31331780",
            ...     media="MP"
            ... )
        """
        try:
            # Validate inputs
            if not organism and not model_id:
                return {
                    "success": False,
                    "error": "Either organism or model_id parameter is required",
                    "query": query
                }

            self.log(f"Predicting growth for {organism or model_id} on {media} medium")

            # Get or load model
            model = None
            final_model_id = model_id

            if model_id:
                # Load specific model by ID
                self.log(f"Loading model {model_id}")
                metadata = self.model_cache.get_model_metadata_by_id(model_id)
                if not metadata:
                    return {
                        "success": False,
                        "error": f"Model {model_id} not found in cache",
                        "query": query
                    }
                model_path = Path(metadata["file_path"])
                if not model_path.exists():
                    return {
                        "success": False,
                        "error": f"Model file not found: {model_path}",
                        "query": query
                    }
                try:
                    model = _cobra().io.read_sbml_model(str(model_path))
                except Exception as e:
                    return {
                        "success": False,
                        "error": f"Failed to load model: {str(e)}",
                        "query": query
                    }
            else:
                # Get model for organism (reconstruct if needed).
                # The top-of-function guard guarantees organism is set whenever
                # model_id is not.
                assert organism is not None
                self.log(f"Getting model for organism {organism}")

                # Check if model exists in cache
                if self.model_cache.model_exists(organism, "carveme"):
                    metadata = self.model_cache.get_model_metadata(organism, "carveme")
                    if metadata:
                        model_path = Path(metadata["file_path"])
                        final_model_id = metadata["model_id"]
                        self.log(f"Using cached model: {final_model_id}")
                        try:
                            model = _cobra().io.read_sbml_model(str(model_path))
                        except Exception as e:
                            return {
                                "success": False,
                                "error": f"Failed to load cached model: {str(e)}",
                                "query": query
                            }

                # If no cached model, reconstruct
                if model is None:
                    self.log("No cached model found, reconstructing...")
                    reconstruct_result = self.reconstruct_model(
                        query=query,
                        organism=organism,
                        tool="carveme"
                    )

                    if not reconstruct_result["success"]:
                        return {
                            "success": False,
                            "error": f"Model reconstruction failed: {reconstruct_result.get('error')}",
                            "query": query
                        }

                    final_model_id = reconstruct_result["data"]["model_id"]
                    model_path = reconstruct_result["data"]["model_path"]
                    try:
                        model = _cobra().io.read_sbml_model(str(model_path))
                    except Exception as e:
                        return {
                            "success": False,
                            "error": f"Failed to load reconstructed model: {str(e)}",
                            "query": query
                        }

            # Get medium constraints
            self.log(f"Converting {media} medium to COBRA constraints")
            try:
                medium_constraints = self.media_converter.get_exchange_constraints(media)
            except Exception as e:
                return {
                    "success": False,
                    "error": f"Failed to convert medium: {str(e)}",
                    "query": query
                }

            # Apply medium to model
            self.log(f"Applying medium constraints ({len(medium_constraints)} compounds)")
            try:
                model.medium = medium_constraints
            except Exception as e:
                return {
                    "success": False,
                    "error": f"Failed to apply medium to model: {str(e)}",
                    "query": query
                }

            # Run FBA optimization
            self.log("Running FBA optimization...")
            try:
                solution = model.optimize()
                obj_val = solution.objective_value
                growth_feasible = (
                    solution.status == "optimal"
                    and obj_val is not None
                    and not math.isnan(float(obj_val))
                )
                growth_rate = float(obj_val) if growth_feasible else 0.0
            except Exception as e:
                return {
                    "success": False,
                    "error": f"FBA optimization failed: {str(e)}",
                    "query": query
                }

            # Identify essential nutrients
            self.log("Identifying essential nutrients...")
            essential_nutrients = self._identify_essential_nutrients(
                model, medium_constraints
            )

            self.log(f"✓ Growth prediction complete: {growth_rate:.3f} 1/h")

            data: Dict[str, Any] = {
                "growth_rate": growth_rate,
                "growth_feasible": growth_feasible,
                "essential_nutrients": essential_nutrients,
                "model_id": final_model_id,
                "media": media,
                "num_medium_components": len(medium_constraints)
            }
            if getattr(essential_nutrients, "status", "complete") == "indeterminate":
                data["essentiality_status"] = "indeterminate"
                data["indeterminate_nutrients"] = list(
                    getattr(essential_nutrients, "indeterminate", [])
                )

            return {
                "success": True,
                "data": data,
                "query": query
            }

        except Exception as e:
            self.log(f"Growth prediction failed: {str(e)}", level="ERROR")
            return {
                "success": False,
                "error": f"Unexpected error: {str(e)}",
                "query": query
            }

    def assemble_consensus(
        self,
        query: str = "",
        organism: Optional[str] = None,
        tools: Optional[List[str]] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Assemble consensus model from multiple tools.

        Args:
            query: Query description (optional)
            organism: Organism name or genome ID
            tools: List of tools to use (default: all 3)

        Returns:
            Dict with:
                success: bool
                data: {
                    consensus_model_id: str
                    individual_models: List[str]
                    num_reactions: int (in consensus)
                    agreement_score: float (0-1)
                }
                error: Optional error message

        Example:
            >>> agent = GEMsemblerAgent()  # doctest: +SKIP
            >>> result = agent.assemble_consensus(  # doctest: +SKIP
            ...     organism="SAMN31331780",
            ...     tools=["carveme", "modelseed"]
            ... )
        """
        # PHASE 4 IMPLEMENTATION PLACEHOLDER
        self.log(f"assemble_consensus called for {organism}")
        return {
            "success": False,
            "error": "Method not yet implemented. Implement in Phase 4.",
            "query": query,
            "params": {"organism": organism, "tools": tools}
        }

    def detect_auxotrophies(
        self,
        query: str = "",
        organism: Optional[str] = None,
        model_id: Optional[str] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Detect auxotrophies via FBA.

        Tests biosynthesis of amino acids, vitamins, and nucleotides.

        Args:
            query: Query description (optional)
            organism: Organism name or genome ID
            model_id: Specific model ID to use (optional)

        Returns:
            Dict with:
                success: bool
                data: {
                    auxotrophies: List[str] (e.g., ["L-leucine", "thiamine"])
                    biosynthetic_capabilities: List[str]
                    model_id: str
                }
                error: Optional error message

        Example:
            >>> agent = GEMsemblerAgent()  # doctest: +SKIP
            >>> result = agent.detect_auxotrophies(  # doctest: +SKIP
            ...     organism="SAMN31331780"
            ... )
        """
        # PHASE 5 IMPLEMENTATION PLACEHOLDER
        self.log(f"detect_auxotrophies called for {organism}")
        return {
            "success": False,
            "error": "Method not yet implemented. Implement in Phase 5.",
            "query": query,
            "params": {"organism": organism}
        }

    def compare_models(
        self,
        query: str = "",
        model_ids: Optional[List[str]] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Compare multiple models.

        Args:
            query: Query description (optional)
            model_ids: List of model IDs to compare

        Returns:
            Dict with:
                success: bool
                data: {
                    comparison: Dict with model statistics
                    shared_reactions: int
                    unique_reactions: Dict[str, int]
                }
                error: Optional error message

        Example:
            >>> agent = GEMsemblerAgent()  # doctest: +SKIP
            >>> result = agent.compare_models(  # doctest: +SKIP
            ...     model_ids=["SAMN31331780_carveme_v1", "SAMN31331780_modelseed_v1"]
            ... )
        """
        # PHASE 4 IMPLEMENTATION PLACEHOLDER
        self.log(f"compare_models called for {len(model_ids or [])} models")
        return {
            "success": False,
            "error": "Method not yet implemented. Implement in Phase 4.",
            "query": query,
            "params": {"model_ids": model_ids}
        }

    def optimize_media(
        self,
        query: str = "",
        organism: Optional[str] = None,
        goals: Optional[List[str]] = None,
        model_id: Optional[str] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Optimize media formulation.

        Uses FBA to minimize ingredient count while maintaining growth.

        Args:
            query: Query description (optional)
            organism: Organism name or genome ID
            goals: Optimization goals (e.g., ["minimal", "cost-effective"])
            model_id: Specific model ID to use (optional)

        Returns:
            Dict with:
                success: bool
                data: {
                    optimized_medium: Dict[str, float]
                    ingredient_count: int
                    predicted_growth_rate: float
                }
                error: Optional error message

        Example:
            >>> agent = GEMsemblerAgent()  # doctest: +SKIP
            >>> result = agent.optimize_media(  # doctest: +SKIP
            ...     organism="SAMN31331780",
            ...     goals=["minimal"]
            ... )
        """
        # PHASE 5 IMPLEMENTATION PLACEHOLDER
        self.log(f"optimize_media called for {organism}")
        return {
            "success": False,
            "error": "Method not yet implemented. Implement in Phase 5.",
            "query": query,
            "params": {"organism": organism, "goals": goals}
        }

    # ==================================================================
    # HELPER METHODS (Phase 2)
    # ==================================================================

    def _run_carveme(
        self,
        fasta_path: Path,
        output_path: Path,
        universe: Optional[str] = None,
        gapfill: bool = True
    ) -> Dict[str, Any]:
        """
        Run CarveMe reconstruction.

        Args:
            fasta_path: Path to genome FASTA file
            output_path: Path for output SBML model
            universe: Metabolic universe (default: BiGG)
            gapfill: Enable gap-filling

        Returns:
            Dict with success status and error message if failed
        """
        try:
            # Build CarveMe command
            cmd = ["carve", str(fasta_path), "-o", str(output_path)]

            if universe:
                cmd.extend(["--universe", universe])

            if gapfill:
                # CarveMe --gapfill requires a medium argument
                # Use M9 (minimal medium) as default for gap-filling
                gapfill_medium = "M9" if isinstance(gapfill, bool) else gapfill
                cmd.extend(["--gapfill", gapfill_medium])

            # Run CarveMe
            self.log(f"Running: {' '.join(cmd)}")
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=1800  # 30 minute timeout
            )

            if result.returncode != 0:
                return {
                    "success": False,
                    "error": f"CarveMe failed with return code {result.returncode}: {result.stderr}"
                }

            if not output_path.exists():
                return {
                    "success": False,
                    "error": f"CarveMe did not produce output file: {output_path}"
                }

            return {"success": True}

        except subprocess.TimeoutExpired:
            return {
                "success": False,
                "error": "CarveMe reconstruction timed out (30 minutes)"
            }
        except FileNotFoundError:
            # Try Docker as fallback
            self.log("CarveMe command not found, trying Docker fallback...")
            try:
                from microgrowagents.utils.docker_carveme import DockerCarveMe
                docker_carveme = DockerCarveMe()
                docker_result = docker_carveme.reconstruct(
                    fasta_path=fasta_path,
                    output_path=output_path,
                    universe=universe,
                    gapfill=gapfill
                )
                return docker_result
            except Exception as docker_error:
                return {
                    "success": False,
                    "error": f"CarveMe not found locally and Docker fallback failed: {str(docker_error)}. Install with: conda install -c bioconda carveme"
                }
        except Exception as e:
            return {
                "success": False,
                "error": f"Unexpected error running CarveMe: {str(e)}"
            }

    def _validate_model_fba(
        self,
        model: Any,
        medium: Optional[Dict[str, float]] = None
    ) -> Dict[str, Any]:
        """
        Validate model with FBA.

        Args:
            model: COBRApy model to validate
            medium: Optional medium constraints (default: complete medium)

        Returns:
            Dict with:
                feasible: bool - Whether FBA finds a solution
                growth_rate: float - Predicted growth rate (1/h)
        """
        try:
            # Set medium if provided
            if medium:
                model.medium = medium

            # Run FBA optimization
            solution = model.optimize()
            obj_val = solution.objective_value

            if (
                solution.status == "optimal"
                and obj_val is not None
                and not math.isnan(float(obj_val))
            ):
                return {
                    "feasible": True,
                    "growth_rate": float(obj_val)
                }
            else:
                self.log(f"FBA status: {solution.status}", level="WARNING")
                return {
                    "feasible": False,
                    "growth_rate": 0.0
                }

        except Exception as e:
            self.log(f"FBA validation failed: {str(e)}", level="ERROR")
            return {
                "feasible": False,
                "growth_rate": 0.0
            }

    def _identify_essential_nutrients(
        self,
        model: Any,
        medium_constraints: Dict[str, float],
        growth_threshold: float = 0.01
    ) -> EssentialityResult:
        """
        Identify essential nutrients in medium.

        Tests each nutrient by removing it and checking if growth is still possible.
        A nutrient is essential if removing it reduces growth below threshold.
        If baseline or a knockout optimization produces a NaN/absent objective or
        a non-conclusive solver status, that nutrient is recorded as indeterminate
        rather than classified as essential.

        Args:
            model: COBRApy model
            medium_constraints: Medium constraints dict
            growth_threshold: Minimum growth rate to consider viable (1/h)

        Returns:
            EssentialityResult (list of essential exchange reaction IDs with
            .status, .indeterminate, and .status_by_nutrient metadata)
        """
        essential: List[str] = []
        indeterminate: List[str] = []
        status_by_nutrient: Dict[str, str] = {}

        # First get baseline growth rate
        try:
            baseline_solution = model.optimize()
            baseline_obj = baseline_solution.objective_value
            valid_baseline_obj = (
                baseline_obj is not None
                and not isinstance(baseline_obj, bool)
                and math.isfinite(float(baseline_obj))
            )
            if baseline_solution.status != "optimal" or not valid_baseline_obj:
                self.log(
                    "Cannot identify essentiality - baseline growth infeasible or indeterminate",
                    level="WARNING",
                )
                return EssentialityResult(
                    [],
                    status="indeterminate",
                    indeterminate=list(medium_constraints.keys()),
                    status_by_nutrient={
                        rxn_id: "indeterminate" for rxn_id in medium_constraints
                    },
                )
            baseline_growth = float(baseline_obj)
        except Exception as e:
            self.log(f"Failed to get baseline growth: {str(e)}", level="WARNING")
            return EssentialityResult(
                [],
                status="indeterminate",
                indeterminate=list(medium_constraints.keys()),
                status_by_nutrient={
                    rxn_id: "indeterminate" for rxn_id in medium_constraints
                },
            )

        # Test each nutrient
        for exchange_rxn in medium_constraints.keys():
            # Create modified medium without this nutrient
            test_medium = medium_constraints.copy()
            test_medium[exchange_rxn] = 0.0  # Block this nutrient

            try:
                # Apply modified medium
                with model:  # Context manager to revert changes
                    model.medium = test_medium
                    solution = model.optimize()
                    sol_obj = solution.objective_value
                    valid_sol_obj = (
                        sol_obj is not None
                        and not isinstance(sol_obj, bool)
                        and math.isfinite(float(sol_obj))
                    )

                    if not valid_sol_obj or solution.status not in (
                        "optimal",
                        "infeasible",
                    ):
                        self.log(
                            f"Nutrient essentiality indeterminate for {exchange_rxn} "
                            f"(status={solution.status}, objective={sol_obj})",
                            level="WARNING",
                        )
                        indeterminate.append(exchange_rxn)
                        status_by_nutrient[exchange_rxn] = "indeterminate"
                    elif (
                        solution.status == "infeasible"
                        or float(sol_obj) < growth_threshold
                        or float(sol_obj) < (baseline_growth * 0.1)
                    ):
                        essential.append(exchange_rxn)
                        status_by_nutrient[exchange_rxn] = "essential"
                    else:
                        status_by_nutrient[exchange_rxn] = "non_essential"

            except Exception as e:
                self.log(
                    f"Nutrient essentiality indeterminate for {exchange_rxn}: {str(e)}",
                    level="WARNING",
                )
                indeterminate.append(exchange_rxn)
                status_by_nutrient[exchange_rxn] = "indeterminate"

        return EssentialityResult(
            essential,
            status="indeterminate" if indeterminate else "complete",
            indeterminate=indeterminate,
            status_by_nutrient=status_by_nutrient,
        )

