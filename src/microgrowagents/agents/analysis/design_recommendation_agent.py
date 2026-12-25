"""
Design Recommendation Agent

Interprets experimental analysis and clustering results to generate actionable
recommendations for the next round of experimental design.

This agent:
1. Reads analysis results from outputs/experimental_analysis_{version}/
2. Reads clustering results from outputs/experimental_analysis_clustering_{version}/
3. Identifies optimal concentration ranges, key interactions, and growth patterns
4. Generates recommendations for factor ranges, fixed components, and design priorities
5. Creates a structured recommendations report for the next design version

Author: MicroGrowAgents Team
Date: 2026-02-11
"""

import json
import yaml
from pathlib import Path
from typing import Dict, List, Any, Optional
from datetime import date
import pandas as pd


class DesignRecommendationAgent:
    """
    Agent that generates design recommendations from experimental analysis results.

    This agent analyzes experimental data, clustering patterns, and statistical
    results to provide actionable recommendations for optimizing the next round
    of experimental design.

    Outputs:
    - Recommended concentration ranges for each factor
    - Factors to prioritize or de-emphasize
    - Suggested fixed components
    - Interaction effects to explore
    - Design strategy recommendations

    Example:
        >>> agent = DesignRecommendationAgent(source_version="v10")  # doctest: +SKIP
        >>> recommendations = agent.generate_recommendations()  # doctest: +SKIP
        >>> agent.export_report(recommendations, "outputs/recommendations_for_v11.yaml")  # doctest: +SKIP
    """

    def __init__(
        self,
        source_version: str,
        analysis_dir: Optional[Path] = None,
        clustering_dir: Optional[Path] = None,
        base_dir: Optional[Path] = None
    ):
        """
        Initialize Design Recommendation Agent.

        Args:
            source_version: Version of source experimental data (e.g., "v10")
            analysis_dir: Path to experimental_analysis_{version} directory
            clustering_dir: Path to experimental_analysis_clustering_{version} directory
            base_dir: Base directory (repository root)
        """
        self.source_version = source_version
        self.base_dir = base_dir or Path(__file__).parent.parent.parent.parent.parent

        # Default to standard naming convention with source prefix support
        if analysis_dir is None:
            # Try new naming pattern (with source prefix) first
            analysis_candidates = list((self.base_dir / "outputs").glob(f"*{source_version}*experimental_analysis"))
            analysis_candidates = [d for d in analysis_candidates if d.is_dir() and "clustering" not in d.name]

            if analysis_candidates:
                self.analysis_dir = analysis_candidates[0]
            else:
                # Fall back to old naming pattern
                self.analysis_dir = self.base_dir / f"outputs/experimental_analysis_{source_version}"
        else:
            self.analysis_dir = Path(analysis_dir)

        if clustering_dir is None:
            # Try new naming pattern (with source prefix) first
            clustering_candidates = list((self.base_dir / "outputs").glob(f"*{source_version}*experimental_analysis_clustering"))
            clustering_candidates = [d for d in clustering_candidates if d.is_dir()]

            if clustering_candidates:
                self.clustering_dir = clustering_candidates[0]
            else:
                # Fall back to old naming pattern
                self.clustering_dir = self.base_dir / f"outputs/experimental_analysis_clustering_{source_version}"
        else:
            self.clustering_dir = Path(clustering_dir)

        # Validate directories exist
        if not self.analysis_dir.exists():
            raise FileNotFoundError(f"Analysis directory not found: {self.analysis_dir}")
        if not self.clustering_dir.exists():
            raise FileNotFoundError(f"Clustering directory not found: {self.clustering_dir}")

    def generate_recommendations(self) -> Dict[str, Any]:
        """
        Generate comprehensive design recommendations from analysis results.

        Returns:
            Dictionary with recommendations for next design round:
                - factor_ranges: Recommended concentration ranges
                - priorities: Factors to prioritize
                - interactions: Important interactions to explore
                - fixed_components: Suggested fixed components
                - design_strategy: Overall design approach
                - quality_assessment: Confidence in recommendations
        """
        print("🔍 Analyzing experimental results...")

        # Load analysis data
        growth_data = self._load_growth_data()
        clustering_data = self._load_clustering_data()

        # Analyze each factor
        factor_recommendations = self._analyze_factors(growth_data)

        # Identify interaction effects
        interactions = self._identify_interactions(growth_data, clustering_data)

        # Determine priorities
        priorities = self._determine_priorities(factor_recommendations, interactions)

        # Suggest design strategy
        design_strategy = self._suggest_design_strategy(
            factor_recommendations, interactions, clustering_data
        )

        # Assess recommendation quality
        quality = self._assess_quality(growth_data, clustering_data)

        # Compile recommendations
        recommendations = {
            "metadata": {
                "source_version": self.source_version,
                "target_version": f"v{int(self.source_version[1:]) + 1}",
                "generation_date": date.today().isoformat(),
                "agent": "DesignRecommendationAgent",
                "analysis_source": str(self.analysis_dir),
                "clustering_source": str(self.clustering_dir)
            },
            "factor_ranges": factor_recommendations,
            "priorities": priorities,
            "interactions": interactions,
            "design_strategy": design_strategy,
            "quality_assessment": quality
        }

        print("✅ Recommendations generated successfully")
        return recommendations

    def _load_growth_data(self) -> pd.DataFrame:
        """Load experimental growth data from analysis directory."""
        # Look for common analysis output files (CSV and TSV)
        potential_patterns = [
            "*processed_data_normalized.tsv",  # Preferred: normalized experimental data
            "*processed_data_raw.tsv",          # Raw experimental data
            "growth_analysis.csv",
            "od600_analysis.csv",
            "experimental_results.csv",
            "pipetting_protocol_with_results.csv"
        ]

        for pattern in potential_patterns:
            matches = list(self.analysis_dir.glob(pattern))
            if matches:
                filepath = matches[0]  # Use first match
                print(f"  📊 Loading growth data from {filepath.name}")
                # Handle both CSV and TSV
                if filepath.suffix == '.tsv':
                    return pd.read_csv(filepath, sep='\t')
                else:
                    return pd.read_csv(filepath)

        # If no standard files found, raise error
        raise FileNotFoundError(
            f"No growth data files found in {self.analysis_dir}. "
            f"Expected files matching: {potential_patterns}"
        )

    def _load_clustering_data(self) -> Dict[str, Any]:
        """Load clustering analysis results."""
        # Look for clustering summary/results (YAML/JSON first)
        potential_files = [
            "clustering_summary.yaml",
            "clustering_results.yaml",
            "cluster_analysis.json"
        ]

        for filename in potential_files:
            filepath = self.clustering_dir / filename
            if filepath.exists():
                print(f"  🎯 Loading clustering data from {filename}")
                if filename.endswith('.yaml'):
                    with open(filepath, 'r') as f:
                        return yaml.safe_load(f)
                elif filename.endswith('.json'):
                    with open(filepath, 'r') as f:
                        return json.load(f)

        # Fallback: Load cluster assignment CSVs
        patterns = [
            "*cluster_assignments_growth.csv",
            "*cluster_assignments_ingredients.csv"
        ]

        cluster_data = {}
        for pattern in patterns:
            matches = list(self.clustering_dir.glob(pattern))
            if matches:
                filepath = matches[0]
                key = "growth" if "growth" in pattern else "ingredients"
                print(f"  🎯 Loading {key} cluster assignments from {filepath.name}")
                cluster_data[key] = pd.read_csv(filepath)

        if cluster_data:
            return cluster_data

        # Return empty dict if no clustering data found
        print("  ⚠️  No clustering summary found, using growth data only")
        return {}

    def _analyze_factors(self, growth_data: pd.DataFrame) -> Dict[str, Dict[str, Any]]:
        """
        Analyze each factor to determine optimal ranges.

        Returns:
            Dict mapping factor names to recommendations with:
                - current_range: [min, max] from source design
                - optimal_range: [min, max] based on growth
                - peak_concentration: Concentration with best growth
                - recommendation: Expand/Contract/Maintain/Shift
        """
        factor_recommendations = {}

        # Identify factor columns (concentration columns)
        factor_cols = [col for col in growth_data.columns
                      if any(unit in col for unit in ['_mM', '_uM', '_nM'])]

        # Assuming growth/OD data in column like 'OD600', 'Growth', or 'Final_OD'
        growth_col = self._identify_growth_column(growth_data)

        for factor in factor_cols:
            # Get factor range
            factor_min = growth_data[factor].min()
            factor_max = growth_data[factor].max()

            # Find optimal concentration
            optimal_idx = growth_data[growth_col].idxmax()
            optimal_conc = growth_data.loc[optimal_idx, factor]

            # Calculate growth response curve
            recommendation = self._determine_range_adjustment(
                growth_data, factor, growth_col, factor_min, factor_max, optimal_conc
            )

            factor_recommendations[factor] = recommendation

        return factor_recommendations

    def _identify_growth_column(self, df: pd.DataFrame) -> str:
        """Identify the growth measurement column."""
        potential_cols = ['OD600', 'Final_OD', 'Growth', 'Max_OD', 'OD_48h']
        for col in potential_cols:
            if col in df.columns:
                return col
        # Default to first numeric column that looks like OD data
        for col in df.columns:
            if 'OD' in col or 'od' in col:
                return col
        raise ValueError("Could not identify growth measurement column")

    def _determine_range_adjustment(
        self,
        df: pd.DataFrame,
        factor: str,
        growth_col: str,
        current_min: float,
        current_max: float,
        optimal_conc: float
    ) -> Dict[str, Any]:
        """
        Determine if factor range should be adjusted.

        Returns:
            Recommendation dict with adjusted ranges and rationale
        """
        # Calculate where optimal falls in current range
        range_span = current_max - current_min
        optimal_position = (optimal_conc - current_min) / range_span if range_span > 0 else 0.5

        # Get growth at boundaries
        low_growth = df[df[factor] <= current_min + 0.1 * range_span][growth_col].mean()
        high_growth = df[df[factor] >= current_max - 0.1 * range_span][growth_col].mean()
        mid_growth = df[(df[factor] >= 0.4 * range_span) &
                        (df[factor] <= 0.6 * range_span)][growth_col].mean()

        # Decision logic
        if optimal_position < 0.2:
            # Optimal near lower bound - shift down
            recommendation = "Shift Lower"
            new_min = max(0, current_min * 0.5)
            new_max = current_min + range_span * 0.7
            rationale = f"Peak growth at {optimal_conc:.2f} near lower bound. Shift range down to explore lower concentrations."

        elif optimal_position > 0.8:
            # Optimal near upper bound - shift up
            recommendation = "Shift Higher"
            new_min = current_max - range_span * 0.7
            new_max = current_max * 1.5
            rationale = f"Peak growth at {optimal_conc:.2f} near upper bound. Shift range up to explore higher concentrations."

        elif high_growth > 0.8 * mid_growth:
            # Still growing well at high end - expand upward
            recommendation = "Expand Upward"
            new_min = current_min
            new_max = current_max * 1.5
            rationale = f"Strong growth at high concentrations. Expand maximum to {new_max:.2f} to find true optimum."

        elif low_growth > 0.8 * mid_growth:
            # Still growing well at low end - expand downward
            recommendation = "Expand Downward"
            new_min = max(0, current_min * 0.5)
            new_max = current_max
            rationale = f"Strong growth at low concentrations. Expand minimum down to {new_min:.2f}."

        else:
            # Optimal in middle, good dropoff at boundaries - maintain
            recommendation = "Maintain"
            new_min = current_min
            new_max = current_max
            rationale = f"Well-defined optimum at {optimal_conc:.2f} with clear boundaries. Maintain current range."

        return {
            "current_range": [float(current_min), float(current_max)],
            "recommended_range": [float(new_min), float(new_max)],
            "optimal_concentration": float(optimal_conc),
            "recommendation": recommendation,
            "rationale": rationale,
            "priority": "high" if recommendation != "Maintain" else "low"
        }

    def _identify_interactions(
        self,
        growth_data: pd.DataFrame,
        clustering_data: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """
        Identify important factor interactions.

        Returns:
            List of interaction effects to explore
        """
        interactions = []

        # Use clustering data if available
        if "important_interactions" in clustering_data:
            for interaction in clustering_data["important_interactions"]:
                interactions.append({
                    "factors": interaction.get("factors", []),
                    "effect": interaction.get("effect", "unknown"),
                    "strength": interaction.get("strength", "medium"),
                    "recommendation": "Include in next design space"
                })

        # Placeholder for correlation-based interaction detection
        # (Would need more sophisticated analysis in production)

        return interactions

    def _determine_priorities(
        self,
        factor_recs: Dict[str, Dict[str, Any]],
        interactions: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Determine which factors to prioritize in next design.

        Returns:
            Dict with high/medium/low priority factor lists
        """
        high_priority = []
        medium_priority = []
        low_priority = []

        for factor, rec in factor_recs.items():
            if rec["recommendation"] in ["Shift Lower", "Shift Higher", "Expand Upward"]:
                high_priority.append(factor)
            elif rec["recommendation"] == "Expand Downward":
                medium_priority.append(factor)
            else:  # Maintain
                low_priority.append(factor)

        return {
            "high_priority": high_priority,
            "medium_priority": medium_priority,
            "low_priority": low_priority,
            "rationale": {
                "high": "Factors showing boundary effects or unclear optima - need range adjustment",
                "medium": "Factors with potential for optimization at extremes",
                "low": "Factors with well-defined optima in current range"
            }
        }

    def _suggest_design_strategy(
        self,
        factor_recs: Dict[str, Dict[str, Any]],
        interactions: List[Dict[str, Any]],
        clustering_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Suggest overall design strategy for next round.

        Returns:
            Design strategy recommendations
        """
        n_factors_to_adjust = sum(
            1 for rec in factor_recs.values()
            if rec["recommendation"] != "Maintain"
        )

        if n_factors_to_adjust > 4:
            approach = "staged"
            rationale = f"{n_factors_to_adjust} factors need adjustment. Consider staged approach: optimize high-priority factors first."
        elif n_factors_to_adjust > 2:
            approach = "comprehensive"
            rationale = f"{n_factors_to_adjust} factors need adjustment. Use comprehensive design to capture interactions."
        else:
            approach = "focused"
            rationale = f"Only {n_factors_to_adjust} factors need adjustment. Focused design with finer resolution."

        return {
            "approach": approach,
            "rationale": rationale,
            "design_method": "MAXPRO_OPTBLOCK_WITH_CONTROLS",
            "n_replicates_suggested": 4,
            "n_conditions_suggested": 69 if approach != "focused" else 50,
            "special_considerations": self._get_special_considerations(
                factor_recs, interactions, clustering_data
            )
        }

    def _get_special_considerations(
        self,
        factor_recs: Dict[str, Dict[str, Any]],
        interactions: List[Dict[str, Any]],
        clustering_data: Dict[str, Any]
    ) -> List[str]:
        """Identify special considerations for next design."""
        considerations = []

        # Check for factors with extreme shifts
        for factor, rec in factor_recs.items():
            if rec["recommendation"] in ["Shift Lower", "Shift Higher"]:
                considerations.append(
                    f"{factor}: Peak at boundary - consider {rec['recommendation'].lower()} range"
                )

        # Check for important interactions
        if len(interactions) > 2:
            considerations.append(
                f"Multiple interactions detected ({len(interactions)}) - use space-filling design"
            )

        # Check clustering patterns
        if "n_clusters" in clustering_data and clustering_data["n_clusters"] > 3:
            considerations.append(
                f"Complex growth patterns ({clustering_data['n_clusters']} clusters) - ensure diverse sampling"
            )

        return considerations

    def _assess_quality(
        self,
        growth_data: pd.DataFrame,
        clustering_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Assess confidence in recommendations.

        Returns:
            Quality metrics for recommendations
        """
        n_samples = len(growth_data)

        # Check data completeness
        growth_col = self._identify_growth_column(growth_data)
        n_valid = growth_data[growth_col].notna().sum()
        completeness = n_valid / n_samples if n_samples > 0 else 0

        # Assess confidence
        if completeness > 0.9 and n_samples > 200:
            confidence = "high"
        elif completeness > 0.7 and n_samples > 100:
            confidence = "medium"
        else:
            confidence = "low"

        return {
            "confidence": confidence,
            "n_samples": int(n_samples),
            "n_valid_measurements": int(n_valid),
            "completeness": float(completeness),
            "recommendation": "Proceed with confidence" if confidence == "high"
                           else "Review recommendations carefully" if confidence == "medium"
                           else "Collect more data before next design"
        }

    def export_report(
        self,
        recommendations: Dict[str, Any],
        output_path: Path
    ) -> None:
        """
        Export recommendations report to file.

        Args:
            recommendations: Recommendations dictionary from generate_recommendations()
            output_path: Path to save YAML report
        """
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, 'w') as f:
            yaml.dump(recommendations, f, default_flow_style=False, sort_keys=False)

        print(f"✅ Recommendations report saved to: {output_path}")

    def generate_summary_markdown(
        self,
        recommendations: Dict[str, Any],
        output_path: Path
    ) -> None:
        """
        Generate human-readable markdown summary of recommendations.

        Args:
            recommendations: Recommendations dictionary
            output_path: Path to save markdown summary
        """
        md_content = f"""# Design Recommendations for {recommendations['metadata']['target_version']}

**Source Analysis:** {recommendations['metadata']['source_version']}
**Generated:** {recommendations['metadata']['generation_date']}
**Agent:** {recommendations['metadata']['agent']}

---

## Executive Summary

**Quality:** {recommendations['quality_assessment']['confidence'].upper()} confidence
**Data:** {recommendations['quality_assessment']['n_valid_measurements']}/{recommendations['quality_assessment']['n_samples']} valid measurements

**Recommendation:** {recommendations['quality_assessment']['recommendation']}

---

## Design Strategy

**Approach:** {recommendations['design_strategy']['approach'].upper()}
**Method:** {recommendations['design_strategy']['design_method']}
**Conditions:** {recommendations['design_strategy']['n_conditions_suggested']} unique conditions
**Replicates:** {recommendations['design_strategy']['n_replicates_suggested']} per condition

**Rationale:** {recommendations['design_strategy']['rationale']}

---

## Factor Range Recommendations

"""

        # Add factor recommendations
        for factor, rec in recommendations['factor_ranges'].items():
            md_content += f"""### {factor}

- **Current Range:** {rec['current_range'][0]:.3f} - {rec['current_range'][1]:.3f}
- **Recommended Range:** {rec['recommended_range'][0]:.3f} - {rec['recommended_range'][1]:.3f}
- **Action:** {rec['recommendation']}
- **Priority:** {rec['priority'].upper()}
- **Rationale:** {rec['rationale']}

"""

        # Add priorities
        md_content += f"""---

## Priorities

### High Priority Factors
{self._format_list(recommendations['priorities']['high_priority'])}

### Medium Priority Factors
{self._format_list(recommendations['priorities']['medium_priority'])}

### Low Priority Factors
{self._format_list(recommendations['priorities']['low_priority'])}

---

## Special Considerations

"""
        for consideration in recommendations['design_strategy']['special_considerations']:
            md_content += f"- {consideration}\n"

        md_content += "\n---\n\n*This report was generated by DesignRecommendationAgent*\n"

        # Save markdown
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, 'w') as f:
            f.write(md_content)

        print(f"✅ Summary report saved to: {output_path}")

    def _format_list(self, items: List[str]) -> str:
        """Format list items as markdown."""
        if not items:
            return "_None_\n"
        return "\n".join(f"- {item}" for item in items) + "\n"
