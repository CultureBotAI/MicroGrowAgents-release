#!/usr/bin/env python3
"""Scan every member of a deposit stage for home paths, addresses and author properties.

Purpose: the follow-up of #1817. A carried-over deposit member holds a home path with a
    person's user name, and no scan of a candidate looked for such strings: the selection
    scan reads only the files a candidate adds, and the stage scans search for ART
    identities. This script reads every staged member, whatever its size. A plain file is
    read whole. Of a gzip member it reads the decompressed content and the file name,
    comment and extra field of its header; of a zip container (.xlsx, .npz) every part,
    the part names and the comments and extra fields of the entries. A container is
    recognised by its first bytes, not by its suffix. The compressed bytes themselves are
    not searched: they are noise. It counts three kinds of string:
      home_path          a user's folder under /Users/, /home/, /homes/ or a cluster
                         scratch root, in any letter case; the dashed form of a session
                         folder name; the Windows forms; and the same paths written in
                         UTF-16 or UTF-32
      address            a string with the shape of an e-mail address
      document_property  a non-empty author field of an Office container: creator,
                         last-modified-by, company, manager, a comment's author, a
                         sharing user name
    Some matches are not counted, each by a named rule, and every one is tallied:
      placeholder         the name is the placeholder the release writes (#1732), as
                          text writes it or as an XML attribute must (#1862)
      web_address         the path is part of an http, https or ftp address
      unreadable_context  an address-shaped run of bytes outside readable text (see
                          CONTEXT below): arrays and images hold such runs by chance
      redacted_property   an author field that holds a redaction placeholder
    Both the hits and the tallies of what was not counted are compared with a reviewed
    list. Matched text is never written: the report gives member paths, part names,
    kinds, rules, counts and distinct counts. A part whose own name holds a match is
    shown by its number.
    A member counts as read only if the bytes read equal its size (plain), the size each
    entry states (zip) or the size in the trailer (gzip, modulo 2**32). A member that
    cannot be read is reported by the type of the error, and the result is not clear.
Not seen: text inside compressed streams of a PDF or an image; an address in UTF-16 or
    UTF-32, or escaped (percent, backslash-u, HTML entities); a user at a host with no
    top-level domain; a home path under another root (a mounted volume, /root, a tilde
    form) or with a name that starts with a dot; names that are not in a path, an address
    or an author field (custom document properties, binary printer settings, name fields
    of a manifest); author fields of an XML part above 16 MiB; the headers of later
    members of a multi-member gzip; data before the start of a zip (a self-extracting
    archive is read as plain bytes); containers inside containers (a tar inside a gzip
    is read as one stream of bytes).
Inputs:  --stage, a stage directory (it holds repository_files/ and .deposit-binding.json);
    --candidate, the candidate the stage is bound to; --expect, the reviewed list
    (optional: without it the report is printed and the exit is 1 if anything was found
    or not counted); --show-masked prints, on standard error only, a masked form of each
    distinct match for the reviewer (an address as its length and the last two labels of
    its domain; a name as its length).
Output:  JSON on stdout: stage (its last two path components), candidate_id,
    candidate_sha256, bound_to_candidate, members, member_bytes,
    members_and_sizes_equal_candidate, every_member_read_whole, plain_bytes_read,
    content_bytes_read, gzip_members, zip_parts, hits {member: {part: {kind: {count,
    distinct}}}}, not_counted {member: {part: {rule: {count}}}}, errors {member: error
    type}, differences, clear. One progress line per member on standard error. Exit 1
    unless clear.
Serves:  #1817 (deposit #1411); review #1827. Date: 2026-11-28.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import sys
from typing import Any, Iterator, Protocol
import zipfile
import zlib


class Readable(Protocol):
    """Anything that gives bytes in pieces: a file, a zip part, gzip content."""

    def read(self, size: int = -1, /) -> bytes: ...


#: What the release writes in place of a user name in a home path (#1732).
USER_PLACEHOLDER = b"<user>"
#: The same placeholder in each spelling it can have: XML escapes it in an attribute (#1862).
USER_PLACEHOLDERS = (USER_PLACEHOLDER, b"&lt;user&gt;")
CHUNK = 4 * 1024 * 1024
#: Bytes kept on each side of a literal anchor; a match longer than this is cut short.
LEFT, RIGHT = 128, 512
#: An address counts only in readable text: of the CONTEXT bytes on each side of it, at
#: least READABLE must be printable ASCII, white space or NUL (fixed-width text fields are
#: padded with NUL). What fails is tallied under ``unreadable_context``, so it is reviewed
#: and not lost.
CONTEXT, READABLE = 24, 0.75
_PRINTABLE = frozenset(range(0x20, 0x7F)) | {0x00, 0x09, 0x0A, 0x0D}
#: XML parts up to this size are read whole, for the author fields and for UTF-16 text.
WHOLE_PART = 16 * 1024 * 1024

# ``\Z``, not ``$``: ``$`` also matches before a final line break, which would join a
# word at a line end to what the next line starts with (#1827, M1).
_LOCAL = re.compile(rb"[A-Za-z0-9][A-Za-z0-9._%+-]*\Z")
_DOMAIN = re.compile(rb"[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
#: A name starts with a letter, a digit or an underscore: "/home/." in prose is no path.
_NAME = re.compile(rb"[A-Za-z0-9_][A-Za-z0-9._-]*")
_DASHED_NAME = re.compile(rb"[A-Za-z0-9_][A-Za-z0-9._]*(?=[-/\"'\s),:;\]]|\Z)")
_WINDOWS_NAME = re.compile(rb"\\?([^\\/:*?\"<>|\r\n\s]{1,64})")
#: The token a path belongs to starts after white space or a quote; only a token that
#: starts with one of these schemes is a web address (#1827, M2).
_WEB_TOKEN = re.compile(rb"(?:https?|ftp)://[^\s\"'<>()\[\]]*\Z", re.IGNORECASE)

#: Literal anchors: every match contains one, so only their neighbourhoods are read.
#: Paths are compared without letter case (macOS and Windows paths ignore it); the dashed
#: session-folder form keeps it, because "-users-" is common in prose and identifiers.
SLASH_ROOTS = (b"/users/", b"/home/", b"/homes/", b"/pscratch/sd/")
DASHED_ROOTS = (b"-Users-", b"-home-")
CASED = frozenset(DASHED_ROOTS)
WINDOWS_ROOTS = (b"\\users\\", b"\\documents and settings\\")
#: The slash and Windows roots written wide: (bytes per character, anchor).
WIDE_ROOTS = tuple(
    (width, root.decode("ascii").encode(codec))
    for root in (b"/users/", b"/home/", b"\\users\\")
    for width, codec in ((2, "utf-16-le"), (4, "utf-32-le"))
)
ANCHORS = (b"@", *SLASH_ROOTS, *DASHED_ROOTS, *WINDOWS_ROOTS, *(anchor for _, anchor in WIDE_ROOTS))
_WIDE = {anchor: width for width, anchor in WIDE_ROOTS}

#: Author fields of Office containers: elements (any prefix, attributes allowed) and one
#: attribute. Read in every XML part, so a core-properties part under any name is seen.
_PROPERTY = re.compile(
    rb"<(?:[A-Za-z0-9]+:)?(?:initial-creator|creator|lastModifiedBy|Company|Manager|author)(?:\s[^>]*)?>([^<]+)</"
    rb"|\buserName=\"([^\"]+)\""
)
#: What a redacted view carries in place of a value (src/microgrowagents/utils/frozen_distribution.py).
_REDACTED = re.compile(rb"\[redacted-[a-z0-9-]+\]")
_XML_PART = re.compile(r"\.(?:xml|psmdcp|rels|vml)$", re.IGNORECASE)

HIT, DROP = "hit", "not counted"
#: What reading a damaged, encrypted or unsupported container raises. Such a member is
#: reported by the error's type and the result is not clear; it is never skipped. Any
#: other exception is a fault of this script and stops it.
UNREADABLE = (OSError, EOFError, zipfile.BadZipFile, zlib.error, RuntimeError, NotImplementedError)


def _wide_name(buffer: bytes, at: int, width: int) -> bytes:
    """The ASCII name that follows a wide anchor, as plain bytes."""
    out = bytearray()
    pad = b"\x00" * (width - 1)
    while at + width <= len(buffer) and len(out) < 128:
        unit = buffer[at:at + width]
        if unit[1:] != pad or not (chr(unit[0]).isalnum() or unit[:1] in b"._-<>"):
            break
        out.append(unit[0])
        at += width
    return bytes(out)


def _decide(buffer: bytes, anchor: bytes, index: int) -> tuple[str, str, bytes] | None:
    """What stands at one anchor position: a hit, a match a rule leaves out, or nothing.

    Returns ``(HIT, kind, text)``, ``(DROP, rule, b"")`` or ``None``.
    """
    after = index + len(anchor)
    if anchor == b"@":
        local = _LOCAL.search(buffer, max(0, index - LEFT), index)
        domain = _DOMAIN.match(buffer, after, after + RIGHT)
        if not (local and domain):
            return None
        around = buffer[max(0, local.start() - CONTEXT):local.start()] + buffer[domain.end():domain.end() + CONTEXT]
        if around and sum(byte in _PRINTABLE for byte in around) < READABLE * len(around):
            return DROP, "unreadable_context", b""
        return HIT, "address", local.group() + b"@" + domain.group()
    width = _WIDE.get(anchor, 1)
    # The anchor as the text spells it (its letter case), one byte per character.
    shown = buffer[index:after][::width]
    if width > 1:
        raw = _wide_name(buffer, after, width)
        found = _NAME.match(raw)
        name = USER_PLACEHOLDER if raw.startswith(USER_PLACEHOLDERS) else (found.group() if found else b"")
    elif anchor in WINDOWS_ROOTS:
        start = after + 1 if buffer[after:after + 1] == b"\\" else after
        windows = _WINDOWS_NAME.match(buffer, after, after + RIGHT)
        name = USER_PLACEHOLDER if buffer.startswith(USER_PLACEHOLDERS, start) else (windows.group(1) if windows else b"")
    else:
        pattern = _NAME if anchor in SLASH_ROOTS else _DASHED_NAME
        found = pattern.match(buffer, after, after + RIGHT)
        name = USER_PLACEHOLDER if buffer.startswith(USER_PLACEHOLDERS, after) else (found.group() if found else b"")
    if not name:
        return None
    if name == USER_PLACEHOLDER:
        return DROP, "placeholder", b""
    if anchor in SLASH_ROOTS and _WEB_TOKEN.search(buffer, max(0, index - LEFT), index):
        return DROP, "web_address", b""
    return HIT, "home_path", shown + name


def scan_stream(stream: Readable, chunk: int = CHUNK) -> tuple[dict[str, list[bytes]], dict[str, int], int]:
    """Every match in a byte stream by kind, what the rules left out, and the bytes read.

    The stream is read in chunks. An anchor in the last ``RIGHT`` bytes of what has been
    read waits for the next chunk, and ``LEFT`` bytes before it are kept, so a match that
    straddles two chunks is found whole and once.
    """
    found: dict[str, list[bytes]] = {}
    dropped: dict[str, int] = {}
    buffer, decided, total = b"", 0, 0
    while True:
        data = stream.read(chunk)
        last = not data
        total += len(data)
        buffer += data
        lowered = buffer.lower()
        limit = len(buffer) if last else max(decided, len(buffer) - RIGHT)
        for anchor in ANCHORS:
            haystack = buffer if anchor in CASED else lowered
            index = haystack.find(anchor, decided)
            while index != -1 and index < limit:
                verdict = _decide(buffer, anchor, index)
                if verdict and verdict[0] == HIT:
                    found.setdefault(verdict[1], []).append(verdict[2])
                elif verdict:
                    dropped[verdict[1]] = dropped.get(verdict[1], 0) + 1
                index = haystack.find(anchor, index + 1)
        if last:
            return found, dropped, total
        keep = max(0, limit - LEFT)
        buffer, decided = buffer[keep:], limit - keep


def author_fields(data: bytes) -> tuple[list[bytes], int]:
    """The non-empty author fields of an XML part, and how many hold a redaction placeholder."""
    values = [(a or b).strip() for a, b in _PROPERTY.findall(data)]
    kept = [value for value in values if value and not _REDACTED.fullmatch(value)]
    return kept, sum(1 for value in values if value and _REDACTED.fullmatch(value))


def _utf8(data: bytes) -> bytes:
    """An XML part's bytes as UTF-8, whatever its byte-order mark says."""
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", "replace").encode("utf-8")
    return data


