"""Runtime security boundaries for the urllib3 upgrade (#1154)."""

from __future__ import annotations

import os
from pathlib import Path
import ssl
import subprocess
import sys
import warnings

from packaging.markers import default_environment
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name
from packaging.specifiers import SpecifierSet
from packaging.version import Version
import pytest

from tests.release_tree import unless_shipped
from requests_cache import CachedSession
from urllib3 import ProxyManager
from urllib3.exceptions import InsecureRequestWarning, MaxRetryError, ProtocolError, ProxyError, SSLError
from urllib3.util import Timeout
import yaml

from tests.urllib3_transport_fixtures import (
    PAYLOAD, chunked_wire, loopback_server, proxy_context, response_from_wire,
)

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib

ROOT = Path(__file__).resolve().parents[1]
LINE_LIMIT = 65536


def _assert_secure_published_urllib3_policy(policy: SpecifierSet) -> None:
    """Prove sufficient release bounds independently of requirement formatting (#1171)."""
    floor, next_major = Version("2.8.0"), Version("3")
    # Recognize order and compatible-release bounds, not a general PEP 440 solver.
    # Isolated exclusions such as !=2.7 or !=3.0 prove neither interval edge.
    bounds = [
        (item.operator, Version(item.version)) for item in policy
        if item.operator in {">", ">=", "<", "<=", "~="}
    ]
    assert any(
        operator in {">", ">=", "~="} and version >= floor
        for operator, version in bounds
    ), "Publish a lower bound at or above the patched release"
    assert any(
        version.epoch == 0 and (
            (operator in {"<", "<="} and version.major < next_major.major)
            or (operator == "<" and version == next_major)
            or (operator == "~=" and version.major == floor.major and len(version.release) >= 2)
        )
        for operator, version in bounds
    ), "Publish an upper bound excluding every 3.x release"
    assert "2.7.0" not in policy
    assert "2.8.0" in policy and "2.9.0" in policy
    assert "3.0.0" not in policy


@pytest.mark.parametrize("text", [">=2.8.0,<3", ">=2.8,<3.0", "~=2.8"])
def test_security_policy_proof_accepts_equivalent_bounds(text: str) -> None:
    """Equivalent secure range spellings must remain valid (#1171)."""
    _assert_secure_published_urllib3_policy(SpecifierSet(text))


@pytest.mark.parametrize("text", [
    "!=2.7.0,<3", ">2.7.0,<3", ">=2.8.0,!=3.0.0", ">=2.8.0", "<3",
    ">=2.8.0rc1,<3", ">=2.8.0.dev1,<3", ">=2.8.0,<=3", ">=2.8.0,<3.0rc1",
])
def test_security_policy_proof_rejects_incomplete_or_premature_bounds(text: str) -> None:
    """Point exclusions and prerelease lower bounds cannot prove the safe interval (#1171)."""
    with pytest.raises(AssertionError):
        _assert_secure_published_urllib3_policy(SpecifierSet(text))


@pytest.mark.parametrize("python_version", ["3.10", "3.13"])
def test_published_dependency_rejects_affected_and_next_major_versions(python_version: str) -> None:
    """The base wheel policy must survive a fresh downstream resolution."""
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())
    requirements = [Requirement(value) for value in project["project"]["dependencies"]]
    environment = {**default_environment(), "python_version": python_version, "python_full_version": python_version + ".0"}
    policies = [
        item.specifier for item in requirements
        if canonicalize_name(item.name) == "urllib3"
        and (item.marker is None or item.marker.evaluate(environment))
    ]
    assert len(policies) == 1, "Publish the urllib3 security boundary in base metadata"
    policy = policies[0]
    _assert_secure_published_urllib3_policy(policy)
    assert "3.10" in SpecifierSet(project["project"]["requires-python"])


def test_every_locked_urllib3_variant_is_patched() -> None:
    """Check the universal lock, including non-host branches."""
    lock = tomllib.loads((ROOT / "uv.lock").read_text())
    versions = [item["version"] for item in lock["package"] if item["name"] == "urllib3"]
    assert versions
    assert all(version in SpecifierSet(">=2.8.0,<3") for version in versions)


