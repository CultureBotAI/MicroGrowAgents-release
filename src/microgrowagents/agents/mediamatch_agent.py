"""
MediaMatch Agent for medium recommendation.

Uses multiple strategies to recommend growth media:
- MediaDive database queries (3,317 media formulations)
- Phylogeny-based matching (GROWREC-style collaborative filtering)
- KG-Microbe graph-based recommendations
- Cross-validation with FBA predictions

Author: MicroGrowAgents Team
"""

import hashlib
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import duckdb

from microgrowagents.agents.base_agent import BaseAgent

logger = logging.getLogger(__name__)


class MediaMatchAgent(BaseAgent):
    """
    Agent for medium recommendation using multiple strategies.

    Recommends growth media by combining:
    - MediaDive database lookups
    - Phylogenetic similarity matching
    - Knowledge graph reasoning
    - FBA validation

    Example:
        >>> agent = MediaMatchAgent()
        >>> result = agent.recommend_media(
        ...     organism="SAMN31331780",
        ...     top_n=5
        ... )
        >>> result["success"]
        True
    """

    # Recommendation methods
    METHOD_PHYLOGENY = "phylogeny"
    METHOD_KG_MICROBE = "kg_microbe"
    METHOD_COLLABORATIVE = "collaborative"
    METHOD_MEDIADIVE = "mediadive"

    # Confidence levels
    CONFIDENCE_HIGH = "high"
    CONFIDENCE_MEDIUM = "medium"
    CONFIDENCE_LOW = "low"

    def __init__(self, db_path: Optional[Path] = None, cache_dir: Optional[Path] = None):
        """
        Initialize MediaMatch Agent.

        Args:
            db_path: Path to DuckDB database
            cache_dir: Directory for caching MediaDive data
        """
        super().__init__(db_path)
        self.conn: Any = None
        self.cache_dir = cache_dir or Path("data/cache/mediadive")
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _connect(self):
        """Establish writable database connection.

        Write access (read_only=False) is required because _store_recommendation
        INSERTs cached recommendation rows into media_recommendations.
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
        Execute media recommendation query.

        Routes query to appropriate handler based on query type.

        Args:
            query: Query string describing task
            **kwargs: Query-specific parameters

        Returns:
            Dict with success status, data, and metadata
        """
        query_lower = query.lower()

        if "recommend" in query_lower or "suggest" in query_lower:
            organism = kwargs.pop("organism", "")
            return self.recommend_media(organism, **kwargs)
        elif "search" in query_lower and "mediadive" in query_lower:
            return self.search_mediadive(**kwargs)
        elif "phylogen" in query_lower:
            organism = kwargs.pop("organism", "")
            return self.phylogeny_based_match(organism, **kwargs)
        elif "validate" in query_lower:
            organism = kwargs.get("organism", "")
            medium_id = kwargs.get("medium_id", "")
            return self.validate_media(organism, medium_id)
        else:
            return {
                "success": False,
                "error": f"Unknown query type: {query}",
                "query": query,
            }

    # ==================================================================
    # CORE RECOMMENDATION METHODS
    # ==================================================================

    def recommend_media(
        self,
        organism: str,
        top_n: int = 5,
        methods: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        Recommend growth media for organism using multiple methods.

        Args:
            organism: Organism name or genome ID
            top_n: Number of top recommendations to return
            methods: List of methods to use (default: all)

        Returns:
            Dict with ranked media recommendations

        Example:
            >>> agent = MediaMatchAgent()
            >>> result = agent.recommend_media("SAMN31331780", top_n=3)  # doctest: +SKIP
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

            # Default to all methods
            if methods is None:
                methods = [
                    self.METHOD_PHYLOGENY,
                    self.METHOD_KG_MICROBE,
                    self.METHOD_MEDIADIVE,
                ]

            # Collect recommendations from all methods
            all_recommendations = []

            for method in methods:
                if method == self.METHOD_PHYLOGENY:
                    phylo_results = self.phylogeny_based_match(genome_id)
                    if phylo_results["success"]:
                        all_recommendations.extend(phylo_results["data"].get("recommendations", []))

                elif method == self.METHOD_KG_MICROBE:
                    kg_results = self.kg_microbe_recommend(genome_id)
                    if kg_results["success"]:
                        all_recommendations.extend(kg_results["data"].get("recommendations", []))

                elif method == self.METHOD_MEDIADIVE:
                    mediadive_results = self.search_mediadive(organism=organism)
                    if mediadive_results["success"]:
                        all_recommendations.extend(mediadive_results["data"].get("media", []))

            # Rank and deduplicate recommendations
            ranked_recommendations = self._rank_recommendations(all_recommendations, top_n)

            # Store recommendations in database
            self._store_recommendations(genome_id, ranked_recommendations)

            return {
                "success": True,
                "data": {
                    "genome_id": genome_id,
                    "recommendations": ranked_recommendations,
                    "methods_used": methods,
                },
            }

        except Exception as e:
            logger.error(f"Error recommending media: {e}")
            return {
                "success": False,
                "error": str(e),
            }

    def search_mediadive(
        self,
        organism: Optional[str] = None,
        medium_name: Optional[str] = None,
        medium_type: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Search MediaDive database for media compositions.

        Args:
            organism: Organism name (optional filter)
            medium_name: Medium name to search for
            medium_type: Medium type filter (complex, defined, minimal)

        Returns:
            Dict with matching media from MediaDive

        Example:
            >>> agent = MediaMatchAgent()
            >>> result = agent.search_mediadive(medium_name="LB")  # doctest: +SKIP
            >>> result["success"]  # doctest: +SKIP
            True
        """
        try:
            self._connect()

            # Build query
            conditions = []
            params = []

            if medium_name:
                conditions.append("medium_name ILIKE ?")
                params.append(f"%{medium_name}%")

            if medium_type:
                conditions.append("medium_type = ?")
                params.append(medium_type)

            where_clause = " AND ".join(conditions) if conditions else "1=1"

            query = f"""
                SELECT
                    medium_id,
                    medium_name,
                    medium_type,
                    composition,
                    ph_range,
                    temperature_range
                FROM mediadive_media
                WHERE {where_clause}
                LIMIT 20
            """

            results = self.conn.execute(query, params).fetchall()

            media = []
            for row in results:
                media.append({
                    "medium_id": row[0],
                    "medium_name": row[1],
                    "medium_type": row[2],
                    "composition": json.loads(row[3]) if row[3] else {},
                    "ph_range": row[4],
                    "temperature_range": row[5],
                })

            return {
                "success": True,
                "data": {
                    "media": media,
                    "count": len(media),
                },
            }

        except Exception as e:
            logger.error(f"Error searching MediaDive: {e}")
            return {
                "success": False,
                "error": str(e),
            }

    def phylogeny_based_match(
        self,
        organism: str,
        distance_cutoff: float = 0.05,
        min_similar: int = 3,
    ) -> Dict[str, Any]:
        """
        Recommend media based on phylogenetic similarity.

        Uses GROWREC-style collaborative filtering:
        1. Find phylogenetically similar organisms (16S rRNA distance)
        2. Aggregate their successful media
        3. Rank by frequency and phylogenetic closeness

        Args:
            organism: Organism name or genome ID
            distance_cutoff: Maximum phylogenetic distance for similarity
            min_similar: Minimum number of similar organisms required

        Returns:
            Dict with phylogeny-based recommendations

        Example:
            >>> agent = MediaMatchAgent()
            >>> result = agent.phylogeny_based_match("SAMN31331780")  # doctest: +SKIP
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

            self.log(f"Finding phylogenetically similar organisms to {genome_id}")

            # Get organism's taxonomy ID
            ncbitaxon_id = self._get_ncbitaxon_id(genome_id, organism)

            if not ncbitaxon_id:
                return {
                    "success": True,
                    "data": {
                        "genome_id": genome_id,
                        "recommendations": [],
                        "note": "Organism not found in KG taxonomy"
                    }
                }

            # Find taxonomically similar organisms using KG hierarchy
            # Strategy: Find organisms at same genus/family level
            similar_organisms = self._find_similar_organisms_by_taxonomy(
                ncbitaxon_id, max_results=20
            )

            self.log(f"Found {len(similar_organisms)} taxonomically similar organisms")

            # Get media for similar organisms
            media_scores = {}  # medium_id -> (score, count, organisms)

            for similar_org in similar_organisms:
                similar_org_id = similar_org["organism_id"]
                tax_distance = similar_org["distance"]

                # Query media for this organism
                query = """
                    SELECT DISTINCT
                        e.object as medium_name,
                        md.medium_id,
                        md.medium_name as md_name,
                        md.medium_type,
                        md.composition
                    FROM kg_edges e
                    LEFT JOIN mediadive_media md ON e.object = md.medium_name
                    WHERE e.subject = ?
                    AND e.predicate = 'METPO:2000517'
                """

                results = self.conn.execute(query, [similar_org_id]).fetchall()

                for row in results:
                    medium_name = row[0]
                    medium_id = row[1] or medium_name

                    # Score based on taxonomic distance (closer = higher score)
                    # Distance 0 (same genus) = 1.0, Distance 1 (same family) = 0.8, etc.
                    similarity_score = max(0.0, 1.0 - (tax_distance * 0.2))

                    if medium_id not in media_scores:
                        media_scores[medium_id] = {
                            "medium_id": medium_id,
                            "medium_name": row[2] or medium_name,
                            "medium_type": row[3] or "unknown",
                            "composition": row[4],
                            "total_score": 0.0,
                            "count": 0,
                            "organisms": []
                        }

                    media_scores[medium_id]["total_score"] += similarity_score
                    media_scores[medium_id]["count"] += 1
                    media_scores[medium_id]["organisms"].append(similar_org["name"])

            # Convert to recommendations list and rank
            recommendations = []
            for medium_id, data in media_scores.items():
                # Require minimum number of similar organisms
                if data["count"] >= min_similar:
                    avg_score = data["total_score"] / data["count"]

                    rec = {
                        "medium_id": medium_id,
                        "medium_name": data["medium_name"],
                        "source": "Phylogeny (Taxonomy-based)",
                        "match_score": round(avg_score, 3),
                        "method": self.METHOD_PHYLOGENY,
                        "medium_type": data["medium_type"],
                        "composition": json.loads(data["composition"]) if data["composition"] else {},
                        "num_similar_organisms": data["count"],
                        "similar_organisms": data["organisms"][:5],  # Top 5
                        "rationale": f"Used by {data['count']} taxonomically similar organisms"
                    }
                    recommendations.append(rec)

            # Sort by match score
            recommendations.sort(key=lambda x: x["match_score"], reverse=True)

            # Store recommendations
            if recommendations:
                self._store_recommendations(organism, recommendations)

            self.log(f"Generated {len(recommendations)} phylogeny-based recommendations")

            return {
                "success": True,
                "data": {
                    "genome_id": genome_id,
                    "recommendations": recommendations,
                    "method": self.METHOD_PHYLOGENY,
                },
            }

        except Exception as e:
            logger.error(f"Error in phylogeny-based matching: {e}")
            return {
                "success": False,
                "error": str(e),
            }

    def kg_microbe_recommend(
        self,
        organism: str,
        traits: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Recommend media using KG-Microbe graph reasoning.

        Uses knowledge graph to find:
        - Related organisms with known media
        - Metabolic traits requiring specific nutrients
        - Literature-supported media formulations

        Args:
            organism: Organism name or genome ID
            traits: Optional organism traits (habitat, metabolism, etc.)

        Returns:
            Dict with KG-based recommendations

        Example:
            >>> agent = MediaMatchAgent()
            >>> result = agent.kg_microbe_recommend("SAMN31331780")  # doctest: +SKIP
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

            self.log(f"Querying KG-Microbe for media recommendations for {genome_id}")

            # Get organism's NCBITaxon ID for KG lookup
            ncbitaxon_id = self._get_ncbitaxon_id(genome_id, organism)

            if not ncbitaxon_id:
                self.log(f"No NCBITaxon ID found for {organism}", level="warning")
                return {
                    "success": True,
                    "data": {
                        "genome_id": genome_id,
                        "recommendations": [],
                        "method": self.METHOD_KG_MICROBE,
                        "note": "Organism not found in KG-Microbe"
                    },
                }

            # Query KG for growth medium associations (METPO:2000517)
            query = """
                SELECT DISTINCT
                    e.object as kg_medium_name,
                    md.medium_id,
                    md.medium_name,
                    md.medium_type,
                    md.composition,
                    md.ph_range,
                    md.temperature_range,
                    md.source_url
                FROM kg_edges e
                LEFT JOIN mediadive_media md ON e.object = md.medium_name
                WHERE e.subject = ?
                AND e.predicate = 'METPO:2000517'
                ORDER BY md.medium_id DESC
            """

            results = self.conn.execute(query, [ncbitaxon_id]).fetchall()

            self.log(f"Found {len(results)} media associations in KG-Microbe")

            # Format recommendations
            recommendations = []
            for row in results:
                kg_medium_name = row[0]
                medium_id = row[1]
                medium_name = row[2]
                medium_type = row[3]
                composition = row[4]
                ph_range = row[5]
                temperature_range = row[6]
                source_url = row[7]

                rec = {
                    "medium_id": medium_id or kg_medium_name,
                    "medium_name": medium_name or kg_medium_name,
                    "source": "KG-Microbe" if medium_id else "KG-Microbe (unmapped)",
                    "match_score": 0.9 if medium_id else 0.6,  # Higher for mapped to mediadive_media
                    "method": self.METHOD_KG_MICROBE,
                    "medium_type": medium_type or "unknown",
                    "composition": json.loads(composition) if composition else {},
                    "ph_range": ph_range,
                    "temperature_range": temperature_range,
                    "source_url": source_url or "KG-Microbe",
                    "rationale": "Direct association in KG-Microbe (METPO:2000517)"
                }
                recommendations.append(rec)

            # Store recommendations
            if recommendations:
                self._store_recommendations(organism, recommendations)

            return {
                "success": True,
                "data": {
                    "genome_id": genome_id,
                    "ncbitaxon_id": ncbitaxon_id,
                    "recommendations": recommendations,
                    "count": len(recommendations),
                    "method": self.METHOD_KG_MICROBE,
                },
            }

        except Exception as e:
            logger.error(f"Error in KG-Microbe recommendation: {e}")
            return {
                "success": False,
                "error": str(e),
            }

    def validate_media(
        self,
        organism: str,
        medium_id: str,
    ) -> Dict[str, Any]:
        """
        Validate recommended medium using FBA.

        Cross-validates medium recommendation by:
        1. Loading metabolic model (via GEMsemblerAgent)
        2. Running FBA with recommended medium
        3. Checking growth feasibility

        Args:
            organism: Organism name or genome ID
            medium_id: Medium ID to validate

        Returns:
            Dict with validation results

        Example:
            >>> agent = MediaMatchAgent()
            >>> result = agent.validate_media("SAMN31331780", "LB")  # doctest: +SKIP
            >>> result["success"]  # doctest: +SKIP
            True
        """
        try:
            # Placeholder: FBA validation requires GEMsemblerAgent integration
            self.log(f"Validating medium {medium_id} for {organism} (PLACEHOLDER)")

            return {
                "success": True,
                "data": {
                    "medium_id": medium_id,
                    "growth_feasible": None,
                    "growth_rate": None,
                },
                "note": "FBA validation requires GEMsemblerAgent integration",
            }

        except Exception as e:
            logger.error(f"Error validating media: {e}")
            return {
                "success": False,
                "error": str(e),
            }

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

    def _get_ncbitaxon_id(self, genome_id: str, organism: str) -> Optional[str]:
        """
        Get NCBITaxon ID for organism from genome_metadata or kg_nodes.

        Args:
            genome_id: Genome ID
            organism: Organism name

        Returns:
            NCBITaxon ID (organism_id) if found, None otherwise
        """
        # Try genome_metadata first (organism_id contains NCBITaxon ID)
        query = """
            SELECT organism_id
            FROM genome_metadata
            WHERE genome_id = ? AND organism_id IS NOT NULL
            LIMIT 1
        """
        result = self.conn.execute(query, [genome_id]).fetchone()

        if result and result[0]:
            return result[0]

        # Try kg_nodes by organism name
        query = """
            SELECT id
            FROM kg_nodes
            WHERE name ILIKE ?
            AND category = 'biolink:OrganismTaxon'
            LIMIT 1
        """
        result = self.conn.execute(query, [f"%{organism}%"]).fetchone()

        return result[0] if result else None

    def _find_similar_organisms_by_taxonomy(
        self,
        taxon_id: str,
        max_results: int = 20
    ) -> List[Dict[str, Any]]:
        """
        Find taxonomically similar organisms using KG hierarchy.

        Uses taxonomy relationships to find organisms at same genus/family level.

        Args:
            taxon_id: NCBITaxon ID
            max_results: Maximum number of similar organisms to return

        Returns:
            List of similar organisms with taxonomic distance
        """
        similar = []

        # Strategy 1: Find organisms with shared parent (same genus)
        query = """
            SELECT DISTINCT
                child.id as organism_id,
                child.name as organism_name,
                0 as distance
            FROM kg_edges e1
            JOIN kg_edges e2 ON e1.object = e2.object
            JOIN kg_nodes child ON e2.subject = child.id
            WHERE e1.subject = ?
            AND e1.predicate IN ('biolink:subclass_of', 'rdfs:subClassOf')
            AND e2.predicate IN ('biolink:subclass_of', 'rdfs:subClassOf')
            AND e2.subject != ?
            AND child.category = 'biolink:OrganismTaxon'
            LIMIT ?
        """

        try:
            results = self.conn.execute(query, [taxon_id, taxon_id, max_results]).fetchall()

            for row in results:
                similar.append({
                    "organism_id": row[0],
                    "name": row[1],
                    "distance": row[2],
                    "relationship": "same genus"
                })

        except Exception as e:
            self.log(f"Error finding genus-level similar organisms: {e}", level="warning")

        # Strategy 2: If not enough, find organisms at family level
        if len(similar) < max_results:
            query = """
                SELECT DISTINCT
                    child.id as organism_id,
                    child.name as organism_name,
                    1 as distance
                FROM kg_edges e1
                JOIN kg_edges e2 ON e1.object = e2.object
                JOIN kg_edges e3 ON e2.object = e3.object
                JOIN kg_nodes child ON e3.subject = child.id
                WHERE e1.subject = ?
                AND e1.predicate IN ('biolink:subclass_of', 'rdfs:subClassOf')
                AND e2.predicate IN ('biolink:subclass_of', 'rdfs:subClassOf')
                AND e3.predicate IN ('biolink:subclass_of', 'rdfs:subClassOf')
                AND e3.subject != ?
                AND child.category = 'biolink:OrganismTaxon'
                LIMIT ?
            """

            try:
                results = self.conn.execute(query, [taxon_id, taxon_id, max_results - len(similar)]).fetchall()

                for row in results:
                    # Avoid duplicates
                    if not any(s["organism_id"] == row[0] for s in similar):
                        similar.append({
                            "organism_id": row[0],
                            "name": row[1],
                            "distance": row[2],
                            "relationship": "same family"
                        })

            except Exception as e:
                self.log(f"Error finding family-level similar organisms: {e}", level="warning")

        return similar[:max_results]

    def _rank_recommendations(
        self, recommendations: List[Dict[str, Any]], top_n: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        Rank and deduplicate recommendations.

        Ranking criteria:
        1. Match score (0-1)
        2. Confidence level
        3. Number of supporting sources

        Args:
            recommendations: List of raw recommendations
            top_n: Number of top recommendations to return

        Returns:
            Ranked list of recommendations
        """
        # Deduplicate by medium_id
        seen = set()
        unique_recommendations = []

        for rec in recommendations:
            medium_id = rec.get("medium_id", "")
            if medium_id and medium_id not in seen:
                seen.add(medium_id)
                unique_recommendations.append(rec)

        # Sort by match score (descending)
        sorted_recommendations = sorted(
            unique_recommendations,
            key=lambda x: x.get("match_score", 0.0),
            reverse=True,
        )

        # Return top N
        return sorted_recommendations[:top_n]

    def _store_recommendations(
        self, genome_id: str, recommendations: List[Dict[str, Any]]
    ) -> None:
        """Store recommendations in database."""
        for rec in recommendations:
            recommendation_id = self._generate_recommendation_id(
                genome_id, rec.get("medium_id", "")
            )

            insert_sql = """
                INSERT INTO media_recommendations (
                    recommendation_id, genome_id, medium_id,
                    recommendation_method, match_score, confidence,
                    rationale, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (recommendation_id) DO UPDATE SET
                    match_score = EXCLUDED.match_score,
                    confidence = EXCLUDED.confidence,
                    rationale = EXCLUDED.rationale,
                    created_at = EXCLUDED.created_at
            """

            self.conn.execute(
                insert_sql,
                [
                    recommendation_id,
                    genome_id,
                    rec.get("medium_id", ""),
                    rec.get("method", self.METHOD_MEDIADIVE),
                    rec.get("match_score", 0.0),
                    rec.get("confidence", self.CONFIDENCE_MEDIUM),
                    rec.get("rationale", ""),
                    datetime.now(),
                ],
            )

        self.log(f"Stored {len(recommendations)} recommendations for {genome_id}")

    def _generate_recommendation_id(self, genome_id: str, medium_id: str) -> str:
        """Generate unique recommendation ID."""
        content = f"{genome_id}_{medium_id}"
        hash_suffix = hashlib.md5(content.encode()).hexdigest()[:8]
        return f"rec_{genome_id}_{hash_suffix}"
