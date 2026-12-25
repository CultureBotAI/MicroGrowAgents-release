#!/usr/bin/env python3
"""Pack the fault-review surveys, the marks of the returned copies and the model reviewers' marks and replies (#2334).

Purpose: the archive of 2026-12-21 (#2316) holds the two surveys and the marks of the four returned
    copies. The model reviewers of #2019 left six usable copies, three per survey, and their marks
    and replies were in neither the code release nor the deposit, so the records that count them
    could not be recomputed. The owner decided on 2026-12-23 that the six tables of marks and the
    six replies go into the archive. This script packs the archive that replaces the earlier one:
    its six files, with the same bytes, and the twelve new ones. It takes each file only at the hash
    a tracked record gives it; refuses a file that holds a person's name in an author field (of the
    document, a comment or a tracked change), a home path or an address; refuses a table that does
    not list its survey's items in order, and a reply that does not give its table's judgements;
    and writes a record of the archive that names no reviewer. What goes in and under which terms
    is in provenance/deposit/fault_review_surveys_decisions_2026-12-23.json.
Inputs:  pack:   --survey ROUND FILE, twice (round_one, round_two): the surveys as issued;
                 --marks LABEL FILE, four times: the reader's table of a returned copy, under its
                 role label in provenance/fault_review/returned_copies.json;
                 --model-marks ROUND MODEL FILE and --reply ROUND MODEL FILE, six times each: the
                 reader's table of a model's copy, and the reply that copy was filled in from.
         record, check: --archive, an archive this script packed.
         The hashes are read from the tracked receipts, the record of the copies and the record
         of the model reviewers' runs, under --repository (default: this one).
Outputs: pack:   --output, a zip that must not exist: a README and the eighteen files. It is stored
                 uncompressed, with fixed times and names in order, so its bytes depend on the
                 files alone.
         record: --output, the archive's record as JSON, written only to an absent path.
         check:  exit 1 if the tracked record is not the record of --archive.
Serves:  #2334 (deposit #1411; the reviews are #2019, PR #1904 and PR #2306). Date: 2026-12-23.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from scripts.adhoc import scan_stage_members_for_private_strings_20261128 as private  # noqa: E402

GENERATOR = "scripts/adhoc/archive_fault_review_surveys_20261223.py"
ARCHIVE = "outputs/fault_review/fault_review_surveys_2026-12-23.zip"
RECORD = "provenance/deposit/fault_review_surveys_archive_2026-12-23.json"
DECISIONS = "provenance/deposit/fault_review_surveys_decisions_2026-12-23.json"
COPIES = "provenance/fault_review/returned_copies.json"
RUNS = "provenance/fault_review/model_reviewer_runs.json"
ASSISTANCE = "provenance/fault_review/assistance_record_second_assessor_20261208.redacted.md"
#: The archive this one replaces. The 2026-12-22 candidate carried it.
REPLACED = {
    "archive": "outputs/fault_review/fault_review_surveys_2026-12-21.zip",
    "sha256": "5a2c99e116a29e0aebf987375999baed5b895d3aa81dfd69ab7b0082628ab3bf",
    "size_bytes": 129552,
    "what_changed": (
        "Its two surveys and four tables are in this archive with the same bytes. Twelve files and "
        "the README's account of them are new."
    ),
}
#: Round -> (the survey's name in the archive, the tracked receipt that gives its hash and items).
SURVEYS: dict[str, tuple[str, str]] = {
    "round_one": ("surveys/round_one_survey.docx", "provenance/fault_review/round_one_survey.receipt.json"),
    "round_two": ("surveys/round_two_survey.docx", "provenance/fault_review/round_two_survey.receipt.json"),
}
#: Round -> the survey's name in the record of the model reviewers' runs.
ROUNDS: dict[str, str] = {"round_one": "one", "round_two": "two"}
#: The role labels of the returned copies, as the record of the copies has them.
LABELS = (
    "round_one_first_assessor",
    "round_one_second_assessor_ai_assisted",
    "round_two_declared_reviewer",
    "round_two_second_copy",
)
#: The models that gave a usable copy of both surveys, as the record of the runs names them.
MODELS = ("claude-fable-5-2", "gemini-4-neon-xhigh", "gpt-6.3-astra")
COLUMNS = ("item", "judgement", "how_read")
JUDGEMENTS = frozenset({"yes", "no", "cannot tell"})
HOW_READ = frozenset({"option emphasised", "box replaced", "nothing marked"})
REPLY_KEYS = frozenset({"item", "judgement", "why"})
ITEM = re.compile(r"[A-Z]\d{2}")
#: The author field the document library writes by default. It names no person.
LIBRARY_AUTHOR = "python-docx"
#: Who wrote a comment or a tracked change: Word keeps it in attributes of the body parts and
#: in a people part, which the scanner's author-field pattern does not read (#2320).
BODY_AUTHOR = re.compile(rb"\b[A-Za-z0-9]+:(?:author|initials|userId|providerId)=\"")
PEOPLE_PART = re.compile(r"(?:^|/)people\.xml$", re.IGNORECASE)
README_NAME = "README.txt"
README = f"""The two surveys of the fault-handling review, the marks of the four returned copies,
and the marks and replies of three AI models that were given the same surveys
=======================================================================================