@unless_shipped(".github/workflows/main.yaml")
def test_all_extras_test_job_requires_optional_adapter_execution() -> None:
    """The job promising all extras must fail missing transport/OAuth adapters."""
    workflow = yaml.safe_load((ROOT / ".github/workflows/main.yaml").read_text())
    required_jobs = [
        job for job in workflow["jobs"].values()
        if any("--all-extras" in step.get("run", "") for step in job.get("steps", []))
    ]
    assert required_jobs
    for job in required_jobs:
        steps = [step for step in job["steps"] if step.get("id") == "tests"]
        assert len(steps) == 1
        assert steps[0]["env"]["MGA_REQUIRE_ALL_EXTRAS"] == "1"


@pytest.mark.parametrize("method", ["stream", "read_chunked"])
@pytest.mark.parametrize("kind", ["size", "trailer"])
@pytest.mark.parametrize("length", [LINE_LIMIT, LINE_LIMIT + 1])
def test_chunk_framing_line_limits(method: str, kind: str, length: int) -> None:
    """A framing line at the boundary works; one byte over is rejected."""
    if kind == "size":
        line = b"1;" + b"a" * (length - 4) + b"\r\n"
        body = line + b"Z\r\n0\r\n\r\n"
    else:
        line = b"X:" + b"a" * (length - 4) + b"\r\n"
        body = b"1\r\nZ\r\n0\r\n" + line + b"\r\n"
    assert len(line) == length
    with response_from_wire(body) as response:
        if length > LINE_LIMIT:
            with pytest.raises(ProtocolError, match=f"chunk {kind} line exceeded"):
                b"".join(getattr(response, method)(amt=50, decode_content=True))
        else:
            assert b"".join(getattr(response, method)(amt=50)) == b"Z"


@pytest.mark.parametrize("method", ["stream", "read_chunked"])
@pytest.mark.parametrize("kind", ["size", "trailer"])
def test_unterminated_framing_line_is_bounded(method: str, kind: str) -> None:
    """Finite malicious input proves the framing error without allocating unbounded data."""
    line = (b"1;" if kind == "size" else b"X:") + b"a" * LINE_LIMIT
    body = line if kind == "size" else b"1\r\nZ\r\n0\r\n" + line
    with response_from_wire(body) as response:
        with pytest.raises(ProtocolError, match=f"chunk {kind} line exceeded"):
            b"".join(getattr(response, method)(amt=50))


@pytest.mark.parametrize("method", ["stream", "read_chunked"])
def test_large_legitimate_body_is_not_a_framing_violation(method: str) -> None:
    """The 64 KiB limit applies to framing, not response content."""
    expected = b"synthetic large body\n" * 10000
    assert len(expected) > LINE_LIMIT
    with response_from_wire(chunked_wire(expected)) as response:
        assert b"".join(getattr(response, method)(amt=8192)) == expected


_DEFLATE_CHILD = r"""
import json, pathlib, sys, zlib
import urllib3
from tests.urllib3_transport_fixtures import chunked_wire, response_from_wire
root, method, tail = pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[3] == "True"
root.joinpath("ready.json").write_text(json.dumps({"urllib3": urllib3.__version__, "method": method}))
encoded = zlib.compress(b"A" * 100) + (b"tail" if tail else b"")
with response_from_wire(chunked_wire(encoded), "deflate") as response:
    decoded = b"".join(getattr(response, method)(amt=50, decode_content=True))
root.joinpath("decoded.bin").write_bytes(decoded)
"""


