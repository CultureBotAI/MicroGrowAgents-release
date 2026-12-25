"""Maintained documents attribute the bench operator by role, not by name (#2083).

The operator's name is read from the provenance agent record, so this file does not repeat it.

What is out of scope, and why:

- authorship metadata (``CITATION.cff``, ``.zenodo.json``, citations under ``outreach/``),
  where a name belongs;
- the provenance agent record itself (``operator_agent()``, with its ORCID, on the owner's
  sign-off of #1832);
- records pinned by checksum or by the manifests' semantic digests (gap records, builder text,
  the modality registry, deposit records, the ART decision record), which change only with a
  re-pin;
- identifiers: URL, path and repository-slug substrings, such as the operator's data
  repository URL, and provenance agent IDs are removed before the search (#2088). A link's
  text stays, so a name written as a link is caught. A name joined to another word by a
  slash reads as a slug and is not.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from microgrowagents.provenance.builder.runtime import operator_agent

ROOT = Path(__file__).resolve().parents[1]
MAINTAINED = sorted(
    [
        *ROOT.glob("*.md"),
        *ROOT.glob("docs/**/*.md"),
        *ROOT.glob("notes/**/*.md"),
        # the modality registry, once its re-pin of #2075 made its three attributions editable
        ROOT / "src" / "microgrowagents" / "schema" / "measurement_modalities.yaml",
    ],
)
_NOT_IN_IDENTIFIER = r"[^\s()\[\]<>\"'`*]"
#: URL, path and owner/repository-slug substrings, and provenance agent IDs (#2088)
IDENTIFIER = re.compile(rf"{_NOT_IN_IDENTIFIER}*/{_NOT_IN_IDENTIFIER}*|agent:[\w-]+")


def _name_parts() -> list[str]:
    parts = operator_agent()["name"].split()
    assert len(parts) >= 2, "the agent record should carry a given and a family name"
    return parts


def _mentions(text: str) -> list[str]:
    given, family = _name_parts()[0], _name_parts()[-1]
    pattern = re.compile(rf"\b{re.escape(given)}\b|{re.escape(family)}", re.IGNORECASE)
    hits = []
    for number, line in enumerate(text.splitlines(), start=1):
        if pattern.search(IDENTIFIER.sub(" ", line)):
            hits.append(f"line {number}")
    return hits


def test_the_search_finds_a_name_and_a_handle_but_not_an_identifier() -> None:
    given, family = _name_parts()[0], _name_parts()[-1]
    assert _mentions(f"Clarified same day ({given}): yes") == ["line 1"]
    assert _mentions(f"revision by **{given[0].lower()}{family.lower()}**.") == ["line 1"]
    assert _mentions(f"see github.com/{given.lower()}{family.lower()}/data_V1/tree/main") == []
    assert _mentions(f"GitHub repo: {given.lower()}{family.lower()}/dbtl_1_temporary") == []
    assert _mentions(f"(`github.com/{given.lower()}{family.lower()}/data_V1`)") == []


def test_a_name_in_a_link_is_caught_and_the_agent_id_is_not() -> None:
    given, family = _name_parts()[0], _name_parts()[-1]
    assert _mentions(f"answered by [{given}](https://example.org/answers)") == ["line 1"]
    assert _mentions(f"cited as agent:expert_{family.lower()}, the bench operator") == []


@pytest.mark.parametrize("path", MAINTAINED, ids=lambda path: str(path.relative_to(ROOT)))
def test_maintained_documents_attribute_the_operator_by_role(path: Path) -> None:
    assert _mentions(path.read_text(encoding="utf-8")) == [], (
        f"{path.relative_to(ROOT)} names the bench operator; attribute by role "
        "('the operator') instead (#2083)"
    )
