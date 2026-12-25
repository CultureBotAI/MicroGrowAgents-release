"""Test LiteratureAgent class.

Only the network adapter is replaced: the agent's own session, its SQLite cache, and
response parsing run for real, so these tests exercise the path production uses (#956).
"""

from io import BytesIO
import json
from unittest.mock import patch

import pytest
import requests
import requests_cache
from urllib3.response import HTTPResponse

from microgrowagents.agents.literature_agent import LiteratureAgent
from microgrowagents.failures import DegradedOperationError, capture_degraded_operations

SUMMARIES = {
    "result": {
        "12345678": {
            "title": "Test Article 1",
            "authors": [{"name": "Smith J"}],
            "fulljournalname": "Test Journal",
            "pubdate": "2024",
            "elocationid": "doi:10.1234/test",
        },
        "87654321": {
            "title": "Test Article 2",
            "authors": [{"name": "Jones A"}],
            "fulljournalname": "Science",
            "pubdate": "2023",
            "elocationid": "",
        },
    }
}
PUBMED_ROUTES = {
    "esearch.fcgi": (200, b'{"esearchresult": {"idlist": ["12345678", "87654321"]}}'),
    "esummary.fcgi": (200, json.dumps(SUMMARIES).encode()),
    "efetch.fcgi": (200, b"<xml></xml>"),
}


def _response(request: requests.PreparedRequest, status: int, body: bytes) -> requests.Response:
    response = requests.Response()
    response.request = request
    response.url = request.url or ""
    response.status_code = status
    response.headers["Content-Type"] = "application/json"
    response._content = body
    response.raw = HTTPResponse(body=BytesIO(body), status=status, preload_content=False)
    return response


pytestmark = pytest.mark.usefixtures("isolated_working_directory")


@pytest.fixture
def transport(http_transport):
    """Use the same real-response transport boundary as the evidence-consumer tests."""
    return http_transport


@pytest.fixture
def agent(tmp_path, monkeypatch):
    """A LiteratureAgent whose cache lives in tmp_path; its session is closed afterwards."""
    monkeypatch.delenv("MGA_STRICT_FAILURES", raising=False)  # tests opt in explicitly (#978)
    monkeypatch.setattr(LiteratureAgent, "CACHE_FILE", str(tmp_path / "literature.sqlite"))
    agent = LiteratureAgent()
    yield agent
    agent.session.close()


def test_literature_agent_init(agent):
    """Test LiteratureAgent initialization."""
    assert agent.PUBMED_BASE_URL == "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"


def test_pubmed_search(agent, transport):
    """Test PubMed search functionality."""
    routes, _ = transport
    routes.update(PUBMED_ROUTES)

    results = agent._pubmed_search("test query", max_results=5)

    assert len(results) == 2
    assert results[0]["pmid"] == "12345678"
    assert results[0]["title"] == "Test Article 1"
    assert results[0]["source"] == "PubMed"
    assert "pubmed.ncbi.nlm.nih.gov" in results[0]["url"]


def test_parse_authors(agent):
    """Test author parsing."""
    authors_data = [
        {"name": "Smith J"},
        {"name": "Jones A"},
        {"name": "Brown B"},
        {"name": "Green G"},
    ]

    result = agent._parse_authors(authors_data)
    assert result == "Smith J, Jones A, Brown B, et al."

    # Test with fewer authors
    result = agent._parse_authors(authors_data[:2])
    assert result == "Smith J, Jones A"

    # Test empty list
    result = agent._parse_authors([])
    assert result == ""


def test_run_method(agent, transport):
    """Test the main run method."""
    routes, _ = transport
    routes["esearch.fcgi"] = (200, b'{"esearchresult": {"idlist": []}}')

    result = agent.run("test query", max_results=5, search_type="pubmed")

    assert result["success"] is True
    assert "results" in result
    assert "pubmed" in result["results"]
    assert result["query"] == "test query"


def test_search_for_organism(agent):
    """Test organism-specific search."""
    with patch.object(agent, "run") as mock_run:
        mock_run.return_value = {"success": True, "results": {}}

        agent.search_for_organism("Escherichia coli")

        # Check that run was called with appropriate query
        mock_run.assert_called_once()
        call_args = mock_run.call_args
        assert "Escherichia coli" in call_args[0][0]
        assert "growth medium" in call_args[0][0]


def test_search_for_ingredient(agent):
    """Test ingredient-specific search."""
    with patch.object(agent, "run") as mock_run:
        mock_run.return_value = {"success": True, "results": {}}

        agent.search_for_ingredient("glucose")

        # Check that run was called with appropriate query
        mock_run.assert_called_once()
        call_args = mock_run.call_args
        assert "glucose" in call_args[0][0]
        assert "concentration" in call_args[0][0]


