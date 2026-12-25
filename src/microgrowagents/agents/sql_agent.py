"""
SQL Agent: Query DuckDB for media/ingredient data.

Capabilities:
- Execute SQL queries on the DuckDB database
- Natural language to SQL (simple pattern matching)
- Prebuilt query templates for common operations
- Result formatting as pandas DataFrame
- Validation warnings for database limitations

IMPORTANT - Database Limitations (Critical Lessons from MP_plus_v2):
1. MediaDive may NOT track trace cofactors at μM concentrations
2. Ingredient absence (0 media) ≠ ingredient not needed
3. Chelation decisions require domain expertise, not just database validation
4. Biosynthesis claims require genome validation, not database inference
5. Always analyze current formulation before recommending changes

See: data/designs/MP_plus/MP_plus_v2/CRITICAL_CORRECTIONS.md
"""

from typing import Any, Dict, Optional, TYPE_CHECKING

import duckdb
import pandas as pd

from microgrowagents.agents.base_agent import BaseAgent
from microgrowagents.database.queries import QUERY_TEMPLATES
from microgrowagents.database.hierarchical_queries import (
    HIERARCHICAL_QUERY_TEMPLATES,
    build_ingredient_search_params
)
from microgrowagents.utils.kg_validation import KGValidationHelper

if TYPE_CHECKING:
    from microgrowagents.services.evidence_retrieval_service import EvidenceRetrievalService
    from microgrowagents.agents.genome_function_agent import GenomeFunctionAgent