def gzip_header_pieces(path: Path) -> list[bytes]:
    """The extra field, the file name and the comment of a gzip header, those present."""
    with path.open("rb") as raw:
        head = raw.read(128 * 1024)
    if len(head) < 10 or head[:2] != b"\x1f\x8b":
        return []
    flags, at, out = head[3], 10, []
    if flags & 0x04 and at + 2 <= len(head):  # FEXTRA
        size = int.from_bytes(head[at:at + 2], "little")
        out.append(head[at + 2:at + 2 + size])
        at += 2 + size
    for flag in (0x08, 0x10):  # FNAME, FCOMMENT: zero-terminated
        if flags & flag:
            end = head.find(b"\x00", at)
            if end == -1:
                break
            out.append(head[at:end])
            at = end + 1
    return [piece for piece in out if piece]


def container_kind(path: Path) -> str:
    """``zip``, ``gzip`` or ``plain``, by the member's first bytes."""
    with path.open("rb") as raw:
        head = raw.read(4)
    if head[:2] == b"\x1f\x8b":
        return "gzip"
    if head[:2] == b"PK" and zipfile.is_zipfile(path):
        return "zip"
    return "plain"


def _label(number: int, name: str) -> str:
    """A part's name, or its number if the name itself holds a match."""
    found, dropped, _ = scan_stream(io.BytesIO(name.encode("utf-8", "replace")))
    return f"(part {number})" if found or dropped else name


