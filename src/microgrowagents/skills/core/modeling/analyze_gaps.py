"""
Analyze Gaps Skill.

Wraps GapMindAgent to analyze metabolic pathway gaps.
"""
from pathlib import Path
from typing import Any, Dict, Optional
from microgrowagents.agents.gapmind_agent import GapMindAgent
from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter

class AnalyzeGapsSkill(BaseSkill):
    """
    Analyze amino acid biosynthesis gaps using GapMind.

    Uses GapMindAgent to:
    - Analyze 17 amino acid biosynthesis pathways + chorismate
    - Detect metabolic gaps and auxotrophies
    - Provide confidence-scored pathway completeness
    - Cross-validate with genome annotations

    Phase 4: GapMind metabolic gap analysis

    Examples:
        >>> skill = AnalyzeGapsSkill()  # doctest: +SKIP
        >>> result = skill.run(  # doctest: +SKIP
        ...     query="Analyze amino acid gaps for M. extorquens",
        ...     organism="SAMN31331780"
        ... )
        >>> "gaps" in result["data"]  # doctest: +SKIP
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
        return SkillMetadata(name='analyze-gaps', experimental=True, description='Analyze amino acid biosynthesis gaps using GapMind (Phase 4)', category='simple', parameters=[SkillParameter(name='query', type='str', description='Natural language query describing gap analysis task', required=True), SkillParameter(name='organism', type='str', description='Organism genome ID (SAMN) or name', required=True), SkillParameter(name='force_refresh', type='bool', description='Force re-analysis (skip cache)', required=False, default=False)], examples=["analyze-gaps 'Check auxotrophies for M. extorquens' SAMN31331780", "analyze-gaps 'Amino acid gaps' --organism 'E. coli'", "analyze-gaps 'Metabolic gaps' SAMN31331780 --force_refresh"], dependencies=[], triggers=['analyze gaps', 'metabolic gaps', 'pathway gaps'], workflow_stage='implementation', supports_parallel=True)

    def execute(self, query: str='', organism: str='', force_refresh: bool=False, **kwargs) -> Dict[str, Any]:
        """
        Execute gap analysis.

        Args:
            query: Natural language query
            organism: Organism genome ID or name
            force_refresh: Force re-analysis (skip cache)
            **kwargs: Additional arguments

        Returns:
            Dict with:
                success: bool
                data: Gap analysis results
                error: Optional error message
        """
        if not organism:
            return {'success': False, 'error': 'organism parameter is required'}
        if self._agent is None:
            self._agent = GapMindAgent(db_path=self.db_path)
        result = self._agent.analyze_amino_acid_pathways(organism=organism, force_refresh=force_refresh)
        return result