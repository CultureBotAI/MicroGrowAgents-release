"""OAuthlib advisory boundaries and offline optional-client compatibility (#1155)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import importlib
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
from types import ModuleType
from typing import Any
from urllib.parse import parse_qs, urlsplit
import webbrowser
import warnings

from packaging.markers import default_environment
from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.utils import canonicalize_name
from packaging.version import Version
import pytest

from tests.optional_runtime_requirements import import_test_extra

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib

ROOT = Path(__file__).resolve().parents[1]
VERIFIER = "a" * 64
STATE = "synthetic-fixed-state"
TOKEN_URL = "https://oauth.invalid/token"
REDIRECT_URL = "https://callback.invalid/complete"


@pytest.fixture
def project_files() -> tuple[dict[str, Any], dict[str, Any]]:
    return (tomllib.loads((ROOT / "pyproject.toml").read_text()),
            tomllib.loads((ROOT / "uv.lock").read_text()))


def _assert_patched_oauthlib_floor(allowed: SpecifierSet) -> None:
    """Require the published security floor and allow fixed patch releases (#1166)."""
    lower_bounds = [Version(bound.version) for bound in allowed
                    if bound.operator in {">=", ">", "~="}]
    assert any(bound >= Version("4.0.0") for bound in lower_bounds), (
        "The combined requirement needs a released-version lower bound of at least 4.0.0"
    )
    assert "3.3.1" not in allowed
    assert not allowed.contains("4.0.0rc1", prereleases=True)
    assert "4.0.0" in allowed
    assert "4.0.1" in allowed


@pytest.mark.parametrize("extra", ["gdoc", "full"])
@pytest.mark.parametrize("python_version", ["3.10", "3.13"])
def test_published_google_extras_exclude_vulnerable_oauthlib(project_files, extra, python_version):
    project, _ = project_files
    env = {**default_environment(), "python_version": python_version,
           "python_full_version": python_version + ".0", "extra": extra}
    requirements = [Requirement(value) for value in project["project"]["optional-dependencies"][extra]]
    floors = [r for r in requirements if canonicalize_name(r.name) == "oauthlib"
              and (r.marker is None or r.marker.evaluate(env))]
    assert floors, f"The published {extra} extra needs a durable OAuthlib security floor"
    allowed = SpecifierSet(",".join(str(r.specifier) for r in floors))
    _assert_patched_oauthlib_floor(allowed)


def test_universal_lock_covers_oauthlib_advisories(project_files):
    _, lock = project_files
    records = [row for row in lock["package"] if row["name"] == "oauthlib"]
    assert records
    assert all(row["version"] in SpecifierSet(">=4.0.0") for row in records)


def test_google_auth_stack_stays_optional(project_files):
    project, _ = project_files
    names = {canonicalize_name(Requirement(value).name) for value in project["project"]["dependencies"]}
    assert names.isdisjoint({"oauthlib", "requests-oauthlib", "google-auth-oauthlib"})


@pytest.fixture
def oauth2():
    import_test_extra("oauthlib")
    return importlib.import_module("oauthlib.oauth2")


def test_jsonp_revocation_opt_in_is_rejected(oauth2):
    with pytest.raises(TypeError, match="enable_jsonp"):
        oauth2.RevocationEndpoint(oauth2.RequestValidator(), enable_jsonp=True)


def test_client_revocation_callback_is_rejected(oauth2):
    client = oauth2.WebApplicationClient("synthetic-client")
    with pytest.raises(TypeError, match="callback"):
        client.prepare_token_revocation_request(
            "https://oauth.invalid/revoke", "synthetic-token", callback="syntheticCallback")


def test_normal_revocation_keeps_token_in_post_body(oauth2):
    client = oauth2.WebApplicationClient("synthetic-client")
    url, headers, body = client.prepare_token_revocation_request(
        "https://oauth.invalid/revoke", "synthetic-token")
    assert url == "https://oauth.invalid/revoke"
    assert headers["Content-Type"] == "application/x-www-form-urlencoded"
    assert parse_qs(body)["token"] == ["synthetic-token"]


@pytest.mark.parametrize("method", ["plain", "S256"])
@pytest.mark.parametrize("matches", [True, False])
def test_pkce_uses_constant_time_comparison(oauth2, monkeypatch, method, matches):
    # A delegating spy proves primitive use without an unreliable timing benchmark.
    expected = VERIFIER if method == "plain" else base64.urlsafe_b64encode(
        hashlib.sha256(VERIFIER.encode()).digest()).decode().rstrip("=")
    challenge = expected if matches else "x" + expected[1:]
    calls = []
    actual_compare = hmac.compare_digest

    def compare(left, right):
        calls.append((left, right))
        return actual_compare(left, right)

    monkeypatch.setattr(hmac, "compare_digest", compare)
    grant = oauth2.AuthorizationCodeGrant(oauth2.RequestValidator())
    assert grant.validate_code_challenge(challenge, method, VERIFIER) is matches
    assert calls == [(expected, challenge)]


@pytest.fixture
def offline_flow(monkeypatch):
    requests = import_test_extra("requests")
    import_test_extra("google_auth_oauthlib")
    flow_module = importlib.import_module("google_auth_oauthlib.flow")
    # Import the actual MGA binding but never call authenticate or run a login flow.
    gdoc = _import_gdoc_client()
    assert gdoc.InstalledAppFlow is flow_module.InstalledAppFlow

    def forbidden(*args, **kwargs):
        raise AssertionError("The offline OAuth fixture must not use sockets, a browser or a local server")

    monkeypatch.setattr(socket, "create_connection", forbidden)
    monkeypatch.setattr(socket.socket, "connect", forbidden)
    monkeypatch.setattr(socket.socket, "bind", forbidden)
    monkeypatch.setattr(webbrowser, "open", forbidden)
    monkeypatch.setattr(flow_module.InstalledAppFlow, "run_local_server", forbidden)
    config = {"installed": {"client_id": "synthetic-client", "client_secret": "synthetic-secret",
              "auth_uri": "https://oauth.invalid/authorize", "token_uri": TOKEN_URL,
              "redirect_uris": [REDIRECT_URL]}}
    flow = gdoc.InstalledAppFlow.from_client_config(
        config, scopes=["openid"], state=STATE, redirect_uri=REDIRECT_URL,
        code_verifier=VERIFIER, autogenerate_code_verifier=False)
    flow.oauth2session.trust_env = False
    requests_seen = []
    payload = {"access_token": "synthetic-access", "refresh_token": "synthetic-refresh",
               "token_type": "Bearer", "expires_in": 3600, "scope": "openid"}

    class Adapter(requests.adapters.BaseAdapter):
        def send(self, request, **kwargs):
            assert request.url == TOKEN_URL
            requests_seen.append(request)
            response = requests.Response()
            response.status_code = 200
            response.headers["Content-Type"] = "application/json"
            response._content = json.dumps(payload).encode()
            response.request = request
            response.url = request.url
            return response

        def close(self):
            return None

    flow.oauth2session.mount("https://", Adapter())
    flow.oauth2session.mount("http://", Adapter())
    yield flow, requests_seen, payload
    flow.oauth2session.close()


def test_installed_client_generates_state_and_s256_challenge(offline_flow):
    flow, sent, _ = offline_flow
    url, state = flow.authorization_url()
    query = parse_qs(urlsplit(url).query)
    assert state == STATE
    assert query["state"] == [STATE]
    assert query["response_type"] == ["code"]
    assert query["client_id"] == ["synthetic-client"]
    assert query["redirect_uri"] == [REDIRECT_URL]
    assert query["code_challenge_method"] == ["S256"]
    assert query["code_challenge"] == [base64.urlsafe_b64encode(
        hashlib.sha256(VERIFIER.encode()).digest()).decode().rstrip("=")]
    assert sent == []


def test_installed_client_token_exchange_constructs_credentials(offline_flow):
    flow, sent, _ = offline_flow
    flow.authorization_url()
    token = flow.fetch_token(authorization_response=f"{REDIRECT_URL}?state={STATE}&code=synthetic-code")
    assert len(sent) == 1
    request = sent[0]
    assert request.method == "POST"
    body = request.body.decode() if isinstance(request.body, bytes) else request.body
    fields = parse_qs(body)
    assert fields["grant_type"] == ["authorization_code"]
    assert fields["code"] == ["synthetic-code"]
    assert fields["code_verifier"] == [VERIFIER]
    assert fields["redirect_uri"] == [REDIRECT_URL]
    assert token["access_token"] == "synthetic-access"
    credentials = flow.credentials
    assert credentials.token == "synthetic-access"
    assert credentials.refresh_token == "synthetic-refresh"
    assert credentials.token_uri == TOKEN_URL
    assert credentials.client_id == "synthetic-client"


def test_state_mismatch_is_rejected_before_transport(offline_flow, oauth2):
    flow, sent, _ = offline_flow
    flow.authorization_url()
    with pytest.raises(oauth2.MismatchingStateError):
        flow.fetch_token(authorization_response=f"{REDIRECT_URL}?state=wrong&code=synthetic-code")
    assert sent == []


@pytest.mark.parametrize("kind", ["missing_access_token", "invalid_grant"])
def test_invalid_token_response_is_not_accepted(offline_flow, oauth2, kind):
    flow, sent, payload = offline_flow
    flow.authorization_url()
    payload.clear()
    if kind == "invalid_grant":
        payload.update(error="invalid_grant")
        error = oauth2.InvalidGrantError
    else:
        payload.update(token_type="Bearer")
        error = oauth2.MissingTokenError
    with pytest.raises(error):
        flow.fetch_token(authorization_response=f"{REDIRECT_URL}?state={STATE}&code=synthetic-code")
    assert len(sent) == 1


@pytest.mark.parametrize("specifier", [
    "!=3.3.1", ">=3.3.0,!=3.3.1", ">=3.2.2,!=3.3.1",
    "==4.*", "==4.0.*", ">=4.0.0rc1", ">=4.0.0.dev0",
])
def test_published_floor_rejects_weak_specifier_mutations(specifier):
    """The floor proof must reject affected releases and pre-fix prereleases (#1166)."""
    with pytest.raises(AssertionError):
        _assert_patched_oauthlib_floor(SpecifierSet(specifier))


@pytest.mark.parametrize("specifier", [">=4", "~=4.0", ">=4.0.0,==4.*"])
def test_published_floor_accepts_equivalent_safe_constraints(specifier):
    """Prove semantic lower bounds without depending on one requirement spelling."""
    _assert_patched_oauthlib_floor(SpecifierSet(specifier))

# Exact observed notice from the pinned Google dependency on Python 3.10.
_GDOC_WARNING_MODULE = "google.api_core._python_version_support"
_GDOC_SUPPORT_WARNING = (
    f"You are using a Python version ({sys.version.split()[0]}) which Google will stop "
    "supporting in new releases of google.api_core once it reaches its end of life "
    "(2026-10-04). Please upgrade to the latest Python version, or at least Python 3.11, "
    "to continue receiving updates for google.api_core past that date."
)


def _import_gdoc_client() -> ModuleType:
    """Assert the pinned Python 3.10 notice only during the gdoc import (#1174)."""
    with warnings.catch_warnings(record=True) as captured:
        if sys.version_info[:2] == (3, 10):
            warnings.filterwarnings(
                "always", message=re.escape(_GDOC_SUPPORT_WARNING) + r"\Z",
                category=FutureWarning, module=re.escape(_GDOC_WARNING_MODULE) + r"\Z",
            )
        import_test_extra("google_auth_oauthlib")
        import_test_extra("googleapiclient")
        client = importlib.import_module("scripts.gdoc.edit_gdoc")
    # Cached imports may emit no notice; unrelated warnings keep the outer policy.
    assert len(captured) <= 1
    assert not captured or sys.version_info[:2] == (3, 10)
    for warning in captured:
        assert warning.category is FutureWarning
        assert str(warning.message) == _GDOC_SUPPORT_WARNING
        source_file = sys.modules[_GDOC_WARNING_MODULE].__file__
        assert source_file is not None
        assert Path(warning.filename).resolve() == Path(source_file).resolve()
    return client


_GDOC_IMPORT_PROBE = r"""
import importlib.util, json, pathlib, sys, warnings
from tests.test_oauthlib_security import (
    ROOT, _GDOC_SUPPORT_WARNING, _GDOC_WARNING_MODULE, _import_gdoc_client,
)
root, scenario = pathlib.Path(sys.argv[1]), sys.argv[2]
assert "scripts.gdoc.edit_gdoc" not in sys.modules
assert "google.api_core" not in sys.modules
if scenario != "real":
    for name in (
        "scripts", "scripts/gdoc", "google", "google/api_core",
        "google_auth_oauthlib", "googleapiclient",
    ):
        directory = root / name
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "__init__.py").write_text("")
    warning_module = _GDOC_WARNING_MODULE
    if scenario == "wrong-module":
        warning_module += "_unexpected"
    message = _GDOC_SUPPORT_WARNING
    if scenario == "changed-message":
        message += " Unexpected new diagnostic."
    elif scenario == "case-changed-message":
        message = message.replace("You are using", "YOU ARE USING")
    category = "FutureWarning"
    body = "import warnings\n"
    if scenario == "wrong-category":
        category = "DeprecationWarning"
    elif scenario == "subclass-category":
        body += "class ChangedWarning(FutureWarning): pass\n"
        category = "ChangedWarning"
    if scenario == "wrong-filename":
        body += (
            f"warnings.warn_explicit({message!r}, {category}, "
            f"filename='unexpected-warning-origin.py', lineno=1, module={warning_module!r})\n"
        )
    elif scenario != "after-context":
        body += f"warnings.warn({message!r}, {category})\n"
        if scenario == "duplicate-notice":
            body += f"warnings.warn({message!r}, {category})\n"
    (root / (warning_module.replace(".", "/") + ".py")).write_text(body)
    (root / "scripts/gdoc/edit_gdoc.py").write_text(
        f"import {warning_module}\nEXECUTION_COUNT = globals().get('EXECUTION_COUNT', 0) + 1\n"
    )
    sys.path.insert(0, str(root))
warnings.simplefilter("error")
before = list(warnings.filters)
before_showwarning = warnings.showwarning
accept = scenario in {"real", "after-context"} or (
    scenario == "known" and sys.version_info[:2] == (3, 10)
)
try:
    if accept:
        module = _import_gdoc_client()
        assert _import_gdoc_client() is module
        if scenario == "real":
            assert pathlib.Path(module.__file__).resolve() == (
                ROOT / "scripts/gdoc/edit_gdoc.py"
            ).resolve()
        else:
            assert module.EXECUTION_COUNT == 1
    else:
        try:
            _import_gdoc_client()
        except (FutureWarning, DeprecationWarning, AssertionError):
            pass
        else:
            raise AssertionError("Unexpected warning was accepted")
finally:
    assert warnings.filters == before
    assert warnings.showwarning is before_showwarning
try:
    warnings.warn_explicit(
        _GDOC_SUPPORT_WARNING, FutureWarning, filename="outside-gdoc-context.py",
        lineno=1, module=_GDOC_WARNING_MODULE,
    )
except FutureWarning:
    pass
else:
    raise AssertionError("Strict warning policy leaked outside the gdoc import")
print(json.dumps({"scenario": scenario, "accepted": accept, "strict_policy_restored": True}))
"""


def _run_gdoc_import_probe(tmp_path: Path, scenario: str) -> dict[str, Any]:
    """Run a bounded fresh process; fixture files remain outside the checkout."""
    env = {
        **os.environ,
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONPATH": os.pathsep.join((str(ROOT / "src"), str(ROOT))),
    }
    result = subprocess.run(
        [sys.executable, "-B", "-W", "error", "-c", _GDOC_IMPORT_PROBE,
         str(tmp_path), scenario],
        cwd=ROOT, env=env, capture_output=True, text=True, timeout=30,
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def test_real_gdoc_fresh_and_cached_imports_restore_strict_warnings(tmp_path: Path) -> None:
    """Use the actual MGA import; missing extras follow the shared optional policy."""
    import_test_extra("google_auth_oauthlib")
    import_test_extra("googleapiclient")
    result = _run_gdoc_import_probe(tmp_path, "real")
    assert result == {"scenario": "real", "accepted": True, "strict_policy_restored": True}


@pytest.mark.parametrize("scenario", [
    "known", "changed-message", "case-changed-message", "wrong-module",
    "wrong-category", "subclass-category", "wrong-filename", "duplicate-notice",
    "after-context",
])
def test_gdoc_import_warning_boundary_rejects_unexpected_notices(
    tmp_path: Path, scenario: str,
) -> None:
    """Real minimal modules exercise warning identity and filter restoration (#1174)."""
    result = _run_gdoc_import_probe(tmp_path, scenario)
    accepted = scenario == "after-context" or (
        scenario == "known" and sys.version_info[:2] == (3, 10)
    )
    assert result == {
        "scenario": scenario, "accepted": accepted, "strict_policy_restored": True,
    }
