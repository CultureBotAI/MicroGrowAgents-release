"""
GapMind Agent for metabolic gap analysis.

Uses LBNL's GapMind tool to analyze metabolic pathway completeness:
- Amino acid biosynthesis (17 amino acids + chorismate)
- Carbon source utilization (62 carbon sources)
- High-confidence pathway predictions (95% accuracy)

Author: MicroGrowAgents Team
"""

import hashlib
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, ClassVar, Dict, Optional

import duckdb

from microgrowagents.agents.base_agent import BaseAgent

logger = logging.getLogger(__name__)


# EXPERIMENTAL: excluded from the v1.0.0 manuscript-release capability set — not
# exercised to produce documented results (reference DBs not installed; all tests
# mocked). See docs/MANUSCRIPT_RELEASE_FUNCTIONALITY_AUDIT.md. Re-enable post-release.
class GapMindAgent(BaseAgent):
    """
    Agent for metabolic gap analysis using GapMind.

    Provides high-confidence predictions for:
    - Amino acid biosynthesis completeness (17 amino acids)
    - Carbon source utilization capabilities (62 carbon sources)
    - Pathway-level gap identification
    - Cross-validation with FBA predictions

    Example:
        >>> agent = GapMindAgent()
        >>> result = agent.analyze_amino_acid_pathways(
        ...     organism="SAMN31331780"
        ... )
        >>> result["success"]
        True
    """

    #: Held back from the v1.0.0 release; see the # EXPERIMENTAL note above (#792).
    EXPERIMENTAL: ClassVar[bool] = True

    # GapMind confidence levels
    CONFIDENCE_HIGH = "high"
    CONFIDENCE_MEDIUM = "medium"
    CONFIDENCE_LOW = "low"
    CONFIDENCE_GAP = "gap"

    # Amino acids analyzed by GapMind (17 + chorismate)
    AMINO_ACIDS = [
        "L-alanine",
        "L-arginine",
        "L-asparagine",
        "L-aspartate",
        "L-cysteine",
        "L-glutamate",
        "L-glutamine",
        "L-glycine",
        "L-histidine",
        "L-isoleucine",
        "L-leucine",
        "L-lysine",
        "L-methionine",
        "L-phenylalanine",
        "L-proline",
        "L-serine",
        "L-threonine",
        "L-tryptophan",
        "L-tyrosine",
        "L-valine",
        "chorismate",
    ]

    def __init__(self, db_path: Optional[Path] = None, cache_dir: Optional[Path] = None):
        """
        Initialize GapMind Agent.

        Args:
            db_path: Path to DuckDB database with genome tables
            cache_dir: Directory for caching GapMind results
        """
        super().__init__(db_path)
        self.conn: Any = None
        self.cache_dir = cache_dir or Path("data/cache/gapmind")
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _connect(self):
        """Establish writable database connection.

        Write access (read_only=False) is required because _store_results
        INSERTs cached pathway analysis rows into gapmind_results.
        """
        if self.conn is None:
            self.conn = duckdb.connect(str(self.db_path), read_only=False)

    def _close(self):
        """Close database connection."""
        if self.conn is not None:
            self.conn.close()
            self.conn: Any = None

    def run(self, query: str, **kwargs) -> Dict[str, Any]:
        """
        Execute GapMind query.

        Routes query to appropriate handler based on query type.

        Args:
            query: Query string describing task
            **kwargs: Query-specific parameters

        Returns:
            Dict with success status, data, and metadata
        """
        query_lower = query.lower()

        if "amino acid" in query_lower or "auxotroph" in query_lower:
            return self.analyze_amino_acid_pathways(query, **kwargs)
        elif "carbon" in query_lower or "carbon source" in query_lower:
            return self.analyze_carbon_sources(query, **kwargs)
        elif "compare" in query_lower and "fba" in query_lower:
            return self.compare_with_fba(query, **kwargs)
        elif "pathway" in query_lower and "confidence" in query_lower:
            organism = kwargs.get("organism", "")
            pathway = kwargs.get("pathway", "")
            return self.get_pathway_confidence(organism, pathway)
        else:
            return {
                "success": False,
                "error": f"Unknown query type: {query}",
                "query": query,
            }

    # ==================================================================
    # CORE ANALYSIS METHODS
    # ==================================================================

    def analyze_amino_acid_pathways(
        self, organism: str, force_refresh: bool = False
    ) -> Dict[str, Any]:
        """
        Analyze amino acid biosynthesis pathways.

        Args:
            organism: Organism name or genome ID
            force_refresh: Force re-analysis (skip cache)

        Returns:
            Dict with pathway analysis results

        Example:
            >>> agent = GapMindAgent()
            >>> result = agent.analyze_amino_acid_pathways("SAMN31331780")  # doctest: +SKIP
            >>> result["success"]  # doctest: +SKIP
            True
        """
        try:
            self._connect()

            # Resolve organism to genome_id
            genome_id = self._resolve_genome_id(organism)
            if not genome_id:
                return {
                    "success": False,
                    "error": f"Organism not found: {organism}",
                }

            # Check cache first (unless force_refresh)
            if not force_refresh:
                cached_result = self._get_cached_results(genome_id, "amino_acids")
                if cached_result:
                    self.log(f"Using cached GapMind amino acid results for {genome_id}")
                    return {
                        "success": True,
                        "data": cached_result,
                        "genome_id": genome_id,
                        "source": "cache",
                    }

            # Run GapMind analysis (or load pre-computed results)
            # NOTE: This is a placeholder for actual GapMind integration
            # In production, this would either:
            # 1. Call GapMind Perl scripts via subprocess
            # 2. Load pre-computed results from files
            # 3. Query GapMind web API (if available)
            results = self._run_gapmind_amino_acids(genome_id)

            # Store results in database
            self._store_results(genome_id, "amino_acids", results)

            # Cache results
            self._cache_results(genome_id, "amino_acids", results)

            return {
                "success": True,
                "data": results,
                "genome_id": genome_id,
                "source": "analysis",
            }

        except Exception as e:
            logger.error(f"Error analyzing amino acid pathways: {e}")
            return {
                "success": False,
                "error": str(e),
            }

    def analyze_carbon_sources(
        self, organism: str, force_refresh: bool = False
    ) -> Dict[str, Any]:
        """
        Analyze carbon source utilization pathways.

        Args:
            organism: Organism name or genome ID
            force_refresh: Force re-analysis (skip cache)

        Returns:
            Dict with carbon source analysis results

        Example:
            >>> agent = GapMindAgent()
            >>> result = agent.analyze_carbon_sources("SAMN31331780")  # doctest: +SKIP
            >>> result["success"]  # doctest: +SKIP
            True
        """
        try:
            self._connect()

            genome_id = self._resolve_genome_id(organism)
            if not genome_id:
                return {
                    "success": False,
                    "error": f"Organism not found: {organism}",
                }

            # Check cache
            if not force_refresh:
                cached_result = self._get_cached_results(genome_id, "carbon_sources")
                if cached_result:
                    self.log(f"Using cached GapMind carbon source results for {genome_id}")
                    return {
                        "success": True,
                        "data": cached_result,
                        "genome_id": genome_id,
                        "source": "cache",
                    }

            # Run GapMind analysis
            results = self._run_gapmind_carbon_sources(genome_id)

            # Store and cache
            self._store_results(genome_id, "carbon_sources", results)
            self._cache_results(genome_id, "carbon_sources", results)

            return {
                "success": True,
                "data": results,
                "genome_id": genome_id,
                "source": "analysis",
            }

        except Exception as e:
            logger.error(f"Error analyzing carbon sources: {e}")
            return {
                "success": False,
                "error": str(e),
            }

    def compare_with_fba(
        self, organism: str, media: str = "MP"
    ) -> Dict[str, Any]:
        """
        Compare GapMind gap analysis with FBA auxotrophy predictions.

        Args:
            organism: Organism name or genome ID
            media: Media condition for FBA comparison

        Returns:
            Dict with comparison results

        Example:
            >>> agent = GapMindAgent()
            >>> result = agent.compare_with_fba("SAMN31331780", "MP")  # doctest: +SKIP
            >>> result["success"]  # doctest: +SKIP
            True
        """
        try:
            # Get GapMind predictions
            gapmind_result = self.analyze_amino_acid_pathways(organism)
            if not gapmind_result["success"]:
                return gapmind_result

            # Get FBA predictions (requires GEMsemblerAgent)
            # This is a cross-agent integration
            # For now, return placeholder
            self.log("FBA comparison requires GEMsemblerAgent integration")

            return {
                "success": True,
                "data": {
                    "gapmind_gaps": gapmind_result["data"].get("gaps", []),
                    "fba_auxotrophies": [],  # Placeholder
                    "agreement": None,
                    "conflicts": [],
                },
                "note": "FBA integration pending",
            }

        except Exception as e:
            logger.error(f"Error comparing with FBA: {e}")
            return {
                "success": False,
                "error": str(e),
            }

    def get_pathway_confidence(
        self, organism: str, pathway: str
    ) -> Dict[str, Any]:
        """
        Get confidence level for a specific pathway.

        Args:
            organism: Organism name or genome ID
            pathway: Pathway name (e.g., "L-arginine", "D-glucose")

        Returns:
            Dict with pathway confidence details

        Example:
            >>> agent = GapMindAgent()
            >>> result = agent.get_pathway_confidence(  # doctest: +SKIP
            ...     "SAMN31331780",
            ...     "L-arginine"
            ... )
            >>> result["success"]  # doctest: +SKIP
            True
        """
        try:
            self._connect()

            genome_id = self._resolve_genome_id(organism)
            if not genome_id:
                return {
                    "success": False,
                    "error": f"Organism not found: {organism}",
                }

            # Query database for pathway results
            query = """
                SELECT
                    pathway_name,
                    confidence_level,
                    num_steps_total,
                    num_steps_complete,
                    completeness_score
                FROM gapmind_results
                WHERE genome_id = ?
                    AND pathway_name = ?
                ORDER BY created_at DESC
                LIMIT 1
            """

            result = self.conn.execute(query, [genome_id, pathway]).fetchone()

            if not result:
                return {
                    "success": False,
                    "error": f"No GapMind results found for {pathway} in {genome_id}",
                }

            return {
                "success": True,
                "data": {
                    "pathway": result[0],
                    "confidence": result[1],
                    "steps_total": result[2],
                    "steps_complete": result[3],
                    "completeness": result[4],
                },
            }

        except Exception as e:
            logger.error(f"Error getting pathway confidence: {e}")
            return {
                "success": False,
                "error": str(e),
            }

    # ==================================================================
    # INTERNAL HELPER METHODS
    # ==================================================================

    def _resolve_genome_id(self, organism: str) -> Optional[str]:
        """
        Resolve organism name or identifier to genome_id.

        Args:
            organism: Organism name or genome ID

        Returns:
            genome_id if found, None otherwise
        """
        # If already looks like a genome ID, return it
        if organism.startswith("SAMN") or organism.startswith("GCA_") or organism.startswith("GCF_"):
            return organism

        # Query database for organism name
        query = """
            SELECT genome_id
            FROM genome_metadata
            WHERE organism_name ILIKE ?
                OR genome_id = ?
            LIMIT 1
        """

        result = self.conn.execute(query, [f"%{organism}%", organism]).fetchone()
        return result[0] if result else None

    def _run_gapmind_amino_acids(self, genome_id: str) -> Dict[str, Any]:
        """
        Run GapMind analysis for amino acid biosynthesis.

        NOTE: This is a placeholder implementation.
        In production, this would call GapMind Perl scripts or load pre-computed results.

        Args:
            genome_id: Genome ID to analyze

        Returns:
            Dict with pathway analysis results
        """
        # Placeholder: Return mock results for testing
        self.log(f"Running GapMind amino acid analysis for {genome_id} (PLACEHOLDER)")

        # In production, this would:
        # 1. Extract genome FASTA from database
        # 2. Run: perl gap/gapview.pl amino $genome_fasta
        # 3. Parse TSV output
        # 4. Return structured results

        return {
            "pathways": [],
            "gaps": [],
            "summary": {
                "total_pathways": 18,
                "complete": 0,
                "gaps": 0,
            },
        }

    def _run_gapmind_carbon_sources(self, genome_id: str) -> Dict[str, Any]:
        """
        Run GapMind analysis for carbon source utilization.

        NOTE: This is a placeholder implementation.

        Args:
            genome_id: Genome ID to analyze

        Returns:
            Dict with carbon source analysis results
        """
        self.log(f"Running GapMind carbon source analysis for {genome_id} (PLACEHOLDER)")

        return {
            "carbon_sources": [],
            "summary": {
                "total_carbon_sources": 62,
                "can_use": 0,
                "cannot_use": 0,
            },
        }

    def _store_results(
        self, genome_id: str, analysis_type: str, results: Dict[str, Any]
    ) -> None:
        """
        Store GapMind results in database.

        Args:
            genome_id: Genome ID
            analysis_type: "amino_acids" or "carbon_sources"
            results: Analysis results to store
        """
        # Store results in gapmind_results table
        # This is a simplified version - full implementation would store
        # individual pathway steps in gapmind_pathway_steps table

        pathways = results.get("pathways", [])
        for pathway in pathways:
            result_id = self._generate_result_id(genome_id, analysis_type, pathway["name"])

            insert_sql = """
                INSERT INTO gapmind_results (
                    result_id, genome_id, analysis_type, pathway_name,
                    confidence_level, num_steps_total, num_steps_complete,
                    completeness_score, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (result_id) DO UPDATE SET
                    confidence_level = EXCLUDED.confidence_level,
                    num_steps_total = EXCLUDED.num_steps_total,
                    num_steps_complete = EXCLUDED.num_steps_complete,
                    completeness_score = EXCLUDED.completeness_score,
                    created_at = EXCLUDED.created_at
            """

            self.conn.execute(
                insert_sql,
                [
                    result_id,
                    genome_id,
                    analysis_type,
                    pathway["name"],
                    pathway.get("confidence", "unknown"),
                    pathway.get("steps_total", 0),
                    pathway.get("steps_complete", 0),
                    pathway.get("completeness", 0.0),
                    datetime.now(),
                ],
            )

        self.log(f"Stored {len(pathways)} pathway results for {genome_id}")

    def _get_cached_results(
        self, genome_id: str, analysis_type: str
    ) -> Optional[Dict[str, Any]]:
        """
        Retrieve cached GapMind results from database.

        Args:
            genome_id: Genome ID
            analysis_type: "amino_acids" or "carbon_sources"

        Returns:
            Cached results if available, None otherwise
        """
        query = """
            SELECT
                pathway_name,
                confidence_level,
                num_steps_total,
                num_steps_complete,
                completeness_score
            FROM gapmind_results
            WHERE genome_id = ?
                AND analysis_type = ?
            ORDER BY pathway_name
        """

        results = self.conn.execute(query, [genome_id, analysis_type]).fetchall()

        if not results:
            return None

        pathways = []
        for row in results:
            pathways.append({
                "name": row[0],
                "confidence": row[1],
                "steps_total": row[2],
                "steps_complete": row[3],
                "completeness": row[4],
            })

        gaps = [p["name"] for p in pathways if p["confidence"] == self.CONFIDENCE_GAP]

        return {
            "pathways": pathways,
            "gaps": gaps,
            "summary": {
                "total_pathways": len(pathways),
                "complete": len([p for p in pathways if p["confidence"] == self.CONFIDENCE_HIGH]),
                "gaps": len(gaps),
            },
        }

    def _cache_results(
        self, genome_id: str, analysis_type: str, results: Dict[str, Any]
    ) -> None:
        """
        Cache GapMind results to file system.

        Args:
            genome_id: Genome ID
            analysis_type: "amino_acids" or "carbon_sources"
            results: Results to cache
        """
        cache_file = self.cache_dir / f"{genome_id}_{analysis_type}.json"
        with open(cache_file, "w") as f:
            json.dump(results, f, indent=2)

        self.log(f"Cached GapMind results to {cache_file}")

    def _generate_result_id(
        self, genome_id: str, analysis_type: str, pathway_name: str
    ) -> str:
        """
        Generate unique result ID.

        Args:
            genome_id: Genome ID
            analysis_type: Analysis type
            pathway_name: Pathway name

        Returns:
            Unique result ID
        """
        content = f"{genome_id}_{analysis_type}_{pathway_name}"
        hash_suffix = hashlib.md5(content.encode()).hexdigest()[:8]
        return f"gapmind_{genome_id}_{analysis_type}_{hash_suffix}"
