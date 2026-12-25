"""The deposit carries copies of the two Round-1 workbooks without a person's name in them.

Owner decisions of 2026-12-01 for the next dated candidate:
- the arsenazo workbook's `cp:lastModifiedBy` holds a person's name: ship a copy with it
  emptied, recording the identity of the original (its frozen pin) and of the copy;
- both workbooks store the folder they were last saved in as a home path in
  `xl/workbook.xml` (Excel's `x15ac:absPath`): mask its user name with the release's
  placeholder `<user>` (#1732; as for the masked RESULTS.json, #1778).
The producer does exactly what it is told, keeps every other member's content, and refuses a
source that is not the pinned one or that would keep another name.

#1862: the placeholder in an XML attribute must be written escaped (`&lt;user&gt;`); the
first copies held a literal `<user>` there, which no XML reader accepts. The copies must
open: the tests parse what the producer writes, and open a copy of a workbook that a
spreadsheet library wrote.
"""

from __future__ import annotations

import hashlib
import io
import json
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree

import openpyxl
import pytest

from scripts.adhoc import redact_round1_workbooks_20261201 as redact

CORE = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    '<cp:coreProperties xmlns:cp="x" xmlns:dc="y"><dc:creator>{creator}</dc:creator>'
    "<cp:lastModifiedBy>{editor}</cp:lastModifiedBy></cp:coreProperties>"
)
BOOK = (
    '<workbook xmlns:mc="m"><mc:AlternateContent><mc:Choice Requires="x15">'
    '<x15ac:absPath url="{url}" xmlns:x15ac="z"/></mc:Choice></mc:AlternateContent>'
    "<sheets/></workbook>"
)
SHEET = b"<worksheet><sheetData><row><c><v>1.5</v></c></row></sheetData></worksheet>"
DEFAULT = "Microsoft Office User"


def _workbook(core: str, book: str, book_first: bool = False) -> bytes:
    parts = [
        ("[Content_Types].xml", b"<Types/>"),
        ("docProps/core.xml", core.encode()),
        ("xl/workbook.xml", book.encode()),
        ("xl/worksheets/sheet1.xml", SHEET),
    ]
    if book_first:  # the order the real arsenazo workbook has
        parts[1], parts[2] = parts[2], parts[1]
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in parts:
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, data)
    return buffer.getvalue()


ARSENAZO = _workbook(
    CORE.format(creator=DEFAULT, editor="A Person"),
    BOOK.format(url="/Users/aperson/Documents/project/round1/"),
)
BER = _workbook(
    CORE.format(creator=DEFAULT, editor=DEFAULT),
    BOOK.format(url="/Users/someone/data/"),
)


def _run(tmp_path: Path, data: bytes, *flags: str, sha: str | None = None) -> int:
    (tmp_path / "book.xlsx").write_bytes(data)
    return redact.main(
        [
            "--root",
            str(tmp_path),
            "--source",
            "book.xlsx",
            "--expect-sha256",
            sha or hashlib.sha256(data).hexdigest(),
            "--output",
            "out/book.redacted.xlsx",
            "--record",
            "out/book.json",
            *flags,
        ]
    )


def _members(data: bytes) -> dict[str, bytes]:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def _saved_folder(book: bytes) -> str:
    """The saved-folder path as an XML reader reads it (which also proves the part parses)."""
    (element,) = [e for e in ElementTree.fromstring(book).iter() if e.tag.endswith("}absPath")]
    return element.attrib["url"]


def test_the_arsenazo_copy_loses_the_editor_and_the_user_name(tmp_path: Path) -> None:
    assert _run(tmp_path, ARSENAZO, "--empty-last-editor", "--mask-home-path") == 0
    copy = (tmp_path / "out" / "book.redacted.xlsx").read_bytes()
    before, after = _members(ARSENAZO), _members(copy)
    assert list(before) == list(after)
    changed = [name for name in before if before[name] != after[name]]
    assert changed == ["docProps/core.xml", "xl/workbook.xml"]
    core = ElementTree.fromstring(after["docProps/core.xml"])
    assert core.find("{x}lastModifiedBy") is not None
    assert not core.findtext("{x}lastModifiedBy")
    assert _saved_folder(after["xl/workbook.xml"]) == "/Users/<user>/Documents/project/round1/"
    assert b'url="/Users/&lt;user&gt;/Documents/project/round1/"' in after["xl/workbook.xml"]
    assert b"A Person" not in copy and b"aperson" not in b"".join(after.values())
    record = json.loads((tmp_path / "out" / "book.json").read_text())
    assert record["changed_members"] == changed
    assert record["emptied"] == "cp:lastModifiedBy"
    assert record["masked"] == redact.MASKED and "&lt;user&gt;" in redact.MASKED
    assert "A Person" not in json.dumps(record) and "aperson" not in json.dumps(record)