@pytest.mark.parametrize("method", ["stream", "read_chunked"])
@pytest.mark.parametrize("tail", [False, True], ids=["valid-stream", "trailing-bytes"])
def test_chunked_deflate_terminates_after_stream_end(
    tmp_path: Path, method: str, tail: bool,
) -> None:
    """A process watchdog bounds the affected CPU loop; network timeouts cannot."""
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    command = [sys.executable, "-B", "-c", _DEFLATE_CHILD, str(tmp_path), method, str(tail)]
    process = subprocess.Popen(command, cwd=tmp_path, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        stdout, stderr = process.communicate(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        stdout, stderr = process.communicate(timeout=2)
        ready = tmp_path / "ready.json"
        assert ready.is_file(), "Deflate child never reached the measured operation"
        pytest.fail(f"Deflate operation did not terminate after readiness: {ready.read_text()}")
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(timeout=2)
    assert process.returncode == 0, (stdout + stderr).decode(errors="replace")
    assert (tmp_path / "decoded.bin").read_bytes() == b"A" * 100


def _target_context(required: bool) -> ssl.SSLContext:
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    if not required:
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
    return context


def _forward(proxy_url: str, proxy: ssl.SSLContext, target: ssl.SSLContext) -> bytes:
    with warnings.catch_warnings():
        # The target is intentionally unverified in one control; proxy verification
        # itself is mandatory and checked through a real certificate failure.
        warnings.simplefilter("ignore", InsecureRequestWarning)
        # Supplying distinct target/proxy contexts is intentional in this regression.
        warnings.filterwarnings(
            "ignore", category=FutureWarning,
            message=r"Passing ssl_context when use_forwarding_for_https=True is deprecated.*",
        )
        with ProxyManager(
            proxy_url, use_forwarding_for_https=True, proxy_ssl_context=proxy,
            ssl_context=target, cert_reqs=target.verify_mode,
            timeout=Timeout(connect=1, read=1), retries=False,
        ) as manager:
            response = manager.request("GET", "https://origin.invalid/forwarded")
            try:
                return response.data
            finally:
                response.close()


def _certificate_failure(error: BaseException) -> bool:
    pending: list[object] = [error]
    seen: set[int] = set()
    while pending:
        item = pending.pop()
        if id(item) in seen or not isinstance(item, BaseException):
            continue
        seen.add(id(item))
        if isinstance(item, ssl.SSLCertVerificationError):
            return True
        pending.extend(item.args)
        pending.extend([item.__cause__, item.__context__, getattr(item, "reason", None)])
    return False


@pytest.mark.parametrize("target_required", [False, True])
def test_forwarding_proxy_uses_its_own_trust_and_preserves_context(
    tmp_path: Path, target_required: bool,
) -> None:
    """Proxy trust must work even when the target's distinct context trusts no CA."""
    proxy = proxy_context(trusted=True)
    policy = (proxy.verify_mode, proxy.check_hostname)
    with loopback_server(tmp_path, tls=True) as server:
        for _ in range(2):
            assert _forward(server.url, proxy, _target_context(target_required)) == PAYLOAD
            assert (proxy.verify_mode, proxy.check_hostname) == policy
        assert server.requests == [("https://origin.invalid/forwarded", None)] * 2


def test_untrusted_forwarding_proxy_cannot_borrow_lenient_target_policy(tmp_path: Path) -> None:
    """Reject an untrusted real certificate on repeated use of the same proxy context."""
    proxy = proxy_context(trusted=False)
    policy = (proxy.verify_mode, proxy.check_hostname)
    with loopback_server(tmp_path, tls=True) as server:
        for _ in range(2):
            with pytest.raises((SSLError, ProxyError, MaxRetryError)) as caught:
                _forward(server.url, proxy, _target_context(False))
            assert _certificate_failure(caught.value), "Failure must be certificate verification"
            assert (proxy.verify_mode, proxy.check_hostname) == policy
        assert server.requests == []


@pytest.mark.parametrize("mode", ["plain", "chunked", "gzip"])
def test_real_requests_cache_survives_session_reopen(tmp_path: Path, mode: str) -> None:
    """Exercise HTTPAdapter and SQLite serialization without replacing transport."""
    cache_path = str(tmp_path / "response-cache")
    with loopback_server(tmp_path) as server:
        for cached in (False, True):
            with CachedSession(cache_path, backend="sqlite") as session:
                session.trust_env = False
                with session.get(server.url + "/" + mode, timeout=(1, 1)) as response:
                    assert response.status_code == 200
                    assert response.content == PAYLOAD
                    assert response.from_cache is cached
        assert server.requests == [("/" + mode, None)]
