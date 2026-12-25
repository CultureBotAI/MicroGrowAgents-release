"""The redacted copy of a record names nobody, holds no link, and says which file it was made from."""
from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from scripts.adhoc import redact_names_and_links_20261210 as redact

SOURCE = "# Help with Ada's survey\n\nFor Ada Lovelace. Bo judged R01; Bo's copy: https://example.org/doc/1 (survey_BL.docx).\nAbout 30 items.\n"
TERMS = "Ada Lovelace\tsurvey owner\nAda\tsurvey owner\nBo\tassessor\nBL\tassessor\n"


def _run(tmp_path: Path, source: str = SOURCE, terms: str = TERMS, keep: str | None = None) -> tuple[int, Path]:
    record, table, out = tmp_path / "in" / "record.md", tmp_path / "in" / "terms.tsv", tmp_path / "out.md"
    record.parent.mkdir()
    record.write_text(source, encoding="utf-8")
    table.write_text(terms, encoding="utf-8")
    argv = ["--source", str(record), "--terms", str(table), "--out", str(out)]
    if keep is not None:
        (tmp_path / "in" / "keep.txt").write_text(keep, encoding="utf-8")
        argv += ["--keep", str(tmp_path / "in" / "keep.txt")]
    return redact.main(argv), out


def test_names_become_roles_and_links_are_removed(tmp_path: Path) -> None:
    status, out = _run(tmp_path)

    text = out.read_text(encoding="utf-8")
    assert status == 0
    assert "For [survey owner]. [assessor] judged R01; [assessor]'s copy: [link removed] (survey_[assessor].docx)." in text
    assert "# Help with [survey owner]'s survey" in text and "About 30 items." in text
    assert not any(word in text for word in ("Ada", "Lovelace", "Bo ", "BL", "example.org"))


def test_the_copy_says_which_file_it_was_made_from_and_what_was_replaced(tmp_path: Path) -> None:
    _, out = _run(tmp_path)

    head = out.read_text(encoding="utf-8").split("-->")[0]
    assert hashlib.sha256(SOURCE.encode()).hexdigest() in head
    assert "5 name(s)" in head and "1 link(s)" in head and "Ada" not in head


def test_a_name_inside_another_word_is_left_alone(tmp_path: Path) -> None:
    _, out = _run(tmp_path, "Bo read the Board's note to Ada about Adaptive runs.\n", "Ada\tsurvey owner\nBo\tassessor\n",
                  keep="Board\nAdaptive\n")

    assert "[assessor] read the Board's note to [survey owner] about Adaptive runs." in out.read_text(encoding="utf-8")


def test_it_stops_when_a_listed_name_is_not_in_the_source(tmp_path: Path) -> None:
    """A misspelt name in the list would otherwise leave the real one in the copy unnoticed."""
    with pytest.raises(SystemExit, match="not found"):
        _run(tmp_path, SOURCE, TERMS + "Charls\tassessor\n")


def test_it_does_not_overwrite_an_existing_copy(tmp_path: Path) -> None:
    (tmp_path / "out.md").write_text("kept", encoding="utf-8")

    with pytest.raises(SystemExit, match="exists"):
        _run(tmp_path)
    assert (tmp_path / "out.md").read_text(encoding="utf-8") == "kept"


@pytest.mark.parametrize(("extra", "what"), [
    ("See /home/bo/notes.\n", "a listed name"),
    ("Kept in survey_bl.docx.\n", "a listed name"),
    ("Write to someone@lab.example.\n", "an email address"),
    ("Shared at docs.example.com/d/abc.\n", "a link"),
    ("Shared at www.example.org.\n", "a link"),
    ("It is on drive.example.com and elsewhere.\n", "a link"),   # a host with no path
    ("Fetched from ftp://host.example/x.\n", "a link"),          # another scheme
    ("Opened file:///srv/records/y.\n", "a link"),
    ("Posted to chat://channel/T1.\n", "a link"),
    ("Shared at //docs.example.com/d/abc today.\n", "a link"),   # #2291: no scheme, two slashes
    ("Shared at //intranet/records today.\n", "a link"),
    ("See mirror/site.example.org for it.\n", "a link"),         # a host after a slash
    ("Write to someone@lab.example.com.\n", "an email address"),
])
def test_what_the_replacing_patterns_miss_is_refused(tmp_path: Path, extra: str, what: str) -> None:
    """#2287: the last check does not reuse the patterns that did the replacing."""
    with pytest.raises(SystemExit, match=what):
        _run(tmp_path, source=SOURCE + extra)
    assert not (tmp_path / "out.md").exists()


