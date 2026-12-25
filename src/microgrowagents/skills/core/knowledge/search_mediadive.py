"""
Search MediaDive Skill.

Wraps MediaMatchAgent to search MediaDive database.

CRITICAL - Database Limitations (from MP_plus_v2 corrections):
1. MediaDive may NOT track trace cofactors at μM concentrations
2. Ingredient absence ≠ ingredient not needed
3. Always validate results with KGValidationHelper
4. Check genome for biosynthesis before claiming "not needed"
5. Analyze current formulation before recommending changes

See: data/designs/MP_plus/MP_plus_v2/CRITICAL_CORRECTIONS.md
"""
from pathlib import Path
from typing import Any, Dict, Optional
from microgrowagents.agents.mediamatch_agent import MediaMatchAgent
from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter
from microgrowagents.utils.kg_validation import KGValidationHelper

class SearchMediaDiveSkill(BaseSkill):
    """
    Search MediaDive database for media compositions.

    Uses MediaMatchAgent to:
    - Query MediaDive database (3,317 media formulations)
    - Filter by medium name, type, or organism
    - Return complete media compositions
    - Support media exploration and research

    Phase 5: MediaDive database queries

    Examples:
        >>> skill = SearchMediaDiveSkill()  # doctest: +SKIP
        >>> result = skill.run(  # doctest: +SKIP
        ...     query="Find LB medium in MediaDive",
        ...     medium_name="LB"
        ... )
        >>> "media" in result["data"]  # doctest: +SKIP
        True
    """

    def __init__(self, db_path: Optional[Path]=None):
        """
        Initialize skill with validation helper.

        Args:
            db_path: Path to DuckDB database (optional)
        """
        super().__init__()
        self.db_path = db_path or Path('data/processed/microgrow.duckdb')
        self._agent: "MediaMatchAgent | None" = None
        self.validator = KGValidationHelper()

    def get_metadata(self) -> SkillMetadata:
        """
        Get skill metadata.

        Returns:
            SkillMetadata with parameters and examples
        """
        return SkillMetadata(name='search-mediadive', description='Search MediaDive database for media compositions (Phase 5)', category='simple', parameters=[SkillParameter(name='query', type='str', description='Natural language query describing search', required=True), SkillParameter(name='medium_name', type='str', description="Medium name to search for (e.g., 'LB', 'M9')", required=False), SkillParameter(name='medium_type', type='str', description='Medium type filter (complex, defined, minimal)', required=False), SkillParameter(name='organism', type='str', description='Organism name filter (optional)', required=False)], examples=["search-mediadive 'Find LB medium' --medium_name LB", "search-mediadive 'Search for defined media' --medium_type defined", "search-mediadive 'Media for E. coli' --organism 'E. coli'"], dependencies=[], triggers=['search mediadive', 'find media', 'mediadive query'], workflow_stage='implementation', supports_parallel=True)

    def execute(self, query: str='', medium_name: Optional[str]=None, medium_type: Optional[str]=None, organism: Optional[str]=None, **kwargs) -> Dict[str, Any]:
        """
        Execute MediaDive search with validation warnings.

        CRITICAL: Results include validation warnings to prevent misinterpretation.

        Args:
            query: Natural language query
            medium_name: Medium name to search for
            medium_type: Medium type filter
            organism: Organism name filter
            **kwargs: Additional arguments including:
                - include_validation: bool (default True) - Include validation warnings

        Returns:
            Dict with:
                success: bool
                data: Search results
                validation_warnings: List of warnings (if include_validation=True)
                error: Optional error message

        Example:
            >>> skill = SearchMediaDiveSkill()
            >>> result = skill.run(
            ...     query="Find media with PQQ",
            ...     medium_name="PQQ"
            ... )
            >>> # Check validation warnings
            >>> if result['validation_warnings']:
            ...     print("WARNINGS:", result['validation_warnings'])
        """
        if self._agent is None:
            self._agent = MediaMatchAgent(db_path=self.db_path)
        result = self._agent.search_mediadive(organism=organism, medium_name=medium_name, medium_type=medium_type)
        include_validation = kwargs.get('include_validation', True)
        if include_validation and result.get('success'):
            validation_warnings = []
            media_count = len(result.get('data', {}).get('media', []))
            if media_count == 0:
                validation_warnings.append('⚠️ WARNING: No media found. This does NOT mean the ingredient/medium is not valid. MediaDive (3,141 media) may not track: (1) trace cofactors at μM levels, (2) specialized/proprietary media, (3) recent formulations. Validate with genome analysis and literature search.')
                validation_warnings.append("📋 RECOMMENDED: Check if ingredient is in current formulation before concluding 'not needed'.")
            elif media_count < 5:
                validation_warnings.append(f'⚠️ NOTE: Only {media_count} media found. Low counts may indicate organism-specific or specialized use. Validate with additional sources.')
            result['validation_warnings'] = validation_warnings
        return result