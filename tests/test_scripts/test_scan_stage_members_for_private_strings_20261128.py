"""#1817, #1827: every staged member is scanned for home paths, addresses and author fields.

Synthetic fixtures. Names, at-signs and path roots are assembled at run time, so this file
holds no string the scan reports (a test below checks that).
"""

from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
import struct
import sys
import zipfile
import zlib

import pytest

from tests.release_tree import unless_shipped

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts" / "adhoc"))

import scan_stage_members_for_private_strings_20261128 as scan  # noqa: E402

AT, BACK = chr(64), chr(92)
NAME = "syn" + "thetic" + "name"
ADDRESS = f"{NAME}.x{AT}example.org"
SLASH = "/" + "Users" + "/"
HOME = "/" + "home" + "/"
WINDOWS = "C:" + BACK + "Users" + BACK
DASHED = "-" + "Users" + "-"
PLACEHOLDER = "<" + "user" + ">"
#: The placeholder as an XML attribute spells it (#1862).
PLACEHOLDER_IN_XML = "&" + "lt;user&" + "gt;"
TEXT = (f"read {SLASH}{NAME}/a.txt and {HOME}{NAME}/b; mail {ADDRESS}; "
        f"folder {DASHED}{NAME}-Documents; windows {WINDOWS}{NAME}{BACK}d").encode()
#: Two matches the rules leave out: a placeholder and the path of a web address.
DROPS = f" kept {SLASH}{PLACEHOLDER}/x and https://www.example.gov{HOME}about/ ".encode()


def _found(data: bytes, chunk: int = scan.CHUNK) -> dict[str, list[bytes]]:
    return scan.scan_stream(io.BytesIO(data), chunk)[0]


def _dropped(data: bytes) -> dict[str, int]:
    return scan.scan_stream(io.BytesIO(data))[1]


# --------------------------------------------------------------------------- strings


def test_each_kind_of_string_is_found() -> None:
    found = _found(TEXT)
    assert found["address"] == [ADDRESS.encode()]
    assert sorted(found["home_path"]) == sorted(
        [f"{SLASH}{NAME}".encode(), f"{HOME}{NAME}".encode(), f"{DASHED}{NAME}".encode(),
         f"{BACK}Users{BACK}{NAME}".encode()])


@pytest.mark.parametrize("text", [
    f"[C{AT}{AT}H](O)N.Cl and C[C{AT}H](N)C(=O)O",            # stereo marks of a chemical string
    f"a{AT}b", f"{AT}handle", f"value{AT}", f"x {AT} y.org",  # not the shape of an address
    f"word\n{AT}x.yy",                                        # a decorator on the next line (#1827, M1)
    "Users and home in prose, /usr/local/bin",
    "number-of-" + "users" + "-per-day",                      # the dashed form keeps its case
    "a path that begins with " + HOME + ". or " + SLASH + "- in prose",
    "padded\x00\x00\x00 and a tab\t",
])
def test_what_is_no_private_string_is_neither_counted_nor_tallied(text: str) -> None:
    assert scan.scan_stream(io.BytesIO(text.encode()))[:2] == ({}, {})


@pytest.mark.parametrize("text, kind", [
    (f"{SLASH.lower()}{NAME}/a", "slash root in lower case"),
    (f"c:{BACK}users{BACK}{NAME}{BACK}d", "Windows root in lower case"),
    (f"/homes/{NAME}/x", "/homes/"),
    ("/pscratch" + "/sd/s/" + f"{NAME}/x", "a cluster scratch root"),
    (f"C:{BACK}Documents and Settings{BACK}{NAME}{BACK}z", "an old Windows root"),
    (f"{SLASH}_{NAME}/x", "a name that starts with an underscore"),
    (f"({DASHED}{NAME})", "a dashed name before a parenthesis"),
    (f"-home-{NAME}, next", "the dashed home form before a comma"),
    (f"{DASHED}{NAME}: done", "a dashed name before a colon"),
    (f'"C:{BACK}{BACK}Users{BACK}{BACK}{NAME}{BACK}{BACK}file"', "a JSON-escaped Windows path"),
])
def test_more_forms_of_a_home_path_are_found(text: str, kind: str) -> None:
    assert len(_found(text.encode()).get("home_path", [])) == 1, kind