def _streams(path: Path, kind: str) -> Iterator[tuple[str, Readable, str, int | None]]:
    """The byte streams of a member: (label, stream, what it is, the size it should have)."""
    if kind == "zip":
        with zipfile.ZipFile(path) as archive:
            infos = archive.infolist()
            # Each name, comment and extra field is read as a piece of its own, so that no
            # match runs from one into the next and binary fields are no context (#1827, M1).
            pieces = [piece for info in infos
                      for piece in (info.filename.encode("utf-8", "replace"), info.comment, info.extra)]
            for piece in [*pieces, archive.comment]:
                if piece:
                    yield "(part names and comments)", io.BytesIO(piece), "names", None
            for number, info in enumerate(infos, 1):
                if not info.is_dir():
                    with archive.open(info) as part:
                        yield _label(number, info.filename), part, "zip:" + info.filename, info.file_size
    elif kind == "gzip":
        for piece in gzip_header_pieces(path):
            yield "(gzip header)", io.BytesIO(piece), "names", None
        with path.open("rb") as raw:
            raw.seek(-4, io.SEEK_END)
            stated = int.from_bytes(raw.read(4), "little")
        with gzip.open(path, "rb") as content:
            yield "(gzip content)", content, "gzip", stated
    else:
        with path.open("rb") as raw:
            yield "", raw, "plain", path.stat().st_size


