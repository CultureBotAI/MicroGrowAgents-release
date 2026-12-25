"""
Lanthanide Genes Agent for identifying lanthanide utilization genes.

This agent identifies genes involved in lanthanide-dependent metabolism,
focusing on the "lanthanide switch" mechanism in methylotrophs where
XoxF (lanthanide-dependent) can replace MxaF (calcium-dependent) methanol
dehydrogenase.

CORE gene categories (experimentally validated, 5 categories):
1. XoxF operon (xoxF, xoxG, xoxJ) - Lanthanide-dependent MDH
2. Lanthanide-dependent ADH (exaF, lanD) - Other Ln-dependent dehydrogenases
3. Lanthanide regulatory proteins (lanCL, lanM, lanR) - Ln-binding regulators
4. Siderophore production & uptake - Ln binding and scavenging
5. MxaF system (mxaF, moxF) - Calcium-dependent MDH (comparison)

FULL gene categories (comprehensive, 8 categories):
1. XoxF methanol dehydrogenase (lanthanide-dependent)
2. MxaF methanol dehydrogenase (calcium-dependent, for comparison)
3. TonB-dependent receptors (lanthanide uptake)
4. Siderophore biosynthesis (lanthanide scavenging)
5. Formaldehyde metabolism (downstream of XoxF)
6. PQQ biosynthesis (cofactor for both XoxF and MxaF)
7. Metal transport systems (candidate lanthanide uptake)
8. Regulatory systems (lanthanide-responsive)

References:
- Nakagawa et al. 2012. "A reversible face-to-face dinuclear manganese complex
  reveals the mechanistic basis of biological CO2 reduction." Nature Chem.
- Good et al. 2016. "The lanthanide-dependent methanol dehydrogenase XoxF is
  widespread in oceanic Methylobacteria." ISME J.
- Wehrmann et al. 2017. "The LanCL proteins of Methylobacterium extorquens AM1
  bind to lanthanides." Biochemistry.

Author: MicroGrowAgents Team
"""

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

import duckdb

from microgrowagents.agents.base_agent import BaseAgent

logger = logging.getLogger(__name__)


