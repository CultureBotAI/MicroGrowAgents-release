"""
Analogy and Counterfactual Reasoning Agent.

Uses graph embeddings for analogical reasoning, similarity search,
and counterfactual analysis for media formulation.

Query Types:
1. analogy: Direct analogy (A:B :: C:X)
2. similar: Multi-dimensional similarity search
3. transfer: Functional knowledge transfer between organisms
4. counterfactual: Substitution analysis

Examples:
    >>> agent = AnalogyReasoningAgent()
    >>> # Find what EDTA chelates based on citric acid:iron relationship
    >>> result = agent.run(
    ...     "analogy",
    ...     source_pair=("CHEBI:16738", "CHEBI:29033"),  # citric:iron
    ...     query_a="CHEBI:42191",  # EDTA
    ...     top_k=5
    ... )
    >>> # Find compounds similar to glucose
    >>> result = agent.run(
    ...     "similar",
    ...     query_node="CHEBI:17234",  # glucose
    ...     dimensions=["embedding"],
    ...     top_k=10
    ... )
"""

from __future__ import annotations
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import duckdb
import numpy as np

from microgrowagents.agents.base_agent import BaseAgent
from microgrowagents.utils.embedding_index import EmbeddingIndex
from microgrowagents.utils.analogy_algorithms import (
    compute_direct_analogy,
    multi_dimensional_similarity
)


