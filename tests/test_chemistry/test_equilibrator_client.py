"""#817: test eQuilibrator HTTP outcomes without live requests or production caches."""

import json
import pytest
import requests
import requests_cache
from unittest.mock import Mock, patch
from microgrowagents.chemistry.api_clients.equilibrator_client import EquilibratorClient
from microgrowagents.failures import capture_degraded_operations


@pytest.fixture
def client_factory(tmp_path, monkeypatch):
    """Keep each client's SQLite cache local to the test and close it afterwards."""
    monkeypatch.setattr(EquilibratorClient, "CACHE_FILE", str(tmp_path / "equilibrator.sqlite"))
    clients = []

    def make(**kwargs):
        client = EquilibratorClient(**kwargs)
        clients.append(client)
        return client

    yield make
    for client in clients:
        client.session.close()


@pytest.fixture
def client(client_factory):
    return client_factory()


def _json_response(payload, status: int = 200) -> requests.Response:
    response = requests.Response()
    response.status_code = status
    response.url = "https://example.test/equilibrator"
    response._content = json.dumps(payload).encode("utf-8")
    response.headers["Content-Type"] = "application/json"
    return response


class TestEquilibratorClientInit:
    """Test eQuilibrator client initialization."""

    def test_init_default_email(self, client):
        """Test initialization with default email."""
        assert client.email == "microgrowagents@example.com"
        assert client.last_request_time == 0.0

    def test_init_custom_email(self, client_factory):
        """Test initialization with custom email."""
        client = client_factory(email="test@example.com")
        assert client.email == "test@example.com"

    def test_cache_file_path(self):
        """Test cache file path is set."""
        assert EquilibratorClient.CACHE_FILE == "data/cache/equilibrator_cache.sqlite"

    def test_rate_limit_value(self):
        """Test rate limit is set correctly."""
        assert EquilibratorClient.RATE_LIMIT_DELAY == 0.5  # 2 req/sec


class TestCompoundFormationEnergy:
    """Test compound formation energy retrieval."""

    def test_get_compound_formation_energy_success(self, client):
        """Test successful retrieval of compound formation energy."""
        # Mock API response
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.raise_for_status = Mock()  # No exception
        mock_response.json.return_value = {
            "compound_id": "KEGG:C00031",
            "compound_name": "D-Glucose",
            "formation_energy": {
                "value": -426.71,  # kJ/mol
                "uncertainty": 0.5,
                "conditions": {
                    "ph": 7.0,
                    "ionic_strength": 0.1,
                    "temperature": 298.15
                }
            },
            "method": "component_contribution"
        }

        with patch.object(client.session, 'get', return_value=mock_response):
            result = client.get_compound_formation_energy(
                compound_id="KEGG:C00031",
                ph=7.0,
                ionic_strength=0.1,
                temperature=25.0
            )

            assert result is not None
            assert result["formation_energy"]["value"] == pytest.approx(-426.71, abs=1.0)
            assert result["compound_name"] == "D-Glucose"
            assert result["method"] == "component_contribution"

    def test_get_compound_formation_energy_not_found(self, client):
        """Test handling of compound not found."""
        with capture_degraded_operations() as failures:
            with patch.object(client.session, "get", return_value=_json_response({}, 404)) as mock_get:
                result = client.get_compound_formation_energy("INVALID:12345")
        mock_get.assert_called_once()
        assert result is None
        assert failures == []

    def test_get_compound_formation_energy_timeout(self, client):
        """Test handling of request timeout."""
        with capture_degraded_operations() as failures:
            with patch.object(client.session, "get", side_effect=requests.exceptions.Timeout("Timeout")) as mock_get:
                result = client.get_compound_formation_energy("KEGG:C00031")
        mock_get.assert_called_once()
        assert result is None
        assert len(failures) == 1 and failures[0].exception_type == "Timeout"