def test_agent_keeps_its_cache_to_itself(agent, tmp_path):
    """#957: constructing the agent must not cache every request in the process."""
    assert not requests_cache.is_installed()
    assert isinstance(agent.session, requests_cache.CachedSession)
    assert agent.session.cache.db_path == tmp_path / "literature.sqlite"


def test_pubmed_search_round_trips_through_the_agent_cache(agent, transport):
    """#956/#701: a repeat search is served from the agent's own SQLite cache."""
    routes, sent = transport
    routes.update(PUBMED_ROUTES)

    first = agent._pubmed_search("test query", max_results=5)
    second = agent._pubmed_search("test query", max_results=5)

    assert len(first) == 2
    assert second == first
    assert len(sent) == 2  # #978: summaries only; no unused efetch request


@pytest.mark.parametrize(
    ("search", "route", "outcome", "operation"),
    [
        ("_pubmed_search", "esearch.fcgi", requests.ConnectionError("offline"), "literature.pubmed_search"),
        ("_web_search", "api.semanticscholar.org", (429, b'{"message": "Too Many Requests"}'), "literature.web_search"),
    ],
)
def test_failed_searches_are_degraded_not_empty(agent, transport, search, route, outcome, operation):
    """#957: a failed search is reported as degraded, not passed off as "no results"."""
    routes, _ = transport
    routes[route] = outcome

    with capture_degraded_operations() as degraded:
        results = getattr(agent, search)("test query", 5)

    assert results == []
    assert [failure.operation for failure in degraded] == [operation]


def test_unexpected_errors_surface_instead_of_zero_results(agent, transport):
    """#957/#701: a library or programming error must not look like an empty search."""
    routes, _ = transport
    routes["esearch.fcgi"] = NameError("name 'RequestsCookieJar' is not defined")

    with pytest.raises(NameError):
        agent._pubmed_search("test query", 5)

    result = agent.run("test query", max_results=5, search_type="pubmed")
    assert result["success"] is False
    assert "RequestsCookieJar" in result["error"]


def test_strict_mode_raises_through_the_public_boundary(agent, transport, monkeypatch):
    """#974: MGA_STRICT_FAILURES=1 must raise from execute(), cause intact, not return a failure."""
    monkeypatch.setenv("MGA_PROVENANCE", "off")
    monkeypatch.setenv("MGA_STRICT_FAILURES", "1")
    routes, _ = transport
    routes["esearch.fcgi"] = requests.ConnectionError("offline")

    with pytest.raises(DegradedOperationError) as caught:
        agent.execute("test query", max_results=5, search_type="pubmed")

    assert caught.value.operation == "literature.pubmed_search"
    assert isinstance(caught.value.__cause__, requests.ConnectionError)


def test_web_search_tolerates_null_nested_fields(agent, transport):
    """#975: fields the Semantic Scholar schema allows to be null parse as empty values."""
    routes, _ = transport
    papers = [
        {"title": "A", "externalIds": None, "authors": [{"name": "Smith J"}]},
        {"title": "B", "externalIds": {"DOI": "10.1/b"}, "authors": None},
        {"title": "C", "externalIds": {}, "authors": [None, {"name": "Jones A"}]},
    ]
    routes["api.semanticscholar.org"] = (200, json.dumps({"data": papers}).encode())

    results = agent._web_search("test query", 5)

    assert [(r["title"], r["doi"], r["authors"]) for r in results] == [
        ("A", "", "Smith J"),
        ("B", "10.1/b", ""),
        ("C", "", "Jones A"),
    ]


def test_a_failed_web_search_keeps_the_pubmed_hits(agent, transport):
    """#975/#978: in "both" mode, one failed source degrades; it does not void the other."""
    routes, _ = transport
    routes.update(PUBMED_ROUTES)
    routes["api.semanticscholar.org"] = (429, b'{"message": "Too Many Requests"}')

    with capture_degraded_operations() as degraded:
        result = agent.run("test query", max_results=5, search_type="both")

    assert result["success"] is True
    assert len(result["results"]["pubmed"]) == 2
    assert result["results"]["web"] == []
    assert [failure.operation for failure in degraded] == ["literature.web_search"]


