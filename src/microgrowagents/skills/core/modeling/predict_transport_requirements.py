"""
Skill: Predict Transport Requirements

DEPRECATED: This skill has been consolidated into analyze_transporters.py
Use: analyze-transporters mode='predict' instead

This file is kept for backward compatibility but will be removed in a future version.

Simple skill for predicting transporter requirements based on medium composition.
"""
from pathlib import Path
from typing import Dict, Any, Optional, List
from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter
from microgrowagents.agents.transporter_agent import TransporterAgent

class PredictTransportRequirementsSkill(BaseSkill):
    """
    Predict transporter requirements for medium ingredients and cofactors.

    This skill analyzes which transporters are needed for an organism to
    uptake ingredients and cofactors from a growth medium.
    """

    def __init__(self, db_path: Optional[Path]=None):
        """Initialize skill with database path."""
        super().__init__()
        self.db_path = db_path or Path('data/processed/microgrow.duckdb')
        self.agent: "TransporterAgent | None" = None

    def get_metadata(self) -> SkillMetadata:
        """Get skill metadata."""
        return SkillMetadata(name='predict-transport-requirements', description='Predict transporter requirements based on medium composition', category='simple', requires_database=True, requires_internet=False, parameters=[SkillParameter(name='organism', description='Organism ID', type='string', required=True), SkillParameter(name='ingredients', description='List of medium ingredients', type='list', required=False), SkillParameter(name='cofactors', description='List of required cofactors', type='list', required=False)], examples=["predict-transport-requirements organism='SAMN31331780' ingredients=['glucose','iron','magnesium']", "predict-transport-requirements organism='Escherichia coli' cofactors=['biotin','thiamin']", "predict-transport-requirements organism='SAMN31331780' ingredients=['methanol'] cofactors=['PQQ','biotin']"], dependencies=[], triggers=['predict transport', 'transporter requirements', 'nutrient transport'], workflow_stage='implementation', supports_parallel=True)

    def execute(self, organism: str, ingredients: Optional[List[str]]=None, cofactors: Optional[List[str]]=None, **kwargs) -> Dict[str, Any]:  # type: ignore[override]  # intentional skill-specific signature
        """
        Execute transport requirement prediction.

        Args:
            organism: Organism ID
            ingredients: List of medium ingredients
            cofactors: List of required cofactors

        Returns:
            Dict with predicted transport requirements
        """
        try:
            if not ingredients and (not cofactors):
                return {'success': False, 'error': 'Must provide either ingredients or cofactors'}
            if self.agent is None:
                self.agent = TransporterAgent(db_path=self.db_path)
            result = self.agent.predict_transport_requirements(query=f'predict transport requirements for {organism}', organism=organism, ingredients=ingredients or [], cofactors=cofactors or [])
            return result
        except Exception as e:
            return {'success': False, 'error': f'Transport prediction failed: {str(e)}'}