def test_a_home_path_at_the_start_of_a_line_is_found() -> None:
    """#1827, M1: a line that ends in a file name must not hide the path on the next line."""
    listing = "".join(f"tool{i}.py\n{SLASH}{NAME}{i}/x\nresults.csv\n{HOME}{NAME}{i}/y\n" for i in range(10))
    assert len(_found(listing.encode())["home_path"]) == 20


@pytest.mark.parametrize("prefix", [
    "file://host.local", "smb://server.local", "/net/host.example.edu", "/Volumes/Backup.Drive",
    "/Network/Servers/host.dom.edu", "rootfs.tar", "notes.The",
    "see https://example.org ",                              # a web address, then a space
])
def test_only_a_web_address_hides_a_home_path(prefix: str) -> None:
    """#1827, M2: a dotted name before the path is no reason to leave it out."""
    text = f"{prefix}{SLASH}{NAME}/x".encode()
    assert len(_found(text).get("home_path", [])) == 1
    assert _dropped(text) == {}


def test_a_line_break_after_a_web_address_ends_it() -> None:
    text = f"see https://example.org\n{HOME}{NAME}/x".encode()
    assert len(_found(text)["home_path"]) == 1 and _dropped(text) == {}


@pytest.mark.parametrize("url", [
    "https://www.example.gov", "http://example.org", "ftp://files.example.org",
    "https://" + "a" * 90 + ".org/some/path",                # a long one, within the left window
])
def test_the_path_of_a_web_address_is_tallied_not_counted(url: str) -> None:
    text = f"see {url}{HOME}about/policies/".encode()
    assert _found(text) == {}
    assert _dropped(text) == {"web_address": 1}


@pytest.mark.parametrize("text, rule", [
    (f"{SLASH}{PLACEHOLDER}/project", "placeholder"),
    (f"{HOME}{PLACEHOLDER}/project", "placeholder"),
    (f"{DASHED}{PLACEHOLDER}-Documents", "placeholder"),
    (f"{WINDOWS}{PLACEHOLDER}{BACK}d", "placeholder"),
    (f'"C:{BACK}{BACK}Users{BACK}{BACK}{PLACEHOLDER}{BACK}{BACK}f"', "placeholder"),
    # #1862: in an XML attribute the placeholder is written escaped; it is still tallied.
    (f'<x15ac:absPath url="{SLASH}{PLACEHOLDER_IN_XML}/Documents/"/>', "placeholder"),
    (f"{DASHED}{PLACEHOLDER_IN_XML}-Documents", "placeholder"),
])
def test_the_placeholder_is_tallied_not_counted(text: str, rule: str) -> None:
    """#1827, M3: what a rule leaves out is counted by rule."""
    assert _found(text.encode()) == {}
    assert _dropped(text.encode()) == {rule: 1}


def test_an_address_in_binary_data_is_tallied_not_counted() -> None:
    noise = bytes(range(128, 200)) * 2
    for data in (noise + f"q{AT}S.SG".encode() + noise, noise + ADDRESS.encode() + noise):
        assert _found(data) == {}
        assert _dropped(data) == {"unreadable_context": 1}


def test_the_readable_threshold_is_three_quarters() -> None:
    """30 of the 48 bytes around the address are readable: below three quarters."""
    data = b"\x80" * 9 + b" " * 15 + ADDRESS.encode() + b" " * 15 + b"\x80" * 9
    assert _found(data) == {} and _dropped(data) == {"unreadable_context": 1}
    data = b"\x80" * 4 + b" " * 20 + ADDRESS.encode() + b" " * 20 + b"\x80" * 4
    assert _found(data) == {"address": [ADDRESS.encode()]}


def test_tabs_and_line_breaks_are_readable_context() -> None:
    data = b"\t" * 30 + ADDRESS.encode() + b"\r\n" * 15
    assert _found(data) == {"address": [ADDRESS.encode()]}


def test_an_address_in_a_nul_padded_field_is_found() -> None:
    """#1827, M3: fixed-width text fields (a numpy byte-string array) are padded with NUL."""
    field = ADDRESS.encode().ljust(64, b"\x00")
    assert _found(b"\x00" * 64 + field * 3) == {"address": [ADDRESS.encode()] * 3}