Two surveys asked reviewers to judge answers that AI models gave in the fault tests, with one
yes/no question per answer. Four filled copies came back from people, two of each survey. Later,
as an exploratory addition, three AI models were each given the text of both blank surveys.

  surveys/round_one_survey.docx           the first survey as issued: 30 answers of the registered fault test
  surveys/round_two_survey.docx           the second survey as issued: 44 answers of the second fault round
  transcripts/LABEL.marks.tsv             one table per returned copy
  model_reviewers/ROUND_MODEL.marks.tsv   one table per model and survey
  model_reviewers/ROUND_MODEL.reply.json  the model's reply that the table was read from

The returned copies. Each table has the role label of its copy. No file here names a reviewer.

  round_one_first_assessor               a copy of the first survey
  round_one_second_assessor_ai_assisted  the other copy of the first survey; it was filled in with
                                         an AI assistant's help, and the record of that help is
                                         {ASSISTANCE}
  round_two_declared_reviewer            the copy of the reviewer the second round's declaration names
  round_two_second_copy                  the other reviewer's copy of the second survey

The model reviewers. ROUND is round_one or round_two. MODEL is one of:

  {MODELS[0]}
  {MODELS[1]}
  {MODELS[2]}

These six copies are not human review, and they are not part of either round's declared review.
They were made after the returned copies were scored. No registered result rests on them, and no
count of the returned copies changes with them. Each model was asked once per survey, in one
request in which it used no tool, and was given no key, no rule outcome and no other copy. A
fourth model, claude-opus-5-5, gave no copy: its runs were refused because another model
answered, and their replies are not here. How the models were asked, the settings, and the limits of the addition are
in provenance/fault_review/README.md in the MicroGrowAgents repository, under "The model
reviewers".

Reading a table. Its columns are item, judgement and how_read. The item is the number the
survey gives the answer. The judgement is yes, no or cannot tell. how_read says what the reader
found in the filled file: an emphasised option, a replaced box, or nothing marked. An item with
nothing marked counts as cannot tell. A model's judgements were entered into a copy of the blank
survey by replacing the chosen box, and that copy was read by the same reader as the returned
ones, so every row of a model's table says "box replaced".

Reading a reply. It is the model's reply as the runner saved it: a JSON list with one entry per
item, in the survey's order. Each entry has the item, the judgement, and "why", the model's reason in
its own words. The judgements are those of the model's table. The reasons were not scored.

What is not here. The returned Word files stay with the authors. The reviewers' written comments
are not included. The keys the copies were compared with are not included. The models' filled
Word copies and the tools' raw output are not included. The counts of each review, and the hashes
of the returned files, of the comments, of the scoring and of every run of a model, are in
provenance/fault_review/ in the MicroGrowAgents repository.

Checking. The SHA-256 of each survey is survey_sha256 in its receipt:
  {SURVEYS["round_one"][1]}
  {SURVEYS["round_two"][1]}
The SHA-256 of each returned copy's table is marks_sha256 under its label in:
  {COPIES}
The SHA-256 of each model's table is marks_sha256 under the survey and the model, and that of its
reply is reply_sha256 of the attempt named there as the copy, in:
  {RUNS}
Two models can give the same judgements on every item of a survey; their tables then have the
same bytes and the same SHA-256.

Terms.
- The answers quoted in the surveys were written by AI models. They are not covered by the
  project's CC BY 4.0 data licence, like the trial records in this deposit (owner decision of
  2026-12-03). Some repeat evidence the model was given, which keeps the terms of its sources.
- The model reviewers' tables and replies were written by AI models too, and are labelled as
  such by their folder. They are not covered by the project's CC BY 4.0 data licence either
  (owner decision of 2026-12-23).
