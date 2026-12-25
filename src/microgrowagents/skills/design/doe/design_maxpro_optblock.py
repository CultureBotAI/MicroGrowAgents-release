"""
Design MaxPro Optimal Blocked Skill.

Wraps MaxProOptBlockAgent for generating optimal experimental designs.
"""
import json
from pathlib import Path
from typing import Any, Dict, List, Optional
import pandas as pd
from microgrowagents.agents.maxpro_optblock_agent import MaxProOptBlockAgent
from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter

class DesignMaxProOptBlockSkill(BaseSkill):
    """
    Generate optimal experimental designs using MaxPro criterion.

    Uses MaxProOptBlockAgent to:
    - Generate space-filling experimental designs
    - Create blocked designs for multi-plate experiments
    - Optimize design quality using MaxPro criterion
    - Evaluate existing designs

    Superior to traditional Latin Hypercube Sampling for projection properties.

    Examples:
        >>> skill = DesignMaxProOptBlockSkill()  # doctest: +SKIP
        >>> result = skill.run(  # doctest: +SKIP
        ...     n_samples=24,
        ...     factors_json='[{"name":"pH","min":6,"max":8}]'
        ... )
        >>> result["success"]  # doctest: +SKIP
        True
    """

    def __init__(self, db_path: Optional[Path]=None):
        """
        Initialize skill.

        Args:
            db_path: Path to DuckDB database (optional, not used for design generation)
        """
        super().__init__()
        self.db_path = db_path
        self._agent: "MaxProOptBlockAgent | None" = None

    def get_metadata(self) -> SkillMetadata:
        """
        Get skill metadata.

        Returns:
            SkillMetadata with parameters and examples
        """
        return SkillMetadata(name='design-maxpro-optblock', description='Generate optimal experimental designs with MaxPro criterion and blocking', category='simple', parameters=[SkillParameter(name='n_samples', type='int', description='Number of design points to generate', required=True), SkillParameter(name='factors_json', type='str', description='JSON string of factors: [{"name":"X","min":0,"max":1}]', required=True), SkillParameter(name='block_sizes', type='str', description="Comma-separated block sizes (e.g., '92,92,56' for 3 blocks)", required=False), SkillParameter(name='strategy', type='str', description="Blocking strategy: 'sequential' (default)", required=False, default='sequential', options=['sequential']), SkillParameter(name='candidate_method', type='str', description="Candidate generation: 'sobol' (default), 'lhs', 'random'", required=False, default='sobol', options=['sobol', 'lhs', 'random']), SkillParameter(name='seed', type='int', description='Random seed for reproducibility', required=False), SkillParameter(name='output_dir', type='str', description='Output directory for design files (optional)', required=False), SkillParameter(name='include_formulations', type='bool', description='Include formulations list in output', required=False, default=True), SkillParameter(name='criterion_scale', type='str', description="Where MaxPro is computed: 'unit' (default; each factor scaled to [0, 1] by its bounds, so factors with small ranges count) or 'raw' (native units, as the archived Round-1 and Round-2 designs were made)", required=False, default='unit', options=['unit', 'raw'])], examples=['design-maxpro-optblock 24 \'[{"name":"pH","min":6,"max":8}]\'', 'design-maxpro-optblock 240 factors.json --block_sizes 92,92,56', 'design-maxpro-optblock 100 factors.json --candidate_method lhs --seed 42'], requires_database=False, requires_internet=False, dependencies=[], triggers=['design of experiments', 'maxpro', 'optimal blocking', 'doe design'], workflow_stage='planning', supports_parallel=True)

    def execute(self, n_samples: int=0, factors_json: str='', block_sizes: Optional[str]=None, strategy: str='sequential', candidate_method: str='sobol', seed: Optional[int]=None, output_dir: Optional[str]=None, include_formulations: bool=True, criterion_scale: str='unit', **kwargs) -> Dict[str, Any]:
        """
        Execute MaxPro optimal design generation.

        Args:
            n_samples: Number of design points
            factors_json: JSON string or file path defining factors
            block_sizes: Comma-separated block sizes (optional)
            strategy: Blocking strategy
            candidate_method: Candidate generation method
            seed: Random seed
            output_dir: Output directory path
            include_formulations: Include formulations in output
            criterion_scale: 'unit' (default, #1924) or 'raw'; see the agent's CRITERION_SCALES
            **kwargs: Additional arguments

        Returns:
            Dict with:
                success: bool
                data: Design results with MaxPro criterion
                metadata: Execution metadata
                error: Optional error message
        """
        if n_samples <= 0:
            return {'success': False, 'error': 'n_samples must be positive'}
        if not factors_json:
            return {'success': False, 'error': 'factors_json is required'}
        try:
            factors = self._parse_factors(factors_json)
        except Exception as e:
            return {'success': False, 'error': f'Failed to parse factors: {e}'}
        if not factors:
            return {'success': False, 'error': 'factors list cannot be empty'}
        block_sizes_list = None
        if block_sizes:
            try:
                block_sizes_list = [int(x.strip()) for x in block_sizes.split(',')]
            except Exception as e:
                return {'success': False, 'error': f'Failed to parse block_sizes: {e}'}
        if self._agent is None:
            self._agent = MaxProOptBlockAgent(db_path=self.db_path)
        if block_sizes_list:
            query = 'optimize blocked design'
            result = self._agent.execute(query=query, n_samples=n_samples, factors=factors, block_sizes=block_sizes_list, strategy=strategy, candidate_method=candidate_method, seed=seed, include_formulations=include_formulations, include_lab_outputs=bool(output_dir), criterion_scale=criterion_scale)
        else:
            query = 'generate design'
            result = self._agent.execute(query=query, n_samples=n_samples, factors=factors, candidate_method=candidate_method, seed=seed, include_formulations=include_formulations, include_lab_outputs=bool(output_dir), criterion_scale=criterion_scale)
        if result['success'] and output_dir:
            output_path = Path(output_dir)
            output_path.mkdir(parents=True, exist_ok=True)
            try:
                self._save_outputs(result, output_path, block_sizes_list is not None)
            except Exception as e:
                result['metadata']['output_warning'] = f'Failed to write output files: {e}'
        return result

    def _parse_factors(self, factors_json: str) -> List[Dict[str, Any]]:
        """
        Parse factors from JSON string or file.

        Args:
            factors_json: JSON string or file path

        Returns:
            List of factor dictionaries

        Raises:
            ValueError: If parsing fails
        """
        try:
            factors = json.loads(factors_json)
            if isinstance(factors, list):
                return factors
        except json.JSONDecodeError:
            pass
        factors_path = Path(factors_json)
        if factors_path.exists():
            with open(factors_path, 'r') as f:
                content = f.read()
                factors = json.loads(content)
                if isinstance(factors, list):
                    return factors
        raise ValueError(f'Could not parse factors from: {factors_json}')

    def _save_outputs(self, result: Dict[str, Any], output_dir: Path, is_blocked: bool) -> None:
        """
        Save design outputs to files.

        Args:
            result: Agent result dictionary
            output_dir: Output directory path
            is_blocked: Whether design is blocked
        """
        design_df = result['data']['design']
        design_df.to_csv(output_dir / 'design_matrix.csv', index=False)
        if 'formulations' in result['data']:
            with open(output_dir / 'formulations.json', 'w') as f:
                json.dump(result['data']['formulations'], f, indent=2)
        with open(output_dir / 'metadata.json', 'w') as f:
            json.dump(result['metadata'], f, indent=2)
        if is_blocked and 'block_labels' in result['data']:
            block_labels_df = pd.DataFrame({'run_id': range(1, len(result['data']['block_labels']) + 1), 'block': result['data']['block_labels']})
            block_labels_df.to_csv(output_dir / 'block_assignments.csv', index=False)
        quality = {'maxpro_criterion': result['data']['maxpro_criterion'], 'criterion_scale': result['data']['criterion_scale'], 'n_samples': result['metadata']['n_samples'], 'n_factors': result['metadata']['n_factors'], 'candidate_method': result['metadata']['candidate_method']}
        if 'optimization_history' in result['data']:
            quality['optimization_history'] = result['data']['optimization_history']
        with open(output_dir / 'quality_metrics.json', 'w') as f:
            json.dump(quality, f, indent=2)
        if 'lab_outputs' in result['data']:
            self._save_lab_outputs(result['data']['lab_outputs'], output_dir)

    def _save_lab_outputs(self, lab_outputs: Dict[str, Any], output_dir: Path) -> None:
        """
        Save lab-ready outputs to files.

        Args:
            lab_outputs: Dictionary with plates, stocks, protocols, etc.
            output_dir: Output directory path
        """
        from microgrowagents.utils.plate_layout import PlateLayoutGenerator
        from microgrowagents.utils.stock_calculator import export_stock_solutions_tsv, export_phosphate_stock_recipe, StockCalculator
        from microgrowagents.utils.pipetting_protocol import export_data_collection_template, PipettingProtocolGenerator
        if 'plates' in lab_outputs:
            plate_gen = PlateLayoutGenerator()
            for plate in lab_outputs['plates']:
                plate_file = output_dir / f"{plate['plate_id']}_layout.csv"
                plate_gen.export_plate_csv(plate, plate_file)
        if 'stocks' in lab_outputs:
            exclude = ['Total_Phosphate'] if 'Total_Phosphate' in lab_outputs['stocks'] else []
            stock_file = output_dir / 'stock_solutions.tsv'
            export_stock_solutions_tsv(lab_outputs['stocks'], stock_file, exclude_components=exclude)
            if 'Total_Phosphate' in lab_outputs['stocks']:
                calc = StockCalculator()
                total_p_levels = lab_outputs['stocks']['Total_Phosphate']['unique_levels']
                phos_stocks = calc.calculate_phosphate_stocks(total_p_levels)
                phos_file = output_dir / 'phosphate_stock_recipe.tsv'
                export_phosphate_stock_recipe(phos_stocks, phos_file)
        if 'pipetting_protocol' in lab_outputs:
            protocol_gen = PipettingProtocolGenerator()
            protocol_file = output_dir / 'pipetting_protocol.csv'
            protocol_gen.export_to_csv(lab_outputs['pipetting_protocol'], protocol_file)
        if 'data_collection_template' in lab_outputs:
            template_file = output_dir / 'data_collection_template.csv'
            export_data_collection_template(lab_outputs['data_collection_template'], template_file)

    def format_output(self, result: Dict[str, Any]) -> str:
        """
        Format result as markdown for CLI display.

        Args:
            result: Agent result dictionary

        Returns:
            Formatted markdown string
        """
        if not result.get('success'):
            return f"❌ **Error**: {result.get('error', 'Unknown error')}"
        lines = []
        lines.append('# MaxPro Optimal Design')
        lines.append('')
        metadata = result['metadata']
        lines.append('## Design Summary')
        lines.append(f"- **Samples**: {metadata['n_samples']}")
        lines.append(f"- **Factors**: {metadata['n_factors']}")
        lines.append(f"- **Candidate Method**: {metadata['candidate_method']}")
        if 'n_blocks' in metadata:
            lines.append(f"- **Blocks**: {metadata['n_blocks']} (sizes: {metadata['block_sizes']})")
            lines.append(f"- **Strategy**: {metadata['blocking_strategy']}")
        lines.append('')
        data = result['data']
        lines.append('## Quality Metrics')
        lines.append(f"- **MaxPro Criterion**: {data['maxpro_criterion']:.6f} (computed on the {data['criterion_scale']} scale)")
        if 'optimization_history' in data:
            history = data['optimization_history']
            if 'n_iterations' in history:
                lines.append(f"- **Iterations**: {history['n_iterations']}")
                lines.append(f"- **Converged**: {history.get('converged', 'N/A')}")
        lines.append('')
        lines.append('## Design Preview')
        lines.append('```')
        design_df = data['design']
        lines.append(design_df.head(10).to_string())
        if len(design_df) > 10:
            lines.append(f'... ({len(design_df) - 10} more rows)')
        lines.append('```')
        lines.append('')
        if 'execution_time' in metadata:
            lines.append(f"⏱️ Execution time: {metadata['execution_time']:.2f}s")
            lines.append('')
        return '\n'.join(lines)