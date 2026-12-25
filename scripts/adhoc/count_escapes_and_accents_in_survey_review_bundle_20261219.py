"""Count, in a survey review bundle, what could hide a name from the exporter's check in ways it did not cover.

Purpose: the sixth review pass of PR #2292 (issue #2298) named two ways a name could pass the check of
export_survey_review_bundle_20261218.py: an escape in a file that is not parsed or under a repeated JSON
key, and a spelling that differs from the listed one by an accent or a full case fold. This counts, in
the copy already read by the outside reviewer, what either way needs:

- escapes as written (`\\uXXXX`, `\\UXXXXXXXX`, `\\xNN`: the three the exporter reads since #2298), with
  the code point each one stands for;
- repeated keys in JSON files;
- every character outside ASCII, of any kind (a letter, a combining mark, a symbol), in the file as
  written, in the file with its escapes read, and in a JSON file's parsed keys and strings (#2301);
- with the names file, how many of the checked terms (the listed ones and the machine's account name,
  as the exporter checks them) hold a character outside ASCII (#2302). No term is printed.

Inputs: the bundle's `inputs/` folder and, optionally, the names file given to the exporter. Outputs:
text on stdout (counts, file names and code points; no word of any file and no term). Writes nothing.

Serves: issues #2298, #2301 and #2302 (reviews of PRs #2292 and #2300, #2019). Date: 2026-12-19.

Usage: python3 -I count_escapes_and_accents_in_survey_review_bundle_20261219.py BUNDLE/inputs [NAMES]
"""

from __future__ import annotations

import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

ESCAPE = re.compile(r"\\u([0-9a-fA-F]{4})|\\U([0-9a-fA-F]{8})|\\x([0-9a-fA-F]{2})")


def code_point(match: re.Match[str]) -> int:
    return int(next(digits for digits in match.groups() if digits), 16)


def escapes_read(text: str) -> str:
    """The text with each escape read as its character; two halves of one character are joined."""
    read = ESCAPE.sub(lambda match: chr(code_point(match)) if code_point(match) <= 0x10FFFF else match.group(0), text)
    return read.encode("utf-16", "surrogatepass").decode("utf-16", "replace")


def parsed_strings(text: str) -> tuple[str, int]:
    """Every key and string of a JSON document, every value of a repeated key included, and how many keys are repeated."""
    repeated = 0

    def pairs(items: list[tuple[str, Any]]) -> list[Any]:
        nonlocal repeated
        repeated += len(items) - len({name for name, _ in items})
        return [part for item in items for part in item]

    def strings(value: Any) -> list[str]:
        if isinstance(value, str):
            return [value]
        return [string for inner in value for string in strings(inner)] if isinstance(value, list) else []

    return "\n".join(strings(json.loads(text, object_pairs_hook=pairs))), repeated


def outside_ascii(text: str) -> Counter[str]:
    return Counter(f"U+{ord(character):04X} ({unicodedata.category(character)})" for character in text if not character.isascii())


def main(argv: list[str]) -> int:
    root = Path(argv[0])
    files = sorted(path for path in root.rglob("*") if path.is_file())
    total: Counter[str] = Counter()
    for path in files:
        text = path.read_text(encoding="utf-8")
        name = str(path.relative_to(root))
        escapes = Counter(f"U+{code_point(match):04X}" for match in ESCAPE.finditer(text))
        parsed, keys = parsed_strings(text) if name.endswith(".json") else ("", 0)
        found = {"as written": outside_ascii(text), "escapes read": outside_ascii(escapes_read(text)), "as parsed": outside_ascii(parsed)}
        largest = Counter({character: max(counts[character] for counts in found.values()) for counts in found.values() for character in counts})
        total.update(largest)
        if escapes or keys or largest:
            print(f"{name}: escapes as written {dict(escapes)}, repeated JSON keys {keys}")
            for form, counts in found.items():
                print(f"  outside ASCII {form}: {dict(sorted(counts.items()))}")
    print(f"{len(files)} files; characters outside ASCII in any form, the largest count of the three forms per file: {dict(sorted(total.items()))}")
    if len(argv) > 1:
        lines = Path(argv[1]).read_text(encoding="utf-8").splitlines()
        terms = [line.split("\t")[0].strip() for line in lines if line.strip() and not line.startswith("#")]
        terms.append(Path.home().name)
        print(f"{len(terms)} checked terms (the listed ones and the account name); with a character outside ASCII: {sum(not term.isascii() for term in terms)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