def test_the_ber_copy_only_masks_the_user_name(tmp_path: Path) -> None:
    assert _run(tmp_path, BER, "--mask-home-path") == 0
    copy = (tmp_path / "out" / "book.redacted.xlsx").read_bytes()
    before, after = _members(BER), _members(copy)
    assert [name for name in before if before[name] != after[name]] == ["xl/workbook.xml"]
    assert _saved_folder(after["xl/workbook.xml"]) == "/Users/<user>/data/"
    record = json.loads((tmp_path / "out" / "book.json").read_text())
    assert record["emptied"] is None and record["changed_members"] == ["xl/workbook.xml"]
    assert record["source"]["sha256"] == hashlib.sha256(BER).hexdigest()
    assert record["copy"]["sha256"] == hashlib.sha256(copy).hexdigest()


def test_the_order_of_the_members_does_not_matter(tmp_path: Path) -> None:
    data = _workbook(
        CORE.format(creator=DEFAULT, editor="A Person"),
        BOOK.format(url="/Users/aperson/x/"),
        book_first=True,
    )
    assert _run(tmp_path, data, "--empty-last-editor", "--mask-home-path") == 0
    record = json.loads((tmp_path / "out" / "book.json").read_text())
    assert record["changed_members"] == ["xl/workbook.xml", "docProps/core.xml"]


def test_the_copy_is_the_same_bytes_every_time(tmp_path: Path) -> None:
    for run in ("a", "b"):
        (tmp_path / run).mkdir()
        assert _run(tmp_path / run, ARSENAZO, "--empty-last-editor", "--mask-home-path") == 0
    first = (tmp_path / "a" / "out" / "book.redacted.xlsx").read_bytes()
    assert first == (tmp_path / "b" / "out" / "book.redacted.xlsx").read_bytes()


#: One saved-folder path element; a well-formed workbook part may hold several (#1863).
SAVED = (
    '<mc:AlternateContent><mc:Choice Requires="x15">'
    '<x15ac:absPath url="{url}" xmlns:x15ac="z"/></mc:Choice></mc:AlternateContent>'
)


def _book_with(*urls: str) -> str:
    """One well-formed workbook part, with a saved-folder path element for each url."""
    return (
        '<workbook xmlns:mc="m">'
        + "".join(SAVED.format(url=url) for url in urls)
        + "<sheets/></workbook>"
    )


@pytest.mark.parametrize(
    ("data", "flags", "message"),
    [
        (ARSENAZO, ("--mask-home-path",), "would keep an author field that holds a name"),
        (ARSENAZO, ("--empty-last-editor",), "would keep a home path with a name"),
        (
            _workbook(
                CORE.format(creator="A Person", editor=DEFAULT), BOOK.format(url="/Users/x/")
            ),
            ("--mask-home-path",),
            "would keep an author field that holds a name",
        ),
        (
            _workbook(CORE.format(creator=DEFAULT, editor=DEFAULT), "<workbook/>"),
            ("--mask-home-path",),
            "does not hold exactly one home path to mask",
        ),
        (
            # two home paths under one root: only the count rule can refuse it (#1863)
            _workbook(
                CORE.format(creator=DEFAULT, editor=DEFAULT), _book_with("/Users/a/", "/Users/b/")
            ),
            ("--mask-home-path",),
            "does not hold exactly one home path to mask",
        ),
        (
            # a second saved path that is not under /Users/ would keep its name
            _workbook(
                CORE.format(creator=DEFAULT, editor=DEFAULT),
                _book_with("/Users/a/", "/Volumes/Backup/b/"),
            ),
            ("--mask-home-path",),
            "does not hold exactly one home path to mask",
        ),
        (BER, (), "nothing to do"),
        (
            _workbook(
                CORE.format(creator=DEFAULT, editor=DEFAULT),
                BOOK.format(url="/Users/someone/data/").replace("<sheets/>", "<sheets a='&'/>"),
            ),
            ("--mask-home-path",),
            "would not parse as XML",
        ),
    ],
)
def test_it_refuses_a_copy_that_would_keep_a_name_or_not_parse(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    data: bytes,
    flags: tuple[str, ...],
    message: str,
) -> None:
    """Each refusal for its own reason: the message names the rule that refused (#1863)."""
    assert _run(tmp_path, data, *flags) == 1
    assert message in capsys.readouterr().err
    assert not (tmp_path / "out").exists()


