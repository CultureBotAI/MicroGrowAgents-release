"""
Analyze Nitrogen Sources Skill.

Wraps MetabolicSourceAgent for nitrogen source and amino acid biosynthesis analysis.
"""
from pathlib import Path
from typing import Any, Dict, Optional
from microgrowagents.agents.metabolic_source_agent import MetabolicSourceAgent
from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter

class AnalyzeNitrogenSourcesSkill(BaseSkill):
    """
    Analyze organism's nitrogen source requirements and capabilities.

    Uses MetabolicSourceAgent to:
    - Query MP medium for nitrogen source ingredients
    - Integrate with GapMind for amino acid biosynthesis (17 pathways)
    - Identify auxotrophies requiring external nitrogen/amino acids
    - Validate transporter availability (optional)

    Examples:
        >>> skill = AnalyzeNitrogenSourcesSkill()  # doctest: +SKIP
        >>> result = skill.execute(  # doctest: +SKIP
        ...     organism="SAMN31331780"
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
        return SkillMetadata(name='analyze-nitrogen-sources', experimental=True, description='Analyze nitrogen source requirements and amino acid biosynthesis', category='simple', parameters=[SkillParameter(name='organism', type='str', description='Organism genome ID (SAMN) or name', required=True), SkillParameter(name='medium', type='str', description='Base medium ID (default: MP)', required=False, default='MP'), SkillParameter(name='validate_transporters', type='bool', description='Check transporter availability (default: False)', required=False, default=False)], examples=['analyze-nitrogen-sources SAMN31331780', "analyze-nitrogen-sources 'E. coli' --validate-transporters True"], requires_database=True, requires_internet=False, dependencies=[], triggers=['analyze nitrogen sources', 'nitrogen utilization', 'nitrogen metabolism'], workflow_stage='implementation', supports_parallel=True)

    def execute(self, organism: str='', medium: str='MP', validate_transporters: bool=False, **kwargs) -> Dict[str, Any]:
        """
        Execute nitrogen source analysis.

        Args:
            organism: Organism genome ID (SAMN) or name
            medium: Base medium ID
            validate_transporters: Check transporter availability

        Returns:
            Dictionary with success status, data, and metadata
        """
        if not organism:
            return {'success': False, 'error': 'organism parameter is required'}
        if self._agent is None:
            self._agent = MetabolicSourceAgent(db_path=self.db_path)
        result = self._agent.analyze_nitrogen_sources(query=f'Analyze nitrogen sources for {organism}', organism=organism, medium=medium, validate_transporters=validate_transporters)
        return result