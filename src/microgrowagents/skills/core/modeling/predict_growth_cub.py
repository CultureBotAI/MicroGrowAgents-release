"""
Predict Growth CUB Skill.

Wraps GrowthCodonAgent for CUB-based growth predictions.
"""
from pathlib import Path
from typing import Any, Dict, Optional
from microgrowagents.agents.growthcodon_agent import GrowthCodonAgent
from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter

class PredictGrowthCUBSkill(BaseSkill):
    """
    Predict maximal growth rate using CUB analysis (gRodon2).

    Uses GrowthCodonAgent to:
    - Analyze codon usage bias
    - Predict maximal growth potential
    - Estimate temperature optimum
    - Provide consistency scores

    Phase 6: CUB-based growth prediction

    Examples:
        >>> skill = PredictGrowthCUBSkill()  # doctest: +SKIP
        >>> result = skill.run(  # doctest: +SKIP
        ...     query="Predict max growth for M. extorquens",
        ...     organism="SAMN31331780"
        ... )
        >>> "max_growth_rate" in result["data"]  # doctest: +SKIP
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
        return SkillMetadata(name='predict-growth-cub', experimental=True, description='Predict maximal growth using CUB analysis (Phase 6)', category='simple', parameters=[SkillParameter(name='query', type='str', description='Natural language query describing prediction task', required=True), SkillParameter(name='organism', type='str', description='Organism genome ID (SAMN) or name', required=True), SkillParameter(name='temperature', type='float', description='Temperature for prediction (°C, optional)', required=False), SkillParameter(name='force_refresh', type='bool', description='Force re-analysis (skip cache)', required=False, default=False)], examples=["predict-growth-cub 'Max growth for M. extorquens' SAMN31331780", "predict-growth-cub 'CUB prediction' --organism 'E. coli' --temperature 37", "predict-growth-cub 'Growth potential' SAMN31331780 --force_refresh"], dependencies=[], triggers=['predict growth cub', 'codon usage bias', 'cub prediction'], workflow_stage='implementation', supports_parallel=True)

    def execute(self, query: str='', organism: str='', temperature: Optional[float]=None, force_refresh: bool=False, **kwargs) -> Dict[str, Any]:
        """
        Execute CUB-based growth prediction.

        Args:
            query: Natural language query
            organism: Organism genome ID or name
            temperature: Temperature (°C)
            force_refresh: Force re-analysis
            **kwargs: Additional arguments

        Returns:
            Dict with:
                success: bool
                data: CUB prediction results
                error: Optional error message
        """
        if not organism:
            return {'success': False, 'error': 'organism parameter is required'}
        if self._agent is None:
            self._agent = GrowthCodonAgent(db_path=self.db_path)
        result = self._agent.predict_growth_cub(organism=organism, temperature=temperature, force_refresh=force_refresh)
        return result