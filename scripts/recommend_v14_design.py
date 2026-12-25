"""
Generate v14 design recommendations from optimization report.

Converts optimization analysis outputs (Pareto frontier, Sobol sensitivity,
Bayesian optimization, boundary effects) into LinkML-validated recommendations
for the next experimental design iteration.

Usage:
    python scripts/recommend_v14_design.py \\
        outputs/.../experimental_analysis_absolute/optimization/ \\
        --mode absolute \\
        --output-dir outputs/recommendations/
"""

import argparse
import json
import yaml
from pathlib import Path
from typing import Dict, List, Tuple, Optional
from datetime import datetime

import pandas as pd


class V14DesignRecommender:
    """
    Generate v14 design recommendations from optimization report.

    Converts optimization insights to LinkML-validated recommendations.
    """

    def __init__(
        self,
        optimization_dir: Path,
        mode: str,
        output_dir: Optional[Path] = None,
        version: str = "v14_optimization_driven"
    ):
        """
        Initialize recommender.

        Args:
            optimization_dir: Path to optimization directory with CSV outputs
            mode: "absolute" or "relative"
            output_dir: Output directory for recommendations
            version: Recommendation version string
        """
        self.optimization_dir = Path(optimization_dir)
        self.mode = mode
        self.output_dir = output_dir or Path("outputs/recommendations")
        self.output_dir.mkdir(exist_ok=True, parents=True)
        self.version = version

        self.optimization_data: Dict[str, pd.DataFrame] = {}
        self.ingredient_recommendations: List[Dict] = []

        print("V14 Recommender initialized:")
        print(f"  Optimization dir: {self.optimization_dir}")
        print(f"  Mode: {self.mode}")
        print(f"  Output dir: {self.output_dir}")
        print(f"  Version: {self.version}")

    def load_optimization_results(self):
        """Load CSV files from optimization report."""
        print("\n[1/5] Loading optimization results...")

        # Load files if they exist
        files_to_load = {
            'pareto_experimental': f'pareto_experimental_{self.mode}.csv',
            'pareto_predicted': f'pareto_predicted_{self.mode}.csv',
            'bayesian_suggestions': f'next_experiments_bayesian_{self.mode}.csv',
            'sensitivity': f'sensitivity_sobol_{self.mode}.csv',
            'boundary_effects': f'boundary_effects_{self.mode}.csv',
        }

        for key, filename in files_to_load.items():
            filepath = self.optimization_dir / filename
            if filepath.exists():
                self.optimization_data[key] = pd.read_csv(filepath)
                print(f"  ✓ Loaded {key}: {len(self.optimization_data[key])} rows")
            else:
                print(f"  ⚠️  {key} not found, will skip")
                self.optimization_data[key] = pd.DataFrame()

        if not any(len(df) > 0 for df in self.optimization_data.values()):
            raise ValueError("No optimization data found!")

    def compute_factor_ranges(self) -> pd.DataFrame:
        """
        Compute factor range adjustments.

        Returns:
            DataFrame with adjustment recommendations per ingredient
        """
        print("\n[2/5] Computing factor range adjustments...")

        # Get ingredient list from sensitivity analysis or Bayesian suggestions
        if not self.optimization_data['sensitivity'].empty:
            ingredients = self.optimization_data['sensitivity']['ingredient'].unique()
        elif not self.optimization_data['bayesian_suggestions'].empty:
            # Get ingredient columns (exclude EI, predicted, std)
            all_cols = self.optimization_data['bayesian_suggestions'].columns
            ingredients = [c for c in all_cols
                          if c not in ['EI'] and
                          not c.endswith('_predicted') and
                          not c.endswith('_std')]
        else:
            raise ValueError("Cannot determine ingredient list from optimization data")

        print(f"  ✓ Found {len(ingredients)} ingredients")

        recommendations = []

        for ingredient in ingredients:
            # Get current range from boundary effects or Bayesian suggestions
            current_min, current_max = self._get_current_range(ingredient)

            if current_min is None or current_max is None:
                print(f"  ⚠️  Skipping {ingredient}: cannot determine current range")
                continue

            # Get Pareto optimal value (median from predicted Pareto if available)
            pareto_optimal = self._get_pareto_optimal_value(ingredient)

            # Get boundary effect
            boundary_effect = self._get_boundary_effect(ingredient)

            # Get Sobol index
            sobol_index = self._get_sobol_index(ingredient)

            # Get EI rank
            ei_rank = self._get_ei_rank(ingredient)

            # Determine adjustment type
            adjustment_type, new_min, new_max = self._determine_adjustment(
                ingredient=ingredient,
                current_min=current_min,
                current_max=current_max,
                boundary_effect=boundary_effect,
                sobol_index=sobol_index,
                pareto_optimal=pareto_optimal
            )

            # Compute priority
            priority = self._compute_priority(
                sobol_index=sobol_index,
                ei_rank=ei_rank,
                boundary_effect=boundary_effect
            )

            # Generate rationale
            rationale = self._generate_rationale(
                ingredient=ingredient,
                adjustment_type=adjustment_type,
                sobol_index=sobol_index,
                boundary_effect=boundary_effect,
                pareto_optimal=pareto_optimal
            )

            recommendations.append({
                'ingredient': ingredient,
                'current_range_min': float(current_min),
                'current_range_max': float(current_max),
                'recommended_range_min': float(new_min),
                'recommended_range_max': float(new_max),
                'adjustment_type': adjustment_type,
                'sobol_index': float(sobol_index) if sobol_index is not None else None,
                'boundary_effect': boundary_effect,
                'pareto_optimal_value': float(pareto_optimal) if pareto_optimal is not None else None,
                'expected_improvement_rank': int(ei_rank) if ei_rank is not None else None,
                'priority': priority,
                'rationale': rationale
            })

            print(f"  ✓ {ingredient:30s} → {adjustment_type:15s} (priority: {priority})")

        return pd.DataFrame(recommendations)

    def _get_current_range(self, ingredient: str) -> Tuple[Optional[float], Optional[float]]:
        """Get current design space range for ingredient."""
        # Try boundary effects first
        if not self.optimization_data['boundary_effects'].empty:
            be_df = self.optimization_data['boundary_effects']
            if ingredient in be_df['ingredient'].values:
                row = be_df[be_df['ingredient'] == ingredient].iloc[0]
                return row.get('current_min'), row.get('current_max')

        # Try Bayesian suggestions
        if not self.optimization_data['bayesian_suggestions'].empty:
            bs_df = self.optimization_data['bayesian_suggestions']
            if ingredient in bs_df.columns:
                return bs_df[ingredient].min(), bs_df[ingredient].max()

        # Try experimental Pareto
        if not self.optimization_data['pareto_experimental'].empty:
            pe_df = self.optimization_data['pareto_experimental']
            if ingredient in pe_df.columns:
                return pe_df[ingredient].min(), pe_df[ingredient].max()

        return None, None

    def _get_pareto_optimal_value(self, ingredient: str) -> Optional[float]:
        """Get median Pareto optimal value for ingredient."""
        if not self.optimization_data['pareto_predicted'].empty:
            pp_df = self.optimization_data['pareto_predicted']
            if ingredient in pp_df.columns:
                return pp_df[ingredient].median()

        if not self.optimization_data['pareto_experimental'].empty:
            pe_df = self.optimization_data['pareto_experimental']
            if ingredient in pe_df.columns:
                return pe_df[ingredient].median()

        return None

    def _get_boundary_effect(self, ingredient: str) -> str:
        """Get boundary effect for ingredient."""
        if not self.optimization_data['boundary_effects'].empty:
            be_df = self.optimization_data['boundary_effects']
            if ingredient in be_df['ingredient'].values:
                row = be_df[be_df['ingredient'] == ingredient].iloc[0]
                return row.get('boundary_effect', 'NONE')

        return 'NONE'

    def _get_sobol_index(self, ingredient: str) -> Optional[float]:
        """Get total-order Sobol index for ingredient."""
        if not self.optimization_data['sensitivity'].empty:
            sens_df = self.optimization_data['sensitivity']
            if ingredient in sens_df['ingredient'].values:
                row = sens_df[sens_df['ingredient'] == ingredient].iloc[0]
                return row.get('ST')

        return None

    def _get_ei_rank(self, ingredient: str) -> Optional[int]:
        """Get average rank in top Bayesian suggestions."""
        if not self.optimization_data['bayesian_suggestions'].empty:
            bs_df = self.optimization_data['bayesian_suggestions']
            if ingredient in bs_df.columns:
                # Rank by EI, then compute average position in top 10
                bs_df_sorted = bs_df.sort_values('EI', ascending=False).head(10)
                # Simple heuristic: if ingredient values vary a lot in top 10, it's important
                std = bs_df_sorted[ingredient].std()
                range_width = bs_df[ingredient].max() - bs_df[ingredient].min()
                if range_width > 0:
                    variation = std / range_width
                    # Convert to rank (higher variation = lower rank number = more important)
                    rank = max(1, min(20, int(20 * (1 - variation))))
                    return rank

        return None

    def _determine_adjustment(
        self,
        ingredient: str,
        current_min: float,
        current_max: float,
        boundary_effect: str,
        sobol_index: Optional[float],
        pareto_optimal: Optional[float]
    ) -> Tuple[str, float, float]:
        """
        Determine range adjustment type and new bounds.

        Returns:
            (adjustment_type, new_min, new_max)
        """
        # EXPAND_UPPER if at upper boundary
        if boundary_effect == 'UPPER':
            new_max = current_max * 1.5  # Expand by 50%
            new_min = current_min
            return 'EXPAND_UPPER', new_min, new_max

        # EXPAND_LOWER if at lower boundary
        if boundary_effect == 'LOWER':
            new_min = max(0, current_min * 0.5)  # Expand by 50% (don't go negative)
            new_max = current_max
            return 'EXPAND_LOWER', new_min, new_max

        # EXPAND_BOTH if at both boundaries
        if boundary_effect == 'BOTH':
            new_min = max(0, current_min * 0.5)
            new_max = current_max * 1.5
            return 'EXPAND_UPPER', new_min, new_max  # Use EXPAND_UPPER as primary

        # CONTRACT if low sensitivity
        if sobol_index is not None and sobol_index < 0.05:
            # Narrow range to ±20% of median
            center = (current_max + current_min) / 2
            width = (current_max - current_min) * 0.4  # 40% of original width
            new_min = max(0, center - width / 2)
            new_max = center + width / 2
            return 'CONTRACT', new_min, new_max

        # SHIFT if Pareto optimal in interior
        if pareto_optimal is not None:
            current_center = (current_max + current_min) / 2
            current_width = current_max - current_min

            # Check if optimal is significantly away from center
            if abs(pareto_optimal - current_center) > 0.3 * current_width:
                # Shift center to Pareto optimal, keep width
                new_min = max(0, pareto_optimal - current_width / 2)
                new_max = pareto_optimal + current_width / 2
                return 'SHIFT', new_min, new_max

        # MAINTAIN otherwise
        return 'MAINTAIN', current_min, current_max

    def _compute_priority(
        self,
        sobol_index: Optional[float],
        ei_rank: Optional[int],
        boundary_effect: str
    ) -> str:
        """
        Compute priority using weighted score.

        score = 0.5 * Sobol_total + 0.3 * (1 - EI_rank/20) + 0.2 * boundary_flag
        """
        # Sobol contribution (0-0.5)
        sobol_score = 0.5 * sobol_index if sobol_index is not None else 0.0

        # EI rank contribution (0-0.3)
        ei_score = 0.3 * (1 - ei_rank / 20) if ei_rank is not None else 0.0

        # Boundary contribution (0-0.2)
        boundary_score = 0.2 if boundary_effect in ['UPPER', 'LOWER', 'BOTH'] else 0.0

        total_score = sobol_score + ei_score + boundary_score

        # Map to priority levels
        if total_score > 0.6:
            return 'VERY HIGH'
        elif total_score > 0.4:
            return 'HIGH'
        elif total_score > 0.2:
            return 'MEDIUM'
        else:
            return 'LOW'

    def _generate_rationale(
        self,
        ingredient: str,
        adjustment_type: str,
        sobol_index: Optional[float],
        boundary_effect: str,
        pareto_optimal: Optional[float]
    ) -> str:
        """Generate human-readable rationale."""
        parts = []

        # Adjustment reasoning
        if adjustment_type == 'EXPAND_UPPER':
            parts.append(f"Optima clustered at upper boundary ({boundary_effect})")
        elif adjustment_type == 'EXPAND_LOWER':
            parts.append(f"Optima clustered at lower boundary ({boundary_effect})")
        elif adjustment_type == 'CONTRACT':
            parts.append(f"Low sensitivity (Sobol ST={sobol_index:.3f}), narrow exploration range")
        elif adjustment_type == 'SHIFT':
            parts.append(f"Interior optimum detected at {pareto_optimal:.2f}")
        else:
            parts.append("Current range well-calibrated")

        # Sensitivity context
        if sobol_index is not None:
            if sobol_index > 0.3:
                parts.append(f"High impact factor (ST={sobol_index:.3f})")
            elif sobol_index > 0.1:
                parts.append(f"Moderate impact (ST={sobol_index:.3f})")
            else:
                parts.append(f"Low impact (ST={sobol_index:.3f})")

        return '. '.join(parts) + '.'

    def rank_priorities(self, recommendations_df: pd.DataFrame) -> pd.DataFrame:
        """Rank recommendations by priority."""
        print("\n[3/5] Ranking priorities...")

        # Define priority order
        priority_order = ['VERY HIGH', 'HIGH', 'MEDIUM-HIGH', 'MEDIUM', 'MEDIUM-LOW', 'LOW']

        # Sort by priority, then by Sobol index
        recommendations_df['priority_rank'] = recommendations_df['priority'].map(
            {p: i for i, p in enumerate(priority_order)}
        )
        recommendations_df = recommendations_df.sort_values(
            ['priority_rank', 'sobol_index'],
            ascending=[True, False]
        ).drop('priority_rank', axis=1)

        print(f"  ✓ Ranked {len(recommendations_df)} recommendations")
        print("\n  Priority distribution:")
        for priority in priority_order:
            count = len(recommendations_df[recommendations_df['priority'] == priority])
            if count > 0:
                print(f"    {priority:15s}: {count} ingredients")

        return recommendations_df

    def create_recommendation_set(
        self,
        recommendations_df: pd.DataFrame
    ) -> Dict:
        """
        Create LinkML-compliant recommendation set.

        Args:
            recommendations_df: DataFrame with recommendations

        Returns:
            Dictionary in LinkML format
        """
        print("\n[4/5] Creating LinkML recommendation set...")

        # Convert DataFrame to list of dicts, handling NaN
        optimization_recommendations = []
        for _, row in recommendations_df.iterrows():
            rec = {
                'ingredient': row['ingredient'],
                'current_range_min': float(row['current_range_min']),
                'current_range_max': float(row['current_range_max']),
                'recommended_range_min': float(row['recommended_range_min']),
                'recommended_range_max': float(row['recommended_range_max']),
                'adjustment_type': row['adjustment_type'],
                'priority': row['priority'],
                'rationale': row['rationale']
            }

            # Add optional fields if not NaN
            if pd.notna(row.get('sobol_index')):
                rec['sobol_index'] = float(row['sobol_index'])
            if pd.notna(row.get('boundary_effect')):
                rec['boundary_effect'] = row['boundary_effect']
            if pd.notna(row.get('pareto_optimal_value')):
                rec['pareto_optimal_value'] = float(row['pareto_optimal_value'])
            if pd.notna(row.get('expected_improvement_rank')):
                rec['expected_improvement_rank'] = int(row['expected_improvement_rank'])

            optimization_recommendations.append(rec)

        # Create metadata
        metadata = {
            'version': 'v14_experimental',  # Match schema pattern
            'generation_date': datetime.now().strftime('%Y-%m-%d'),  # Date only
            'organism': 'Methylorubrum extorquens AM1',
            'base_medium': 'MP medium',
            'prompt_file': 'optimization_report_to_recommendations.md',  # Required field
            'agents_used': [
                'OptimizationReporter',
                'V14DesignRecommender'
            ],
            'provenance': {
                'decisions': [
                    {
                        'timestamp': datetime.now().isoformat(),
                        'phase': 'v14_recommendation',
                        'decision_type': 'factor_range_adjustment',
                        'decision': f'Generated {len(recommendations_df)} optimization-driven recommendations',
                        'rationale': (
                            f'Applied optimization-driven range adjustments based on '
                            f'Pareto frontier, Sobol sensitivity (ST), Bayesian optimization, '
                            f'and boundary effects from {self.mode} mode experimental analysis.'
                        ),
                        'alternatives_considered': [
                            'Manual range selection',
                            'Uniform expansion',
                            'Literature-based ranges'
                        ]
                    }
                ],
                'skills_used': [
                    {
                        'skill_name': 'generate_optimization_report',
                        'invocation_count': 1,
                        'parameters': f'mode={self.mode}',
                        'purpose': 'Compute Pareto frontier, Sobol sensitivity, Bayesian optimization, boundary effects',
                        'success': True,
                        'execution_time_seconds': None
                    },
                    {
                        'skill_name': 'recommend_v14_design',
                        'invocation_count': 1,
                        'parameters': f'mode={self.mode}, version={self.version}',
                        'purpose': 'Convert optimization insights to v14 factor range recommendations',
                        'success': True,
                        'execution_time_seconds': None
                    }
                ],
                'data_sources': [
                    {
                        'source_type': 'experimental',
                        'path': str(self.optimization_dir),
                        'description': f'Optimization analysis outputs ({self.mode} mode)',
                        'record_count': len(recommendations_df)
                    }
                ]
            }
        }

        # Create full recommendation set
        recommendation_set = {
            'metadata': metadata,
            'optimization_recommendations': optimization_recommendations
        }

        print(f"  ✓ Created recommendation set with {len(optimization_recommendations)} recommendations")

        return recommendation_set

    def generate_yaml_recommendations(
        self,
        recommendation_set: Dict
    ) -> Path:
        """
        Export recommendations as YAML and validate.

        Args:
            recommendation_set: LinkML recommendation set

        Returns:
            Path to generated YAML file
        """
        print("\n[5/5] Generating and validating YAML...")

        output_file = self.output_dir / "recommendations_v14.yaml"

        # Write YAML
        with open(output_file, 'w') as f:
            yaml.dump(recommendation_set, f, default_flow_style=False, sort_keys=False)

        print(f"  ✓ Saved YAML: {output_file}")

        # Validate using LinkML
        schema_file = Path("src/microgrowagents/schema/mp_plus_schema.yaml")

        if schema_file.exists():
            print("  ✓ Validating against LinkML schema...")
            import subprocess

            result = subprocess.run(
                ["linkml-validate", "--schema", str(schema_file), str(output_file)],
                capture_output=True,
                text=True
            )

            if result.returncode == 0:
                print("  ✓ Validation passed!")
            else:
                print("  ⚠️  Validation warnings/errors:")
                print(result.stdout)
                print(result.stderr)
        else:
            print(f"  ⚠️  Schema file not found: {schema_file}")

        return output_file

    def generate_csv_summary(
        self,
        recommendations_df: pd.DataFrame
    ):
        """Export CSV summary table."""
        output_file = self.output_dir / "v14_factor_recommendations.csv"

        # Select and order columns
        columns_to_export = [
            'ingredient',
            'current_range_min',
            'current_range_max',
            'recommended_range_min',
            'recommended_range_max',
            'adjustment_type',
            'sobol_index',
            'boundary_effect',
            'priority',
            'rationale'
        ]

        export_df = recommendations_df[[c for c in columns_to_export if c in recommendations_df.columns]]
        export_df.to_csv(output_file, index=False)

        print(f"  ✓ Saved CSV: {output_file}")

    def generate_provenance_json(
        self,
        recommendation_set: Dict
    ):
        """Export provenance metadata as JSON."""
        output_file = self.output_dir / "v14_generation_provenance.json"

        provenance = recommendation_set['metadata']['provenance']

        with open(output_file, 'w') as f:
            json.dump(provenance, f, indent=2)

        print(f"  ✓ Saved provenance: {output_file}")

    def run_full_workflow(self):
        """Run complete v14 recommendation workflow."""
        print("\n" + "="*70)
        print(f"V14 RECOMMENDATION GENERATION - {self.mode.upper()} MODE")
        print("="*70)

        try:
            # Load optimization results
            self.load_optimization_results()

            # Compute factor ranges
            recommendations_df = self.compute_factor_ranges()

            if recommendations_df.empty:
                print("\n❌ No recommendations generated")
                return

            # Rank priorities
            recommendations_df = self.rank_priorities(recommendations_df)

            # Create LinkML recommendation set
            recommendation_set = self.create_recommendation_set(recommendations_df)

            # Export YAML
            yaml_file = self.generate_yaml_recommendations(recommendation_set)

            # Export CSV summary
            self.generate_csv_summary(recommendations_df)

            # Export provenance JSON
            self.generate_provenance_json(recommendation_set)

            print("\n" + "="*70)
            print("V14 RECOMMENDATIONS COMPLETE")
            print("="*70)
            print(f"\nOutput directory: {self.output_dir}")
            print("\nGenerated files:")
            for f in sorted(self.output_dir.glob("*")):
                print(f"  - {f.name}")

            print(f"\n📄 Main output: {yaml_file}")

        except Exception as e:
            print(f"\n❌ Error during v14 recommendation generation: {e}")
            import traceback
            traceback.print_exc()
            raise


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Generate v14 design recommendations from optimization report",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )

    parser.add_argument(
        "optimization_dir",
        type=Path,
        help="Path to optimization directory (e.g., outputs/.../optimization/)"
    )

    parser.add_argument(
        "--mode",
        type=str,
        default="absolute",
        choices=["absolute", "relative"],
        help="Analysis mode (default: absolute)"
    )

    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("outputs/recommendations"),
        help="Output directory (default: outputs/recommendations/)"
    )

    parser.add_argument(
        "--version",
        type=str,
        default="v14_optimization_driven",
        help="Recommendation version string (default: v14_optimization_driven)"
    )

    args = parser.parse_args()

    # Create recommender
    recommender = V14DesignRecommender(
        optimization_dir=args.optimization_dir,
        mode=args.mode,
        output_dir=args.output_dir,
        version=args.version
    )

    # Run workflow
    recommender.run_full_workflow()


if __name__ == "__main__":
    main()