def test_summary_search_does_not_request_unused_abstracts(agent, transport):
    """#978: an unused endpoint cannot delay or degrade a summary-only search."""
    routes, sent = transport
    routes.update(PUBMED_ROUTES)
    routes["efetch.fcgi"] = requests.ConnectionError("offline")

    with capture_degraded_operations() as degraded:
        results = agent._pubmed_search("test query", max_results=5)

    assert [paper["pmid"] for paper in results] == ["12345678", "87654321"]
    assert degraded == []
    assert not any("efetch.fcgi" in url for url in sent)
    assert all(paper["abstract"] == "" for paper in results)


@pytest.mark.parametrize("strict", [False, True])
def test_http_200_pubmed_error_is_never_cached(agent, transport, monkeypatch, strict):
    """#980: body-level API failure is retryable, with strict-mode propagation."""
    routes, sent = transport
    routes["esearch.fcgi"] = (200, b'{"esearchresult": {"ERROR": "temporary backend failure"}}')
    if strict:
        monkeypatch.setenv("MGA_STRICT_FAILURES", "1")
        with pytest.raises(DegradedOperationError):
            agent.execute("test query", search_type="pubmed")
    else:
        failed = agent.execute("test query", search_type="pubmed")
        assert failed["_degraded_operations"][0]["operation"] == "literature.pubmed_search"
    monkeypatch.delenv("MGA_STRICT_FAILURES", raising=False)
    routes.update(PUBMED_ROUTES)
    recovered = agent.execute("test query", search_type="pubmed")
    assert len(recovered["results"]["pubmed"]) == 2
    assert sum("esearch.fcgi" in url for url in sent) == 2


def test_genuine_no_hits_remain_cacheable(agent, transport):
    """#980: phrasesnotfound is an ordinary empty search, not an API outage."""
    routes, sent = transport
    routes["esearch.fcgi"] = (200, b'{"esearchresult": {"idlist": [], "errorlist": {"phrasesnotfound": ["test query"]}}}')
    for _ in range(2):
        result = agent.execute("test query", search_type="pubmed")
        assert result["results"]["pubmed"] == []
        assert "_degraded_operations" not in result
    assert len(sent) == 1


def test_failed_evidence_search_retries_instead_of_caching_none(agent, transport, tmp_path, monkeypatch):
    """#976: use the real evidence SQLite cache and transport boundary."""
    from microgrowagents.services.evidence_retrieval_service import EvidenceRetrievalService

    monkeypatch.setattr(EvidenceRetrievalService, "CACHE_FILE", str(tmp_path / "evidence.sqlite"))
    service = EvidenceRetrievalService(
        pdf_dir=tmp_path / "pdfs", abstract_dir=tmp_path / "abstracts", literature_agent=agent,
    )
    routes, sent = transport
    routes["esearch.fcgi"] = requests.ConnectionError("offline")
    routes["api.semanticscholar.org"] = requests.ConnectionError("offline")
    with capture_degraded_operations() as failures:
        failed = service.query_pdfs_for_kd_values("citrate", "Fe3+")
    assert failed["source"] == "none" and failures
    assert failed["_degraded_operations"]
    routes["esearch.fcgi"] = (200, b'{"esearchresult": {"idlist": []}}')
    routes["api.semanticscholar.org"] = (200, b'{"data": [{"title": "Test", "abstract": "The Kd = 1.5e-7 M for citrate", "externalIds": {"DOI": "10.1/test"}}]}')
    recovered = service.query_pdfs_for_kd_values("citrate", "Fe3+")
    assert recovered["source"] == "web" and recovered["kd_values"]
    requests_after_recovery = len(sent)
    assert service.query_pdfs_for_kd_values("citrate", "Fe3+") == recovered
    assert len(sent) == requests_after_recovery


def test_evidence_search_strict_failure_reaches_caller(agent, transport, tmp_path, monkeypatch):
    """#976: a service-level fallback cannot swallow strict-mode failures."""
    from microgrowagents.services.evidence_retrieval_service import EvidenceRetrievalService

    monkeypatch.setattr(EvidenceRetrievalService, "CACHE_FILE", str(tmp_path / "evidence.sqlite"))
    monkeypatch.setenv("MGA_STRICT_FAILURES", "1")
    routes, _ = transport
    routes["esearch.fcgi"] = requests.ConnectionError("offline")
    service = EvidenceRetrievalService(
        pdf_dir=tmp_path / "pdfs", abstract_dir=tmp_path / "abstracts", literature_agent=agent,
    )
    with pytest.raises(DegradedOperationError):
        service.query_pdfs_for_kd_values("citrate", "Fe3+")
    from microgrowagents.utils.kg_validation import KGValidationHelper

    with pytest.raises(DegradedOperationError):
        KGValidationHelper(evidence_service=service).validate_chelation_decision(
            ingredient="citrate", metal_ion="Fe3+", proposed_concentration=5,
            unit="mM", rationale="test",
        )


