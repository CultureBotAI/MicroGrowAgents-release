"""Export a frozen, role-labelled bundle of the two fault-review surveys for an outside read-only review.

Purpose: the owner asked (2026-12-18) for a review of the survey scoring, the comparison of the
copies and the conclusions by an outside model. The reviewer reads files only, so everything it
needs is copied into one folder, with the marks tables named by role instead of by folder.

Inputs: the repository at a commit (tracked files are taken with `git show`), the local folder of
returned-copy tables and keys, the handoff folder, the posted report, a note on agreement, and the
file of names that must not leave the machine (one term per line or the first tab-separated field).
Outputs: OUT/inputs/{repo,local,conclusions}/..., OUT/inputs/manifest.json (sha256 and bytes of each
file) and OUT/inputs/INDEX.txt. Refuses to finish if a file holds a listed name, an email address,
a home path, or a folder's initials, and refuses a listed term it cannot check (one with no part
of two characters or more). Prints counts only, never the matched text.
A listed name can also be an ordinary word. --keep FILE (optional, kept outside the repository)
lists, one per line, a file of the copy, a tab, and an exact string that a person has read in
that file and found to hold the word and not the name; the name check passes over the string in
that file only and prints how many times it did. The string is passed over only where it stands
exactly as listed, in the file as written or (a JSON file) as parsed, and not inside a longer
word; another spelling of it, with an accent, without one or with an escape, is not passed over
(#2301, #2304). Where the file writes \\n, \\t or the like right before the string, the letter
of that escape stands beside it: list the string with the escape before it as well, or the export
stops (#2305). A JSON file that writes the
string with an escape needs two lines: the string as written and as parsed. Refuses a record in
which two copies have the same marks table, since the tables are told apart by their hashes.

Every check reads several forms of a file, and the largest count over them is the file's (#2298):
as written; for a JSON file, as parsed too (every value of a repeated key included); each of these
with the escapes \\uXXXX, \\UXXXXXXXX and \\xNN read as their characters (a run of \\xNN as UTF-8
bytes when it is that), and once more with \\n, \\t and the like read as a space too (#2305: in a
form of its own, so that it only adds what it finds); and each of those in plain letters
(accents and invisible format characters removed, a letter that folds to several written out, a
few Latin letters that Unicode does not take apart replaced, compatibility characters written as
ordinary ones), once with a superscript or a numeric symbol written as letters or digits and once
with it read as a separator (#2302, #2304). A listed name is checked as listed and in plain
letters.
What this does not equate: a letter written as an octal or named escape, an HTML entity, a percent
code or base64; a transliteration ("oe" for an o with two dots); another script; and two unusual
things at once beside the same short name (#2305): an accent together with an invisible character
or a letter-like symbol that joins the name to more letters, or UTF-8 byte escapes with a stray
byte escape against them.

Serves: the review requested after PR #2286 (#2019). Date: 2026-12-18.

Usage: python3 -I export_survey_review_bundle_20261218.py --repo R --commit C --local A \
    --handoffs AW --report F --note F --names F --initials X,Y --out OUT [--keep F]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path
from typing import Any

TRACKED = [
    "provenance/fault_round2/README.md",
    "provenance/fault_round2/faults_v2.json",
    "scripts/fault_round2/fault_outcome_v2.py",
    "scripts/fault_round2/build_review_survey.py",
    "provenance/fault_review/README.md",
    "provenance/fault_review/returned_copies.json",
    "provenance/fault_review/round_one_review_summary.json",
    "provenance/fault_review/round_two_review_summary.json",
    "provenance/fault_review/round_one_survey.receipt.json",
    "provenance/fault_review/round_two_survey.receipt.json",
    "provenance/fault_review/assistance_record_second_assessor_20261208.redacted.md",
    "scripts/adhoc/score_returned_surveys_against_keys_20261209.py",
    "scripts/adhoc/transcribe_returned_survey_20261208.py",
    "scripts/adhoc/record_returned_survey_copies_20261218.py",
    "scripts/adhoc/check_survey_key_matches_survey_items_20261209.py",
]
LOCAL = {  # name in the bundle: path under --local
    "round_one/key.tsv": "trial-records-20261203/assessment-key-open-last/flagged_responses.tsv",
    "round_one/registered_rule.txt": "trial-records-20261203/assessment-key-open-last/original_rule.txt",
    "round_one/items_scored.tsv": "survey-keys-opened-20261209/round_one/items.tsv",
    "round_two/key.tsv": "fault-round2-round-45-key-open-last/key.tsv",
    "round_two/slots_without_a_valid_answer.tsv": "fault-round2-round-45-key-open-last/slots_without_a_valid_answer.tsv",
    "round_two/items_scored_both_copies.tsv": "survey-keys-opened-20261209/round_two_both_copies_20261218/items.tsv",
    "before_opening_the_keys.json": "survey-keys-opened-20261209/before_opening_the_keys.json",
}
MARKS_GLOBS = [
    "trial-records-20261203/assessment-yes-no-returned-20261208/*_transcribed/marks.tsv",
    "fault-round2-round-45-returned-20261208/*_transcribed/marks.tsv",
]
HANDOFFS = [
    "handoff_prompt_manuscript_session_20261209b_fault_review.md",
    "handoff_prompt_manuscript_session_20261218b_fault_review_fourth_copy.md",
    "handoff_prompt_manuscript_session_20261218c_fault_review_merged.md",
]
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
#: A home folder with slashes, or joined by dashes as agent project and scratchpad folders write it.
#: "~/" names no account and is allowed. The account name itself is checked as a listed term.
HOME = re.compile(r"[/-](?:Users|home)[/-]")


#: Small Latin letters that Unicode does not take apart into a letter and a mark, in plain letters.
UNDECOMPOSED = {
    "\u00f8": "o", "\u0142": "l", "\u0111": "d", "\u00f0": "d", "\u00fe": "th", "\u00e6": "ae", "\u0153": "oe", "\u0131": "i",
    "\u0127": "h",
}
#: An escape with every backslash before it: a letter escaped twice has two (#2303).
ESCAPE = re.compile(r"\\+(?:u([0-9a-fA-F]{4})|U([0-9a-fA-F]{8})|x([0-9a-fA-F]{2}))")
#: A run of byte escapes, as a bytes literal or a log writes text.
BYTES = re.compile(r"(?:\\+x[0-9a-fA-F]{2})+")
#: A control character written as an escape: a new line, a tab and the like.
CONTROL = re.compile(r"\\+[abfnrtv]")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def plain(text: str, compatible: bool = True) -> str:
    """Text in plain letters, in the letter case it had: accents removed, a letter that folds to several written out.

    Accents are taken off first, so a letter of `UNDECOMPOSED` that also carries an accent is
    replaced too. Invisible format characters (a soft hyphen, a zero-width space or joiner) are
    taken out: they split a name without showing. A compatibility character is written as
    ordinary ones (a ligature, a full-width letter). With `compatible`, so is a superscript, a
    subscript or a numeric symbol. Without it, each of those is read as a separator instead: a
    footnote mark set against a short name would otherwise become a letter beside it, or stay a
    word character beside it, and block its match.

    A letter that becomes two (a ligature, a thorn, a sharp s) keeps the word in a letter case a
    short name is matched in: a capital is written as a capital and a small letter before a small
    letter and in capitals otherwise, and a small one is written in capitals when the rest of
    the word is in capitals (at least two letters of it).
    """

    def mark(letter: str) -> bool:
        return unicodedata.decomposition(letter).startswith(("<super>", "<sub>")) or unicodedata.category(letter) in ("No", "Nl")

    if not compatible:
        text = "".join(" " if mark(letter) else letter for letter in text)
    apart = unicodedata.normalize("NFKD", text)
    bare = "".join(letter for letter in apart if unicodedata.category(letter)[0] != "M" and unicodedata.category(letter) != "Cf")

    def folded(letter: str) -> str:
        return UNDECOMPOSED.get(letter.lower()) or (letter.casefold() if len(letter.casefold()) > 1 else "")

    def word_in_plain_letters(match: re.Match[str]) -> str:
        word = match.group(0)
        kept = [letter for letter in word if not folded(letter) and letter.lower() != letter.upper()]
        in_capitals = len(kept) >= 2 and all(letter.isupper() for letter in kept)
        letters = []
        for at, letter in enumerate(word):
            new = folded(letter)
            if new and letter.isupper():
                new = new.capitalize() if word[at + 1 : at + 2].islower() else new.upper()
            elif new and in_capitals:
                new = new.upper()
            letters.append(new or letter)
        return "".join(letters)

    return nfc(re.sub(r"[^\W\d_]+", word_in_plain_letters, bare))


def unescaped(text: str, control: bool = False) -> str:
    """Text with its escapes read, wherever they stand and however often they were escaped.

    \\uXXXX, \\UXXXXXXXX and \\xNN are read as their characters; a run of \\xNN that is UTF-8
    is read as the bytes of its characters, as a bytes literal writes them. With `control`, a
    control character written as an escape (\\n, \\t and the like) is read as a space as well:
    left as written, its letter stands beside the next word and blocks the match of a short
    name. That reading can also take the first letter off a word that follows a backslash (a
    path), so it is a form of its own beside the reading without it.
    """

    def as_bytes(match: re.Match[str]) -> str:
        try:
            return bytes(int(pair, 16) for pair in re.findall(r"x([0-9a-fA-F]{2})", match.group(0))).decode("utf-8")
        except UnicodeDecodeError:
            return match.group(0)

    def character(match: re.Match[str]) -> str:
        code = int(next(digits for digits in match.groups() if digits), 16)
        return chr(code) if code <= 0x10FFFF else match.group(0)

    read = ESCAPE.sub(character, BYTES.sub(as_bytes, text))
    if control:
        read = CONTROL.sub(" ", read)
    # Two escapes can be the halves of one character; a half alone becomes the replacement character.
    return read.encode("utf-16", "surrogatepass").decode("utf-16", "replace")


#: The forms every text is checked in, the text as it stands first: each way of reading escapes
#: (not at all, the characters, the characters and the control escapes) in each kind of letters
#: (as they stand, plain with a footnote mark as a separator, plain with it written out).
FORMS = tuple(
    (lambda text, escapes=escapes, letters=letters: letters(escapes(text)))
    for letters in (nfc, lambda text: plain(text, compatible=False), plain)
    for escapes in (lambda text: text, unescaped, lambda text: unescaped(text, control=True))
)


def read_names(lines: list[str]) -> list[str]:
    """The listed terms: the first tab-separated field of each line that is not blank or a comment."""
    names = [line.split("\t")[0].strip() for line in lines if line.strip() and not line.startswith("#")]
    if not names:
        raise SystemExit("the names file gives no listed term, so no name would be checked")
    return names


def name_patterns(names: list[str]) -> list[re.Pattern[str]]:
    """One pattern for each part of a listed term of two characters or more, and one for each whole term.

    Each term is taken as listed and in plain letters (see `plain`), so a name listed with an
    accent is also found written without it. The refusal below is of the term as listed.
    A term is split into parts at every character that is not a letter or a digit. A part of one
    character is left out; a term with nothing left to check is refused, and so is an empty list.

    A part of five characters or more is found anywhere, in any letter case, also joined to other
    letters (a handle or a folder built from a surname). A shorter part can be an ordinary word, so
    it is found as a whole word only (a letter beside it blocks the match; a digit or an underscore
    does not), and as written, capitalised and in capitals only. A whole term of several parts is
    found as a whole word, in any letter case if it has five characters or more.
    """
    parts: set[str] = set()
    wholes: set[str] = set()
    for listed in names:
        for name in dict.fromkeys((nfc(listed), plain(listed), plain(listed, compatible=False))):
            own = {part for part in re.split(r"[\W_]+", name) if len(part) >= 2}
            if own:
                parts |= own
                wholes.add(name)
            elif name == nfc(listed):  # a form in plain letters with nothing left to check is left out
                raise SystemExit("a listed term has no part of two characters or more, so it cannot be checked")
    if not parts:
        raise SystemExit("no listed term was given, so no name would be checked")

    def once(words: set[str]) -> list[str]:
        """One spelling of each long word: it is matched in any letter case, however it was written.

        Two spellings are one when they differ in letter case only. A sharp s and a double s are
        two: matching in any letter case does not equate them.
        """
        long = {word.lower(): word for word in sorted(words, reverse=True) if len(word) >= 5}
        return sorted({*long.values(), *(word for word in words if len(word) < 5)})

    def whole_word(word: str) -> re.Pattern[str]:
        if len(word) >= 5:
            return re.compile(rf"(?<![^\W\d_]){re.escape(word)}(?![^\W\d_])", re.IGNORECASE)
        written = "|".join(re.escape(form) for form in sorted({word, word.capitalize(), word.upper()}))
        return re.compile(rf"(?<![^\W\d_])(?:{written})(?![^\W\d_])")

    part_keys = {part.casefold() for part in parts}
    patterns = [whole_word(word) for word in once({whole for whole in wholes if whole.casefold() not in part_keys})]
    for word in once(parts):
        patterns.append(re.compile(re.escape(word), re.IGNORECASE) if len(word) >= 5 else whole_word(word))
    return patterns


def initials_patterns(value: str) -> list[re.Pattern[str]]:
    """One pattern for each of the comma-separated initials, matched where no letter or digit is beside them."""
    initials = [item.strip() for item in value.split(",") if item.strip()]
    if not initials:
        raise SystemExit("--initials gives no initials, so none would be checked")
    return [re.compile(rf"(?<![A-Za-z0-9]){re.escape(item)}(?![A-Za-z0-9])") for item in initials]


def kept_pattern(string: str) -> re.Pattern[str]:
    """A kept string exactly as listed, and not inside a longer word.

    Where the string begins or ends with a letter, no letter may stand beside that end: a kept
    phrase must not take the tail off a longer listed name it overlaps.
    """
    before = r"(?<![^\W\d_])" if re.match(r"[^\W\d_]", string) else ""
    after = r"(?![^\W\d_])" if re.search(r"[^\W\d_]$", string) else ""
    return re.compile(before + re.escape(string) + after)


def without_kept(text: str, keep: list[str]) -> tuple[str, int]:
    """The text with each kept string blanked where it stands (see `kept_pattern`), and how often one stood there."""
    kept = 0
    for string in keep:
        text, found = kept_pattern(string).subn(" ", text)
        kept += found
    return text, kept


def listed_name_hits(text: str, patterns: list[re.Pattern[str]], keep: list[str]) -> tuple[int, int]:
    """How often a listed name is found outside the kept strings, and how often a kept string occurs."""
    text, kept = without_kept(text, keep)
    return sum(len(pattern.findall(text)) for pattern in patterns), kept


def json_strings(value: Any) -> list[str]:
    """Every key and every string value of a JSON document parsed with its objects as lists of key and value."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [string for inner in value for string in json_strings(inner)]
    return []


