"""
Legacy import compatibility layer.

All skills have been migrated to new category structure:
- core/knowledge, core/genome, core/modeling, core/chemistry
- design/media, design/doe, design/validation
- analysis/experimental, analysis/statistical

This module re-exports skills from their new locations for backward compatibility.
"""

# Re-export from new locations for backward compatibility

# core/knowledge
from microgrowagents.skills.core.knowledge.query_database import QueryDatabaseSkill
from microgrowagents.skills.core.knowledge.query_knowledge_graph import QueryKnowledgeGraphSkill
from microgrowagents.skills.core.knowledge.search_literature import SearchLiteratureSkill
from microgrowagents.skills.core.knowledge.search_mediadive import SearchMediaDiveSkill
from microgrowagents.skills.core.knowledge.sheet_query import SheetQuerySkill

# core/genome
from microgrowagents.skills.core.genome.analyze_genome import AnalyzeGenomeSkill
from microgrowagents.skills.core.genome.analyze_lanthanide_genes import AnalyzeLanthanideGenesSkill
from microgrowagents.skills.core.genome.analyze_transporters import AnalyzeTransportersSkill
from microgrowagents.skills.core.genome.annotate_transporters import AnnotateTransportersSkill
from microgrowagents.skills.core.genome.compare_auxotrophy_methods import CompareAuxotrophyMethodsSkill

# core/modeling
from microgrowagents.skills.core.modeling.analyze_carbon_sources import AnalyzeCarbonSourcesSkill
from microgrowagents.skills.core.modeling.analyze_cofactors import AnalyzeCofactorsSkill
from microgrowagents.skills.core.modeling.analyze_gaps import AnalyzeGapsSkill
from microgrowagents.skills.core.modeling.analyze_limitations import AnalyzeLimitationsSkill
from microgrowagents.skills.core.modeling.analyze_metabolic_requirements import AnalyzeMetabolicRequirementsSkill
from microgrowagents.skills.core.modeling.analyze_nitrogen_sources import AnalyzeNitrogenSourcesSkill
from microgrowagents.skills.core.modeling.analyze_phosphate_sources import AnalyzePhosphateSourcesSkill
from microgrowagents.skills.core.modeling.analyze_sulfur_sources import AnalyzeSulfurSourcesSkill
from microgrowagents.skills.core.modeling.compare_gap_fba import CompareGapFBASkill
from microgrowagents.skills.core.modeling.predict_growth import PredictGrowthSkill
from microgrowagents.skills.core.modeling.predict_growth_cub import PredictGrowthCUBSkill
from microgrowagents.skills.core.modeling.predict_growth_hybrid import PredictGrowthHybridSkill
from microgrowagents.skills.core.modeling.predict_transport_requirements import PredictTransportRequirementsSkill
from microgrowagents.skills.core.modeling.reconstruct_model import ReconstructModelSkill

# core/chemistry
from microgrowagents.skills.core.chemistry.analyze_electron_balance import AnalyzeElectronBalanceSkill
from microgrowagents.skills.core.chemistry.calculate_chemistry import CalculateChemistrySkill
from microgrowagents.skills.core.chemistry.predict_concentration import PredictConcentrationSkill

# design/media
from microgrowagents.skills.design.media.find_alternates import FindAlternatesSkill
from microgrowagents.skills.design.media.recommend_media import RecommendMediaSkill
from microgrowagents.skills.design.media.recommend_media_quick import RecommendMediaQuickSkill

# design/doe
from microgrowagents.skills.design.doe.design_maxpro_optblock import DesignMaxProOptBlockSkill

# design/validation
from microgrowagents.skills.design.validation.check_carbon_sources import CheckCarbonSourcesSkill
from microgrowagents.skills.design.validation.classify_role import ClassifyRoleSkill
from microgrowagents.skills.design.validation.validate_formulation_comprehensive import ValidateFormulationComprehensiveSkill
from microgrowagents.skills.design.validation.validate_media import ValidateMediaSkill

# analysis/experimental
from microgrowagents.skills.analysis.experimental.growth_prediction_dashboard import GrowthPredictionDashboardSkill
from microgrowagents.skills.analysis.experimental.reconcile_growth_predictions import ReconcileGrowthPredictionsSkill

# analysis/statistical
from microgrowagents.skills.analysis.statistical.analyze_cooccurrence import AnalyzeCooccurrenceSkill
from microgrowagents.skills.analysis.statistical.analyze_sensitivity import AnalyzeSensitivitySkill

__all__ = [
    # core/knowledge
    "QueryDatabaseSkill",
    "QueryKnowledgeGraphSkill",
    "SearchLiteratureSkill",
    "SearchMediaDiveSkill",
    "SheetQuerySkill",
    # core/genome
    "AnalyzeGenomeSkill",
    "AnalyzeLanthanideGenesSkill",
    "AnalyzeTransportersSkill",
    "AnnotateTransportersSkill",
    "CompareAuxotrophyMethodsSkill",
    # core/modeling
    "AnalyzeCarbonSourcesSkill",
    "AnalyzeCofactorsSkill",
    "AnalyzeGapsSkill",
    "AnalyzeLimitationsSkill",
    "AnalyzeMetabolicRequirementsSkill",
    "AnalyzeNitrogenSourcesSkill",
    "AnalyzePhosphateSourcesSkill",
    "AnalyzeSulfurSourcesSkill",
    "CompareGapFBASkill",
    "PredictGrowthSkill",
    "PredictGrowthCUBSkill",
    "PredictGrowthHybridSkill",
    "PredictTransportRequirementsSkill",
    "ReconstructModelSkill",
    # core/chemistry
    "AnalyzeElectronBalanceSkill",
    "CalculateChemistrySkill",
    "PredictConcentrationSkill",
    # design/media
    "FindAlternatesSkill",
    "RecommendMediaSkill",
    "RecommendMediaQuickSkill",
    # design/doe
    "DesignMaxProOptBlockSkill",
    # design/validation
    "CheckCarbonSourcesSkill",
    "ClassifyRoleSkill",
    "ValidateFormulationComprehensiveSkill",
    "ValidateMediaSkill",
    # analysis/experimental
    "GrowthPredictionDashboardSkill",
    "ReconcileGrowthPredictionsSkill",
    # analysis/statistical
    "AnalyzeCooccurrenceSkill",
    "AnalyzeSensitivitySkill",
]
