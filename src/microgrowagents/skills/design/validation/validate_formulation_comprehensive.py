"""
Skill: Validate Formulation Comprehensive

Comprehensive validation skill that combines three validation approaches:
1. validate-media - Basic media validation (completeness, compatibility)
2. analyze-sensitivity - Parameter sweeps (osmotic, redox, C:N:P ratios)
3. analyze-cooccurrence - Statistical ingredient co-occurrence analysis

Provides complete validation report with all three validation strategies.
"""
from pathlib import Path
from typing import Dict, Any, Optional, List
from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter
from microgrowagents.skills.design.validation.validate_media import ValidateMediaSkill
from microgrowagents.skills.analysis.statistical.analyze_sensitivity import AnalyzeSensitivitySkill
from microgrowagents.skills.analysis.statistical.analyze_cooccurrence import AnalyzeCooccurrenceSkill

class ValidateFormulationComprehensiveSkill(BaseSkill):
    """
    Comprehensive media formulation validation using 3 complementary methods.

    This skill runs three validation approaches and combines their results into
    a unified validation report with actionable recommendations.

    Methods:
    1. **Basic Validation** (validate-media):
       - Checks ingredient completeness (all essential roles covered)
       - Chemical compatibility (precipitation, pH, chelation)
       - Concentration ranges (within safe bounds)
       - Evidence quality (citation coverage)

    2. **Sensitivity Analysis** (analyze-sensitivity):
       - Osmotic pressure calculations and tolerance
       - Redox potential estimation
       - C:N:P ratio analysis
       - Parameter sweeps for concentration robustness

    3. **Cooccurrence Analysis** (analyze-cooccurrence):
       - Statistical co-occurrence patterns (3,317 media)
       - TF-IDF-like scoring for ingredient pairs
       - Identifies unusual combinations
       - Flags missing common pairings

    Output:
    - **Overall score**: 0-100 validation score
    - **Pass/fail**: Binary decision with threshold (>70 = pass)
    - **Issues**:  List of problems (critical, warnings, notes)
    - **Recommendations**: Actionable fixes
    - **Confidence**: High/medium/low based on validation agreement

    Example:
        >>> skill = ValidateFormulationComprehensiveSkill()
        >>> result = skill.execute(
        ...     formulation={
        ...         "ingredients": [
        ...             {"name": "glucose", "concentration": 10, "unit": "mM"},
        ...             {"name": "NH4Cl", "concentration": 20, "unit": "mM"},
        ...             {"name": "KH2PO4", "concentration": 5, "unit": "mM"}
        ...         ]
        ...     },
        ...     organism="E. coli"
        ... )
        >>> result["success"]
        True
        >>> report = result["data"]["validation_report"]
        >>> report["overall_score"]  # 0-100
        85
        >>> report["pass"]  # True if score > 70
        True
        >>> report["critical_issues"]  # Empty if passed
        []
        >>> report["warnings"]  # Minor issues
        ["Osmotic pressure near upper limit (0.45 Osm)"]
    """

    def __init__(self, db_path: Optional[Path]=None):
        """Initialize skill with 3 validation skills."""
        super().__init__()
        self.db_path = db_path or Path('data/processed/microgrow.duckdb')
        self.validate_skill: "ValidateMediaSkill | None" = None
        self.sensitivity_skill: "AnalyzeSensitivitySkill | None" = None
        self.cooccurrence_skill: "AnalyzeCooccurrenceSkill | None" = None

    def get_metadata(self) -> SkillMetadata:
        """Get skill metadata."""
        return SkillMetadata(name='validate-formulation-comprehensive', description='Comprehensive media validation combining 3 approaches (basic + sensitivity + cooccurrence)', category='simple', requires_database=True, requires_internet=False, parameters=[SkillParameter(name='formulation', description='Media formulation dict with ingredients list', type='dict', required=True), SkillParameter(name='organism', description='Organism ID or name (optional, for organism-specific validation)', type='string', required=False), SkillParameter(name='target_pH', description='Target pH for validation', type='float', required=False, default=7.0), SkillParameter(name='pass_threshold', description='Minimum score to pass (0-100)', type='int', required=False, default=70)], examples=['validate-formulation-comprehensive formulation=\'{"ingredients":[{"name":"glucose","concentration":10,"unit":"mM"}]}\' organism=\'E. coli\''], dependencies=['validate-media', 'analyze-sensitivity', 'analyze-cooccurrence'], triggers=['validate formulation', 'comprehensive validation', 'check media'], workflow_stage='testing', supports_parallel=True)

    def execute(self, formulation: Dict[str, Any], organism: Optional[str]=None, target_pH: float=7.0, pass_threshold: int=70, **kwargs) -> Dict[str, Any]:  # type: ignore[override]  # intentional skill-specific signature
        """
        Execute comprehensive formulation validation.

        Args:
            formulation: Media formulation dict with ingredients
            organism: Organism ID or name
            target_pH: Target pH
            pass_threshold: Minimum score to pass

        Returns:
            Dict with:
                success: bool
                data:
                    validation_report: Complete validation report
                    method_results: Dict[method, result] with raw results
                    overall_score: 0-100
                    pass: bool (score >= threshold)
                    critical_issues: List of critical problems
                    warnings: List of warnings
                    notes: List of informational notes
                    recommendations: List of actionable fixes
                metadata:
                    organism: Organism ID
                    methods_used: List of validation methods
                    pass_threshold: Threshold used
        """
        try:
            if self.validate_skill is None:
                self.validate_skill = ValidateMediaSkill(db_path=self.db_path)
            if self.sensitivity_skill is None:
                self.sensitivity_skill = AnalyzeSensitivitySkill(db_path=self.db_path)
            if self.cooccurrence_skill is None:
                self.cooccurrence_skill = AnalyzeCooccurrenceSkill(db_path=self.db_path)
            basic_result = self._run_basic_validation(formulation=formulation, organism=organism, target_pH=target_pH)
            sensitivity_result = self._run_sensitivity_analysis(formulation=formulation, target_pH=target_pH)
            cooccurrence_result = self._run_cooccurrence_analysis(formulation=formulation)
            validation_report = self._build_validation_report(basic_result=basic_result, sensitivity_result=sensitivity_result, cooccurrence_result=cooccurrence_result, formulation=formulation, organism=organism, pass_threshold=pass_threshold)
            return {'success': True, 'data': {'validation_report': validation_report, 'method_results': {'basic': basic_result, 'sensitivity': sensitivity_result, 'cooccurrence': cooccurrence_result}, 'overall_score': validation_report['overall_score'], 'pass': validation_report['pass'], 'critical_issues': validation_report['critical_issues'], 'warnings': validation_report['warnings'], 'notes': validation_report['notes'], 'recommendations': validation_report['recommendations']}, 'metadata': {'organism': organism, 'methods_used': ['basic_validation', 'sensitivity_analysis', 'cooccurrence_analysis'], 'pass_threshold': pass_threshold}}
        except Exception as e:
            return {'success': False, 'error': f'Comprehensive validation failed: {str(e)}'}

    def _run_basic_validation(self, formulation: Dict[str, Any], organism: Optional[str], target_pH: float) -> Dict[str, Any]:
        """Run basic media validation."""
        try:
            assert self.validate_skill is not None  # initialized in execute()
            result = self.validate_skill.execute(formulation=formulation, organism=organism or '', target_pH=target_pH)
            return result if result.get('success') else {'success': False, 'error': result.get('error')}
        except Exception as e:
            return {'success': False, 'error': str(e)}

    def _run_sensitivity_analysis(self, formulation: Dict[str, Any], target_pH: float) -> Dict[str, Any]:
        """Run sensitivity analysis."""
        try:
            assert self.sensitivity_skill is not None  # initialized in execute()
            result = self.sensitivity_skill.execute(formulation=formulation, target_pH=target_pH)
            return result if result.get('success') else {'success': False, 'error': result.get('error')}
        except Exception as e:
            return {'success': False, 'error': str(e)}

    def _run_cooccurrence_analysis(self, formulation: Dict[str, Any]) -> Dict[str, Any]:
        """Run cooccurrence analysis."""
        try:
            ingredients = [ing['name'] for ing in formulation.get('ingredients', [])]
            assert self.cooccurrence_skill is not None  # initialized in execute()
            result = self.cooccurrence_skill.execute(ingredients=ingredients)
            return result if result.get('success') else {'success': False, 'error': result.get('error')}
        except Exception as e:
            return {'success': False, 'error': str(e)}

    def _build_validation_report(self, basic_result: Dict[str, Any], sensitivity_result: Dict[str, Any], cooccurrence_result: Dict[str, Any], formulation: Dict[str, Any], organism: Optional[str], pass_threshold: int) -> Dict[str, Any]:
        """Build comprehensive validation report."""
        critical_issues = []
        warnings = []
        notes = []
        basic_score = 0
        sensitivity_score = 0
        cooccurrence_score = 0
        if basic_result.get('success'):
            basic_data = basic_result.get('data', {})
            basic_score = basic_data.get('validation_score', 0)
            critical_issues.extend(basic_data.get('critical_issues', []))
            warnings.extend(basic_data.get('warnings', []))
        else:
            critical_issues.append(f"Basic validation failed: {basic_result.get('error')}")
        if sensitivity_result.get('success'):
            sens_data = sensitivity_result.get('data', {})
            osmolarity = sens_data.get('osmolarity', {}).get('total', 0)
            cn_ratio = sens_data.get('cn_ratio', {}).get('ratio', 0)
            if 0.2 <= osmolarity <= 0.5:
                sensitivity_score += 50
            elif osmolarity < 0.2:
                warnings.append(f'Low osmolarity ({osmolarity:.2f} Osm) - may be too dilute')
                sensitivity_score += 30
            elif osmolarity > 0.5:
                critical_issues.append(f'High osmolarity ({osmolarity:.2f} Osm) - risk of osmotic stress')
                sensitivity_score += 10
            if 5 <= cn_ratio <= 20:
                sensitivity_score += 50
            else:
                warnings.append(f'Unusual C:N ratio ({cn_ratio:.1f}) - typical range is 5:1 to 20:1')
                sensitivity_score += 25
        else:
            warnings.append(f"Sensitivity analysis failed: {sensitivity_result.get('error')}")
            sensitivity_score = 50
        if cooccurrence_result.get('success'):
            cooc_data = cooccurrence_result.get('data', {})
            unusual_pairs = cooc_data.get('unusual_pairs', [])
            missing_common = cooc_data.get('missing_common_pairs', [])
            if not unusual_pairs and (not missing_common):
                cooccurrence_score = 100
            elif len(unusual_pairs) <= 2:
                cooccurrence_score = 75
                for pair in unusual_pairs[:2]:
                    notes.append(f"Unusual combination: {pair['ingredient1']} + {pair['ingredient2']}")
            else:
                cooccurrence_score = 50
                warnings.append(f'{len(unusual_pairs)} unusual ingredient combinations detected')
            if missing_common:
                notes.append(f"Consider adding common pairings: {', '.join([p['ingredient2'] for p in missing_common[:3]])}")
        else:
            warnings.append(f"Cooccurrence analysis failed: {cooccurrence_result.get('error')}")
            cooccurrence_score = 50
        overall_score = int(0.5 * basic_score + 0.3 * sensitivity_score + 0.2 * cooccurrence_score)
        passed = overall_score >= pass_threshold
        recommendations = self._generate_recommendations(critical_issues=critical_issues, warnings=warnings, passed=passed, overall_score=overall_score, pass_threshold=pass_threshold)
        return {'overall_score': overall_score, 'pass': passed, 'score_breakdown': {'basic': basic_score, 'sensitivity': sensitivity_score, 'cooccurrence': cooccurrence_score}, 'critical_issues': critical_issues, 'warnings': warnings, 'notes': notes, 'recommendations': recommendations, 'formulation_summary': {'ingredient_count': len(formulation.get('ingredients', [])), 'organism': organism, 'validation_methods': 3}}

    def _generate_recommendations(self, critical_issues: List[str], warnings: List[str], passed: bool, overall_score: int, pass_threshold: int) -> List[str]:
        """Generate actionable recommendations."""
        recommendations = []
        if not passed:
            recommendations.append(f'⚠️ FAILED VALIDATION (score: {overall_score}/{pass_threshold})')
            recommendations.append('Address critical issues before using this medium')
        if critical_issues:
            recommendations.append(f'Fix {len(critical_issues)} critical issue(s):')
            for issue in critical_issues[:3]:
                recommendations.append(f'  - {issue}')
        if warnings:
            recommendations.append(f'Review {len(warnings)} warning(s):')
            for warning in warnings[:3]:
                recommendations.append(f'  - {warning}')
        if passed and (not critical_issues) and (not warnings):
            recommendations.append('✅ Formulation passed all validation checks')
            recommendations.append('Ready for experimental testing')
        return recommendations