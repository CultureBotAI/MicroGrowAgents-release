"""
Skill: Analyze Transporters

Unified skill for transporter analysis with two modes:
1. Annotate: Find and classify all transporters in a genome
2. Predict: Predict which transporters are needed for specific ingredients/cofactors
"""
from pathlib import Path
from typing import Dict, Any, Optional, List
from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter
from microgrowagents.agents.transporter_agent import TransporterAgent

class AnalyzeTransportersSkill(BaseSkill):
    """
    Unified transporter analysis skill with annotation and prediction modes.

    Mode 'annotate':
        Find and annotate transporter systems in a genome, classifying them
        by type (ABC, MFS, PTS, etc.).

    Mode 'predict':
        Predict which transporters are needed to uptake specific ingredients
        and cofactors from a growth medium.
    """

    def __init__(self, db_path: Optional[Path]=None):
        """Initialize skill with database path."""
        super().__init__()
        self.db_path = db_path or Path('data/processed/microgrow.duckdb')
        self.agent: "TransporterAgent | None" = None

    def get_metadata(self) -> SkillMetadata:
        """Get skill metadata."""
        return SkillMetadata(name='analyze-transporters', description='Analyze transporter systems: annotate genome or predict requirements', category='simple', requires_database=True, requires_internet=False, parameters=[SkillParameter(name='mode', description="Analysis mode: 'annotate' (find all transporters) or 'predict' (predict requirements)", type='string', required=False, default='annotate'), SkillParameter(name='organism', description='Organism ID or name', type='string', required=True), SkillParameter(name='substrate', description='[Annotate mode] Substrate to search for (optional)', type='string', required=False), SkillParameter(name='transporter_type', description='[Annotate mode] Transporter type (ABC, MFS, PTS, etc.)', type='string', required=False), SkillParameter(name='include_statistics', description='[Annotate mode] Include statistical summary', type='boolean', required=False, default=True), SkillParameter(name='ingredients', description='[Predict mode] List of medium ingredients', type='list', required=False), SkillParameter(name='cofactors', description='[Predict mode] List of required cofactors', type='list', required=False)], examples=["analyze-transporters mode='annotate' organism='Escherichia coli'", "analyze-transporters mode='annotate' organism='SAMN31331780' substrate='iron'", "analyze-transporters mode='annotate' organism='SAMN31331780' transporter_type='ABC'", "analyze-transporters mode='predict' organism='SAMN31331780' ingredients=['glucose','iron','magnesium']", "analyze-transporters mode='predict' organism='Escherichia coli' cofactors=['biotin','thiamin']", "analyze-transporters mode='predict' organism='SAMN31331780' ingredients=['methanol'] cofactors=['PQQ','biotin']"], dependencies=[], triggers=['analyze transporters', 'transporter analysis', 'membrane transport'], workflow_stage='implementation', supports_parallel=True)

    def execute(self, organism: str, mode: str='annotate', substrate: Optional[str]=None, transporter_type: Optional[str]=None, include_statistics: bool=True, ingredients: Optional[List[str]]=None, cofactors: Optional[List[str]]=None, **kwargs) -> Dict[str, Any]:  # type: ignore[override]  # intentional skill-specific signature
        """
        Execute transporter analysis based on selected mode.

        Args:
            organism: Organism ID or name
            mode: 'annotate' or 'predict'
            substrate: [Annotate] Optional substrate to search for
            transporter_type: [Annotate] Optional transporter type filter
            include_statistics: [Annotate] Include statistical summary
            ingredients: [Predict] List of medium ingredients
            cofactors: [Predict] List of required cofactors

        Returns:
            Dict with transporter analysis results

        Examples:
            >>> # Annotate all transporters
            >>> skill = AnalyzeTransportersSkill()
            >>> result = skill.execute(
            ...     organism="SAMN31331780",
            ...     mode="annotate"
            ... )
            >>> assert result["success"] is True

            >>> # Predict transport requirements
            >>> result = skill.execute(
            ...     organism="SAMN31331780",
            ...     mode="predict",
            ...     ingredients=["glucose", "iron"],
            ...     cofactors=["biotin"]
            ... )
            >>> assert result["success"] is True
        """
        try:
            if self.agent is None:
                self.agent = TransporterAgent(db_path=self.db_path)
            if mode == 'annotate':
                return self._execute_annotate(organism=organism, substrate=substrate, transporter_type=transporter_type, include_statistics=include_statistics)
            elif mode == 'predict':
                return self._execute_predict(organism=organism, ingredients=ingredients, cofactors=cofactors)
            else:
                return {'success': False, 'error': f"Invalid mode '{mode}'. Must be 'annotate' or 'predict'."}
        except Exception as e:
            return {'success': False, 'error': f'Transporter analysis failed: {str(e)}'}

    def _execute_annotate(self, organism: str, substrate: Optional[str]=None, transporter_type: Optional[str]=None, include_statistics: bool=True) -> Dict[str, Any]:
        """
        Execute annotation mode: find and classify transporters.

        Args:
            organism: Organism ID or name
            substrate: Optional substrate to search for
            transporter_type: Optional transporter type filter
            include_statistics: Include statistical summary

        Returns:
            Dict with transporter annotations
        """
        assert self.agent is not None  # initialized in execute()
        if substrate or transporter_type:
            return self.agent.find_transporters(query=f'find transporters for {organism}', organism=organism, substrate=substrate, transporter_type=transporter_type)
        else:
            return self.agent.annotate_transporters(query=f'annotate all transporters for {organism}', organism=organism, include_statistics=include_statistics)

    def _execute_predict(self, organism: str, ingredients: Optional[List[str]]=None, cofactors: Optional[List[str]]=None) -> Dict[str, Any]:
        """
        Execute prediction mode: predict transport requirements.

        Args:
            organism: Organism ID
            ingredients: List of medium ingredients
            cofactors: List of required cofactors

        Returns:
            Dict with predicted transport requirements
        """
        assert self.agent is not None  # initialized in execute()
        if not ingredients and (not cofactors):
            return {'success': False, 'error': "Predict mode requires either 'ingredients' or 'cofactors'"}
        return self.agent.predict_transport_requirements(query=f'predict transport requirements for {organism}', organism=organism, ingredients=ingredients or [], cofactors=cofactors or [])