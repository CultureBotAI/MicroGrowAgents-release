"""
Analyze Metabolic Requirements Skill.

Wraps MetabolicSourceAgent for comprehensive C/N/S/P/electron balance analysis.
"""
from pathlib import Path
from typing import Any, Dict, Optional
from microgrowagents.agents.metabolic_source_agent import MetabolicSourceAgent
from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter

class AnalyzeMetabolicRequirementsSkill(BaseSkill):
    """
    Comprehensive metabolic requirements analysis.

    Uses MetabolicSourceAgent to:
    - Analyze carbon source requirements and capabilities
    - Analyze nitrogen source and amino acid biosynthesis
    - Analyze sulfur source requirements
    - Analyze phosphate source requirements
    - Calculate electron donor/acceptor balance
    - Validate C:N:P:S ratios
    - Generate comprehensive media recommendations

    Examples:
        >>> skill = AnalyzeMetabolicRequirementsSkill()  # doctest: +SKIP
        >>> result = skill.execute(  # doctest: +SKIP
        ...     organism="SAMN31331780",
        ...     medium="MP"
        ... )
        >>> result["success"]  # doctest: +SKIP
        True
        >>> "carbon" in result["data"]  # doctest: +SKIP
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
        return SkillMetadata(name='analyze-metabolic-requirements', experimental=True, description='Comprehensive metabolic requirements analysis (C/N/S/P/electron balance)', category='simple', parameters=[SkillParameter(name='organism', type='str', description='Organism genome ID (SAMN) or name', required=True), SkillParameter(name='medium', type='str', description='Base medium ID (default: MP)', required=False, default='MP')], examples=['analyze-metabolic-requirements SAMN31331780', "analyze-metabolic-requirements 'Methylobacterium extorquens' --medium MP", "analyze-metabolic-requirements 'E. coli'"], requires_database=True, requires_internet=False, dependencies=[], triggers=['analyze metabolic requirements', 'nutrient requirements', 'essential nutrients'], workflow_stage='implementation', supports_parallel=True)

    def execute(self, organism: str='', medium: str='MP', **kwargs) -> Dict[str, Any]:
        """Execute comprehensive metabolic requirements analysis."""
        if not organism:
            return {'success': False, 'error': 'organism parameter is required'}
        if self._agent is None:
            self._agent = MetabolicSourceAgent(db_path=self.db_path)
        result = self._agent.analyze_integrated_requirements(query=f'Comprehensive metabolic analysis for {organism}', organism=organism, medium=medium)
        return result