def bases_to_check(name: str, data: bytes) -> list[str]:
    """A file's text as written and, for a JSON file, its parsed keys and strings one per line.

    An object of a JSON file is parsed as a list of its keys and values, so a repeated key keeps
    every value. The parsed strings are not serialised again: that would write a newline inside a
    string as a backslash and the letter n, and a letter beside a name blocks its match.
    """
    written = data.decode("utf-8")
    bases = [written]
    if name.endswith(".json"):
        try:
            parsed = json.loads(written, object_pairs_hook=lambda pairs: [list(pair) for pair in pairs])
        except json.JSONDecodeError as error:
            raise SystemExit(f"{name}: not valid JSON, so it cannot be checked as parsed") from error
        bases.append("\n".join(line for string in json_strings(parsed) for line in string.splitlines()))
    return [nfc(base) for base in bases]


def forms_to_check(name: str, data: bytes, keep: list[str]) -> tuple[list[str], int]:
    """Each form of a file's text to check, and how often a kept string was passed over.

    A kept string is blanked first, where it stands exactly as listed in the file as written or
    as parsed. The forms are made from what is left: as it stands, with escapes read, in plain
    letters, and both (see `FORMS`). So another spelling of a kept string, which nobody read, is
    still checked in every form. A form equal to an earlier one is left out. The count is the
    larger of the two texts' counts.
    """
    left = [without_kept(base, keep) for base in bases_to_check(name, data)]
    forms = list(dict.fromkeys(form(text) for form in FORMS for text, _ in left))
    return forms, max(kept for _, kept in left)


