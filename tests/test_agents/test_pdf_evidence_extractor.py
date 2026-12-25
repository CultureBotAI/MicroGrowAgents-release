"""Tests for PDFEvidenceExtractor's text-extraction path (#441).

Written for the PyPDF2 → pypdf migration: PyPDF2 is abandoned upstream with an
unpatchable advisory (Dependabot GHSA on 3.0.1, no fixed release), while pypdf —
its maintained successor, already a direct dependency — exposes the identical
``PdfReader`` API. The extraction test fails against the old code the moment
PyPDF2 leaves the lockfile (its ImportError fallback returns None), so it pins
the migration rather than the library name.
"""

from pathlib import Path

from microgrowagents.agents.pdf_evidence_extractor import PDFEvidenceExtractor


def _minimal_pdf() -> bytes:
    """One page, Helvetica, the text "Hello MGA" — with a correct xref table.

    Handcrafted so the test needs no PDF-writing dependency; the xref offsets
    are computed, not pasted, because a missing/inconsistent xref is exactly
    what strict readers reject ("EOF marker not found" on the first cut).
    """
    stream = b"BT /F1 24 Tf 72 720 Td (Hello MGA) Tj ET"
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream
        + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = b"%PDF-1.4\n"
    offsets = []
    for i, body in enumerate(objs, start=1):
        offsets.append(len(out))
        out += str(i).encode() + b" 0 obj\n" + body + b"\nendobj\n"
    xref_pos = len(out)
    out += b"xref\n0 6\n0000000000 65535 f \n"
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += (b"trailer\n<< /Root 1 0 R /Size 6 >>\nstartxref\n"
            + str(xref_pos).encode() + b"\n%%EOF\n")
    return out


def test_extract_text_from_pdf(tmp_path: Path) -> None:
    pdf = tmp_path / "minimal.pdf"
    pdf.write_bytes(_minimal_pdf())
    extractor = PDFEvidenceExtractor(use_fallback_pdf=False)
    text = extractor._extract_text_from_pdf(pdf)
    assert text is not None, "extraction returned None — reader import failed?"
    assert "Hello MGA" in text


def test_extract_text_returns_none_on_garbage(tmp_path: Path) -> None:
    """Corrupt input goes through the external-parser except branch, not up."""
    bad = tmp_path / "not_a.pdf"
    bad.write_bytes(b"this is not a pdf at all")
    extractor = PDFEvidenceExtractor(use_fallback_pdf=False)
    assert extractor._extract_text_from_pdf(bad) is None