class AnalogyReasoningAgent(BaseAgent):
    """
    Analogy and Counterfactual Reasoning Agent.

    Combines graph embeddings with knowledge graph relationships for:
    - Analogical reasoning (A:B :: C:X pattern matching)
    - Multi-dimensional similarity (embedding + chemical + metabolic)
    - Functional transfer (cross-organism knowledge transfer)
    - Counterfactual analysis (substitution impact prediction)

    Architecture:
    - EmbeddingIndex: Fast similarity search using graph embeddings
    - Analogy Algorithms: Vector arithmetic and multi-dimensional scoring
    - KG Integration: Optional integration with KGReasoningAgent for validation
    - Lazy loading: Components loaded only when needed

    Performance:
    - Similarity search: 8-20ms for 200K nodes
    - Analogy computation: 10-30ms
    - Batch queries: Linear scaling with slight cache benefits
    """

    def __init__(
        self,
        db_path: Optional[Path] = None,
        embedding_path: Optional[Path] = None,
        enable_provenance: bool = True,
        lazy_load_kg: bool = True
    ):
        """
        Initialize Analogy Reasoning Agent.

        Args:
            db_path: Path to DuckDB database (optional)
            embedding_path: Path to embedding .npz file (default: combined ingredients)
            enable_provenance: Enable provenance tracking
            lazy_load_kg: If True, load KG agent only when needed (default: True)
        """
        super().__init__(db_path, enable_provenance)

        # Set default embedding path if not provided
        if embedding_path is None:
            embedding_path = Path("data/cache/embeddings/combined_ingredients.npz")

        self.embedding_path = embedding_path
        self.lazy_load_kg = lazy_load_kg

        # Load embedding index
        self.embedding_index = EmbeddingIndex(embedding_path=self.embedding_path)
        self.embedding_index.load_filtered_embeddings()

        provenance = self.embedding_index.source_provenance or {}
        self.log(
            f"Loaded {len(self.embedding_index):,} embeddings from {embedding_path.name} "
            f"(source={provenance.get('source_file') or 'unknown'}, "
            f"source_sha256={provenance.get('source_sha256') or 'unknown'}, "
            f"cache_pin_sha256={provenance.get('cache_pin_sha256') or 'none'}, "
            f"provenance={provenance.get('status', 'unknown')})"
        )

        # Lazy-loaded components
        self.kg_agent = None
        self.metabolic_agent = None
        self._db_conn: "duckdb.DuckDBPyConnection | None" = None

    def _get_db_connection(self) -> Optional[duckdb.DuckDBPyConnection]:
        """Get database connection (lazy)."""
        if self._db_conn is None and self.db_path.exists():
            self._db_conn = duckdb.connect(str(self.db_path), read_only=True)
        return self._db_conn

    def _get_kg_agent(self):
        """Get KG reasoning agent (lazy)."""
        if self.kg_agent is None and not self.lazy_load_kg:
            try:
                from microgrowagents.agents.kg_reasoning_agent import KGReasoningAgent
                self.kg_agent = KGReasoningAgent(
                    db_path=self.db_path,
                    lazy_load_graph=True
                )
            except Exception as e:
                self.log(f"KG agent not available: {e}", level="WARNING")
        return self.kg_agent

    def run(self, query: str, **kwargs) -> Dict[str, Any]:
        """
        Execute analogy reasoning query.

        Args:
            query: Query type (analogy|similar|transfer|counterfactual)
            **kwargs: Query-specific parameters

        Returns:
            Dictionary with:
                - success: Boolean
                - query: Query type
                - data: Results (if successful)
                - error: Error message (if failed)
                - embedding_provenance: Source embedding of the loaded cache
                  (see ``EmbeddingIndex.source_provenance``)
        """
        # Which source embedding built the cache this query reads (#1145). Recorded in
        # the live provenance session and returned with every result, success or not.
        embedding_provenance = self.embedding_index.source_provenance
        if self.enable_provenance and self._tracker:
            self._tracker.record_event(
                "input", "embedding_index_source", dict(embedding_provenance or {})
            )

        try:
            # Route to appropriate handler
            if query.lower() in ["analogy", "analogy_reasoning"]:
                data = self._handle_direct_analogy(**kwargs)
            elif query.lower() in ["similar", "similarity", "find_similar"]:
                data = self._handle_similarity_search(**kwargs)
            elif query.lower() in ["transfer", "functional_transfer"]:
                data = self._handle_functional_transfer(**kwargs)
            elif query.lower() in ["counterfactual", "substitution"]:
                data = self._handle_counterfactual(**kwargs)
            else:
                raise ValueError(
                    f"Unknown query type: {query}. "
                    f"Supported: analogy, similar, transfer, counterfactual"
                )

            return {
                "success": True,
                "query": query,
                "data": data,
                "embedding_provenance": embedding_provenance,
            }

        except Exception as e:
            self.log(f"Error in {query} query: {e}", level="ERROR")
            return {
                "success": False,
                "query": query,
                "error": str(e),
                "embedding_provenance": embedding_provenance,
            }

    def _handle_direct_analogy(
        self,
        source_pair: Tuple[str, str],
        query_a: str,
        top_k: int = 10,
        filter_types: Optional[List[str]] = None,
        score_with_kg: bool = False
    ) -> Dict[str, Any]:
        """
        Handle direct analogy query (A:B :: C:X).

        Args:
            source_pair: (A, B) tuple defining source relationship
            query_a: Query node C
            top_k: Number of results
            filter_types: Optional node type filter
            score_with_kg: Whether to enhance scoring with KG relationships

        Returns:
            Dictionary with candidates and metadata
        """
        source_a, source_b = source_pair

        self.log(f"Computing analogy: {source_a}:{source_b} :: {query_a}:?")

        # Compute direct analogy using vector arithmetic
        results = compute_direct_analogy(
            self.embedding_index,
            source_a=source_a,
            source_b=source_b,
            query_a=query_a,
            top_k=top_k,
            filter_types=filter_types
        )

        # Transform results to consistent format (score -> scores)
        for result in results:
            if "score" in result and "scores" not in result:
                result["scores"] = {
                    "embedding": result["score"],
                    "final": result["score"]
                }

        # Optionally enhance with KG scoring
        if score_with_kg and self._get_kg_agent():
            results = self._enhance_with_kg_scores(results, query_a)

        return {
            "candidates": results,
            "source_pair": source_pair,
            "query_a": query_a,
            "top_k": top_k,
            "method": "vector_arithmetic"
        }

    def _handle_similarity_search(
        self,
        query_node: str,
        dimensions: List[str] = ["embedding"],
        weights: Optional[Dict[str, float]] = None,
        top_k: int = 10,
        filter_types: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Handle similarity search query.

        Args:
            query_node: Node to find similar nodes for
            dimensions: Similarity dimensions to use
            weights: Optional weights for each dimension
            top_k: Number of results
            filter_types: Optional node type filter

        Returns:
            Dictionary with candidates and metadata
        """
        self.log(f"Finding similar nodes to {query_node}")

        # Get database connection for multi-dimensional similarity
        db_conn = self._get_db_connection()
        kg_agent = self._get_kg_agent()

        # Compute multi-dimensional similarity
        results = multi_dimensional_similarity(
            self.embedding_index,
            query_node=query_node,
            dimensions=dimensions,
            weights=weights,
            top_k=top_k,
            filter_types=filter_types,
            db_conn=db_conn,
            kg_agent=kg_agent
        )

        return {
            "candidates": results,
            "query_node": query_node,
            "dimensions": dimensions,
            "top_k": top_k
        }

    def _handle_functional_transfer(
        self,
        source_organism: str,
        target_organism: str,
        function: str,
        validate_metabolic: bool = False
    ) -> Dict[str, Any]:
        """
        Handle functional knowledge transfer between organisms.

        Args:
            source_organism: Source organism node ID
            target_organism: Target organism node ID
            function: Function description (e.g., "methanol oxidation")
            validate_metabolic: Whether to validate with metabolic data

        Returns:
            Dictionary with transfer results
        """
        self.log(f"Transferring '{function}' from {source_organism} to {target_organism}")

        # Compute organism similarity
        org_results = self.embedding_index.find_similar(
            source_organism,
            top_k=10,
            filter_types=["NCBITaxon:"]
        )

        # Find target organism in results
        organism_similarity = None
        for node_id, score in org_results:
            if node_id == target_organism:
                organism_similarity = float(score)
                break

        if organism_similarity is None:
            # Target not in top similar, compute directly
            source_emb = self.embedding_index.get_node_embedding(source_organism)
            target_emb = self.embedding_index.get_node_embedding(target_organism)

            # Cosine similarity
            source_emb = source_emb / np.linalg.norm(source_emb)
            target_emb = target_emb / np.linalg.norm(target_emb)
            organism_similarity = float(np.dot(source_emb, target_emb))

        return {
            "transferred_components": [],  # Placeholder for future implementation
            "organism_similarity": organism_similarity,
            "source_organism": source_organism,
            "target_organism": target_organism,
            "function": function,
            "method": "embedding_similarity"
        }

    def _handle_counterfactual(
        self,
        original_ingredient: str,
        substitute: str,
        formulation: Dict[str, Any],
        predict_impacts: bool = True
    ) -> Dict[str, Any]:
        """
        Handle counterfactual substitution analysis.

        Args:
            original_ingredient: Original ingredient node ID
            substitute: Substitute ingredient node ID
            formulation: Media formulation context
            predict_impacts: Whether to predict substitution impacts

        Returns:
            Dictionary with substitution analysis
        """
        self.log(f"Analyzing substitution: {original_ingredient} → {substitute}")

        # Compute similarity between original and substitute
        orig_emb = self.embedding_index.get_node_embedding(original_ingredient)
        subst_emb = self.embedding_index.get_node_embedding(substitute)

        # Cosine similarity
        orig_emb = orig_emb / np.linalg.norm(orig_emb)
        subst_emb = subst_emb / np.linalg.norm(subst_emb)
        similarity = float(np.dot(orig_emb, subst_emb))

        result = {
            "similarity": similarity,
            "original_ingredient": original_ingredient,
            "substitute": substitute,
            "formulation": formulation
        }

        # Optionally predict impacts
        if predict_impacts:
            result["predicted_impacts"] = self._predict_substitution_impacts(
                original_ingredient,
                substitute,
                similarity
            )

        return result

    def _predict_substitution_impacts(
        self,
        original: str,
        substitute: str,
        similarity: float
    ) -> Dict[str, Any]:
        """
        Predict impacts of ingredient substitution.

        Args:
            original: Original ingredient
            substitute: Substitute ingredient
            similarity: Embedding similarity score

        Returns:
            Dictionary with impact predictions
        """
        # High similarity = low impact
        # Low similarity = high impact
        impact_score = 1.0 - similarity

        impacts: dict = {
            "overall_impact": impact_score,
            "confidence": similarity,
            "risk_level": "low" if similarity > 0.8 else "medium" if similarity > 0.6 else "high",
            "recommendations": []
        }

        if similarity < 0.6:
            impacts["recommendations"].append(
                "Low similarity - validate experimentally before substitution"
            )
        elif similarity < 0.8:
            impacts["recommendations"].append(
                "Moderate similarity - consider concentration adjustment"
            )
        else:
            impacts["recommendations"].append(
                "High similarity - likely safe substitution"
            )

        return impacts

    def _enhance_with_kg_scores(
        self,
        results: List[Dict[str, Any]],
        query_node: str
    ) -> List[Dict[str, Any]]:
        """
        Enhance analogy results with KG relationship scores.

        Args:
            results: Raw analogy results
            query_node: Query node for KG lookup

        Returns:
            Enhanced results with KG scores
        """
        # Placeholder for KG integration
        # In future: query KG for shared relationships, pathways, etc.
        return results

    def __del__(self):
        """Cleanup database connection."""
        # Construction can fail before ``_db_conn`` is assigned (for example,
        # when the optional embedding file is absent). Destructors must also
        # handle that partially initialized state.
        if getattr(self, "_db_conn", None) is not None:
            try:
                self._db_conn.close()
            except duckdb.Error as error:
                # Destructors cannot safely propagate, but cleanup failure is visible.
                print(f"Warning: failed to close analogy database connection: {error}")