def scan_member(path: Path, chunk: int = CHUNK) -> dict[str, Any]:
    """One member: matches and what was left out, by part; what was read; whether whole."""
    kind = container_kind(path)
    hits: dict[str, dict[str, list[bytes]]] = {}
    left_out: dict[str, dict[str, int]] = {}
    read = {"plain": 0, "zip": 0, "gzip": 0, "names": 0}
    parts = {"zip": 0, "gzip": 0}
    whole = True
    for label, stream, what, expected in _streams(path, kind):
        group = what.split(":", 1)[0]
        if group in parts:
            parts[group] += 1
        if group == "zip" and _XML_PART.search(what) and (expected or 0) <= WHOLE_PART:
            data = stream.read()
            size = len(data)
            data = _utf8(data)
            found, dropped, _ = scan_stream(io.BytesIO(data), chunk)
            fields, redacted = author_fields(data)
            if fields:
                found.setdefault("document_property", []).extend(fields)
            if redacted:
                dropped["redacted_property"] = dropped.get("redacted_property", 0) + redacted
        else:
            found, dropped, size = scan_stream(stream, chunk)
        read[group] += size
        if expected is not None:
            whole = whole and (size % 2**32 == expected if group == "gzip" else size == expected)
        # Several pieces can share a label (the names of a zip): they are added up.
        for found_kind, values in found.items():
            hits.setdefault(label, {}).setdefault(found_kind, []).extend(values)
        for rule, number in dropped.items():
            left_out.setdefault(label, {})[rule] = left_out.get(label, {}).get(rule, 0) + number
    return {"kind": kind, "hits": hits, "not_counted": left_out, "read": read, "parts": parts,
            "size": path.stat().st_size, "read_whole": whole}