@pytest.mark.parametrize("codec", ["utf-16-le", "utf-16-be", "utf-32-le"])
def test_a_home_path_in_wide_text_is_found(codec: str) -> None:
    """#1827, m2: one real part is UTF-32 text."""
    data = b"\x01\x02\x03" + f"dir {SLASH}{NAME}/a and {HOME}{PLACEHOLDER}/b".encode(codec)
    if codec.endswith("be"):
        data = b"\x00" + data  # the same characters, aligned as little-endian units
    found, dropped, _ = scan.scan_stream(io.BytesIO(data))
    assert found == {"home_path": [f"{SLASH}{NAME}".encode()]}
    assert dropped == {"placeholder": 1}


@pytest.mark.parametrize("chunk", [1, 3, 64, 127, 128, 129, 511, 512, 513, 640, 4096])
def test_a_match_that_straddles_chunks_is_found_whole_and_once(chunk: int) -> None:
    long_name = "n" * 300
    data = (b"." * 1500 + TEXT + DROPS + f" {SLASH}{long_name}/x ".encode()) * 4 + b"." * 700
    found, dropped, read = scan.scan_stream(io.BytesIO(data), chunk)
    assert read == len(data)
    assert found["address"] == [ADDRESS.encode()] * 4
    assert len(found["home_path"]) == 20
    assert set(found["home_path"]) == set(_found(TEXT)["home_path"]) | {f"{SLASH}{long_name}".encode()}
    assert dropped == {"placeholder": 4, "web_address": 4}


def test_a_long_name_is_kept_whole() -> None:
    value = _found(f"{SLASH}{'n' * 300}/x".encode())["home_path"][0]
    assert len(value) == len(SLASH) + 300
    assert scan.masked("home_path", value) == f"{SLASH}<300 characters>"


def test_a_match_at_the_very_start_and_end_is_found() -> None:
    assert _found(ADDRESS.encode(), 5) == {"address": [ADDRESS.encode()]}
    assert _found((SLASH + NAME).encode(), 5) == {"home_path": [(SLASH + NAME).encode()]}


def test_the_masked_form_shows_shape_and_not_text() -> None:
    assert scan.masked("address", ADDRESS.encode()) == f"<{len(NAME) + 2} characters>{AT}example.org"
    longer = f"{NAME}{AT}mail.dept.example.org".encode()
    assert scan.masked("address", longer) == f"<{len(NAME)} characters>{AT}example.org"
    assert scan.masked("home_path", (SLASH + NAME).encode()) == f"{SLASH}<{len(NAME)} characters>"
    assert scan.masked("home_path", (DASHED + NAME).encode()) == f"{DASHED}<{len(NAME)} characters>"
    assert scan.masked("document_property", NAME.encode()) == f"<{len(NAME)} characters>"
    for kind, value in (("address", ADDRESS), ("home_path", SLASH + NAME), ("document_property", NAME)):
        assert NAME not in scan.masked(kind, value.encode())


# ------------------------------------------------------------------------ containers


def _gzip(content: bytes, *, name: bytes = b"", comment: bytes = b"", extra: bytes = b"") -> bytes:
    """A gzip member written by hand, so that every header field can be set."""
    flags = (0x04 if extra else 0) | (0x08 if name else 0) | (0x10 if comment else 0)
    header = b"\x1f\x8b\x08" + bytes([flags]) + b"\x00" * 4 + b"\x00\x03"
    if extra:
        header += len(extra).to_bytes(2, "little") + extra
    for field in (name, comment):
        if field:
            header += field + b"\x00"
    compressor = zlib.compressobj(9, zlib.DEFLATED, -15)
    body = compressor.compress(content) + compressor.flush()
    trailer = (zlib.crc32(content) & 0xFFFFFFFF).to_bytes(4, "little") + (len(content) % 2**32).to_bytes(4, "little")
    return header + body + trailer


def _core(creator: str = NAME, *, element: str = "dc:creator") -> str:
    return (f"<cp:coreProperties><{element}>{creator}</{element.split()[0]}>"
            f"<cp:lastModifiedBy>{creator}</cp:lastModifiedBy></cp:coreProperties>")


def _workbook(path: Path, *, core: str | None = None, text: bytes = TEXT, **parts: str) -> None:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("docProps/core.xml", _core() if core is None else core)
        archive.writestr("xl/workbook.xml", text)
        archive.writestr("xl/styles.xml", "<styles/>")
        for name, content in parts.items():
            archive.writestr(name.replace("__", "/"), content)


