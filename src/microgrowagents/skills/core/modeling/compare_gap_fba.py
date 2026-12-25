"""
Compare Gap FBA Skill.

Wraps GapMindAgent to compare GapMind predictions with FBA.
"""
from pathlib import Path
from typing import Any, Dict, Optional
from microgrowagents.agents.gapmind_agent import GapMindAgent
from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter

class CompareGapFBASkill(BaseSkill):
    """
    Compare GapMind gap analysis with FBA auxotrophy predictions.

    Uses GapMindAgent to:
    - Cross-validate GapMind gaps with FBA predictions
    - Identify agreements and conflicts
    - Provide integrated auxotrophy predictions
    - Support media optimization decisions

    Phase 4: GapMind + FBA integration

    Examples:
        >>> skill = CompareGapFBASkill()  # doctest: +SKIP
        >>> result = skill.run(  # doctest: +SKIP
        ...     query="Compare GapMind and FBA for M. extorquens",
        ...     organism="SAMN31331780",
        ...     media="MP"
        ... )
        >>> "agreement" in result["data"]  # doctest: +SKIP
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
        return SkillMetadata(name='compare-gap-fba', experimental=True, description='Compare GapMind gap analysis with FBA predictions (Phase 4)', category='simple', parameters=[SkillParameter(name='query', type='str', description='Natural language query describing comparison task', required=True), SkillParameter(name='organism', type='str', description='Organism genome ID (SAMN) or name', required=True), SkillParameter(name='media', type='str', description='Medium for FBA comparison (default: MP)', required=False, default='MP')], examples=["compare-gap-fba 'Validate FBA with GapMind' SAMN31331780 --media MP", "compare-gap-fba 'Cross-check auxotrophies' --organism 'E. coli'", "compare-gap-fba 'Compare predictions' SAMN31331780"], dependencies=['predict-growth'], triggers=['compare predictions', 'validate predictions', 'gap vs fba', 'compare gapmind fba'], workflow_stage='implementation', supports_parallel=True)

    def execute(self, query: str='', organism: str='', media: str='MP', **kwargs) -> Dict[str, Any]:
        """
        Execute GapMind/FBA comparison.

        Args:
            query: Natural language query
            organism: Organism genome ID or name
            media: Medium for FBA comparison
            **kwargs: Additional arguments

        Returns:
            Dict with:
                success: bool
                data: Comparison results
                error: Optional error message
        """
        if not organism:
            return {'success': False, 'error': 'organism parameter is required'}
        if self._agent is None:
            self._agent = GapMindAgent(db_path=self.db_path)
        result = self._agent.compare_with_fba(organism=organism, media=media)
        return result