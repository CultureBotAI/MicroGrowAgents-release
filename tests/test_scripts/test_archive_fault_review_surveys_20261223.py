"""#2334: the surveys archive with the model reviewers' marks and replies.

The archive of 2026-12-21 held the two surveys and the marks of the four returned copies. This one
adds, for each of three models and each survey, the reader's table of marks and the model's reply.
Every file is local and is taken only at the hash a tracked record gives; a reply must say what its
table says; and the tracked record gives the archive's identity and names no reviewer.
"""

from __future__ import annotations

import hashlib
import io
import json
import zipfile
from pathlib import Path

import pytest

from scripts.adhoc import archive_fault_review_surveys_20261223 as archive

REPO_ROOT = Path(__file__).resolve().parents[2]
RECORD = REPO_ROOT / archive.RECORD
DECISIONS = REPO_ROOT / archive.DECISIONS
ITEMS = {"round_one": ("R01", "R02", "R03"), "round_two": ("S01", "S02", "S03", "S04")}

CORE = (
    "<?xml version='1.0' encoding='UTF-8' standalone='yes'?>"
    '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
    'xmlns:dc="http://purl.org/dc/elements/1.1/">'
    "<dc:creator>{creator}</dc:creator><cp:lastModifiedBy>{editor}</cp:lastModifiedBy>"
    "</cp:coreProperties>"
)


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _survey(text: str, creator: str = archive.LIBRARY_AUTHOR, editor: str = "") -> bytes:
    """A small Word container: its properties part and one text part."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as packed:
        packed.writestr("docProps/core.xml", CORE.format(creator=creator, editor=editor))
        packed.writestr("word/document.xml", f"<w:document><w:t>{text}</w:t></w:document>")
    return buffer.getvalue()


def _marks(items: tuple[str, ...], judgement: str = "yes", how: str = "option emphasised") -> bytes:
    rows = [f"{item}\t{judgement}\t{how}" for item in items]
    return ("\t".join(archive.COLUMNS) + "\n" + "\n".join(rows) + "\n").encode()


def _reply(items: tuple[str, ...], judgement: str = "yes") -> bytes:
    rows = [{"item": item, "judgement": judgement, "why": f"a reason for {item}"} for item in items]
    return json.dumps(rows, indent=1).encode()


@pytest.fixture
def sources() -> dict[str, bytes]:
    """Made-up files under the archive's member names."""
    files = {archive.SURVEYS[name][0]: _survey(f"survey {name}") for name in archive.SURVEYS}
    for label in archive.LABELS:
        files[archive.marks_name(label)] = _marks(ITEMS[archive.round_of(label)])
    for round_name in archive.ROUNDS:
        for model in archive.MODELS:
            files[archive.model_marks_name(round_name, model)] = _marks(ITEMS[round_name], how="box replaced")
            files[archive.reply_name(round_name, model)] = _reply(ITEMS[round_name])
    return files


@pytest.fixture
def pins(sources: dict[str, bytes]) -> dict[str, str]:
    return {name: _sha256(data) for name, data in sources.items()}


def _repinned(files: dict[str, bytes]) -> dict[str, str]:
    return {name: _sha256(data) for name, data in files.items()}


def test_the_same_files_give_the_same_bytes_stored_under_the_member_names(
    sources: dict[str, bytes], pins: dict[str, str]
) -> None:
    data = archive.pack(sources, pins, ITEMS)
    assert archive.pack(dict(reversed(list(sources.items()))), pins, ITEMS) == data
    with zipfile.ZipFile(io.BytesIO(data)) as packed:
        assert {info.compress_type for info in packed.infolist()} == {zipfile.ZIP_STORED}
        assert {info.date_time for info in packed.infolist()} == {(1980, 1, 1, 0, 0, 0)}
        assert packed.namelist() == [archive.README_NAME, *sorted(sources)]
        assert packed.read(archive.README_NAME) == archive.README.encode("utf-8")
        for name, content in sources.items():
            assert packed.read(name) == content
    sizes = {archive.README_NAME: len(archive.README.encode()), **{n: len(c) for n, c in sources.items()}}
    assert len(data) == archive.stored_size(sizes)


def test_the_members_are_two_surveys_four_returned_tables_and_six_tables_and_replies_of_models(
    sources: dict[str, bytes],
) -> None:
    assert len(sources) == 18
    assert len([name for name in sources if name.startswith("model_reviewers/")]) == 12
    assert archive.MODELS == ("claude-fable-5-2", "gemini-4-neon-xhigh", "gpt-6.3-astra")
    assert archive.model_marks_name("round_one", "gpt-6.3-astra") == "model_reviewers/round_one_gpt-6.3-astra.marks.tsv"
    assert archive.reply_name("round_two", "claude-fable-5-2") == "model_reviewers/round_two_claude-fable-5-2.reply.json"


