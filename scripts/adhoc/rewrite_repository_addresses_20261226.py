"""Give each repository address in the tracked files the name it means after the name swap (#2362).

Purpose: the private development repository is now `CultureBotAI/MicroGrowAgents-dev` and the public
    one takes the name `CultureBotAI/MicroGrowAgents`. This script applies the mechanical rules:
      1. numbered issue and pull-request links, commit, compare and CI-run links, and links to a
         release tag other than the public ones: `-dev`;
      2. file links to a tag or a commit (any ref but `main` and the public tags): `-dev`;
      3. file links to `main` or a public tag whose target is not in the public tree: `-dev`;
      4. `MicroGrowAgents-release` becomes `MicroGrowAgents` (also the folder name in setup commands).
    A file whose bytes are recorded in another tracked file is left alone and listed: its SHA-256
    or Git blob id (in full or shortened to seven characters or more), or its MD5, SHA-1 or SHA-512.
    `--base` checks the same for the bytes that an already changed file had at a Git ref.
    This check reads hex digests in tracked UTF-8 text and in text files under `--records` only.
    It does not see a digest in a compressed or binary record, nor one in an ignored file outside
    those folders: `find_recorded_digests_of_changed_files_20261226.py` searches for those (#2368).
    Bare names, clone commands and the code that tells the repositories apart are edited by hand.
Inputs: the Git checkout it runs in; `--public-manifest`, the RELEASE_MANIFEST.json of a built public
    tree (its file list decides rule 3); `--records`, further folders whose recorded hashes count;
    `--base`, a Git ref to compare with.
Outputs: a summary on stdout; with `--write`, the edited files. Issue #2362. Date: 2026-12-26.
"""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote

NAME = r"CultureBotAI/MicroGrowAgents(?![\w-])"
#: Tags of the public repository; its first is v1.3.0 (#1603). A link at one of them is public (#2367).
PUBLIC_TAGS = ("v1.3.0",)
_PUBLIC_TAG = "|".join(re.escape(tag) for tag in PUBLIC_TAGS)
DEVELOPMENT_ONLY = re.compile(
    rf"({NAME})(?=/(?:(?:issues|pull)/\d|commit/|compare/|actions/|releases/tag/(?!(?:{_PUBLIC_TAG})(?![\w.-]))))"
)
OTHER_REF = re.compile(rf"({NAME})(?=/(?:blob|tree|raw)/(?!(?:main|{_PUBLIC_TAG})/))")
FILE_ON_MAIN = re.compile(rf"({NAME})(/(?:blob|tree|raw)/(?:main|{_PUBLIC_TAG})/)([^\s)>\"'`\]#?]+)")
FORMER = "MicroGrowAgents-release"
HEX = re.compile(r"(?<![0-9a-fA-F])[0-9a-fA-F]{7,128}(?![0-9a-fA-F])")
SHORTEST = 7
HOLDS_EXAMPLES = {
    "tests/test_repository_addresses_2362.py",
    "scripts/adhoc/rewrite_repository_addresses_20261226.py",
}
RECORDS_THE_FORMER_NAME = {"docs/PUBLIC_RELEASE_CLEAN_TREE.md", "docs/RELEASE_CONTENT_POLICY_AUDIT.md"}


def _read(path: Path) -> str | None:
    try:
        with path.open(encoding="utf-8", newline="") as handle:  # keep the line endings as they are
            return handle.read()
    except (UnicodeDecodeError, OSError):
        return None


