"""#1604: the archive metadata files name the licensed title and the preprint's authors.

Zenodo's GitHub integration fills a software record from ``.zenodo.json`` (or, failing that,
``CITATION.cff``) and otherwise from the repository's name and contributors. Both files are
checked here against the two sources they are copied from:

- the title is the software name in the signed licence (``tests/test_signed_licence_1605.py``);
- the authors, their order and their ORCID iDs are the posted bioRxiv preprint's
  (doi:10.64898/2026.06.04.729985, Crossref record of 2026-06-05). That record gives no iD
  for one author; hers was confirmed by the owner on 2026-11-22 (#1726).

Neither file carries a version: the release tag supplies it, and a hardcoded copy drifts (#624).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]
CFF = REPO / "CITATION.cff"
ZENODO = REPO / ".zenodo.json"
PREPRINT_DOI = "10.64898/2026.06.04.729985"

ABPDU = (
    "Advanced Bioprocess Development Unit (ABPDU), Biological Systems and Engineering Division"
    " (BSE), Lawrence Berkeley National Laboratory, Berkeley, CA, USA"
)
BDSD = (
    "Biosystems Data Science Department, Environmental Genomics and Systems Biology Division"
    " (EGSB), Lawrence Berkeley National Laboratory, Berkeley, CA, USA"
)
PMB = "Department of Plant and Microbial Biology, University of California, Berkeley, Berkeley, CA, USA"

#: (given names, family names, ORCID iD or None, affiliation) in the preprint's order, as the
#: Crossref record gives them (#1722: affiliations verbatim, the same in both files), except
#: one ORCID iD that the record lacks and the owner confirmed (#1726).
PREPRINT_AUTHORS = (
    ("Saad", "Naseem", "0009-0008-9474-3564", ABPDU),
    ("Mark A.", "Miller", "0000-0001-9076-6066", BDSD),
    # Not in the Crossref record; confirmed by the owner (#1726). The public ORCID record
    # gives the same family name and the same department.
    ("N. Cecilia", "Martinez-Gomez", "0000-0002-4071-7204", PMB),
    ("Ning", "Sun", "0000-0002-9689-9430", ABPDU),
    ("Marcin P.", "Joachimiak", "0000-0001-8175-045X", BDSD),
)


def _licensed_name() -> str:
    """The software name the signed licence carries in its licence line and copyright notice."""
    text = (REPO / "LICENSE").read_text(encoding="utf-8")
    names = set(re.findall(r"^(.+?) Copyright \(c\) 2026", text, flags=re.MULTILINE))
    assert len(names) == 1, names
    return names.pop()


def _orcid_checksum_ok(orcid: str) -> bool:
    """ISO 7064 MOD 11-2 check digit, as ORCID defines it."""
    digits = orcid.replace("-", "")
    total = 0
    for ch in digits[:-1]:
        total = (total + int(ch)) * 2
    check = (12 - total % 11) % 11
    return digits[-1] == ("X" if check == 10 else str(check))


@pytest.fixture(scope="module")
def cff() -> dict:
    return yaml.safe_load(CFF.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def zenodo() -> dict:
    return json.loads(ZENODO.read_text(encoding="utf-8"))


@pytest.mark.parametrize("orcid", [a[2] for a in PREPRINT_AUTHORS if a[2]])
def test_expected_orcids_are_well_formed(orcid: str) -> None:
    assert re.fullmatch(r"\d{4}-\d{4}-\d{4}-\d{3}[\dX]", orcid)
    assert _orcid_checksum_ok(orcid)


def test_every_author_has_an_orcid(cff: dict, zenodo: dict) -> None:
    """#1749: all five authors have an iD since #1726, so a dropped one fails here."""
    assert all(orcid for _, _, orcid, _ in PREPRINT_AUTHORS)
    assert all(author.get("orcid") for author in cff["authors"])
    assert all(creator.get("orcid") for creator in zenodo["creators"])


def test_licensed_name_is_read_from_license() -> None:
    """#1722: the title is tied to LICENSE, so a renamed licence fails here, not silently."""
    name = _licensed_name()
    assert (REPO / "LICENSE").read_text(encoding="utf-8").count(name + " Copyright (c) 2026") == 2


