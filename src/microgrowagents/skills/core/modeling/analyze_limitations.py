"""
Analyze Limitations Skill.

Wraps GrowthCodonAgent for growth bottleneck analysis.
"""
from pathlib import Path
from typing import Any, Dict, Optional
from microgrowagents.agents.growthcodon_agent import GrowthCodonAgent
from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter

class AnalyzeLimitationsSkill(BaseSkill):
    """
    Analyze growth limitations using CUB/FBA ratio.

    Uses GrowthCodonAgent to:
    - Calculate CUB/FBA ratio
    - Categorize limitation (optimal, moderate, strong, severe)
    - Identify specific bottlenecks
    - Suggest optimization strategies

    Phase 6: Growth bottleneck analysis

    Examples:
        >>> skill = AnalyzeLimitationsSkill()  # doctest: +SKIP
        >>> result = skill.run(  # doctest: +SKIP
        ...     query="What limits M. extorquens growth on MP?",
        ...     organism="SAMN31331780",
        ...     media="MP"
        ... )
        >>> "limitation_category" in result["data"]  # doctest: +SKIP
        True
    """

    def __init__(self, db_path: Optional[Path]=None):
        """
        Initialize skill.

        Args:
            db_path: Path to DuckDB database (optional)
        """
        super().__init__()
        self.db_path = db_path or Path('data/processed/microgrow.duckdb')
        self._agent: "GrowthCodonAgent | None" = None

    def get_metadata(self) -> SkillMetadata:
        """
        Get skill metadata.

        Returns:
            SkillMetadata with parameters and examples
        """
        return SkillMetadata(name='analyze-limitations', experimental=True, description='Analyze growth limitations using CUB/FBA ratio (Phase 6)', category='simple', parameters=[SkillParameter(name='query', type='str', description='Natural language query describing analysis task', required=True), SkillParameter(name='organism', type='str', description='Organism genome ID (SAMN) or name', required=True), SkillParameter(name='media', type='str', description='Medium to analyze (default: MP)', required=False, default='MP')], examples=["analyze-limitations 'Growth bottlenecks on MP' SAMN31331780 --media MP", "analyze-limitations 'What limits growth?' --organism 'E. coli'", "analyze-limitations 'Identify constraints' SAMN31331780"], dependencies=[], triggers=['analyze limitations', 'growth limitations', 'metabolic bottlenecks'], workflow_stage='implementation', supports_parallel=True)

    def execute(self, query: str='', organism: str='', media: str='MP', **kwargs) -> Dict[str, Any]:
        """
        Execute limitation analysis.

        Args:
            query: Natural language query
            organism: Organism genome ID or name
            media: Medium to analyze
            **kwargs: Additional arguments

        Returns:
            Dict with:
                success: bool
                data: Limitation analysis with bottlenecks
                error: Optional error message
        """
        if not organism:
            return {'success': False, 'error': 'organism parameter is required'}
        if self._agent is None:
            self._agent = GrowthCodonAgent(db_path=self.db_path)
        result = self._agent.analyze_cub_fba_ratio(organism=organism, media=media)
        return result