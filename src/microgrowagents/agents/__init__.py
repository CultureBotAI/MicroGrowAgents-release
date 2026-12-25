"""Agent module for MicroGrowAgents.

This module contains specialized agents for media prediction:
- BaseAgent: Base class for all agents
- SQLAgent: DuckDB query agent
- LiteratureAgent: Web/PubMed search agent
- ChemistryAgent: Chemical calculations and API integration
- GenMediaConcAgent: Media ingredient concentration prediction
- SensitivityAnalysisAgent: Sensitivity analysis for media formulations
- KGReasoningAgent: Knowledge Graph reasoning and pathway discovery
- MediaRoleAgent: Media ingredient role classification
- AlternateIngredientAgent: Alternate ingredient recommendation
- MediaFormulationAgent: New media formulation recommendation
- GenomeFunctionAgent: Genome function interpretation and auxotrophy detection
- CofactorMediaAgent: Cofactor-based media component recommendation
- TransporterAgent: Transporter annotation and prediction for uptake analysis
- GEMsemblerAgent: Genome-scale metabolic modeling and FBA-based predictions (Phases 1-3, 7-9)
- GapMindAgent: Metabolic gap analysis using GapMind (Phase 4)
- MediaMatchAgent: Medium recommendation using multiple strategies (Phase 5)
- GrowthCodonAgent: Hybrid CUB+FBA growth predictions (Phase 6)
- MaxProOptBlockAgent: Maximum Projection optimal experimental design with blocking
- MetabolicSourceAgent: Metabolic source analysis (C/N/S/P, electron donors/acceptors)
- IngredientCooccurrenceAgent: TF-IDF-like co-occurrence analysis for ingredient validation
- AnalogyReasoningAgent: Analogy and counterfactual reasoning using graph embeddings
- TableAgent: Table creation from literature
- AgentOrchestrator: Multi-agent coordination
"""

from importlib import import_module
from typing import Any


_AGENT_MODULES = {
    "AlternateIngredientAgent": "alternate_ingredient_agent",
    "AnalogyReasoningAgent": "analogy_reasoning_agent",
    "BaseAgent": "base_agent",
    "ChemistryAgent": "chemistry_agent",
    "CofactorMediaAgent": "cofactor_media_agent",
    "GapMindAgent": "gapmind_agent",
    "GEMsemblerAgent": "gemsembler_agent",
    "GenMediaConcAgent": "gen_media_conc_agent",
    "GenomeFunctionAgent": "genome_function_agent",
    "GrowthCodonAgent": "growthcodon_agent",
    "IngredientCooccurrenceAgent": "ingredient_cooccurrence_agent",
    "KGReasoningAgent": "kg_reasoning_agent",
    "LiteratureAgent": "literature_agent",
    "MaxProOptBlockAgent": "maxpro_optblock_agent",
    "MediaFormulationAgent": "media_formulation_agent",
    "MediaMatchAgent": "mediamatch_agent",
    "MediaRoleAgent": "media_role_agent",
    "MetabolicSourceAgent": "metabolic_source_agent",
    "SensitivityAnalysisAgent": "sensitivity_analysis_agent",
    "SQLAgent": "sql_agent",
    "TransporterAgent": "transporter_agent",
}


def __getattr__(name: str) -> Any:
    """Import public agents on first use so unrelated extras stay optional."""
    module_name = _AGENT_MODULES.get(name)
    if module_name is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(import_module(f"{__name__}.{module_name}"), name)
    globals()[name] = value
    return value

__all__ = [
    "AlternateIngredientAgent",
    "AnalogyReasoningAgent",
    "BaseAgent",
    "ChemistryAgent",
    "CofactorMediaAgent",
    "GapMindAgent",
    "GenMediaConcAgent",
    "GenomeFunctionAgent",
    "GEMsemblerAgent",
    "GrowthCodonAgent",
    "IngredientCooccurrenceAgent",
    "KGReasoningAgent",
    "LiteratureAgent",
    "MaxProOptBlockAgent",
    "MediaFormulationAgent",
    "MediaMatchAgent",
    "MediaRoleAgent",
    "MetabolicSourceAgent",
    "SensitivityAnalysisAgent",
    "SQLAgent",
    "TransporterAgent",
]