def test_a_file_with_another_hash_is_refused(sources: dict[str, bytes], pins: dict[str, str]) -> None:
    name = archive.reply_name("round_one", archive.MODELS[0])
    with pytest.raises(ValueError, match="not the bytes its tracked record gives"):
        archive.pack(sources | {name: sources[name] + b"\n"}, pins, ITEMS)


@pytest.mark.parametrize("change", ["missing", "extra"])
def test_the_members_must_be_exactly_the_named_ones(sources: dict[str, bytes], change: str) -> None:
    if change == "missing":
        del sources[archive.reply_name("round_two", archive.MODELS[-1])]
    else:
        sources["model_reviewers/round_one_another-model.marks.tsv"] = _marks(ITEMS["round_one"])
    with pytest.raises(ValueError, match="the members are not"):
        archive.pack(sources, _repinned(sources), ITEMS)


@pytest.mark.parametrize(("creator", "editor"), [("A Person", ""), (archive.LIBRARY_AUTHOR, "A Person")])
def test_a_survey_with_a_persons_name_in_an_author_field_is_refused(
    sources: dict[str, bytes], creator: str, editor: str
) -> None:
    sources[archive.SURVEYS["round_one"][0]] = _survey("survey", creator=creator, editor=editor)
    with pytest.raises(ValueError, match="an author field, a home path or an address"):
        archive.pack(sources, _repinned(sources), ITEMS)


@pytest.mark.parametrize(
    ("part", "content"),
    [
        ("word/comments.xml", '<w:comments><w:comment w:id="0" w:author="A Person"/></w:comments>'),
        ("word/people.xml", '<w15:people><w15:person w15:author="A Person"/></w15:people>'),
        ("word/footer1.xml", "<w:t>https://example.org/Users/someone/page</w:t>"),
    ],
)
def test_a_survey_that_names_an_author_or_holds_a_match_set_aside_is_refused(
    sources: dict[str, bytes], part: str, content: str
) -> None:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as packed:
        packed.writestr("docProps/core.xml", CORE.format(creator=archive.LIBRARY_AUTHOR, editor=""))
        packed.writestr("word/document.xml", "<w:document><w:t>survey</w:t></w:document>")
        packed.writestr(part, content)
    sources[archive.SURVEYS["round_one"][0]] = buffer.getvalue()
    with pytest.raises(ValueError, match="an author field, a home path or an address"):
        archive.pack(sources, _repinned(sources), ITEMS)


@pytest.mark.parametrize("text", ["/Users/someone/project/file.txt", "write to someone@example.org"])
def test_a_reply_that_holds_a_home_path_or_an_address_is_refused(sources: dict[str, bytes], text: str) -> None:
    """A reply is a model's text; nothing in it was written for a public file."""
    name = archive.reply_name("round_one", archive.MODELS[0])
    rows = json.loads(sources[name])
    rows[0]["why"] = text
    sources[name] = json.dumps(rows).encode()
    with pytest.raises(ValueError, match="an author field, a home path or an address"):
        archive.pack(sources, _repinned(sources), ITEMS)


def test_a_table_with_other_columns_or_judgements_is_refused(sources: dict[str, bytes]) -> None:
    name = archive.model_marks_name("round_one", archive.MODELS[0])
    for content in (
        b"item\tjudgement\tcomment\nR01\tyes\tfine\n",
        _marks(ITEMS["round_one"], how="box replaced").replace(b"yes", b"maybe"),
    ):
        files = sources | {name: content}
        with pytest.raises(ValueError, match="not a table of marks"):
            archive.pack(files, _repinned(files), ITEMS)


@pytest.mark.parametrize("member", ["returned", "model"])
def test_a_table_that_does_not_list_the_surveys_items_in_order_is_refused(
    sources: dict[str, bytes], member: str
) -> None:
    """Each table is one row per item of its survey, in the survey's order."""
    name = (
        archive.marks_name(archive.LABELS[0])
        if member == "returned"
        else archive.model_marks_name("round_one", archive.MODELS[0])
    )
    how = "option emphasised" if member == "returned" else "box replaced"
    files = sources | {name: _marks(ITEMS["round_one"][:-1], how=how)}
    if member == "model":
        files[archive.reply_name("round_one", archive.MODELS[0])] = _reply(ITEMS["round_one"][:-1])
    with pytest.raises(ValueError, match="does not list its survey's items in order"):
        archive.pack(files, _repinned(files), ITEMS)