class SQLAgent(BaseAgent):
    """
    Agent for querying media/ingredient database with validation warnings.

    CRITICAL: This agent includes validation to prevent over-trusting database results.
    Uses three-tier validation:
    1. KG-Microbe structured data (MediaDive, ingredient properties)
    2. Evidence-based validation (PDFs, web search)
    3. Genome annotations (biosynthesis genes)

    See KGValidationHelper for details on validation approach.
    """

    def __init__(
        self,
        db_path=None,
        evidence_service: Optional["EvidenceRetrievalService"] = None,
        genome_agent: Optional["GenomeFunctionAgent"] = None,
        enable_provenance: bool = True
    ):
        """
        Initialize SQL Agent with validation helper.

        Args:
            db_path: Path to DuckDB database
            evidence_service: Optional service for PDF/web evidence retrieval
            genome_agent: Optional agent for genome-based validation

        Examples:
            >>> # Basic (hardcoded fallback)
            >>> agent = SQLAgent()

            >>> # With evidence-based validation
            >>> from microgrowagents.services.evidence_retrieval_service import EvidenceRetrievalService
            >>> evidence_service = EvidenceRetrievalService()
            >>> agent = SQLAgent(evidence_service=evidence_service)

            >>> # Full three-tier validation
            >>> from microgrowagents.agents.genome_function_agent import GenomeFunctionAgent
            >>> genome_agent = GenomeFunctionAgent()
            >>> agent = SQLAgent(
            ...     evidence_service=evidence_service,
            ...     genome_agent=genome_agent
            ... )
        """
        super().__init__(db_path, enable_provenance=enable_provenance)
        self.validator = KGValidationHelper(
            evidence_service=evidence_service,
            genome_agent=genome_agent
        )

    def run(self, query: str, **kwargs) -> Dict[str, Any]:
        """
        Execute SQL query or convert natural language to SQL.

        Args:
            query: SQL query or natural language question
            params: Optional query parameters for parameterized queries
            max_rows: Maximum number of rows to return (default: 100)

        Returns:
            Dictionary with:
            - success: bool
            - data: pandas DataFrame (if successful)
            - sql: The executed SQL query
            - error: Error message (if failed)
            - row_count: Number of rows returned

        Examples:
            >>> agent = SQLAgent()
            >>> result = agent.run("SELECT * FROM media LIMIT 5")
            >>> result = agent.run("ingredients for LB medium")
            >>> result = agent.run("media by organism", params=["NCBITaxon:562"])
        """
        if not self.validate_database():
            return {"success": False, "error": "Database not found"}

        # Get optional parameters
        params = kwargs.get("params", [])
        max_rows = kwargs.get("max_rows", 100)

        # Try template matching first
        sql = self._match_template(query, params) or query

        # Add LIMIT if not present and max_rows specified
        if max_rows and "LIMIT" not in sql.upper():
            sql = f"{sql.rstrip(';')} LIMIT {max_rows}"

        try:
            with duckdb.connect(str(self.db_path), read_only=True) as conn:
                result_df = conn.execute(sql, params).fetchdf()

            self.log(f"Query executed successfully: {len(result_df)} rows returned")

            # Generate validation warnings if querying for ingredient concentrations
            validation_warnings = []
            if "ingredient" in sql.lower() and "concentration" in sql.lower():
                # Check if results are empty or very low count
                if len(result_df) == 0:
                    validation_warnings.append(
                        "⚠️ WARNING: No results found. This does NOT necessarily mean the ingredient "
                        "is not needed. MediaDive may not track trace cofactors (μM levels). "
                        "See KGValidationHelper for proper interpretation."
                    )
                elif len(result_df) < 5:
                    validation_warnings.append(
                        f"⚠️ NOTE: Only {len(result_df)} media found. Low counts may indicate: "
                        f"(1) organism-specific ingredient, (2) trace cofactor not well-tracked, "
                        f"or (3) rare/specialized use. Validate with genome analysis and literature."
                    )

            return {
                "success": True,
                "data": result_df,
                "sql": sql,
                "row_count": len(result_df),
                "validation_warnings": validation_warnings,  # NEW: Include warnings
            }

        except Exception as e:
            self.log(f"Query failed: {str(e)}", level="ERROR")
            return {"success": False, "error": str(e), "sql": sql}

    def _match_template(self, query: str, params: list) -> Optional[str]:
        """
        Match natural language to SQL template.

        For each pattern, if the caller did not pre-supply ``params``, this
        method extracts the entity name from the query string and appends a
        fuzzy ``%name%`` value to ``params`` (in place), then returns the
        name-based template variant. Callers passing an explicit id keep
        the original behaviour.

        Args:
            query: Natural language query
            params: Query parameters (mutated in place if entity extraction kicks in)

        Returns:
            SQL query string or None if no match
        """
        lower = query.lower().strip()

        def extract_after(prefixes: list[str]) -> Optional[str]:
            """Return the substring after the first matching prefix (case-insensitive)."""
            for p in prefixes:
                idx = lower.find(p)
                if idx >= 0:
                    name = query[idx + len(p):].strip()
                    name = name.rstrip("?.,;:").strip()
                    return name or None
            return None

        # ingredients for X / ingredients by medium X
        if "ingredients for" in lower or "ingredients by medium" in lower:
            if not params:
                name = extract_after(["ingredients for", "ingredients by medium"])
                if name:
                    params.append(f"%{name}%")
                    return QUERY_TEMPLATES["ingredients_by_medium_name"]
            return QUERY_TEMPLATES["ingredients_by_medium"]

        # media for/by organism X
        elif "media for organism" in lower or "media by organism" in lower:
            if not params:
                name = extract_after(["media for organism", "media by organism"])
                if name:
                    params.append(f"%{name}%")
                    return QUERY_TEMPLATES["media_by_organism_name"]
            return QUERY_TEMPLATES["media_by_organism"]

        elif "similar media" in lower:
            return QUERY_TEMPLATES["similar_media"]

        # organisms for/by medium X
        elif "organisms for medium" in lower or "organisms by medium" in lower:
            if not params:
                name = extract_after(["organisms for medium", "organisms by medium"])
                if name:
                    params.append(f"%{name}%")
                    return QUERY_TEMPLATES["organisms_for_medium_name"]
            return QUERY_TEMPLATES["organisms_for_medium"]

        elif "ingredient properties" in lower or "properties of" in lower:
            if not params:
                name = extract_after(["ingredient properties of", "ingredient properties",
                                       "properties of"])
                if name:
                    # ingredient_properties template has two ?s (id OR name);
                    # supply the name for both slots.
                    params.extend([name, name])
            return QUERY_TEMPLATES["ingredient_properties"]

        # effects of X / ingredient effects X
        elif "ingredient effects" in lower or "effects of" in lower:
            if not params:
                name = extract_after(["ingredient effects for", "ingredient effects",
                                       "effects of"])
                if name:
                    params.append(f"%{name}%")
                    return QUERY_TEMPLATES["ingredient_effects_by_name"]
            return QUERY_TEMPLATES["ingredient_effects"]

        elif "media by ph" in lower or "ph range" in lower:
            return QUERY_TEMPLATES["media_by_ph_range"]

        # search media X
        elif "search media" in lower:
            if not params:
                name = extract_after(["search media for", "search media"])
                if name:
                    params.append(f"%{name}%")
            return QUERY_TEMPLATES["search_media_by_name"]

        # search ingredient(s) X
        elif "search ingredient" in lower:
            if not params:
                name = extract_after(["search ingredients for", "search ingredient for",
                                       "search ingredients", "search ingredient"])
                if name:
                    params.append(f"%{name}%")
            return QUERY_TEMPLATES["search_ingredients_by_name"]

        return None

    def get_media_info(self, media_id: str) -> Optional[Dict[str, Any]]:
        """
        Get detailed information about a medium.

        Args:
            media_id: Media ID (e.g., "mediadive.medium:123")

        Returns:
            Dictionary with media information or None if not found
        """
        result = self.run(
            "SELECT * FROM media WHERE id = ?",
            params=[media_id],
        )

        if result["success"] and len(result["data"]) > 0:
            return result["data"].iloc[0].to_dict()
        return None

    def get_ingredients_for_media(self, media_id: str) -> pd.DataFrame:
        """
        Get all ingredients for a given medium.

        Args:
            media_id: Media ID

        Returns:
            DataFrame with ingredients and concentrations
        """
        result = self.run(
            QUERY_TEMPLATES["ingredients_by_medium"],
            params=[media_id],
        )

        if result["success"]:
            return result["data"]
        return pd.DataFrame()

    def search_media(self, search_term: str) -> pd.DataFrame:
        """
        Search for media by name.

        Args:
            search_term: Search term (supports wildcards %)

        Returns:
            DataFrame with matching media
        """
        result = self.run(
            QUERY_TEMPLATES["search_media_by_name"],
            params=[f"%{search_term}%"],
        )

        if result["success"]:
            return result["data"]
        return pd.DataFrame()

    def search_ingredient_hierarchical(
        self,
        ingredient: str,
        max_results: int = 100
    ) -> Dict[str, Any]:
        """
        Search for ingredient using hierarchical query (medium -> solution -> ingredient).

        This searches BOTH direct ingredients AND ingredients defined in solutions.
        MediaDive has a hierarchical structure where trace ingredients are often
        defined in solutions (e.g., "Seven vitamins solution" contains biotin, thiamine, etc.)

        Args:
            ingredient: Ingredient name to search for
            max_results: Maximum number of results to return

        Returns:
            Dictionary with:
                - success: bool
                - data: DataFrame with results (includes source_type and solution_name columns)
                - total_media: Total number of media found
                - direct_media: Number of media with direct ingredient
                - hierarchical_media: Number of media with ingredient via solutions
                - hierarchical_breakdown: Dict with detailed breakdown

        Example:
            >>> agent = SQLAgent()
            >>> result = agent.search_ingredient_hierarchical("biotin")
            >>> print(f"Found in {result['total_media']} media")
            >>> print(f"  Direct: {result['direct_media']}")
            >>> print(f"  Via solutions: {result['hierarchical_media']}")
        """
        params = build_ingredient_search_params(ingredient)
        result = self.run(
            HIERARCHICAL_QUERY_TEMPLATES["hierarchical_ingredient_search"],
            params=params,
            max_rows=max_results
        )

        if result["success"]:
            df = result["data"]
            direct_count = len(df[df["source_type"] == "direct"]) if len(df) > 0 else 0
            hierarchical_count = len(df[df["source_type"] == "hierarchical"]) if len(df) > 0 else 0

            solutions = []
            if hierarchical_count > 0:
                solutions = df[df["source_type"] == "hierarchical"]["solution_name"].dropna().unique().tolist()

            return {
                "success": True,
                "data": df,
                "total_media": len(df),
                "direct_media": direct_count,
                "hierarchical_media": hierarchical_count,
                "hierarchical_breakdown": {
                    "direct": direct_count,
                    "via_solutions": hierarchical_count,
                    "solutions": solutions
                }
            }
        return result

    def count_media_hierarchical(self, ingredient: str) -> Dict[str, Any]:
        """
        Count media containing ingredient (both direct and hierarchical).

        Args:
            ingredient: Ingredient name to search for

        Returns:
            Dictionary with counts:
                - direct_media: Number of media with direct ingredient
                - hierarchical_media: Number via solutions
                - total_media: Total count

        Example:
            >>> agent = SQLAgent()
            >>> counts = agent.count_media_hierarchical("biotin")
            >>> print(f"Biotin found in {counts['total_media']} media")
        """
        params = build_ingredient_search_params(ingredient)
        result = self.run(
            HIERARCHICAL_QUERY_TEMPLATES["count_hierarchical"],
            params=params
        )

        if result["success"] and len(result["data"]) > 0:
            row = result["data"].iloc[0]
            return {
                "success": True,
                "direct_media": int(row.get("direct_media", 0)),
                "hierarchical_media": int(row.get("hierarchical_media", 0)),
                "total_media": int(row.get("total_media", 0))
            }

        return {
            "success": False,
            "direct_media": 0,
            "hierarchical_media": 0,
            "total_media": 0
        }

    def get_solution_composition(self, solution_id: str) -> pd.DataFrame:
        """
        Get all ingredients in a solution.

        Args:
            solution_id: Solution ID (e.g., "mediadive.solution:1038")

        Returns:
            DataFrame with ingredients in the solution

        Example:
            >>> agent = SQLAgent()
            >>> ingredients = agent.get_solution_composition("mediadive.solution:1038")
            >>> print(ingredients[["ingredient_name", "category"]])
        """
        result = self.run(
            HIERARCHICAL_QUERY_TEMPLATES["solution_composition"],
            params=[solution_id]
        )

        if result["success"]:
            return result["data"]
        return pd.DataFrame()

    def query_ingredient_with_validation(
        self,
        ingredient: str,
        current_formulation: Optional[Dict[str, Any]] = None,
        typical_concentration: Optional[float] = None,
        unit: Optional[str] = None,
        use_hierarchical: bool = True
    ) -> Dict[str, Any]:
        """
        Query ingredient concentration with comprehensive validation warnings.

        CRITICAL: This method includes validation to prevent misinterpretation
        of database results (e.g., trace cofactor absence).

        NEW: By default, uses hierarchical search (medium -> solution -> ingredient)
        to avoid missing trace ingredients defined in solutions.

        Args:
            ingredient: Ingredient name to query
            current_formulation: Current medium formulation (e.g., MP-Nd-10)
            typical_concentration: Typical concentration (if known)
            unit: Concentration unit
            use_hierarchical: If True, search both direct and via solutions (default: True)

        Returns:
            Dict with:
                - success: bool
                - data: DataFrame with results
                - validation_report: Comprehensive validation analysis
                - warnings: List of validation warnings
                - recommendations: List of recommended next steps
                - hierarchical_breakdown: Dict with direct vs solution counts (if hierarchical)

        Example:
            >>> agent = SQLAgent()
            >>> result = agent.query_ingredient_with_validation(
            ...     ingredient="PQQ",
            ...     current_formulation={"PQQ": "0.5 μM"},
            ...     typical_concentration=0.5,
            ...     unit="μM"
            ... )
            >>> result['validation_report']  # Contains detailed analysis
            >>> result['hierarchical_breakdown']  # Shows direct vs via solutions
        """
        # Use hierarchical search by default
        if use_hierarchical:
            # Hierarchical search (includes both direct and via solutions)
            hierarchical_result = self.search_ingredient_hierarchical(ingredient)

            if not hierarchical_result["success"]:
                return hierarchical_result

            mediadive_count = hierarchical_result["total_media"]
            hierarchical_breakdown = hierarchical_result["hierarchical_breakdown"]

            # Get total media count for percentage calculation
            total_result = self.run("SELECT COUNT(DISTINCT id) as total FROM kg_nodes WHERE id LIKE 'mediadive.medium:%'")
            total_media = 3141  # Default
            if total_result["success"] and len(total_result["data"]) > 0:
                total_media = total_result["data"].iloc[0]["total"]

            # For hierarchical search, we don't have concentration data from solutions
            # So we rely on direct ingredient data if available
            min_conc = None
            max_conc = None
            avg_conc = None

            direct_data = hierarchical_result["data"][hierarchical_result["data"]["source_type"] == "direct"]
            if len(direct_data) > 0 and "amount" in direct_data.columns:
                amounts = direct_data["amount"].dropna()
                if len(amounts) > 0:
                    min_conc = amounts.min()
                    max_conc = amounts.max()
                    avg_conc = amounts.mean()

        else:
            # Legacy direct-only search
            query = """
                SELECT ingredient_id as ingredient, MIN(amount) as min_amount,
                       AVG(amount) as avg_amount, MAX(amount) as max_amount,
                       COUNT(*) as num_media
                FROM media_ingredients
                WHERE ingredient_id LIKE ?
                GROUP BY ingredient_id
            """
            result = self.run(query, params=[f"%{ingredient}%"])

            if not result["success"]:
                return result

            # Get total media count for percentage calculation
            total_result = self.run("SELECT COUNT(DISTINCT id) as total FROM media")
            total_media = 3141  # Default
            if total_result["success"] and len(total_result["data"]) > 0:
                total_media = total_result["data"].iloc[0]["total"]

            # Extract results
            mediadive_count = 0
            min_conc = None
            max_conc = None
            avg_conc = None

            if len(result["data"]) > 0:
                row = result["data"].iloc[0]
                mediadive_count = row.get("num_media", 0)
                min_conc = row.get("min_amount", None)
                max_conc = row.get("max_amount", None)
                avg_conc = row.get("avg_amount", None)

            hierarchical_breakdown = None

        # Run validation
        mediadive_results = {
            "count": mediadive_count,
            "total_media": total_media,
            "min_conc": min_conc,
            "max_conc": max_conc,
            "avg_conc": avg_conc or typical_concentration,
            "unit": unit or "unknown"
        }

        validation_report = self.validator.generate_validation_report(
            ingredient=ingredient,
            mediadive_results=mediadive_results,
            current_formulation=current_formulation
        )

        absence_validation = self.validator.validate_ingredient_absence(
            ingredient=ingredient,
            mediadive_count=mediadive_count,
            total_media=total_media,
            typical_concentration=typical_concentration,
            unit=unit,
            current_formulation=current_formulation,
            hierarchical_breakdown=hierarchical_breakdown  # NEW: Pass hierarchical context
        )

        response = {
            "success": True,
            "data": hierarchical_result["data"] if use_hierarchical else result["data"],
            "sql": hierarchical_result.get("sql", "") if use_hierarchical else result["sql"],
            "mediadive_count": mediadive_count,
            "total_media": total_media,
            "validation_report": validation_report,
            "warnings": absence_validation["warnings"],
            "recommendations": absence_validation["recommendations"],
            "confidence": absence_validation["confidence"],
            "is_trace_cofactor": absence_validation["is_trace_cofactor"]
        }

        # Include hierarchical breakdown if available
        if hierarchical_breakdown:
            response["hierarchical_breakdown"] = hierarchical_breakdown

        return response
