"""
Ingredient Co-occurrence Agent.

Analyzes ingredient co-occurrence patterns using TF-IDF-like scoring to provide
statistical evidence for ingredient recommendations.

TF-IDF Analogy for Media Ingredients:
- TF (Term Frequency): co_occurrence_count / media_with_ingredient_a
- IDF (Inverse Document Frequency): log(total_media / media_containing_both)
- TF-IDF Score: TF * IDF

Higher scores indicate meaningful associations (co-occur frequently but not ubiquitous).

Example:
    Glucose + NH4+ co-occur in 80% of media → HIGH TF, LOW IDF (ubiquitous)
    PQQ + Neodymium co-occur in 5 media → LOWER TF, HIGH IDF (meaningful)

Author: MicroGrowAgents Team
Date: 2026-01-24
"""

import math
from typing import Any, Dict, List, Optional

import pandas as pd

from microgrowagents.agents.base_agent import BaseAgent


class IngredientCooccurrenceAgent(BaseAgent):
    """
    Analyze ingredient co-occurrence patterns using TF-IDF-like scoring.

    Provides statistical evidence for ingredient recommendations by identifying
    meaningful associations between ingredients in real media formulations.

    Examples:
        >>> agent = IngredientCooccurrenceAgent()
        >>> # Find top associations for PQQ
        >>> result = agent.find_associations("PQQ", top_n=10)
        >>> print(result["associations"])

        >>> # Validate ingredient pair
        >>> validation = agent.validate_ingredient_pair(
        ...     "PQQ", "neodymium",
        ...     current_formulation={"PQQ": "0.5 μM"}
        ... )
        >>> print(validation["supported"])

        >>> # Analyze complete formulation
        >>> formulation = {"glucose": "10 g/L", "NH4Cl": "1 g/L"}
        >>> analysis = agent.analyze_formulation(formulation)
        >>> print(analysis["formulation_score"])
    """

    def run(self, query: str, **kwargs) -> Dict[str, Any]:
        """
        Execute co-occurrence analysis based on natural language query.

        Args:
            query: Natural language query (e.g., "find associations for PQQ")
            **kwargs: Additional parameters:
                - ingredient: Ingredient name for association analysis
                - ingredients: List of ingredients for matrix computation
                - formulation: Dict of formulation to analyze
                - validate_pair: Tuple of (ingredient_a, ingredient_b)
                - top_n: Number of top results (default: 10)
                - min_tfidf: Minimum TF-IDF threshold (default: 0.1)

        Returns:
            Dict with results based on query type

        Examples:
            >>> agent = IngredientCooccurrenceAgent()
            >>> # Find associations
            >>> result = agent.run("find associations for PQQ", ingredient="PQQ")
            >>> # Validate pair
            >>> result = agent.run(
            ...     "validate PQQ and Nd",
            ...     validate_pair=("PQQ", "neodymium"),
            ...     formulation={"PQQ": "0.5 μM"}
            ... )
        """
        query_lower = query.lower()

        # Determine query type from natural language
        if "associations" in query_lower or "associated" in query_lower:
            # Find associations for an ingredient
            ingredient = kwargs.get("ingredient")
            if not ingredient:
                # Try to extract from query
                import re
                match = re.search(r"for ([a-zA-Z0-9_-]+)", query)
                if match:
                    ingredient = match.group(1)
                else:
                    return {"success": False, "error": "No ingredient specified"}

            return {
                "success": True,
                "data": self.find_associations(
                    ingredient,
                    top_n=kwargs.get("top_n", 10),
                    min_tfidf=kwargs.get("min_tfidf", 0.1)
                )
            }

        elif "validate" in query_lower and "pair" in query_lower or kwargs.get("validate_pair"):
            # Validate ingredient pair
            validate_pair = kwargs.get("validate_pair")
            if not validate_pair or len(validate_pair) != 2:
                return {"success": False, "error": "validate_pair must be tuple of (ingredient_a, ingredient_b)"}

            formulation = kwargs.get("formulation", {})
            return {
                "success": True,
                "data": self.validate_ingredient_pair(
                    validate_pair[0],
                    validate_pair[1],
                    formulation
                )
            }

        elif "analyze" in query_lower and "formulation" in query_lower or kwargs.get("formulation"):
            # Analyze formulation
            formulation = kwargs.get("formulation")
            if not formulation:
                return {"success": False, "error": "No formulation specified"}

            return {
                "success": True,
                "data": self.analyze_formulation(formulation)
            }

        elif "matrix" in query_lower or "co-occurrence" in query_lower:
            # Compute co-occurrence matrix
            ingredients = kwargs.get("ingredients")
            return {
                "success": True,
                "data": self.compute_cooccurrence_matrix(
                    ingredients=ingredients,
                    use_hierarchical=kwargs.get("use_hierarchical", True),
                    min_cooccurrence=kwargs.get("min_cooccurrence", 2)
                ).to_dict("records")
            }

        else:
            return {
                "success": False,
                "error": f"Could not determine query type from: {query}. "
                        "Use keywords: 'associations', 'validate pair', 'analyze formulation', or 'matrix'"
            }

    def compute_cooccurrence_matrix(
        self,
        ingredients: Optional[List[str]] = None,
        use_hierarchical: bool = True,
        min_cooccurrence: int = 2
    ) -> pd.DataFrame:
        """
        Compute pairwise co-occurrence matrix for ingredients.

        Args:
            ingredients: List of ingredient names to analyze (None = all)
            use_hierarchical: Search both direct and via solutions
            min_cooccurrence: Minimum co-occurrence count to include

        Returns:
            DataFrame with columns:
                - ingredient_a: str
                - ingredient_b: str
                - co_occurrence_count: int
                - media_with_a: int (total media containing A)
                - media_with_b: int (total media containing B)
                - total_media: int

        Examples:
            >>> agent = IngredientCooccurrenceAgent()
            >>> matrix = agent.compute_cooccurrence_matrix(
            ...     ingredients=["glucose", "NH4Cl"],
            ...     min_cooccurrence=5
            ... )
            >>> print(matrix.head())
        """
        if not self.validate_database():
            self.log("Database not found", level="ERROR")
            return pd.DataFrame()

        # Build query based on hierarchical or direct search
        if use_hierarchical:
            query = self._build_hierarchical_cooccurrence_query(
                ingredients, min_cooccurrence
            )
        else:
            query = self._build_direct_cooccurrence_query(
                ingredients, min_cooccurrence
            )

        try:
            import duckdb
            conn = duckdb.connect(str(self.db_path), read_only=True)
            result_df = conn.execute(query).fetchdf()
            conn.close()

            self.log(f"Computed co-occurrence matrix: {len(result_df)} pairs")
            return result_df

        except Exception as e:
            self.log(f"Error computing co-occurrence matrix: {e}", level="ERROR")
            return pd.DataFrame()

    def compute_tfidf_scores(
        self,
        cooccurrence_df: pd.DataFrame,
        total_media: int
    ) -> pd.DataFrame:
        """
        Calculate TF-IDF-like scores for ingredient pairs.

        TF (Term Frequency): co_occurrence_count / media_with_a
        IDF (Inverse Document Frequency): log(total_media / co_occurrence_count)
        TF-IDF Score: TF * IDF

        Higher scores = meaningful associations (co-occur frequently but not ubiquitous)

        Args:
            cooccurrence_df: Co-occurrence matrix from compute_cooccurrence_matrix()
            total_media: Total number of media in database

        Returns:
            DataFrame with additional columns:
                - tf_score: float (co_occurrence / media_with_a)
                - idf_score: float (log(total / co_occurrence))
                - tfidf_score: float (tf * idf)
                - significance: str (high/medium/low)

        Examples:
            >>> agent = IngredientCooccurrenceAgent()
            >>> matrix = agent.compute_cooccurrence_matrix()
            >>> tfidf_df = agent.compute_tfidf_scores(matrix, total_media=3317)
            >>> print(tfidf_df[["ingredient_a", "ingredient_b", "tfidf_score"]])
        """
        if len(cooccurrence_df) == 0:
            return pd.DataFrame()

        df = cooccurrence_df.copy()

        # Compute TF: co-occurrence / media containing ingredient A
        df["tf_score"] = df["co_occurrence_count"] / df["media_with_a"]

        # Compute IDF: log(total_media / co-occurrence)
        # Add small epsilon to avoid log(0)
        df["idf_score"] = df["co_occurrence_count"].apply(
            lambda x: math.log(total_media / max(x, 1))
        )

        # Compute TF-IDF
        df["tfidf_score"] = df["tf_score"] * df["idf_score"]

        # Assign significance levels
        df["significance"] = df["tfidf_score"].apply(self._classify_significance)

        return df

    def find_associations(
        self,
        ingredient: str,
        top_n: int = 10,
        min_tfidf: float = 0.1
    ) -> Dict[str, Any]:
        """
        Find top N ingredients associated with a given ingredient.

        Args:
            ingredient: Ingredient name to analyze
            top_n: Number of top associations to return
            min_tfidf: Minimum TF-IDF score threshold

        Returns:
            {
                "ingredient": str,
                "total_media": int,
                "associations": [
                    {
                        "ingredient": str,
                        "co_occurrence": int,
                        "tfidf_score": float,
                        "significance": str,
                        "rationale": str
                    }
                ]
            }

        Examples:
            >>> agent = IngredientCooccurrenceAgent()
            >>> result = agent.find_associations("PQQ", top_n=10)
            >>> for assoc in result["associations"]:
            ...     print(f"{assoc['ingredient']}: {assoc['tfidf_score']:.2f}")
        """
        # Compute co-occurrence matrix for this ingredient
        matrix = self.compute_cooccurrence_matrix(
            ingredients=[ingredient],
            min_cooccurrence=1
        )

        if len(matrix) == 0:
            return {
                "ingredient": ingredient,
                "total_media": 0,
                "associations": []
            }

        # Get total media count
        total_media = matrix["total_media"].iloc[0] if "total_media" in matrix.columns else 3317

        # Compute TF-IDF scores
        tfidf_df = self.compute_tfidf_scores(matrix, total_media)

        # Filter by min_tfidf
        tfidf_df = tfidf_df[tfidf_df["tfidf_score"] >= min_tfidf]

        # Sort by TF-IDF score descending
        tfidf_df = tfidf_df.sort_values("tfidf_score", ascending=False)

        # Take top N
        tfidf_df = tfidf_df.head(top_n)

        # Format associations
        associations = []
        for _, row in tfidf_df.iterrows():
            # Determine which ingredient is the "other" one
            other_ingredient = row["ingredient_b"] if row["ingredient_a"].lower() == ingredient.lower() else row["ingredient_a"]

            associations.append({
                "ingredient": other_ingredient,
                "co_occurrence": int(row["co_occurrence_count"]),
                "tfidf_score": float(row["tfidf_score"]),
                "significance": row["significance"],
                "rationale": self._generate_rationale(row)
            })

        return {
            "ingredient": ingredient,
            "total_media": int(total_media),
            "associations": associations
        }

    def validate_ingredient_pair(
        self,
        ingredient_a: str,
        ingredient_b: str,
        current_formulation: Dict[str, str]
    ) -> Dict[str, Any]:
        """
        Validate whether ingredient B is appropriate given ingredient A is present.

        Used for validation: "If medium has PQQ, should it also have Nd?"

        Args:
            ingredient_a: First ingredient
            ingredient_b: Second ingredient
            current_formulation: Current medium composition

        Returns:
            {
                "supported": bool,
                "co_occurrence": int,
                "tfidf_score": float,
                "evidence": str,
                "confidence": str,
                "media_examples": [list of media IDs with both]
            }

        Examples:
            >>> agent = IngredientCooccurrenceAgent()
            >>> result = agent.validate_ingredient_pair(
            ...     "PQQ", "neodymium",
            ...     current_formulation={"PQQ": "0.5 μM"}
            ... )
            >>> print(result["supported"])
        """
        # Compute co-occurrence for this pair
        matrix = self.compute_cooccurrence_matrix(
            ingredients=[ingredient_a, ingredient_b],
            min_cooccurrence=1
        )

        # Check if pair co-occurs
        if len(matrix) == 0:
            return {
                "supported": False,
                "co_occurrence": 0,
                "tfidf_score": 0.0,
                "evidence": f"No co-occurrence found between {ingredient_a} and {ingredient_b}",
                "confidence": "low",
                "media_examples": []
            }

        # Get co-occurrence row
        row = matrix.iloc[0]
        co_occurrence = int(row["co_occurrence_count"])
        total_media = int(row["total_media"])

        # Compute TF-IDF
        tfidf_df = self.compute_tfidf_scores(matrix, total_media)
        tfidf_score = float(tfidf_df.iloc[0]["tfidf_score"])
        significance = tfidf_df.iloc[0]["significance"]

        # Get media examples
        media_examples = self._get_media_examples(ingredient_a, ingredient_b, limit=5)

        # Determine support
        supported = co_occurrence > 0

        # Generate evidence text
        evidence = (
            f"{ingredient_a} and {ingredient_b} co-occur in {co_occurrence} media "
            f"(TF-IDF: {tfidf_score:.2f}, significance: {significance})"
        )

        # Determine confidence
        if tfidf_score > 0.5:
            confidence = "high"
        elif co_occurrence >= 2:
            confidence = "medium"
        else:
            confidence = "low"

        return {
            "supported": supported,
            "co_occurrence": co_occurrence,
            "tfidf_score": tfidf_score,
            "evidence": evidence,
            "confidence": confidence,
            "media_examples": media_examples
        }

    def analyze_formulation(
        self,
        formulation: Dict[str, str]
    ) -> Dict[str, Any]:
        """
        Analyze a complete formulation for co-occurrence patterns.

        Args:
            formulation: {"glucose": "10 g/L", "NH4Cl": "1 g/L", ...}

        Returns:
            {
                "ingredient_count": int,
                "pairwise_associations": [...],
                "unexpected_combinations": [...],
                "missing_common_pairs": [...],
                "formulation_score": float,
                "recommendations": [str]
            }

        Examples:
            >>> agent = IngredientCooccurrenceAgent()
            >>> formulation = {
            ...     "glucose": "10 g/L",
            ...     "NH4Cl": "1 g/L",
            ...     "K2HPO4": "0.5 g/L"
            ... }
            >>> analysis = agent.analyze_formulation(formulation)
            >>> print(analysis["formulation_score"])
        """
        ingredients = list(formulation.keys())
        ingredient_count = len(ingredients)

        if ingredient_count < 2:
            return {
                "ingredient_count": ingredient_count,
                "pairwise_associations": [],
                "unexpected_combinations": [],
                "missing_common_pairs": [],
                "formulation_score": 0.0,
                "recommendations": ["Add more ingredients to analyze co-occurrence patterns"]
            }

        # Compute pairwise associations
        matrix = self.compute_cooccurrence_matrix(
            ingredients=ingredients,
            min_cooccurrence=1
        )

        if len(matrix) == 0:
            return {
                "ingredient_count": ingredient_count,
                "pairwise_associations": [],
                "unexpected_combinations": [],
                "missing_common_pairs": [],
                "formulation_score": 0.0,
                "recommendations": ["No co-occurrence data found for these ingredients"]
            }

        # Compute TF-IDF scores
        total_media = int(matrix["total_media"].iloc[0])
        tfidf_df = self.compute_tfidf_scores(matrix, total_media)

        # Format pairwise associations
        pairwise_associations = []
        for _, row in tfidf_df.iterrows():
            pairwise_associations.append({
                "ingredient_a": row["ingredient_a"],
                "ingredient_b": row["ingredient_b"],
                "co_occurrence": int(row["co_occurrence_count"]),
                "tfidf_score": float(row["tfidf_score"]),
                "significance": row["significance"]
            })

        # Identify unexpected combinations (low TF-IDF)
        unexpected_combinations = [
            assoc for assoc in pairwise_associations
            if assoc["tfidf_score"] < 0.5 and assoc["co_occurrence"] < 3
        ]

        # Calculate formulation score (average TF-IDF)
        formulation_score = float(tfidf_df["tfidf_score"].mean()) if len(tfidf_df) > 0 else 0.0

        # Generate recommendations
        recommendations = []
        if formulation_score < 0.5:
            recommendations.append(
                "⚠️ Formulation has low co-occurrence score. "
                "Some ingredient combinations are unusual."
            )
        elif formulation_score > 1.0:
            recommendations.append(
                "✅ Formulation has strong co-occurrence patterns. "
                "Ingredients commonly appear together."
            )

        if len(unexpected_combinations) > 0:
            recommendations.append(
                f"Found {len(unexpected_combinations)} unexpected ingredient combinations. "
                "Consider validating with literature or genome analysis."
            )

        return {
            "ingredient_count": ingredient_count,
            "pairwise_associations": pairwise_associations,
            "unexpected_combinations": unexpected_combinations,
            "missing_common_pairs": [],  # TODO: Implement
            "formulation_score": formulation_score,
            "recommendations": recommendations
        }

    def _build_hierarchical_cooccurrence_query(
        self,
        ingredients: Optional[List[str]],
        min_cooccurrence: int
    ) -> str:
        """
        Build hierarchical co-occurrence query (medium -> solution -> ingredient).

        Args:
            ingredients: List of ingredient names (None = all)
            min_cooccurrence: Minimum co-occurrence threshold

        Returns:
            SQL query string
        """
        # Base query: Find all ingredient pairs in media (hierarchical)
        query = """
        WITH RECURSIVE
        -- All ingredients in media (direct + via solutions)
        all_media_ingredients AS (
            -- Direct ingredients
            -- Scoped to MediaDive media: the co-occurrence analysis is defined over
            -- MediaDive formulations (mediadive.medium:), so both the numerator
            -- (media containing a pair) and the total_media denominator count the
            -- SAME population. Without this filter media_ingredients also carries
            -- non-MediaDive media, inflating total_media (~8.4k) vs the MediaDive
            -- formulation count (~3.3k). The via-solutions branch below is already
            -- MediaDive-scoped.
            SELECT DISTINCT
                mi.media_id,
                i.id as ingredient_id,
                LOWER(i.name) as ingredient_name
            FROM media_ingredients mi
            JOIN ingredients i ON mi.ingredient_id = i.id
            WHERE mi.media_id LIKE 'mediadive.medium:%'

            UNION ALL

            -- Ingredients via solutions
            SELECT DISTINCT
                e1.subject as media_id,
                e2.object as ingredient_id,
                LOWER(n.name) as ingredient_name
            FROM kg_edges e1
            JOIN kg_edges e2 ON e1.object = e2.subject
            JOIN kg_nodes n ON e2.object = n.id
            WHERE e1.subject LIKE 'mediadive.medium:%'
              AND e1.predicate = 'biolink:has_part'
              AND e1.object LIKE 'mediadive.solution:%'
              AND e2.predicate = 'biolink:has_part'
        ),
        -- Total media = the full MediaDive formulation corpus (TF-IDF denominator).
        -- Sourced from media_ingredients (not all_media_ingredients) so it is the
        -- corpus size (~3,317); formulations whose ingredients don't resolve are
        -- still part of the corpus, they simply contain no counted pair.
        total_media_count AS (
            SELECT COUNT(DISTINCT media_id) as total
            FROM media_ingredients
            WHERE media_id LIKE 'mediadive.medium:%'
        ),
        -- Count media per ingredient
        ingredient_media_counts AS (
            SELECT
                ingredient_name,
                COUNT(DISTINCT media_id) as media_count
            FROM all_media_ingredients
            GROUP BY ingredient_name
        ),
        -- Pairwise co-occurrence
        ingredient_pairs AS (
            SELECT
                a1.ingredient_name as ingredient_a,
                a2.ingredient_name as ingredient_b,
                COUNT(DISTINCT a1.media_id) as co_occurrence_count
            FROM all_media_ingredients a1
            JOIN all_media_ingredients a2
                ON a1.media_id = a2.media_id
                AND a1.ingredient_name < a2.ingredient_name
        """

        # Add ingredient filter if specified
        if ingredients and len(ingredients) > 0:
            ingredient_filters = " OR ".join(
                f"a1.ingredient_name LIKE '%{ing.lower()}%' OR a2.ingredient_name LIKE '%{ing.lower()}%'"
                for ing in ingredients
            )
            query += f"""
            WHERE ({ingredient_filters})
            """

        query += f"""
            GROUP BY a1.ingredient_name, a2.ingredient_name
            HAVING COUNT(DISTINCT a1.media_id) >= {min_cooccurrence}
        )
        SELECT
            ip.ingredient_a,
            ip.ingredient_b,
            ip.co_occurrence_count,
            COALESCE(imc1.media_count, 0) as media_with_a,
            COALESCE(imc2.media_count, 0) as media_with_b,
            (SELECT total FROM total_media_count) as total_media
        FROM ingredient_pairs ip
        LEFT JOIN ingredient_media_counts imc1
            ON ip.ingredient_a = imc1.ingredient_name
        LEFT JOIN ingredient_media_counts imc2
            ON ip.ingredient_b = imc2.ingredient_name
        ORDER BY ip.co_occurrence_count DESC
        """

        return query

    def _build_direct_cooccurrence_query(
        self,
        ingredients: Optional[List[str]],
        min_cooccurrence: int
    ) -> str:
        """
        Build direct co-occurrence query (only direct media_ingredients).

        Args:
            ingredients: List of ingredient names (None = all)
            min_cooccurrence: Minimum co-occurrence threshold

        Returns:
            SQL query string
        """
        query = """
        WITH
        -- Count total media (MediaDive-scoped; see hierarchical builder)
        total_media_count AS (
            SELECT COUNT(DISTINCT media_id) as total
            FROM media_ingredients
            WHERE media_id LIKE 'mediadive.medium:%'
        ),
        -- Count media per ingredient
        ingredient_media_counts AS (
            SELECT
                LOWER(i.name) as ingredient_name,
                COUNT(DISTINCT mi.media_id) as media_count
            FROM media_ingredients mi
            JOIN ingredients i ON mi.ingredient_id = i.id
            WHERE mi.media_id LIKE 'mediadive.medium:%'
            GROUP BY LOWER(i.name)
        ),
        -- Pairwise co-occurrence
        ingredient_pairs AS (
            SELECT
                LOWER(i1.name) as ingredient_a,
                LOWER(i2.name) as ingredient_b,
                COUNT(DISTINCT mi1.media_id) as co_occurrence_count
            FROM media_ingredients mi1
            JOIN media_ingredients mi2
                ON mi1.media_id = mi2.media_id
                AND mi1.ingredient_id < mi2.ingredient_id
                AND mi1.media_id LIKE 'mediadive.medium:%'
            JOIN ingredients i1 ON mi1.ingredient_id = i1.id
            JOIN ingredients i2 ON mi2.ingredient_id = i2.id
        """

        # Add ingredient filter if specified
        if ingredients and len(ingredients) > 0:
            ingredient_filters = " OR ".join(
                f"LOWER(i1.name) LIKE '%{ing.lower()}%' OR LOWER(i2.name) LIKE '%{ing.lower()}%'"
                for ing in ingredients
            )
            query += f"""
            WHERE ({ingredient_filters})
            """

        query += f"""
            GROUP BY LOWER(i1.name), LOWER(i2.name)
            HAVING COUNT(DISTINCT mi1.media_id) >= {min_cooccurrence}
        )
        SELECT
            ip.ingredient_a,
            ip.ingredient_b,
            ip.co_occurrence_count,
            COALESCE(imc1.media_count, 0) as media_with_a,
            COALESCE(imc2.media_count, 0) as media_with_b,
            (SELECT total FROM total_media_count) as total_media
        FROM ingredient_pairs ip
        LEFT JOIN ingredient_media_counts imc1
            ON ip.ingredient_a = imc1.ingredient_name
        LEFT JOIN ingredient_media_counts imc2
            ON ip.ingredient_b = imc2.ingredient_name
        ORDER BY ip.co_occurrence_count DESC
        """

        return query

    def _classify_significance(self, tfidf_score: float) -> str:
        """
        Classify TF-IDF score into significance levels.

        Args:
            tfidf_score: TF-IDF score

        Returns:
            "high", "medium", or "low"
        """
        if tfidf_score > 0.8:
            return "high"
        elif tfidf_score > 0.3:
            return "medium"
        else:
            return "low"

    def _generate_rationale(self, row: pd.Series) -> str:
        """
        Generate rationale for ingredient association.

        Args:
            row: DataFrame row with co-occurrence data

        Returns:
            Rationale string
        """
        ing_a = row["ingredient_a"]
        ing_b = row["ingredient_b"]
        co_occ = int(row["co_occurrence_count"])
        tfidf = float(row["tfidf_score"])
        sig = row["significance"]

        if sig == "high":
            return (
                f"{ing_a} and {ing_b} have strong association "
                f"({co_occ} media, TF-IDF: {tfidf:.2f})"
            )
        elif sig == "medium":
            return (
                f"{ing_a} and {ing_b} co-occur moderately "
                f"({co_occ} media, TF-IDF: {tfidf:.2f})"
            )
        else:
            return (
                f"{ing_a} and {ing_b} co-occur weakly "
                f"({co_occ} media, TF-IDF: {tfidf:.2f})"
            )

    def _get_media_examples(
        self,
        ingredient_a: str,
        ingredient_b: str,
        limit: int = 5
    ) -> List[str]:
        """
        Get media examples where both ingredients co-occur.

        Args:
            ingredient_a: First ingredient
            ingredient_b: Second ingredient
            limit: Maximum number of examples

        Returns:
            List of media IDs
        """
        query = f"""
        WITH all_media_ingredients AS (
            -- Direct ingredients
            SELECT DISTINCT
                mi.media_id,
                LOWER(i.name) as ingredient_name
            FROM media_ingredients mi
            JOIN ingredients i ON mi.ingredient_id = i.id

            UNION ALL

            -- Ingredients via solutions
            SELECT DISTINCT
                e1.subject as media_id,
                LOWER(n.name) as ingredient_name
            FROM kg_edges e1
            JOIN kg_edges e2 ON e1.object = e2.subject
            JOIN kg_nodes n ON e2.object = n.id
            WHERE e1.subject LIKE 'mediadive.medium:%'
              AND e1.predicate = 'biolink:has_part'
              AND e1.object LIKE 'mediadive.solution:%'
              AND e2.predicate = 'biolink:has_part'
        )
        SELECT DISTINCT a1.media_id
        FROM all_media_ingredients a1
        JOIN all_media_ingredients a2
            ON a1.media_id = a2.media_id
        WHERE a1.ingredient_name LIKE '%{ingredient_a.lower()}%'
          AND a2.ingredient_name LIKE '%{ingredient_b.lower()}%'
        LIMIT {limit}
        """

        try:
            import duckdb
            conn = duckdb.connect(str(self.db_path), read_only=True)
            result = conn.execute(query).fetchdf()
            conn.close()

            return result["media_id"].tolist() if len(result) > 0 else []

        except Exception as e:
            self.log(f"Error getting media examples: {e}", level="ERROR")
            return []
