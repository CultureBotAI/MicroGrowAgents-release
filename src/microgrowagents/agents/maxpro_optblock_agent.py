"""Maximum Projection Optimal Design with Blocking Agent.

This agent generates optimal experimental designs using the MaxPro criterion
with support for blocked experiments.

Author: MicroGrowAgents Team
"""

import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import numpy as np
import pandas as pd

from microgrowagents.agents.base_agent import BaseAgent
from microgrowagents.utils.maxpro_optblock import (
    BlockedDesignOptimizer,
    CandidateSetGenerator,
    ExchangeOptimizer,
    MaxProCriterion,
)
from microgrowagents.utils.design_constraints import ConstraintFilter
from microgrowagents.utils.plate_layout import assign_to_96well_plates
from microgrowagents.utils.stock_calculator import calculate_stock_solutions
from microgrowagents.utils.pipetting_protocol import (
    generate_pipetting_protocol,
    create_data_collection_template,
)

#: Where the MaxPro criterion is computed (#1924). "raw" uses each factor's native units, as the
#: archived Round-1 and Round-2 generators did; MaxProCriterion's fixed epsilon then swamps any
#: factor whose range is small. "unit" first scales each factor to [0, 1] by its bounds, as
#: ``microgrowagents design`` does, so every factor counts alike whatever its units; use it for
#: new designs. "raw" stays the default so the archived generators reproduce byte for byte.
CRITERION_SCALES = ("raw", "unit")


def to_criterion_scale(
    values: np.ndarray, bounds: List[tuple], criterion_scale: str
) -> np.ndarray:
    """``values`` on the criterion's scale: unchanged for "raw", scaled to [0, 1] by ``bounds`` for "unit"."""
    if criterion_scale not in CRITERION_SCALES:
        raise ValueError(f"criterion_scale must be one of {CRITERION_SCALES}, got {criterion_scale!r}")
    if criterion_scale == "raw":
        return values
    lower = np.array([low for low, _ in bounds], dtype=float)
    span = np.array([high - low for low, high in bounds], dtype=float)
    if (span <= 0).any():
        raise ValueError("criterion_scale 'unit' needs every factor's max above its min")
    return (np.asarray(values, dtype=float) - lower) / span


def pool_rows(chosen: np.ndarray, searched: np.ndarray, pool: np.ndarray) -> np.ndarray:
    """The rows of ``pool`` whose rows of ``searched`` the optimiser chose, so no value round-trips."""
    if searched is pool:
        return chosen
    index: Dict[bytes, int] = {}
    for position, row in enumerate(searched):
        index.setdefault(row.tobytes(), position)
    try:
        return pool[[index[np.ascontiguousarray(row).tobytes()] for row in chosen]]
    except KeyError as error:
        raise ValueError("an optimised point is not a row of the candidate pool") from error


