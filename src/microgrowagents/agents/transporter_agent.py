"""
TransporterAgent: Transporter annotation and prediction for media design.

This agent analyzes transporter systems in microbial genomes and predicts
transport requirements based on medium composition.
"""

from pathlib import Path
from typing import Dict, List, Any, Optional
import duckdb

from microgrowagents.agents.base_agent import BaseAgent


class TransporterAgent(BaseAgent):
    """
    Agent for transporter annotation and prediction.

    Capabilities:
    - Find transporters for specific substrates
    - Annotate transporter types (ABC, MFS, PTS, etc.)
    - Predict transport requirements based on medium ingredients
    - Link transporters to cofactor and nutrient uptake
    - Integrate with cofactor analysis for complete uptake picture

    Example usage:
        agent = TransporterAgent(db_path="data/processed/microgrow.duckdb")

        # Find glucose transporters
        result = agent.find_transporters(
            query="find glucose transporters",
            organism="Escherichia coli",
            substrate="glucose"
        )

        # Predict transport requirements for medium
        result = agent.predict_transport_requirements(
            query="predict transporters needed",
            organism="SAMN31331780",
            ingredients=["methanol", "iron", "magnesium"]
        )
    """

    def __init__(
        self,
        db_path: Optional[Path] = None,
        enable_provenance: bool = False,
    ):
        """
        Initialize TransporterAgent.

        Args:
            db_path: Path to DuckDB database with genome annotations
            enable_provenance: Enable provenance tracking
        """
        super().__init__(
            db_path=db_path,
            enable_provenance=enable_provenance,
        )
        self.agent_type = "TransporterAgent"

        # Transporter classification keywords
        self.transporter_types = {
            "ABC": ["ABC transporter", "ATP-binding cassette", "ABC-type"],
            "MFS": ["MFS transporter", "major facilitator", "MFS-type"],
            "PTS": ["PTS system", "phosphotransferase"],
            "TonB": ["TonB-dependent", "TonB receptor"],
            "Symporter": ["symporter", "co-transporter"],
            "Antiporter": ["antiporter", "exchanger"],
            "Uniporter": ["uniporter", "channel"],
            "Porin": ["porin", "outer membrane protein"],
            "Siderophore": ["siderophore receptor", "iron uptake"],
        }

        # Substrate to transporter mapping
        self.substrate_transporters = {
            "glucose": ["PTS", "MFS", "ABC"],
            "iron": ["ABC", "TonB", "Siderophore"],
            "methanol": ["MFS", "channel"],
            "magnesium": ["CorA", "MgtE", "ABC"],
            "phosphate": ["Pit", "Pst", "ABC"],
            "sulfate": ["ABC", "CysP"],
            "amino acids": ["ABC", "APC"],
            "vitamins": ["ABC", "ECF"],
            "metal ions": ["ZIP", "Nramp", "ABC"],
        }

    def find_transporters(
        self,
        query: str,
        organism: Optional[str] = None,
        substrate: Optional[str] = None,
        transporter_type: Optional[str] = None,
        max_results: int = 50,
    ) -> Dict[str, Any]:
        """
        Find transporters in organism genome.

        Args:
            query: Natural language query
            organism: Organism ID or name
            substrate: Substrate to search for (e.g., "glucose", "iron")
            transporter_type: Transporter type (e.g., "ABC", "MFS")
            max_results: Maximum number of results

        Returns:
            Dict with transporters found
        """
        try:
            conn = duckdb.connect(str(self.db_path))

            # Build search conditions
            conditions = []
            params: List[Any] = []

            if organism:
                conditions.append("genome_id = ?")
                params.append(organism)

            # Search in product description for transporter keywords
            transporter_keywords = ["transporter", "permease", "channel", "pump", "uptake"]

            if substrate:
                # Add substrate-specific search
                transporter_keywords.append(substrate.lower())

            if transporter_type:
                # Add type-specific keywords
                if transporter_type.upper() in self.transporter_types:
                    transporter_keywords.extend(self.transporter_types[transporter_type.upper()])

            # Create LIKE conditions for each keyword
            keyword_conditions = []
            for kw in transporter_keywords:
                keyword_conditions.append("LOWER(product) LIKE ?")
                params.append(f"%{kw.lower()}%")

            if keyword_conditions:
                conditions.append(f"({' OR '.join(keyword_conditions)})")

            where_clause = " AND ".join(conditions) if conditions else "1=1"

            sql = f"""
                SELECT
                    locus_tag,
                    product,
                    gene_symbol,
                    ec_numbers,
                    genome_id
                FROM genome_annotations
                WHERE {where_clause}
                LIMIT ?
            """
            params.append(max_results)

            result = conn.execute(sql, params).fetchdf()
            conn.close()

            if result.empty:
                return {
                    "success": True,
                    "data": {
                        "transporters": [],
                        "count": 0,
                        "organism": organism,
                        "substrate": substrate,
                    },
                    "metadata": {
                        "agent": self.agent_type,
                        "query": query,
                    },
                }

            # Classify transporter types
            transporters = []
            for _, row in result.iterrows():
                product = row["product"]
                classified_type = self._classify_transporter_type(product)

                transporters.append({
                    "locus_tag": row["locus_tag"],
                    "product": product,
                    "gene_symbol": row.get("gene_symbol"),
                    "ec_numbers": row.get("ec_numbers"),
                    "transporter_type": classified_type,
                    "genome_id": row["genome_id"],
                })

            return {
                "success": True,
                "data": {
                    "transporters": transporters,
                    "count": len(transporters),
                    "organism": organism,
                    "substrate": substrate,
                    "type_distribution": self._count_transporter_types(transporters),
                },
                "metadata": {
                    "agent": self.agent_type,
                    "query": query,
                    "search_criteria": {
                        "organism": organism,
                        "substrate": substrate,
                        "transporter_type": transporter_type,
                    },
                },
            }

        except Exception as e:
            return {"success": False, "error": f"Failed to find transporters: {str(e)}"}

    def predict_transport_requirements(
        self,
        query: str,
        organism: str,
        ingredients: Optional[List[str]] = None,
        cofactors: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        Predict transport requirements based on medium composition.

        Args:
            query: Natural language query
            organism: Organism ID
            ingredients: List of medium ingredients
            cofactors: List of required cofactors (from CofactorMediaAgent)

        Returns:
            Dict with predicted transport requirements
        """
        try:
            # Combine ingredients and cofactors
            all_substrates = []
            if ingredients:
                all_substrates.extend(ingredients)
            if cofactors:
                all_substrates.extend(cofactors)

            # Map substrates to expected transporter types
            transport_requirements = []
            for substrate in all_substrates:
                substrate_lower = substrate.lower()

                # Find matching transporter types
                expected_types = []
                for key, types in self.substrate_transporters.items():
                    if key in substrate_lower or substrate_lower in key:
                        expected_types.extend(types)

                if expected_types:
                    # Check if organism has these transporters
                    found_transporters = []
                    for t_type in set(expected_types):
                        result = self.find_transporters(
                            query=f"find {t_type} for {substrate}",
                            organism=organism,
                            transporter_type=t_type,
                            max_results=5,
                        )

                        if result["success"] and result["data"]["count"] > 0:
                            found_transporters.extend(result["data"]["transporters"])

                    transport_requirements.append({
                        "substrate": substrate,
                        "expected_transporter_types": list(set(expected_types)),
                        "found_transporters": found_transporters,
                        "transporters_found": len(found_transporters),
                        "sufficient": len(found_transporters) > 0,
                    })

            # Calculate coverage
            total_substrates = len(transport_requirements)
            covered_substrates = sum(1 for req in transport_requirements if req["sufficient"])
            coverage = (covered_substrates / total_substrates * 100) if total_substrates > 0 else 0

            # Identify gaps
            gaps = [
                req["substrate"]
                for req in transport_requirements
                if not req["sufficient"]
            ]

            return {
                "success": True,
                "data": {
                    "transport_requirements": transport_requirements,
                    "summary": {
                        "total_substrates": total_substrates,
                        "covered_substrates": covered_substrates,
                        "coverage_percent": coverage,
                        "gaps": gaps,
                    },
                    "organism": organism,
                },
                "metadata": {
                    "agent": self.agent_type,
                    "query": query,
                },
            }

        except Exception as e:
            return {"success": False, "error": f"Failed to predict transport requirements: {str(e)}"}

    def annotate_transporters(
        self,
        query: str,
        organism: str,
        include_statistics: bool = True,
    ) -> Dict[str, Any]:
        """
        Comprehensive transporter annotation for an organism.

        Args:
            query: Natural language query
            organism: Organism ID
            include_statistics: Include statistical summary

        Returns:
            Dict with complete transporter annotation
        """
        try:
            # Find all transporters
            result = self.find_transporters(
                query=f"find all transporters for {organism}",
                organism=organism,
                max_results=1000,
            )

            if not result["success"]:
                return result

            transporters = result["data"]["transporters"]
            type_distribution = result["data"]["type_distribution"]

            # Group by transporter type
            by_type: dict[str, list] = {}
            for transporter in transporters:
                t_type = transporter["transporter_type"]
                if t_type not in by_type:
                    by_type[t_type] = []
                by_type[t_type].append(transporter)

            # Calculate statistics
            statistics = None
            if include_statistics:
                statistics = {
                    "total_transporters": len(transporters),
                    "unique_types": len(by_type),
                    "type_distribution": type_distribution,
                    "most_common_type": max(type_distribution, key=type_distribution.get) if type_distribution else None,
                    "transporters_per_type": {
                        t_type: len(trans_list)
                        for t_type, trans_list in by_type.items()
                    },
                }

            return {
                "success": True,
                "data": {
                    "transporters": transporters,
                    "by_type": by_type,
                    "statistics": statistics,
                    "organism": organism,
                },
                "metadata": {
                    "agent": self.agent_type,
                    "query": query,
                },
            }

        except Exception as e:
            return {"success": False, "error": f"Failed to annotate transporters: {str(e)}"}

    def integrate_with_cofactors(
        self,
        query: str,
        organism: str,
        cofactor_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Integrate transporter analysis with cofactor requirements.

        Args:
            query: Natural language query
            organism: Organism ID
            cofactor_data: Output from CofactorMediaAgent

        Returns:
            Dict with integrated transport-cofactor analysis
        """
        try:
            # Extract cofactors from cofactor_data
            cofactors = []
            if "data" in cofactor_data and "cofactors" in cofactor_data["data"]:
                cofactors = [
                    cof.get("name", cof.get("cofactor", ""))
                    for cof in cofactor_data["data"]["cofactors"]
                ]

            # Predict transport requirements for cofactors
            transport_result = self.predict_transport_requirements(
                query="predict transport for cofactors",
                organism=organism,
                cofactors=cofactors,
            )

            if not transport_result["success"]:
                return transport_result

            # Integrate results
            integrated_requirements = []
            for cofactor in cofactor_data.get("data", {}).get("cofactors", []):
                cofactor_name = cofactor.get("name", cofactor.get("cofactor", ""))

                # Find corresponding transport requirement
                transport_info = None
                for req in transport_result["data"]["transport_requirements"]:
                    if req["substrate"].lower() == cofactor_name.lower():
                        transport_info = req
                        break

                integrated_requirements.append({
                    "cofactor": cofactor_name,
                    "function": cofactor.get("function", "Unknown"),
                    "pathway": cofactor.get("pathway", "Unknown"),
                    "transport_required": transport_info is not None,
                    "transport_info": transport_info,
                })

            return {
                "success": True,
                "data": {
                    "integrated_requirements": integrated_requirements,
                    "summary": {
                        "total_cofactors": len(integrated_requirements),
                        "with_transport": sum(1 for r in integrated_requirements if r["transport_required"]),
                        "transport_coverage": transport_result["data"]["summary"],
                    },
                    "organism": organism,
                },
                "metadata": {
                    "agent": self.agent_type,
                    "query": query,
                    "cofactor_agent_used": True,
                },
            }

        except Exception as e:
            return {"success": False, "error": f"Failed to integrate with cofactors: {str(e)}"}

    def _classify_transporter_type(self, product: str) -> str:
        """
        Classify transporter type based on product description.

        Args:
            product: Product annotation string

        Returns:
            Transporter type classification
        """
        product_lower = product.lower()

        for t_type, keywords in self.transporter_types.items():
            for keyword in keywords:
                if keyword.lower() in product_lower:
                    return t_type

        # Default
        if "transporter" in product_lower or "permease" in product_lower:
            return "Unknown type"

        return "Unclassified"

    def _count_transporter_types(self, transporters: List[Dict]) -> Dict[str, int]:
        """
        Count transporters by type.

        Args:
            transporters: List of transporter dicts

        Returns:
            Count by type
        """
        counts: dict[str, int] = {}
        for transporter in transporters:
            t_type = transporter.get("transporter_type", "Unclassified")
            counts[t_type] = counts.get(t_type, 0) + 1

        return counts

    def run(self, query: str, **kwargs) -> Dict[str, Any]:
        """
        Main entry point for TransporterAgent.

        Routes to appropriate method based on query and parameters.

        Args:
            query: Natural language query
            **kwargs: Method-specific parameters

        Returns:
            Result dictionary
        """
        # Determine which method to call based on parameters
        if "cofactor_data" in kwargs:
            return self.integrate_with_cofactors(query, **kwargs)
        elif "ingredients" in kwargs or "cofactors" in kwargs:
            return self.predict_transport_requirements(query, **kwargs)
        elif kwargs.get("include_statistics"):
            return self.annotate_transporters(query, **kwargs)
        else:
            return self.find_transporters(query, **kwargs)