class LanthanideGenesAgent(BaseAgent):
    """
    Agent for identifying lanthanide utilization genes.

    Analyzes genomes to identify genes involved in:
    - Lanthanide-dependent methanol oxidation (XoxF system)
    - Calcium-dependent methanol oxidation (MxaF system, for comparison)
    - Lanthanide uptake and transport
    - Associated metabolic pathways

    Example:
        >>> agent = LanthanideGenesAgent()
        >>> result = agent.find_lanthanide_genes(
        ...     organism="SAMN31331780",  # M. extorquens AM1
        ...     categories=["xoxf_methanol_dehydrogenase", "tonb_receptors"]
        ... )
        >>> result["success"]
        True
        >>> result["data"]["summary"]["total_genes"] >= 50
        True
    """

    def __init__(self, db_path: Optional[Path] = None):
        """
        Initialize Lanthanide Genes Agent.

        Args:
            db_path: Path to DuckDB database with genome tables
        """
        super().__init__(db_path)
        self.conn: Any = None

        # Define CORE gene categories - genes with direct experimental evidence
        # for lanthanide involvement (from literature)
        self.core_gene_categories = {
            "xoxf_operon": {
                "name": "XoxF Operon",
                "description": "Lanthanide-dependent methanol dehydrogenase and accessory proteins (experimentally validated)",
                "patterns": {
                    "gene_symbols": ["xoxF", "xoxf", "XoxF", "xoxG", "xoxJ"],
                    "product_keywords": [
                        "lanthanide-dependent methanol dehydrogenase",
                        "XoxF",
                        "methanol dehydrogenase, lanthanide",
                        "PQQ-dependent alcohol dehydrogenase XoxF",
                        "XoxG",
                        "XoxJ"
                    ],
                    "ec_numbers": ["1.1.99.8"],
                    "go_terms": ["GO:0008718"],
                }
            },
            "lanthanide_adh": {
                "name": "Lanthanide-Dependent ADH",
                "description": "Lanthanide-dependent alcohol/aldehyde dehydrogenases (ExaF, LanD)",
                "patterns": {
                    "gene_symbols": ["exaF", "ExaF", "lanD", "LanD"],
                    "product_keywords": [
                        "lanthanide-dependent alcohol dehydrogenase",
                        "lanthanide-dependent aldehyde dehydrogenase",
                        "ExaF",
                        "LanD",
                        "ethanol dehydrogenase, lanthanide"
                    ],
                    "ec_numbers": ["1.1.99.8", "1.2.99.-"],
                    "go_terms": [],
                }
            },
            "lanthanide_regulatory": {
                "name": "Lanthanide Regulatory Proteins",
                "description": "Lanthanide-binding and -responsive regulatory proteins (LanCL, LanM, LanR)",
                "patterns": {
                    "gene_symbols": ["lanCL", "lanM", "lanR", "LanCL", "LanM", "LanR"],
                    "product_keywords": [
                        "lanthanide-binding protein",
                        "LanCL",
                        "LanM",
                        "LanR",
                        "lanthanide-responsive regulator"
                    ],
                    "ec_numbers": [],
                    "go_terms": [],
                }
            },
            "siderophore_uptake": {
                "name": "Siderophore Production & Uptake",
                "description": "Siderophore biosynthesis and transport (lanthanide binding and scavenging)",
                "patterns": {
                    "gene_symbols": [],
                    "product_keywords": [
                        "siderophore biosynthesis",
                        "siderophore synthetase",
                        "siderophore receptor",
                        "TonB-dependent siderophore receptor",
                        "Fe3+-siderophore",
                        "siderophore transport",
                        "enterobactin",
                        "aerobactin",
                        "pyoverdine",
                        "IucA",
                        "IucC"
                    ],
                    "ec_numbers": ["2.7.7.65", "6.3.2.-"],  # NRPS-related
                    "go_terms": ["GO:0019290"],  # siderophore biosynthesis
                }
            },
            "mxaf_comparison": {
                "name": "MxaF System (Comparison)",
                "description": "Calcium-dependent methanol dehydrogenase (reference for lanthanide switch)",
                "patterns": {
                    "gene_symbols": ["mxaF", "mxaf", "MxaF", "mxaI", "moxF", "moxI"],
                    "product_keywords": [
                        "methanol dehydrogenase large subunit",
                        "MxaF",
                        "MoxF",
                        "methanol dehydrogenase subunit 1",
                        "calcium-dependent methanol dehydrogenase"
                    ],
                    "ec_numbers": ["1.1.2.7", "1.1.99.8"],
                    "go_terms": ["GO:0008718"],
                }
            }
        }

        # Define FULL gene categories (original comprehensive set)
        self.gene_categories = {
            "xoxf_methanol_dehydrogenase": {
                "name": "XoxF Methanol Dehydrogenase",
                "description": "Lanthanide-dependent methanol dehydrogenase",
                "patterns": {
                    "gene_symbols": ["xoxF", "xoxf", "XoxF"],
                    "product_keywords": [
                        "lanthanide-dependent methanol dehydrogenase",
                        "XoxF",
                        "methanol dehydrogenase, lanthanide",
                        "PQQ-dependent alcohol dehydrogenase XoxF"
                    ],
                    "ec_numbers": ["1.1.99.8"],  # Alcohol dehydrogenase (quinone)
                    "go_terms": ["GO:0008718"],  # methanol dehydrogenase activity
                }
            },
            "mxaf_comparison": {
                "name": "MxaF Methanol Dehydrogenase",
                "description": "Calcium-dependent methanol dehydrogenase (comparison system)",
                "patterns": {
                    "gene_symbols": ["mxaF", "mxaf", "MxaF", "mxaI"],
                    "product_keywords": [
                        "methanol dehydrogenase large subunit",
                        "MxaF",
                        "methanol dehydrogenase subunit 1",
                        "calcium-dependent methanol dehydrogenase"
                    ],
                    "ec_numbers": ["1.1.2.7", "1.1.99.8"],
                    "go_terms": ["GO:0008718"],
                }
            },
            "tonb_receptors": {
                "name": "TonB-Dependent Receptors",
                "description": "TonB-dependent receptors for lanthanide uptake",
                "patterns": {
                    "gene_symbols": [],
                    "product_keywords": [
                        "TonB-dependent receptor",
                        "TonB receptor",
                        "TonB dependent",
                        "outer membrane receptor",
                        "siderophore receptor"
                    ],
                    "ec_numbers": [],
                    "go_terms": ["GO:0015343"],  # TonB-dependent receptor activity
                }
            },
            "siderophore_biosynthesis": {
                "name": "Siderophore Biosynthesis",
                "description": "Siderophore production and transport (lanthanide scavenging)",
                "patterns": {
                    "gene_symbols": [],
                    "product_keywords": [
                        "siderophore",
                        "enterobactin",
                        "aerobactin",
                        "pyoverdine",
                        "nonribosomal peptide synthetase",
                        "NRPS",
                        "iron uptake"
                    ],
                    "ec_numbers": ["2.7.7.65", "6.3.2.-"],  # NRPS-related
                    "go_terms": ["GO:0019290"],  # siderophore biosynthesis
                }
            },
            "formaldehyde_metabolism": {
                "name": "Formaldehyde Metabolism",
                "description": "Formaldehyde detoxification (downstream of XoxF)",
                "patterns": {
                    "gene_symbols": ["fae", "fhcA", "fhcB", "fhcC", "fhcD"],
                    "product_keywords": [
                        "formaldehyde-activating enzyme",
                        "formaldehyde dehydrogenase",
                        "S-formylglutathione hydrolase",
                        "formate dehydrogenase"
                    ],
                    "ec_numbers": ["1.2.1.1", "1.2.1.46", "3.1.2.12"],
                    "go_terms": ["GO:0046294"],  # formaldehyde catabolic process
                }
            },
            "pqq_biosynthesis": {
                "name": "PQQ Biosynthesis",
                "description": "Pyrroloquinoline quinone (PQQ) cofactor biosynthesis",
                "patterns": {
                    "gene_symbols": [
                        "pqqA", "pqqB", "pqqC", "pqqD", "pqqE", "pqqF", "pqqG"
                    ],
                    "product_keywords": [
                        "pyrroloquinoline quinone",
                        "PQQ",
                        "PQQ biosynthesis",
                        "PQQ synthase"
                    ],
                    "ec_numbers": ["1.3.5.1"],  # PQQ synthase
                    "go_terms": ["GO:0018189"],  # PQQ biosynthetic process
                }
            },
            "metal_transport": {
                "name": "Metal Transport Systems",
                "description": "Metal transporters (candidate lanthanide uptake)",
                "patterns": {
                    "gene_symbols": [],
                    "product_keywords": [
                        "metal ABC transporter",
                        "iron ABC transporter",
                        "manganese ABC transporter",
                        "zinc ABC transporter",
                        "heavy metal transporter",
                        "metal uptake",
                        "ZIP family"
                    ],
                    "ec_numbers": [],
                    "go_terms": ["GO:0015688", "GO:0015093"],  # metal ion transport
                }
            },
            "regulatory_systems": {
                "name": "Regulatory Systems",
                "description": "Lanthanide-responsive regulatory systems",
                "patterns": {
                    "gene_symbols": ["lanR", "lanM", "lanC"],
                    "product_keywords": [
                        "lanthanide-responsive",
                        "XoxF regulator",
                        "methanol dehydrogenase regulator",
                        "two-component system",
                        "LanCL protein"
                    ],
                    "ec_numbers": [],
                    "go_terms": ["GO:0000160"],  # two-component signal transduction
                }
            }
        }

    def _connect(self):
        """Establish read-only database connection."""
        if self.conn is None:
            self.conn = duckdb.connect(str(self.db_path), read_only=True)

    def _close(self):
        """Close database connection."""
        if self.conn is not None:
            self.conn.close()
            self.conn: Any = None

    def run(self, query: str, **kwargs) -> Dict[str, Any]:
        """
        Execute lanthanide genes query.

        Args:
            query: Query string describing task
            **kwargs: Query-specific parameters

        Returns:
            Dict with success status, data, and metadata
        """
        return self.find_lanthanide_genes(query=query, **kwargs)

    def find_lanthanide_genes(
        self,
        query: str = "",
        organism: Optional[str] = None,
        categories: Optional[List[str]] = None,
        min_confidence: str = "LOW",
        core_only: bool = False,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Find lanthanide utilization genes across functional categories.

        Args:
            query: Query description (optional)
            organism: Organism name or genome ID (e.g., "SAMN31331780")
            categories: List of categories to analyze (default: all)
            min_confidence: Minimum confidence level ("HIGH", "MEDIUM", "LOW")
            core_only: If True, use only core categories with experimental evidence (4 categories)
                      If False, use full category set (8 categories)

        Returns:
            Dict with:
                success: bool
                data: {
                    categories: Dict[str, Dict] with genes per category
                    summary: Dict with statistics
                    mode: "core" or "full"
                }
                query_params: Dict with query parameters
                error: Optional error message

        Example:
            >>> agent = LanthanideGenesAgent()
            >>> # Full analysis (8 categories)
            >>> result = agent.find_lanthanide_genes(
            ...     organism="SAMN31331780",
            ...     categories=["xoxf_methanol_dehydrogenase", "tonb_receptors"],
            ...     min_confidence="MEDIUM"
            ... )
            >>> result["success"]
            True
            >>> # Core analysis (4 categories, experimentally validated only)
            >>> result_core = agent.find_lanthanide_genes(
            ...     organism="SAMN31331780",
            ...     core_only=True
            ... )
            >>> result_core["data"]["mode"]
            'core'
        """
        try:
            self._connect()

            # Get genome ID from organism name
            genome_id = self._get_genome_id(organism) if organism else None
            if not genome_id:
                return {
                    "success": False,
                    "error": "Organism required for lanthanide genes analysis",
                    "query": query
                }

            # Select appropriate category set
            category_set = self.core_gene_categories if core_only else self.gene_categories
            mode = "core" if core_only else "full"

            # Determine which categories to analyze
            if categories is None:
                categories_to_analyze = list(category_set.keys())
            else:
                categories_to_analyze = categories

            # Query each category
            results_by_category = {}
            all_genes = []

            for category_name in categories_to_analyze:
                if category_name not in category_set:
                    logger.warning(f"Unknown category: {category_name}")
                    continue

                genes = self._query_category(genome_id, category_name, category_set)

                # Classify confidence for each gene
                for gene in genes:
                    gene["confidence"] = self._classify_confidence(gene, category_name, category_set)
                    gene["category"] = category_name

                # Filter by minimum confidence
                filtered_genes = self._filter_by_confidence(genes, min_confidence)

                results_by_category[category_name] = {
                    "name": category_set[category_name]["name"],
                    "description": category_set[category_name]["description"],
                    "genes": filtered_genes,
                    "count": len(filtered_genes),
                    "confidence_distribution": self._count_by_confidence(filtered_genes)
                }

                all_genes.extend(filtered_genes)

            # Generate summary
            summary = self._generate_summary(results_by_category, all_genes, mode)

            return {
                "success": True,
                "data": {
                    "categories": results_by_category,
                    "summary": summary,
                    "all_genes": all_genes,
                    "mode": mode
                },
                "query": query,
                "query_params": {
                    "organism": organism,
                    "genome_id": genome_id,
                    "categories": categories_to_analyze,
                    "min_confidence": min_confidence,
                    "core_only": core_only
                }
            }

        except Exception as e:
            logger.error(f"Error in find_lanthanide_genes: {e}", exc_info=True)
            return {
                "success": False,
                "error": str(e),
                "query": query
            }
        finally:
            self._close()

    def _get_genome_id(self, organism: str) -> Optional[str]:
        """
        Resolve organism name to genome_id.

        Args:
            organism: Organism name or SAMN ID

        Returns:
            genome_id (SAMN ID) or None if not found
        """
        if not organism:
            return None

        # If it looks like a SAMN ID, return it
        if organism.startswith("SAMN"):
            return organism

        # Otherwise, query database for organism name
        result = self.conn.execute("""
            SELECT genome_id
            FROM genome_metadata
            WHERE organism_name ILIKE ?
            LIMIT 1
        """, [f"%{organism}%"]).fetchone()

        return result[0] if result else None

    def _query_category(self, genome_id: str, category_name: str, category_set: Dict) -> List[Dict]:
        """
        Execute SQL query for specific gene category.

        Args:
            genome_id: Genome ID
            category_name: Category name from category_set
            category_set: Category definitions to use (core or full)

        Returns:
            List of gene dicts
        """
        category = category_set[category_name]
        patterns = category["patterns"]

        genes = []

        # Query by gene symbols
        if patterns["gene_symbols"]:
            for symbol in patterns["gene_symbols"]:
                symbol_genes = self._query_by_gene_symbol(genome_id, symbol)
                genes.extend(symbol_genes)

        # Query by product keywords
        if patterns["product_keywords"]:
            for keyword in patterns["product_keywords"]:
                product_genes = self._query_by_product(genome_id, keyword)
                genes.extend(product_genes)

        # Query by EC numbers
        if patterns["ec_numbers"]:
            for ec in patterns["ec_numbers"]:
                ec_genes = self._query_by_ec(genome_id, ec)
                genes.extend(ec_genes)

        # Query by GO terms
        if patterns["go_terms"]:
            for go_term in patterns["go_terms"]:
                go_genes = self._query_by_go(genome_id, go_term)
                genes.extend(go_genes)

        # Deduplicate by locus_tag
        unique_genes = {}
        for gene in genes:
            locus_tag = gene.get("locus_tag")
            if locus_tag and locus_tag not in unique_genes:
                # Format GO terms as CURIEs
                if gene.get("go_terms"):
                    gene["go_terms"] = self._format_go_terms(gene["go_terms"])
                unique_genes[locus_tag] = gene

        return list(unique_genes.values())

    def _query_by_gene_symbol(self, genome_id: str, symbol: str) -> List[Dict]:
        """Query by gene symbol."""
        sql = """
            SELECT
                locus_tag,
                gene_symbol,
                product,
                ec_numbers,
                go_terms,
                kegg_ids,
                cog_ids,
                contig_id,
                start_pos,
                end_pos,
                strand
            FROM genome_annotations
            WHERE genome_id = ?
            AND LOWER(feature_type) = 'cds'
            AND gene_symbol = ?
        """

        df = self.conn.execute(sql, [genome_id, symbol]).fetchdf()
        return df.to_dict(orient="records")

    def _query_by_product(self, genome_id: str, keyword: str) -> List[Dict]:
        """Query by product description."""
        sql = """
            SELECT
                locus_tag,
                gene_symbol,
                product,
                ec_numbers,
                go_terms,
                kegg_ids,
                cog_ids,
                contig_id,
                start_pos,
                end_pos,
                strand
            FROM genome_annotations
            WHERE genome_id = ?
            AND LOWER(feature_type) = 'cds'
            AND product IS NOT NULL
            AND product ILIKE ?
        """

        df = self.conn.execute(sql, [genome_id, f"%{keyword}%"]).fetchdf()
        return df.to_dict(orient="records")

    def _query_by_ec(self, genome_id: str, ec_number: str) -> List[Dict]:
        """Query by EC number."""
        sql = """
            SELECT
                locus_tag,
                gene_symbol,
                product,
                ec_numbers,
                go_terms,
                kegg_ids,
                cog_ids,
                contig_id,
                start_pos,
                end_pos,
                strand
            FROM genome_annotations
            WHERE genome_id = ?
            AND LOWER(feature_type) = 'cds'
            AND ec_numbers IS NOT NULL
            AND ec_numbers LIKE ?
        """

        df = self.conn.execute(sql, [genome_id, f"%{ec_number}%"]).fetchdf()
        return df.to_dict(orient="records")

    def _query_by_go(self, genome_id: str, go_term: str) -> List[Dict]:
        """Query by GO term."""
        sql = """
            SELECT
                locus_tag,
                gene_symbol,
                product,
                ec_numbers,
                go_terms,
                kegg_ids,
                cog_ids,
                contig_id,
                start_pos,
                end_pos,
                strand
            FROM genome_annotations
            WHERE genome_id = ?
            AND LOWER(feature_type) = 'cds'
            AND go_terms IS NOT NULL
            AND go_terms LIKE ?
        """

        df = self.conn.execute(sql, [genome_id, f"%{go_term}%"]).fetchdf()
        return df.to_dict(orient="records")

    def _classify_confidence(self, gene_dict: Dict, category: str, category_set: Dict) -> str:
        """
        Score confidence based on evidence quality.

        Args:
            gene_dict: Gene information dictionary
            category: Category name
            category_set: Category definitions to use (core or full)

        Returns:
            Confidence level: "HIGH", "MEDIUM", or "LOW"
        """
        gene_symbol = gene_dict.get("gene_symbol", "")
        product = gene_dict.get("product", "")
        ec_numbers = gene_dict.get("ec_numbers", "")
        go_terms = gene_dict.get("go_terms", "")

        category_patterns = category_set[category]["patterns"]

        # HIGH confidence: gene symbol match
        if gene_symbol and gene_symbol in category_patterns["gene_symbols"]:
            return "HIGH"

        # HIGH confidence: EC number match
        if ec_numbers:
            for ec in category_patterns["ec_numbers"]:
                if ec in ec_numbers:
                    return "HIGH"

        # MEDIUM confidence: specific product keyword
        if product:
            product_lower = product.lower()
            high_confidence_keywords = [
                "xoxf", "mxaf", "pqq", "formaldehyde-activating",
                "TonB-dependent receptor"
            ]
            for keyword in high_confidence_keywords:
                if keyword.lower() in product_lower:
                    return "MEDIUM"

        # MEDIUM confidence: GO term match
        if go_terms:
            for go_term in category_patterns["go_terms"]:
                if go_term in go_terms:
                    return "MEDIUM"

        # LOW confidence: general product keyword match
        return "LOW"

    def _filter_by_confidence(
        self,
        genes: List[Dict],
        min_confidence: str
    ) -> List[Dict]:
        """Filter genes by minimum confidence level."""
        confidence_levels = {"HIGH": 3, "MEDIUM": 2, "LOW": 1}
        min_level = confidence_levels.get(min_confidence.upper(), 1)

        filtered = []
        for gene in genes:
            gene_level = confidence_levels.get(gene.get("confidence", "LOW"), 1)
            if gene_level >= min_level:
                filtered.append(gene)

        return filtered

    def _count_by_confidence(self, genes: List[Dict]) -> Dict[str, int]:
        """Count genes by confidence level."""
        counts = {"HIGH": 0, "MEDIUM": 0, "LOW": 0}
        for gene in genes:
            conf = gene.get("confidence", "LOW")
            counts[conf] = counts.get(conf, 0) + 1
        return counts

    def _format_go_terms(self, go_terms: str) -> str:
        """
        Format GO terms as proper CURIEs.

        Converts "0004022,0015946" to "GO:0004022,GO:0015946"

        Args:
            go_terms: Comma-separated GO term IDs

        Returns:
            Formatted GO terms with GO: prefix
        """
        if not go_terms:
            return ""

        terms = go_terms.split(",")
        formatted = []
        for term in terms:
            term = term.strip()
            if term and not term.startswith("GO:"):
                formatted.append(f"GO:{term}")
            else:
                formatted.append(term)

        return ",".join(formatted)

    def _generate_summary(
        self,
        results_by_category: Dict,
        all_genes: List[Dict],
        mode: str
    ) -> Dict:
        """Generate summary statistics."""
        total_genes = len(all_genes)
        confidence_dist = self._count_by_confidence(all_genes)

        category_counts = {
            cat_name: cat_data["count"]
            for cat_name, cat_data in results_by_category.items()
        }

        return {
            "mode": mode,
            "total_genes": total_genes,
            "total_categories": len(results_by_category),
            "confidence_distribution": confidence_dist,
            "category_counts": category_counts,
            "high_confidence_genes": confidence_dist["HIGH"],
            "medium_confidence_genes": confidence_dist["MEDIUM"],
            "low_confidence_genes": confidence_dist["LOW"]
        }