class MaxProOptBlockAgent(BaseAgent):
    """
    Agent for generating Maximum Projection optimal experimental designs.

    This agent provides superior space-filling experimental designs compared to
    traditional Latin Hypercube Sampling, with support for blocked experiments.

    Supports query types:
    - "generate design": Create unblocked optimal design
    - "optimize blocked": Create blocked design with sequential strategy
    - "evaluate design": Calculate MaxPro criterion for existing design

    Examples:
        >>> agent = MaxProOptBlockAgent()
        [MaxProOptBlockAgent] [INFO] MaxProOptBlockAgent initialized
        >>> factors = [
        ...     {"name": "Temperature", "min": 20, "max": 40},
        ...     {"name": "pH", "min": 6, "max": 8}
        ... ]
        >>> result = agent.run(
        ...     query="generate design",
        ...     n_samples=24,
        ...     factors=factors, seed=42
        ... )
        >>> assert result["success"]
        >>> assert result["data"]["design"].shape == (24, 2)
    """

    def __init__(self, db_path: Optional[Path] = None):
        """
        Initialize MaxProOptBlockAgent.

        Args:
            db_path: Path to DuckDB database (optional, not used for design generation)
        """
        super().__init__(db_path)

        # Initialize core components
        self.criterion = MaxProCriterion(p=None, epsilon=1e-6)
        self.generator = CandidateSetGenerator()
        self.optimizer = ExchangeOptimizer(criterion=self.criterion)
        self.blocker = BlockedDesignOptimizer(criterion=self.criterion)

        self.log("MaxProOptBlockAgent initialized")

    def run(self, query: str, **kwargs) -> Dict[str, Any]:
        """
        Execute experimental design generation based on query.

        Args:
            query: Query string indicating desired operation
            **kwargs: Additional arguments depending on query type

        Returns:
            Dictionary with structure:
                {
                    "success": bool,
                    "data": {...},
                    "metadata": {...},
                    "error": Optional[str]
                }

        Examples:
            >>> agent = MaxProOptBlockAgent()
            [MaxProOptBlockAgent] [INFO] MaxProOptBlockAgent initialized
            >>> factors = [{"name": "X", "min": 0, "max": 1}]
            >>> result = agent.run("generate design", n_samples=10, factors=factors, seed=42)
            >>> result["success"]
            True
        """
        query_lower = query.lower()

        try:
            if "generate design" in query_lower or "generate a design" in query_lower:
                return self._generate_design(**kwargs)
            elif "optimize blocked" in query_lower or "blocked design" in query_lower:
                return self._optimize_blocked_design(**kwargs)
            elif "evaluate" in query_lower or "assess" in query_lower:
                return self._evaluate_design(**kwargs)
            else:
                return {
                    "success": False,
                    "error": f"Unknown query type: '{query}'. "
                             f"Supported: 'generate design', 'optimize blocked', 'evaluate design'"
                }
        except Exception as e:
            self.log(f"Error executing query '{query}': {e}", level="ERROR")
            return {
                "success": False,
                "error": str(e)
            }

    def _generate_design(
        self,
        n_samples: int,
        factors: List[Dict[str, Any]],
        candidate_method: str = "sobol",
        n_candidates_multiplier: int = 20,
        max_iterations: int = 50,
        seed: Optional[int] = None,
        candidate_sample_size: int = 200,
        include_formulations: bool = False,
        include_lab_outputs: bool = False,
        plate_prefix: str = "Plate",
        constraint_filter: Optional[ConstraintFilter] = None,
        n_replicates: int = 1,
        distribute_replicates: bool = True,
        condition_prefix: str = "COND",
        criterion_scale: str = "raw",
        **kwargs
    ) -> Dict[str, Any]:
        """
        Generate an unblocked optimal design with optional replicates.

        Args:
            n_samples: Number of UNIQUE design points to generate
            factors: List of factor definitions with 'name', 'min', 'max'
            candidate_method: Method for candidate generation ('sobol', 'lhs', 'random')
            n_candidates_multiplier: Multiplier for candidate set size
            max_iterations: Maximum optimization iterations
            seed: Random seed for reproducibility
            candidate_sample_size: Number of candidates to sample per iteration (default: 200)
                Provides 4-5× speedup with minimal quality loss
            include_formulations: Whether to format as formulations list
            include_lab_outputs: Whether to include lab-ready outputs (plates, protocols)
            plate_prefix: Prefix for plate IDs (default: "Plate")
            n_replicates: Number of replicates per condition (default: 1, no replicates)
            distribute_replicates: If True, distribute replicates across plates (default: True)
            condition_prefix: Prefix for condition IDs (default: "COND", use "MPOB" for MaxPro OptBlock)
            criterion_scale: "raw" (native units, the default) or "unit" (each factor scaled to
                [0, 1] by its bounds; recommended for new designs). See CRITERION_SCALES.

        Returns:
            Result dictionary with design and metadata
        """
        start_time = time.time()

        # Validate inputs
        if n_samples <= 0:
            raise ValueError(f"n_samples must be positive, got {n_samples}")

        if not factors or len(factors) == 0:
            raise ValueError("factors list cannot be empty")

        # Extract factor information
        factor_names = [f["name"] for f in factors]
        bounds = [(f["min"], f["max"]) for f in factors]
        n_dimensions = len(factors)

        # Generate candidate set
        n_candidates = n_samples * n_candidates_multiplier

        if candidate_method == "sobol":
            candidates = self.generator.generate_sobol(
                n_candidates=n_candidates,
                n_dimensions=n_dimensions,
                bounds=bounds,
                seed=seed
            )
        elif candidate_method == "lhs":
            candidates = self.generator.generate_lhs(
                n_candidates=n_candidates,
                n_dimensions=n_dimensions,
                bounds=bounds,
                seed=seed
            )
        elif candidate_method == "random":
            candidates = self.generator.generate_random(
                n_candidates=n_candidates,
                n_dimensions=n_dimensions,
                bounds=bounds,
                seed=seed
            )
        else:
            raise ValueError(f"Unknown candidate_method: '{candidate_method}'")

        # Apply constraints if provided
        if constraint_filter is not None:
            candidates, filter_stats = constraint_filter.filter_candidates(candidates)
            self.log(f"Constraint filtering: {filter_stats['valid']}/{filter_stats['total']} candidates valid")

            if len(candidates) < n_samples:
                raise ValueError(
                    f"Insufficient valid candidates after constraint filtering: "
                    f"{len(candidates)} available, {n_samples} required. "
                    f"Try increasing n_candidates_multiplier or relaxing constraints."
                )

        # Constraints apply in native units; the criterion is computed on criterion_scale.
        searched = to_criterion_scale(candidates, bounds, criterion_scale)

        # Create initial design
        if seed is not None:
            np.random.seed(seed)
        initial_indices = np.random.choice(len(candidates), size=n_samples, replace=False)
        initial_design = searched[initial_indices]

        # Optimize design
        result = self.optimizer.optimize(
            candidates=searched,
            initial_design=initial_design,
            max_iterations=max_iterations,
            tolerance=1e-8,
            candidate_sample_size=candidate_sample_size
        )

        # Convert to DataFrame, in native units
        design_df = pd.DataFrame(pool_rows(result['design'], searched, candidates), columns=factor_names)

        # Store unique design for metadata
        n_unique_conditions = len(design_df)

        # Expand to replicates if requested
        if n_replicates > 1:
            design_df = self._expand_to_replicates(
                design=design_df,
                n_replicates=n_replicates,
                distribute_across_plates=distribute_replicates,
                condition_prefix=condition_prefix
            )
            self.log(f"Expanded {n_unique_conditions} unique conditions to {len(design_df)} total runs ({n_replicates} replicates)")

        # Prepare output
        data = {
            "design": design_df,
            "maxpro_criterion": float(result['criterion_value']),
            "criterion_scale": criterion_scale,
            "n_unique_conditions": n_unique_conditions,
            "n_replicates": n_replicates,
            "n_total_runs": len(design_df),
            "optimization_history": {
                "n_iterations": result['n_iterations'],
                "converged": result['converged'],
                "history": [float(v) for v in result['history']]
            }
        }

        # Add formulations if requested
        if include_formulations:
            data["formulations"] = self._design_to_formulations(design_df)

        # Add lab outputs if requested
        if include_lab_outputs:
            units = {f["name"]: f.get("unit", "") for f in factors if "unit" in f}
            lab_outputs = self.generate_lab_outputs(
                design=design_df,
                plate_prefix=plate_prefix,
                units=units if units else None
            )
            data["lab_outputs"] = lab_outputs

        metadata = {
            "n_samples": n_samples,
            "n_factors": n_dimensions,
            "candidate_method": candidate_method,
            "n_candidates": n_candidates,
            "execution_time": time.time() - start_time
        }

        return {
            "success": True,
            "data": data,
            "metadata": metadata,
            "error": None
        }

    def _optimize_blocked_design(
        self,
        n_samples: int,
        factors: List[Dict[str, Any]],
        block_sizes: List[int],
        strategy: str = "sequential",
        candidate_method: str = "sobol",
        n_candidates_multiplier: int = 20,
        max_iterations: int = 50,
        seed: Optional[int] = None,
        candidate_sample_size: int = 200,
        include_formulations: bool = False,
        include_lab_outputs: bool = False,
        plate_prefix: str = "Plate",
        constraint_filter: Optional[ConstraintFilter] = None,
        criterion_scale: str = "raw",
        **kwargs
    ) -> Dict[str, Any]:
        """
        Generate a blocked optimal design.

        Args:
            n_samples: Total number of design points
            factors: List of factor definitions
            block_sizes: List of sizes for each block
            strategy: Blocking strategy ('sequential' supported)
            candidate_method: Method for candidate generation
            n_candidates_multiplier: Multiplier for candidate set size
            max_iterations: Maximum optimization iterations per block
            seed: Random seed for reproducibility
            candidate_sample_size: Number of candidates to sample per iteration (default: 200)
                Provides 4-5× speedup with minimal quality loss
            include_formulations: Whether to format as formulations list
            include_lab_outputs: Whether to include lab-ready outputs (plates, protocols)
            plate_prefix: Prefix for plate IDs (default: "Plate")
            criterion_scale: "raw" (native units, the default) or "unit" (each factor scaled to
                [0, 1] by its bounds; recommended for new designs). See CRITERION_SCALES.

        Returns:
            Result dictionary with blocked design and metadata
        """
        start_time = time.time()

        # Validate inputs
        if sum(block_sizes) != n_samples:
            self.log(
                f"Warning: sum(block_sizes)={sum(block_sizes)} != n_samples={n_samples}. "
                f"Adjusting n_samples to {sum(block_sizes)}",
                level="WARNING"
            )
            n_samples = sum(block_sizes)

        if strategy != "sequential":
            raise ValueError(f"Only 'sequential' strategy is currently supported, got '{strategy}'")

        # Extract factor information
        factor_names = [f["name"] for f in factors]
        bounds = [(f["min"], f["max"]) for f in factors]
        n_dimensions = len(factors)

        # Generate candidate set
        n_candidates = n_samples * n_candidates_multiplier

        if candidate_method == "sobol":
            candidates = self.generator.generate_sobol(
                n_candidates=n_candidates,
                n_dimensions=n_dimensions,
                bounds=bounds,
                seed=seed
            )
        elif candidate_method == "lhs":
            candidates = self.generator.generate_lhs(
                n_candidates=n_candidates,
                n_dimensions=n_dimensions,
                bounds=bounds,
                seed=seed
            )
        else:
            candidates = self.generator.generate_random(
                n_candidates=n_candidates,
                n_dimensions=n_dimensions,
                bounds=bounds,
                seed=seed
            )

        # Apply constraints if provided
        if constraint_filter is not None:
            candidates, filter_stats = constraint_filter.filter_candidates(candidates)
            self.log(f"Constraint filtering: {filter_stats['valid']}/{filter_stats['total']} candidates valid")

            if len(candidates) < n_samples:
                raise ValueError(
                    f"Insufficient valid candidates after constraint filtering: "
                    f"{len(candidates)} available, {n_samples} required. "
                    f"Try increasing n_candidates_multiplier or relaxing constraints."
                )

        # Constraints apply in native units; the criterion is computed on criterion_scale.
        searched = to_criterion_scale(candidates, bounds, criterion_scale)

        # Optimize blocks
        result = self.blocker.optimize_sequential(
            candidates=searched,
            block_sizes=block_sizes,
            max_iterations=max_iterations,
            tolerance=1e-8,
            seed=seed,
            candidate_sample_size=candidate_sample_size
        )

        # Convert to DataFrame, in native units
        design_df = pd.DataFrame(pool_rows(result['design'], searched, candidates), columns=factor_names)

        # Convert candidates to DataFrame (for visualization)
        candidates_df = pd.DataFrame(candidates, columns=factor_names)

        # Calculate overall MaxPro criterion, on criterion_scale
        overall_criterion = self.criterion.calculate(result['design'])

        # Prepare output
        data = {
            "design": design_df,
            "candidates": candidates_df,  # Include candidate points for visualization
            "block_labels": result['block_labels'].tolist(),
            "maxpro_criterion": float(overall_criterion),
            "criterion_scale": criterion_scale,
            "optimization_history": {
                "block_criterion_values": [float(v) for v in result['criterion_values']],
                "n_iterations": result['n_iterations'],
                "converged": result['converged']
            }
        }

        # Add formulations if requested
        if include_formulations:
            formulations = self._design_to_formulations(design_df)
            # Add block labels to formulations
            for i, form in enumerate(formulations):
                form["block"] = int(result['block_labels'][i])
            data["formulations"] = formulations

        # Add lab outputs if requested
        if include_lab_outputs:
            units = {f["name"]: f.get("unit", "") for f in factors if "unit" in f}
            lab_outputs = self.generate_lab_outputs(
                design=design_df,
                block_labels=result['block_labels'],
                plate_prefix=plate_prefix,
                units=units if units else None
            )
            data["lab_outputs"] = lab_outputs

        metadata = {
            "n_samples": n_samples,
            "n_factors": n_dimensions,
            "n_blocks": len(block_sizes),
            "block_sizes": block_sizes,
            "blocking_strategy": strategy,
            "candidate_method": candidate_method,
            "execution_time": time.time() - start_time
        }

        return {
            "success": True,
            "data": data,
            "metadata": metadata,
            "error": None
        }

    def _evaluate_design(
        self,
        design: Union[pd.DataFrame, np.ndarray],
        criterion_scale: str = "raw",
        factors: Optional[List[Dict[str, Any]]] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Evaluate MaxPro criterion for an existing design.

        Args:
            design: Design matrix to evaluate (DataFrame or ndarray)
            criterion_scale: "raw" (native units, the default) or "unit" (scaled to [0, 1] by
                the bounds in ``factors``, which "unit" requires). A DataFrame's columns are
                taken in the order of ``factors``; an array's columns must already be in it.
            factors: Factor definitions with 'name', 'min' and 'max'

        Returns:
            Result dictionary with criterion value
        """
        start_time = time.time()

        if criterion_scale not in CRITERION_SCALES:
            raise ValueError(f"criterion_scale must be one of {CRITERION_SCALES}, got {criterion_scale!r}")
        if criterion_scale == "unit" and not factors:
            raise ValueError("criterion_scale 'unit' needs the factors, whose bounds set the scale")

        # Convert to numpy array if DataFrame
        if isinstance(design, pd.DataFrame):
            design_array = (design[[f["name"] for f in factors]] if factors else design).values
        else:
            design_array = design
        if factors:
            design_array = to_criterion_scale(design_array, [(f["min"], f["max"]) for f in factors],
                                              criterion_scale)

        # Calculate criterion
        criterion_value = self.criterion.calculate(design_array)

        data = {
            "maxpro_criterion": float(criterion_value),
            "criterion_scale": criterion_scale,
            "n_samples": design_array.shape[0],
            "n_factors": design_array.shape[1]
        }

        metadata = {
            "execution_time": time.time() - start_time
        }

        return {
            "success": True,
            "data": data,
            "metadata": metadata,
            "error": None
        }

    def _expand_to_replicates(
        self,
        design: pd.DataFrame,
        n_replicates: int,
        distribute_across_plates: bool = True,
        condition_prefix: str = "COND"
    ) -> pd.DataFrame:
        """
        Expand unique conditions to replicates.

        Args:
            design: DataFrame with unique conditions (n_unique × n_factors)
            n_replicates: Number of replicates per condition
            distribute_across_plates: If True, spread replicates across plates
            condition_prefix: Prefix for condition IDs (e.g., "MPOB", "LHS")

        Returns:
            DataFrame with replicated conditions (n_unique*n_replicates rows)
            with additional columns: Condition_ID, MPOB_Condition_Number, Replicate

        Examples:
            >>> agent = MaxProOptBlockAgent()
            [MaxProOptBlockAgent] [INFO] MaxProOptBlockAgent initialized
            >>> design = pd.DataFrame({"X": [1.0, 2.0], "Y": [3.0, 4.0]})
            >>> replicated = agent._expand_to_replicates(design, n_replicates=3)
            >>> len(replicated)
            6
            >>> assert replicated["Replicate"].max() == 3
        """
        replicated_rows = []
        metadata_cols = ['Condition_ID', 'MPOB_Condition_Number', 'Replicate']

        # Remove metadata columns if they exist (shouldn't, but be safe)
        factor_cols = [col for col in design.columns if col not in metadata_cols]

        for idx in range(len(design)):
            condition_num = idx + 1  # 1-indexed
            condition_id = f"{condition_prefix}_{condition_num:03d}"

            for rep in range(1, n_replicates + 1):
                rep_row: dict = {}

                # Add metadata first
                rep_row['Condition_ID'] = condition_id
                rep_row['MPOB_Condition_Number'] = condition_num
                rep_row['Replicate'] = rep

                # Add factor values
                for col in factor_cols:
                    rep_row[col] = design.iloc[idx][col]

                replicated_rows.append(rep_row)

        replicated_df = pd.DataFrame(replicated_rows)

        # Reorder columns: metadata first, then factors
        column_order = ['Condition_ID', 'MPOB_Condition_Number', 'Replicate'] + factor_cols
        replicated_df = replicated_df[column_order]

        # Distribute replicates across plates if requested
        if distribute_across_plates:
            replicated_df = self._distribute_replicates_across_plates(replicated_df)

        return replicated_df

    def _distribute_replicates_across_plates(
        self,
        replicated_df: pd.DataFrame,
        n_plates: Optional[int] = None
    ) -> pd.DataFrame:
        """
        Distribute replicates across plates for plate-to-plate variation measurement.

        Strategy: Assign runs in round-robin fashion across plates to balance
        plate sizes while ensuring each condition appears on multiple plates.

        Args:
            replicated_df: DataFrame with Replicate column
            n_plates: Number of plates (if None, infer from total runs)

        Returns:
            DataFrame with added 'Plate' column

        Examples:
            >>> agent = MaxProOptBlockAgent()
            [MaxProOptBlockAgent] [INFO] MaxProOptBlockAgent initialized
            >>> df = pd.DataFrame({
            ...     "Condition_ID": ["MPOB_001", "MPOB_001", "MPOB_002", "MPOB_002"],
            ...     "Replicate": [1, 2, 1, 2],
            ...     "X": [1.0, 1.0, 2.0, 2.0]
            ... })
            >>> distributed = agent._distribute_replicates_across_plates(df, n_plates=2)
            >>> "Plate" in distributed.columns
            True
        """
        if 'Replicate' not in replicated_df.columns:
            raise ValueError("DataFrame must have 'Replicate' column")

        # Infer number of plates if not specified
        if n_plates is None:
            # Assume 92 wells per plate (96 - 4 for controls)
            n_total = len(replicated_df)
            n_plates = max(1, (n_total + 91) // 92)  # Round up

        # Assign plates in round-robin fashion to balance plate sizes
        # AND ensure each condition appears on multiple plates
        replicated_df = replicated_df.copy()
        plates = []

        # Simple round-robin: assign run i to plate (i % n_plates) + 1
        for i in range(len(replicated_df)):
            plate_num = (i % n_plates) + 1
            plates.append(f"Plate_{plate_num}")

        replicated_df['Plate'] = plates

        return replicated_df

    def _design_to_formulations(self, design_df: pd.DataFrame) -> List[Dict[str, Any]]:
        """
        Convert design DataFrame to list of formulation dictionaries.

        Args:
            design_df: Design matrix as DataFrame

        Returns:
            List of formulation dictionaries
        """
        formulations = []

        for idx, row in design_df.iterrows():
            formulation: Dict[str, Any] = {
                "run_id": int(idx) + 1  # 1-indexed run IDs
            }
            # Add all factor values
            for col in design_df.columns:
                formulation[col] = float(row[col]) if pd.api.types.is_numeric_dtype(design_df[col]) else row[col]

            formulations.append(formulation)

        return formulations

    def generate_lab_outputs(
        self,
        design: pd.DataFrame,
        block_labels: Optional[np.ndarray] = None,
        plate_prefix: str = "Plate",
        units: Optional[Dict[str, str]] = None,
        stock_multiplier: int = 10
    ) -> Dict[str, Any]:
        """
        Generate lab-ready outputs including plate layouts, stocks, and protocols.

        Args:
            design: Design matrix as DataFrame
            block_labels: Optional block assignments
            plate_prefix: Prefix for plate IDs
            units: Optional units for each factor
            stock_multiplier: Stock concentration multiplier (default: 10×)

        Returns:
            Dictionary with plates, stocks, protocol, and data template

        Examples:
            >>> agent = MaxProOptBlockAgent()
            [MaxProOptBlockAgent] [INFO] MaxProOptBlockAgent initialized
            >>> design = pd.DataFrame({"X": [1.0, 2.0, 3.0]})
            >>> outputs = agent.generate_lab_outputs(design)
            >>> "plates" in outputs
            True
            >>> "stocks" in outputs
            True
        """
        # Convert block_labels to list if needed
        block_list = None
        if block_labels is not None:
            block_list = block_labels.tolist() if isinstance(block_labels, np.ndarray) else list(block_labels)

        # Generate plate layouts
        plates = assign_to_96well_plates(
            design=design,
            block_labels=block_list,
            plate_prefix=plate_prefix
        )

        # Calculate stock solutions
        stocks = calculate_stock_solutions(
            design=design,
            stock_multiplier=stock_multiplier,
            units=units
        )

        # Generate pipetting protocol
        protocol = generate_pipetting_protocol(
            design=design,
            plates=plates,
            units=units
        )

        # Generate data collection template
        data_template = create_data_collection_template(plates)

        return {
            "plates": plates,
            "stocks": stocks,
            "pipetting_protocol": protocol,
            "data_collection_template": data_template
        }
