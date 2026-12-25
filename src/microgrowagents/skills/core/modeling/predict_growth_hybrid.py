"""
Predict Growth Hybrid Skill.

Wraps GrowthCodonAgent for hybrid CUB+FBA predictions.
"""
from pathlib import Path
from typing import Any, Dict, Optional
from microgrowagents.agents.growthcodon_agent import GrowthCodonAgent
from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter

class PredictGrowthHybridSkill(BaseSkill):
    """
    Predict growth using hybrid CUB + FBA analysis.

    Uses GrowthCodonAgent to:
    - Combine CUB maximal potential with FBA medium-specific growth
    - Calculate CUB/FBA ratio for limitation analysis
    - Identify growth bottlenecks
    - Provide optimization recommendations

    Phase 6: Hybrid CUB+FBA growth prediction

    Examples:
        >>> skill = PredictGrowthHybridSkill()  # doctest: +SKIP
        >>> result = skill.run(  # doctest: +SKIP
        ...     query="Hybrid growth prediction for M. extorquens on MP",
        ...     organism="SAMN31331780",
        ...     media="MP"
        ... )
        >>> "cub_fba_ratio" in result["data"]  # doctest: +SKIP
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
        return SkillMetadata(name='predict-growth-hybrid', experimental=True, description='Predict growth using hybrid CUB+FBA analysis (Phase 6)', category='simple', parameters=[SkillParameter(name='query', type='str', description='Natural language query describing prediction task', required=True), SkillParameter(name='organism', type='str', description='Organism genome ID (SAMN) or name', required=True), SkillParameter(name='media', type='str', description='Medium for FBA prediction (default: MP)', required=False, default='MP'), SkillParameter(name='temperature', type='float', description='Temperature for CUB prediction (°C, optional)', required=False)], examples=["predict-growth-hybrid 'Hybrid prediction on MP' SAMN31331780 --media MP", "predict-growth-hybrid 'Combined CUB+FBA' --organism 'E. coli'", "predict-growth-hybrid 'Growth analysis' SAMN31331780 --temperature 37"], dependencies=['predict-growth', 'predict-growth-cub'], triggers=['hybrid prediction', 'combined prediction', 'fba cub hybrid'], workflow_stage='implementation', supports_parallel=True)

    def execute(self, query: str='', organism: str='', media: str='MP', temperature: Optional[float]=None, **kwargs) -> Dict[str, Any]:
        """
        Execute hybrid CUB+FBA prediction.

        Args:
            query: Natural language query
            organism: Organism genome ID or name
            media: Medium for FBA prediction
            temperature: Temperature (°C)
            **kwargs: Additional arguments

        Returns:
            Dict with:
                success: bool
                data: Hybrid prediction results with CUB/FBA ratio
                error: Optional error message
        """
        if not organism:
            return {'success': False, 'error': 'organism parameter is required'}
        if self._agent is None:
            self._agent = GrowthCodonAgent(db_path=self.db_path)
        result = self._agent.predict_growth_hybrid(organism=organism, media=media, temperature=temperature)
        return result