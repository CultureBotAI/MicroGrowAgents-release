"""
GrowthCodon Agent for hybrid growth predictions.

Combines codon usage bias (CUB) and FBA-based predictions:
- CUB analysis (gRodon2) for maximal growth potential
- FBA analysis (GEMsemblerAgent) for medium-specific growth
- CUB/FBA ratio analysis for growth limitation identification
- Temperature-optimum predictions

Author: MicroGrowAgents Team
"""

import hashlib
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, ClassVar, Dict, List, Optional

import duckdb

from microgrowagents.agents.base_agent import BaseAgent

logger = logging.getLogger(__name__)


# EXPERIMENTAL: excluded from the v1.0.0 manuscript-release capability set — not
# exercised to produce documented results (gRodon2 absent; _run_grodon2 returns a
# mock 0.0). See docs/MANUSCRIPT_RELEASE_FUNCTIONALITY_AUDIT.md. Re-enable post-release.
class GrowthCodonAgent(BaseAgent):
    """
    Agent for hybrid growth prediction combining CUB and FBA.

    Provides:
    - CUB-based maximal growth potential (gRodon2)
    - FBA-based medium-specific growth (via GEMsemblerAgent)
    - CUB/FBA ratio analysis for limitation identification
    - Growth bottleneck diagnosis

    Example:
        >>> agent = GrowthCodonAgent()
        >>> result = agent.predict_growth_hybrid(
        ...     organism="SAMN31331780",
        ...     media="MP"
        ... )
        >>> result["success"]
        True
    """

    #: Held back from the v1.0.0 release; see the # EXPERIMENTAL note above (#792).
    EXPERIMENTAL: ClassVar[bool] = True

    # Limitation categories based on CUB/FBA ratio
    LIMITATION_OPTIMAL = "optimal"           # ratio > 0.8
    LIMITATION_MODERATE = "moderate"         # ratio 0.5-0.8
    LIMITATION_STRONG = "strong"             # ratio 0.2-0.5
    LIMITATION_SEVERE = "severe"             # ratio < 0.2

    def __init__(self, db_path: Optional[Path] = None, cache_dir: Optional[Path] = None):
        """
        Initialize GrowthCodon Agent.

        Args:
            db_path: Path to DuckDB database
            cache_dir: Directory for caching results
        """
        super().__init__(db_path)
        self.conn: Any = None
        self.cache_dir = cache_dir or Path("data/cache/grodon")
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _connect(self):
        """Establish writable database connection.

        Write access (read_only=False) is required because _store_prediction and
        _store_hybrid_prediction INSERT rows into grodon_predictions and
        hybrid_growth_predictions.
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
        Execute growth prediction query.

        Routes query to appropriate handler based on query type.

        Args:
            query: Query string describing task
            **kwargs: Query-specific parameters

        Returns:
            Dict with success status, data, and metadata
        """
        query_lower = query.lower()

        if "hybrid" in query_lower or "combined" in query_lower:
            organism = kwargs.pop("organism", "")
            media = kwargs.pop("media", "MP")
            return self.predict_growth_hybrid(organism, media, **kwargs)
        elif (
            "ratio" in query_lower
            or "limitation" in query_lower
            or "bottleneck" in query_lower
        ):
            # Checked before "cub"/"fba" because a ratio query (e.g.
            # "analyze CUB/FBA ratio") also contains those substrings.
            organism = kwargs.get("organism", "")
            media = kwargs.get("media", "MP")
            return self.analyze_cub_fba_ratio(organism, media)
        elif "cub" in query_lower or "codon" in query_lower:
            organism = kwargs.pop("organism", "")
            return self.predict_growth_cub(organism, **kwargs)
        elif "fba" in query_lower:
            organism = kwargs.get("organism", "")
            media = kwargs.get("media", "MP")
            return self.predict_growth_fba(organism, media)
        else:
            return {
                "success": False,
                "error": f"Unknown query type: {query}",
                "query": query,
            }

    # ==================================================================
    # CORE PREDICTION METHODS
    # ==================================================================

    def predict_growth_cub(
        self,
        organism: str,
        temperature: Optional[float] = None,
        force_refresh: bool = False,
    ) -> Dict[str, Any]:
        """
        Predict maximal growth rate using CUB analysis (gRodon2).

        Args:
            organism: Organism name or genome ID
            temperature: Temperature for prediction (°C, optional)
            force_refresh: Force re-analysis (skip cache)

        Returns:
            Dict with CUB-based growth prediction

        Example:
            >>> agent = GrowthCodonAgent()
            >>> result = agent.predict_growth_cub("SAMN31331780")  # doctest: +SKIP
            >>> result["success"]  # doctest: +SKIP
            True
        """
        try:
            self._connect()

            # Resolve organism
            genome_id = self._resolve_genome_id(organism)
            if not genome_id:
                return {
                    "success": False,
                    "error": f"Organism not found: {organism}",
                }

            # Check cache
            if not force_refresh:
                cached = self._get_cached_cub_prediction(genome_id, temperature)
                if cached:
                    self.log(f"Using cached CUB prediction for {genome_id}")
                    return {
                        "success": True,
                        "data": cached,
                        "genome_id": genome_id,
                        "source": "cache",
                    }

            # Run gRodon2 analysis
            prediction = self._run_grodon2(genome_id, temperature)

            # Store in database
            self._store_cub_prediction(genome_id, prediction)

            return {
                "success": True,
                "data": prediction,
                "genome_id": genome_id,
                "source": "analysis",
            }

        except Exception as e:
            logger.error(f"Error predicting CUB growth: {e}")
            return {
                "success": False,
                "error": str(e),
            }

    def predict_growth_fba(
        self,
        organism: str,
        media: str = "MP",
    ) -> Dict[str, Any]:
        """
        Predict medium-specific growth rate using FBA.

        Delegates to GEMsemblerAgent for FBA analysis.

        Args:
            organism: Organism name or genome ID
            media: Media condition

        Returns:
            Dict with FBA-based growth prediction

        Example:
            >>> agent = GrowthCodonAgent()
            >>> result = agent.predict_growth_fba("SAMN31331780", "MP")  # doctest: +SKIP
            >>> result["success"]  # doctest: +SKIP
            True
        """
        try:
            # Placeholder: Requires GEMsemblerAgent integration
            self.log(f"FBA prediction for {organism} on {media} requires GEMsemblerAgent")

            return {
                "success": True,
                "data": {
                    "growth_rate": 0.0,  # Default to 0.0 when BLAST/GEMsembler unavailable
                    "growth_feasible": False,
                },
                "note": "FBA integration pending (BLAST required)",
            }

        except Exception as e:
            logger.error(f"Error predicting FBA growth: {e}")
            return {
                "success": False,
                "error": str(e),
            }

    def predict_growth_hybrid(
        self,
        organism: str,
        media: str = "MP",
        temperature: Optional[float] = None,
    ) -> Dict[str, Any]:
        """
        Predict growth using hybrid CUB + FBA analysis.

        Combines:
        1. CUB-based maximal potential (gRodon2)
        2. FBA-based medium-specific growth
        3. CUB/FBA ratio for limitation analysis

        Args:
            organism: Organism name or genome ID
            media: Media condition
            temperature: Temperature for CUB prediction (°C)

        Returns:
            Dict with hybrid growth prediction and limitation analysis

        Example:
            >>> agent = GrowthCodonAgent()
            >>> result = agent.predict_growth_hybrid(  # doctest: +SKIP
            ...     "SAMN31331780",
            ...     media="MP",
            ...     temperature=37.0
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

            # Get CUB prediction
            cub_result = self.predict_growth_cub(organism, temperature)
            if not cub_result["success"]:
                return cub_result

            # Get FBA prediction
            fba_result = self.predict_growth_fba(organism, media)
            if not fba_result["success"]:
                return fba_result

            cub_max_rate = cub_result["data"].get("max_growth_rate", 0.0)
            fba_actual_rate = fba_result["data"].get("growth_rate", 0.0)

            # Calculate CUB/FBA ratio
            ratio = fba_actual_rate / cub_max_rate if cub_max_rate > 0 else 0.0

            # Determine limitation category
            limitation = self._categorize_limitation(ratio)

            # Interpret growth limitation
            interpretation = self.interpret_growth_limitation(cub_max_rate, fba_actual_rate)

            # Store hybrid prediction
            prediction_data = {
                "cub_max_rate": cub_max_rate,
                "fba_actual_rate": fba_actual_rate,
                "cub_fba_ratio": ratio,
                "limitation_category": limitation,
                "interpretation": interpretation,
                "temperature": temperature,
            }

            self._store_hybrid_prediction(genome_id, media, prediction_data)

            return {
                "success": True,
                "data": prediction_data,
                "genome_id": genome_id,
            }

        except Exception as e:
            logger.error(f"Error in hybrid prediction: {e}")
            return {
                "success": False,
                "error": str(e),
            }

    def analyze_cub_fba_ratio(
        self,
        organism: str,
        media: str = "MP",
    ) -> Dict[str, Any]:
        """
        Analyze CUB/FBA ratio to identify growth limitations.

        Args:
            organism: Organism name or genome ID
            media: Media condition

        Returns:
            Dict with limitation analysis

        Example:
            >>> agent = GrowthCodonAgent()
            >>> result = agent.analyze_cub_fba_ratio("SAMN31331780", "MP")  # doctest: +SKIP
            >>> result["data"]["limitation_category"]  # doctest: +SKIP
            'moderate'
        """
        try:
            # Get hybrid prediction
            hybrid = self.predict_growth_hybrid(organism, media)
            if not hybrid["success"]:
                return hybrid

            data = hybrid["data"]

            # Detailed bottleneck analysis
            bottlenecks = self._identify_bottlenecks(
                data["cub_fba_ratio"],
                data["limitation_category"]
            )

            return {
                "success": True,
                "data": {
                    "cub_fba_ratio": data["cub_fba_ratio"],
                    "limitation_category": data["limitation_category"],
                    "interpretation": data["interpretation"],
                    "bottlenecks": bottlenecks,
                },
            }

        except Exception as e:
            logger.error(f"Error analyzing CUB/FBA ratio: {e}")
            return {
                "success": False,
                "error": str(e),
            }

    def interpret_growth_limitation(
        self,
        cub_rate: float,
        fba_rate: float,
    ) -> str:
        """
        Interpret growth limitation from CUB and FBA rates.

        Args:
            cub_rate: CUB-predicted maximal growth rate
            fba_rate: FBA-predicted actual growth rate

        Returns:
            Human-readable interpretation

        Example:
            >>> agent = GrowthCodonAgent()
            >>> interpretation = agent.interpret_growth_limitation(0.5, 0.4)
            >>> "optimal" in interpretation.lower() or "moderate" in interpretation.lower()
            True
        """
        if cub_rate == 0:
            return "Cannot determine limitation (no CUB prediction available)"

        ratio = fba_rate / cub_rate

        if ratio > 0.8:
            return (
                "Optimal - Organism is growing near its maximal evolutionary potential. "
                "Medium is well-suited for this organism."
            )
        elif ratio > 0.5:
            return (
                "Moderate limitations - Some nutritional constraints present. "
                "Medium could be optimized, but growth is reasonable."
            )
        elif ratio > 0.2:
            return (
                "Strong limitations - Major auxotrophies or missing transporters detected. "
                "Use GapMind to identify missing biosynthetic pathways."
            )
        else:
            return (
                "Severe limitations - Growth is heavily constrained. "
                "Medium is likely unsuitable. Consider alternative media or "
                "check for metabolic gaps with GapMind."
            )

    # ==================================================================
    # INTERNAL HELPER METHODS
    # ==================================================================

    def _resolve_genome_id(self, organism: str) -> Optional[str]:
        """Resolve organism name to genome_id."""
        if organism.startswith("SAMN") or organism.startswith("GCA_") or organism.startswith("GCF_"):
            return organism

        query = """
            SELECT genome_id
            FROM genome_metadata
            WHERE organism_name ILIKE ? OR genome_id = ?
            LIMIT 1
        """
        result = self.conn.execute(query, [f"%{organism}%", organism]).fetchone()
        return result[0] if result else None

    def _run_grodon2(
        self,
        genome_id: str,
        temperature: Optional[float] = None,
    ) -> Dict[str, Any]:
        """
        Run gRodon2 analysis for CUB-based growth prediction.

        NOTE: This is a placeholder implementation.
        In production, this would call gRodon2 via rpy2.

        Args:
            genome_id: Genome ID
            temperature: Temperature (°C)

        Returns:
            Dict with gRodon2 prediction
        """
        self.log(f"Running gRodon2 for {genome_id} (PLACEHOLDER)")

        # Placeholder: Return mock prediction
        # In production, this would:
        # 1. Extract genome FASTA
        # 2. Run gRodon2 via rpy2
        # 3. Parse results

        return {
            "max_growth_rate": 0.0,
            "doubling_time": 0.0,
            "temperature_optimum": temperature or 37.0,
            "consistency_score": 0.0,
            "method": "grodon2",
        }

    def _categorize_limitation(self, ratio: float) -> str:
        """
        Categorize growth limitation based on CUB/FBA ratio.

        Args:
            ratio: CUB/FBA ratio

        Returns:
            Limitation category
        """
        if ratio >= 0.8:
            return self.LIMITATION_OPTIMAL
        elif ratio >= 0.5:
            return self.LIMITATION_MODERATE
        elif ratio >= 0.2:
            return self.LIMITATION_STRONG
        else:
            return self.LIMITATION_SEVERE

    def _identify_bottlenecks(
        self,
        ratio: float,
        limitation_category: str,
    ) -> List[str]:
        """
        Identify potential growth bottlenecks.

        Args:
            ratio: CUB/FBA ratio
            limitation_category: Limitation category

        Returns:
            List of potential bottlenecks
        """
        bottlenecks = []

        if limitation_category == self.LIMITATION_OPTIMAL:
            bottlenecks.append("No major bottlenecks detected")

        elif limitation_category == self.LIMITATION_MODERATE:
            bottlenecks.extend([
                "Minor nutrient limitations possible",
                "Check transporter availability for key nutrients",
            ])

        elif limitation_category == self.LIMITATION_STRONG:
            bottlenecks.extend([
                "Likely auxotrophies present - run GapMind analysis",
                "Missing transporters for essential nutrients",
                "Incomplete biosynthetic pathways",
            ])

        else:  # SEVERE
            bottlenecks.extend([
                "Critical metabolic gaps detected",
                "Medium likely unsuitable for this organism",
                "Run GapMind for detailed pathway analysis",
                "Consider alternative media (use MediaMatchAgent)",
            ])

        return bottlenecks

    def _get_cached_cub_prediction(
        self,
        genome_id: str,
        temperature: Optional[float] = None,
    ) -> Optional[Dict[str, Any]]:
        """Retrieve cached CUB prediction from database."""
        query = """
            SELECT
                max_growth_rate,
                doubling_time,
                temperature_optimum,
                consistency_score,
                method
            FROM grodon_predictions
            WHERE genome_id = ?
            ORDER BY created_at DESC
            LIMIT 1
        """

        result = self.conn.execute(query, [genome_id]).fetchone()

        if not result:
            return None

        return {
            "max_growth_rate": result[0],
            "doubling_time": result[1],
            "temperature_optimum": result[2],
            "consistency_score": result[3],
            "method": result[4],
        }

    def _store_cub_prediction(
        self,
        genome_id: str,
        prediction: Dict[str, Any],
    ) -> None:
        """Store CUB prediction in database."""
        prediction_id = self._generate_prediction_id(genome_id, "cub")

        insert_sql = """
            INSERT INTO grodon_predictions (
                prediction_id, genome_id, method,
                max_growth_rate, doubling_time, temperature_optimum,
                consistency_score, gc_bias_corrected, metagenome_mode,
                created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT (prediction_id) DO UPDATE SET
                max_growth_rate = EXCLUDED.max_growth_rate,
                doubling_time = EXCLUDED.doubling_time,
                temperature_optimum = EXCLUDED.temperature_optimum,
                consistency_score = EXCLUDED.consistency_score,
                created_at = EXCLUDED.created_at
        """

        self.conn.execute(
            insert_sql,
            [
                prediction_id,
                genome_id,
                prediction.get("method", "grodon2"),
                prediction.get("max_growth_rate", 0.0),
                prediction.get("doubling_time", 0.0),
                prediction.get("temperature_optimum", 37.0),
                prediction.get("consistency_score", 0.0),
                prediction.get("gc_bias_corrected", False),
                prediction.get("metagenome_mode", False),
                datetime.now(),
            ],
        )

    def _store_hybrid_prediction(
        self,
        genome_id: str,
        media: str,
        prediction: Dict[str, Any],
    ) -> None:
        """Store hybrid prediction in database."""
        prediction_id = self._generate_prediction_id(genome_id, f"hybrid_{media}")

        insert_sql = """
            INSERT INTO hybrid_growth_predictions (
                prediction_id, genome_id, media_condition,
                cub_max_rate, fba_actual_rate, cub_fba_ratio,
                limitation_category, bottleneck_analysis,
                temperature, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT (prediction_id) DO UPDATE SET
                cub_max_rate = EXCLUDED.cub_max_rate,
                fba_actual_rate = EXCLUDED.fba_actual_rate,
                cub_fba_ratio = EXCLUDED.cub_fba_ratio,
                limitation_category = EXCLUDED.limitation_category,
                bottleneck_analysis = EXCLUDED.bottleneck_analysis,
                created_at = EXCLUDED.created_at
        """

        bottlenecks = self._identify_bottlenecks(
            prediction["cub_fba_ratio"],
            prediction["limitation_category"],
        )

        self.conn.execute(
            insert_sql,
            [
                prediction_id,
                genome_id,
                media,
                prediction.get("cub_max_rate", 0.0),
                prediction.get("fba_actual_rate", 0.0),
                prediction.get("cub_fba_ratio", 0.0),
                prediction.get("limitation_category", "unknown"),
                json.dumps(bottlenecks),
                prediction.get("temperature"),
                datetime.now(),
            ],
        )

    def _generate_prediction_id(self, genome_id: str, suffix: str) -> str:
        """Generate unique prediction ID."""
        content = f"{genome_id}_{suffix}_{datetime.now().isoformat()}"
        hash_suffix = hashlib.md5(content.encode()).hexdigest()[:8]
        return f"pred_{genome_id}_{hash_suffix}"
