"""
Reconcile Growth Predictions Skill.

Wraps ReconcileAgent to compare experimental growth results against predictions
from multiple data sources (genome, FBA, GapMind, literature).
"""
from typing import Any, Dict, Optional
from pathlib import Path
from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter
from microgrowagents.agents.reconcile_agent import ReconcileAgent

class ReconcileGrowthPredictionsSkill(BaseSkill):
    """
    Reconcile experimental growth results against predictions.

    Uses ReconcileAgent to:
    - Compare 69 experimental media conditions against predictions
    - Analyze ingredient-level dose-response effects
    - Validate organism-level auxotrophy predictions
    - Generate comprehensive discrepancy reports
    - Calculate data source reliability scores

    Analysis Types:
    - condition: Condition-level reconciliation (69 media formulations)
    - ingredient: Ingredient effect analysis (dose-response curves)
    - organism: Organism requirements validation (auxotrophy confirmation)
    - comprehensive: All analyses + integrated report

    Examples:
        >>> skill = ReconcileGrowthPredictionsSkill()
        >>> result = skill.run(
        ...     experimental_data_path="outputs/experimental_analysis",
        ...     source_data_id="v10_maxprooptblock_long__results",
        ...     organism="SAMN31331780",
        ...     analysis_type="comprehensive"
        ... )
        >>> result["success"]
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
        self._agent: "ReconcileAgent | None" = None

    def get_metadata(self) -> SkillMetadata:
        """
        Get skill metadata.

        Returns:
            SkillMetadata with parameters and examples
        """
        return SkillMetadata(name='reconcile-growth-predictions', experimental=True, description='Reconcile experimental growth results against predictions from genome, FBA, GapMind, and literature', category='simple', parameters=[SkillParameter(name='experimental_data_path', type='str', description='Path to replicate_statistics.tsv file or directory', required=True), SkillParameter(name='source_data_id', type='str', description="Source experimental data ID for file prefixing (e.g., 'v10_maxprooptblock_long__results')", required=False, default=None), SkillParameter(name='organism', type='str', description='Organism ID (SAMN format) for predictions', required=True), SkillParameter(name='analysis_type', type='str', description="Type of analysis: 'condition', 'ingredient', 'organism', or 'comprehensive'", required=False, default='comprehensive'), SkillParameter(name='output_dir', type='str', description='Output directory for reconciliation results', required=False, default='outputs/reconciliation'), SkillParameter(name='include_literature', type='bool', description='Whether to include literature search (slower)', required=False, default=True), SkillParameter(name='growth_threshold', type='float', description='OD600 threshold for growth classification', required=False, default=0.1)], examples=['Reconcile experimental growth results for Methylorubrum extorquens AM1', 'Compare FBA predictions against experimental OD600 measurements', 'Validate auxotrophy predictions from genome annotations', 'Analyze ingredient dose-response curves vs literature ranges'], dependencies=['predict-growth'], triggers=['reconcile predictions', 'compare experimental', 'validate predictions'], workflow_stage='review', supports_parallel=True)

    def _get_agent(self) -> ReconcileAgent:
        """
        Get ReconcileAgent instance (lazy initialization).

        Returns:
            ReconcileAgent instance
        """
        if self._agent is None:
            self._agent = ReconcileAgent(db_path=self.db_path)
        return self._agent

    def execute(self, **kwargs) -> Dict[str, Any]:
        """
        Execute reconciliation analysis (required by BaseSkill).

        Args:
            **kwargs: Reconciliation parameters

        Returns:
            Dictionary with reconciliation results
        """
        return self._run_reconciliation(**kwargs)

    def _run_reconciliation(self, experimental_data_path: str, organism: str, source_data_id: Optional[str]=None, analysis_type: str='comprehensive', output_dir: str='outputs/reconciliation', include_literature: bool=True, growth_threshold: float=0.1, **kwargs) -> Dict[str, Any]:
        """
        Execute reconciliation analysis.

        Args:
            experimental_data_path: Path to replicate_statistics.tsv or directory
            organism: Organism ID (SAMN format)
            source_data_id: Optional source data ID for file prefixing
            analysis_type: Type of analysis ('condition', 'ingredient', 'organism', 'comprehensive')
            output_dir: Output directory for results
            include_literature: Whether to include literature search
            growth_threshold: OD600 threshold for growth classification
            **kwargs: Additional parameters

        Returns:
            Dictionary with reconciliation results:
                - success: True if completed
                - analysis_type: Type of analysis performed
                - output_dir: Path to output directory
                - discrepancy_count: Number of discrepancies found (condition-level)
                - reliability_scores: Data source confidence scores (comprehensive)
                - output_files: Dict of output file paths

        Example:
            >>> skill = ReconcileGrowthPredictionsSkill()
            >>> result = skill.run(
            ...     experimental_data_path="outputs/experimental_analysis",
            ...     source_data_id="v10_maxprooptblock_long__results",
            ...     organism="SAMN31331780",
            ...     analysis_type="comprehensive"
            ... )
            >>> result["success"]
            True
            >>> result["discrepancy_count"]
            23
        """
        agent = self._get_agent()
        query_map = {'condition': 'condition level reconciliation', 'ingredient': 'ingredient effects reconciliation', 'organism': 'organism requirements reconciliation', 'comprehensive': 'comprehensive reconciliation'}
        query = query_map.get(analysis_type, 'comprehensive reconciliation')
        agent_kwargs = {'experimental_data_path': experimental_data_path, 'organism': organism, 'source_data_id': source_data_id, 'output_dir': output_dir, 'growth_threshold': growth_threshold}
        if analysis_type == 'comprehensive':
            agent_kwargs['include_literature'] = include_literature
        result = agent.execute(query=query, **agent_kwargs)
        if result.get('success'):
            result['analysis_type'] = analysis_type
        return result

def reconcile_growth_predictions(experimental_data_path: str, organism: str, source_data_id: Optional[str]=None, analysis_type: str='comprehensive', output_dir: str='outputs/reconciliation', include_literature: bool=True, growth_threshold: float=0.1, db_path: Optional[Path]=None, **kwargs) -> Dict[str, Any]:
    """
    Reconcile experimental growth results against predictions from multiple data sources.

    This function orchestrates the complete reconciliation workflow:
    1. Load experimental results with source data ID prefixing
    2. Gather predictions from all data sources
    3. Execute requested analysis type(s)
    4. Generate TSV tables and Markdown report
    5. Calculate data source reliability scores

    Args:
        experimental_data_path: Path to replicate_statistics.tsv or directory
        organism: Organism ID for predictions (SAMN* format)
        source_data_id: Source experimental data ID for file prefixing
        analysis_type: Type of analysis ('comprehensive', 'condition', 'ingredient', 'organism')
        output_dir: Output directory for reconciliation results
        include_literature: Whether to include literature search (slower)
        growth_threshold: Minimum OD600 for growth classification
        db_path: Path to DuckDB database (optional)
        **kwargs: Additional parameters

    Returns:
        result: Dictionary containing:
            - success: True if completed successfully
            - status: "success" or "error"
            - analysis_type: Type of analysis performed
            - output_dir: Path to output directory
            - discrepancy_count: Number of discrepancies found
            - reliability_scores: Dict of data source confidence scores
            - output_files: Dict of TSV file paths
            - error: Error message (if success=False)

    Example:
        >>> result = reconcile_growth_predictions(
        ...     experimental_data_path="outputs/experimental_analysis",
        ...     source_data_id="v10_maxprooptblock_long__results",
        ...     organism="SAMN31331780",
        ...     analysis_type="comprehensive"
        ... )
        >>> result['status']
        'success'
        >>> result['discrepancy_count']
        23
    """
    skill = ReconcileGrowthPredictionsSkill(db_path=db_path)
    result = skill._run_reconciliation(experimental_data_path=experimental_data_path, organism=organism, source_data_id=source_data_id, analysis_type=analysis_type, output_dir=output_dir, include_literature=include_literature, growth_threshold=growth_threshold, **kwargs)
    if isinstance(result, dict):
        result['status'] = 'success' if result.get('success') else 'error'
    return result