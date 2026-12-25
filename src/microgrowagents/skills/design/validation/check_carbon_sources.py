"""
Check Carbon Sources Skill.

Wraps GapMindAgent to analyze carbon source utilization.
"""
from pathlib import Path
from typing import Any, Dict, Optional
from microgrowagents.agents.gapmind_agent import GapMindAgent
from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter

class CheckCarbonSourcesSkill(BaseSkill):
    """
    Analyze carbon source utilization using GapMind.

    Uses GapMindAgent to:
    - Analyze 62 carbon source utilization pathways
    - Predict which carbon sources organism can use
    - Provide confidence scores for predictions
    - Support media formulation decisions

    Phase 4: GapMind carbon source analysis

    Examples:
        >>> skill = CheckCarbonSourcesSkill()  # doctest: +SKIP
        >>> result = skill.run(  # doctest: +SKIP
        ...     query="Which carbon sources can M. extorquens use?",
        ...     organism="SAMN31331780"
        ... )
        >>> "carbon_sources" in result["data"]  # doctest: +SKIP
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
        self._agent: "GapMindAgent | None" = None

    def get_metadata(self) -> SkillMetadata:
        """
        Get skill metadata.

        Returns:
            SkillMetadata with parameters and examples
        """
        return SkillMetadata(name='check-carbon-sources', experimental=True, description='Analyze carbon source utilization using GapMind (Phase 4)', category='simple', parameters=[SkillParameter(name='query', type='str', description='Natural language query describing carbon source analysis', required=True), SkillParameter(name='organism', type='str', description='Organism genome ID (SAMN) or name', required=True), SkillParameter(name='force_refresh', type='bool', description='Force re-analysis (skip cache)', required=False, default=False)], examples=["check-carbon-sources 'What carbon sources can M. extorquens use?' SAMN31331780", "check-carbon-sources 'Carbon utilization' --organism 'E. coli'", "check-carbon-sources 'Carbon metabolism' SAMN31331780 --force_refresh"], dependencies=[], triggers=['check carbon sources', 'validate carbon', 'carbon source validation'], workflow_stage='testing', supports_parallel=True)

    def execute(self, query: str='', organism: str='', force_refresh: bool=False, **kwargs) -> Dict[str, Any]:
        """
        Execute carbon source analysis.

        Args:
            query: Natural language query
            organism: Organism genome ID or name
            force_refresh: Force re-analysis (skip cache)
            **kwargs: Additional arguments

        Returns:
            Dict with:
                success: bool
                data: Carbon source analysis results
                error: Optional error message
        """
        if not organism:
            return {'success': False, 'error': 'organism parameter is required'}
        if self._agent is None:
            self._agent = GapMindAgent(db_path=self.db_path)
        result = self._agent.analyze_carbon_sources(organism=organism, force_refresh=force_refresh)
        return result