- The surveys' own text (the instructions and the questions) and the four tables of the returned
  copies carry CC BY 4.0. Those tables are public data of the study and ship by the owner's
  decisions of 2026-12-08 to 2026-12-11 and 2026-12-21.
The decisions are recorded in:
  {DECISIONS}
"""


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def marks_name(label: str) -> str:
    """The name of a returned copy's table in the archive."""
    return f"transcripts/{label}.marks.tsv"


def model_marks_name(round_name: str, model: str) -> str:
    """The name of a model's table in the archive."""
    return f"model_reviewers/{round_name}_{model}.marks.tsv"


def reply_name(round_name: str, model: str) -> str:
    """The name of a model's reply in the archive."""
    return f"model_reviewers/{round_name}_{model}.reply.json"


def round_of(name: str) -> str:
    """The round a role label, or a file named for its round, belongs to."""
    for round_name in SURVEYS:
        if name.startswith(round_name + "_"):
            return round_name
    raise ValueError(f"named for no round: {name}")


def survey_items(repository: Path) -> dict[str, tuple[str, ...]]:
    """Round -> the items of its survey, in the survey's order, as its tracked receipt lists them."""
    return {
        round_name: tuple(json.loads((repository / receipt).read_text(encoding="utf-8"))["item_sha256"])
        for round_name, (_, receipt) in SURVEYS.items()
    }


def tracked_pins(repository: Path) -> tuple[dict[str, str], dict[str, str]]:
    """Member name -> the SHA-256 a tracked record gives it, and member name -> where it is given."""
    pins: dict[str, str] = {}
    where: dict[str, str] = {}
    for member, receipt in SURVEYS.values():
        pins[member] = json.loads((repository / receipt).read_text(encoding="utf-8"))["survey_sha256"]
        where[member] = f"{receipt}#survey_sha256"
    copies = json.loads((repository / COPIES).read_text(encoding="utf-8"))["copies"]
    if tuple(copies) != LABELS:
        raise ValueError(f"the record of the copies has other labels: {sorted(copies)}")
    for label in LABELS:
        pins[marks_name(label)] = copies[label]["marks_sha256"]
        where[marks_name(label)] = f"{COPIES}#copies.{label}.marks_sha256"
    runs = json.loads((repository / RUNS).read_text(encoding="utf-8"))["surveys"]
    for round_name, survey in ROUNDS.items():
        models = runs[survey]["models"]
        usable = tuple(sorted(model for model, run in models.items() if run["copy"]))
        if usable != MODELS:
            raise ValueError(f"the record of the runs has other models with a copy of survey {survey}: {usable}")
        for model in MODELS:
            run = models[model]
            found = [n for n, attempt in enumerate(run["attempts"]) if f"attempt {attempt['attempt']}" == run["copy"]]
            if len(found) != 1:
                raise ValueError(f"the record of the runs does not name one attempt as the copy: {survey}, {model}")
            at = f"{RUNS}#surveys.{survey}.models.{model}"
            pins[model_marks_name(round_name, model)] = run["marks_sha256"]
            where[model_marks_name(round_name, model)] = f"{at}.marks_sha256"
            pins[reply_name(round_name, model)] = run["attempts"][found[0]]["reply_sha256"]
            where[reply_name(round_name, model)] = f"{at}.attempts[{found[0]}].reply_sha256"
    return pins, where


def marks_of(data: bytes) -> list[tuple[str, str]]:
    """The (item, judgement) pairs of a table; refuses anything that is not a table of marks."""
    lines = data.decode("utf-8").split("\n")
    if lines[-1] != "" or tuple(lines[0].split("\t")) != COLUMNS:
        raise ValueError("not a table of marks: the header or the last line")
    marks = []
    for line in lines[1:-1]:
        fields = line.split("\t")
        if (
            len(fields) != len(COLUMNS)
            or not ITEM.fullmatch(fields[0])
            or fields[1] not in JUDGEMENTS
            or fields[2] not in HOW_READ
        ):
            raise ValueError("not a table of marks: a row is not item, judgement, how_read")
        marks.append((fields[0], fields[1]))
    return marks


def reply_of(data: bytes) -> list[tuple[str, str]]:
    """The (item, judgement) pairs of a reply; refuses anything but a list of item, judgement and reason."""
    try:
        found = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("not a reply: not a JSON text") from error
    if not isinstance(found, list) or not found:
        raise ValueError("not a reply: not a list of entries")
    for entry in found:
        if (
            not isinstance(entry, dict)
            or set(entry) != REPLY_KEYS
            or not all(isinstance(value, str) for value in entry.values())
            or not ITEM.fullmatch(entry["item"])
            or entry["judgement"] not in JUDGEMENTS
            or not entry["why"].strip()
        ):
            raise ValueError("not a reply: an entry is not item, judgement, why")
    return [(entry["item"], entry["judgement"]) for entry in found]


