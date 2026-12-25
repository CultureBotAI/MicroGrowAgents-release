"""Actual downloader and unsigned botocore transport compatibility (#1154)."""

from __future__ import annotations

import importlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
from types import ModuleType
import warnings

import pytest
import requests
import yaml

from microgrowagents.download import download
from tests.optional_runtime_requirements import import_test_extra
from tests.urllib3_transport_fixtures import PAYLOAD, encoded_body, loopback_server


_GOOGLE_WARNING_MODULE = "google.api_core._python_version_support"
_GOOGLE_SUPPORT_WARNING = (
    f"You are using a Python version ({platform.python_version()}) which Google will stop "
    "supporting in new releases of google.api_core once it reaches its end of life "
    "(2026-10-04). Please upgrade to the latest Python version, or at least Python 3.11, "
    "to continue receiving updates for google.api_core past that date."
)


def _import_kghub_transport() -> ModuleType:
    """Assert the known Google Python 3.10 support notice only during import (#1165)."""
    # Isolate dependency-added filters on every interpreter; only Python 3.10
    # receives the one exact capture rule below.
    with warnings.catch_warnings(record=True) as captured:
        if sys.version_info[:2] == (3, 10):
            warnings.filterwarnings(
                "always", message=re.escape(_GOOGLE_SUPPORT_WARNING) + r"\Z",
                category=FutureWarning, module=re.escape(_GOOGLE_WARNING_MODULE) + r"\Z",
            )
        import_test_extra("kghub_downloader")
        transport = importlib.import_module("kghub_downloader.download")
    # Cached imports may emit nothing. A fresh import emits this one known notice;
    # every other warning still follows the outer warnings-as-errors policy.
    assert len(captured) <= 1
    assert not captured or sys.version_info[:2] == (3, 10)
    for warning in captured:
        assert warning.category is FutureWarning
        assert str(warning.message) == _GOOGLE_SUPPORT_WARNING
        source_file = sys.modules[_GOOGLE_WARNING_MODULE].__file__
        assert source_file is not None
        assert Path(warning.filename).resolve() == Path(source_file).resolve()
    return transport


@pytest.mark.parametrize("mode", ["plain", "chunked", "gzip", "gzip-file"])
def test_yaml_downloader_uses_real_transport_and_preserves_existing_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: str,
) -> None:
    """MGA's YAML wrapper reaches the real kghub HTTP handler and reuses local bytes."""
    transport = _import_kghub_transport()
    manifest, output = tmp_path / "download.yaml", tmp_path / "downloaded"
    with loopback_server(tmp_path) as server, requests.Session() as session:
        session.trust_env = False
        # Only choose the real Session so ambient proxies/netrc cannot escape the
        # fixture. requests' adapter, HTTP parser and body streaming remain real.
        monkeypatch.setattr(transport, "requests", session)
        manifest.write_text(yaml.safe_dump([{"url": server.url + "/" + mode, "local_name": "fixture.bin"}]))
        download(str(manifest), str(output), ignore_cache=False)
        destination = output / "fixture.bin"
        expected = encoded_body(mode) if mode == "gzip-file" else PAYLOAD
        assert destination.read_bytes() == expected
        before = destination.stat()
        download(str(manifest), str(output), ignore_cache=False)
        after = destination.stat()
        assert destination.read_bytes() == expected
        assert (after.st_size, after.st_mtime_ns, after.st_ino, after.st_mode) == (
            before.st_size, before.st_mtime_ns, before.st_ino, before.st_mode,
        )
        assert server.requests == [("/" + mode, None)]


@pytest.mark.parametrize("mode", ["plain", "chunked", "gzip", "gzip-file"])
def test_unsigned_botocore_session_uses_loopback_without_credentials(
    tmp_path: Path, mode: str,
) -> None:
    """Use the low-level adapter, not an SDK client or credential provider."""
    import_test_extra("botocore")
    request_module = importlib.import_module("botocore.awsrequest")
    session_module = importlib.import_module("botocore.httpsession")
    with loopback_server(tmp_path) as server:
        request = request_module.AWSRequest(method="GET", url=server.url + "/" + mode).prepare()
        assert "Authorization" not in request.headers
        session = session_module.URLLib3Session(proxies={}, timeout=(1, 1))
        try:
            response = session.send(request)
            try:
                assert response.status_code == 200
                # Botocore deliberately uses decode_content=False, unlike Requests.
                assert response.content == encoded_body(mode)
            finally:
                response.raw.close()
        finally:
            session.close()
        assert server.requests == [("/" + mode, None)]


