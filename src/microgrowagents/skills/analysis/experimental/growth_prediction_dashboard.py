"""
Skill: Growth Prediction Dashboard

Cross-validation skill that combines 3 growth prediction methods:
1. GEMsemblerAgent - FBA (medium-specific growth rate)
2. GrowthCodonAgent - CUB (genetic maximum growth potential)
3. Hybrid - Combined analysis (bottleneck identification)

Provides visual comparison of FBA vs CUB and automatic bottleneck diagnosis.
"""
from pathlib import Path
from typing import Dict, Any, Optional, List
from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter
from microgrowagents.agents.gemsembler_agent import GEMsemblerAgent
from microgrowagents.agents.growthcodon_agent import GrowthCodonAgent

class GrowthPredictionDashboardSkill(BaseSkill):
    """
    Cross-validate growth predictions using 3 methods with bottleneck analysis.

    This skill runs three growth prediction methods and compares results to
    identify growth-limiting factors.

    Methods:
    1. **FBA** (GEMsemblerAgent): Medium-specific prediction
       - Uses genome-scale metabolic model (GEM)
       - Predicts growth rate given medium composition
       - Identifies missing nutrients/pathways
       - Answer: "Will this medium work?"

    2. **CUB** (GrowthCodonAgent): Genetic maximum prediction
       - Uses codon usage bias (gRodon2)
       - Predicts maximum growth potential from genome
       - Independent of medium composition
       - Answer: "What's the genetic potential?"

    3. **Hybrid** (GrowthCodonAgent): Bottleneck analysis
       - Compares FBA vs CUB ratio
       - Identifies limiting factor:
         * Ratio ≈ 1.0 → Medium is adequate, growing at genetic potential
         * Ratio < 0.5 → Medium-limited (add nutrients)
         * Ratio < 0.3 → Severely medium-limited (missing essentials)
       - Answer: "What's limiting growth?"

    Bottleneck Diagnosis:
    - **Genetic limitation** (FBA/CUB > 0.8): Genome constrains growth, medium is adequate
    - **Medium limitation** (FBA/CUB < 0.5): Medium lacks nutrients, add ingredients
    - **Severe limitation** (FBA/CUB < 0.3): Critical nutrients missing
    - **Balanced** (0.5 ≤ FBA/CUB ≤ 0.8): Moderate limitation, optimize medium

    Example:
        >>> skill = GrowthPredictionDashboardSkill()
        >>> result = skill.execute(
        ...     organism="SAMN31331780",
        ...     medium="MP",
        ...     fasta_path="genome.faa"
        ... )
        >>> result["success"]
        True
        >>> dashboard = result["data"]["dashboard"]
        >>> dashboard["fba_growth_rate"]  # e.g., 0.3 h^-1
        0.3
        >>> dashboard["cub_max_growth_rate"]  # e.g., 0.6 h^-1
        0.6
        >>> dashboard["bottleneck"]  # 'medium-limited'
        'medium-limited'
        >>> dashboard["recommendation"]  # 'Add nitrogen source and trace elements'
        'Add nitrogen source and trace elements'
    """

    def __init__(self, db_path: Optional[Path]=None):
        """Initialize skill with growth prediction agents."""
        super().__init__()
        self.db_path = db_path or Path('data/processed/microgrow.duckdb')
        self.gemsembler_agent: "GEMsemblerAgent | None" = None
        self.growthcodon_agent: "GrowthCodonAgent | None" = None

    def get_metadata(self) -> SkillMetadata:
        """Get skill metadata."""
        return SkillMetadata(name='growth-prediction-dashboard', experimental=True, description='Cross-validate growth predictions using FBA + CUB + Hybrid with bottleneck analysis', category='simple', requires_database=True, requires_internet=False, parameters=[SkillParameter(name='organism', description='Organism ID (SAMN) or name', type='string', required=True), SkillParameter(name='medium', description='Medium name or composition (for FBA)', type='string', required=True), SkillParameter(name='fasta_path', description='Path to protein FASTA file (required for GEM building and CUB)', type='string', required=True), SkillParameter(name='temperature', description='Growth temperature (°C) for CUB adjustment', type='float', required=False, default=30.0)], examples=["growth-prediction-dashboard organism='SAMN31331780' medium='MP' fasta_path='protein.faa'", "growth-prediction-dashboard organism='E. coli' medium='LB' fasta_path='genome.faa' temperature=37.0"], dependencies=['predict-growth'], triggers=['growth dashboard', 'prediction dashboard', 'visualize predictions'], workflow_stage='review', supports_parallel=True)

    def execute(self, organism: str, medium: str, fasta_path: str, temperature: float=30.0, **kwargs) -> Dict[str, Any]:  # type: ignore[override]  # intentional skill-specific signature
        """
        Execute growth prediction dashboard with bottleneck analysis.

        Args:
            organism: Organism ID or name
            medium: Medium name or composition
            fasta_path: Path to protein FASTA file
            temperature: Growth temperature (°C)

        Returns:
            Dict with:
                success: bool
                data:
                    dashboard: Dict with all predictions and bottleneck analysis
                    method_results: Dict[method, Dict] with raw results
                    visualization_data: Data for plotting FBA vs CUB
                    recommendations: List of actionable recommendations
                metadata:
                    organism: Organism ID
                    medium: Medium name
                    methods_used: List of methods
        """
        try:
            if self.gemsembler_agent is None:
                self.gemsembler_agent = GEMsemblerAgent(db_path=self.db_path)
            if self.growthcodon_agent is None:
                self.growthcodon_agent = GrowthCodonAgent(db_path=self.db_path)
            fba_result = self._run_fba_prediction(organism=organism, medium=medium, fasta_path=fasta_path)
            cub_result = self._run_cub_prediction(organism=organism, fasta_path=fasta_path, temperature=temperature)
            hybrid_result = self._run_hybrid_analysis(fba_result=fba_result, cub_result=cub_result)
            dashboard = self._build_dashboard(fba_result=fba_result, cub_result=cub_result, hybrid_result=hybrid_result, organism=organism, medium=medium)
            recommendations = self._generate_recommendations(dashboard=dashboard, hybrid_result=hybrid_result)
            return {'success': True, 'data': {'dashboard': dashboard, 'method_results': {'fba': fba_result, 'cub': cub_result, 'hybrid': hybrid_result}, 'visualization_data': self._prepare_visualization_data(dashboard), 'recommendations': recommendations}, 'metadata': {'organism': organism, 'medium': medium, 'methods_used': ['fba', 'cub', 'hybrid'], 'temperature': temperature}}
        except Exception as e:
            return {'success': False, 'error': f'Growth prediction dashboard failed: {str(e)}'}

    def _run_fba_prediction(self, organism: str, medium: str, fasta_path: str) -> Dict[str, Any]:
        """Run FBA-based growth prediction."""
        assert self.gemsembler_agent is not None  # initialized in execute()
        try:
            result = self.gemsembler_agent.predict_growth(organism=organism, medium=medium, fasta_path=fasta_path)
            return {'success': True, 'growth_rate': result.get('growth_rate', 0.0), 'limiting_nutrients': result.get('limiting_nutrients', []), 'model_quality': result.get('model_quality', 'unknown')}
        except Exception as e:
            return {'success': False, 'error': str(e), 'growth_rate': 0.0}

    def _run_cub_prediction(self, organism: str, fasta_path: str, temperature: float) -> Dict[str, Any]:
        """Run CUB-based growth prediction."""
        assert self.growthcodon_agent is not None  # initialized in execute()
        try:
            result = self.growthcodon_agent.predict_growth_cub(organism=organism, temperature=temperature)
            data = result.get('data', {})
            return {'success': result.get('success', False), 'max_growth_rate': data.get('max_growth_rate', 0.0), 'cub_score': data.get('cub_score', 0.0), 'genetic_potential': data.get('genetic_potential', 'unknown')}
        except Exception as e:
            return {'success': False, 'error': str(e), 'max_growth_rate': 0.0}

    def _run_hybrid_analysis(self, fba_result: Dict[str, Any], cub_result: Dict[str, Any]) -> Dict[str, Any]:
        """Run hybrid bottleneck analysis."""
        fba_rate = fba_result.get('growth_rate', 0.0)
        cub_rate = cub_result.get('max_growth_rate', 0.0)
        if cub_rate == 0:
            ratio = 0.0
            bottleneck = 'unknown'
        else:
            ratio = fba_rate / cub_rate
            if ratio > 0.8:
                bottleneck = 'genetic-limited'
            elif ratio >= 0.5:
                bottleneck = 'balanced'
            elif ratio >= 0.3:
                bottleneck = 'medium-limited'
            else:
                bottleneck = 'severely-limited'
        return {'ratio': ratio, 'bottleneck': bottleneck, 'fba_rate': fba_rate, 'cub_rate': cub_rate, 'interpretation': self._interpret_bottleneck(bottleneck, ratio)}

    def _interpret_bottleneck(self, bottleneck: str, ratio: float) -> str:
        """Interpret bottleneck type."""
        interpretations = {'genetic-limited': f'Growing near genetic potential (FBA/CUB = {ratio:.2f}). Medium is adequate. Further optimization requires genetic engineering.', 'balanced': f'Moderate limitation (FBA/CUB = {ratio:.2f}). Medium could be optimized but not severely limiting.', 'medium-limited': f'Medium is limiting growth (FBA/CUB = {ratio:.2f}). Add missing nutrients or increase concentrations.', 'severely-limited': f'Severe medium limitation (FBA/CUB = {ratio:.2f}). Critical nutrients missing. Check for auxotrophies and essential cofactors.', 'unknown': 'Cannot determine bottleneck (CUB prediction failed or zero growth)'}
        return interpretations.get(bottleneck, 'Unknown bottleneck type')

    def _build_dashboard(self, fba_result: Dict[str, Any], cub_result: Dict[str, Any], hybrid_result: Dict[str, Any], organism: str, medium: str) -> Dict[str, Any]:
        """Build dashboard with all metrics."""
        return {'organism': organism, 'medium': medium, 'fba_growth_rate': fba_result.get('growth_rate', 0.0), 'fba_success': fba_result.get('success', False), 'fba_limiting_nutrients': fba_result.get('limiting_nutrients', []), 'cub_max_growth_rate': cub_result.get('max_growth_rate', 0.0), 'cub_success': cub_result.get('success', False), 'cub_score': cub_result.get('cub_score', 0.0), 'ratio': hybrid_result.get('ratio', 0.0), 'bottleneck': hybrid_result.get('bottleneck', 'unknown'), 'interpretation': hybrid_result.get('interpretation', ''), 'comparison': {'fba_vs_cub_ratio': hybrid_result.get('ratio', 0.0), 'fba_rate': fba_result.get('growth_rate', 0.0), 'cub_rate': cub_result.get('max_growth_rate', 0.0), 'gap': cub_result.get('max_growth_rate', 0.0) - fba_result.get('growth_rate', 0.0)}}

    def _generate_recommendations(self, dashboard: Dict[str, Any], hybrid_result: Dict[str, Any]) -> List[str]:
        """Generate actionable recommendations based on bottleneck."""
        recommendations = []
        bottleneck = hybrid_result.get('bottleneck', 'unknown')
        limiting_nutrients = dashboard.get('fba_limiting_nutrients', [])
        if bottleneck == 'genetic-limited':
            recommendations.append('Medium is adequate - growth near genetic maximum')
            recommendations.append('Consider genetic engineering to improve growth potential')
        elif bottleneck == 'balanced':
            recommendations.append('Medium could be optimized but not critically limiting')
            if limiting_nutrients:
                recommendations.append(f"Consider increasing: {', '.join(limiting_nutrients[:3])}")
        elif bottleneck == 'medium-limited':
            recommendations.append('Medium is limiting growth - add missing nutrients')
            if limiting_nutrients:
                recommendations.append(f"Add or increase: {', '.join(limiting_nutrients)}")
            else:
                recommendations.append('Run auxotrophy analysis to identify missing requirements')
        elif bottleneck == 'severely-limited':
            recommendations.append('⚠️ SEVERE LIMITATION - critical nutrients missing')
            recommendations.append('Run comprehensive gap analysis (GapMind + pathway + auxotrophy)')
            if limiting_nutrients:
                recommendations.append(f"Critical: {', '.join(limiting_nutrients)}")
            else:
                recommendations.append('Check for auxotrophies and essential cofactor requirements')
        return recommendations

    def _prepare_visualization_data(self, dashboard: Dict[str, Any]) -> Dict[str, Any]:
        """Prepare data for FBA vs CUB visualization."""
        return {'plot_type': 'comparison_bar', 'data': {'methods': ['FBA (Medium)', 'CUB (Genetic Max)'], 'growth_rates': [dashboard.get('fba_growth_rate', 0.0), dashboard.get('cub_max_growth_rate', 0.0)], 'bottleneck_indicator': dashboard.get('ratio', 0.0)}, 'annotations': {'bottleneck': dashboard.get('bottleneck', 'unknown'), 'interpretation': dashboard.get('interpretation', '')}}