def test_the_parts_of_a_zip_container_are_read(tmp_path: Path) -> None:
    _workbook(tmp_path / "w.xlsx")
    result = scan.scan_member(tmp_path / "w.xlsx")
    assert result["kind"] == "zip" and result["parts"] == {"zip": 3, "gzip": 0}
    assert result["read_whole"] is True
    assert scan.counts(result["hits"]) == {
        "docProps/core.xml": {"document_property": {"count": 2, "distinct": 1}},
        "xl/workbook.xml": {"address": {"count": 1, "distinct": 1},
                            "home_path": {"count": 4, "distinct": 4}},
    }


def test_a_home_path_elsewhere_in_the_properties_part_is_found(tmp_path: Path) -> None:
    core = f"<cp:coreProperties><dc:description>{SLASH}{NAME}/x</dc:description></cp:coreProperties>"
    _workbook(tmp_path / "w.xlsx", core=core, text=b"nothing")
    assert scan.counts(scan.scan_member(tmp_path / "w.xlsx")["hits"]) == {
        "docProps/core.xml": {"home_path": {"count": 1, "distinct": 1}}}


@pytest.mark.parametrize("part, content", [
    ("docProps/core.xml", _core(element='dc:creator xml:lang="en"')),
    ("docProps/core.xml", _core(element="x:creator")),
    ("package/services/metadata/core-properties/abc.psmdcp", _core()),
    ("docProps/Core.xml", _core()),
    ("docProps/app.xml", f"<Properties><Company>{NAME}</Company><Manager>{NAME}</Manager></Properties>"),
    ("xl/comments1.xml", f"<comments><authors><author>{NAME}</author></authors></comments>"),
    ("xl/workbook2.xml", f'<workbook><fileSharing userName="{NAME}"/></workbook>'),
    ("meta.xml", f"<office:meta><meta:initial-creator>{NAME}</meta:initial-creator></office:meta>"),
])
def test_author_fields_in_their_other_forms_are_found(tmp_path: Path, part: str, content: str) -> None:
    """#1827, m4."""
    with zipfile.ZipFile(tmp_path / "w.xlsx", "w") as archive:
        archive.writestr(part, content)
    hits = scan.counts(scan.scan_member(tmp_path / "w.xlsx")["hits"])
    assert hits[part]["document_property"]["count"] >= 1
    assert hits[part]["document_property"]["distinct"] == 1


def test_author_fields_of_a_utf16_part_are_found(tmp_path: Path) -> None:
    with zipfile.ZipFile(tmp_path / "w.xlsx", "w") as archive:
        archive.writestr("docProps/core.xml", _core().encode("utf-16"))
    hits = scan.counts(scan.scan_member(tmp_path / "w.xlsx")["hits"])
    assert hits == {"docProps/core.xml": {"document_property": {"count": 2, "distinct": 1}}}


@pytest.mark.parametrize("creator, counted, tallied", [
    (" ", 0, 0),
    ("[" + "redacted-author" + "]", 0, 2),
    ("[" + NAME + "]", 2, 0),                                # bracketed is not redacted
])
def test_empty_and_redacted_author_fields(tmp_path: Path, creator: str, counted: int, tallied: int) -> None:
    _workbook(tmp_path / "w.xlsx", core=_core(creator), text=b"nothing")
    result = scan.scan_member(tmp_path / "w.xlsx")
    hits = scan.counts(result["hits"]).get("docProps/core.xml", {})
    assert hits.get("document_property", {}).get("count", 0) == counted
    assert result["not_counted"].get("docProps/core.xml", {}).get("redacted_property", 0) == tallied


def test_part_names_comments_and_extra_fields_are_read(tmp_path: Path) -> None:
    payload = f"{HOME}{NAME}".encode()
    with zipfile.ZipFile(tmp_path / "a.zip", "w") as archive:
        archive.comment = f"archive by {ADDRESS}".encode()
        archive.writestr("readme.txt", "x")                  # a name with an extension first (M1)
        info = zipfile.ZipInfo("data.bin")
        info.comment = f"from {SLASH}{NAME}/data".encode()
        info.extra = struct.pack("<HH", 0xCAFE, len(payload)) + payload
        archive.writestr(info, "y")
        archive.writestr(f"{SLASH}{NAME}/notes.txt", "z")
    result = scan.scan_member(tmp_path / "a.zip")
    hits = scan.counts(result["hits"])
    assert hits == {"(part names and comments)": {"address": {"count": 1, "distinct": 1},
                                                  "home_path": {"count": 3, "distinct": 2}}}
    assert result["read_whole"] is True  # the part name and the entry comment hold the same path


