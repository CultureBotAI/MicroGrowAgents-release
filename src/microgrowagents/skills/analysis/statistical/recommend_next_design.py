"""
Skill: Recommend Next Design

Generates actionable recommendations for the next round of experimental design
based on analysis of previous experimental results and clustering patterns.

This skill wraps the DesignRecommendationAgent to provide a user-friendly
interface for generating design recommendations.

Outputs:
- YAML recommendations file with factor ranges, priorities, and strategy
- Markdown summary report for human review
- Quality assessment of recommendations

Author: MicroGrowAgents Team
Date: 2026-02-11
"""

from pathlib import Path
from typing import Dict, Any, Optional

from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter
from microgrowagents.agents.analysis.design_recommendation_agent import DesignRecommendationAgent


class RecommendNextDesignSkill(BaseSkill):
    """
    Generate recommendations for next experimental design based on analysis results.

    This skill analyzes experimental data and clustering patterns from a previous
    design version to provide actionable recommendations for optimizing the next
    design round.

    Features:
    - Factor range optimization (expand/contract/shift/maintain)
    - Priority ranking for factors
    - Interaction effect identification
    - Design strategy suggestions
    - Quality assessment of recommendations

    Example:
        >>> skill = RecommendNextDesignSkill()  # doctest: +SKIP
        >>> result = skill.execute(source_version="v10")  # doctest: +SKIP
        >>> result['success']  # doctest: +SKIP
        True
        >>> result['data']['target_version']  # doctest: +SKIP
        'v11'
        >>> result['data']['recommendations']['design_strategy']['approach']  # doctest: +SKIP
        'comprehensive'
    """

    def __init__(self, base_dir: Optional[Path] = None):
        """
        Initialize skill.

        Args:
            base_dir: Base directory (repository root), optional
        """
        super().__init__()
        self.base_dir = base_dir or Path(__file__).parent.parent.parent.parent.parent

    def get_metadata(self) -> SkillMetadata:
        """Get skill metadata with superpowers."""
        return SkillMetadata(
            name="recommend-next-design",
            description="Generate design recommendations from experimental analysis and clustering results",
            category="analysis",
            requires_database=False,
            requires_internet=False,
            parameters=[
                SkillParameter(
                    name="source_version",
                    description="Version of source experimental data (e.g., 'v10', 'v11')",
                    type="string",
                    required=True
                ),
                SkillParameter(
                    name="analysis_dir",
                    description="Path to experimental_analysis_{version} directory (optional, uses convention)",
                    type="string",
                    required=False
                ),
                SkillParameter(
                    name="clustering_dir",
                    description="Path to experimental_analysis_clustering_{version} directory (optional, uses convention)",
                    type="string",
                    required=False
                ),
                SkillParameter(
                    name="output_dir",
                    description="Directory to save recommendations (optional, defaults to outputs/)",
                    type="string",
                    required=False
                ),
                SkillParameter(
                    name="generate_markdown",
                    description="Generate markdown summary in addition to YAML (default: true)",
                    type="boolean",
                    required=False,
                    default=True
                )
            ],
            examples=[
                'recommend-next-design --source_version v10',
                'recommend-next-design --source_version v11 --output_dir outputs/',
                'recommend-next-design --source_version v10 --generate_markdown false'
            ],
            dependencies=[],
            triggers=[
                "recommend next design",
                "suggest next experiment",
                "analyze results for design",
                "optimize next round",
                "design recommendations"
            ],
            workflow_stage="review",
            supports_parallel=True
        )

    def execute(  # type: ignore[override]  # intentional skill-specific signature
        self,
        source_version: str,
        analysis_dir: Optional[str] = None,
        clustering_dir: Optional[str] = None,
        output_dir: Optional[str] = None,
        generate_markdown: bool = True,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Execute recommendation generation.

        Args:
            source_version: Version of source experimental data
            analysis_dir: Path to analysis directory (optional)
            clustering_dir: Path to clustering directory (optional)
            output_dir: Directory to save recommendations (optional)
            generate_markdown: Whether to generate markdown summary

        Returns:
            Dict with:
                success: bool
                data:
                    recommendations: Full recommendations dict
                    target_version: Next design version
                    quality: Quality assessment
                    outputs: List of generated files
                metadata:
                    source_version: Source data version
                    analysis_paths: Paths used for analysis
        """
        try:
            print(f"🎯 Generating design recommendations from {source_version}...")

            # Convert paths if provided
            analysis_path = Path(analysis_dir) if analysis_dir else None
            clustering_path = Path(clustering_dir) if clustering_dir else None

            # Initialize agent
            agent = DesignRecommendationAgent(
                source_version=source_version,
                analysis_dir=analysis_path,
                clustering_dir=clustering_path,
                base_dir=self.base_dir
            )

            # Generate recommendations
            recommendations = agent.generate_recommendations()

            # Determine output directory
            if output_dir:
                out_dir = Path(output_dir)
            else:
                out_dir = self.base_dir / "outputs"

            out_dir.mkdir(parents=True, exist_ok=True)

            # Save YAML report
            target_version = recommendations['metadata']['target_version']
            yaml_path = out_dir / f"recommendations_for_{target_version}.yaml"
            agent.export_report(recommendations, yaml_path)

            output_files = [str(yaml_path)]

            # Generate markdown summary if requested
            if generate_markdown:
                md_path = out_dir / f"recommendations_for_{target_version}.md"
                agent.generate_summary_markdown(recommendations, md_path)
                output_files.append(str(md_path))

            print(f"\n✅ Recommendations generated for {target_version}")
            print(f"   Confidence: {recommendations['quality_assessment']['confidence'].upper()}")
            print(f"   Approach: {recommendations['design_strategy']['approach']}")

            return {
                "success": True,
                "data": {
                    "recommendations": recommendations,
                    "target_version": target_version,
                    "quality": recommendations['quality_assessment'],
                    "design_strategy": recommendations['design_strategy'],
                    "factor_ranges": recommendations['factor_ranges'],
                    "priorities": recommendations['priorities'],
                    "outputs": output_files
                },
                "metadata": {
                    "source_version": source_version,
                    "analysis_dir": str(agent.analysis_dir),
                    "clustering_dir": str(agent.clustering_dir),
                    "agent": "DesignRecommendationAgent"
                }
            }

        except FileNotFoundError as e:
            return {
                "success": False,
                "error": f"Analysis files not found: {str(e)}",
                "help": (
                    f"Expected directories:\n"
                    f"  - outputs/experimental_analysis_{source_version}/\n"
                    f"  - outputs/experimental_analysis_clustering_{source_version}/\n"
                    f"Please run experimental analysis on {source_version} results first."
                )
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"Failed to generate recommendations: {str(e)}"
            }