_IMPORT_PROBE = r"""
import importlib.util, json, pathlib, sys, warnings
from tests.test_download_transport_compatibility import (
    _GOOGLE_SUPPORT_WARNING, _GOOGLE_WARNING_MODULE, _import_kghub_transport,
)
root, scenario = pathlib.Path(sys.argv[1]), sys.argv[2]
if scenario != "real":
    assert "kghub_downloader" not in sys.modules
    assert "google.api_core" not in sys.modules
    for name in ("kghub_downloader", "google", "google/api_core"):
        directory = root / name
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "__init__.py").write_text("")
    warning_module = _GOOGLE_WARNING_MODULE
    if scenario == "wrong-module":
        warning_module = "google.api_core.unexpected_support"
    message = _GOOGLE_SUPPORT_WARNING
    if scenario == "changed-message":
        message += " Unexpected new diagnostic."
    elif scenario == "case-changed-message":
        message = message.replace("You are using", "YOU ARE USING")
    category = "FutureWarning"
    prefix = "import warnings\n"
    if scenario == "wrong-category":
        category = "DeprecationWarning"
    elif scenario == "subclass-category":
        prefix += "class ChangedWarning(FutureWarning): pass\n"
        category = "ChangedWarning"
    body = prefix
    if scenario != "after-context":
        body += f"warnings.warn({message!r}, {category})\n"
    (root / (warning_module.replace(".", "/") + ".py")).write_text(body)
    (root / "kghub_downloader/__init__.py").write_text(f"import {warning_module}\n")
    (root / "kghub_downloader/download.py").write_text("SYNTHETIC = True\n")
    sys.path.insert(0, str(root))
else:
    assert importlib.util.find_spec("kghub_downloader") is not None
    assert "kghub_downloader" not in sys.modules
    assert "google.api_core" not in sys.modules
before = list(warnings.filters)
accept = scenario in {"real", "after-context"} or (scenario == "known" and sys.version_info[:2] == (3, 10))
if accept:
    transport = _import_kghub_transport()
    assert _import_kghub_transport() is transport
    if scenario != "real":
        assert transport.SYNTHETIC is True
else:
    try:
        _import_kghub_transport()
    except (FutureWarning, DeprecationWarning, AssertionError):
        pass
    else:
        raise AssertionError("Unexpected warning was accepted")
assert warnings.filters == before, "Importer changed the outer warning policy"
try:
    warnings.warn_explicit(_GOOGLE_SUPPORT_WARNING, FutureWarning, filename="outside-context.py", lineno=1, module=_GOOGLE_WARNING_MODULE)
except FutureWarning:
    pass
else:
    raise AssertionError("Known warning leaked beyond the import context")
print(json.dumps({"scenario": scenario, "accepted": accept, "strict_policy_restored": True}))
"""


def _run_import_probe(tmp_path: Path, scenario: str) -> dict:
    """Use a fresh interpreter so real and synthetic imports cannot share a cache."""
    root = Path(__file__).resolve().parents[1]
    environment = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    environment["PYTHONPATH"] = str(root) + os.pathsep + environment.get("PYTHONPATH", "")
    result = subprocess.run(
        [sys.executable, "-B", "-W", "error", "-c", _IMPORT_PROBE, str(tmp_path), scenario],
        cwd=tmp_path, env=environment, capture_output=True, text=True, timeout=30,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    return json.loads(result.stdout)


def test_real_downloader_fresh_and_cached_imports_keep_strict_warning_policy(tmp_path: Path) -> None:
    """The supported-Python import succeeds without weakening unrelated warnings (#1165)."""
    if importlib.util.find_spec("kghub_downloader") is None:
        import_test_extra("kghub_downloader")
    result = _run_import_probe(tmp_path, "real")
    assert result == {"scenario": "real", "accepted": True, "strict_policy_restored": True}


@pytest.mark.parametrize("scenario", [
    "known", "changed-message", "case-changed-message", "wrong-module",
    "wrong-category", "subclass-category", "after-context",
])
def test_downloader_warning_boundary_uses_real_imports(tmp_path: Path, scenario: str) -> None:
    """Only the exact known Python 3.10 warning may pass the local import boundary (#1165)."""
    result = _run_import_probe(tmp_path, scenario)
    expected = scenario == "after-context" or (scenario == "known" and sys.version_info[:2] == (3, 10))
    assert result == {"scenario": scenario, "accepted": expected, "strict_policy_restored": True}