def test_a_part_whose_name_holds_a_match_is_shown_by_its_number(tmp_path: Path) -> None:
    with zipfile.ZipFile(tmp_path / "a.zip", "w") as archive:
        archive.writestr("first.txt", "x")
        archive.writestr(f"{SLASH}{NAME}/notes.txt", f"mail {ADDRESS}")
    hits = scan.counts(scan.scan_member(tmp_path / "a.zip")["hits"])
    assert hits["(part 2)"] == {"address": {"count": 1, "distinct": 1}}
    assert not any(NAME in label for label in hits)


def test_a_container_is_read_by_part_and_its_compressed_bytes_are_not_searched(tmp_path: Path) -> None:
    """A stored part's text is also in the raw bytes; it is reported once, under the part."""
    with zipfile.ZipFile(tmp_path / "a.npz", "w", zipfile.ZIP_STORED) as archive:
        archive.writestr("x.npy", f"value: {ADDRESS} ")
    result = scan.scan_member(tmp_path / "a.npz")
    assert scan.counts(result["hits"]) == {"x.npy": {"address": {"count": 1, "distinct": 1}}}
    assert result["read"]["plain"] == 0 and result["size"] == (tmp_path / "a.npz").stat().st_size


def test_a_text_file_with_a_zip_appended_is_read_as_text(tmp_path: Path) -> None:
    """#1827, m3: a container is recognised by its first bytes."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("x.txt", "nothing")
    (tmp_path / "notes.txt").write_bytes(TEXT + b"\n" + buffer.getvalue())
    result = scan.scan_member(tmp_path / "notes.txt")
    assert result["kind"] == "plain"
    assert scan.counts(result["hits"])[""]["home_path"]["count"] == 4


@pytest.mark.parametrize("suffix", [".tsv.gz", ".bgz", ".GZ", ".tgz", ""])
def test_gzip_content_and_header_are_read_whatever_the_suffix(tmp_path: Path, suffix: str) -> None:
    target = tmp_path / f"t{suffix}"
    target.write_bytes(_gzip(b"id\tvalue\n" * 2000 + TEXT, name=f"{NAME}.tsv".encode(),
                             comment=f"by {ADDRESS}".encode(), extra=f"{HOME}{NAME}".encode()))
    result = scan.scan_member(target)
    assert result["kind"] == "gzip" and result["parts"] == {"zip": 0, "gzip": 1}
    assert result["read"]["gzip"] == 9 * 2000 + len(TEXT) and result["read_whole"] is True
    assert scan.counts(result["hits"]) == {
        "(gzip header)": {"address": {"count": 1, "distinct": 1}, "home_path": {"count": 1, "distinct": 1}},
        "(gzip content)": {"address": {"count": 1, "distinct": 1}, "home_path": {"count": 4, "distinct": 4}}}


def test_a_gzip_header_with_only_a_name_after_an_extra_field_is_parsed(tmp_path: Path) -> None:
    (tmp_path / "t.gz").write_bytes(_gzip(b"x", name=f"by {ADDRESS}".encode(), extra=b"\x01\x02\x03\x04"))
    assert scan.counts(scan.scan_member(tmp_path / "t.gz")["hits"]) == {
        "(gzip header)": {"address": {"count": 1, "distinct": 1}}}


BIG = 5 * 1024 * 1024 + 17


@pytest.mark.parametrize("kind", ["plain", "zip", "gzip"])
def test_a_large_member_is_read_to_its_end(tmp_path: Path, kind: str) -> None:
    """#1827, M4: a hit at the end of a member larger than a chunk is found."""
    content = b"." * BIG + TEXT
    target = tmp_path / f"m.{kind}"
    if kind == "plain":
        target.write_bytes(content)
    elif kind == "zip":
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("big.txt", content)
    else:
        target.write_bytes(_gzip(content))
    result = scan.scan_member(target)
    part = {"plain": "", "zip": "big.txt", "gzip": "(gzip content)"}[kind]
    assert scan.counts(result["hits"])[part]["home_path"]["count"] == 4
    assert result["read_whole"] is True
    assert sum(result["read"][key] for key in ("plain", "zip", "gzip")) == len(content)


