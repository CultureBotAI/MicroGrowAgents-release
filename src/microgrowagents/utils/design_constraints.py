"""Constraint filtering for experimental design.

This module provides tools for filtering candidate designs based on
experimental constraints like osmolarity, C:N ratio, and precipitation.

Constraints are applied to candidate sets before optimization to ensure
only valid, experimentally feasible designs are considered.
"""

from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np


class ConstraintFilter:
    """
    Filter for applying experimental constraints to candidate designs.

    Constraints are functions that take a candidate array and return a boolean
    mask indicating which candidates satisfy the constraint.

    Examples:
        >>> filter = ConstraintFilter()
        >>> def simple_constraint(candidates, factor_indices):
        ...     return candidates[:, factor_indices[0]] > 0.5
        >>> filter.add_constraint(simple_constraint, "test", factor_indices=[0])
        >>> candidates = np.array([[0.3], [0.7]])
        >>> valid, stats = filter.filter_candidates(candidates)
        >>> len(valid)
        1
    """

    def __init__(self):
        """Initialize constraint filter."""
        self.constraints: List[Dict[str, Any]] = []

    def add_constraint(
        self,
        constraint_fn: Callable,
        name: str,
        factor_indices: Optional[List[int]] = None
    ) -> None:
        """
        Add a constraint to the filter.

        Args:
            constraint_fn: Function that evaluates constraint.
                           Should take (candidates, factor_indices) and return boolean mask.
            name: Name for this constraint
            factor_indices: Indices of factors this constraint applies to
        """
        self.constraints.append({
            "function": constraint_fn,
            "name": name,
            "factor_indices": factor_indices or []
        })

    def filter_candidates(
        self,
        candidates: np.ndarray
    ) -> Tuple[np.ndarray, Dict[str, Any]]:
        """
        Filter candidates by applying all constraints.

        Args:
            candidates: Candidate array of shape (n_candidates, n_dimensions)

        Returns:
            Tuple of (valid_candidates, stats_dict) where:
                - valid_candidates: Array of candidates that pass all constraints
                - stats_dict: Dictionary with filtering statistics
        """
        n_total = len(candidates)

        if len(self.constraints) == 0:
            # No constraints - all candidates pass
            return candidates, {
                "total": n_total,
                "valid": n_total,
                "invalid": 0,
                "constraints": {}
            }

        # Start with all candidates valid
        valid_mask = np.ones(n_total, dtype=bool)

        # Apply each constraint
        constraint_stats = {}
        for constraint in self.constraints:
            name = constraint["name"]
            constraint_fn = constraint["function"]
            factor_indices = constraint["factor_indices"]

            # Evaluate constraint
            constraint_mask = constraint_fn(candidates, factor_indices)

            # Update valid mask
            before_count = np.sum(valid_mask)
            valid_mask &= constraint_mask
            after_count = np.sum(valid_mask)

            # Track how many this constraint filtered
            constraint_stats[name] = {
                "filtered": before_count - after_count
            }

        # Get valid candidates
        valid_candidates = candidates[valid_mask]

        stats: dict = {
            "total": n_total,
            "valid": int(np.sum(valid_mask)),
            "invalid": int(n_total - np.sum(valid_mask)),
            "constraints": constraint_stats
        }

        return valid_candidates, stats


class OsmolarityConstraint:
    """
    Osmolarity constraint for media formulations.

    Calculates total osmolarity based on ionic species concentrations and
    their dissociation multipliers. Filters out candidates that exceed the
    maximum osmolarity threshold.

    Common multipliers:
    - Monovalent salts (NaCl, KCl): 2 (dissociates to 2 ions)
    - Divalent salts (MgCl2, CaCl2): 3 (dissociates to 3 ions)
    - Phosphates (K2HPO4, NaH2PO4): 3 (approximate)
    - Ammonium sulfate ((NH4)2SO4): 3 (dissociates to 3 ions)

    Examples:
        >>> constraint = OsmolarityConstraint(
        ...     max_osmolarity=800,
        ...     factor_map={"Total_Phosphate": 0, "(NH4)2SO4": 1},
        ...     multipliers={"Total_Phosphate": 3, "(NH4)2SO4": 3}
        ... )
        >>> candidates = np.array([[10.0, 10.0, 0.5, 0.5, 0.5, 0.5]])
        >>> mask = constraint.evaluate(candidates)
        >>> mask[0]
        True
    """

    def __init__(
        self,
        max_osmolarity: float,
        factor_map: Dict[str, int],
        multipliers: Dict[str, float]
    ):
        """
        Initialize osmolarity constraint.

        Args:
            max_osmolarity: Maximum allowed osmolarity (mOsm)
            factor_map: Mapping of component names to factor indices
            multipliers: Dissociation multipliers for each component
        """
        self.max_osmolarity = max_osmolarity
        self.factor_map = factor_map
        self.multipliers = multipliers

    def evaluate(
        self,
        candidates: np.ndarray,
        factor_indices: Optional[List[int]] = None
    ) -> np.ndarray:
        """
        Evaluate osmolarity constraint on candidates.

        Args:
            candidates: Candidate array of shape (n_candidates, n_dimensions)
            factor_indices: Not used (kept for interface compatibility)

        Returns:
            Boolean mask indicating valid candidates
        """
        n_candidates = len(candidates)
        osmolarity = np.zeros(n_candidates)

        # Calculate osmolarity for each component
        for component, factor_idx in self.factor_map.items():
            multiplier = self.multipliers.get(component, 1.0)
            osmolarity += candidates[:, factor_idx] * multiplier

        # Return mask of valid candidates
        return osmolarity <= self.max_osmolarity


