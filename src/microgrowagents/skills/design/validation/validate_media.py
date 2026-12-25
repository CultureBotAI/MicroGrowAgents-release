"""
Validate Media Skill.

Wraps MediaMatchAgent to validate media recommendations with FBA.
"""
from pathlib import Path
from typing import Any, Dict, Optional
from microgrowagents.agents.mediamatch_agent import MediaMatchAgent
from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter

class ValidateMediaSkill(BaseSkill):
    """
    Validate recommended media using FBA.

    Uses MediaMatchAgent to:
    - Load metabolic model (via GEMsemblerAgent)
    - Run FBA with recommended medium
    - Check growth feasibility
    - Provide validation results

    Phase 5: FBA-based media validation

    Examples:
        >>> skill = ValidateMediaSkill()  # doctest: +SKIP
        >>> result = skill.run(  # doctest: +SKIP
        ...     query="Validate LB medium for M. extorquens",
        ...     organism="SAMN31331780",
        ...     medium_id="LB"
        ... )
        >>> "growth_feasible" in result["data"]  # doctest: +SKIP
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
        self._agent: "MediaMatchAgent | None" = None

    def get_metadata(self) -> SkillMetadata:
        """
        Get skill metadata.

        Returns:
            SkillMetadata with parameters and examples
        """
        return SkillMetadata(name='validate-media', description='Validate media recommendations using FBA (Phase 5)', category='simple', parameters=[SkillParameter(name='query', type='str', description='Natural language query describing validation task', required=True), SkillParameter(name='organism', type='str', description='Organism genome ID (SAMN) or name', required=True), SkillParameter(name='medium_id', type='str', description='Medium ID to validate', required=True)], examples=["validate-media 'Check if LB works' SAMN31331780 --medium_id LB", "validate-media 'Validate M9' --organism 'E. coli' --medium_id M9", "validate-media 'Test medium' SAMN31331780 --medium_id MP"], dependencies=['predict-growth'], triggers=['validate media', 'check medium', 'verify formulation'], workflow_stage='testing', supports_parallel=True)

    def execute(self, query: str='', organism: str='', medium_id: str='', **kwargs) -> Dict[str, Any]:
        """
        Execute media validation.

        Args:
            query: Natural language query
            organism: Organism genome ID or name
            medium_id: Medium ID to validate
            **kwargs: Additional arguments

        Returns:
            Dict with:
                success: bool
                data: Validation results
                error: Optional error message
        """
        if not organism:
            return {'success': False, 'error': 'organism parameter is required'}
        if not medium_id:
            return {'success': False, 'error': 'medium_id parameter is required'}
        if self._agent is None:
            self._agent = MediaMatchAgent(db_path=self.db_path)
        result = self._agent.validate_media(organism=organism, medium_id=medium_id)
        return result