def counts(hits: dict[str, dict[str, list[bytes]]]) -> dict[str, dict[str, dict[str, int]]]:
    """Counts and distinct counts in place of the matched text."""
    return {part: {kind: {"count": len(values), "distinct": len(set(values))}
                   for kind, values in sorted(kinds.items())}
            for part, kinds in sorted(hits.items())}


def tallies(left_out: dict[str, dict[str, int]]) -> dict[str, dict[str, dict[str, int]]]:
    """What the rules left out, in the shape of ``counts``."""
    return {part: {rule: {"count": number} for rule, number in sorted(rules.items())}
            for part, rules in sorted(left_out.items())}


def masked(kind: str, value: bytes) -> str:
    """A form of a match that shows its shape and not its text."""
    if kind == "address":
        local, _, domain = value.partition(b"@")
        labels = domain.decode("ascii", "replace").split(".")
        return f"<{len(local)} characters>@{'.'.join(labels[-2:])}"
    if kind == "home_path":
        lowered = value.lower()
        for anchor in (*SLASH_ROOTS, *DASHED_ROOTS, *WINDOWS_ROOTS):
            if lowered.startswith(anchor.lower()):
                return f"{value[:len(anchor)].decode('ascii', 'replace')}<{len(value) - len(anchor)} characters>"
    return f"<{len(value)} characters>"


