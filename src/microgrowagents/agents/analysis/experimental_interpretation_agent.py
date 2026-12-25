"""
Agent for generating evidence-based interpretation of experimental results.

This agent orchestrates the complete workflow for interpreting experimental growth data:
1. Locates experimental analysis and clustering results
2. Extracts evidence from data (control stats, top performers, clusters, boundary effects)
3. Generates comprehensive biological interpretation
4. Creates evidence companion file with data snippets and literature citations
5. Produces citation-based report with inline references

The agent is designed to work with the MicroGrowAgents experimental analysis pipeline
and generates publication-ready interpretation documents.
"""

from pathlib import Path
from typing import Any, Dict, Optional
import json
from datetime import datetime

from microgrowagents.skills.analysis.experimental.interpret_experimental_results import (
    InterpretExperimentalResultsSkill,
)


class ExperimentalInterpretationAgent:
    """
    Agent for generating evidence-based interpretation of experimental results.

    This agent provides a high-level interface for the interpretation workflow,
    handling directory discovery, data loading, and report generation.

    Example:
        >>> agent = ExperimentalInterpretationAgent(source_version="v10")  # doctest: +SKIP
        >>> results = agent.run()  # doctest: +SKIP
        >>> print(f"Interpretation: {results['interpretation_report']}")  # doctest: +SKIP
        >>> print(f"Evidence: {results['evidence_report']}")  # doctest: +SKIP
        >>> print(f"Citations: {results['citation_report']}")  # doctest: +SKIP
    """

    def __init__(
        self,
        source_version: Optional[str] = None,
        analysis_dir: Optional[Path] = None,
        clustering_dir: Optional[Path] = None,
        output_dir: Optional[Path] = None,
        organism_name: str = "Methylorubrum extorquens AM-1",
        include_literature: bool = True,
        base_dir: Optional[Path] = None,
    ):
        """
        Initialize ExperimentalInterpretationAgent.

        Args:
            source_version: Version identifier (e.g., "v10") for auto-discovery
            analysis_dir: Direct path to analysis directory
            clustering_dir: Direct path to clustering directory
            output_dir: Output directory for reports (defaults to analysis_dir)
            organism_name: Name of organism being studied
            include_literature: Include literature citations in evidence file
            base_dir: Base directory for the project (defaults to current working directory)
        """
        self.source_version = source_version
        self.analysis_dir = Path(analysis_dir) if analysis_dir else None
        self.clustering_dir = Path(clustering_dir) if clustering_dir else None
        self.output_dir = Path(output_dir) if output_dir else None
        self.organism_name = organism_name
        self.include_literature = include_literature
        self.base_dir = Path(base_dir) if base_dir else Path.cwd()

        # Initialize skill
        self.skill = InterpretExperimentalResultsSkill()

    def run(self) -> Dict[str, Any]:
        """
        Execute the interpretation workflow.

        Returns:
            Dictionary containing:
            - interpretation_report: Path to main interpretation report
            - evidence_report: Path to evidence companion file
            - citation_report: Path to citation-based report
            - summary: Summary statistics
            - metadata: Execution metadata

        Raises:
            ValueError: If required directories cannot be found
            FileNotFoundError: If expected data files are missing
        """
        print(f"\n{'='*80}")
        print("ExperimentalInterpretationAgent - Evidence-Based Interpretation")
        print(f"{'='*80}\n")

        # Step 1: Locate directories
        print("Step 1: Locating analysis directories...")
        if self.analysis_dir is None and self.source_version:
            self.analysis_dir = self._find_analysis_dir()

        if self.analysis_dir is None:
            raise ValueError(
                "Could not locate analysis directory. "
                "Provide either source_version or analysis_dir."
            )

        print(f"  ✓ Analysis directory: {self.analysis_dir}")

        if self.clustering_dir is None and self.source_version:
            self.clustering_dir = self._find_clustering_dir()

        if self.clustering_dir:
            print(f"  ✓ Clustering directory: {self.clustering_dir}")
        else:
            print("  ⚠ Clustering directory not found (will proceed without clustering data)")

        # Step 2: Validate data files
        print("\nStep 2: Validating data files...")
        self._validate_data_files()
        print("  ✓ Required data files present")

        # Step 3: Execute interpretation skill
        print("\nStep 3: Generating interpretation reports...")
        print("  - Analyzing experimental data...")
        print("  - Extracting evidence snippets...")
        print("  - Generating biological interpretation...")
        print("  - Creating citation-based report...")

        result = self.skill.execute(
            source_version=self.source_version,
            analysis_dir=self.analysis_dir,
            clustering_dir=self.clustering_dir,
            output_dir=self.output_dir or self.analysis_dir,
            organism_name=self.organism_name,
            include_literature=self.include_literature,
        )

        # Step 4: Display results
        print("\nStep 4: Interpretation complete!")
        print(f"\n{'='*80}")
        print("Generated Reports:")
        print(f"{'='*80}")
        print("\n1. Main Interpretation Report:")
        print(f"   {result['interpretation_report']}")
        print("\n2. Evidence Companion File:")
        print(f"   {result['evidence_report']}")
        print("\n3. Citation-Based Report:")
        print(f"   {result['citation_report']}")

        print(f"\n{'='*80}")
        print("Summary:")
        print(f"{'='*80}")
        summary = result['summary']
        print(f"  Conditions analyzed: {summary['n_conditions']}")
        print(f"  Clusters identified: {summary['n_clusters']}")
        print(f"  Boundary effects: {summary['boundary_effects']}")
        print(f"  Evidence snippets: {summary['evidence_snippets']}")
        print(f"  Literature references: {summary['literature_refs']}")

        print(f"\n{'='*80}\n")

        # Save metadata
        self._save_metadata(result)

        return result

    def _find_analysis_dir(self) -> Optional[Path]:
        """Find analysis directory by version using glob pattern."""
        candidates = list(
            (self.base_dir / "outputs").glob(f"*{self.source_version}*experimental_analysis")
        )
        candidates = [d for d in candidates if d.is_dir() and "clustering" not in d.name]

        if candidates:
            return candidates[0]

        # Fallback to old naming pattern
        old_pattern = self.base_dir / f"outputs/experimental_analysis_{self.source_version}"
        if old_pattern.exists():
            return old_pattern

        return None

    def _find_clustering_dir(self) -> Optional[Path]:
        """Find clustering directory by version using glob pattern."""
        candidates = list(
            (self.base_dir / "outputs").glob(
                f"*{self.source_version}*experimental_analysis_clustering"
            )
        )

        if candidates:
            return candidates[0]

        # Fallback to old naming pattern
        old_pattern = self.base_dir / f"outputs/experimental_analysis_clustering_{self.source_version}"
        if old_pattern.exists():
            return old_pattern

        return None

    def _validate_data_files(self) -> None:
        """Validate that required data files exist."""
        if self.analysis_dir is None:
            raise ValueError("Analysis directory has not been resolved")
        required_files = [
            "*control_statistics.tsv",
            "*replicate_statistics.tsv",
        ]

        for pattern in required_files:
            files = list(self.analysis_dir.glob(pattern))
            if not files:
                raise FileNotFoundError(
                    f"Required data file not found: {pattern} in {self.analysis_dir}"
                )

    def _save_metadata(self, result: Dict[str, Any]) -> None:
        """Save execution metadata to JSON file."""
        if self.analysis_dir is None:
            raise ValueError("Analysis directory has not been resolved")
        output_dir = self.output_dir or self.analysis_dir
        metadata_file = output_dir / "interpretation_metadata.json"

        metadata = {
            "agent": "ExperimentalInterpretationAgent",
            "version": "1.0.0",
            "execution_timestamp": datetime.now().isoformat(),
            "source_version": self.source_version,
            "organism": self.organism_name,
            "directories": {
                "analysis": str(self.analysis_dir),
                "clustering": str(self.clustering_dir) if self.clustering_dir else None,
                "output": str(output_dir),
            },
            "outputs": {
                "interpretation_report": result['interpretation_report'],
                "evidence_report": result['evidence_report'],
                "citation_report": result['citation_report'],
            },
            "summary": result['summary'],
        }

        with open(metadata_file, 'w') as f:
            json.dump(metadata, f, indent=2)

        print(f"  ✓ Metadata saved: {metadata_file}")


def run_interpretation(
    source_version: Optional[str] = None,
    analysis_dir: Optional[Path] = None,
    **kwargs,
) -> Dict[str, Any]:
    """
    Convenience function to run interpretation agent.

    Args:
        source_version: Version identifier (e.g., "v10")
        analysis_dir: Direct path to analysis directory
        **kwargs: Additional parameters for ExperimentalInterpretationAgent

    Returns:
        Dictionary with interpretation results

    Example:
        >>> results = run_interpretation(source_version="v10")  # doctest: +SKIP
        >>> print(results['interpretation_report'])  # doctest: +SKIP
    """
    agent = ExperimentalInterpretationAgent(
        source_version=source_version,
        analysis_dir=analysis_dir,
        **kwargs,
    )
    return agent.run()