def test_search_skill_preserves_real_agent_results(agent, transport):
    """#977: public skill output includes actual papers and its original query."""
    from microgrowagents.skills.core.knowledge.search_literature import SearchLiteratureSkill

    routes, _ = transport
    routes.update(PUBMED_ROUTES)
    routes["api.semanticscholar.org"] = (200, b'{"data": [{"title": "Web paper", "year": 2025}]}')
    skill = SearchLiteratureSkill()
    skill._agent = agent
    result = skill.execute(query="test query")
    assert result["metadata"] == {"results_count": 3, "query": "test query"}
    assert [row["Title"] for row in result["data"]] == ["Test Article 1", "Test Article 2", "Web paper"]
    assert result["data"][0]["Year"] == "2024"


def test_formulation_consumes_real_literature_shape(agent, transport):
    """#977: both organism and ingredient searches retain the returned papers."""
    from microgrowagents.agents.media_formulation_agent import MediaFormulationAgent

    routes, _ = transport
    routes.update(PUBMED_ROUTES)
    routes["api.semanticscholar.org"] = (200, b'{"data": []}')
    # This method's only collaborator is the real LiteratureAgent; other construction
    # dependencies (database, chemistry services) are irrelevant to this contract.
    formulation = object.__new__(MediaFormulationAgent)
    formulation.lit_agent = agent
    result = formulation._gather_literature_evidence("E. coli", {"carbon": "glucose"}, "test")
    assert len(result["organism_studies"]) == 2
    assert len(result["ingredient_studies"]["glucose"]) == 2


def test_ingredient_report_preserves_literature_and_citations(agent, transport, tmp_path):
    """#977: isolate unrelated sections, while the literature session/parser stay real."""
    from microgrowagents.agents.base_agent import BaseAgent
    from microgrowagents.skills.workflows.ingredient_report import IngredientReportWorkflow

    class EmptySectionAgent(BaseAgent):
        def run(self, query, **kwargs):
            return {"success": True, "data": []}

    routes, _ = transport
    routes.update(PUBMED_ROUTES)
    routes["api.semanticscholar.org"] = (200, b'{"data": []}')
    workflow = IngredientReportWorkflow(db_path=tmp_path / "unused.duckdb")
    empty = EmptySectionAgent(enable_provenance=False)
    workflow._role_agent = empty
    workflow._conc_agent = empty
    workflow._chem_agent = empty
    workflow._lit_agent = agent
    result = workflow.execute(ingredient="glucose")
    assert len(result["data"]["sections"]["literature"]) == 2
    assert {"doi": "doi:10.1234/test"} in result["evidence"]
    assert {"pmid": "87654321"} in result["evidence"]


def test_kd_search_queries_web_when_pubmed_hits_lack_abstracts(agent, transport, tmp_path, monkeypatch):
    """Summary-only PubMed hits (#978) must not starve Semantic Scholar Kd extraction."""
    from microgrowagents.services.evidence_retrieval_service import EvidenceRetrievalService

    monkeypatch.setattr(EvidenceRetrievalService, "CACHE_FILE", str(tmp_path / "evidence.sqlite"))
    routes, sent = transport
    routes.update(PUBMED_ROUTES)
    routes["api.semanticscholar.org"] = (
        200,
        b'{"data": [{"title": "Web Kd paper", "abstract": "The Kd = 1.5e-7 M for citrate", "externalIds": {"DOI": "10.1/kd"}}]}',
    )

    papers = agent.search_for_kd_values("citrate", "Fe3+", max_results=2)
    assert any(p.get("kd_values") for p in papers)
    assert any("limit=2" in url for url in sent if "api.semanticscholar.org" in url)

    service = EvidenceRetrievalService(
        pdf_dir=tmp_path / "pdfs", abstract_dir=tmp_path / "abstracts", literature_agent=agent,
    )
    evidence = service.query_pdfs_for_kd_values("citrate", "Fe3+")
    assert evidence["source"] == "web"
    assert len(evidence["kd_values"]) == 1
    assert evidence["kd_values"][0]["value"] == "1.5e-7"