def differences(found: dict[str, Any], expected: dict[str, Any], keys: tuple[str, ...], what: str) -> list[str]:
    """What the scan gave that the reviewed list does not record, and the reverse."""
    out = []
    for member in sorted(set(found) | set(expected)):
        have, want = found.get(member, {}), expected.get(member, {})
        for part in sorted(set(have) | set(want)):
            a, b = have.get(part, {}), want.get(part, {})
            for kind in sorted(set(a) | set(b)):
                x, y = a.get(kind), b.get(kind)
                y = {key: y.get(key) for key in keys} if y else None
                if x != y:
                    out.append(f"{what}: {member} [{part or 'whole file'}] {kind}: found {x}, reviewed {y}")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--stage", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--expect", type=Path)
    parser.add_argument("--show-masked", action="store_true")
    args = parser.parse_args(argv)
    candidate_bytes = args.candidate.read_bytes()
    candidate = json.loads(candidate_bytes)
    digest = hashlib.sha256(candidate_bytes).hexdigest()
    binding = json.loads((args.stage / ".deposit-binding.json").read_text(encoding="utf-8"))
    bound = (binding.get("binding") or {}).get("candidate_sha256") == digest
    root = args.stage / "repository_files"
    listed = {item["repository_path"]: item["size_bytes"] for item in candidate["payload_items"]}
    staged = sorted(str(path.relative_to(root)) for path in root.rglob("*") if path.is_file())
    hits: dict[str, Any] = {}
    left_out: dict[str, Any] = {}
    errors: dict[str, str] = {}
    sizes: dict[str, int] = {}
    not_whole: list[str] = []
    plain_bytes = content_bytes = gzip_members = zip_parts = 0
    for number, member in enumerate(staged, 1):
        try:
            result = scan_member(root / member)
        except UNREADABLE as error:
            # The type only: a message can carry a part name, which is a scanned surface.
            errors[member] = type(error).__name__
            sizes[member] = (root / member).stat().st_size
            print(f"  {number}/{len(staged)} {member}: could not be read", file=sys.stderr, flush=True)
            continue
        sizes[member] = result["size"]
        if not result["read_whole"]:
            not_whole.append(member)
        plain_bytes += result["read"]["plain"]
        content_bytes += result["read"]["zip"] + result["read"]["gzip"]
        gzip_members += result["parts"]["gzip"]
        zip_parts += result["parts"]["zip"]
        if result["hits"]:
            hits[member] = counts(result["hits"])
            if args.show_masked:
                for part, kinds in sorted(result["hits"].items()):
                    for kind, values in sorted(kinds.items()):
                        for value in sorted(set(values)):
                            print(f"    {member} [{part}] {kind}: {masked(kind, value)}", file=sys.stderr)
        if result["not_counted"]:
            left_out[member] = tallies(result["not_counted"])
        print(f"  {number}/{len(staged)} {member}: {'hits' if result['hits'] else 'none'}",
              file=sys.stderr, flush=True)
    equal = sizes == listed and sum(sizes.values()) == candidate["totals"]["uncompressed_size_bytes"]
    reviewed = json.loads(args.expect.read_text(encoding="utf-8")) if args.expect else {}
    differing = differences(hits, reviewed.get("hits", {}), ("count", "distinct"), "hit")
    differing += differences(left_out, reviewed.get("not_counted", {}), ("count",), "not counted")
    if args.expect:
        if reviewed.get("candidate_id") != candidate.get("candidate_id"):
            differing.append("the reviewed list names another candidate")
        if reviewed.get("members_scanned") != len(staged):
            differing.append("the reviewed list gives another number of members")
    clear = bound and equal and not errors and not not_whole and not differing
    json.dump({
        "stage": "/".join(args.stage.resolve().parts[-2:]), "candidate_id": candidate.get("candidate_id"),
        "candidate_sha256": digest, "bound_to_candidate": bound, "members": len(staged),
        "member_bytes": sum(sizes.values()), "members_and_sizes_equal_candidate": equal,
        "every_member_read_whole": not errors and not not_whole, "members_not_read_whole": not_whole,
        "plain_bytes_read": plain_bytes, "content_bytes_read": content_bytes,
        "gzip_members": gzip_members, "zip_parts": zip_parts, "hits": hits, "not_counted": left_out,
        "errors": errors, "compared_with": args.expect.name if args.expect else None,
        "differences": differing, "clear": clear,
    }, sys.stdout, indent=2, sort_keys=True)
    print()
    return 0 if clear else 1


if __name__ == "__main__":
    sys.exit(main())