def _recorded_as(data: bytes, recorded: dict[str, set[str]], own_name: str) -> list[str]:
    """Where a digest of these bytes is written down, other than in the file itself."""
    blob = hashlib.sha1(b"blob %d\0" % len(data) + data, usedforsecurity=False).hexdigest()
    sha256 = hashlib.sha256(data).hexdigest()
    forms = {
        hashlib.md5(data, usedforsecurity=False).hexdigest(),
        hashlib.sha1(data, usedforsecurity=False).hexdigest(),
        hashlib.sha512(data).hexdigest(),
        *(digest[:length] for digest in (blob, sha256) for length in range(SHORTEST, len(digest) + 1)),
    }
    return sorted({holder for form in forms for holder in recorded.get(form, ()) if holder != own_name})


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--public-manifest", type=Path, required=True)
    parser.add_argument("--records", type=Path, action="append", default=[])
    parser.add_argument("--base", help="also list changed files whose bytes at this Git ref are recorded")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()

    root = Path(subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True).stdout.strip())
    tracked = [n for n in subprocess.run(["git", "ls-files", "-z"], cwd=root, capture_output=True, check=True).stdout.decode().split("\0") if n]
    public = {entry["path"] for entry in json.loads(args.public_manifest.read_text(encoding="utf-8"))["files"]}
    public_folders = {str(parent) for path in public for parent in Path(path).parents}

    texts = {name: text for name in tracked if not (root / name).is_symlink() and (text := _read(root / name)) is not None}
    recorded: dict[str, set[str]] = {}
    for name, text in texts.items():
        for value in HEX.findall(text):
            recorded.setdefault(value.lower(), set()).add(name)
    for folder in args.records:
        for path in folder.rglob("*"):
            if path.is_file() and (text := _read(path)) is not None:
                for value in HEX.findall(text):
                    recorded.setdefault(value.lower(), set()).add(f"(outside Git) {path.name}")

    counts: Counter[str] = Counter()
    kept, changed = [], []
    for name, text in sorted(texts.items()):
        if "MicroGrowAgents" not in text or name in HOLDS_EXAMPLES:
            continue
        new = DEVELOPMENT_ONLY.sub(r"\1-dev", text)
        n1 = len(DEVELOPMENT_ONLY.findall(text))
        n2 = len(OTHER_REF.findall(new))
        new = OTHER_REF.sub(r"\1-dev", new)
        n3 = 0

        def not_public(match: re.Match[str]) -> str:
            nonlocal n3
            target = unquote(match.group(3)).rstrip(".,;:/")
            if target in public or target in public_folders:
                return match.group(0)
            n3 += 1
            return f"{match.group(1)}-dev{match.group(2)}{match.group(3)}"

        new = FILE_ON_MAIN.sub(not_public, new)
        n4 = 0
        if name not in RECORDS_THE_FORMER_NAME:
            n4 = new.count(FORMER)
            new = new.replace(FORMER, "MicroGrowAgents")
        if new == text:
            continue
        holders = _recorded_as((root / name).read_bytes(), recorded, name)
        if holders:
            kept.append(f"{name}: {n1 + n2 + n3 + n4} address(es) kept; hash recorded in {holders[0]}" + (f" and {len(holders) - 1} more" if len(holders) > 1 else ""))
            continue
        counts.update({"1 issue, pull request, commit": n1, "2 other ref": n2, "3 file on main, not public": n3, "4 former public name": n4})
        changed.append(name)
        if args.write:
            with (root / name).open("w", encoding="utf-8", newline="") as handle:
                handle.write(new)

    print(f"{'changed' if args.write else 'would change'}: {len(changed)} files")
    for rule, number in sorted(counts.items()):
        print(f"  rule {rule}: {number}")
    print(f"left alone because their bytes are recorded: {len(kept)} files")
    for line in kept:
        print(f"  {line}")
    if args.base:
        differing = subprocess.run(["git", "diff", "--name-only", "-z", args.base, "--"], cwd=root, capture_output=True, check=True)
        undone = []
        for name in sorted(n for n in differing.stdout.decode().split("\0") if n):
            before = subprocess.run(["git", "show", f"{args.base}:{name}"], cwd=root, capture_output=True)
            if before.returncode == 0 and (holders := _recorded_as(before.stdout, recorded, name)):
                undone.append(f"{name}: recorded in {holders[0]}" + (f" and {len(holders) - 1} more" if len(holders) > 1 else ""))
        print(f"changed since {args.base} although their bytes there are recorded: {len(undone)} files")
        for line in undone:
            print(f"  {line}")
        return 1 if undone else 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