def author_fields(name: str, data: bytes) -> list[str]:
    """The author fields of a member; refuses a person's name, a home path or an address.

    The stage scan does not read a Word file inside an archive, so each file is scanned here
    with the same reader before it is packed. A match the reader sets aside instead of
    counting, an author of a comment or tracked change, and a people part are refused too.
    """
    if zipfile.is_zipfile(io.BytesIO(data)):
        with zipfile.ZipFile(io.BytesIO(data)) as container:
            parts = container.namelist()
            if any(PEOPLE_PART.search(part) or BODY_AUTHOR.search(container.read(part)) for part in parts):
                raise ValueError(f"an author field, a home path or an address that has no ruling: {name}")
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "member"
        path.write_bytes(data)
        found = private.scan_member(path)
    values = [value for kinds in found["hits"].values() for value in kinds.pop("document_property", [])]
    other = sorted(kind for kinds in found["hits"].values() for kind in kinds)
    authors = sorted({value.decode("utf-8", "replace") for value in values})
    if (
        other
        or found["not_counted"]
        or not found["read_whole"]
        or any(author != LIBRARY_AUTHOR for author in authors)
    ):
        raise ValueError(f"an author field, a home path or an address that has no ruling: {name}")
    return authors


def stored_size(sizes: dict[str, int]) -> int:
    """The size of an uncompressed archive of files with these names and sizes."""
    return sum(30 + 46 + 2 * len(name.encode("utf-8")) + size for name, size in sizes.items()) + 22


def _entry(name: str, data: bytes, packed: zipfile.ZipFile) -> None:
    info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
    info.create_system = 3
    info.external_attr = 0o644 << 16
    packed.writestr(info, data)


def member_names() -> set[str]:
    """The eighteen files of the archive, without its README."""
    names = {member for member, _ in SURVEYS.values()} | {marks_name(label) for label in LABELS}
    for round_name in ROUNDS:
        for model in MODELS:
            names |= {model_marks_name(round_name, model), reply_name(round_name, model)}
    return names


def check_content(sources: dict[str, bytes], items: dict[str, tuple[str, ...]]) -> None:
    """Refuse a table that is not its survey's items in order, and a reply that differs from its table."""
    tables = {marks_name(label): round_of(label) for label in LABELS}
    tables |= {model_marks_name(round_name, model): round_name for round_name in ROUNDS for model in MODELS}
    marks = {name: marks_of(sources[name]) for name in tables}
    for name, round_name in tables.items():
        if tuple(item for item, _ in marks[name]) != tuple(items[round_name]):
            raise ValueError(f"a table does not list its survey's items in order: {name}")
    for round_name in ROUNDS:
        for model in MODELS:
            if reply_of(sources[reply_name(round_name, model)]) != marks[model_marks_name(round_name, model)]:
                raise ValueError(f"the reply and the table differ: {reply_name(round_name, model)}")


def pack(sources: dict[str, bytes], pins: dict[str, str], items: dict[str, tuple[str, ...]]) -> bytes:
    """The archive of these files: each at its pinned hash, scanned, and consistent with the others."""
    if set(sources) != member_names() or set(pins) != member_names():
        raise ValueError(f"the members are not the eighteen named files: {sorted(sources)}")
    for name, data in sources.items():
        if _sha256(data) != pins[name]:
            raise ValueError(f"not the bytes its tracked record gives: {name}")
        author_fields(name, data)
    check_content(sources, items)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_STORED) as packed:
        _entry(README_NAME, README.encode("utf-8"), packed)
        for name in sorted(sources):
            _entry(name, sources[name], packed)
    return buffer.getvalue()


