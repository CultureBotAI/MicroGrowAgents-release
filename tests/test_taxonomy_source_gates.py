"""Taxonomy and corpus gate regression contracts use real minimal inputs (#1032)."""

from pathlib import Path
from collections.abc import Callable
from inspect import unwrap

import pytest

from microgrowagents.services.taxonomy_validator import TaxonomyValidator
from tests import test_evidence_extraction as evidence_tests


SOURCE_FILES = {
    "gtdb": ("bac120_taxonomy_r226.tsv", "ar53_taxonomy_r226.tsv"),
    "lpsn": ("lpsn_gss_2026-01-08.csv",),
    "ncbi": ("ncbitaxon_nodes.tsv",),
}


@pytest.fixture
def evidence_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point only the test fixtures at a disposable checkout root."""
    monkeypatch.setattr(evidence_tests, "__file__", str(tmp_path / "tests/test_evidence_extraction.py"))
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _require_gate_runs(gate: Callable[[], None]) -> None:
    try:
        gate()
    except pytest.skip.Exception as error:
        pytest.fail(f"present input was incorrectly skipped: {error}")


@pytest.mark.parametrize("source", SOURCE_FILES)
def test_any_complete_taxonomy_source_runs_the_organism_tests(evidence_root: Path, source: str) -> None:
    root = evidence_root / "data/taxonomy"
    root.mkdir(parents=True)
    for name in SOURCE_FILES[source]:
        (root / name).write_text("available input\n")
    _require_gate_runs(unwrap(evidence_tests.taxonomy_files))


@pytest.mark.parametrize("present", [None, "bac120_taxonomy_r226.tsv", "ar53_taxonomy_r226.tsv"])
def test_missing_or_incomplete_taxonomy_names_every_missing_file_and_code_defect(
    evidence_root: Path, present: str | None,
) -> None:
    root = evidence_root / "data/taxonomy"
    root.mkdir(parents=True)
    if present:
        (root / present).write_text("only half a source\n")
    with pytest.raises(pytest.skip.Exception) as caught:
        unwrap(evidence_tests.taxonomy_files)()
    message = str(caught.value)
    assert "#1027" in message
    for names in SOURCE_FILES.values():
        for name in names:
            if name != present:
                assert str(root / name) in message


@pytest.mark.parametrize("source", SOURCE_FILES)
def test_validator_loads_the_public_source_filenames(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, source: str,
) -> None:
    """Renaming a source in the public contract must also rename its real loader input."""
    taxonomy = tmp_path / "data/taxonomy"
    taxonomy.mkdir(parents=True)
    monkeypatch.setattr(evidence_tests, "__file__", str(tmp_path / "tests/test_evidence_extraction.py"))
    names = {key: tuple(f"source-{key}-{i}.txt" for i, _ in enumerate(files))
             for key, files in SOURCE_FILES.items()}
    monkeypatch.setattr(TaxonomyValidator, "SOURCE_FILES", names)
    if source == "gtdb":
        (taxonomy / names[source][0]).write_text(
            "GCF_1\td__Bacteria;g__Escherichia;s__Escherichia coli\n"
            "GCF_2\td__Bacteria;g__Bacillus;s__Bacillus subtilis\n"
        )
        (taxonomy / names[source][1]).write_text("")
    elif source == "lpsn":
        (taxonomy / names[source][0]).write_text(
            "genus_name,sp_epithet\nEscherichia,coli\nBacillus,subtilis\n"
        )
    else:
        (taxonomy / names[source][0]).write_text(
            "id\tcategory\tname\n"
            "NCBITaxon:1\tbiolink:OrganismTaxon\tEscherichia coli\n"
            "NCBITaxon:2\tbiolink:OrganismTaxon\tBacillus subtilis\n"
        )
    _require_gate_runs(unwrap(evidence_tests.taxonomy_files))
    validator = TaxonomyValidator(data_dir=taxonomy)
    assert validator.valid_species == {"Escherichia coli", "Bacillus subtilis"}
    assert validator.validate("Escherichia coli").is_valid
    assert validator.validate("B. subtilis").is_valid


@pytest.mark.parametrize("directory", ["pdfs", "abstracts"])
def test_corpus_gate_uses_raw_markdown_presence_not_the_doi_parser(
    evidence_root: Path, directory: str,
) -> None:
    """An unrecognised filename must reach parser assertions rather than become a skip."""
    corpus = evidence_root / "data" / directory
    corpus.mkdir(parents=True)
    (corpus / "unrecognised-name.md").write_text("A real markdown input with no DOI filename.\n")
    _require_gate_runs(unwrap(evidence_tests.paper_corpus))


def test_empty_corpus_skips_with_the_required_raw_paths(evidence_root: Path) -> None:
    (evidence_root / "data/pdfs").mkdir(parents=True)
    with pytest.raises(pytest.skip.Exception, match="data/pdfs or data/abstracts"):
        unwrap(evidence_tests.paper_corpus)()
