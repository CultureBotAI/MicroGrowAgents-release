"""
Analyze Phosphate Sources Skill.

Wraps MetabolicSourceAgent for phosphate source analysis.
"""
from pathlib import Path
from typing import Any, Dict, Optional
from microgrowagents.agents.metabolic_source_agent import MetabolicSourceAgent
from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter

class AnalyzePhosphateSourcesSkill(BaseSkill):
    """
    Analyze organism's phosphate source requirements.

    Uses MetabolicSourceAgent to:
    - Query MP medium for phosphate source ingredients
    - Check phosphate transporter systems (Pst, Pit)
    - Consider dual role as pH buffer

    Examples:
        >>> skill = AnalyzePhosphateSourcesSkill()  # doctest: +SKIP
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
        return SkillMetadata(name='analyze-phosphate-sources', experimental=True, description='Analyze phosphate source requirements and transporter systems', category='simple', parameters=[SkillParameter(name='organism', type='str', description='Organism genome ID (SAMN) or name', required=True), SkillParameter(name='medium', type='str', description='Base medium ID (default: MP)', required=False, default='MP')], examples=['analyze-phosphate-sources SAMN31331780', "analyze-phosphate-sources 'E. coli' --medium MP"], requires_database=True, requires_internet=False, dependencies=[], triggers=['analyze phosphate sources', 'phosphorus utilization', 'phosphate metabolism'], workflow_stage='implementation', supports_parallel=True)

    def execute(self, organism: str='', medium: str='MP', **kwargs) -> Dict[str, Any]:
        """Execute phosphate source analysis."""
        if not organism:
            return {'success': False, 'error': 'organism parameter is required'}
        if self._agent is None:
            self._agent = MetabolicSourceAgent(db_path=self.db_path)
        result = self._agent.analyze_phosphate_sources(query=f'Analyze phosphate sources for {organism}', organism=organism, medium=medium)
        return result