"""
Skill: Annotate Transporters

DEPRECATED: This skill has been consolidated into analyze_transporters.py
Use: analyze-transporters mode='annotate' instead

This file is kept for backward compatibility but will be removed in a future version.

Simple skill for finding and annotating transporter systems in microbial genomes.
"""
from pathlib import Path
from typing import Dict, Any, Optional
from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter
from microgrowagents.agents.transporter_agent import TransporterAgent

class AnnotateTransportersSkill(BaseSkill):
    """
    Find and annotate transporter systems in a genome.

    This skill uses TransporterAgent to identify transporters and classify them
    by type (ABC, MFS, PTS, etc.).
    """

    def __init__(self, db_path: Optional[Path]=None):
        """Initialize skill with database path."""
        super().__init__()
        self.db_path = db_path or Path('data/processed/microgrow.duckdb')
        self.agent: "TransporterAgent | None" = None

    def get_metadata(self) -> SkillMetadata:
        """Get skill metadata."""
        return SkillMetadata(name='annotate-transporters', description='Find and annotate transporter systems in microbial genomes', category='simple', requires_database=True, requires_internet=False, parameters=[SkillParameter(name='organism', description='Organism ID or name', type='string', required=True), SkillParameter(name='substrate', description='Substrate to search for (optional)', type='string', required=False), SkillParameter(name='transporter_type', description='Transporter type (ABC, MFS, PTS, etc.)', type='string', required=False), SkillParameter(name='include_statistics', description='Include statistical summary', type='boolean', required=False, default=True)], examples=["annotate-transporters organism='Escherichia coli'", "annotate-transporters organism='SAMN31331780' substrate='iron'", "annotate-transporters organism='SAMN31331780' transporter_type='ABC'"], dependencies=[], triggers=['annotate transporters', 'transporter annotation', 'classify transporters'], workflow_stage='implementation', supports_parallel=True)

    def execute(self, organism: str, substrate: Optional[str]=None, transporter_type: Optional[str]=None, include_statistics: bool=True, **kwargs) -> Dict[str, Any]:  # type: ignore[override]  # intentional skill-specific signature
        """
        Execute transporter annotation.

        Args:
            organism: Organism ID or name
            substrate: Optional substrate to search for
            transporter_type: Optional transporter type filter
            include_statistics: Include statistical summary

        Returns:
            Dict with transporter annotations
        """
        try:
            if self.agent is None:
                self.agent = TransporterAgent(db_path=self.db_path)
            if substrate or transporter_type:
                result = self.agent.find_transporters(query=f'find transporters for {organism}', organism=organism, substrate=substrate, transporter_type=transporter_type)
            else:
                result = self.agent.annotate_transporters(query=f'annotate all transporters for {organism}', organism=organism, include_statistics=include_statistics)
            return result
        except Exception as e:
            return {'success': False, 'error': f'Transporter annotation failed: {str(e)}'}