@pytest.mark.parametrize(
    "content",
    [
        b"R01 yes, R02 yes, R03 yes",
        json.dumps({"item": "R01", "judgement": "yes", "why": "one object, not a list"}).encode(),
        json.dumps([{"item": "R01", "judgement": "yes"}]).encode(),
        json.dumps([{"item": "R01", "judgement": "perhaps", "why": "x"}]).encode(),
        json.dumps([{"item": "R01", "judgement": "yes", "why": "x", "note": "y"}]).encode(),
        json.dumps([{"item": "R01", "judgement": "yes", "why": " "}]).encode(),
    ],
)
def test_a_reply_that_is_not_a_list_of_item_judgement_and_reason_is_refused(
    sources: dict[str, bytes], content: bytes
) -> None:
    files = sources | {archive.reply_name("round_one", archive.MODELS[0]): content}
    with pytest.raises(ValueError, match="not a reply"):
        archive.pack(files, _repinned(files), ITEMS)


def test_a_reply_that_says_something_else_than_its_table_is_refused(sources: dict[str, bytes]) -> None:
    """The table is what was scored, so the reply shipped beside it has to give the same judgements."""
    rows = json.loads(_reply(ITEMS["round_two"]))
    rows[1]["judgement"] = "no"
    files = sources | {archive.reply_name("round_two", archive.MODELS[1]): json.dumps(rows).encode()}
    with pytest.raises(ValueError, match="the reply and the table differ"):
        archive.pack(files, _repinned(files), ITEMS)


def test_describe_reads_an_archive_back_and_refuses_one_that_was_not_packed_here(
    sources: dict[str, bytes], pins: dict[str, str]
) -> None:
    data = archive.pack(sources, pins, ITEMS)
    where = {name: f"a/record.json#{name}" for name in sources}
    described = archive.describe(data, pins, where, ITEMS)
    assert described["archive"] == {
        "repository_path": archive.ARCHIVE,
        "sha256": _sha256(data),
        "size_bytes": len(data),
    }
    members = {member["name"]: member for member in described["members"]}
    assert list(members) == [archive.README_NAME, *sorted(sources)]
    assert members[archive.marks_name(archive.LABELS[0])]["rows"] == 3
    assert members[archive.model_marks_name("round_two", archive.MODELS[0])]["rows"] == 4
    reply = members[archive.reply_name("round_two", archive.MODELS[0])]
    assert reply["items"] == 4 and "rows" not in reply
    assert reply["pinned_by"] == f"a/record.json#{reply['name']}"
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as packed:
        packed.writestr(archive.README_NAME, archive.README)
        for name, content in sources.items():
            packed.writestr(name, content)
    with pytest.raises(ValueError, match="not the archive this script packs"):
        archive.describe(buffer.getvalue(), pins, where, ITEMS)


# --- the tracked records -----------------------------------------------------------------------


def test_the_pins_are_the_tracked_records_hashes() -> None:
    """Surveys at their receipts' hashes, returned tables at the record of the copies', model files at the runs'."""
    pins, where = archive.tracked_pins(REPO_ROOT)
    assert len(pins) == 18 and set(where) == set(pins)
    for round_name, (member, receipt) in archive.SURVEYS.items():
        stated = json.loads((REPO_ROOT / receipt).read_text(encoding="utf-8"))["survey_sha256"]
        assert pins[member] == stated, round_name
        assert where[member] == f"{receipt}#survey_sha256"
    copies = json.loads((REPO_ROOT / archive.COPIES).read_text(encoding="utf-8"))["copies"]
    assert tuple(copies) == archive.LABELS
    for label, copy_ in copies.items():
        assert pins[archive.marks_name(label)] == copy_["marks_sha256"]
    runs = json.loads((REPO_ROOT / archive.RUNS).read_text(encoding="utf-8"))["surveys"]
    for round_name, survey in archive.ROUNDS.items():
        usable = sorted(model for model, run in runs[survey]["models"].items() if run["copy"])
        assert tuple(usable) == archive.MODELS
        for model in archive.MODELS:
            run = runs[survey]["models"][model]
            assert run["blank_sha256"] == pins[archive.SURVEYS[round_name][0]]
            assert pins[archive.model_marks_name(round_name, model)] == run["marks_sha256"]
            (attempt,) = [entry for entry in run["attempts"] if f"attempt {entry['attempt']}" == run["copy"]]
            assert pins[archive.reply_name(round_name, model)] == attempt["reply_sha256"]
            assert where[archive.reply_name(round_name, model)].startswith(f"{archive.RUNS}#surveys.{survey}.models.{model}.")


def test_the_model_that_gave_no_copy_has_no_file() -> None:
    """Its four runs were refused because another model answered; that model is not in the addition."""
    runs = json.loads((REPO_ROOT / archive.RUNS).read_text(encoding="utf-8"))["surveys"]
    pins, _ = archive.tracked_pins(REPO_ROOT)
    for survey in archive.ROUNDS.values():
        without = [model for model, run in runs[survey]["models"].items() if not run["copy"]]
        assert without == ["claude-opus-5-5"]
    assert not [name for name in pins if "opus" in name]
    assert "claude-opus-5-5" in archive.README and "claude-opus-5-5" not in archive.MODELS


