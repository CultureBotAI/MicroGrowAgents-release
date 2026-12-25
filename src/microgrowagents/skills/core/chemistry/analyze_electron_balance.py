"""
Analyze Electron Balance Skill.

Wraps MetabolicSourceAgent for electron donor/acceptor analysis and redox calculations.
"""
from pathlib import Path
from typing import Any, Dict, List, Optional
from microgrowagents.agents.metabolic_source_agent import MetabolicSourceAgent
from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter

class AnalyzeElectronBalanceSkill(BaseSkill):
    """
    Analyze electron donor/acceptor balance and redox potential.

    Uses MetabolicSourceAgent to:
    - Calculate electron-donating capacity (meq/L)
    - Calculate electron-accepting capacity (meq/L)
    - Calculate redox potential (Eh in mV)
    - Classify redox state (oxidizing/reducing/intermediate)
    - Identify electron balance for metabolic energy

    Examples:
        >>> skill = AnalyzeElectronBalanceSkill()  # doctest: +SKIP
        >>> ingredients = [  # doctest: +SKIP
        ...     {"name": "glucose", "concentration": 10.0},
        ...     {"name": "O2", "concentration": 8.0, "redox_couple": "O2/H2O"}
        ... ]
        >>> result = skill.execute(ingredients=ingredients)  # doctest: +SKIP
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
        self._agent: "MetabolicSourceAgent | None" = None

    def get_metadata(self) -> SkillMetadata:
        """Get skill metadata."""
        return SkillMetadata(name='analyze-electron-balance', description='Analyze electron donor/acceptor balance and redox potential', category='simple', parameters=[SkillParameter(name='ingredients', type='list', description='List of ingredient dicts with name, concentration, formula', required=True), SkillParameter(name='ph', type='float', description='pH value for redox calculations (default: 7.0)', required=False, default=7.0), SkillParameter(name='temperature', type='float', description='Temperature in °C (default: 25.0)', required=False, default=25.0), SkillParameter(name='organism', type='str', description='Optional organism for metabolic matching', required=False)], examples=['analyze-electron-balance --ingredients \'[{"name": "glucose", "concentration": 10.0}]\''], requires_database=False, requires_internet=False, dependencies=[], triggers=['electron balance', 'redox balance', 'analyze redox'], workflow_stage='implementation', supports_parallel=True)

    def execute(self, ingredients: List[Dict[str, Any]] | None=None, ph: float=7.0, temperature: float=25.0, organism: Optional[str]=None, **kwargs) -> Dict[str, Any]:
        """Execute electron balance analysis."""
        if ingredients is None:
            return {'success': False, 'error': 'ingredients parameter is required'}
        if self._agent is None:
            self._agent = MetabolicSourceAgent(db_path=self.db_path)
        donor_result = self._agent.analyze_electron_donors(query='Analyze electron donors', ingredients=ingredients, organism=organism)
        acceptor_result = self._agent.analyze_electron_acceptors(query='Analyze electron acceptors', ingredients=ingredients, ph=ph, temperature=temperature, organism=organism)
        return {'success': True, 'data': {'electron_donors': donor_result.get('data', {}), 'electron_acceptors': acceptor_result.get('data', {}), 'ph': ph, 'temperature': temperature}}