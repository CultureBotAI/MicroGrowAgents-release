"""
Literature Agent: Web search and paper retrieval.

Capabilities:
- Web search for media formulations
- PubMed/PMC paper search via E-utilities API
- Evidence extraction from scientific literature
- Abstract retrieval and parsing
- Integration with ARTL MCP server (if available)
"""

from typing import Any, ClassVar, Dict, List
import re

import requests
import requests_cache

from microgrowagents.agents.base_agent import BaseAgent
from microgrowagents.failures import DegradedOperationError, report_degraded_operation


def literature_articles(result: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Flatten the agent's source-keyed results for consumers that display papers."""
    return [paper for papers in result.get("results", {}).values() for paper in papers]


def _ncbi_payload_error(data: Any) -> Any:
    """Return any body-level error message embedded in an HTTP-200 NCBI JSON payload."""
    if not isinstance(data, dict):
        return "Malformed NCBI JSON payload"
    esearch = data.get("esearchresult")
    result = data.get("result")
    esummary_msgs = [
        msg
        for msg in (data.get("esummaryresult") or [])
        if isinstance(msg, str) and msg.upper().startswith("ERROR")
    ]
    return (
        data.get("ERROR")
        or data.get("error")
        or (esearch.get("ERROR") if isinstance(esearch, dict) else None)
        or (result.get("ERROR") if isinstance(result, dict) else None)
        or (esummary_msgs[0] if esummary_msgs else None)
    )


def _cacheable_search_response(response: requests.Response) -> bool:
    """Keep HTTP-200 NCBI errors out of the ordinary successful-response cache."""
    if "esearch.fcgi" not in response.url and "esummary.fcgi" not in response.url:
        return True
    try:
        data = response.json()
    except ValueError:
        return False  # The search boundary reports malformed JSON to its caller.
    return not _ncbi_payload_error(data)


# EXPERIMENTAL: excluded from the v1.0.0 manuscript-release capability set — its
# only documented run failed at runtime (Semantic Scholar HTTP 429 / PubMed 0
# results) and fell back to hand-entered expert knowledge; it is API-only with no
# local-corpus fallback. Near-future addition: fall back to the curated `data/pdfs/`
# corpus (used for the manuscript via PDFEvidenceExtractor, not this agent). See
# docs/MANUSCRIPT_CONTRIBUTION_MAP.md. Re-enable post-release.
class LiteratureAgent(BaseAgent):
    """Agent for searching literature and web."""

    #: Held back from the v1.0.0 release; see the # EXPERIMENTAL note above (#792).
    EXPERIMENTAL: ClassVar[bool] = True

    PUBMED_BASE_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
    CACHE_FILE = "data/cache/literature_cache.sqlite"

    def __init__(self, db_path=None):
        """
        Initialize literature agent.

        Args:
            db_path: Path to DuckDB database (inherited from BaseAgent)
        """
        super().__init__(db_path)
        # The agent's own cached session, not requests_cache.install_cache(): that
        # patches requests.Session for the whole process, so every later request
        # anywhere was cached into whichever file was installed last (#957).
        self.session = requests_cache.CachedSession(
            self.CACHE_FILE,
            backend="sqlite",
            expire_after=86400,  # 24 hours
            filter_fn=_cacheable_search_response,
        )

    def run(self, query: str, **kwargs) -> Dict[str, Any]:
        """
        Search literature for media formulations and chemical properties.

        Args:
            query: Search query
            max_results: Maximum number of results (default: 10)
            search_type: Type of search - 'pubmed', 'web', or 'both' (default: 'both')

        Returns:
            Dictionary with:
            - success: bool
            - results: Dict with 'pubmed' and/or 'web' results
            - query: Original query
            - result_count: Total number of results

        Examples:
            >>> agent = LiteratureAgent()
            >>> result = agent.run("Escherichia coli LB medium", max_results=5)
            >>> result = agent.run("glucose concentration effect", search_type='pubmed')
        """
        max_results = kwargs.get("max_results", 10)
        search_type = kwargs.get("search_type", "both")

        results = {}

        try:
            if search_type in ["pubmed", "both"]:
                self.log(f"Searching PubMed for: {query}")
                results["pubmed"] = self._pubmed_search(query, max_results)

            if search_type in ["web", "both"]:
                self.log(f"Performing web search for: {query}")
                results["web"] = self._web_search(query, max_results)

            total_count = sum(len(r) for r in results.values())
            self.log(f"Found {total_count} total results")

            return {
                "success": True,
                "results": results,
                "query": query,
                "result_count": total_count,
            }

        except DegradedOperationError:
            raise  # strict mode (MGA_STRICT_FAILURES=1) must reach the caller (#974)
        except Exception as e:
            self.log(f"Search failed: {str(e)}", level="ERROR")
            return {"success": False, "error": str(e), "query": query}

    def _pubmed_search(self, query: str, max_results: int) -> List[Dict[str, Any]]:
        """
        Search PubMed via E-utilities API.

        Args:
            query: Search query
            max_results: Maximum number of results

        Returns:
            List of paper dictionaries with title, abstract, PMID, etc.
        """
        results: list = []

        # Step 1: Search for PMIDs
        search_url = f"{self.PUBMED_BASE_URL}esearch.fcgi"
        search_params: dict = {
            "db": "pubmed",
            "term": query,
            "retmax": max_results,
            "retmode": "json",
            "sort": "relevance",
        }

        try:
            search_response = self.session.get(search_url, params=search_params, timeout=10)
            search_response.raise_for_status()
            search_data = search_response.json()

            api_error = _ncbi_payload_error(search_data)
            if api_error:
                raise ValueError(f"NCBI search error: {api_error}")
            search_result = search_data.get("esearchresult") or {}
            pmids = search_result.get("idlist", [])

            if not pmids:
                self.log("No PubMed results found")
                return results

            # Step 2: Fetch article details
            fetch_url = f"{self.PUBMED_BASE_URL}esummary.fcgi"
            fetch_params = {
                "db": "pubmed",
                "id": ",".join(pmids),
                "retmode": "json",
            }

            fetch_response = self.session.get(fetch_url, params=fetch_params, timeout=10)
            fetch_response.raise_for_status()
            fetch_data = fetch_response.json()

            summary_error = _ncbi_payload_error(fetch_data)
            if summary_error:
                raise ValueError(f"NCBI summary error: {summary_error}")

            # Parse results; the API may send null for any nested field (#975)
            summaries = fetch_data.get("result") or {}
            for pmid in pmids:
                article = summaries.get(pmid)
                if article:
                    results.append(
                        {
                            "pmid": pmid,
                            "title": article.get("title") or "",
                            "abstract": "",  # esummary provides no abstract (#978).
                            "authors": self._parse_authors(article.get("authors") or []),
                            "journal": article.get("fulljournalname") or "",
                            "pub_date": article.get("pubdate") or "",
                            "doi": article.get("elocationid") or "",
                            "source": "PubMed",
                            "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
                        }
                    )

        except (requests.RequestException, ValueError, KeyError) as error:
            # A failed search is not "no papers" (#957); anything else is a bug and raises.
            report_degraded_operation("literature.pubmed_search", error, query=query)

        return results

    def _parse_authors(self, authors_data: List) -> str:
        """
        Parse author list into formatted string.

        Args:
            authors_data: List of author dictionaries

        Returns:
            Formatted author string
        """
        if not authors_data:
            return ""

        author_names = []
        for author in authors_data[:3]:  # First 3 authors
            name = (author or {}).get("name", "")
            if name:
                author_names.append(name)

        if len(authors_data) > 3:
            author_names.append("et al.")

        return ", ".join(author_names)

    def _web_search(self, query: str, max_results: int) -> List[Dict[str, Any]]:
        """
        Web search using Semantic Scholar API (free, no API key required).

        Args:
            query: Search query
            max_results: Maximum results

        Returns:
            List of web search results

        Examples:
            >>> agent = LiteratureAgent()
            >>> results = agent._web_search("citrate chelation", max_results=5)
            >>> len(results) <= 5
            True
        """
        url = "https://api.semanticscholar.org/graph/v1/paper/search"
        params: dict = {
            "query": query,
            "limit": max_results,
            "fields": "title,abstract,citationCount,externalIds,url,year,authors"
        }

        try:
            response = self.session.get(url, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()

            results = []
            # Semantic Scholar may send null for any nested field (#975)
            for paper in data.get("data") or []:
                if not paper:
                    continue
                # Extract DOI from externalIds if available
                external_ids = paper.get("externalIds") or {}
                doi = external_ids.get("DOI") or ""

                # Format authors
                authors = [a for a in paper.get("authors") or [] if a]
                author_names = [a.get("name") or "" for a in authors[:3]]
                if len(authors) > 3:
                    author_names.append("et al.")
                author_str = ", ".join(author_names)

                results.append({
                    "title": paper.get("title") or "",
                    "abstract": paper.get("abstract") or "",
                    "doi": doi,
                    "url": paper.get("url") or "",
                    "citations": paper.get("citationCount") or 0,
                    "year": paper.get("year") or "",
                    "authors": author_str,
                    "source": "Semantic Scholar"
                })

            self.log(f"Web search found {len(results)} results")
            return results

        except (requests.RequestException, ValueError, KeyError) as error:
            report_degraded_operation("literature.web_search", error, query=query)
            return []

    def search_for_organism(self, organism_name: str) -> Dict[str, Any]:
        """
        Search literature for organism growth conditions.

        Args:
            organism_name: Organism name (e.g., "Escherichia coli")

        Returns:
            Search results focused on growth media
        """
        query = f"{organism_name} growth medium formulation culture"
        return self.run(query, max_results=10, search_type="pubmed")

    def search_for_ingredient(self, ingredient_name: str) -> Dict[str, Any]:
        """
        Search literature for ingredient properties and effects.

        Args:
            ingredient_name: Chemical ingredient name

        Returns:
            Search results focused on chemical properties
        """
        query = f"{ingredient_name} concentration effect microbial growth"
        return self.run(query, max_results=5, search_type="pubmed")

    def search_for_kd_values(
        self,
        chelator: str,
        metal_ion: str,
        max_results: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Search PubMed and web for Kd (dissociation constant) values.

        Searches for chelator-metal binding constants and extracts
        Kd values from abstracts.

        Args:
            chelator: Chelator name (e.g., "citrate", "EDTA")
            metal_ion: Metal ion (e.g., "Nd3+", "Fe3+")
            max_results: Maximum number of results

        Returns:
            List of papers with extracted Kd values

        Examples:
            >>> agent = LiteratureAgent()
            >>> results = agent.search_for_kd_values("citrate", "Fe3+")
            >>> all("kd_values" in r for r in results)
            True
        """
        # Build query for dissociation constants
        query = f"{chelator} AND {metal_ion} AND (Kd OR dissociation constant)"

        # Try PubMed first
        pubmed_result = self._pubmed_search(query, max_results)

        # Extract Kd values from any available PubMed abstracts
        for paper in pubmed_result:
            abstract = paper.get("abstract", "")
            paper["kd_values"] = self._extract_kd_from_abstract(abstract)

        # Only papers that actually yielded Kd values count toward max_results:
        # summary-only PubMed hits (#978) have empty abstracts and must not
        # starve Semantic Scholar abstract extraction.
        papers_with_kd = [p for p in pubmed_result if p.get("kd_values")]
        if len(papers_with_kd) < max_results:
            web_query = f"{chelator} {metal_ion} dissociation constant"
            web_results = self._web_search(web_query, max_results - len(papers_with_kd))

            for paper in web_results:
                abstract = paper.get("abstract", "")
                paper["kd_values"] = self._extract_kd_from_abstract(abstract)

            pubmed_result.extend(web_results)

        return pubmed_result

    def _extract_kd_from_abstract(self, abstract: str) -> List[Dict[str, str]]:
        """
        Extract Kd values from abstract text using regex.

        Args:
            abstract: Abstract text

        Returns:
            List of extracted Kd values with context

        Examples:
            >>> agent = LiteratureAgent()
            >>> text = "The Kd value was 1.5e-7 M for citrate binding"
            >>> values = agent._extract_kd_from_abstract(text)
            >>> len(values) > 0
            True
        """
        if not abstract:
            return []

        kd_values = []

        # Regex patterns for Kd values
        patterns = [
            # Kd = 1e-7, Kd: 1.5e-12, etc.
            (r"Kd[:\s=]+(\d+\.?\d*\s*[eE][-+]?\d+)", "scientific"),
            # Kd = 10^-7, Kd: 10^-12, etc.
            (r"Kd[:\s=]+(\d+\.?\d*\s*[×x]\s*10\^?[-−]?\d+)", "exponential"),
            # dissociation constant of 1.5 × 10^-7 M
            (r"dissociation constant[:\s]+of[:\s]+(\d+\.?\d*\s*[×x]\s*10\^?[-−]?\d+)", "exponential"),
            # Kd value of 1e-7 M
            (r"Kd value[:\s]+of[:\s]+(\d+\.?\d*\s*[eE][-+]?\d+)", "scientific"),
        ]

        for pattern, format_type in patterns:
            matches = re.finditer(pattern, abstract, re.IGNORECASE)
            for match in matches:
                kd_value = match.group(1).strip()

                # Get surrounding context (50 chars before and after)
                start = max(0, match.start() - 50)
                end = min(len(abstract), match.end() + 50)
                context = abstract[start:end]

                kd_values.append({
                    "value": kd_value,
                    "format": format_type,
                    "context": context,
                    "unit": "M"  # Assume molar unless specified otherwise
                })

        return kd_values