def test_cff_names_the_licensed_title_and_preprint_authors(cff: dict) -> None:
    assert cff["cff-version"] == "1.2.0"
    assert cff["type"] == "software"
    assert cff["title"] == _licensed_name()
    got = [
        (a["given-names"], a["family-names"], a.get("orcid"), a["affiliation"])
        for a in cff["authors"]
    ]
    want = [
        (g, f, f"https://orcid.org/{o}" if o else None, aff) for g, f, o, aff in PREPRINT_AUTHORS
    ]
    assert got == want


def test_cff_prefers_the_preprint(cff: dict) -> None:
    pref = cff["preferred-citation"]
    assert pref["doi"] == PREPRINT_DOI
    assert [(a["given-names"], a["family-names"]) for a in pref["authors"]] == [
        (g, f) for g, f, _, _ in PREPRINT_AUTHORS
    ]


def test_zenodo_names_the_licensed_title_and_preprint_authors(zenodo: dict) -> None:
    assert zenodo["upload_type"] == "software"
    assert zenodo["title"] == _licensed_name()
    got = [(c["name"], c.get("orcid"), c["affiliation"]) for c in zenodo["creators"]]
    assert got == [(f"{f}, {g}", o, aff) for g, f, o, aff in PREPRINT_AUTHORS]
    related = {(r["identifier"], r["relation"]) for r in zenodo["related_identifiers"]}
    assert (PREPRINT_DOI, "isDescribedBy") in related


def test_zenodo_links_back_to_the_public_repository(zenodo: dict) -> None:
    """#1724: `related_identifiers` replaces Zenodo's own link to the source, so the file must give one.

    Zenodo reads the file from the release archive, so the address has to be in the release commit.
    It must be the repository that the release page tells the owner to create, under the name
    that step gives it now: since the name swap (#2362) the step also says what it is renamed to.
    """
    page = (REPO / "docs/PUBLIC_RELEASE_CLEAN_TREE.md").read_text(encoding="utf-8")
    step = re.search(r"\*\*Create the empty repository\*\* `([^`]+)`(.*?)\n8\. ", page, re.S)
    assert step
    renamed = re.search(r"renamed\s+`([^`]+)`", step.group(2))
    name = renamed.group(1) if renamed else step.group(1)
    assert name == "CultureBotAI/MicroGrowAgents"
    sources = [r for r in zenodo["related_identifiers"] if r["relation"] == "isSupplementTo"]
    assert [(r["identifier"], r["scheme"]) for r in sources] == [(f"https://github.com/{name}", "url")]


@pytest.mark.parametrize("path", [CFF, ZENODO], ids=lambda p: p.name)
def test_metadata_carries_no_version_and_no_address(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    data = yaml.safe_load(text) if path.suffix == ".cff" else json.loads(text)
    assert "version" not in data  # the release tag supplies it (#624)
    assert "@" not in text  # no personal or role address in archive metadata


def test_zenodo_records_a_non_commercial_licence(zenodo: dict) -> None:
    """#1720: the signed licence is non-commercial and has no SPDX identifier.

    Leaving ``license`` out does not leave it unset: GitHub reports this LICENSE as
    NOASSERTION, and Zenodo then defaults an open-access software upload to CC-BY-4.0, an open
    licence that would misstate it. ``other-nc`` ("Other (Non-Commercial)") is in Zenodo's
    legacy licence vocabulary; the LICENSE file itself is archived with the release.
    """
    assert zenodo["license"] == "other-nc"


def test_no_page_gives_a_citation_of_its_own_for_this_software() -> None:
    """#1725: a second citation block drifts from CITATION.cff in its authors, version and address."""
    pages = [REPO / "README.md", *sorted((REPO / "docs").glob("*.md"))]
    own = [
        page.name
        for page in pages
        if re.search(r"@(?:software|misc|manual)\{\s*microgrowagents", page.read_text(encoding="utf-8"), re.IGNORECASE)
    ]
    assert own == []
