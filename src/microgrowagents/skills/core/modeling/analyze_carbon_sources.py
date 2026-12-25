"""
Analyze Carbon Sources Skill.

Wraps MetabolicSourceAgent for carbon source analysis with GapMind integration.
"""
from pathlib import Path
from typing import Any, Dict, Optional
from microgrowagents.agents.metabolic_source_agent import MetabolicSourceAgent
from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter

class AnalyzeCarbonSourcesSkill(BaseSkill):
    """
    Analyze organism's carbon source utilization capabilities.

    Uses MetabolicSourceAgent to:
    - Query MP medium for carbon source ingredients
    - Integrate with GapMind for 62 carbon utilization pathways
    - Provide confidence scores and evidence
    - Identify potential carbon sources for media formulation

    Examples:
        >>> skill = AnalyzeCarbonSourcesSkill()  # doctest: +SKIP
        >>> result = skill.execute(  # doctest: +SKIP
        ...     organism="SAMN31331780",
        ...     medium="MP"
        ... )
        >>> result["success"]  # doctest: +SKIP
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
        self._agent: "MetabolicSourceAgent | None" = None

    def get_metadata(self) -> SkillMetadata:
        """
        Get skill metadata.

        Returns:
            SkillMetadata with parameters and examples
        """
        return SkillMetadata(name='analyze-carbon-sources', experimental=True, description='Analyze carbon source utilization capabilities', category='simple', parameters=[SkillParameter(name='organism', type='str', description='Organism genome ID (SAMN) or name', required=True), SkillParameter(name='medium', type='str', description='Base medium ID for comparison (default: MP)', required=False, default='MP'), SkillParameter(name='include_pathways', type='bool', description='Include GapMind pathway analysis (default: True)', required=False, default=True)], examples=['analyze-carbon-sources SAMN31331780', "analyze-carbon-sources 'Methylobacterium extorquens' --medium MP", 'analyze-carbon-sources SAMN31331780 --include-pathways False'], requires_database=True, requires_internet=False, dependencies=[], triggers=['analyze carbon sources', 'carbon utilization', 'carbon metabolism'], workflow_stage='implementation', supports_parallel=True)

    def execute(self, organism: str='', medium: str='MP', include_pathways: bool=True, **kwargs) -> Dict[str, Any]:
        """
        Execute carbon source analysis.

        Args:
            organism: Organism genome ID (SAMN) or name
            medium: Base medium ID (default: MP)
            include_pathways: Include GapMind pathway analysis

        Returns:
            Dictionary with success status, data, and metadata
        """
        if not organism:
            return {'success': False, 'error': 'organism parameter is required'}
        if self._agent is None:
            self._agent = MetabolicSourceAgent(db_path=self.db_path)
        result = self._agent.analyze_carbon_sources(query=f'Analyze carbon sources for {organism}', organism=organism, medium=medium, include_pathways=include_pathways)
        return result