def test_a_file_path_or_a_number_is_not_taken_for_a_link(tmp_path: Path) -> None:
    status, out = _run(tmp_path, source=SOURCE + "Read provenance/fault_round2/README.md and scripts/x.py; 3.5 of 30.\n")
    assert status == 0 and "provenance/fault_round2/README.md" in out.read_text(encoding="utf-8")


@pytest.mark.parametrize("extra", [
    "Kept under /Users/adalovelace/tmp.\n",   # a longer name run together, in another letter case
    "The file is surveyBL2.docx.\n",          # a short name with a letter and a digit beside it
    "Signed LOVELACEa.\n",
])
def test_a_listed_name_fused_into_a_longer_token_is_refused(tmp_path: Path, extra: str) -> None:
    """#2288: the replacing leaves such a token alone, so the last check has to look inside tokens."""
    with pytest.raises(SystemExit, match="inside a longer word"):
        _run(tmp_path, source=SOURCE + extra)
    assert not (tmp_path / "out.md").exists()


def test_a_word_that_holds_a_listed_name_by_chance_stops_the_run_until_it_is_kept(tmp_path: Path) -> None:
    source, terms = "Bo read the Board's note about it.\n", "Bo\tassessor\n"
    with pytest.raises(SystemExit, match="inside a longer word"):
        _run(tmp_path, source, terms)
    (tmp_path / "in" / "record.md").unlink()
    (tmp_path / "in" / "terms.tsv").unlink()
    (tmp_path / "in").rmdir()
    status, out = _run(tmp_path, source, terms, keep="Board\n")
    assert status == 0 and "[assessor] read the Board's note about it." in out.read_text(encoding="utf-8")


def test_a_short_name_inside_a_lower_case_word_does_not_stop_the_run(tmp_path: Path) -> None:
    """'about' holds 'bo'; a name under four characters is looked for in its listed letter case only."""
    status, _ = _run(tmp_path, "Bo wrote about it.\n", "Bo\tassessor\n")
    assert status == 0


def test_a_kept_word_does_not_excuse_another_word(tmp_path: Path) -> None:
    with pytest.raises(SystemExit, match="inside a longer word"):
        _run(tmp_path, "Bo read the Board's note on the Bog.\n", "Bo\tassessor\n", keep="Board\n")


def test_a_host_name_listed_as_kept_may_stay(tmp_path: Path) -> None:
    status, out = _run(tmp_path, source=SOURCE + "The tool is called notes.app here.\n", keep="notes.app\n")
    assert status == 0 and "notes.app" in out.read_text(encoding="utf-8")


ACCENTED = "Jo\u00ebl wrote it. Bo read it.\n"
ACCENTED_TERMS = "Jo\u00ebl\tassessor\nBo\tassessor\n"


@pytest.mark.parametrize("extra", [
    "Kept as jo\u00eblle_notes.txt.\n",      # the name in lower case inside a longer word
    "Signed Joe\u0308l.\n",                 # the same name written with a combining accent
    "Signed joe\u0308lle.\n",
])
def test_a_name_with_an_accent_is_found_in_other_forms(tmp_path: Path, extra: str) -> None:
    """#2290: letters outside ASCII are letters, in either Unicode normal form."""
    with pytest.raises(SystemExit, match="a listed name"):
        _run(tmp_path, source=ACCENTED + extra, terms=ACCENTED_TERMS)
    assert not (tmp_path / "out.md").exists()


def test_a_short_name_is_not_replaced_inside_a_word_that_goes_on_with_an_accented_letter(tmp_path: Path) -> None:
    """#2290: the copy changes nothing but whole names, so 'Bo' inside a longer word stays and a person decides."""
    status, out = _run(tmp_path, source=ACCENTED + "Bo\u00ebl came too.\n", terms=ACCENTED_TERMS, keep="Bo\u00ebl\n")
    text = out.read_text(encoding="utf-8")
    assert status == 0 and "Bo\u00ebl came too." in text and "[assessor] wrote it. [assessor] read it." in text