class CNRatioConstraint:
    """
    Carbon-to-nitrogen (C:N) ratio constraint for media formulations.

    Ensures that the ratio of carbon sources to nitrogen sources falls
    within acceptable bounds for microbial growth.

    Examples:
        >>> constraint = CNRatioConstraint(
        ...     min_ratio=2,
        ...     max_ratio=100,
        ...     factor_map={"Methanol": 0, "Succinate": 1, "(NH4)2SO4": 2}
        ... )
        >>> candidates = np.array([[100.0, 50.0, 50.0, 0.5, 0.5, 0.5]])
        >>> mask = constraint.evaluate(candidates)
        >>> mask[0]
        True
    """

    def __init__(
        self,
        min_ratio: float,
        max_ratio: float,
        factor_map: Dict[str, int]
    ):
        """
        Initialize C:N ratio constraint.

        Args:
            min_ratio: Minimum acceptable C:N ratio
            max_ratio: Maximum acceptable C:N ratio
            factor_map: Mapping of component names to factor indices.
                       Should include carbon sources and nitrogen source.
        """
        self.min_ratio = min_ratio
        self.max_ratio = max_ratio
        self.factor_map = factor_map

        # Identify carbon and nitrogen components
        self.carbon_components = [
            name for name in factor_map.keys()
            if "methanol" in name.lower() or "succinate" in name.lower()
        ]
        nitrogen_component = next(
            (
                name
                for name in factor_map
                if "nh4" in name.lower() or "nh3" in name.lower()
            ),
            None,
        )

        if not self.carbon_components:
            raise ValueError("No carbon sources found in factor_map")
        if nitrogen_component is None:
            raise ValueError("No nitrogen source found in factor_map")
        self.nitrogen_component = nitrogen_component

    def evaluate(
        self,
        candidates: np.ndarray,
        factor_indices: Optional[List[int]] = None
    ) -> np.ndarray:
        """
        Evaluate C:N ratio constraint on candidates.

        Args:
            candidates: Candidate array of shape (n_candidates, n_dimensions)
            factor_indices: Not used (kept for interface compatibility)

        Returns:
            Boolean mask indicating valid candidates
        """
        # Calculate total carbon
        total_carbon = np.zeros(len(candidates))
        for component in self.carbon_components:
            factor_idx = self.factor_map[component]
            total_carbon += candidates[:, factor_idx]

        # Get nitrogen
        nitrogen_idx = self.factor_map[self.nitrogen_component]
        nitrogen = candidates[:, nitrogen_idx]

        # Calculate ratio (avoid division by zero)
        epsilon = 1e-10
        cn_ratio = total_carbon / (nitrogen + epsilon)

        # Check if ratio is within bounds
        valid_mask = (cn_ratio > self.min_ratio) & (cn_ratio < self.max_ratio)

        return valid_mask


def create_mp_medium_filter() -> ConstraintFilter:
    """
    Create constraint filter for MP medium (M. extorquens AM-1).

    Constraints:
    - Osmolarity: Total_P × 3 + (NH4)2SO4 × 3 + Succinate × 3 + Methanol × 1 ≤ 800 mOsm
    - C:N Ratio: 2 < (Methanol + Succinate) / NH4 < 100

    Osmolarity contributions:
    - Total_Phosphate: ×3 (K2HPO4 + NaH2PO4 dissociation)
    - (NH4)2SO4: ×3 (2 NH4+ + SO4²⁻)
    - Succinate: ×3 (Na2-succinate → 2 Na+ + succinate²⁻)
    - Methanol: ×1 (organic molecule, minimal dissociation)
    - CoCl2: ×3 but negligible (µM concentrations)
    - PQQ: ×1 but negligible (nM concentrations)

    Factor order expected:
    0. Total_Phosphate (mM)
    1. (NH4)2SO4 (mM)
    2. CoCl2 (µM)
    3. Succinate (mM)
    4. Methanol (mM)
    5. PQQ (nM)

    Returns:
        ConstraintFilter configured for MP medium

    Examples:
        >>> filter = create_mp_medium_filter()
        >>> len(filter.constraints)
        2
    """
    filter = ConstraintFilter()

    # Osmolarity constraint (COMPLETE - includes all major contributors)
    osm_constraint = OsmolarityConstraint(
        max_osmolarity=800,
        factor_map={
            "Total_Phosphate": 0,
            "(NH4)2SO4": 1,
            "Succinate": 3,
            "Methanol": 4
        },
        multipliers={
            "Total_Phosphate": 3,    # K2HPO4 + NaH2PO4
            "(NH4)2SO4": 3,          # 2 NH4+ + SO4²⁻
            "Succinate": 3,          # Na2-succinate (2 Na+ + succinate²⁻)
            "Methanol": 1            # Organic molecule (no dissociation)
        }
    )
    filter.add_constraint(
        osm_constraint.evaluate,
        "osmolarity",
        factor_indices=list(range(6))
    )

    # C:N ratio constraint
    cn_constraint = CNRatioConstraint(
        min_ratio=2,
        max_ratio=100,
        factor_map={
            "Methanol": 4,
            "Succinate": 3,
            "(NH4)2SO4": 1
        }
    )
    filter.add_constraint(
        cn_constraint.evaluate,
        "cn_ratio",
        factor_indices=list(range(6))
    )

    return filter