def test_a_multi_member_gzip_is_not_read_whole_by_its_trailer(tmp_path: Path) -> None:
    """The trailer gives the last member's size only, so the equality fails: not clear."""
    (tmp_path / "t.gz").write_bytes(_gzip(b"first " * 100) + _gzip(b"second"))
    result = scan.scan_member(tmp_path / "t.gz")
    assert result["read"]["gzip"] == 606 and result["read_whole"] is False


# ----------------------------------------------------------------------- whole stage


def _stage(tmp_path: Path, members: dict[str, bytes], *, listed: dict[str, int] | None = None,
           total: int | None = None, bound: bool = True) -> tuple[Path, Path]:
    stage = tmp_path / "stage"
    for path, data in members.items():
        target = stage / "repository_files" / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    sizes = listed if listed is not None else {path: len(data) for path, data in members.items()}
    candidate = tmp_path / "candidate.json"
    candidate.write_text(json.dumps({
        "candidate_id": "mga-test",
        "payload_items": [{"repository_path": p, "size_bytes": n} for p, n in sizes.items()],
        "totals": {"uncompressed_size_bytes": sum(sizes.values()) if total is None else total}}))
    digest = hashlib.sha256(candidate.read_bytes()).hexdigest() if bound else "0" * 64
    (stage / ".deposit-binding.json").write_text(json.dumps({"binding": {"candidate_sha256": digest}}))
    return stage, candidate


def _run(tmp_path: Path, stage: Path, candidate: Path, capsys: pytest.CaptureFixture[str],
         reviewed: dict | None = None, *extra: str) -> tuple[int, dict, str]:
    argv = ["--stage", str(stage), "--candidate", str(candidate), *extra]
    if reviewed is not None:
        (tmp_path / "reviewed.json").write_text(json.dumps(reviewed))
        argv += ["--expect", str(tmp_path / "reviewed.json")]
    code = scan.main(argv)
    out = capsys.readouterr()
    return code, json.loads(out.out), out.out + out.err


MEMBERS = {"data/clean.tsv": b"a\tb\n1\t2\n", "outputs/log.txt": TEXT + DROPS}


def _reviewed(**changes: object) -> dict:
    reviewed: dict = {
        "candidate_id": "mga-test", "members_scanned": 2,
        "hits": {"outputs/log.txt": {"": {
            "address": {"count": 1, "distinct": 1, "note": "synthetic"},
            "home_path": {"count": 4, "distinct": 4, "note": "synthetic"}}}},
        "not_counted": {"outputs/log.txt": {"": {
            "placeholder": {"count": 1, "note": "synthetic"},
            "web_address": {"count": 1, "note": "synthetic"}}}},
    }
    reviewed.update(changes)
    return reviewed


def test_a_stage_that_equals_the_reviewed_list_is_clear(tmp_path: Path, capsys) -> None:
    stage, candidate = _stage(tmp_path, MEMBERS)
    code, report, text = _run(tmp_path, stage, candidate, capsys, _reviewed())
    assert code == 0 and report["clear"] is True and report["differences"] == []
    assert report["members"] == 2 and report["members_and_sizes_equal_candidate"] is True
    assert report["every_member_read_whole"] is True and report["errors"] == {}
    assert report["member_bytes"] == report["plain_bytes_read"] == sum(len(d) for d in MEMBERS.values())
    assert report["not_counted"] == {"outputs/log.txt": {"": {"placeholder": {"count": 1},
                                                             "web_address": {"count": 1}}}}
    assert report["stage"] == f"{tmp_path.name}/stage" and report["compared_with"] == "reviewed.json"
    assert NAME not in text and str(Path.home()) not in report["stage"]


def test_without_a_reviewed_list_anything_found_or_left_out_is_not_clear(tmp_path: Path, capsys) -> None:
    stage, candidate = _stage(tmp_path, MEMBERS)
    code, report, text = _run(tmp_path, stage, candidate, capsys)
    assert code == 1 and report["clear"] is False and len(report["differences"]) == 4
    assert NAME not in text