def texts_to_check(name: str, data: bytes) -> list[str]:
    """The forms of a file's text to check: the file as written first and, for a JSON file, as parsed second."""
    return forms_to_check(name, data, [])[0]


def roles_by_marks_hash(record: dict[str, Any]) -> dict[str, str]:
    """The role of each copy of the record by the hash of its marks table; two copies with one hash are refused."""
    role_of: dict[str, str] = {}
    for role, copy in record["copies"].items():
        if copy["marks_sha256"] in role_of:
            raise SystemExit(
                f"{role_of[copy['marks_sha256']]} and {role} have the same marks table, so a table cannot be named by role"
            )
        role_of[copy["marks_sha256"]] = role
    return role_of


def read_keep(lines: list[str], files: set[str], patterns: list[re.Pattern[str]]) -> dict[str, list[str]]:
    """The kept strings of each file of the copy, from lines written as file, tab, string.

    A kept string is a longer string that a person read, in which a listed name is an ordinary word.
    One that holds nothing but listed names (in any letter case, and in any form the check reads:
    with escapes read, in plain letters) would pass over the name itself, and is refused.
    """
    keep: dict[str, list[str]] = {}
    for line in lines:
        if not line.strip() or line.startswith("#"):
            continue
        name, tab, string = line.partition("\t")
        if not (name and tab and string):
            raise SystemExit("a line of the keep file is not written as file, tab, string")
        if name not in files:
            raise SystemExit(f"the keep file names {name}, which is not a file of the copy")
        for rest in {form(string) for form in FORMS}:
            for pattern in patterns:
                rest = re.sub(pattern.pattern, "", rest, flags=pattern.flags | re.IGNORECASE)
            if not re.search(r"[^\W_]", rest):
                raise SystemExit(f"a kept string for {name} holds nothing but a listed name")
        keep.setdefault(name, []).append(nfc(string))
    return keep