def test_the_items_of_each_survey_are_those_of_its_receipt() -> None:
    items = archive.survey_items(REPO_ROOT)
    assert {name: len(found) for name, found in items.items()} == {"round_one": 30, "round_two": 44}
    assert items["round_one"][0] == "R01" and items["round_two"][-1] == "S44"


def test_the_tracked_record_agrees_with_the_pins_and_with_its_own_sizes() -> None:
    """The archive is a local file; what can be checked without it is checked here."""
    record = json.loads(RECORD.read_text(encoding="utf-8"))
    pins, where = archive.tracked_pins(REPO_ROOT)
    members = {member["name"]: member for member in record["members"]}
    assert list(members) == [archive.README_NAME, *sorted(pins)]
    for name, sha256 in pins.items():
        assert members[name]["sha256"] == sha256
        assert members[name]["pinned_by"] == where[name]
        assert members[name]["pinned_by"].startswith("provenance/fault_review/")
    readme = archive.README.encode("utf-8")
    assert (members[archive.README_NAME]["sha256"], members[archive.README_NAME]["size_bytes"]) == (
        _sha256(readme),
        len(readme),
    )
    sizes = {name: member["size_bytes"] for name, member in members.items()}
    assert record["archive"]["size_bytes"] == archive.stored_size(sizes)
    assert record["archive"]["repository_path"] == archive.ARCHIVE
    assert record["made_by"] == archive.GENERATOR and record["decisions"] == archive.DECISIONS
    assert record["issue"] == "#2334"
    items = archive.survey_items(REPO_ROOT)
    for name, member in members.items():
        if name.endswith(".marks.tsv"):
            assert member["rows"] == len(items[archive.round_of(Path(name).name)]), name
        if name.endswith(".reply.json"):
            assert member["items"] == len(items[archive.round_of(Path(name).name)]), name
    runs = json.loads((REPO_ROOT / archive.RUNS).read_text(encoding="utf-8"))["surveys"]
    for round_name, survey in archive.ROUNDS.items():
        for model in archive.MODELS:
            counted = sum(runs[survey]["models"][model]["judgements"].values())
            assert members[archive.model_marks_name(round_name, model)]["rows"] == counted
    assert record["author_fields"] == {
        member: [archive.LIBRARY_AUTHOR] for member, _ in archive.SURVEYS.values()
    }


def test_the_record_names_the_archive_it_replaces_and_what_stays_out() -> None:
    record = json.loads(RECORD.read_text(encoding="utf-8"))
    assert record["replaces"]["archive"] == "outputs/fault_review/fault_review_surveys_2026-12-21.zip"
    assert record["replaces"]["sha256"] == "5a2c99e116a29e0aebf987375999baed5b895d3aa81dfd69ab7b0082628ab3bf"
    left_out = " ".join(record["not_in_the_archive"])
    for phrase in ("returned Word files", "written comments", "keys", "refused", "raw output"):
        assert phrase in left_out, phrase


def test_the_readme_names_every_member_and_the_records_that_pin_them() -> None:
    for member, receipt in archive.SURVEYS.values():
        assert member in archive.README and receipt in archive.README
    for label in archive.LABELS:
        assert label in archive.README
    for model in archive.MODELS:
        assert model in archive.README
    assert "model_reviewers/ROUND_MODEL.marks.tsv" in archive.README
    assert "model_reviewers/ROUND_MODEL.reply.json" in archive.README
    assert archive.COPIES in archive.README and archive.RUNS in archive.README
    assert archive.DECISIONS in archive.README
    text = " ".join(archive.README.split())
    assert "AI model" in text and "CC BY 4.0" in text
    assert "not human review" in text and "No registered result rests on them" in text


def test_the_decisions_record_carries_the_earlier_points_and_adds_the_model_reviewers() -> None:
    decisions = json.loads(DECISIONS.read_text(encoding="utf-8"))
    assert decisions["issue"] == "#2334"
    assert list(decisions["decisions"]) == ["files", "labels", "personal_strings", "terms", "model_reviewers"]
    assert all(entry["decision"] and entry["why"] for entry in decisions["decisions"].values())
    assert decisions["archive_record"] == archive.RECORD
    added = decisions["decisions"]["model_reviewers"]
    assert added["decided_by"] == "owner" and added["decided_on"] == "2026-12-23"
    assert tuple(added["models"]) == archive.MODELS
    assert "not covered by the project's CC BY 4.0" in decisions["decisions"]["terms"]["decision"]
    assert decisions["open_items"] == []
    assert tuple(decisions["decisions"]["labels"]["labels"]) == archive.LABELS
    # The earlier record is left out of the public tree, so this one stands without it.
    assert "fault_review_surveys_decisions_2026-12-21" not in json.dumps(decisions)