@pytest.mark.parametrize("change", ["hit_count", "missing_kind", "stale_entry", "drop_count",
                                    "drop_missing", "other_candidate", "member_count"])
def test_a_reviewed_list_that_differs_is_not_clear(tmp_path: Path, capsys, change: str) -> None:
    stage, candidate = _stage(tmp_path, MEMBERS)
    reviewed = _reviewed()
    log = "outputs/log.txt"
    if change == "hit_count":
        reviewed["hits"][log][""]["home_path"]["count"] = 3
    elif change == "missing_kind":
        del reviewed["hits"][log][""]["address"]
    elif change == "stale_entry":
        reviewed["hits"]["data/clean.tsv"] = {"": {"address": {"count": 1, "distinct": 1}}}
    elif change == "drop_count":
        reviewed["not_counted"][log][""]["placeholder"]["count"] = 2
    elif change == "drop_missing":
        del reviewed["not_counted"]
    elif change == "other_candidate":
        reviewed["candidate_id"] = "mga-other"
    else:
        reviewed["members_scanned"] = 999
    code, report, _ = _run(tmp_path, stage, candidate, capsys, reviewed)
    assert code == 1 and report["clear"] is False
    assert len(report["differences"]) == (2 if change == "drop_missing" else 1)


@pytest.mark.parametrize("fault", ["unbound", "member_not_staged", "extra_file", "size_differs",
                                   "sizes_swapped", "total_differs"])
def test_an_incomplete_or_unbound_stage_is_not_clear(tmp_path: Path, capsys, fault: str) -> None:
    listed = {path: len(data) for path, data in MEMBERS.items()}
    members = dict(MEMBERS)
    total = None
    if fault == "member_not_staged":
        listed["data/absent.tsv"] = 4
    elif fault == "extra_file":
        members["data/unlisted.tsv"] = b"x"
    elif fault == "size_differs":
        listed["data/clean.tsv"] += 1
    elif fault == "sizes_swapped":                           # the sum stays equal (#1827, M4)
        listed["data/clean.tsv"] += 1
        listed["outputs/log.txt"] -= 1
    elif fault == "total_differs":
        total = sum(listed.values()) + 1
    stage, candidate = _stage(tmp_path, members, listed=listed, total=total, bound=fault != "unbound")
    reviewed = _reviewed(members_scanned=len(members))
    code, report, _ = _run(tmp_path, stage, candidate, capsys, reviewed)
    assert code == 1 and report["clear"] is False
    assert report["bound_to_candidate"] is (fault != "unbound")
    assert report["members_and_sizes_equal_candidate"] is (fault == "unbound")


@pytest.mark.parametrize("damage", ["truncated_gzip", "bad_crc_zip", "not_gzip_after_magic"])
def test_an_unreadable_member_is_reported_by_type_and_is_not_clear(tmp_path: Path, capsys, damage: str) -> None:
    """#1827, m6: the report is written; no part name or message is printed."""
    if damage == "truncated_gzip":
        data = _gzip(TEXT * 50)[:-30]
    elif damage == "not_gzip_after_magic":
        data = b"\x1f\x8b" + b"\x00" * 40
    else:
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_STORED) as archive:
            archive.writestr(f"{NAME}/part.txt", b"Q" * 64)
        data = buffer.getvalue().replace(b"Q" * 64, b"Q" * 63 + b"R", 1)
    members = {**MEMBERS, "data/damaged.bin": data}
    stage, candidate = _stage(tmp_path, members)
    code, report, text = _run(tmp_path, stage, candidate, capsys, _reviewed(members_scanned=3))
    assert code == 1 and report["clear"] is False and report["every_member_read_whole"] is False
    assert list(report["errors"]) == ["data/damaged.bin"]
    assert report["errors"]["data/damaged.bin"] in {"EOFError", "BadGzipFile", "BadZipFile", "error"}
    assert NAME not in text


def test_a_member_not_read_whole_is_not_clear(tmp_path: Path, capsys) -> None:
    """A member that reads without error but not to its stated size stops the check."""
    members = {**MEMBERS, "data/two_members.gz": _gzip(b"first " * 100) + _gzip(b"second")}
    stage, candidate = _stage(tmp_path, members)
    code, report, _ = _run(tmp_path, stage, candidate, capsys, _reviewed(members_scanned=3))
    assert code == 1 and report["clear"] is False and report["errors"] == {}
    assert report["members_not_read_whole"] == ["data/two_members.gz"]
    assert report["every_member_read_whole"] is False and report["differences"] == []