class TestReactionEnergy:
    """Test reaction energy calculations."""

    def test_get_reaction_energy_success(self, client):
        """Test successful retrieval of reaction energy."""
        # Mock API response for glucose → 2 ethanol + 2 CO2
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.raise_for_status = Mock()
        mock_response.json.return_value = {
            "reaction": "KEGG:C00031 => 2 KEGG:C00469 + 2 KEGG:C00011",
            "delta_g_prime": {
                "value": -72.3,  # kJ/mol (favorable)
                "uncertainty": 1.5,
                "conditions": {
                    "ph": 7.0,
                    "ionic_strength": 0.1,
                    "temperature": 298.15
                }
            },
            "feasibility": "favorable",
            "method": "component_contribution"
        }

        with patch.object(client.session, 'get', return_value=mock_response):
            result = client.get_reaction_energy(
                reaction="KEGG:C00031 => 2 KEGG:C00469 + 2 KEGG:C00011",
                ph=7.0,
                ionic_strength=0.1,
                temperature=25.0
            )

            assert result is not None
            assert result["delta_g_prime"]["value"] < 0  # Favorable reaction
            assert result["feasibility"] == "favorable"

    def test_get_reaction_energy_unfavorable(self, client):
        """Test unfavorable reaction (positive ΔG)."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.raise_for_status = Mock()
        mock_response.json.return_value = {
            "reaction": "test",
            "delta_g_prime": {"value": 50.0, "uncertainty": 2.0},
            "feasibility": "unfavorable"
        }

        with patch.object(client.session, 'get', return_value=mock_response):
            result = client.get_reaction_energy("test")

            assert result["delta_g_prime"]["value"] > 0
            assert result["feasibility"] == "unfavorable"

    def test_get_reaction_energy_invalid_reaction(self, client):
        """Test handling of invalid reaction string."""
        with capture_degraded_operations() as failures:
            with patch.object(client.session, "get", return_value=_json_response({}, 400)) as mock_get:
                result = client.get_reaction_energy("INVALID")
        mock_get.assert_called_once()
        assert result is None
        assert len(failures) == 1 and failures[0].exception_type == "HTTPError"


class TestCompoundSearch:
    """Test compound search functionality."""

    def test_search_compound_by_name(self, client):
        """Test compound search by name."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.raise_for_status = Mock()
        mock_response.json.return_value = {
            "results": [
                {
                    "compound_id": "KEGG:C00031",
                    "compound_name": "D-Glucose",
                    "formula": "C6H12O6",
                    "inchi": "InChI=1S/C6H12O6/...",
                    "match_score": 1.0
                },
                {
                    "compound_id": "KEGG:C00267",
                    "compound_name": "alpha-D-Glucose",
                    "formula": "C6H12O6",
                    "match_score": 0.95
                }
            ]
        }

        with patch.object(client.session, 'get', return_value=mock_response):
            results = client.search_compound("glucose", search_by="name")

            assert len(results) == 2
            assert results[0]["compound_id"] == "KEGG:C00031"
            assert results[0]["match_score"] == 1.0

    def test_search_compound_by_inchi(self, client):
        """Test compound search by InChI."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.raise_for_status = Mock()
        mock_response.json.return_value = {
            "results": [
                {
                    "compound_id": "KEGG:C00031",
                    "compound_name": "D-Glucose",
                    "inchi": "InChI=1S/C6H12O6/...",
                    "match_score": 1.0
                }
            ]
        }

        with patch.object(client.session, 'get', return_value=mock_response):
            results = client.search_compound(
                "InChI=1S/C6H12O6/...",
                search_by="inchi"
            )

            assert len(results) == 1
            assert results[0]["compound_id"] == "KEGG:C00031"

    def test_search_compound_no_results(self, client):
        """Test search with no results."""
        with capture_degraded_operations() as failures:
            with patch.object(client.session, "get", return_value=_json_response({"results": []})) as mock_get:
                results = client.search_compound("nonexistent_compound")
        mock_get.assert_called_once()
        assert results == []
        assert failures == []


class TestRateLimiting:
    """Test rate limiting functionality."""

    def test_rate_limit_enforced(self, client):
        """Test that rate limiting delays requests."""
        import time

        # First request - no delay
        start = time.time()
        client._rate_limit()
        elapsed1 = time.time() - start
        assert elapsed1 < 0.1  # Should be nearly instant

        # Second request immediately - should delay
        start = time.time()
        client._rate_limit()
        elapsed2 = time.time() - start
        assert elapsed2 >= 0.5  # Should wait at least 0.5 seconds

    def test_rate_limit_respects_previous_time(self, client):
        """Test rate limiting uses last request time."""
        import time

        # Set last request time to now
        client.last_request_time = time.time()

        # Immediate rate limit should wait
        start = time.time()
        client._rate_limit()
        elapsed = time.time() - start
        assert elapsed >= 0.5


class TestCaching:
    """Test caching functionality."""

    def test_cache_is_the_clients_own(self, client):
        """The client's session carries its own 24-hour SQLite cache at CACHE_FILE.

        Process isolation (#957) is pinned in test_cached_request_compatibility.py; this
        contract held under the old install_cache code too (#978).
        """
        assert isinstance(client.session, requests_cache.CachedSession)
        assert str(client.session.cache.db_path) == EquilibratorClient.CACHE_FILE
        assert client.session.settings.expire_after == 86400  # 24 hours


class TestpHAndIonicStrength:
    """Test pH and ionic strength parameter handling."""

    def test_ph_parameter_sent(self, client):
        """Test that pH parameter is sent to API."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.raise_for_status = Mock()
        mock_response.json.return_value = {
            "compound_id": "test",
            "formation_energy": {"value": -100.0}
        }

        with patch.object(client.session, 'get', return_value=mock_response) as mock_get:
            client.get_compound_formation_energy("test", ph=5.5)

            # Check that API was called with pH parameter
            call_args = mock_get.call_args
            assert call_args is not None
            # Check URL contains ph parameter
            assert "ph=" in call_args[0][0]

    def test_ionic_strength_parameter_sent(self, client):
        """Test that ionic strength parameter is sent to API."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.raise_for_status = Mock()
        mock_response.json.return_value = {
            "compound_id": "test",
            "formation_energy": {"value": -100.0}
        }

        with patch.object(client.session, 'get', return_value=mock_response) as mock_get:
            client.get_compound_formation_energy("test", ionic_strength=0.25)

            # Check that API was called
            call_args = mock_get.call_args
            assert call_args is not None
            # Check URL contains ionic_strength parameter
            assert "ionic_strength=" in call_args[0][0]


class TestEdgeCases:
    """Test edge cases and error handling."""

    def test_network_error_handling(self, client):
        """Test handling of network errors."""
        with capture_degraded_operations() as failures:
            with patch.object(client.session, "get", side_effect=requests.exceptions.ConnectionError("Network error")) as mock_get:
                result = client.get_compound_formation_energy("test")
        mock_get.assert_called_once()
        assert result is None
        assert len(failures) == 1 and failures[0].exception_type == "ConnectionError"

    def test_malformed_json_response(self, client):
        """Test handling of malformed JSON response."""
        response = _json_response({})
        response._content = b"malformed JSON"
        with capture_degraded_operations() as failures:
            with patch.object(client.session, "get", return_value=response) as mock_get:
                result = client.get_compound_formation_energy("test")
        mock_get.assert_called_once()
        assert result is None
        assert len(failures) == 1 and failures[0].exception_type == "JSONDecodeError"

    def test_empty_response(self, client):
        """Test handling of empty response."""
        with capture_degraded_operations() as failures:
            with patch.object(client.session, "get", return_value=_json_response({})) as mock_get:
                result = client.get_compound_formation_energy("test")
        mock_get.assert_called_once()
        assert result == {}
        assert failures == []