def kept_strings_occur(name: str, texts: list[str], strings: list[str]) -> None:
    """Refuse a kept string that is not in its file as written or as parsed: its line is stale, mistyped or another spelling."""
    for string in strings:
        if not any(kept_pattern(string).search(text) for text in texts):
            raise SystemExit(f"{name}: a kept string does not occur in it")


def counts_in_file(
    name: str, data: bytes, listed: list[re.Pattern[str]], initials: list[re.Pattern[str]], keep: list[str]
) -> tuple[dict[str, int], int]:
    """What one file holds of each kind, the largest count over its forms, and how often a kept string was passed over.

    A kept string hides a listed name and nothing else: an email address, a home path and
    initials are counted in the whole text.
    """
    kept_strings_occur(name, bases_to_check(name, data), keep)
    forms, passed_over = forms_to_check(name, data, keep)
    counts = {"listed name": max(listed_name_hits(text, listed, [])[0] for text in forms), "email": 0, "home path": 0, "initials": 0}
    for text in texts_to_check(name, data):
        found = {"email": len(EMAIL.findall(text)), "home path": len(HOME.findall(text)), "initials": sum(len(p.findall(text)) for p in initials)}
        counts.update({kind: max(counts[kind], n) for kind, n in found.items()})
    return counts, passed_over


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser()
    for name in ("repo", "commit", "local", "handoffs", "report", "note", "names", "initials", "out"):
        parser.add_argument(f"--{name}", required=True)
    parser.add_argument("--keep")
    args = parser.parse_args(argv)
    out = Path(args.out) / "inputs"
    if out.exists():
        raise SystemExit(f"refusing to overwrite {out}")
    files: dict[str, bytes] = {}
    for path in TRACKED:
        shown = subprocess.run(
            ["git", "-C", args.repo, "show", f"{args.commit}:{path}"], check=True, capture_output=True
        )
        files[f"repo/{path}"] = shown.stdout
    local = Path(args.local)
    for name, source in LOCAL.items():
        files[f"local/{name}"] = (local / source).read_bytes()
    record = json.loads(files["repo/provenance/fault_review/returned_copies.json"])
    role_of = roles_by_marks_hash(record)
    found = set()
    for pattern in MARKS_GLOBS:
        for marks in sorted(local.glob(pattern)):
            data = marks.read_bytes()
            role = role_of.get(sha256(data))
            if role is None:
                raise SystemExit("a marks table matches no copy of returned_copies.json")
            found.add(role)
            files[f"local/{role[:9]}/marks_{role}.tsv"] = data
    if found != set(record["copies"]):
        raise SystemExit(f"marks tables found for {sorted(found)}, not for every copy of the record")
    for name in HANDOFFS:
        files[f"conclusions/{name}"] = (Path(args.handoffs) / name).read_bytes()
    files["conclusions/report_posted_on_issue_2019.md"] = Path(args.report).read_bytes()
    files["conclusions/note_on_agreement_20261218.md"] = Path(args.note).read_bytes()

    names = read_names(Path(args.names).read_text(encoding="utf-8").splitlines())
    listed = name_patterns([*names, Path.home().name])  # the machine's account name is always checked
    keep = read_keep(Path(args.keep).read_text(encoding="utf-8").splitlines() if args.keep else [], set(files), listed)
    kept: dict[str, int] = {}
    initials = initials_patterns(args.initials)
    hits = []
    for name, data in sorted(files.items()):
        counts, passed_over = counts_in_file(name, data, listed, initials, keep.get(name, []))
        if passed_over:
            kept[name] = passed_over
        hits += [f"{name}: {kind} x{n}" for kind, n in counts.items() if n]
    print(f"{len(files)} files, {len(names)} listed terms and the account name as {len(listed)} patterns, {len(hits)} hit line(s)")
    for name, n in kept.items():
        print(f"  {name}: kept string(s) passed over x{n}")
    for hit in hits:
        print("  " + hit)
    if hits:
        return 1
    manifest = {}
    for name, data in sorted(files.items()):
        target = out / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        manifest[name] = {"sha256": sha256(data), "bytes": len(data)}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    index = "".join(f"inputs/{name}\t{meta['bytes']} bytes\n" for name, meta in manifest.items())
    (out / "INDEX.txt").write_text(index, encoding="utf-8")
    shutil.copy(Path(__file__), Path(args.out) / Path(__file__).name)
    print(index, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
