"""GTDB fetches verify TLS even without a system CA installation (#1201)."""

from __future__ import annotations

import gzip
import hashlib
import ssl
from pathlib import Path
from urllib.error import URLError

import certifi
import pytest

from scripts import taxonomy_sources as taxonomy


def _source(tmp_path: Path) -> taxonomy.Source:
    content = b"genome\ttaxonomy\n"
    archive = tmp_path / "source.tsv.gz"
    archive.write_bytes(gzip.compress(content, mtime=0))
    return taxonomy.Source("gtdb_ar53", "ar53.tsv", len(content),
                           hashlib.sha256(content).hexdigest(), "upstream",
                           archive.as_uri(), "")


def test_fetch_supplies_verified_ca_context_without_system_roots(tmp_path, monkeypatch):
    """Simulate the uninitialized python.org CA store, then use a real file transfer."""
    for name in ("SSL_CERT_FILE", "SSL_CERT_DIR"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(ssl.SSLContext, "load_default_certs", lambda self, *args: None)
    expected_roots = ssl.create_default_context(cafile=certifi.where()).get_ca_certs(binary_form=True)
    original_open = taxonomy.urlopen
    calls = []

    def checked_open(url, **kwargs):
        context = kwargs.get("context")
        assert isinstance(context, ssl.SSLContext), "fetch must supply its verified TLS context"
        assert context.verify_mode == ssl.CERT_REQUIRED
        assert context.check_hostname is True
        assert set(expected_roots) <= set(context.get_ca_certs(binary_form=True))
        calls.append(url)
        return original_open(url, **kwargs)

    monkeypatch.setattr(taxonomy, "urlopen", checked_open)
    source = _source(tmp_path)
    clone = tmp_path / "clone"
    assert taxonomy.install(source, clone) == "installed"
    assert calls == [source.url]
    assert (clone / "data/taxonomy/ar53.tsv").read_bytes() == b"genome\ttaxonomy\n"


@pytest.mark.parametrize("name", ["SSL_CERT_FILE", "SSL_CERT_DIR"])
@pytest.mark.parametrize("value", ["", "explicit-custom-location"])
def test_explicit_ca_configuration_does_not_consult_certifi(monkeypatch, name, value):
    for variable in ("SSL_CERT_FILE", "SSL_CERT_DIR"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv(name, value)

    def unexpected_bundle():
        pytest.fail("explicit OpenSSL trust configuration must not be replaced")

    monkeypatch.setattr(certifi, "where", unexpected_bundle)
    context = taxonomy._download_ssl_context()
    assert context.verify_mode == ssl.CERT_REQUIRED
    assert context.check_hostname is True


def test_certificate_rejection_is_not_retried_and_leaves_no_partial(tmp_path, monkeypatch):
    source = _source(tmp_path)
    calls = []

    def rejected_open(url, **kwargs):
        calls.append(url)
        raise URLError(ssl.SSLCertVerificationError("untrusted test certificate"))

    monkeypatch.setattr(taxonomy, "urlopen", rejected_open)
    clone = tmp_path / "clone"
    with pytest.raises(URLError, match="untrusted test certificate"):
        taxonomy.install(source, clone)
    assert calls == [source.url]
    assert list((clone / "data/taxonomy").iterdir()) == []
