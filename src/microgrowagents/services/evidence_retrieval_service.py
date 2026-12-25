"""
Evidence Retrieval Service.

Orchestrates evidence retrieval from PDFs, abstracts, and literature.
Replaces hardcoded knowledge with automatic PDF reading and web search.
"""

from pathlib import Path
from typing import Any, Dict, Optional
import re
import logging
import sqlite3
import json
import hashlib
from datetime import datetime, timedelta

from microgrowagents.services.doi_mapping_service import DOIMappingService
from microgrowagents.extractors.evidence_snippet_extractor import (
    EvidenceSnippetExtractor
)
from microgrowagents.agents.literature_agent import LiteratureAgent
from microgrowagents.failures import (
    capture_degraded_operations,
    report_degraded_operation,
)

logger = logging.getLogger(__name__)


class EvidenceRetrievalService:
    """
    Retrieve evidence from PDFs, abstracts, and literature.

    Capabilities:
    1. Query 122 PDF markdown files for trace cofactor evidence
    2. Extract Kd values from PDFs using regex patterns
    3. Search for biosynthesis pathway mentions
    4. Web search fallback when local PDFs insufficient

    Examples:
        >>> service = EvidenceRetrievalService()
        >>> result = service.query_pdfs_for_cofactor_evidence("PQQ")
        >>> result["evidence_found"]
        True
        >>> result = service.query_pdfs_for_kd_values("citrate", "Nd3+")
        >>> len(result["kd_values"]) > 0
        True
    """

    CACHE_FILE = "data/cache/evidence_cache.sqlite"
    CACHE_EXPIRATION_DAYS = 7  # PDFs don't change often

    # Regex patterns for Kd value extraction
    KD_PATTERNS = [
        # Kd = 1e-7, Kd: 1.5e-12, etc.
        r"Kd[:\s=]+(\d+\.?\d*\s*[eE][-+]?\d+)",
        # Kd = 10^-7, Kd: 10^-12, etc.
        r"Kd[:\s=]+(\d+\.?\d*\s*[×x]\s*10\^?[-−]?\d+)",
        # dissociation constant of 1.5 × 10^-7 M
        r"dissociation constant[:\s]+(\d+\.?\d*\s*[×x]\s*10\^?[-−]?\d+)",
        # Kd value of 1e-7 M
        r"Kd value[:\s]+of[:\s]+(\d+\.?\d*\s*[eE][-+]?\d+)",
        # binding constant 1.5e-7
        r"binding constant[:\s]+(\d+\.?\d*\s*[eE][-+]?\d+)",
    ]

    # Keywords for biosynthesis search
    BIOSYNTHESIS_KEYWORDS = [
        "biosynthesis", "biosynthetic", "pathway",
        "gene", "operon", "enzyme", "synthesis"
    ]

    def __init__(
        self,
        pdf_dir: Optional[Path] = None,
        abstract_dir: Optional[Path] = None,
        literature_agent: Optional[LiteratureAgent] = None
    ):
        """
        Initialize evidence retrieval service.

        Args:
            pdf_dir: Directory containing PDF markdown files (default: data/pdfs)
            abstract_dir: Directory containing abstract markdown files (default: data/abstracts)
            literature_agent: LiteratureAgent instance (optional)
        """
        self.pdf_dir = pdf_dir or Path("data/pdfs")
        self.abstract_dir = abstract_dir or Path("data/abstracts")

        # Initialize infrastructure
        self.doi_mapper = DOIMappingService(self.pdf_dir, self.abstract_dir)
        self.snippet_extractor = EvidenceSnippetExtractor()
        self.literature_agent = literature_agent or LiteratureAgent()

        # Initialize cache
        self._init_cache()

    def _init_cache(self) -> None:
        """Initialize SQLite cache for query results."""
        cache_path = Path(self.CACHE_FILE)
        cache_path.parent.mkdir(parents=True, exist_ok=True)

        conn = sqlite3.connect(str(cache_path))
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS evidence_cache (
                cache_key TEXT PRIMARY KEY,
                query_type TEXT,
                ingredient TEXT,
                organism TEXT,
                result TEXT,
                created_at TEXT
            )
        """)

        conn.commit()
        conn.close()

    def _get_cache_key(self, query_type: str, ingredient: str, organism: Optional[str] = None, **kwargs) -> str:
        """
        Generate cache key for query.

        Args:
            query_type: Type of query (cofactor/kd/biosynthesis)
            ingredient: Ingredient name
            organism: Organism name (optional)
            **kwargs: Additional parameters

        Returns:
            Cache key (hash)
        """
        # Create deterministic string from parameters
        params = {
            "query_type": query_type,
            "ingredient": ingredient,
            "organism": organism or "",
            **kwargs
        }
        params_str = json.dumps(params, sort_keys=True)
        return hashlib.md5(params_str.encode()).hexdigest()

    def _get_cached_result(self, cache_key: str) -> Optional[Dict[str, Any]]:
        """
        Get cached result if available and not expired.

        Args:
            cache_key: Cache key

        Returns:
            Cached result or None
        """
        conn = sqlite3.connect(self.CACHE_FILE)
        cursor = conn.cursor()

        cursor.execute(
            "SELECT result, created_at FROM evidence_cache WHERE cache_key = ?",
            (cache_key,)
        )
        row = cursor.fetchone()
        conn.close()

        if not row:
            return None

        result_json, created_at = row

        # Check expiration
        created_time = datetime.fromisoformat(created_at)
        if datetime.now() - created_time > timedelta(days=self.CACHE_EXPIRATION_DAYS):
            return None

        return json.loads(result_json)

    def _cache_result(
        self,
        cache_key: str,
        query_type: str,
        ingredient: str,
        organism: Optional[str],
        result: Dict[str, Any]
    ) -> None:
        """
        Cache query result.

        Args:
            cache_key: Cache key
            query_type: Query type
            ingredient: Ingredient name
            organism: Organism name
            result: Result to cache
        """
        conn = sqlite3.connect(self.CACHE_FILE)
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT OR REPLACE INTO evidence_cache
            (cache_key, query_type, ingredient, organism, result, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                cache_key,
                query_type,
                ingredient,
                organism or "",
                json.dumps(result),
                datetime.now().isoformat()
            )
        )

        conn.commit()
        conn.close()

    def query_pdfs_for_cofactor_evidence(
        self,
        ingredient: str,
        organism: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Search 122 PDF markdown files for trace cofactor evidence.

        Searches for ingredient mentions in PDF texts and extracts
        relevant snippets with concentration values and organism context.

        Args:
            ingredient: Ingredient name (e.g., "PQQ", "biotin")
            organism: Organism name for context (optional)

        Returns:
            {
                "evidence_found": bool,
                "snippets": [{"text": "...", "doi": "...", "confidence": 0.95}],
                "confidence": 0.0-1.0,
                "sources": ["pdf", "abstract"]
            }

        Examples:
            >>> service = EvidenceRetrievalService()
            >>> result = service.query_pdfs_for_cofactor_evidence("PQQ")
            >>> result["evidence_found"]
            True
            >>> len(result["snippets"]) > 0
            True
        """
        # Check cache
        cache_key = self._get_cache_key("cofactor", ingredient, organism)
        cached = self._get_cached_result(cache_key)
        if cached:
            logger.debug(f"Cache hit for cofactor query: {ingredient}")
            return cached

        logger.info(f"Searching PDFs for cofactor evidence: {ingredient}")

        snippets: list[dict[str, Any]] = []
        sources = set()

        # Get all available DOIs
        available_dois = self.doi_mapper.get_available_dois()

        # Search each PDF
        for doi, (file_path, source_type) in available_dois.items():
            try:
                # Read markdown file
                text = file_path.read_text(encoding="utf-8")

                # Check if ingredient mentioned
                if ingredient.lower() not in text.lower():
                    continue

                # Extract snippet using EvidenceSnippetExtractor
                snippet = self.snippet_extractor.extract(
                    text=text,
                    property_value=ingredient,
                    organism=organism,
                    property_name="concentration"
                )

                # Add snippet if value found
                if snippet.contains_value or len(snippet.snippet) > 0:
                    snippets.append({
                        "text": snippet.snippet,
                        "doi": doi,
                        "confidence": snippet.confidence,
                        "source_type": source_type
                    })
                    sources.add(source_type)

            except Exception as e:
                logger.warning(f"Error reading {file_path}: {e}")
                continue

        # Calculate overall confidence
        if snippets:
            # Use max confidence from snippets
            max_confidence = max(s["confidence"] for s in snippets)
        else:
            max_confidence = 0.0

        result = {
            "evidence_found": len(snippets) > 0,
            "snippets": sorted(snippets, key=lambda x: x["confidence"], reverse=True),
            "confidence": max_confidence,
            "sources": list(sources)
        }

        # Cache result
        self._cache_result(cache_key, "cofactor", ingredient, organism, result)

        return result

    def query_pdfs_for_kd_values(
        self,
        chelator: str,
        metal_ion: str,
        use_web_fallback: bool = True
    ) -> Dict[str, Any]:
        """
        Extract Kd values from PDFs using regex patterns.

        Searches for dissociation constant values for chelator-metal binding.
        Falls back to web search if no local PDF evidence found.

        Args:
            chelator: Chelator name (e.g., "citrate", "EDTA")
            metal_ion: Metal ion (e.g., "Nd3+", "Fe3+")
            use_web_fallback: If True, search web when PDFs insufficient

        Returns:
            {
                "kd_values": [
                    {"value": "1e-7", "metal": "Nd3+", "doi": "...", "snippet": "..."}
                ],
                "source": "pdf" or "web"
            }

        Examples:
            >>> service = EvidenceRetrievalService()
            >>> result = service.query_pdfs_for_kd_values("citrate", "Nd3+")
            >>> "kd_values" in result
            True
        """
        # Check cache
        # #976: older cache rows cannot distinguish failed searches from no hits.
        cache_key = self._get_cache_key("kd-v2", chelator, None, metal_ion=metal_ion,
                                        use_web_fallback=use_web_fallback)
        cached = self._get_cached_result(cache_key)
        if cached:
            logger.debug(f"Cache hit for Kd query: {chelator}-{metal_ion}")
            return cached

        with capture_degraded_operations() as failures:
            result = self._find_kd_values(chelator, metal_ion, use_web_fallback)
        if failures:
            result["_degraded_operations"] = [failure.as_dict() for failure in failures]
        else:
            self._cache_result(cache_key, "kd", chelator, None, result)
        return result

    def _find_kd_values(
        self, chelator: str, metal_ion: str, use_web_fallback: bool,
    ) -> Dict[str, Any]:
        """Read local evidence and optionally query literature, reporting failures."""
        logger.info(f"Searching PDFs for Kd values: {chelator}-{metal_ion}")

        kd_values = []

        # Get all available DOIs
        available_dois = self.doi_mapper.get_available_dois()

        # Search each PDF
        for doi, (file_path, source_type) in available_dois.items():
            try:
                # Read markdown file
                text = file_path.read_text(encoding="utf-8")

                # Check if both chelator and metal mentioned
                if chelator.lower() not in text.lower():
                    continue

                # Extract Kd values using regex
                for pattern in self.KD_PATTERNS:
                    matches = re.finditer(pattern, text, re.IGNORECASE)
                    for match in matches:
                        kd_value = match.group(1).strip()

                        # Get surrounding context (200 chars)
                        start = max(0, match.start() - 100)
                        end = min(len(text), match.end() + 100)
                        context = text[start:end]

                        # Verify chelator in context
                        if chelator.lower() in context.lower():
                            kd_values.append({
                                "value": kd_value,
                                "chelator": chelator,
                                "metal": metal_ion,
                                "doi": doi,
                                "snippet": context,
                                "source_type": source_type
                            })

            except (OSError, UnicodeError) as error:
                report_degraded_operation("evidence.read_kd_source", error, path=str(file_path))
                continue

        # Fallback to web search if no local PDF evidence found
        if not kd_values and use_web_fallback:
            logger.info(f"No local Kd values found, searching web for {chelator}-{metal_ion}")
            web_results = self.literature_agent.search_for_kd_values(
                chelator, metal_ion, max_results=3
            )

            # The agent reports expected transport failures; strict failures and
            # programming errors must reach this caller instead of being cached.
            for paper in web_results:
                for kd in paper.get("kd_values", []):
                    kd_values.append({
                        "value": kd["value"],
                        "chelator": chelator,
                        "metal": metal_ion,
                        "doi": paper.get("doi", "unknown"),
                        "snippet": kd["context"],
                        "source_type": "web"
                    })

        result = {
            "kd_values": kd_values,
            "source": "web" if (kd_values and kd_values[0].get("source_type") == "web") else ("pdf" if kd_values else "none")
        }

        return result

    def query_pdfs_for_biosynthesis(
        self,
        ingredient: str,
        organism: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Search for biosynthesis pathway mentions.

        Searches for keywords like "biosynthesis", "biosynthetic pathway",
        and gene names (e.g., pqqA, pqqB).

        Args:
            ingredient: Ingredient name (e.g., "PQQ", "biotin")
            organism: Organism name for context (optional)

        Returns:
            {
                "evidence_found": bool,
                "snippets": [{"text": "...", "doi": "...", "confidence": 0.8}],
                "sources": ["pdf", "abstract"]
            }

        Examples:
            >>> service = EvidenceRetrievalService()
            >>> result = service.query_pdfs_for_biosynthesis("PQQ")
            >>> "evidence_found" in result
            True
        """
        # Check cache
        cache_key = self._get_cache_key("biosynthesis", ingredient, organism)
        cached = self._get_cached_result(cache_key)
        if cached:
            logger.debug(f"Cache hit for biosynthesis query: {ingredient}")
            return cached

        logger.info(f"Searching PDFs for biosynthesis evidence: {ingredient}")

        snippets = []
        sources = set()

        # Get all available DOIs
        available_dois = self.doi_mapper.get_available_dois()

        # Search each PDF
        for doi, (file_path, source_type) in available_dois.items():
            try:
                # Read markdown file
                text = file_path.read_text(encoding="utf-8")

                # Check if ingredient mentioned
                if ingredient.lower() not in text.lower():
                    continue

                # Check for biosynthesis keywords
                text_lower = text.lower()
                has_biosynthesis_keyword = any(
                    keyword in text_lower
                    for keyword in self.BIOSYNTHESIS_KEYWORDS
                )

                if not has_biosynthesis_keyword:
                    continue

                # Extract snippet
                # Find sentences with both ingredient and biosynthesis keywords
                sentences = re.split(r'(?<![A-Z])[.!?]\s+', text)
                for sentence in sentences:
                    sentence_lower = sentence.lower()

                    # Check for ingredient + biosynthesis keyword
                    if ingredient.lower() in sentence_lower:
                        if any(kw in sentence_lower for kw in self.BIOSYNTHESIS_KEYWORDS):
                            # Truncate to 200 chars
                            snippet_text = sentence[:200] + ("..." if len(sentence) > 200 else "")

                            snippets.append({
                                "text": snippet_text,
                                "doi": doi,
                                "confidence": 0.8,
                                "source_type": source_type
                            })
                            sources.add(source_type)
                            break  # One snippet per PDF

            except Exception as e:
                logger.warning(f"Error reading {file_path}: {e}")
                continue

        result = {
            "evidence_found": len(snippets) > 0,
            "snippets": sorted(snippets, key=lambda x: x["confidence"], reverse=True),
            "sources": list(sources)
        }

        # Cache result
        self._cache_result(cache_key, "biosynthesis", ingredient, organism, result)

        return result

    def query_pdfs_for_ingredient_evidence(
        self,
        ingredient: str,
        organism: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        General search for ingredient mentions in PDFs/abstracts.

        Searches for any mentions of an ingredient, optionally in context of
        a specific organism. This is a general-purpose method for evidence gathering.

        Args:
            ingredient: Ingredient name (e.g., "glucose", "FeSO4", "biotin")
            organism: Organism name for context (optional)

        Returns:
            {
                "evidence_found": bool,
                "source": str (pdf/abstract/none),
                "snippets": [str] (relevant text snippets),
                "dois": [str] (DOIs of sources)
            }

        Examples:
            >>> service = EvidenceRetrievalService()
            >>> result = service.query_pdfs_for_ingredient_evidence("glucose")
            >>> result["evidence_found"]
            True
        """
        # Check cache
        cache_key = self._get_cache_key("ingredient", ingredient, organism)
        cached = self._get_cached_result(cache_key)
        if cached:
            logger.debug(f"Cache hit for ingredient query: {ingredient}")
            return cached

        logger.info(f"Searching PDFs for ingredient evidence: {ingredient}")

        snippets = []
        dois = []
        sources = set()

        # Get all available DOIs
        available_dois = self.doi_mapper.get_available_dois()

        # Search each PDF/abstract
        for doi, (file_path, source_type) in available_dois.items():
            try:
                # Read markdown file
                text = file_path.read_text(encoding="utf-8")

                # Check if ingredient mentioned
                if ingredient.lower() not in text.lower():
                    continue

                # Extract snippet (find sentences with ingredient)
                sentences = re.split(r'(?<![A-Z])[.!?]\s+', text)
                for sentence in sentences:
                    if ingredient.lower() in sentence.lower():
                        # Also check for organism if specified
                        if organism and organism.lower() not in sentence.lower():
                            continue

                        # Truncate to 200 chars
                        snippet_text = sentence[:200] + ("..." if len(sentence) > 200 else "")

                        snippets.append(snippet_text)
                        dois.append(doi)
                        sources.add(source_type)
                        break  # One snippet per PDF

            except Exception as e:
                logger.warning(f"Error reading {file_path}: {e}")
                continue

        result = {
            "evidence_found": len(snippets) > 0,
            "source": list(sources)[0] if sources else "none",
            "snippets": snippets[:10],  # Top 10
            "dois": dois[:10]
        }

        # Cache result
        self._cache_result(cache_key, "ingredient", ingredient, organism, result)

        return result
