"""
Analyze Sulfur Sources Skill.

Wraps MetabolicSourceAgent for sulfur source analysis.
"""
from pathlib import Path
from typing import Any, Dict, Optional
from microgrowagents.agents.metabolic_source_agent import MetabolicSourceAgent
from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter

class AnalyzeSulfurSourcesSkill(BaseSkill):
    """
    Analyze organism's sulfur source requirements.

    Uses MetabolicSourceAgent to:
    - Query MP medium for sulfur source ingredients
    - Analyze cysteine/methionine biosynthesis capabilities
    - Recommend sulfur-containing compounds

    Examples:
        >>> skill = AnalyzeSulfurSourcesSkill()  # doctest: +SKIP
        >>> result = skill.execute(organism="SAMN31331780")  # doctest: +SKIP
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
        """Get skill metadata."""
        return SkillMetadata(name='analyze-sulfur-sources', experimental=True, description='Analyze sulfur source requirements', category='simple', parameters=[SkillParameter(name='organism', type='str', description='Organism genome ID (SAMN) or name', required=True), SkillParameter(name='medium', type='str', description='Base medium ID (default: MP)', required=False, default='MP')], examples=['analyze-sulfur-sources SAMN31331780', "analyze-sulfur-sources 'M. extorquens'"], requires_database=True, requires_internet=False, dependencies=[], triggers=['analyze sulfur sources', 'sulfur utilization', 'sulfur metabolism'], workflow_stage='implementation', supports_parallel=True)

    def execute(self, organism: str='', medium: str='MP', **kwargs) -> Dict[str, Any]:
        """Execute sulfur source analysis."""
        if not organism:
            return {'success': False, 'error': 'organism parameter is required'}
        if self._agent is None:
            self._agent = MetabolicSourceAgent(db_path=self.db_path)
        result = self._agent.analyze_sulfur_sources(query=f'Analyze sulfur sources for {organism}', organism=organism, medium=medium)
        return result