def test_show_masked_prints_shapes_on_standard_error_only(tmp_path: Path, capsys) -> None:
    stage, candidate = _stage(tmp_path, MEMBERS)
    scan.main(["--stage", str(stage), "--candidate", str(candidate), "--show-masked"])
    out = capsys.readouterr()
    assert f"characters>{AT}example.org" in out.err and "characters>" not in out.out
    assert NAME not in out.out + out.err


# ------------------------------------------------------------------- tracked records


# The lists of superseded candidates' stages leave the public tree with their candidates: the
# 2026-11-26 one (owner decision of 2026-12-01), the 2026-12-01 one (owner decision of
# 2026-12-02, #1713, #1875), the 2026-12-02 one, the 2026-12-04 one, the 2026-12-21 one and the
# 2026-12-22 one (#1713). The list of the current candidate's stage ships.
EARLIER_LIST = "provenance/deposit/private_strings_stage_mentions_20261128.json"
LIST_20261201 = "provenance/deposit/private_strings_stage_mentions_20261201.json"
LIST_20261202 = "provenance/deposit/private_strings_stage_mentions_20261202.json"
LIST_20261204 = "provenance/deposit/private_strings_stage_mentions_20261204.json"
LIST_20261221 = "provenance/deposit/private_strings_stage_mentions_20261221.json"
LIST_20261222 = "provenance/deposit/private_strings_stage_mentions_20261222.json"
LIST_20261223 = "provenance/deposit/private_strings_stage_mentions_20261223.json"


@pytest.mark.parametrize(("path", "candidate_id", "members"), [
    pytest.param(EARLIER_LIST, "mga-deposit-2026-11-26", 75, marks=unless_shipped(EARLIER_LIST)),
    pytest.param(LIST_20261201, "mga-deposit-2026-12-01", 96, marks=unless_shipped(LIST_20261201)),
    pytest.param(LIST_20261202, "mga-deposit-2026-12-02", 96, marks=unless_shipped(LIST_20261202)),
    pytest.param(LIST_20261204, "mga-deposit-2026-12-04", 98, marks=unless_shipped(LIST_20261204)),
    pytest.param(LIST_20261221, "mga-deposit-2026-12-21", 99, marks=unless_shipped(LIST_20261221)),
    pytest.param(LIST_20261222, "mga-deposit-2026-12-22", 96, marks=unless_shipped(LIST_20261222)),
    pytest.param(LIST_20261223, "mga-deposit-2026-12-23", 96, marks=unless_shipped(LIST_20261223)),
    ("provenance/deposit/private_strings_stage_mentions_20261224.json", "mga-deposit-2026-12-24", 97),
])
def test_the_tracked_reviewed_list_is_complete_and_holds_no_matched_text(
        path: str, candidate_id: str, members: int) -> None:
    reviewed = json.loads((REPO_ROOT / path).read_text())
    assert reviewed["candidate_id"] == candidate_id and reviewed["members_scanned"] == members
    entries = [(group, kind, entry) for group in ("hits", "not_counted")
               for parts in reviewed[group].values() for kinds in parts.values()
               for kind, entry in kinds.items()]
    assert entries
    for group, kind, entry in entries:
        allowed = ({"home_path", "address", "document_property"} if group == "hits"
                   else {"placeholder", "web_address", "unreadable_context", "redacted_property"})
        assert kind in allowed
        assert entry["count"] >= entry.get("distinct", 1) >= 1
        assert len(entry["note"]) > 20
    assert scan.scan_stream(io.BytesIO(json.dumps(reviewed).encode()))[:2] == ({}, {})


@pytest.mark.parametrize("path", [
    "scripts/adhoc/scan_stage_members_for_private_strings_20261128.py",
    "tests/test_scripts/test_scan_stage_members_for_private_strings_20261128.py",
])
def test_the_scanner_and_its_tests_hold_no_string_the_scan_reports(path: str) -> None:
    """#1827, n1: the tracked files of this check add nothing to what it finds."""
    found, dropped, _ = scan.scan_stream(io.BytesIO((REPO_ROOT / path).read_bytes()))
    assert found == {}, {kind: len(values) for kind, values in found.items()}
