"""
Reconstruct Model Skill.

Wraps GEMsemblerAgent to reconstruct genome-scale metabolic models.
"""
from typing import Any, Dict, Optional
from pathlib import Path
from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter
from microgrowagents.agents.gemsembler_agent import GEMsemblerAgent

class ReconstructModelSkill(BaseSkill):
    """
    Reconstruct genome-scale metabolic model using CarveMe.

    Uses GEMsemblerAgent to:
    - Build metabolic models from genome annotations
    - Validate models with FBA
    - Cache models for reuse
    - Report model statistics (reactions, metabolites, genes)

    Phase 2: CarveMe only (ModelSEED and gapseq in Phase 4)

    Examples:
        >>> skill = ReconstructModelSkill()  # doctest: +SKIP
        >>> result = skill.run(  # doctest: +SKIP
        ...     query="Reconstruct model for M. extorquens",
        ...     organism="SAMN31331780",
        ...     tool="carveme"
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
        self._agent: "GEMsemblerAgent | None" = None

    def get_metadata(self) -> SkillMetadata:
        """
        Get skill metadata.

        Returns:
            SkillMetadata with parameters and examples
        """
        return SkillMetadata(name='reconstruct-model', description='Reconstruct genome-scale metabolic model using CarveMe (Phase 2)', category='simple', parameters=[SkillParameter(name='query', type='str', description='Natural language query describing reconstruction task', required=True), SkillParameter(name='organism', type='str', description='Organism genome ID (SAMN) or name', required=True), SkillParameter(name='tool', type='str', description='Reconstruction tool (carveme only in Phase 2)', required=False, default='carveme', options=['carveme']), SkillParameter(name='universe', type='str', description='Metabolic universe/database (default: BiGG)', required=False), SkillParameter(name='gapfill', type='bool', description='Enable gap-filling (default: True)', required=False, default=True), SkillParameter(name='force', type='bool', description='Force reconstruction even if cached model exists', required=False, default=False)], examples=["reconstruct-model 'Build model for M. extorquens' SAMN31331780", "reconstruct-model 'Reconstruct E. coli model' SAMN00114986 --tool carveme --gapfill True", "reconstruct-model 'Rebuild model' SAMN31331780 --force True"], dependencies=[], triggers=['reconstruct model', 'build model', 'create metabolic model'], workflow_stage='implementation', supports_parallel=False)

    def execute(self, query: str='', organism: Optional[str]=None, tool: str='carveme', universe: Optional[str]=None, gapfill: bool=True, force: bool=False, **kwargs) -> Dict[str, Any]:
        """
        Execute model reconstruction.

        Args:
            query: Natural language query
            organism: Organism genome ID or name
            tool: Reconstruction tool (carveme only in Phase 2)
            universe: Metabolic universe (optional)
            gapfill: Enable gap-filling
            force: Force reconstruction
            **kwargs: Additional arguments

        Returns:
            Dict with:
                success: bool
                data: Model reconstruction results
                error: Optional error message
        """
        if not organism:
            return {'success': False, 'error': 'organism parameter is required'}
        if self._agent is None:
            self._agent = GEMsemblerAgent(db_path=self.db_path)
        result = self._agent.reconstruct_model(query=query, organism=organism, tool=tool, universe=universe, gapfill=gapfill, force=force)
        return result