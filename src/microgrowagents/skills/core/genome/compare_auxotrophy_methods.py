"""
Skill: Compare Auxotrophy Methods

Cross-validation skill that combines 3 auxotrophy detection methods for automatic consensus:
1. GenomeFunctionAgent - Pathway completeness (<70% = auxotrophic)
2. GapMindAgent - GapMind analysis (95% accuracy)
3. GEMsemblerAgent - FBA-based detection

Implements weighted consensus algorithm (GapMind > Pathway > FBA) with confidence scoring
based on agreement.
"""
from pathlib import Path
from typing import Dict, Any, Optional, List
from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter
# Imports retained for the post-release re-implementation (the scaffolding
# helpers below use these agents); execute() itself is short-circuited while the
# skill is experimental. See MANUSCRIPT_RELEASE_FUNCTIONALITY_AUDIT.md.
from microgrowagents.agents.genome_function_agent import GenomeFunctionAgent  # noqa: F401
from microgrowagents.agents.gapmind_agent import GapMindAgent  # noqa: F401
from microgrowagents.agents.gemsembler_agent import GEMsemblerAgent  # noqa: F401

class CompareAuxotrophyMethodsSkill(BaseSkill):
    """
    Cross-validate auxotrophy predictions using 3 independent methods.

    This skill runs three auxotrophy detection methods in parallel and compares
    their results to provide consensus predictions with confidence scoring.

    Methods:
    1. **Pathway Analysis** (GenomeFunctionAgent): Checks pathway completeness
       - <70% complete → likely auxotrophic
       - ≥70% complete → likely protrotrophic
       - Confidence: Medium

    2. **GapMind Analysis** (GapMindAgent): LBNL GapMind tool
       - 95% accuracy on amino acids + chorismate
       - 62 carbon sources
       - Confidence: High (highest weight)

    3. **FBA Analysis** (GEMsemblerAgent): Flux balance analysis
       - Tests growth on minimal medium without compound
       - Confidence: Medium-Low (depends on model quality)

    Consensus Algorithm:
    - **All agree** → High confidence
    - **2/3 agree** → Medium confidence (weighted by method reliability)
    - **No consensus** → Low confidence (flag for manual review)
    - **GapMind available** → Trust GapMind most (95% accuracy)

    .. warning::
        **EXPERIMENTAL — excluded from the MGA v1.0.0 manuscript release.**
        This cross-validation was never exercised to produce documented results:
        two of its three methods call agent methods that do not exist
        (``GapMindAgent.analyze_gaps``, ``GEMsemblerAgent.test_auxotrophy``), and
        ``GEMsemblerAgent.detect_auxotrophies`` is an unimplemented stub. It
        therefore returns an explicit not-validated error rather than a result.
        See ``docs/MANUSCRIPT_RELEASE_FUNCTIONALITY_AUDIT.md`` and ``NEXT_TASKS.md``.

    Example:
        >>> skill = CompareAuxotrophyMethodsSkill()
        >>> result = skill.execute(organism="SAMN31331780")
        >>> result["success"]
        False
        >>> result["experimental"]
        True
    """

    def __init__(self, db_path: Optional[Path]=None):
        """Initialize skill with 3 auxotrophy detection agents."""
        super().__init__()
        self.db_path = db_path or Path('data/processed/microgrow.duckdb')
        self.genome_agent = None
        self.gapmind_agent = None
        self.gemsembler_agent = None

    def get_metadata(self) -> SkillMetadata:
        """Get skill metadata."""
        return SkillMetadata(name='compare-auxotrophy-methods', description='Cross-validate auxotrophy predictions using 3 methods (Pathway + GapMind + FBA)', category='simple', requires_database=True, requires_internet=False, experimental=True, parameters=[SkillParameter(name='organism', description='Organism ID (SAMN) or name', type='string', required=True), SkillParameter(name='target_compounds', description='List of compounds to test (amino acids, vitamins, cofactors)', type='list', required=False, default=['biotin', 'thiamine', 'PQQ', 'cobalamin', 'leucine', 'methionine', 'tryptophan']), SkillParameter(name='gff3_path', description='Path to Bakta GFF3 file (optional)', type='string', required=False), SkillParameter(name='fasta_path', description='Path to protein FASTA file (for model building)', type='string', required=False)], examples=["compare-auxotrophy-methods organism='SAMN31331780'", "compare-auxotrophy-methods organism='E. coli' target_compounds=['biotin','thiamine']", "compare-auxotrophy-methods organism='SAMN31331780' gff3_path='genome.gff3' fasta_path='protein.faa'"], dependencies=['predict-growth'], triggers=['compare auxotrophy', 'validate auxotrophy', 'auxotrophy methods'], workflow_stage='implementation', supports_parallel=True)

    def execute(self, organism: str, target_compounds: Optional[List[str]]=None, gff3_path: Optional[str]=None, fasta_path: Optional[str]=None, **kwargs) -> Dict[str, Any]:  # type: ignore[override]  # intentional skill-specific signature
        """
        Execute cross-validation of auxotrophy predictions.

        Args:
            organism: Organism ID or name
            target_compounds: List of compounds to test
            gff3_path: Path to Bakta GFF3 file
            fasta_path: Path to protein FASTA file

        Returns:
            Dict with:
                success: bool
                data:
                    consensus: Dict[compound, Dict] with predictions
                    method_results: Dict[method, Dict] with raw results
                    agreement_matrix: Comparison of all methods
                    flagged_for_review: List of compounds with low confidence
                metadata:
                    organism: Organism ID
                    methods_used: List of methods
                    compounds_tested: int
        """
        # EXPERIMENTAL — excluded from the MGA v1.0.0 manuscript release.
        # This skill was never exercised to produce documented results. Two of its
        # three methods invoke agent methods that do not exist
        # (GapMindAgent.analyze_gaps, GEMsemblerAgent.test_auxotrophy) and
        # GEMsemblerAgent.detect_auxotrophies is an unimplemented stub. Previously
        # each branch was swallowed by a broad try/except, so the skill returned a
        # misleading success=True with an all-'unknown' / 'uncertain' consensus —
        # a result no manuscript claim may rest on. Fail honestly and explicitly
        # instead. The consensus/method helpers below are retained as scaffolding
        # for the post-release implementation (see NEXT_TASKS.md).
        return {
            'success': False,
            'experimental': True,
            'error': (
                'compare-auxotrophy-methods is experimental and NOT part of the '
                'validated MGA v1.0.0 release. It requires agent methods that are '
                'not yet implemented: GapMindAgent.analyze_gaps (only bulk '
                'analyze_amino_acid_pathways exists) and '
                'GEMsemblerAgent.test_auxotrophy / detect_auxotrophies (a stub). '
                'Tracked as future work in NEXT_TASKS.md.'
            ),
            'metadata': {'organism': organism, 'status': 'not_implemented'},
        }

    def _run_pathway_analysis(self, organism: str, target_compounds: List[str], gff3_path: Optional[str]) -> Dict[str, Any]:
        """Run pathway completeness analysis."""
        results = {}
        for compound in target_compounds:
            try:
                if self.genome_agent is None:
                    raise RuntimeError("GenomeFunctionAgent is not initialized")
                result = self.genome_agent.check_pathway_completeness(organism=organism, pathway=f'{compound}_biosynthesis', gff3_path=gff3_path)
                completeness = result.get('completeness', 0.0)
                results[compound] = {'prediction': 'prototrophic' if completeness >= 0.7 else 'auxotrophic', 'completeness': completeness, 'confidence': 'medium'}
            except Exception as e:
                results[compound] = {'prediction': 'unknown', 'error': str(e), 'confidence': 'low'}
        return results

    def _run_gapmind_analysis(self, organism: str, target_compounds: List[str], fasta_path: Optional[str]) -> Dict[str, Any]:
        """Run GapMind analysis."""
        results = {}
        for compound in target_compounds:
            try:
                if self.gapmind_agent is None:
                    raise RuntimeError("GapMindAgent is not initialized")
                result = self.gapmind_agent.analyze_gaps(organism=organism, target=compound, fasta_path=fasta_path)
                has_gap = result.get('has_gap', True)
                results[compound] = {'prediction': 'auxotrophic' if has_gap else 'prototrophic', 'gap_score': result.get('gap_score', 0.0), 'confidence': 'high'}
            except Exception as e:
                results[compound] = {'prediction': 'unknown', 'error': str(e), 'confidence': 'low'}
        return results

    def _run_fba_analysis(self, organism: str, target_compounds: List[str], fasta_path: Optional[str]) -> Dict[str, Any]:
        """Run FBA-based auxotrophy detection."""
        results = {}
        for compound in target_compounds:
            try:
                if self.gemsembler_agent is None:
                    raise RuntimeError("GEMsemblerAgent is not initialized")
                result = self.gemsembler_agent.test_auxotrophy(organism=organism, compound=compound, fasta_path=fasta_path)
                can_grow = result.get('can_grow_without', False)
                results[compound] = {'prediction': 'prototrophic' if can_grow else 'auxotrophic', 'growth_rate': result.get('growth_rate', 0.0), 'confidence': 'medium'}
            except Exception as e:
                results[compound] = {'prediction': 'unknown', 'error': str(e), 'confidence': 'low'}
        return results

    def _build_consensus(self, pathway_results: Dict[str, Any], gapmind_results: Dict[str, Any], fba_results: Dict[str, Any], target_compounds: List[str]) -> Dict[str, Dict]:
        """
        Build consensus predictions with weighted voting.

        Weights:
        - GapMind: 3.0 (highest - 95% accuracy)
        - Pathway: 2.0 (medium)
        - FBA: 1.0 (lowest - model-dependent)
        """
        consensus = {}
        for compound in target_compounds:
            pathway = pathway_results.get(compound, {})
            gapmind = gapmind_results.get(compound, {})
            fba = fba_results.get(compound, {})
            predictions = {'pathway': pathway.get('prediction', 'unknown'), 'gapmind': gapmind.get('prediction', 'unknown'), 'fba': fba.get('prediction', 'unknown')}
            auxotrophic_weight = 0.0
            prototrophic_weight = 0.0
            weights = {'gapmind': 3.0, 'pathway': 2.0, 'fba': 1.0}
            for method, prediction in predictions.items():
                if prediction == 'auxotrophic':
                    auxotrophic_weight += weights[method]
                elif prediction == 'prototrophic':
                    prototrophic_weight += weights[method]
            if auxotrophic_weight > prototrophic_weight:
                final_prediction = 'auxotrophic'
            elif prototrophic_weight > auxotrophic_weight:
                final_prediction = 'prototrophic'
            else:
                final_prediction = 'uncertain'
            agreement_count = sum((1 for p in predictions.values() if p == final_prediction))
            if agreement_count == 3:
                confidence = 'high'
            elif agreement_count == 2:
                if predictions['gapmind'] == final_prediction:
                    confidence = 'medium-high'
                else:
                    confidence = 'medium'
            else:
                confidence = 'low'
            consensus[compound] = {'prediction': final_prediction, 'confidence': confidence, 'agreement': f'{agreement_count}/3 methods agree', 'method_predictions': predictions, 'weights': {'auxotrophic': auxotrophic_weight, 'prototrophic': prototrophic_weight}, 'details': {'pathway': pathway, 'gapmind': gapmind, 'fba': fba}}
        return consensus

    def _build_agreement_matrix(self, consensus: Dict[str, Dict]) -> List[Dict]:
        """Build agreement matrix showing method alignment."""
        matrix = []
        for compound, result in consensus.items():
            predictions = result['method_predictions']
            matrix.append({'compound': compound, 'pathway': predictions['pathway'], 'gapmind': predictions['gapmind'], 'fba': predictions['fba'], 'consensus': result['prediction'], 'confidence': result['confidence']})
        return matrix
