"""
Recommend Media Skill (Quick Version).

Quick media recommendations using MediaMatchAgent to find existing media.
For comprehensive formulation with full orchestration, use recommend-media-comprehensive.

Wraps MediaMatchAgent to recommend growth media with domain expertise integration.

CRITICAL - Validation Requirements (from MP_plus_v2 corrections):
1. Database evidence alone is NOT sufficient for recommendations
2. Must integrate domain expertise for chemistry decisions (chelation, bioavailability)
3. Must query genome for biosynthesis claims
4. Must analyze current formulation before recommending changes
5. Must validate with literature and web search for critical decisions

Evidence Hierarchy (from CRITICAL_CORRECTIONS.md):
1. Domain Expert Knowledge (HIGHEST for chemistry/mechanisms)
2. Current Formulation Analysis (why is X in MP-Nd-10?)
3. Genome Annotations (biosynthesis capability)
4. Mechanistic Literature (XoxF requirements, Nd uptake)
5. MediaDive Database (macronutrient ranges, co-occurrence)

See: data/designs/MP_plus/MP_plus_v2/CRITICAL_CORRECTIONS.md
"""
from pathlib import Path
from typing import Any, Dict, List, Optional
from microgrowagents.agents.mediamatch_agent import MediaMatchAgent
from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter
from microgrowagents.utils.kg_validation import KGValidationHelper, get_domain_expertise_sources

class RecommendMediaQuickSkill(BaseSkill):
    """
    Quick media recommendations using MediaMatchAgent.

    This is the QUICK version that finds existing media from database/phylogeny.
    For comprehensive NEW formulation design, use recommend-media-comprehensive.

    Uses MediaMatchAgent to:
    - Query MediaDive database (3,317 media)
    - Find phylogenetically similar organisms' media
    - Use KG-Microbe graph reasoning
    - Rank recommendations by confidence
    - Validate with FBA (optional)

    Phase 5: MediaMatch medium recommendation

    Examples:
        >>> skill = RecommendMediaQuickSkill()  # doctest: +SKIP
        >>> result = skill.run(  # doctest: +SKIP
        ...     query="Recommend media for M. extorquens",
        ...     organism="SAMN31331780",
        ...     top_n=5
        ... )
        >>> "recommendations" in result["data"]  # doctest: +SKIP
        True
    """

    def __init__(self, db_path: Optional[Path]=None):
        """
        Initialize skill with validation helper and domain expertise sources.

        Args:
            db_path: Path to DuckDB database (optional)
        """
        super().__init__()
        self.db_path = db_path or Path('data/processed/microgrow.duckdb')
        self._agent: "MediaMatchAgent | None" = None
        self.validator = KGValidationHelper()
        self.expertise_sources = get_domain_expertise_sources()

    def get_metadata(self) -> SkillMetadata:
        """
        Get skill metadata.

        Returns:
            SkillMetadata with parameters and examples
        """
        return SkillMetadata(name='recommend-media-quick', description='Quick media recommendations from existing media database (Phase 5)', category='simple', parameters=[SkillParameter(name='query', type='str', description='Natural language query describing media recommendation task', required=True), SkillParameter(name='organism', type='str', description='Organism genome ID (SAMN) or name', required=True), SkillParameter(name='top_n', type='int', description='Number of top recommendations to return (default: 5)', required=False, default=5), SkillParameter(name='methods', type='List[str]', description='Recommendation methods to use (default: all)', required=False)], examples=["recommend-media-quick 'Best media for M. extorquens' SAMN31331780", "recommend-media-quick 'Suggest media' --organism 'E. coli' --top_n 3", "recommend-media-quick 'Find media' SAMN31331780 --methods phylogeny,mediadive"], dependencies=[], triggers=['quick media recommendation', 'fast media search', 'simple media suggestion'], workflow_stage='implementation', supports_parallel=True)

    def execute(self, query: str='', organism: str='', top_n: int=5, methods: Optional[List[str]]=None, **kwargs) -> Dict[str, Any]:
        """
        Execute media recommendation with domain expertise integration.

        CRITICAL: Recommendations include validation requirements and domain expertise needs.

        Args:
            query: Natural language query
            organism: Organism genome ID or name
            top_n: Number of recommendations to return
            methods: List of methods to use
            **kwargs: Additional arguments including:
                - current_formulation: Current medium dict (for comparison)
                - include_validation: bool (default True)
                - require_domain_expertise: bool (default True for chelation decisions)

        Returns:
            Dict with:
                success: bool
                data: Media recommendations
                validation_requirements: List of required validation steps
                domain_expertise_needed: List of decisions requiring expert review
                recommended_sources: List of recommended information sources
                error: Optional error message

        Example:
            >>> skill = RecommendMediaSkill()
            >>> result = skill.run(
            ...     query="Recommend media for M. extorquens",
            ...     organism="SAMN31331780",
            ...     current_formulation={"citrate": "12 mM", "PQQ": "0.5 μM"}
            ... )
            >>> # Check what validation is needed
            >>> print(result['validation_requirements'])
            >>> # Check what needs expert review
            >>> print(result['domain_expertise_needed'])
        """
        if not organism:
            return {'success': False, 'error': 'organism parameter is required'}
        if self._agent is None:
            self._agent = MediaMatchAgent(db_path=self.db_path)
        result = self._agent.recommend_media(organism=organism, top_n=top_n, methods=methods)
        include_validation = kwargs.get('include_validation', True)
        if include_validation and result.get('success'):
            validation_requirements = ["✅ REQUIRED: Query genome for biosynthesis genes before claiming ingredients 'not needed'", '✅ REQUIRED: Analyze current formulation before recommending ingredient removal/changes', '✅ REQUIRED: Validate chelation decisions with domain expertise for bioavailability', '✅ REQUIRED: Check literature for organism-specific requirements', '⚠️ NOTE: MediaDive database may not track trace cofactors at μM concentrations']
            domain_expertise_needed = []
            recommendations = result.get('data', {}).get('recommendations', [])
            for rec in recommendations:
                ingredients = rec.get('ingredients', [])
                for ing in ingredients:
                    ingredient_name = ing.get('name', '').lower()
                    if any((chelator in ingredient_name for chelator in ['citrate', 'edta', 'dtpa', 'nta'])):
                        domain_expertise_needed.append(f"🔬 EXPERT REVIEW REQUIRED: {ing.get('name')} is a chelator. Must validate bioavailability vs. solubility trade-off with domain expertise.")
                    if any((cofactor in ingredient_name for cofactor in ['pqq', 'biotin', 'thiamine', 'cobalamin'])):
                        domain_expertise_needed.append(f"🧬 GENOME VALIDATION REQUIRED: {ing.get('name')} is a trace cofactor. Query genome for biosynthesis genes before concluding supplementation not needed.")
            recommended_sources = self.expertise_sources.get('recommended_sources', [])
            result['validation_requirements'] = validation_requirements
            result['domain_expertise_needed'] = domain_expertise_needed
            result['recommended_sources'] = recommended_sources
            result['papers_repository'] = str(self.expertise_sources.get('papers_repository'))
            result['web_search_available'] = self.expertise_sources.get('web_search_available')
        return result