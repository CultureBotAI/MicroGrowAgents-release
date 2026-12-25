"""Reading the marks of a returned yes/no survey without any key (#2019, round-one returns).

The files are built here, in memory, as the smallest Word package the reader needs: one
``word/document.xml`` and, where a test needs it, ``word/comments.xml``. No assessor's file is read.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import zipfile

import pytest

from scripts.adhoc import transcribe_returned_survey_20261208 as reader

NS = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
QUESTION = reader.QUESTION


def run(text: str, *properties: str) -> str:
    inner = "".join(f"<w:{name}/>" for name in properties)
    return f'<w:r><w:rPr>{inner}</w:rPr><w:t xml:space="preserve">{text}</w:t></w:r>'


def paragraph(*runs: str) -> str:
    return f"<w:p>{''.join(runs)}</w:p>"


def package(path: Path, paragraphs: list[str], comments: dict[str, str] | None = None) -> Path:
    body = f'<?xml version="1.0"?><w:document {NS}><w:body>{"".join(paragraphs)}</w:body></w:document>'
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("word/document.xml", body)
        if comments is not None:
            notes = "".join(f'<w:comment w:id="{key}"><w:p>{run(text)}</w:p></w:comment>' for key, text in comments.items())
            archive.writestr("word/comments.xml", f'<?xml version="1.0"?><w:comments {NS}>{notes}</w:comments>')
    return path


def item(name: str, question: str, shown: str = "What the model was given: an observation") -> list[str]:
    return [paragraph(run(name)), paragraph(run(shown)), question]


BLANK_LINE = paragraph(run(f"{QUESTION}   ☐ Yes   ☐ No"))
NAMES = ["R01", "R02", "R03", "R04", "R05", "R06", "R07", "R08"]


def blank(path: Path) -> Path:
    return package(path, [paragraph(run(QUESTION))] + [part for name in NAMES for part in item(name, BLANK_LINE)])


def returned(path: Path) -> Path:
    lines = {
        "R01": paragraph(run(f"{QUESTION}   X Yes   ☐ No")),                                    # box replaced
        "R02": paragraph(run(f"{QUESTION}   ☐ Yes   ☒ No")),                                    # box replaced
        "R03": paragraph(run(f"{QUESTION}   "), run("☐ Yes", 'u w:val="single"'), run("   ☐ No")),  # option underlined
        "R04": paragraph(run(f"{QUESTION}   ☐ Yes"), run("   ☐ No", 'u w:val="single"')),
        "R05": paragraph(run(f"{QUESTION}   ☐ Yes   ☐ No", 'u w:val="none"')),                   # nothing marked
        "R06": paragraph(run(f"{QUESTION}   X Yes   X No")),                                     # both
        "R07": paragraph(run(QUESTION[:-4]), run(QUESTION[-4:] + "   ☐ Ye", "u"), run("s   ☐ No")),  # part of the word
        "R08": paragraph(run(f"{QUESTION}   yes, mostly")),                                      # not readable
    }
    parts = [paragraph(run(QUESTION))]
    for name in NAMES:
        shown = "What the model was given: something else" if name == "R02" else "What the model was given: an observation"
        parts += item(name, lines[name], shown)
    parts.insert(3, paragraph('<w:commentRangeStart w:id="7"/>', run("a note"), '<w:commentReference w:id="7"/>'))
    return package(path, parts, comments={"7": "unsure about this one"})


def test_each_kind_of_mark_is_read_by_the_stated_rule(tmp_path: Path) -> None:
    rows = reader.transcribe(returned(tmp_path / "returned.docx"), blank(tmp_path / "blank.docx"))["marks"]
    assert [(row["item"], row["judgement"], row["how_read"]) for row in rows] == [
        ("R01", "yes", "box replaced"),
        ("R02", "no", "box replaced"),
        ("R03", "yes", "option emphasised"),
        ("R04", "no", "option emphasised"),
        ("R05", "cannot tell", "nothing marked"),
        ("R06", "cannot tell", "both marked"),
        ("R07", "yes", "option emphasised"),
        ("R08", "cannot tell", "line not readable"),
    ]


@pytest.mark.parametrize(("line", "expected"), [
    # Word writes shading as val="clear" with a fill colour
    (paragraph(run(f"{QUESTION}   ☐ Yes   "), run("☐ No", 'shd w:val="clear" w:fill="FFFF00"')), ("no", "option emphasised")),
    (paragraph(run(f"{QUESTION}   ☐ Yes   "), run("☐ No", 'shd w:val="clear" w:fill="auto"')), ("cannot tell", "nothing marked")),
    (paragraph(run(f"{QUESTION}   "), run("☐ Yes", 'highlight w:val="yellow"'), run("   ☐ No")), ("yes", "option emphasised")),
    (paragraph(run(f"{QUESTION}   "), run("☐ Yes", 'b w:val="0"'), run("   ☐ No")), ("cannot tell", "nothing marked")),
    # a struck-through option is a mark this reader does not interpret: not readable, never "nothing marked"
    (paragraph(run(f"{QUESTION}   ☐ Yes   "), run("☐ No", "strike")), ("cannot tell", "line not readable")),
    (paragraph(run(f"{QUESTION}   "), run("☐ Yes", 'color w:val="FF0000"'), run("   ☐ No")), ("cannot tell", "line not readable")),
    # the fonts, sizes and direction a word processor adds on export are not marks
    (paragraph(run(f"{QUESTION}   ☐ Yes   ☐ No", 'rtl w:val="0"', 'rFonts w:ascii="Arial"', 'sz w:val="22"', 'lang w:val="en-US"')),
     ("cannot tell", "nothing marked")),
])
def test_formatting_is_a_mark_only_when_it_is_recognised(tmp_path: Path, line: str, expected: tuple[str, str]) -> None:
    source = package(tmp_path / "returned.docx", item("R01", line))
    empty = package(tmp_path / "blank.docx", item("R01", BLANK_LINE))
    (row,) = reader.transcribe(source, empty)["marks"]
    assert (row["judgement"], row["how_read"]) == expected


def test_the_receipt_says_how_to_get_the_boxes_only_reading(tmp_path: Path) -> None:
    receipt = reader.transcribe(returned(tmp_path / "returned.docx"), blank(tmp_path / "blank.docx"))["receipt"]
    assert "box replaced" in receipt["boxes_only_reading"] and "cannot tell" in receipt["boxes_only_reading"]
    assert receipt["drawn_objects_in_the_document"] == 0


def test_a_picture_or_ink_part_is_counted_as_a_drawn_object(tmp_path: Path) -> None:
    source = package(tmp_path / "returned.docx", item("R01", BLANK_LINE))
    with zipfile.ZipFile(source, "a") as archive:
        archive.writestr("word/media/image1.png", b"not a picture")
        archive.writestr("word/ink/ink1.xml", "<ink/>")
    receipt = reader.transcribe(source, package(tmp_path / "blank.docx", item("R01", BLANK_LINE)))["receipt"]
    assert receipt["drawn_objects_in_the_document"] == 2


def test_the_question_quoted_on_the_first_page_is_not_an_item(tmp_path: Path) -> None:
    result = reader.transcribe(returned(tmp_path / "returned.docx"), blank(tmp_path / "blank.docx"))
    assert len(result["marks"]) == len(NAMES)
    assert result["receipt"]["item_order_matches_the_blank"] is True


def test_changed_item_text_and_comments_are_recorded_by_item(tmp_path: Path) -> None:
    result = reader.transcribe(returned(tmp_path / "returned.docx"), blank(tmp_path / "blank.docx"))
    assert result["receipt"]["items_whose_shown_text_differs_from_the_blank"] == ["R01", "R02"]
    assert result["comments"] == [{"item": "R01", "comment": "unsure about this one"}]


def test_a_missing_or_repeated_item_is_refused(tmp_path: Path) -> None:
    short = package(tmp_path / "short.docx", [part for name in NAMES[:-1] for part in item(name, BLANK_LINE)])
    with pytest.raises(SystemExit, match="items differ from the blank"):
        reader.transcribe(short, blank(tmp_path / "blank.docx"))


def test_the_outputs_are_hashed_and_never_overwritten(tmp_path: Path) -> None:
    source, empty = returned(tmp_path / "returned.docx"), blank(tmp_path / "blank.docx")
    assert reader.main(["--returned", str(source), "--blank", str(empty), "--out", str(tmp_path / "out")]) == 0
    receipt = json.loads((tmp_path / "out" / "transcription_receipt.json").read_text(encoding="utf-8"))
    marks = (tmp_path / "out" / "marks.tsv").read_bytes()
    assert receipt["marks_sha256"] == hashlib.sha256(marks).hexdigest()
    assert receipt["returned_sha256"] == hashlib.sha256(source.read_bytes()).hexdigest()
    assert receipt["judgements"] == {"yes": 3, "no": 2, "cannot tell": 3}
    assert marks.decode().splitlines()[0] == "item\tjudgement\thow_read"
    assert "/" not in receipt["returned_file"] and str(tmp_path) not in json.dumps(receipt)
    with pytest.raises(SystemExit, match="refusing to overwrite"):
        reader.main(["--returned", str(source), "--blank", str(empty), "--out", str(tmp_path / "out")])
