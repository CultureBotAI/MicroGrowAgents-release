"""Make a copy of a text record with people's names replaced by roles and every link removed.

Purpose: a record that names people or holds private links cannot be tracked as it is. This writes a copy that can be: each
         listed name becomes its role in square brackets, each http(s) link becomes "[link removed]", and nothing else
         changes. A link of another kind is not replaced: it stops the run, see below. The names are read from a file
         kept outside the repository, so this script holds none.
Inputs:  --source FILE (the record, UTF-8 text), --terms FILE.tsv (one line per name: the name, a tab, its role; outside the
         repository), --out FILE (must not exist), and optionally --keep FILE (one word per line, outside the repository
         too: words that hold a listed name by chance and may stay, see below).
Outputs: the copy, with a comment at its top giving the source's sha256 and the number of names and links replaced. It
         stops if a listed name is not in the source (a misspelt name would leave the real one in the copy).
         Before writing, the copy is checked by patterns other than the ones that did the replacing (#2287): it stops
         if a listed name is still there in any letter case, or an email address, or a link of another kind (#2289): any
         scheme followed by "://", a word that starts with two slashes, a host that starts with "www.", or a host
         under one of nine common endings (.com, .org and the like), with a path or without, wherever it stands
         (#2291). A host under another ending, written without a scheme or two slashes, is not found.
         It also looks inside every run of letters and digits (#2288), because the replacing leaves a name alone
         where it is part of a longer word, and a home folder or a file name can hold one that way. A listed name, each
         of its words and the name with its spaces taken out are looked for: in any letter case when four characters or
         longer, in the listed case when two or three, and not at all when a single character. A word that holds a name
         by chance stops the run too. A person then decides: the whole word goes in the --terms file with a role to
         have it replaced, or in the --keep file to let it stay. A host name listed there may stay as well.
         Letters and digits of any script count as part of a word, and the check reads the copy and the names in
         one Unicode normal form, so an accent written as a separate character makes no difference (#2290).
         That check refuses; it replaces nothing. It cannot find a name that is not in the list, a name under four
         characters in another letter case inside a longer word, or a name spelt another way.
Serves:  the owner's decision of 2026-12-10 on where the survey's assistance record is kept (issue #2019).
Date:    2026-12-10
"""
from __future__ import annotations

import argparse
import hashlib
import re
import sys
import unicodedata
from pathlib import Path

LINK = re.compile(r"https?://[^\s<>\"]*[^\s<>\".,;:)\]]")


EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
#: Any scheme followed by "://": ftp, file, an application's own.
SCHEME = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*://")
#: A link written without a scheme: a host that starts with "www.", or a host under a common ending, with a path or
#: without, wherever it stands (#2291). A file path such as provenance/x/README.md is neither.
BARE_LINK = re.compile(r"(?<![\w-])(?:www\.[\w-]+(?:\.[\w-]+)+|[\w-]+(?:\.[\w-]+)*\.(?:com|org|net|edu|gov|io|ai|dev|app)(?![\w-]))",
                       re.IGNORECASE)
#: A link that starts with two slashes and no scheme, such as //host/path.
TWO_SLASHES = re.compile(r"(?<![:/\w])//(?=[^\W_])")


#: A letter or a digit of any script (#2290); an underscore is not one, so a name between underscores is a whole word.
ALNUM = r"[^\W_]"
#: What continues a word: a letter, a digit, or a combining accent on the letter before.
GOES_ON = rf"(?:{ALNUM}|[\u0300-\u036f])"


def whole(name: str, *, any_case: bool = False) -> re.Pattern[str]:
    """The name where it is not part of a longer word or number."""
    return re.compile(rf"(?<!{ALNUM}){re.escape(name)}(?!{GOES_ON})", re.IGNORECASE if any_case else 0)


def one_form(text: str) -> str:
    """The text in one Unicode normal form, so that an accent written as a separate character compares equal."""
    return unicodedata.normalize("NFKC", text)


def forms(name: str) -> list[tuple[str, bool]]:
    """What to look for inside longer words: the name's words and the name run together, and whether case matters."""
    words = re.findall(rf"{ALNUM}+", one_form(name))
    found: dict[str, bool] = {}
    for form in [*words, "".join(words)]:
        if len(form) >= 4:
            found[form.casefold()] = False
        elif len(form) >= 2:
            found[form] = True
    return sorted(found.items())


def inside_longer_words(text: str, names: list[str], keep: frozenset[str]) -> dict[str, int]:
    """Each run of letters and digits that holds a listed name and is not kept, with the name's line in the list."""
    held: dict[str, int] = {}
    looked_for = [(position, form, exact) for position, name in enumerate(names, start=1) for form, exact in forms(name)]
    for token in dict.fromkeys(re.findall(rf"{ALNUM}+", text)):
        if token in keep:
            continue
        for position, form, exact in looked_for:
            if form in (token if exact else token.casefold()):
                held[token] = position
                break
    return held


def still_there(text: str, names: list[str], keep: frozenset[str] = frozenset()) -> str | None:
    """What a copy still holds that it must not, or None. Uses other patterns than the replacing did."""
    text, names, keep = one_form(text), [one_form(name) for name in names], frozenset(one_form(word) for word in keep)
    if EMAIL.search(text):
        return "an email address is still in the copy"
    if SCHEME.search(text) or TWO_SLASHES.search(text) or any(found.group(0) not in keep for found in BARE_LINK.finditer(text)):
        return "a link is still in the copy"
    for position, name in enumerate(names, start=1):
        if whole(name, any_case=True).search(text):
            return f"a listed name (line {position} of the list) is still in the copy, perhaps in another letter case"
    held = inside_longer_words(text, names, keep)
    if held:
        shown = ", ".join(f"{token!r} (line {position})" for token, position in list(held.items())[:20])
        return (f"a listed name is inside a longer word in the copy, in {len(held)} word(s): {shown}. List the whole "
                "word with a role in the --terms file to have it replaced, or in the --keep file if it only holds the name by chance")
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--terms", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--keep", type=Path, help="words that hold a listed name by chance and may stay, one per line")
    args = parser.parse_args(argv)
    if args.out.exists() or args.out.is_symlink():
        raise SystemExit(f"{args.out} exists")
    raw = args.source.read_bytes()
    text = raw.decode("utf-8")
    terms = [tuple(line.split("\t")) for line in args.terms.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not terms or any(len(term) != 2 or not all(part.strip() for part in term) for term in terms):
        raise SystemExit(f"{args.terms} needs one name, a tab and a role per line")
    for name, _ in terms:
        if not whole(name).search(text):
            raise SystemExit(f"a listed name ({len(name)} characters, line {[n for n, _ in terms].index(name) + 1}) was not found in the source")
    text, links = LINK.subn("[link removed]", text)
    names = 0
    for name, role in sorted(terms, key=lambda term: -len(term[0])):
        text, count = whole(name).subn(f"[{role}]", text)
        names += count
    keep = frozenset(args.keep.read_text(encoding="utf-8").split()) if args.keep else frozenset()
    left = still_there(text, [name for name, _ in terms], keep)
    if left:
        raise SystemExit(left)
    head = (f"<!-- Redacted copy. Source sha256 {hashlib.sha256(raw).hexdigest()} ({len(raw)} bytes), kept outside the repository.\n"
            f"     {names} name(s) replaced by roles in square brackets and {links} link(s) replaced by \"[link removed]\"; nothing else changed.\n"
            f"     Made by scripts/adhoc/redact_names_and_links_20261210.py. -->\n\n")
    with args.out.open("x", encoding="utf-8") as handle:
        handle.write(head + text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
