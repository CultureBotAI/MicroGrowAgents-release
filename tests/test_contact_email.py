"""The literature-API contact address comes from the caller or the environment, never source (#1602)."""

from __future__ import annotations

import pytest

from microgrowagents.utils.contact_email import ENV, MissingContactEmail, contact_email


def test_an_explicit_value_wins(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(ENV, "env@example.org")
    assert contact_email("cli@example.org") == "cli@example.org"


def test_the_environment_is_the_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(ENV, "  env@example.org ")
    assert contact_email() == "env@example.org"
    assert contact_email("") == "env@example.org"


@pytest.mark.parametrize("value", [None, "", "   "])
def test_no_address_is_a_loud_error(monkeypatch: pytest.MonkeyPatch, value: str | None) -> None:
    """Without an address the APIs refuse quietly; the caller must hear about it first."""
    monkeypatch.delenv(ENV, raising=False)
    with pytest.raises(MissingContactEmail, match=ENV):
        contact_email(value)


def test_the_pdf_extractor_refuses_an_empty_address() -> None:
    from microgrowagents.agents.pdf_evidence_extractor import PDFEvidenceExtractor

    with pytest.raises(ValueError, match="contact address"):
        PDFEvidenceExtractor(email="  ")
