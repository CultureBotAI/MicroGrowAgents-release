"""Request the outside links of a public tree's Markdown pages, without an account.

Purpose: step 11 of docs/PUBLIC_RELEASE_CLEAN_TREE.md, right after the release repository became public.
Inputs: argv[1] = a built public tree or a clone of the release repository; argv[2] = the TSV to write.
Outputs: the TSV (status, address, up to four pages that carry it) and a summary on stdout. A 403 is
    usually a site that refuses automated requests, and 000 means no answer in time: open those by hand.
Not requested: DOI links, and links into the private development repository, which answer 404 to a
    reader by design (#1602); the summary counts the latter.
Issue: #2359; the private address since the name swap, #2362. Date: 2026-12-25.
"""

from __future__ import annotations

import collections
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

LINK = re.compile(r"\]\((https?://[^\s)]+)\)|<(https?://[^\s>]+)>")
#: Tags of the public repository; its first is v1.3.0 (#1603). The release steps add later ones here,
#: in scripts/adhoc/scan_clean_tree_private_locators_20261117.py and in tests/test_repository_addresses_2362.py.
PUBLIC_TAGS = ("v1.3.0",)
#: The development repository (#2362), and the old form of its issue, pull-request and commit links.
#: A release tag of the public repository is a public address (#2367).
PRIVATE = re.compile(
    r"CultureBotAI/MicroGrowAgents-dev(?![-\w])"
    r"|CultureBotAI/MicroGrowAgents/(?:(?:issues|pull)/\d|commit/|compare/|actions/"
    rf"|releases/tag/(?!(?:{'|'.join(map(re.escape, PUBLIC_TAGS))})(?![\w.-])))"
)
NOT_OURS = {".git", ".venv", "site", "tmp"}  # a checkout holds these, a built tree does not


def outside_links(tree: Path) -> tuple[dict[str, set[str]], int]:
    """Return the pages that carry each outside address, and how many links are private."""
    pages: dict[str, set[str]] = collections.defaultdict(set)
    private = 0
    for page in sorted(tree.rglob("*.md")):
        if NOT_OURS & set(page.relative_to(tree).parts):
            continue
        for match in LINK.finditer(page.read_text(encoding="utf-8", errors="replace")):
            address = (match[1] or match[2]).split("#")[0]
            if PRIVATE.search(address):
                private += 1
            elif "doi.org" not in address and "{" not in address:
                pages[address].add(str(page.relative_to(tree)))
    return pages, private


def status(address: str) -> str:
    """Return the final HTTP status that curl reports, or 000 when there is no answer."""
    command = ["curl", "-sL", "-m", "12", "-o", "/dev/null", "-w", "%{http_code}", address]
    return subprocess.run(command, capture_output=True, text=True, stdin=subprocess.DEVNULL, check=False).stdout


def main() -> None:
    """Write the TSV and print the addresses that did not answer or are gone."""
    pages, private = outside_links(Path(sys.argv[1]))
    with ThreadPoolExecutor(12) as pool:
        rows = sorted(zip(pool.map(status, pages), pages, strict=True))
    lines = [f"{code}\t{address}\t{';'.join(sorted(pages[address])[:4])}\n" for code, address in rows]
    Path(sys.argv[2]).write_text("".join(lines), encoding="utf-8")
    print(f"{len(rows)} addresses, {private} private links not requested", dict(collections.Counter(c for c, _ in rows)))
    print("".join(line for line in lines if line[:3] in {"000", "404", "410"}), end="")


if __name__ == "__main__":
    main()
