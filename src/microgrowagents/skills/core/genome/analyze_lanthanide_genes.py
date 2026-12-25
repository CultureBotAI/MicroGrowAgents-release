"""
Skill: Analyze Lanthanide Genes

Identifies and analyzes genes involved in lanthanide utilization,
focusing on the "lanthanide switch" mechanism in methylotrophs.
"""
import json
from pathlib import Path
from typing import Dict, Any, Optional, List
from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter
from microgrowagents.agents.lanthanide_genes_agent import LanthanideGenesAgent

class AnalyzeLanthanideGenesSkill(BaseSkill):
    """
    Analyze lanthanide utilization genes in microbial genomes.

    Identifies genes across 8 functional categories:
    1. XoxF methanol dehydrogenase (lanthanide-dependent)
    2. MxaF methanol dehydrogenase (calcium-dependent, for comparison)
    3. TonB-dependent receptors (lanthanide uptake)
    4. Siderophore biosynthesis (lanthanide scavenging)
    5. Formaldehyde metabolism (downstream of XoxF)
    6. PQQ biosynthesis (cofactor)
    7. Metal transport systems (candidate lanthanide uptake)
    8. Regulatory systems (lanthanide-responsive)

    Output formats:
    - markdown: Human-readable table grouped by category
    - json: Structured data for programmatic use
    - tsv: Spreadsheet-compatible export
    """

    def __init__(self, db_path: Optional[Path]=None):
        """Initialize skill with database path."""
        super().__init__()
        self.db_path = db_path or Path('data/processed/microgrow.duckdb')
        self.agent: "LanthanideGenesAgent | None" = None

    def get_metadata(self) -> SkillMetadata:
        """Get skill metadata."""
        return SkillMetadata(name='analyze-lanthanide-genes', description='Identify lanthanide utilization genes (XoxF system, TonB receptors, etc.)', category='simple', requires_database=True, requires_internet=False, parameters=[SkillParameter(name='organism', description='Organism ID (SAMN*) or name', type='string', required=True), SkillParameter(name='categories', description='Categories to analyze (default: all 8)', type='list', required=False), SkillParameter(name='min_confidence', description='Minimum confidence level: HIGH, MEDIUM, or LOW', type='string', required=False, default='LOW'), SkillParameter(name='core_only', description='If True, analyze only core genes with experimental evidence (5 categories). If False, use full set (8 categories)', type='boolean', required=False, default=False), SkillParameter(name='output_format', description='Output format: markdown, json, or tsv', type='string', required=False, default='markdown')], examples=["analyze-lanthanide-genes organism='SAMN31331780'", "analyze-lanthanide-genes organism='SAMN31331780' core_only=True", "analyze-lanthanide-genes organism='SAMN31331780' categories=['xoxf_methanol_dehydrogenase','tonb_receptors']", "analyze-lanthanide-genes organism='M. extorquens AM1' min_confidence='MEDIUM' output_format='json'", "analyze-lanthanide-genes organism='SAMN31331780' core_only=True output_format='tsv'"], dependencies=[], triggers=['analyze lanthanide', 'lanthanide genes', 'rare earth elements'], workflow_stage='implementation', supports_parallel=True)

    def execute(self, organism: str, categories: Optional[List[str]]=None, min_confidence: str='LOW', core_only: bool=False, output_format: str='markdown', **kwargs) -> Dict[str, Any]:  # type: ignore[override]  # intentional skill-specific signature
        """
        Execute lanthanide genes analysis.

        Args:
            organism: Organism ID or name
            categories: List of categories to analyze (default: all in selected mode)
            min_confidence: Minimum confidence level (HIGH/MEDIUM/LOW)
            core_only: If True, analyze only core genes (5 categories). If False, use full set (8 categories)
            output_format: Output format (markdown/json/tsv)

        Returns:
            Dict with analysis results

        Example:
            >>> skill = AnalyzeLanthanideGenesSkill()
            >>> # Full analysis (8 categories)
            >>> result = skill.execute(
            ...     organism="SAMN31331780",
            ...     categories=["xoxf_methanol_dehydrogenase"],
            ...     output_format="markdown"
            ... )
            >>> result["success"]
            True
            >>> # Core analysis (4 categories, experimentally validated only)
            >>> result_core = skill.execute(
            ...     organism="SAMN31331780",
            ...     core_only=True
            ... )
            >>> result_core["data"]["mode"]
            'core'
        """
        try:
            if self.agent is None:
                self.agent = LanthanideGenesAgent(db_path=self.db_path)
            result = self.agent.find_lanthanide_genes(query=f'find lanthanide genes for {organism}', organism=organism, categories=categories, min_confidence=min_confidence.upper(), core_only=core_only)
            if not result['success']:
                return result
            formatted_output = self._format_output(result, output_format)
            return {'success': True, 'data': result['data'], 'formatted_output': formatted_output, 'output_format': output_format, 'metadata': {'skill': 'analyze-lanthanide-genes', 'organism': organism, 'query_params': result.get('query_params', {})}}
        except Exception as e:
            return {'success': False, 'error': f'Lanthanide genes analysis failed: {str(e)}'}

    def _format_output(self, result: Dict[str, Any], output_format: str) -> str:
        """
        Format analysis results in requested format.

        Args:
            result: Analysis result from agent
            output_format: Format (markdown/json/tsv)

        Returns:
            Formatted string
        """
        if output_format == 'json':
            return self._format_json(result)
        elif output_format == 'tsv':
            return self._format_tsv(result)
        else:
            return self._format_markdown(result)

    def _format_markdown(self, result: Dict[str, Any]) -> str:
        """Format as markdown table."""
        data = result['data']
        summary = data['summary']
        categories = data['categories']
        organism = result.get('query_params', {}).get('genome_id', 'Unknown')
        lines = []
        mode = summary.get('mode', 'full')
        mode_desc = 'Core Genes (Experimentally Validated)' if mode == 'core' else 'Full Gene Set'
        lines.append(f'# Lanthanide Utilization Genes: {organism}')
        lines.append('')
        lines.append(f'**Analysis Mode:** {mode_desc}')
        lines.append('')
        lines.append('## Summary')
        lines.append('')
        lines.append(f"- **Total Genes**: {summary['total_genes']}")
        lines.append(f"- **Categories Analyzed**: {summary['total_categories']}")
        lines.append(f"- **High Confidence**: {summary['high_confidence_genes']}")
        lines.append(f"- **Medium Confidence**: {summary['medium_confidence_genes']}")
        lines.append(f"- **Low Confidence**: {summary['low_confidence_genes']}")
        lines.append('')
        lines.append('## Biological Interpretation')
        lines.append('')
        lines.append(self._generate_interpretation(summary, categories))
        lines.append('')
        for cat_name, cat_data in categories.items():
            if cat_data['count'] == 0:
                continue
            lines.append(f"## {cat_data['name']}")
            lines.append('')
            lines.append(f"*{cat_data['description']}*")
            lines.append('')
            lines.append(f"**Genes found**: {cat_data['count']}")
            lines.append('')
            lines.append('| Locus Tag | Gene Symbol | Product | EC Number | GO Terms | KEGG ID | Confidence |')
            lines.append('|-----------|-------------|---------|-----------|----------|---------|------------|')
            for gene in cat_data['genes']:
                locus_tag = gene.get('locus_tag', '-')
                gene_symbol = gene.get('gene_symbol') or '-'
                product = gene.get('product', '-')
                ec_numbers = gene.get('ec_numbers') or '-'
                go_terms = gene.get('go_terms') or '-'
                kegg_ids = gene.get('kegg_ids') or '-'
                confidence = gene.get('confidence', 'LOW')
                if len(product) > 60:
                    product = product[:57] + '...'
                lines.append(f'| {locus_tag} | {gene_symbol} | {product} | {ec_numbers} | {go_terms} | {kegg_ids} | {confidence} |')
            lines.append('')
        lines.append('## References')
        lines.append('')
        lines.append('- Nakagawa et al. 2012. *Nature Chemistry* (lanthanide mechanism)')
        lines.append('- Good et al. 2016. *ISME J* (XoxF in methylotrophs)')
        lines.append('- Wehrmann et al. 2017. *Biochemistry* (LanCL proteins)')
        lines.append('')
        return '\n'.join(lines)

    def _format_json(self, result: Dict[str, Any]) -> str:
        """Format as JSON."""
        data = result['data']
        organism = result.get('query_params', {}).get('genome_id', 'Unknown')
        output = {'organism': organism, 'summary': data['summary'], 'categories': {}}
        for cat_name, cat_data in data['categories'].items():
            output['categories'][cat_name] = {'name': cat_data['name'], 'description': cat_data['description'], 'count': cat_data['count'], 'confidence_distribution': cat_data['confidence_distribution'], 'genes': cat_data['genes']}
        return json.dumps(output, indent=2)

    def _format_tsv(self, result: Dict[str, Any]) -> str:
        """Format as TSV."""
        data = result['data']
        categories = data['categories']
        lines = []
        lines.append('\t'.join(['Category', 'Category_Name', 'Locus_Tag', 'Gene_Symbol', 'Product', 'EC_Number', 'GO_Terms', 'KEGG_ID', 'COG_ID', 'Confidence']))
        for cat_name, cat_data in categories.items():
            category_name = cat_data['name']
            for gene in cat_data['genes']:
                row = [cat_name, category_name, gene.get('locus_tag', ''), gene.get('gene_symbol') or '', gene.get('product', ''), gene.get('ec_numbers') or '', gene.get('go_terms') or '', gene.get('kegg_ids') or '', gene.get('cog_ids') or '', gene.get('confidence', 'LOW')]
                lines.append('\t'.join(row))
        return '\n'.join(lines)

    def _generate_interpretation(self, summary: Dict[str, Any], categories: Dict[str, Any]) -> str:
        """Generate biological interpretation."""
        lines = []
        xoxf_count = categories.get('xoxf_methanol_dehydrogenase', {}).get('count', 0) + categories.get('xoxf_operon', {}).get('count', 0)
        mxaf_count = categories.get('mxaf_comparison', {}).get('count', 0)
        if xoxf_count > 0:
            lines.append(f'**Lanthanide switch capability detected:** {xoxf_count} XoxF gene(s) found.')
            lines.append('')
            lines.append('This organism likely possesses the ability to use lanthanide-dependent')
            lines.append('methanol dehydrogenase (XoxF) as an alternative to the calcium-dependent')
            lines.append("MxaF system. The 'lanthanide switch' allows flexible adaptation to")
            lines.append('lanthanide availability in the environment.')
            lines.append('')
        elif mxaf_count > 0:
            lines.append(f'**No XoxF genes detected**, but {mxaf_count} MxaF gene(s) found.')
            lines.append('')
            lines.append('This organism appears to rely on the traditional calcium-dependent')
            lines.append('methanol dehydrogenase system without lanthanide-dependent alternatives.')
            lines.append('')
        else:
            lines.append('**No methanol dehydrogenase genes detected.**')
            lines.append('')
        tonb_count = categories.get('tonb_receptors', {}).get('count', 0)
        if tonb_count > 0:
            lines.append(f'**Lanthanide uptake capacity:** {tonb_count} TonB-dependent receptor(s) found.')
            lines.append('')
            lines.append('TonB-dependent receptors are involved in uptake of lanthanides and')
            lines.append('other metal ions. High-affinity uptake systems suggest potential')
            lines.append('for growth in lanthanide-limited environments.')
            lines.append('')
        sid_count = categories.get('siderophore_biosynthesis', {}).get('count', 0)
        if sid_count > 0:
            lines.append(f'**Siderophore production:** {sid_count} siderophore-related gene(s) found.')
            lines.append('')
            lines.append('Siderophore systems can scavenge lanthanides in addition to iron,')
            lines.append('providing enhanced metal acquisition capability.')
            lines.append('')
        lines.append('**Growth medium recommendations:**')
        lines.append('')
        if xoxf_count > 0:
            lines.append('- Consider supplementing medium with lanthanides (La³⁺, Ce³⁺, Pr³⁺, Nd³⁺)')
            lines.append('  at 0.5-5 µM to activate XoxF pathway')
            lines.append('- Alternative: use calcium (1-10 mM) to support MxaF pathway')
        else:
            lines.append('- Standard calcium supplementation (1-10 mM) recommended')
            lines.append('- Lanthanide supplementation unlikely to benefit this organism')
        return '\n'.join(lines)