@pytest.mark.parametrize(
    "error_body",
    [
        b'{"error": "API rate limit exceeded"}',
        b'{"result": {"ERROR": "temporary esummary failure"}}',
        b'{"esummaryresult": ["ERROR: Invalid uid"]}',
    ],
)
def test_http_200_esummary_error_is_degraded_and_never_cached(agent, transport, monkeypatch, error_body):
    """HTTP-200 NCBI esummary errors must report degraded operation and bypass CachedSession."""
    routes, sent = transport
    routes["esearch.fcgi"] = PUBMED_ROUTES["esearch.fcgi"]
    routes["esummary.fcgi"] = (200, error_body)

    failed = agent.execute("test query", search_type="pubmed")
    assert failed["results"]["pubmed"] == []
    assert failed["_degraded_operations"][0]["operation"] == "literature.pubmed_search"

    monkeypatch.setenv("MGA_STRICT_FAILURES", "1")
    with pytest.raises(DegradedOperationError):
        agent.execute("test query", search_type="pubmed")
    monkeypatch.delenv("MGA_STRICT_FAILURES", raising=False)

    routes["esummary.fcgi"] = PUBMED_ROUTES["esummary.fcgi"]
    recovered = agent.execute("test query", search_type="pubmed")
    assert len(recovered["results"]["pubmed"]) == 2
    assert sum("esummary.fcgi" in url for url in sent) == 3


def test_search_skill_tolerates_null_fields_and_propagates_strict_in_run(agent, transport, monkeypatch):
    """SearchLiteratureSkill handles null fields and BaseSkill.run() propagates DegradedOperationError."""
    from microgrowagents.skills.core.knowledge.search_literature import SearchLiteratureSkill

    skill = SearchLiteratureSkill()
    skill._agent = agent

    transformed = skill._transform_result(
        {
            "query": "citrate",
            "results": {
                "pubmed": [
                    {
                        "title": None,
                        "authors": None,
                        "pmid": None,
                        "doi": None,
                        "year": None,
                        "pub_date": None,
                    }
                ]
            },
        }
    )
    assert transformed["success"] is True
    assert transformed["data"] == [
        {"#": "1", "Title": "No title", "Authors": "", "Year": "", "PMID/DOI": "-"}
    ]

    monkeypatch.setenv("MGA_STRICT_FAILURES", "1")
    routes, _ = transport
    routes["esearch.fcgi"] = requests.ConnectionError("offline")
    with pytest.raises(DegradedOperationError):
        skill.run(query="citrate", output_format="markdown")


def test_formulation_strict_mode_and_ingredient_report_partial_chemistry(agent, transport, tmp_path, monkeypatch):
    """MediaFormulationAgent propagates strict failures; IngredientReportWorkflow handles pKa-only chemistry."""
    from microgrowagents.agents.base_agent import BaseAgent
    from microgrowagents.agents.media_formulation_agent import MediaFormulationAgent
    from microgrowagents.skills.workflows.ingredient_report import IngredientReportWorkflow

    class PkaOnlyChemAgent(BaseAgent):
        def run(self, query, **kwargs):
            if "molecular weight" in query.lower():
                return {"success": False, "error": "MW unavailable"}
            return {"success": True, "data": {"pka": [3.13, 4.76, 6.40]}}

    class EmptySectionAgent(BaseAgent):
        def run(self, query, **kwargs):
            return {"success": True, "data": []}

    workflow = IngredientReportWorkflow(db_path=tmp_path / "unused.duckdb")
    empty = EmptySectionAgent(enable_provenance=False)
    workflow._role_agent = empty
    workflow._conc_agent = empty
    workflow._chem_agent = PkaOnlyChemAgent(enable_provenance=False)
    report = workflow.execute(ingredient="citrate", include_literature=False)
    assert report["data"]["sections"]["chemistry"] == {"pka": {"pka": [3.13, 4.76, 6.40]}}

    monkeypatch.setenv("MGA_PROVENANCE", "off")
    monkeypatch.setenv("MGA_STRICT_FAILURES", "1")
    routes, _ = transport
    routes["esearch.fcgi"] = requests.ConnectionError("offline")

    formulation = object.__new__(MediaFormulationAgent)
    BaseAgent.__init__(formulation, db_path=tmp_path / "unused.duckdb", enable_provenance=False)
    formulation.lit_agent = agent
    formulation._get_kg_requirements = lambda organism, query: {}
    formulation._identify_essential_roles = lambda organism, gc, goals: {}
    formulation._select_ingredients = lambda roles, org, gc, goals, bm, kg: {"Carbon Source": "glucose"}
    formulation._predict_concentrations = lambda ing, org, gc: []
    formulation._validate_compatibility = lambda **kw: {"compatible": True, "notes": []}
    formulation._calculate_properties = lambda conc, gc: {}
    formulation._find_alternatives = lambda ing: {}

    with pytest.raises(DegradedOperationError):
        formulation.execute("formulate", organism="E. coli", include_alternatives=False)