#: What a spreadsheet program writes for the folder a workbook was last saved in.
SAVED_FOLDER = (
    '<mc:AlternateContent xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006">'
    '<mc:Choice Requires="x15"><x15ac:absPath url="/Users/aperson/Documents/round1/" '
    'xmlns:x15ac="http://schemas.microsoft.com/office/spreadsheetml/2010/11/ac"/>'
    "</mc:Choice></mc:AlternateContent>"
)


def _library_workbook() -> bytes:
    """A workbook a spreadsheet library wrote, with the saved-folder path a program adds."""
    book = openpyxl.Workbook()
    sheet = book.active
    sheet["A1"], sheet["B2"], sheet["C3"] = "well", 0.4375, 12
    book.properties.creator = DEFAULT
    book.properties.lastModifiedBy = "A Person"
    buffer = io.BytesIO()
    book.save(buffer)
    parts = _members(buffer.getvalue())
    parts["xl/workbook.xml"] = re.sub(
        rb"(<workbook\b[^>]*>)",
        lambda m: m.group(1) + SAVED_FOLDER.encode(),
        parts["xl/workbook.xml"],
        count=1,
    )
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in parts.items():
            archive.writestr(zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0)), data)
    return out.getvalue()


def test_a_copy_of_a_real_workbook_opens_with_the_same_values(tmp_path: Path) -> None:
    """#1862: the copy must open in a spreadsheet library and hold the original's values."""
    original = _library_workbook()
    assert _run(tmp_path, original, "--empty-last-editor", "--mask-home-path") == 0
    copy_path = tmp_path / "out" / "book.redacted.xlsx"
    for name, data in _members(copy_path.read_bytes()).items():
        if name.endswith((".xml", ".rels")):
            ElementTree.fromstring(data)  # every part parses
    before = openpyxl.load_workbook(io.BytesIO(original))
    after = openpyxl.load_workbook(copy_path)
    assert before.sheetnames == after.sheetnames
    for name in before.sheetnames:
        assert [list(r) for r in before[name].iter_rows(values_only=True)] == [
            list(r) for r in after[name].iter_rows(values_only=True)
        ]
    assert after.properties.lastModifiedBy in (None, "")
    assert _saved_folder(_members(copy_path.read_bytes())["xl/workbook.xml"]) == (
        "/Users/<user>/Documents/round1/"
    )


def test_it_refuses_a_source_that_is_not_the_pinned_one(tmp_path: Path) -> None:
    assert _run(tmp_path, BER, "--mask-home-path", sha="0" * 64) == 1
    assert not (tmp_path / "out").exists()


def test_it_never_overwrites(tmp_path: Path) -> None:
    assert _run(tmp_path, BER, "--mask-home-path") == 0
    assert _run(tmp_path, BER, "--mask-home-path") == 1


REPO = Path(__file__).resolve().parents[2]
RECORDS = REPO / "provenance/deposit/workbooks_redacted_2026-12-01"
NDN = "plate_designs_v10_maxprooptblock_long__results_asezuran"


@pytest.mark.parametrize(
    ("record_name", "entity", "copy", "changed", "emptied", "members"),
    [
        (
            "BER_CMM_results_v1.json",
            "ent:r1_raw_workbook",
            "data/redacted/round1/plate_designs_v10_maxprooptblock_long__results/"
            "BER_CMM_results_v1.redacted.xlsx",
            ["xl/workbook.xml"],
            None,
            16,
        ),
        (
            f"{NDN}.json",
            "ent:r1_nd_workbook",
            f"data/redacted/round1/{NDN}/{NDN}.redacted.xlsx",
            ["xl/workbook.xml", "docProps/core.xml"],
            "cp:lastModifiedBy",
            12,
        ),
    ],
)
def test_the_tracked_records_name_the_frozen_originals(
    record_name: str, entity: str, copy: str, changed: list[str], emptied: str | None, members: int
) -> None:
    record = json.loads((RECORDS / record_name).read_text(encoding="utf-8"))
    pins = json.loads((REPO / "frozen_baseline.json").read_text(encoding="utf-8"))["entities"]
    assert record["source"]["path"] == pins[entity]["path"]
    assert record["source"]["sha256"] == pins[entity]["sha256"]
    assert record["copy"]["path"] == copy and record["copy"]["sha256"] != pins[entity]["sha256"]
    assert record["changed_members"] == changed and record["members"] == members
    assert (record["emptied"], record["masked"]) == (emptied, redact.MASKED)
    assert record["generator"] == redact.GENERATOR
    assert "/Users/" not in (RECORDS / record_name).read_text(encoding="utf-8")
