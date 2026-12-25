"""
Predict Growth Skill.

Wraps GEMsemblerAgent to predict growth via FBA.
"""
from typing import Any, Dict, Optional
from pathlib import Path
from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter
from microgrowagents.agents.gemsembler_agent import GEMsemblerAgent

class PredictGrowthSkill(BaseSkill):
    """
    Predict growth rate using FBA.

    Uses GEMsemblerAgent to:
    - Load or reconstruct metabolic model
    - Convert medium to COBRA constraints
    - Run FBA optimization
    - Identify essential nutrients
    - Report growth rate and feasibility

    Phase 3: MP medium support (custom media in Phase 5)

    Examples:
        >>> skill = PredictGrowthSkill()  # doctest: +SKIP
        >>> result = skill.run(  # doctest: +SKIP
        ...     query="Predict growth for M. extorquens on MP medium",
        ...     organism="SAMN31331780",
        ...     media="MP"
        ... )
        >>> "growth_rate" in result  # doctest: +SKIP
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
        self._agent: "GEMsemblerAgent | None" = None

    def get_metadata(self) -> SkillMetadata:
        """
        Get skill metadata.

        Returns:
            SkillMetadata with parameters and examples
        """
        return SkillMetadata(name='predict-growth', description='Predict growth rate using FBA (Phase 3)', category='simple', parameters=[SkillParameter(name='query', type='str', description='Natural language query describing prediction task', required=True), SkillParameter(name='organism', type='str', description='Organism genome ID (SAMN) or name', required=False), SkillParameter(name='media', type='str', description='Medium name (default: MP)', required=False, default='MP'), SkillParameter(name='model_id', type='str', description='Specific model ID to use (optional)', required=False)], examples=["predict-growth 'Predict growth for M. extorquens on MP' SAMN31331780", "predict-growth 'Test E. coli growth' SAMN00114986 --media MP", "predict-growth 'Growth prediction' --model_id SAMN31331780_carveme_v1 --media MP"], dependencies=[], triggers=['predict growth', 'growth prediction', 'fba prediction', 'flux balance analysis'], workflow_stage='implementation', supports_parallel=True)

    def execute(self, query: str='', organism: Optional[str]=None, media: str='MP', model_id: Optional[str]=None, **kwargs) -> Dict[str, Any]:
        """
        Execute growth prediction.

        Args:
            query: Natural language query
            organism: Organism genome ID or name
            media: Medium name (default: MP)
            model_id: Specific model ID to use (optional)
            **kwargs: Additional arguments

        Returns:
            Dict with:
                success: bool
                data: Growth prediction results
                error: Optional error message
        """
        if not organism and (not model_id):
            return {'success': False, 'error': 'Either organism or model_id parameter is required'}
        if self._agent is None:
            self._agent = GEMsemblerAgent(db_path=self.db_path)
        result = self._agent.predict_growth(query=query, organism=organism, media=media, model_id=model_id)
        return result