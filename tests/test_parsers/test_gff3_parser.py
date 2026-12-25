"""Tests for GFF3Parser's handling of embedded FASTA sections (#451).

Bakta GFF3 files end with a ``##FASTA`` directive followed by raw sequence
lines. Per the GFF3 spec everything after that directive is sequence data, but
the parser fed each line through feature parsing — 5,733,855 per-line
"Invalid GFF3 line" warnings for one full 57-genome load (#450 canary), at a
volume that buries real warnings.
"""

import logging
from pathlib import Path

from microgrowagents.parsers.gff3_parser import GFF3Parser

_GFF3_WITH_FASTA = """\
##gff-version 3
# Annotated with Bakta
# Software: v1.9.4
# Database: v5.1, full
##sequence-region contig1 1 1000
contig1\tPyrodigal\tCDS\t55\t400\t.\t-\t0\tID=T_00005;locus_tag=T_00005;product=widget
contig1\tPyrodigal\tCDS\t500\t900\t.\t+\t0\tID=T_00010;locus_tag=T_00010;product=sprocket
##FASTA
>contig1
ATGCATGCATGCATGCATGCATGCATGCATGCATGCATGCATGCATGCATGCATGCATGC
ATGCATGCATGCATGCATGCATGCATGCATGCATGCATGC
"""


def test_fasta_section_is_not_parsed_as_features(tmp_path: Path, caplog):
    gff = tmp_path / "SAMNTEST0002.bakta.gff3"
    gff.write_text(_GFF3_WITH_FASTA)
    with caplog.at_level(logging.WARNING):
        metadata, features = GFF3Parser().parse_file(gff)
    assert [f["ID"] for f in features] == ["T_00005", "T_00010"]
    assert metadata["annotation_tool"] == "Bakta"
    invalid = [r for r in caplog.records if "Invalid GFF3 line" in r.getMessage()]
    assert invalid == [], (
        f"{len(invalid)} sequence line(s) fed through feature parsing — "
        "everything after ##FASTA is sequence data, not features"
    )
