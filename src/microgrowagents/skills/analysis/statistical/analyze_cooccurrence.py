"""
Analyze Ingredient Co-occurrence Skill.

Provides TF-IDF-like statistical analysis of ingredient co-occurrence
for media validation.
"""
import json
from pathlib import Path
from typing import Any, Dict, List, Optional
from microgrowagents.agents.ingredient_cooccurrence_agent import IngredientCooccurrenceAgent
from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter

class AnalyzeCooccurrenceSkill(BaseSkill):
    """
    Analyze ingredient co-occurrence patterns using TF-IDF-like scoring.

    Uses IngredientCooccurrenceAgent to:
    - Compute pairwise co-occurrence frequencies
    - Calculate TF-IDF scores for associations
    - Validate ingredient pairs with statistical evidence
    - Analyze complete formulations

    Examples:
        >>> skill = AnalyzeCooccurrenceSkill()
        >>> # Find associations for PQQ
        >>> result = skill.execute(
        ...     query="Find ingredients that co-occur with PQQ",
        ...     ingredients=["PQQ"]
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
        self._agent: "IngredientCooccurrenceAgent | None" = None

    def get_metadata(self) -> SkillMetadata:
        """Get skill metadata."""
        return SkillMetadata(name='analyze-ingredient-cooccurrence', version='1.0.0', description='Analyze ingredient co-occurrence patterns using TF-IDF-like scoring', parameters=[SkillParameter(name='ingredients', type='list[str]', description='List of ingredients to analyze', required=False), SkillParameter(name='formulation', type='dict[str, str]', description='Formulation to analyze (ingredient: concentration)', required=False), SkillParameter(name='validate_pair', type='tuple[str, str]', description='Ingredient pair to validate', required=False), SkillParameter(name='top_n', type='int', description='Number of top results (default: 10)', required=False), SkillParameter(name='min_tfidf', type='float', description='Minimum TF-IDF threshold (default: 0.1)', required=False), SkillParameter(name='output_format', type='str', description="Output format: 'markdown' or 'json' (default: 'markdown')", required=False)], category='simple', examples=['Find associations for PQQ', 'Validate PQQ and neodymium co-occurrence', 'Analyze MP medium formulation'], dependencies=[], triggers=['co-occurrence analysis', 'correlation analysis', 'ingredient co-occurrence'], workflow_stage='implementation', supports_parallel=True)

    def execute(self, query: Optional[str]=None, ingredients: Optional[List[str]]=None, medium_name: Optional[str]=None, formulation: Optional[Dict[str, str]]=None, validate_pair: Optional[tuple]=None, top_n: int=10, min_tfidf: float=0.1, output_format: str='markdown', **kwargs) -> Dict[str, Any]:
        """
        Execute co-occurrence analysis.

        Args:
            query: Natural language query describing the analysis (optional)
            ingredients: List of ingredients to analyze (optional)
            medium_name: Medium name to analyze (optional)
            formulation: Dict of formulation to analyze (optional)
            validate_pair: Tuple of (ingredient_a, ingredient_b) to validate (optional)
            top_n: Number of top associations to return (default: 10)
            min_tfidf: Minimum TF-IDF score threshold (default: 0.1)
            output_format: Output format ("markdown" or "json", default: "markdown")
            **kwargs: Additional parameters

        Returns:
            Dict with success status and formatted results

        Examples:
            >>> skill = AnalyzeCooccurrenceSkill()
            >>> result = skill.execute(query="Find PQQ associations", ingredients=["PQQ"])
            >>> result["success"]
            True
        """
        if not self._agent:
            self._agent = IngredientCooccurrenceAgent(db_path=self.db_path)
        try:
            if validate_pair and len(validate_pair) == 2:
                result = self._agent.validate_ingredient_pair(validate_pair[0], validate_pair[1], formulation or {})
                formatted = self._format_validation_result(result, output_format)
                return {'success': True, 'data': result, 'formatted': formatted}
            elif formulation:
                result = self._agent.analyze_formulation(formulation)
                formatted = self._format_formulation_analysis(result, output_format)
                return {'success': True, 'data': result, 'formatted': formatted}
            elif medium_name:
                from microgrowagents.agents.sql_agent import SQLAgent
                sql_agent = SQLAgent(db_path=self.db_path)
                media_df = sql_agent.search_media(medium_name)
                if len(media_df) == 0:
                    return {'success': False, 'error': f"Medium '{medium_name}' not found"}
                medium_id = media_df.iloc[0]['id']
                ingredients_df = sql_agent.get_ingredients_for_media(medium_id)
                formulation = {row['name']: f"{row.get('amount', 'unknown')} {row.get('unit', '')}" for _, row in ingredients_df.iterrows()}
                result = self._agent.analyze_formulation(formulation)
                formatted = self._format_formulation_analysis(result, output_format)
                return {'success': True, 'data': result, 'formatted': formatted}
            elif ingredients:
                results = []
                for ingredient in ingredients:
                    result = self._agent.find_associations(ingredient, top_n, min_tfidf)
                    results.append(result)
                formatted = self._format_associations_results(results, output_format)
                return {'success': True, 'data': results, 'formatted': formatted}
            else:
                matrix = self._agent.compute_cooccurrence_matrix(min_cooccurrence=5)
                if len(matrix) == 0:
                    return {'success': False, 'error': 'No co-occurrence data found'}
                total_media = matrix['total_media'].iloc[0] if len(matrix) > 0 else 3317
                tfidf_df = self._agent.compute_tfidf_scores(matrix, total_media)
                tfidf_df = tfidf_df.sort_values('tfidf_score', ascending=False).head(top_n)
                formatted = self._format_matrix_results(tfidf_df, output_format)
                return {'success': True, 'data': tfidf_df.to_dict('records'), 'formatted': formatted}
        except Exception as e:
            return {'success': False, 'error': str(e)}

    def _format_validation_result(self, result: Dict[str, Any], output_format: str) -> str:
        """Format pairwise validation result."""
        if output_format == 'json':
            return json.dumps(result, indent=2)
        lines = ['# Ingredient Pair Validation\n', f"**Supported:** {('✅ Yes' if result['supported'] else '❌ No')}\n", f"**Co-occurrence:** {result['co_occurrence']} media\n", f"**TF-IDF Score:** {result['tfidf_score']:.3f}\n", f"**Confidence:** {result['confidence']}\n", '\n## Evidence\n', f"{result['evidence']}\n"]
        if result.get('media_examples'):
            lines.append('\n## Example Media\n')
            for media_id in result['media_examples'][:5]:
                lines.append(f'- {media_id}\n')
        return ''.join(lines)

    def _format_formulation_analysis(self, result: Dict[str, Any], output_format: str) -> str:
        """Format formulation analysis result."""
        if output_format == 'json':
            return json.dumps(result, indent=2)
        lines = ['# Formulation Co-occurrence Analysis\n', f"\n**Ingredient Count:** {result['ingredient_count']}\n", f"**Formulation Score:** {result['formulation_score']:.3f}\n", '\n## Pairwise Associations\n']
        for assoc in result['pairwise_associations'][:10]:
            lines.append(f"- **{assoc['ingredient_a']}** + **{assoc['ingredient_b']}**: {assoc['co_occurrence']} media, TF-IDF: {assoc['tfidf_score']:.3f} ({assoc['significance']})\n")
        if result.get('unexpected_combinations'):
            lines.append('\n## ⚠️ Unexpected Combinations\n')
            for combo in result['unexpected_combinations'][:5]:
                lines.append(f"- {combo['ingredient_a']} + {combo['ingredient_b']}: Low co-occurrence ({combo['co_occurrence']} media)\n")
        if result.get('recommendations'):
            lines.append('\n## Recommendations\n')
            for rec in result['recommendations']:
                lines.append(f'- {rec}\n')
        return ''.join(lines)

    def _format_associations_results(self, results: List[Dict[str, Any]], output_format: str) -> str:
        """Format association analysis results."""
        if output_format == 'json':
            return json.dumps(results, indent=2)
        lines = ['# Ingredient Co-occurrence Associations\n']
        for result in results:
            lines.append(f"\n## {result['ingredient']}\n")
            lines.append(f"**Total media:** {result['total_media']}\n")
            lines.append(f"**Associations:** {len(result['associations'])}\n")
            if len(result['associations']) == 0:
                lines.append('\nNo significant associations found.\n')
                continue
            lines.append('\n### Top Associations\n')
            for assoc in result['associations']:
                lines.append(f"- **{assoc['ingredient']}**: {assoc['co_occurrence']} media, TF-IDF: {assoc['tfidf_score']:.3f} ({assoc['significance']})\n")
                lines.append(f"  {assoc['rationale']}\n")
        return ''.join(lines)

    def _format_matrix_results(self, tfidf_df, output_format: str) -> str:
        """Format co-occurrence matrix results."""
        if output_format == 'json':
            return json.dumps(tfidf_df.to_dict('records'), indent=2)
        lines = ['# Top Co-occurrence Pairs\n', f'\n**Total pairs:** {len(tfidf_df)}\n', '\n## Rankings\n']
        for i, (_, row) in enumerate(tfidf_df.iterrows(), 1):
            lines.append(f"{i}. **{row['ingredient_a']}** + **{row['ingredient_b']}**: {int(row['co_occurrence_count'])} media, TF-IDF: {row['tfidf_score']:.3f} ({row['significance']})\n")
        return ''.join(lines)
__all__ = ['AnalyzeCooccurrenceSkill']