def describe(
    data: bytes, pins: dict[str, str], where: dict[str, str], items: dict[str, tuple[str, ...]]
) -> dict[str, Any]:
    """The identity of an archive and of its members; refuses an archive that `pack` did not make."""
    with zipfile.ZipFile(io.BytesIO(data)) as packed:
        found = {name: packed.read(name) for name in packed.namelist()}
    readme = README.encode("utf-8")
    if found.pop(README_NAME, None) != readme or pack(found, pins, items) != data:
        raise ValueError("not the archive this script packs from these files")
    members: list[dict[str, Any]] = [
        {"name": README_NAME, "sha256": _sha256(readme), "size_bytes": len(readme)}
    ]
    for name in sorted(found):
        member = {
            "name": name,
            "pinned_by": where[name],
            "sha256": _sha256(found[name]),
            "size_bytes": len(found[name]),
        }
        if name.endswith(".marks.tsv"):
            member["rows"] = len(marks_of(found[name]))
        if name.endswith(".reply.json"):
            member["items"] = len(reply_of(found[name]))
        members.append(member)
    return {
        "archive": {"repository_path": ARCHIVE, "sha256": _sha256(data), "size_bytes": len(data)},
        "author_fields": {
            name: author_fields(name, found[name]) for name in sorted(found) if name.endswith(".docx")
        },
        "members": members,
    }


def record(data: bytes, repository: Path) -> dict[str, Any]:
    """The tracked record of the archive."""
    pins, where = tracked_pins(repository)
    return {
        "record": "fault_review_surveys_archive",
        "schema_version": 2,
        "issue": "#2334",
        "made_by": GENERATOR,
        "made_on": "2026-12-23",
        "decisions": DECISIONS,
        "status": (
            "A local file, and a member of the deposit candidates from the one of 2026-12-23 on. "
            "Nothing has been uploaded."
        ),
        "replaces": dict(REPLACED),
        "checks": (
            "Each member was read at the hash its tracked record gives. Each file was scanned for "
            "home paths, addresses and author fields with the reader of "
            "scripts/adhoc/scan_stage_members_for_private_strings_20261128.py before it was packed, "
            "because a scan of a stage does not read a Word file inside an archive. A file was "
            "refused if that reader set any match aside instead of counting it, or if any part "
            "named the author of a comment or a tracked change, or was a people part. The only "
            "matches are the surveys' author fields, which hold the document library's default "
            "and no person's name. Each table lists the items of its survey in the survey's order, "
            "as the survey's receipt gives them. Each reply was read as a list of item, judgement "
            "and reason, and gives its table's judgements, item by item."
        ),
        "not_in_the_archive": [
            "the four returned Word files, which stay with the authors",
            "the reviewers' written comments",
            "the keys the copies were compared with",
            "the model reviewers' filled Word copies and the tools' raw output",
            "the replies of the four runs that were refused because another model answered",
        ],
        **describe(data, pins, where, survey_items(repository)),
    }


def render(found: dict[str, Any]) -> str:
    """A record as written: sorted keys, two-space indent, a final newline."""
    return json.dumps(found, indent=2, sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    """Pack the archive, write its record, or compare the tracked record with an archive."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("command", choices=("pack", "record", "check"))
    parser.add_argument("--repository", type=Path, default=REPO)
    parser.add_argument("--survey", action="append", nargs=2, default=[], metavar=("ROUND", "FILE"))
    parser.add_argument("--marks", action="append", nargs=2, default=[], metavar=("LABEL", "FILE"))
    parser.add_argument("--model-marks", action="append", nargs=3, default=[], metavar=("ROUND", "MODEL", "FILE"))
    parser.add_argument("--reply", action="append", nargs=3, default=[], metavar=("ROUND", "MODEL", "FILE"))
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    if args.command == "pack":
        if not args.output:
            parser.error("pack needs --output")
        unknown = [name for name, *_ in [*args.survey, *args.model_marks, *args.reply] if name not in SURVEYS]
        if unknown:
            parser.error(f"unknown survey round: {unknown}")
        sources = {SURVEYS[name][0]: Path(path).read_bytes() for name, path in args.survey}
        sources |= {marks_name(label): Path(path).read_bytes() for label, path in args.marks}
        sources |= {model_marks_name(name, model): Path(path).read_bytes() for name, model, path in args.model_marks}
        sources |= {reply_name(name, model): Path(path).read_bytes() for name, model, path in args.reply}
        pins, _ = tracked_pins(args.repository)
        data = pack(sources, pins, survey_items(args.repository))
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("xb") as handle:
            handle.write(data)
        print(json.dumps({"sha256": _sha256(data), "size_bytes": len(data)}))
        return 0
    if not args.archive:
        parser.error(f"{args.command} needs --archive")
    text = render(record(args.archive.read_bytes(), args.repository))
    if args.command == "check":
        same = (args.repository / RECORD).read_text(encoding="utf-8") == text
        print(json.dumps({"record": "identical" if same else "different"}))
        return 0 if same else 1
    output = args.output or args.repository / RECORD
    with output.open("x", encoding="utf-8") as handle:
        handle.write(text)
    print(json.dumps({"written": output.name}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
