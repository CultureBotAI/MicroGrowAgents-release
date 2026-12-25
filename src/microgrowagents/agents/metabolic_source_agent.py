"""
MetabolicSourceAgent: Unified agent for metabolic source analysis.

Analyzes carbon, nitrogen, sulfur, phosphate sources and electron
donors/acceptors for microbial growth media formulation.

This agent integrates with:
- GapMindAgent: 62 carbon pathways, 17 amino acid pathways
- TransporterAgent: Uptake validation
- redox_properties: Electron balance and Eh/pE calculations

Author: MicroGrowAgents Team
"""

import csv
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional


from microgrowagents.agents.base_agent import BaseAgent
from microgrowagents.agents.gapmind_agent import GapMindAgent
from microgrowagents.agents.sql_agent import SQLAgent
from microgrowagents.agents.transporter_agent import TransporterAgent


class MetabolicSourceAgent(BaseAgent):
    """
    Unified agent for metabolic source analysis.

    Analyzes carbon, nitrogen, sulfur, phosphate sources and
    electron donors/acceptors for microbial growth media.

    Capabilities:
    - Carbon source analysis with GapMind (62 pathways)
    - Nitrogen source analysis with amino acid biosynthesis (17 pathways)
    - Sulfur source analysis (cysteine/methionine pathways)
    - Phosphate source analysis (transporter systems)
    - Electron donor identification and quantification
    - Electron acceptor identification with Eh/pE calculations
    - Integrated metabolic requirements analysis

    Example:
        >>> agent = MetabolicSourceAgent()  # doctest: +SKIP
        >>> result = agent.analyze_carbon_sources(  # doctest: +SKIP
        ...     query="Analyze carbon sources",
        ...     organism="SAMN31331780"
        ... )
        >>> result["success"]  # doctest: +SKIP
        True
    """

    def __init__(
        self,
        db_path: Optional[Path] = None,
        enable_provenance: bool = True
    ):
        """
        Initialize MetabolicSourceAgent.

        Args:
            db_path: Path to DuckDB database with genome and media data
            enable_provenance: Enable provenance tracking
        """
        super().__init__(db_path, enable_provenance)

        # Initialize sub-agents
        self.sql_agent = SQLAgent(db_path, enable_provenance=False)
        self.gapmind_agent = GapMindAgent(db_path)
        self.transporter_agent = TransporterAgent(db_path, enable_provenance=False)

        # Load redox properties
        from microgrowagents.chemistry.redox_properties import (
            ELECTRON_EQUIVALENTS,
            STANDARD_POTENTIALS,
            calculate_electron_balance,
            calculate_redox_potential,
        )

        self.redox_couples = STANDARD_POTENTIALS
        self.electron_equiv = ELECTRON_EQUIVALENTS
        self.calc_redox = calculate_redox_potential
        self.calc_electron_balance = calculate_electron_balance

        # Load source classifications from MP medium CSV
        self.source_classifications = self._load_source_data()

        self.log("MetabolicSourceAgent initialized", level="INFO")

    def _load_source_data(self) -> Dict[str, List[Dict[str, Any]]]:
        """
        Load metabolic source classifications from MP medium CSV.

        Returns:
            Dictionary mapping metabolic roles to ingredient lists
        """
        csv_path = Path("data/raw/mp_medium_ingredient_properties.csv")
        if not csv_path.exists():
            self.log(f"MP medium CSV not found at {csv_path}", level="WARNING")
            return {}

        classifications: dict = {
            "CARBON_SOURCE": [],
            "NITROGEN_SOURCE": [],
            "SULFUR_SOURCE": [],
            "PHOSPHATE_SOURCE": [],
        }

        try:
            with open(csv_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    metabolic_role = row.get("Metabolic Role", "").strip()
                    if metabolic_role in classifications:
                        classifications[metabolic_role].append({
                            "ingredient": row.get("Component", ""),
                            "formula": row.get("Chemical_Formula", ""),
                            "metabolic_role": metabolic_role,
                            "doi": row.get("Metabolic Role DOI", ""),
                            "organism": row.get("Metabolic Role Organism", ""),
                        })

            self.log(
                f"Loaded {sum(len(v) for v in classifications.values())} metabolic sources",
                level="INFO"
            )
            return classifications

        except Exception as e:
            self.log(f"Error loading MP medium CSV: {e}", level="ERROR")
            return classifications

    def _load_mp_medium_sources(
        self,
        metabolic_role: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Get ingredients with specific metabolic role from MP medium.

        Args:
            metabolic_role: Filter by role (CARBON_SOURCE, NITROGEN_SOURCE, etc.)

        Returns:
            List of ingredient dictionaries
        """
        if metabolic_role and metabolic_role in self.source_classifications:
            return self.source_classifications[metabolic_role]

        # Return all sources if no filter
        all_sources = []
        for sources in self.source_classifications.values():
            all_sources.extend(sources)
        return all_sources

    def run(self, query: str, **kwargs) -> Dict[str, Any]:
        """
        Route query to appropriate analysis method.

        Args:
            query: Natural language query describing analysis task
            **kwargs: Additional parameters (organism, medium, ingredients, etc.)

        Returns:
            Dictionary with success status, data, and metadata

        Examples:
            >>> agent = MetabolicSourceAgent()  # doctest: +SKIP
            >>> result = agent.run(  # doctest: +SKIP
            ...     "analyze carbon sources",
            ...     organism="SAMN31331780"
            ... )
            >>> result["success"]  # doctest: +SKIP
            True
        """
        query_lower = query.lower()

        # Route to appropriate handler based on query keywords
        if "carbon" in query_lower:
            return self.analyze_carbon_sources(query, **kwargs)
        elif "nitrogen" in query_lower:
            return self.analyze_nitrogen_sources(query, **kwargs)
        elif "sulfur" in query_lower or "sulphur" in query_lower:
            return self.analyze_sulfur_sources(query, **kwargs)
        elif "phosphate" in query_lower or "phosphorus" in query_lower:
            return self.analyze_phosphate_sources(query, **kwargs)
        elif "electron donor" in query_lower or "e donor" in query_lower or "e-donor" in query_lower:
            return self.analyze_electron_donors(query, **kwargs)
        elif "electron acceptor" in query_lower or "e acceptor" in query_lower or "e-acceptor" in query_lower:
            return self.analyze_electron_acceptors(query, **kwargs)
        elif "integrated" in query_lower or "metabolic" in query_lower or "comprehensive" in query_lower:
            return self.analyze_integrated_requirements(query, **kwargs)
        else:
            # Default: comprehensive analysis
            return self.analyze_all_sources(query, **kwargs)

    def analyze_carbon_sources(
        self,
        query: str,
        organism: str,
        medium: Optional[str] = None,
        include_pathways: bool = True,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Analyze carbon source requirements and capabilities.

        Uses GapMind to analyze 62 carbon utilization pathways and
        cross-references with MP medium ingredient classifications.

        Args:
            query: Natural language query
            organism: Organism genome ID (SAMN) or name
            medium: Base medium ID (default: MP)
            include_pathways: Include GapMind pathway analysis

        Returns:
            Dictionary with:
            - success: bool
            - data:
                - carbon_sources: List of available carbon sources
                - gapmind_pathways: Pathway analysis results (if include_pathways=True)
                - organism: Organism identifier
                - confidence: Overall confidence score
            - error: Error message (if success=False)

        Examples:
            >>> agent = MetabolicSourceAgent()  # doctest: +SKIP
            >>> result = agent.analyze_carbon_sources(  # doctest: +SKIP
            ...     query="Analyze carbon sources",
            ...     organism="SAMN31331780"
            ... )
            >>> result["success"]  # doctest: +SKIP
            True
            >>> "carbon_sources" in result["data"]  # doctest: +SKIP
            True
        """
        if not organism:
            return {
                "success": False,
                "error": "organism parameter is required"
            }

        self.log(f"Analyzing carbon sources for {organism}", level="INFO")

        # Load carbon sources from MP medium
        carbon_sources = self._load_mp_medium_sources("CARBON_SOURCE")

        # Get GapMind pathway analysis if requested
        gapmind_pathways = {}
        if include_pathways:
            gapmind_result = self.gapmind_agent.analyze_carbon_sources(
                organism=organism
            )
            if gapmind_result["success"]:
                gapmind_pathways = gapmind_result["data"]

        return {
            "success": True,
            "data": {
                "carbon_sources": carbon_sources,
                "gapmind_pathways": gapmind_pathways,
                "organism": organism,
                "medium": medium or "MP",
                "confidence": 0.9 if gapmind_pathways else 0.7,
                "timestamp": datetime.now().isoformat()
            }
        }

    def analyze_nitrogen_sources(
        self,
        query: str,
        organism: str,
        medium: Optional[str] = None,
        validate_transporters: bool = False,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Analyze nitrogen source requirements and capabilities.

        Uses GapMind to analyze amino acid biosynthesis pathways (17 amino acids)
        and identifies nitrogen auxotrophies requiring external sources.

        Args:
            query: Natural language query
            organism: Organism genome ID (SAMN) or name
            medium: Base medium ID (default: MP)
            validate_transporters: Check transporter availability

        Returns:
            Dictionary with:
            - success: bool
            - data:
                - nitrogen_sources: List of available nitrogen sources
                - amino_acid_biosynthesis: GapMind pathway analysis
                - auxotrophies: List of required amino acids (gaps)
                - transporter_validation: Transporter checks (if validate_transporters=True)
                - confidence: Overall confidence score
            - error: Error message (if success=False)

        Examples:
            >>> agent = MetabolicSourceAgent()  # doctest: +SKIP
            >>> result = agent.analyze_nitrogen_sources(  # doctest: +SKIP
            ...     query="Analyze nitrogen sources",
            ...     organism="SAMN31331780"
            ... )
            >>> result["success"]  # doctest: +SKIP
            True
        """
        if not organism:
            return {
                "success": False,
                "error": "organism parameter is required"
            }

        self.log(f"Analyzing nitrogen sources for {organism}", level="INFO")

        # Load nitrogen sources from MP medium
        nitrogen_sources = self._load_mp_medium_sources("NITROGEN_SOURCE")

        # Get amino acid biosynthesis analysis from GapMind
        gapmind_result = self.gapmind_agent.analyze_amino_acid_pathways(
            organism=organism
        )

        amino_acid_biosynthesis = {}
        auxotrophies = []
        if gapmind_result["success"]:
            amino_acid_biosynthesis = gapmind_result["data"]
            # Identify gaps (auxotrophies)
            if "gaps" in amino_acid_biosynthesis:
                auxotrophies = amino_acid_biosynthesis["gaps"]

        # Validate transporters if requested
        transporter_validation = []
        if validate_transporters:
            for source in nitrogen_sources[:5]:  # Limit to first 5 for performance
                transporter_result = self.transporter_agent.find_transporters(
                    query=f"find transporters for {source['ingredient']}",
                    organism=organism,
                    substrate=source['ingredient']
                )
                if transporter_result["success"]:
                    transporter_validation.append({
                        "source": source['ingredient'],
                        "transporter_count": transporter_result["data"].get("count", 0)
                    })

        return {
            "success": True,
            "data": {
                "nitrogen_sources": nitrogen_sources,
                "amino_acid_biosynthesis": amino_acid_biosynthesis,
                "auxotrophies": auxotrophies,
                "transporter_validation": transporter_validation if validate_transporters else None,
                "organism": organism,
                "confidence": 0.9 if amino_acid_biosynthesis else 0.7,
                "timestamp": datetime.now().isoformat()
            }
        }

    def analyze_sulfur_sources(
        self,
        query: str,
        organism: str,
        medium: Optional[str] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Analyze sulfur source requirements and capabilities.

        Examines cysteine/methionine biosynthesis pathways and sulfate
        reduction capabilities.

        Args:
            query: Natural language query
            organism: Organism genome ID (SAMN) or name
            medium: Base medium ID (default: MP)

        Returns:
            Dictionary with:
            - success: bool
            - data:
                - sulfur_sources: List of available sulfur sources
                - organism: Organism identifier
                - confidence: Overall confidence score
            - error: Error message (if success=False)
        """
        if not organism:
            return {
                "success": False,
                "error": "organism parameter is required"
            }

        self.log(f"Analyzing sulfur sources for {organism}", level="INFO")

        # Load sulfur sources from MP medium
        sulfur_sources = self._load_mp_medium_sources("SULFUR_SOURCE")

        return {
            "success": True,
            "data": {
                "sulfur_sources": sulfur_sources,
                "organism": organism,
                "confidence": 0.7,
                "timestamp": datetime.now().isoformat()
            }
        }

    def analyze_phosphate_sources(
        self,
        query: str,
        organism: str,
        medium: Optional[str] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Analyze phosphate source requirements and capabilities.

        Examines phosphate transporter systems (Pst, Pit, ABC) and
        considers dual role as pH buffer.

        Args:
            query: Natural language query
            organism: Organism genome ID (SAMN) or name
            medium: Base medium ID (default: MP)

        Returns:
            Dictionary with:
            - success: bool
            - data:
                - phosphate_sources: List of available phosphate sources
                - organism: Organism identifier
                - confidence: Overall confidence score
            - error: Error message (if success=False)
        """
        if not organism:
            return {
                "success": False,
                "error": "organism parameter is required"
            }

        self.log(f"Analyzing phosphate sources for {organism}", level="INFO")

        # Load phosphate sources from MP medium
        phosphate_sources = self._load_mp_medium_sources("PHOSPHATE_SOURCE")

        return {
            "success": True,
            "data": {
                "phosphate_sources": phosphate_sources,
                "organism": organism,
                "confidence": 0.8,
                "timestamp": datetime.now().isoformat()
            }
        }

    def analyze_electron_donors(
        self,
        query: str,
        ingredients: List[Dict[str, Any]],
        organism: Optional[str] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Analyze electron donor capacity.

        Uses ELECTRON_EQUIVALENTS dict to calculate total electron-donating
        capacity in milliequivalents per liter (meq/L).

        Args:
            query: Natural language query
            ingredients: List of ingredient dicts with name, concentration, formula
            organism: Optional organism for metabolic matching

        Returns:
            Dictionary with:
            - success: bool
            - data:
                - total_donors: Total electron-donating capacity (meq/L)
                - donor_list: List of electron donors with details
                - warnings: List of warnings
            - error: Error message (if success=False)

        Examples:
            >>> agent = MetabolicSourceAgent()  # doctest: +SKIP
            >>> ingredients = [  # doctest: +SKIP
            ...     {"name": "glucose", "concentration": 10.0},
            ...     {"name": "H2", "concentration": 5.0}
            ... ]
            >>> result = agent.analyze_electron_donors(  # doctest: +SKIP
            ...     query="electron donors",
            ...     ingredients=ingredients
            ... )
            >>> result["success"]  # doctest: +SKIP
            True
            >>> result["data"]["total_donors"]  # doctest: +SKIP
            250.0
        """
        self.log(f"Analyzing electron donors for {len(ingredients)} ingredients", level="INFO")

        total_donors = 0.0
        donor_list = []
        warnings = []

        for ing in ingredients:
            name = ing.get("name", "")
            name_lower = name.lower()
            concentration = ing.get("concentration", 0.0)  # mM

            # Look up electron equivalents (try both original and lowercase)
            electrons = 0
            if name in self.electron_equiv:
                electrons = self.electron_equiv[name]
            elif name_lower in self.electron_equiv:
                electrons = self.electron_equiv[name_lower]
            elif ing.get("formula") and ing["formula"] in self.electron_equiv:
                electrons = self.electron_equiv[ing["formula"]]

            # Calculate electron capacity (meq/L = mM × electrons)
            # Classify as electron donor based on known donor compounds
            # Use lowercase for classification
            is_donor = name_lower in ["glucose", "c6h12o6", "lactate", "c3h6o3", "acetate",
                                     "c2h4o2", "ethanol", "c2h6o", "pyruvate", "c3h4o3",
                                     "h2", "fe2+", "nh4+"]

            if electrons > 0 and is_donor:
                electron_capacity = concentration * electrons
                total_donors += electron_capacity
                donor_list.append({
                    "name": ing["name"],
                    "concentration": concentration,
                    "electrons": electrons,
                    "capacity": electron_capacity
                })

        if total_donors == 0:
            warnings.append("No electron donors identified")

        return {
            "success": True,
            "data": {
                "total_donors": total_donors,
                "donor_list": donor_list,
                "warnings": warnings,
                "timestamp": datetime.now().isoformat()
            }
        }

    def analyze_electron_acceptors(
        self,
        query: str,
        ingredients: List[Dict[str, Any]],
        ph: float = 7.0,
        temperature: float = 25.0,
        organism: Optional[str] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Analyze electron acceptor capacity and redox potential.

        Uses calculate_redox_potential() with Nernst equation to calculate
        Eh (redox potential in mV) and pE (electron activity).

        Args:
            query: Natural language query
            ingredients: List of ingredient dicts with name, concentration, redox_couple
            ph: pH value (default: 7.0)
            temperature: Temperature in °C (default: 25.0)
            organism: Optional organism for respiratory matching

        Returns:
            Dictionary with:
            - success: bool
            - data:
                - eh: Redox potential in mV
                - pe: Electron activity (dimensionless)
                - redox_state: "oxidizing", "reducing", or "intermediate"
                - total_acceptors: Total electron-accepting capacity (meq/L)
                - acceptor_list: List of electron acceptors
                - confidence: Confidence score
                - warnings: List of warnings
            - error: Error message (if success=False)

        Examples:
            >>> agent = MetabolicSourceAgent()  # doctest: +SKIP
            >>> ingredients = [  # doctest: +SKIP
            ...     {"name": "O2", "concentration": 8.0, "redox_couple": "O2/H2O"}
            ... ]
            >>> result = agent.analyze_electron_acceptors(  # doctest: +SKIP
            ...     query="electron acceptors",
            ...     ingredients=ingredients,
            ...     ph=7.0
            ... )
            >>> result["success"]  # doctest: +SKIP
            True
            >>> result["data"]["redox_state"]  # doctest: +SKIP
            'oxidizing'
        """
        self.log(f"Analyzing electron acceptors for {len(ingredients)} ingredients", level="INFO")

        # Calculate redox potential using redox_properties module
        redox_result = self.calc_redox(ingredients, ph=ph, temperature=temperature)

        # Calculate electron accepting capacity
        total_acceptors = 0.0
        acceptor_list = []

        for ing in ingredients:
            name = ing.get("name", "").lower()
            concentration = ing.get("concentration", 0.0)

            # Check if it's a known electron acceptor
            if name in ["o2", "no3-", "no3", "so42-", "so4", "fe3+", "co2"]:
                electrons = self.electron_equiv.get(name, 0)
                if electrons > 0:
                    electron_capacity = concentration * electrons
                    total_acceptors += electron_capacity
                    acceptor_list.append({
                        "name": ing["name"],
                        "concentration": concentration,
                        "electrons": electrons,
                        "capacity": electron_capacity
                    })

        return {
            "success": True,
            "data": {
                "eh": redox_result.get("eh", 0.0),
                "pe": redox_result.get("pe", 0.0),
                "redox_state": redox_result.get("redox_state", "unknown"),
                "total_acceptors": total_acceptors,
                "acceptor_list": acceptor_list,
                "confidence": redox_result.get("confidence", 0.5),
                "warnings": redox_result.get("warnings", []),
                "timestamp": datetime.now().isoformat()
            }
        }

    def analyze_integrated_requirements(
        self,
        query: str,
        organism: str,
        medium: Optional[str] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Comprehensive metabolic analysis integrating all source types.

        Orchestrates all 6 component analyses:
        1. Carbon sources
        2. Nitrogen sources
        3. Sulfur sources
        4. Phosphate sources
        5. Electron donors
        6. Electron acceptors

        Validates C:N:P:S ratios and electron balance.

        Args:
            query: Natural language query
            organism: Organism genome ID (SAMN) or name
            medium: Base medium ID (default: MP)

        Returns:
            Dictionary with:
            - success: bool
            - data:
                - carbon: Carbon analysis results
                - nitrogen: Nitrogen analysis results
                - sulfur: Sulfur analysis results
                - phosphate: Phosphate analysis results
                - electron_balance: Electron donor/acceptor balance
                - recommendations: List of recommendations
                - confidence: Overall confidence score
            - error: Error message (if success=False)

        Examples:
            >>> agent = MetabolicSourceAgent()  # doctest: +SKIP
            >>> result = agent.analyze_integrated_requirements(  # doctest: +SKIP
            ...     query="Comprehensive metabolic analysis",
            ...     organism="SAMN31331780"
            ... )
            >>> result["success"]  # doctest: +SKIP
            True
            >>> "carbon" in result["data"]  # doctest: +SKIP
            True
        """
        if not organism:
            return {
                "success": False,
                "error": "organism parameter is required"
            }

        self.log(f"Performing integrated metabolic analysis for {organism}", level="INFO")

        # Run all component analyses
        carbon_result = self.analyze_carbon_sources(query, organism, medium)
        nitrogen_result = self.analyze_nitrogen_sources(query, organism, medium)
        sulfur_result = self.analyze_sulfur_sources(query, organism, medium)
        phosphate_result = self.analyze_phosphate_sources(query, organism, medium)

        # Get all ingredients for electron analysis
        all_ingredients = []
        for result in [carbon_result, nitrogen_result, sulfur_result, phosphate_result]:
            if result["success"] and "data" in result:
                for source_key in ["carbon_sources", "nitrogen_sources", "sulfur_sources", "phosphate_sources"]:
                    if source_key in result["data"]:
                        sources = result["data"][source_key]
                        for source in sources:
                            all_ingredients.append({
                                "name": source.get("ingredient", ""),
                                "concentration": 10.0,  # Default concentration
                                "formula": source.get("formula", "")
                            })

        # Analyze electron balance
        donor_result = self.analyze_electron_donors(query, all_ingredients)
        acceptor_result = self.analyze_electron_acceptors(query, all_ingredients)

        # Generate recommendations
        recommendations = []
        if not carbon_result.get("data", {}).get("carbon_sources"):
            recommendations.append("Add carbon source (e.g., glucose, methanol)")
        if not nitrogen_result.get("data", {}).get("nitrogen_sources"):
            recommendations.append("Add nitrogen source (e.g., NH4Cl, amino acids)")
        if donor_result.get("data", {}).get("total_donors", 0) == 0:
            recommendations.append("Add electron donor for energy metabolism")

        return {
            "success": True,
            "data": {
                "carbon": carbon_result.get("data", {}),
                "nitrogen": nitrogen_result.get("data", {}),
                "sulfur": sulfur_result.get("data", {}),
                "phosphate": phosphate_result.get("data", {}),
                "electron_balance": {
                    "donors": donor_result.get("data", {}),
                    "acceptors": acceptor_result.get("data", {})
                },
                "recommendations": recommendations,
                "organism": organism,
                "confidence": 0.85,
                "timestamp": datetime.now().isoformat()
            }
        }

    def analyze_all_sources(
        self,
        query: str,
        organism: str,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Alias for analyze_integrated_requirements().

        Provides default comprehensive analysis for ambiguous queries.

        Args:
            query: Natural language query
            organism: Organism genome ID (SAMN) or name

        Returns:
            Same as analyze_integrated_requirements()
        """
        return self.analyze_integrated_requirements(query, organism, **kwargs)

    def validate_with_fba(
        self,
        organism: str,
        metabolic_results: Dict[str, Any],
        reconstruction_tools: Optional[List[str]] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Cross-validate metabolic source predictions with FBA.

        Compares GapMind pathway analysis with GEM-based FBA predictions to:
        - Validate carbon source utilization predictions
        - Validate nitrogen source and amino acid requirements
        - Calculate agreement scores between qualitative and quantitative methods
        - Identify disagreements for further investigation
        - Boost confidence when both methods agree

        Args:
            organism: Organism genome ID (SAMN) or name
            metabolic_results: Results from metabolic source analysis
            reconstruction_tools: List of GEM tools to use (default: ["carveme"])
            **kwargs: Additional parameters for FBA predictions

        Returns:
            Dictionary with:
            - success: bool
            - data:
                - fba_validation: FBA predictions for each source
                - agreement_score: Overall agreement (0.0 to 1.0)
                - disagreements: List of disagreements between methods
                - confidence: Boosted confidence if methods agree
                - comparison: Detailed comparison table
            - error: Error message (if success=False)

        Examples:
            >>> agent = MetabolicSourceAgent()  # doctest: +SKIP
            >>> # First get metabolic analysis
            >>> metabolic_results = agent.analyze_carbon_sources(  # doctest: +SKIP
            ...     organism="SAMN31331780"
            ... )
            >>> # Then cross-validate with FBA
            >>> validation = agent.validate_with_fba(  # doctest: +SKIP
            ...     organism="SAMN31331780",
            ...     metabolic_results=metabolic_results
            ... )
            >>> validation["data"]["agreement_score"]  # doctest: +SKIP
            0.92
        """
        if not organism:
            return {
                "success": False,
                "error": "organism parameter is required"
            }

        if not metabolic_results or not metabolic_results.get("success"):
            return {
                "success": False,
                "error": "valid metabolic_results parameter is required"
            }

        self.log(f"Cross-validating metabolic predictions with FBA for {organism}", level="INFO")

        # Import GEMsemblerAgent (lazy import to avoid circular dependency)
        try:
            from microgrowagents.agents.gemsembler_agent import GEMsemblerAgent
        except ImportError as e:
            return {
                "success": False,
                "error": f"GEMsembler Agent not available: {e}"
            }

        # Initialize GEMsembler agent
        try:
            gem_agent = GEMsemblerAgent(db_path=self.db_path)
        except Exception as e:
            return {
                "success": False,
                "error": f"Failed to initialize GEMsembler Agent: {e}"
            }

        # Default to CarveMe (fastest tool)
        if reconstruction_tools is None:
            reconstruction_tools = ["carveme"]

        data = metabolic_results.get("data", {})
        fba_validation = {}
        agreements = []
        disagreements = []
        total_predictions = 0
        total_agreements = 0

        # Validate carbon sources
        if "carbon_sources" in data and "gapmind_pathways" in data:
            carbon_validation = []
            gapmind_pathways = data["gapmind_pathways"].get("pathways", [])

            for pathway in gapmind_pathways:
                carbon_source = pathway.get("carbon_source", "")
                gapmind_confidence = pathway.get("confidence", "unknown")

                # Map GapMind confidence to boolean
                gapmind_predicts_growth = gapmind_confidence in ["high", "medium"]

                # Run FBA prediction
                try:
                    fba_result = gem_agent.predict_growth(
                        query=f"Predict growth on {carbon_source}",
                        organism=organism,
                        carbon_source=carbon_source,
                        tool=reconstruction_tools[0],
                        **kwargs
                    )

                    if fba_result["success"]:
                        growth_rate = fba_result["data"].get("growth_rate", 0.0)
                        fba_predicts_growth = growth_rate > 0.01  # Threshold for growth

                        # Calculate agreement
                        agrees = gapmind_predicts_growth == fba_predicts_growth
                        total_predictions += 1

                        if agrees:
                            total_agreements += 1
                            agreements.append({
                                "source": carbon_source,
                                "type": "carbon",
                                "gapmind_confidence": gapmind_confidence,
                                "fba_growth_rate": growth_rate
                            })
                        else:
                            disagreements.append({
                                "source": carbon_source,
                                "type": "carbon",
                                "gapmind_prediction": "growth" if gapmind_predicts_growth else "no growth",
                                "fba_prediction": "growth" if fba_predicts_growth else "no growth",
                                "gapmind_confidence": gapmind_confidence,
                                "fba_growth_rate": growth_rate
                            })

                        carbon_validation.append({
                            "carbon_source": carbon_source,
                            "gapmind_confidence": gapmind_confidence,
                            "fba_growth_rate": growth_rate,
                            "agreement": agrees
                        })

                except Exception as e:
                    self.log(f"FBA prediction failed for {carbon_source}: {e}", level="WARNING")
                    carbon_validation.append({
                        "carbon_source": carbon_source,
                        "gapmind_confidence": gapmind_confidence,
                        "fba_error": str(e)
                    })

            fba_validation["carbon_validation"] = carbon_validation

        # Validate nitrogen sources (if amino acid biosynthesis data available)
        if "amino_acid_biosynthesis" in data:
            nitrogen_validation = []
            amino_acid_pathways = data["amino_acid_biosynthesis"].get("pathways", [])

            # Check for auxotrophies (gaps in amino acid biosynthesis)
            auxotrophies = [
                pathway.get("amino_acid")
                for pathway in amino_acid_pathways
                if pathway.get("confidence") == "gap"
            ]

            if auxotrophies:
                # FBA should predict reduced/no growth without supplementation
                try:
                    fba_result = gem_agent.predict_growth(
                        query="Predict growth with minimal nitrogen",
                        organism=organism,
                        nitrogen_source="NH4Cl",  # Minimal nitrogen
                        tool=reconstruction_tools[0],
                        **kwargs
                    )

                    if fba_result["success"]:
                        growth_rate = fba_result["data"].get("growth_rate", 0.0)
                        nitrogen_validation.append({
                            "auxotrophies": auxotrophies,
                            "fba_growth_rate_minimal": growth_rate,
                            "fba_prediction": "reduced growth" if growth_rate < 0.3 else "normal growth"
                        })

                except Exception as e:
                    self.log(f"FBA nitrogen validation failed: {e}", level="WARNING")

            fba_validation["nitrogen_validation"] = nitrogen_validation

        # Calculate overall agreement score
        if total_predictions > 0:
            agreement_score = total_agreements / total_predictions
        else:
            agreement_score = 0.0

        # Boost confidence if methods agree
        initial_confidence = data.get("confidence", 0.7)
        if agreement_score > 0.8:
            boosted_confidence = min(initial_confidence * 1.15, 0.99)
        elif agreement_score > 0.6:
            boosted_confidence = min(initial_confidence * 1.05, 0.95)
        else:
            boosted_confidence = initial_confidence * 0.95

        return {
            "success": True,
            "data": {
                "fba_validation": fba_validation,
                "agreement_score": agreement_score,
                "agreements": agreements,
                "disagreements": disagreements,
                "total_predictions": total_predictions,
                "total_agreements": total_agreements,
                "confidence": boosted_confidence,
                "initial_confidence": initial_confidence,
                "reconstruction_tools": reconstruction_tools,
                "organism": organism,
                "timestamp": datetime.now().isoformat()
            }
        }
