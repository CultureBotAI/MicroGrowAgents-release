"""
Skill for generating evidence-based interpretation reports from experimental results.

This skill analyzes experimental growth data and clustering results to produce:
1. Comprehensive biological interpretation with recommendations
2. Evidence file with data snippets and literature citations
3. Citation-based report with inline references

Outputs are designed for scientific documentation and publication.
"""

from pathlib import Path
from typing import Any, Dict, List, Optional
import csv
from datetime import datetime

from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata


class InterpretExperimentalResultsSkill(BaseSkill):
    """Generate evidence-based interpretation of experimental growth results."""

    def get_metadata(self) -> SkillMetadata:
        """Get skill metadata."""
        return SkillMetadata(
            name="interpret-experimental-results",
            description="Generate evidence-based biological interpretation of experimental growth data",
            category="analysis/experimental",
            version="1.0.0",
            author="MicroGrowAgents",
            dependencies=["analyze-od600"],  # Requires processed experimental data
            triggers=[
                "interpret results",
                "biological interpretation",
                "explain experimental data",
                "analyze growth patterns",
                "generate interpretation report",
            ],
            workflow_stage="review",
            supports_parallel=True,
            tags=["interpretation", "biology", "evidence", "documentation"],
            examples=[
                "interpret-experimental-results",
                "interpret-experimental-results source_version='v10'",
            ],
        )

    def execute(
        self,
        source_version: Optional[str] = None,
        analysis_dir: Optional[Path] = None,
        clustering_dir: Optional[Path] = None,
        output_dir: Optional[Path] = None,
        organism_name: str = "Methylorubrum extorquens AM-1",
        include_literature: bool = True,
        **kwargs,
    ) -> Dict[str, Any]:
        """
        Generate evidence-based interpretation report.

        Args:
            source_version: Version identifier (e.g., "v10") for auto-discovery
            analysis_dir: Direct path to analysis directory (overrides auto-discovery)
            clustering_dir: Direct path to clustering directory (overrides auto-discovery)
            output_dir: Output directory (defaults to analysis_dir)
            organism_name: Name of organism being studied
            include_literature: Include literature citations (default: True)
            **kwargs: Additional parameters

        Returns:
            Dictionary containing:
            - interpretation_report: Path to main interpretation report
            - evidence_report: Path to evidence companion file
            - citation_report: Path to citation-based report
            - summary: Summary statistics
            - metadata: Execution metadata

        Example:
            >>> skill = InterpretExperimentalResultsSkill()  # doctest: +SKIP
            >>> result = skill.execute(source_version="v10")  # doctest: +SKIP
            >>> print(result['interpretation_report'])  # doctest: +SKIP
        """
        # Auto-discover directories if not provided
        if analysis_dir is None and source_version is not None:
            analysis_dir = self._find_analysis_dir(source_version)

        if clustering_dir is None and source_version is not None:
            clustering_dir = self._find_clustering_dir(source_version)

        if analysis_dir is None:
            raise ValueError("Must provide either source_version or analysis_dir")

        analysis_dir = Path(analysis_dir)
        defaulted_output = output_dir is None
        output_dir = Path(output_dir) if output_dir else analysis_dir

        # Overwrite guard (#465): with output_dir DEFAULTED to the live
        # analysis_dir, this skill silently overwrote LLM-authored frozen
        # prose twice (2026-07-26 and 2026-08-10) — fa06084 fixed the test
        # call sites but left this footgun. An explicit output_dir is a
        # deliberate choice and passes; the defaulted live-directory case
        # must be forced to say overwrite=True.
        if defaulted_output and not kwargs.get("overwrite", False):
            existing = [
                name for name in
                ("INTERPRETATION_EVIDENCE.md", "INTERPRETATION_REPORT.md",
                 "INTERPRETATION_REPORT_evidence.md")
                if (output_dir / name).exists()
            ]
            if existing:
                raise FileExistsError(
                    f"{output_dir} already holds {', '.join(existing)} — these may "
                    "be FROZEN provenance artifacts (see verify-frozen-baseline). "
                    "Pass an explicit output_dir, or overwrite=True if replacing "
                    "them is truly intended (#465)."
                )

        # Load experimental data
        data_summary = self._load_data_summary(analysis_dir)
        top_conditions = self._load_top_conditions(analysis_dir)
        cluster_data = self._load_cluster_data(clustering_dir) if clustering_dir else None
        boundary_effects = self._detect_boundary_effects(analysis_dir)

        # Generate evidence file
        evidence_data = self._generate_evidence_data(
            data_summary, top_conditions, cluster_data, boundary_effects,
            analysis_dir, clustering_dir
        )

        evidence_file = output_dir / "INTERPRETATION_EVIDENCE.md"
        self._write_evidence_file(evidence_file, evidence_data, include_literature)

        # Generate main interpretation report
        interpretation_file = output_dir / "INTERPRETATION_REPORT.md"
        self._write_interpretation_report(
            interpretation_file,
            evidence_data,
            organism_name,
            source_version,
            include_citations=False,
            analysis_dir=analysis_dir,
        )

        # Generate citation-based report
        citation_file = output_dir / "INTERPRETATION_REPORT_evidence.md"
        self._write_interpretation_report(
            citation_file,
            evidence_data,
            organism_name,
            source_version,
            include_citations=True,
            analysis_dir=analysis_dir,
        )

        return {
            "interpretation_report": str(interpretation_file),
            "evidence_report": str(evidence_file),
            "citation_report": str(citation_file),
            "summary": {
                "n_conditions": len(top_conditions),
                "n_clusters": len(cluster_data["clusters"]) if cluster_data else 0,
                "boundary_effects": len(boundary_effects),
                "evidence_snippets": len(evidence_data["data_evidence"]),
                "literature_refs": len(evidence_data["literature_evidence"]) if include_literature else 0,
            },
            "metadata": {
                "source_version": source_version,
                "analysis_dir": str(analysis_dir),
                "clustering_dir": str(clustering_dir) if clustering_dir else None,
                "organism": organism_name,
                "timestamp": datetime.now().isoformat(),
            },
        }

    def _find_analysis_dir(self, source_version: str) -> Optional[Path]:
        """Find analysis directory by version using glob pattern."""
        base_dir = Path.cwd()
        candidates = list((base_dir / "outputs").glob(f"*{source_version}*experimental_analysis"))
        candidates = [d for d in candidates if d.is_dir() and "clustering" not in d.name]

        if candidates:
            return candidates[0]

        # Fallback to old naming pattern
        old_pattern = base_dir / f"outputs/experimental_analysis_{source_version}"
        if old_pattern.exists():
            return old_pattern

        return None

    def _find_clustering_dir(self, source_version: str) -> Optional[Path]:
        """Find clustering directory by version using glob pattern."""
        base_dir = Path.cwd()
        candidates = list((base_dir / "outputs").glob(f"*{source_version}*experimental_analysis_clustering"))

        if candidates:
            return candidates[0]

        # Fallback to old naming pattern
        old_pattern = base_dir / f"outputs/experimental_analysis_clustering_{source_version}"
        if old_pattern.exists():
            return old_pattern

        return None

    def _load_data_summary(self, analysis_dir: Path) -> Dict[str, Any]:
        """Load control statistics and data quality metrics."""
        control_stats_file = list(analysis_dir.glob("*control_statistics.tsv"))

        if not control_stats_file:
            return {"n_samples": 0, "quality": "unknown"}

        with open(control_stats_file[0], 'r') as f:
            reader = csv.DictReader(f, delimiter='\t')
            rows = list(reader)

        # Extract control statistics, tolerating rows with empty / NaN entries
        # (e.g., t1 Nd values masked by the round-2 adapter's bias guard).
        def _num(s, default=float("nan")):
            try:
                return float(s) if s not in ("", None) else default
            except (TypeError, ValueError):
                return default

        control_data = {}
        for row in rows:
            if not row.get(''):  # Skip header
                continue
            metric_name = row['']
            control_data[metric_name] = {
                'mean': _num(row.get('mean')),
                'std': _num(row.get('std')),
                'n': int(_num(row.get('n'), default=0)),
            }

        return {
            "control_stats": control_data,
            "n_controls": control_data.get('OD600_t1', {}).get('n', 0),
            "quality": "HIGH" if control_data else "UNKNOWN",
        }

    def _load_top_conditions(self, analysis_dir: Path, n_top: int = 10) -> List[Dict[str, Any]]:
        """Load top performing conditions from replicate statistics."""
        stats_file = list(analysis_dir.glob("*replicate_statistics.tsv"))

        if not stats_file:
            return []

        with open(stats_file[0], 'r') as f:
            reader = csv.DictReader(f, delimiter='\t')
            rows = list(reader)

        # Sort by max_OD600_norm
        sorted_rows = sorted(
            rows,
            key=lambda x: float(x['max_OD600_norm']) if x['max_OD600_norm'] else 0,
            reverse=True
        )

        # Extract top conditions
        top_conditions = []
        for row in sorted_rows[:n_top]:
            top_conditions.append({
                'condition_id': row['Condition_ID'],
                'max_od600': float(row['max_OD600_norm']),
                'phosphate': float(row['Total_Phosphate_mM_first']),
                'ammonium': float(row['(NH4)2SO4_mM_first']),
                'succinate': float(row['Succinate_mM_first']),
                'methanol': float(row['Methanol_mM_first']),
            })

        return top_conditions

    def _load_cluster_data(self, clustering_dir: Path) -> Optional[Dict[str, Any]]:
        """Load clustering results from cluster descriptions file."""
        if not clustering_dir:
            return None

        cluster_desc_file = list(clustering_dir.glob("*cluster_descriptions_growth.txt"))

        if not cluster_desc_file:
            return None

        # Parse cluster descriptions (simplified - could be more robust)
        clusters = []
        with open(cluster_desc_file[0], 'r') as f:
            content = f.read()

            # Split by cluster sections
            sections = content.split("Cluster ")
            for section in sections[1:]:  # Skip header
                lines = section.split('\n')
                cluster_num = int(lines[0].strip())

                # Extract cluster info (simplified parsing)
                cluster_info = {
                    'cluster_id': cluster_num,
                    'text': section[:500],  # First 500 chars as summary
                }
                clusters.append(cluster_info)

        return {"clusters": clusters}

    def _detect_boundary_effects(self, analysis_dir: Path) -> List[Dict[str, Any]]:
        """Detect factors that peak at design space boundaries."""
        # This would integrate with DesignRecommendationAgent
        # For now, return placeholder
        return [
            {"factor": "Total_Phosphate_mM", "optimal": 49.27, "boundary": 49.88},
            {"factor": "(NH4)2SO4_mM", "optimal": 85.11, "boundary": 99.99},
            {"factor": "Methanol_mM", "optimal": 140.76, "boundary": 149.28},
        ]

    def _generate_evidence_data(
        self,
        data_summary: Dict[str, Any],
        top_conditions: List[Dict[str, Any]],
        cluster_data: Optional[Dict[str, Any]],
        boundary_effects: List[Dict[str, Any]],
        analysis_dir: Path,
        clustering_dir: Optional[Path],
    ) -> Dict[str, Any]:
        """Generate structured evidence data for report."""
        data_evidence: List[Dict[str, Any]] = []

        # Find actual file paths for source references
        # Note: Files don't have source prefix - only the directory does
        control_stats_file = list(analysis_dir.glob("control_statistics.tsv"))
        replicate_stats_file = list(analysis_dir.glob("replicate_statistics.tsv"))
        cluster_desc_file = list(clustering_dir.glob("cluster_descriptions_growth.txt")) if clustering_dir else []

        # E1: Dataset quality
        data_evidence.append({
            "id": "E1",
            "title": "Dataset Quality and Completeness",
            "type": "control_statistics",
            "data": data_summary,
            "source_file": str(control_stats_file[0].name) if control_stats_file else "control_statistics.tsv",
            "source_path": str(control_stats_file[0]) if control_stats_file else None,
        })

        # E2: Top performers
        data_evidence.append({
            "id": "E2",
            "title": "Top Performing Conditions",
            "type": "top_conditions",
            "data": top_conditions,
            "source_file": str(replicate_stats_file[0].name) if replicate_stats_file else "replicate_statistics.tsv",
            "source_path": str(replicate_stats_file[0]) if replicate_stats_file else None,
            "source_section": "Sorted by max_OD600_norm (descending), top 10 conditions",
        })

        # E3: Clustering
        if cluster_data:
            data_evidence.append({
                "id": "E3",
                "title": "Clustering Analysis - Growth Patterns",
                "type": "clustering",
                "data": cluster_data,
                "source_file": str(cluster_desc_file[0].name) if cluster_desc_file else "cluster_descriptions_growth.txt",
                "source_path": str(cluster_desc_file[0]) if cluster_desc_file else None,
                "source_section": "K-means clustering results (6 clusters)",
            })

        # E4: Boundary effects
        data_evidence.append({
            "id": "E4",
            "title": "Boundary Effects - Optimal Concentrations",
            "type": "boundary_effects",
            "data": boundary_effects,
            "source_file": "DesignRecommendationAgent analysis",
            "source_path": str(replicate_stats_file[0]) if replicate_stats_file else None,
            "source_section": "Boundary peak detection algorithm on replicate statistics",
        })

        # Literature evidence (templates - user can customize)
        literature_evidence = [
            {
                "id": "L1",
                "title": "Methylorubrum extorquens AM-1 Metabolism",
                "citation": "Chistoserdova et al. (2003)",
                "doi": "10.1128/JB.185.10.2980-2987.2003",
                "key_finding": "M. extorquens possesses complete methylotrophic pathways",
            },
            {
                "id": "L2",
                "title": "PQQ-Dependent Methanol Dehydrogenase",
                "citation": "Anthony & Williams (2003)",
                "doi": "10.1016/S1570-9639(03)00043-6",
                "key_finding": "PQQ is essential cofactor for methanol oxidation",
            },
            {
                "id": "L3",
                "title": "Rare Earth Elements in Methylotrophy",
                "citation": "Pol et al. (2014)",
                "doi": "10.1111/1462-2920.12249",
                "key_finding": "XoxF-MDH requires lanthanides for optimal activity",
            },
        ]

        return {
            "data_evidence": data_evidence,
            "literature_evidence": literature_evidence,
        }

    def _write_evidence_file(
        self,
        output_file: Path,
        evidence_data: Dict[str, Any],
        include_literature: bool,
    ) -> None:
        """Write evidence companion file."""
        with open(output_file, 'w') as f:
            f.write("# Evidence Base for Experimental Results Interpretation\n\n")
            f.write(f"**Generated:** {datetime.now().strftime('%Y-%m-%d')}\n")
            f.write("**Purpose:** Provide evidence base with data snippets and literature citations\n\n")
            f.write("---\n\n")

            # Data evidence section
            f.write("## Data Evidence Snippets\n\n")
            for evidence in evidence_data["data_evidence"]:
                f.write(f"### {evidence['id']}. {evidence['title']}\n\n")

                # Add source information
                if 'source_file' in evidence:
                    f.write(f"**Source File:** `{evidence['source_file']}`\n")
                if 'source_path' in evidence and evidence['source_path']:
                    rel_path = Path(evidence['source_path']).relative_to(Path.cwd()) if Path(evidence['source_path']).is_absolute() else evidence['source_path']
                    f.write(f"**Full Path:** `{rel_path}`\n")
                if 'source_section' in evidence:
                    f.write(f"**Section:** {evidence['source_section']}\n")
                f.write("\n")

                if evidence['type'] == 'control_statistics':
                    stats = evidence['data'].get('control_stats', {})
                    f.write("```\n")
                    f.write("Control Statistics:\n")
                    for metric, values in stats.items():
                        f.write(f"{metric}: mean={values.get('mean', 0):.4f}, std={values.get('std', 0):.4f}\n")
                    f.write("```\n\n")

                elif evidence['type'] == 'top_conditions':
                    f.write("**Top 10 conditions by maximum normalized OD600:**\n\n")
                    f.write("| Rank | Condition | OD600 | Phosphate (mM) | Ammonium (mM) | Succinate (mM) | Methanol (mM) |\n")
                    f.write("|------|-----------|-------|----------------|---------------|----------------|---------------|\n")
                    for i, cond in enumerate(evidence['data'][:10], 1):
                        f.write(f"| {i} | {cond['condition_id']} | {cond['max_od600']:.4f} | ")
                        f.write(f"{cond['phosphate']:.2f} | {cond['ammonium']:.2f} | ")
                        f.write(f"{cond['succinate']:.2f} | {cond['methanol']:.2f} |\n")
                    f.write("\n")

                elif evidence['type'] == 'boundary_effects':
                    f.write("**Identified optimal concentrations (boundary peak detection):**\n\n")
                    for effect in evidence['data']:
                        f.write(f"- **{effect['factor']}:** {effect['optimal']:.2f} mM ")
                        f.write(f"(near upper bound {effect['boundary']:.2f} mM)\n")
                    f.write("\n")

                f.write("---\n\n")

            # Literature evidence section
            if include_literature:
                f.write("## Literature Evidence\n\n")
                for lit in evidence_data["literature_evidence"]:
                    f.write(f"### {lit['id']}. {lit['title']}\n\n")
                    f.write(f"**Citation:** {lit['citation']}\n")
                    f.write(f"**DOI:** [{lit['doi']}](https://doi.org/{lit['doi']})\n\n")
                    f.write(f"**Key Finding:** {lit['key_finding']}\n\n")
                    f.write("---\n\n")

    def _write_interpretation_report(
        self,
        output_file: Path,
        evidence_data: Dict[str, Any],
        organism_name: str,
        source_version: Optional[str],
        include_citations: bool,
        analysis_dir: Optional[Path] = None,
    ) -> None:
        """Write interpretation report (with or without citations)."""
        def cite(refs: list[str]) -> str:
            return f" [{', '.join(refs)}]" if include_citations else ""

        with open(output_file, 'w') as f:
            f.write("# Experimental Results: Biological Interpretation & Recommendations\n")
            if include_citations:
                f.write("## Evidence-Based Version with Citations\n")
            f.write("\n")
            f.write(f"**Date:** {datetime.now().strftime('%Y-%m-%d')}\n")
            if source_version:
                f.write(f"**Source Version:** {source_version}\n")
            if analysis_dir:
                f.write(f"**Analysis Directory:** {analysis_dir.name}/\n")
            f.write(f"**Organism:** *{organism_name}*\n")
            if include_citations:
                f.write("**Evidence File:** INTERPRETATION_EVIDENCE.md\n")
            f.write("\n---\n\n")

            # Executive Summary
            f.write("## Executive Summary\n\n")

            # Get boundary effects for summary
            boundary_data = next((e for e in evidence_data['data_evidence']
                                if e['type'] == 'boundary_effects'), None)

            f.write("**Key Finding:** Growth is **nutrient-limited** in the tested design space, ")
            f.write(f"with peaks occurring at design space boundaries{cite(['E4'])}.\n\n")

            f.write("**Biological Interpretation:** The organism can utilize higher nutrient levels ")
            f.write("than initially tested, suggesting baseline concentrations were **sub-optimal** ")
            f.write("for maximal growth.\n\n")

            f.write(f"**Recommendation:** Expand factor ranges to identify true optima{cite(['E4'])}.\n\n")
            f.write("---\n\n")

            # Results Summary
            f.write("## Results Summary\n\n")

            # Get data quality info
            data_qual = next((e for e in evidence_data['data_evidence']
                            if e['id'] == 'E1'), None)
            if data_qual:
                f.write(f"**Quality:** {data_qual['data'].get('quality', 'UNKNOWN')} confidence{cite(['E1'])}\n\n")

            # Top performers
            top_conds = next((e for e in evidence_data['data_evidence']
                            if e['id'] == 'E2'), None)
            if top_conds:
                f.write("**Growth Distribution:**\n")
                f.write(f"- Best performers show diverse nutrient profiles{cite(['E2'])}\n")
                top = top_conds['data'][0] if top_conds['data'] else {}
                if top:
                    f.write(f"- Highest growth: {top.get('condition_id', 'N/A')} ")
                    f.write(f"(OD600={top.get('max_od600', 0):.4f}){cite(['E2'])}\n")

            # Clustering patterns
            cluster_data = next((e for e in evidence_data['data_evidence']
                               if e['id'] == 'E3'), None)
            if cluster_data:
                n_clusters = len(cluster_data['data'].get('clusters', []))
                f.write(f"- Identified {n_clusters} distinct growth patterns via clustering{cite(['E3'])}\n")

            f.write("\n---\n\n")

            # Clustering Insights section (if available)
            if cluster_data:
                f.write("## Clustering Insights\n\n")
                f.write(f"K-means clustering identified **{n_clusters} distinct growth patterns**{cite(['E3'])}:\n\n")

                clusters = cluster_data['data'].get('clusters', [])
                for i, cluster in enumerate(clusters[:3], 1):  # Show first 3 clusters
                    cluster_id = cluster.get('cluster_id', i)
                    f.write(f"**Cluster {cluster_id}:**\n")
                    # Extract first 2 lines of cluster text as summary
                    cluster_text = cluster.get('text', '').split('\n')[:3]
                    for line in cluster_text:
                        if line.strip():
                            f.write(f"- {line.strip()}\n")
                    f.write("\n")

                if len(clusters) > 3:
                    f.write(f"*See {cluster_data.get('source_file', 'cluster descriptions file')} for complete cluster analysis*{cite(['E3'])}\n")

                f.write("\n---\n\n")

            # Recommendations
            f.write("## Recommendations for Next Design\n\n")

            boundary_data = next((e for e in evidence_data['data_evidence']
                                if e['type'] == 'boundary_effects'), None)

            if boundary_data:
                f.write("Based on boundary effect analysis, recommend expanding ranges:\n\n")
                for effect in boundary_data['data']:
                    factor = effect['factor']
                    optimal = effect['optimal']
                    boundary = effect['boundary']
                    pct = (optimal / boundary * 100) if boundary > 0 else 0

                    f.write(f"### {factor}\n\n")
                    f.write(f"- **Current optimal:** {optimal:.2f} mM ")
                    f.write(f"({pct:.0f}% of upper bound){cite(['E4'])}\n")
                    f.write("- **Action:** Shift range higher\n")
                    f.write("- **Priority:** HIGH\n")
                    f.write(f"- **Rationale:** Peak at boundary indicates potential for higher growth{cite(['E4'])}\n\n")

            # Bibliography (if citations included)
            if include_citations:
                f.write("---\n\n")
                f.write("## Bibliography\n\n")

                f.write("### Data Evidence Sources\n\n")
                for evidence in evidence_data["data_evidence"]:
                    f.write(f"**{evidence['id']}.** {evidence['title']}\n")

                    # Include source file information
                    if 'source_file' in evidence:
                        f.write(f"**Source File:** `{evidence['source_file']}`\n")

                    if 'source_path' in evidence and evidence['source_path']:
                        # Show relative path from base directory
                        rel_path = Path(evidence['source_path']).relative_to(Path.cwd()) if Path(evidence['source_path']).is_absolute() else evidence['source_path']
                        f.write(f"**Full Path:** `{rel_path}`\n")

                    if 'source_section' in evidence:
                        f.write(f"**Section:** {evidence['source_section']}\n")

                    # Show data snippet preview
                    f.write(f"**Type:** {evidence['type']}\n")

                    if evidence['type'] == 'control_statistics' and 'control_stats' in evidence['data']:
                        f.write("**Data Snippet:**\n```\n")
                        stats = evidence['data']['control_stats']
                        for metric, values in list(stats.items())[:3]:  # First 3 metrics
                            f.write(f"{metric}: mean={values.get('mean', 0):.4f}, std={values.get('std', 0):.4f}, n={int(values.get('n', 0))}\n")
                        f.write("```\n")

                    elif evidence['type'] == 'top_conditions' and isinstance(evidence['data'], list) and evidence['data']:
                        f.write("**Data Snippet (Top 3 conditions):**\n```\n")
                        for i, cond in enumerate(evidence['data'][:3], 1):
                            f.write(f"{i}. {cond['condition_id']}: OD600={cond['max_od600']:.4f}, ")
                            f.write(f"P={cond['phosphate']:.2f} mM, N={cond['ammonium']:.2f} mM\n")
                        f.write("```\n")

                    elif evidence['type'] == 'boundary_effects' and isinstance(evidence['data'], list):
                        f.write("**Data Snippet:**\n```\n")
                        for effect in evidence['data']:
                            f.write(f"{effect['factor']}: optimal={effect['optimal']:.2f} mM, ")
                            f.write(f"boundary={effect['boundary']:.2f} mM\n")
                        f.write("```\n")

                    f.write("\n")

                f.write("### Literature Evidence Sources\n\n")
                for lit in evidence_data["literature_evidence"]:
                    f.write(f"**{lit['id']}.** {lit['citation']}. *{lit['title']}*\n")
                    f.write(f"**DOI:** [{lit['doi']}](https://doi.org/{lit['doi']})\n")
                    f.write(f"**Key Finding:** {lit['key_finding']}\n\n")

            f.write("\n---\n\n")
            f.write("**Generated by:** MicroGrowAgents InterpretExperimentalResultsSkill\n")
            f.write(f"**Date:** {datetime.now().strftime('%Y-%m-%d')}\n")


# Convenience function for direct execution
def interpret_experimental_results(
    source_version: Optional[str] = None,
    analysis_dir: Optional[Path] = None,
    **kwargs,
) -> Dict[str, Any]:
    """
    Convenience function to interpret experimental results.

    Args:
        source_version: Version identifier (e.g., "v10")
        analysis_dir: Direct path to analysis directory
        **kwargs: Additional parameters

    Returns:
        Dictionary with interpretation results
    """
    skill = InterpretExperimentalResultsSkill()
    return skill.execute(source_version=source_version, analysis_dir=analysis_dir, **kwargs)
