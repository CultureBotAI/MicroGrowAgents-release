"""#817/#701/#957: exercise real caching with the supported dependencies."""

from io import BytesIO

import pytest
import requests
import requests_cache
from requests.adapters import HTTPAdapter
from requests_cache import CachedSession
from urllib3.response import HTTPResponse

from microgrowagents.chemistry.api_clients.equilibrator_client import EquilibratorClient
from microgrowagents.chemistry.api_clients.pubchem_client import PubChemClient


@pytest.mark.parametrize("url", ["https://example.test/compound?id=C00031", "https://faß.de/compound?id=C00031"])
def test_cached_requests_normalize_urls_without_deprecated_idna_arguments(monkeypatch, url: str):
    """Only the network adapter is replaced; normalization and cache reads/writes run."""
    sent = []

    def send(adapter, request, **kwargs):
        sent.append(request)
        response = requests.Response()
        response.request = request
        response.url = request.url
        response.status_code = 200
        response.headers["Content-Type"] = "application/json"
        response._content = b'{"compound_id":"C00031"}'
        response.raw = HTTPResponse(body=BytesIO(response.content), status=200, preload_content=False)
        return response

    monkeypatch.setattr(HTTPAdapter, "send", send)
    with CachedSession(backend="memory") as session:
        first = session.get(url)
        second = session.get(url)
    assert first.json() == second.json() == {"compound_id": "C00031"}
    assert not first.from_cache and second.from_cache
    assert len(sent) == 1


@pytest.mark.parametrize("serializer", ["pickle", "json"])
def test_persistent_cache_round_trips_a_response(monkeypatch, tmp_path, serializer: str):
    """#701: the memory backend above never serializes, so it could not catch this.

    LiteratureAgent, PubChemClient, and EquilibratorClient all install a *sqlite* cache,
    which serializes every response through cattrs. requests-cache < 1.3.2 raises
    ``NameError: name 'RequestsCookieJar' is not defined`` there, and the agents'
    broad excepts turned that into "0 results" on every call.
    """
    sent = []

    def send(adapter, request, **kwargs):
        sent.append(request)
        response = requests.Response()
        response.request = request
        response.url = request.url
        response.status_code = 200
        response.headers["Content-Type"] = "application/json"
        response._content = b'{"esearchresult":{"idlist":["1"]}}'
        response.raw = HTTPResponse(body=BytesIO(response.content), status=200, preload_content=False)
        return response

    monkeypatch.setattr(HTTPAdapter, "send", send)
    url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?term=test"
    with CachedSession(str(tmp_path / "cache"), backend="sqlite", serializer=serializer) as session:
        first = session.get(url)
        second = session.get(url)
    assert first.json() == second.json() == {"esearchresult": {"idlist": ["1"]}}
    assert not first.from_cache and second.from_cache
    assert len(sent) == 1


@pytest.mark.parametrize("client_class", [PubChemClient, EquilibratorClient])
def test_api_clients_keep_their_cache_to_themselves(client_class, tmp_path, monkeypatch):
    """#957: constructing a client must not patch requests for the whole process."""
    monkeypatch.setattr(client_class, "CACHE_FILE", str(tmp_path / "client.sqlite"))
    client = client_class()
    try:
        assert not requests_cache.is_installed()
        assert isinstance(client.session, CachedSession)
        assert client.session.cache.db_path == tmp_path / "client.sqlite"
        assert client.session.settings.expire_after == 86400
    finally:
        client.session.close()


def test_pubchem_lookup_round_trips_through_the_client_cache(monkeypatch, tmp_path):
    """#956: the production path, the client's own SQLite cache, serves a repeat lookup."""
    sent = []

    def send(adapter, request, **kwargs):
        sent.append(request)
        response = requests.Response()
        response.request = request
        response.url = request.url
        response.status_code = 200
        response.headers["Content-Type"] = "application/json"
        response._content = b'{"IdentifierList":{"CID":[5793]}}'
        response.raw = HTTPResponse(body=BytesIO(response.content), status=200, preload_content=False)
        return response

    monkeypatch.setattr(HTTPAdapter, "send", send)
    monkeypatch.setattr(PubChemClient, "CACHE_FILE", str(tmp_path / "pubchem.sqlite"))
    monkeypatch.setattr(PubChemClient, "RATE_LIMIT_DELAY", 0.0)
    client = PubChemClient()
    try:
        assert client.name_to_cid("glucose") == client.name_to_cid("glucose") == 5793
    finally:
        client.session.close()
    assert len(sent) == 1
