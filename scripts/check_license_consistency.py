#!/usr/bin/env python3
"""Fail when the repository's licence statements disagree with each other (#722, #636).

#722 is a decision only Berkeley Lab can make: the repository ships an LBNL Non-Commercial
licence while release terms asserted OUTSIDE it say BSD-3. This gate cannot make that
decision and does not try. What it does is make the repository's own statements move
together, so whichever way the decision goes it lands everywhere at once and cannot drift
back one file at a time.

What it checks
--------------
1. **The identifier names a licence this repository knows**, and the `LICENSE` file carries
   that licence's characteristic text. Changing `pyproject.toml` without changing `LICENSE`
   (or the reverse) fails here.
2. **Release-facing prose asserts the same licence.** The files below state the terms to a
   reader; none may name an incompatible licence, and each must name the current one.
3. **Every reference to a licence FILE names a file that exists** (#636: the outreach cards
   cite `LICENSE.txt`; the file is `LICENSE`). A link a reader cannot follow is worse than
   no link, because it reads as though terms were supplied.
4. **Separately-licensed files are declared, not discovered.** `EXEMPT` carries the LinkML
   schemas that declare `MIT`/`CC0`; that inconsistency is #637's open decision, and the
   gate names it rather than passing over it silently. A schema that declares a licence and
   is NOT in the list fails, so the exemption cannot grow by accident.

Usage::

    uv run python scripts/check_license_consistency.py
    uv run python scripts/check_license_consistency.py --quiet
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PYPROJECT = REPO_ROOT / "pyproject.toml"
LICENSE_FILE = REPO_ROOT / "LICENSE"

#: Files that state the terms to a reader. Documents that merely DISCUSS licensing (the
#: deposit plan's CC BY suggestion, triage notes about #636/#637) are not release-facing
#: and are deliberately not scanned -- a gate that fires on a discussion of a licence
#: teaches people to silence it.
RELEASE_FACING = (
    "README.md",
    "outreach/DOE_NNSA/MicroGrowAgents-agent-card.md",
    "outreach/DOE_NNSA/MicroGrowAgents-agentl-card__DOE_NNSA.md",
)

#: Schema files that declare a licence different from the repository's.
#: On 2026-10-25 (#637) the owner aligned the LinkML schemas with the repository
#: licence (`LicenseRef-LBNL-NonCommercial-2.0`). Six schemas were updated in place;
#: `mp_medium_schema.yaml` remains exempt only because its bytes are pinned in the
#: frozen curated input manifest (`input_data_manifest.json`) until post-submission.
EXEMPT: dict[str, str] = {
    "src/microgrowagents/schema/mp_medium_schema.yaml": "#637 (frozen in input_data_manifest.json)",
}


@dataclass(frozen=True)
class License:
    identifier: str
    #: Text that must appear in the LICENSE file for this identifier to be honest.
    license_file_phrases: tuple[str, ...]
    #: How release-facing prose is allowed to name it. At least one must appear.
    prose_names: tuple[str, ...]
    #: Names of OTHER licences that contradict it if asserted in release-facing prose.
    contradicted_by: tuple[str, ...] = field(default=())


_OPEN_SOURCE_NAMES = ("BSD-3-Clause", "BSD 3-Clause", "MIT License", "Apache-2.0", "Apache License", "GPL-3.0")

KNOWN: dict[str, License] = {
    "LicenseRef-LBNL-NonCommercial-2.0": License(
        identifier="LicenseRef-LBNL-NonCommercial-2.0",
        license_file_phrases=("Lawrence Berkeley National Laboratory", "NON-COMMERCIAL USE ONLY LICENSE"),
        prose_names=("Berkeley Lab Non-Commercial", "LBNL Non-Commercial", "Non-Commercial Use Only"),
        contradicted_by=_OPEN_SOURCE_NAMES,
    ),
    # Present so that #722 resolving toward open source is a one-line change here plus the
    # LICENSE text, not a new gate. Nothing selects it today.
    "BSD-3-Clause": License(
        identifier="BSD-3-Clause",
        license_file_phrases=("Redistribution and use in source and binary forms",),
        prose_names=("BSD-3-Clause", "BSD 3-Clause"),
        contradicted_by=("NON-COMMERCIAL", "Non-Commercial Use Only"),
    ),
}

#: A reference to a licence FILE, not the word "licence" in a sentence. Any case WITH an
#: extension (`License.txt`, `licence.md` -- the spellings a hand types, #813), or the bare
#: uppercase token, which is how this repository's file is named. Matching bare lowercase
#: "license" would fire on ordinary prose.
_FILE_REF_RE = re.compile(r"\b(?:[Ll]icen[cs]e|LICEN[CS]E)\.[A-Za-z]+\b|\bLICENSE\b")
_SCHEMA_LICENSE_RE = re.compile(r"^license:\s*(\S+)\s*$", re.M)


def declared_identifier(pyproject: Path = PYPROJECT) -> str:
    data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    value = data.get("project", {}).get("license")
    if isinstance(value, dict):  # PEP 621's older table form
        value = value.get("text") or value.get("file")
    if not isinstance(value, str) or not value:
        raise SystemExit(f"{pyproject.name}: no project.license string")
    return value


def release_manifest_left_out(repo: Path) -> dict[str, str]:
    """Left-out path -> decision issue (or reason), from a public clean tree's manifest (#1620).

    The manifest is honoured only when it declares a clean tree: a JSON object with
    ``"git_history": "none"`` and a 64-character ``tree_sha256``. Anything else, including no
    manifest at all, as in this repository, yields nothing, so a missing file stays an error.
    ``tests/release_tree.py`` uses the same parser.
    """
    manifest = repo / "RELEASE_MANIFEST.json"
    if not manifest.is_file():
        return {}
    data = json.loads(manifest.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("RELEASE_MANIFEST.json is not a JSON object")
    if data.get("git_history") != "none" or not re.fullmatch(r"[0-9a-f]{64}", str(data.get("tree_sha256", ""))):
        return {}
    return {item["path"]: item.get("decision") or item["reason"] for item in data.get("left_out", [])}


def left_out_by_release(repo: Path) -> set[str]:
    """The paths :func:`release_manifest_left_out` reports, as a set."""
    return set(release_manifest_left_out(repo))


def check(repo: Path = REPO_ROOT) -> list[str]:
    problems: list[str] = []
    left_out = left_out_by_release(repo)
    identifier = declared_identifier(repo / "pyproject.toml")
    spec = KNOWN.get(identifier)
    if spec is None:
        return [f"pyproject.toml declares license {identifier!r}, which this gate does not know; add it to KNOWN"]

    # 1. the LICENSE file carries the declared licence
    license_path = repo / "LICENSE"
    if not license_path.exists():
        problems.append("LICENSE is missing")
    else:
        text = license_path.read_text(encoding="utf-8")
        for phrase in spec.license_file_phrases:
            if phrase.lower() not in text.lower():
                problems.append(f"LICENSE does not carry {phrase!r}, required by {identifier}")

    # 2 and 3. release-facing prose
    for rel in RELEASE_FACING:
        p = repo / rel
        if not p.exists():
            if rel in left_out:
                continue  # the public clean tree leaves it out by an owner decision
            problems.append(f"{rel}: release-facing file is missing (update RELEASE_FACING or restore it)")
            continue
        text = p.read_text(encoding="utf-8")
        if not any(n.lower() in text.lower() for n in spec.prose_names):
            problems.append(f"{rel}: states no licence; {identifier} must be named (one of {list(spec.prose_names)})")
        for wrong in spec.contradicted_by:
            if wrong.lower() in text.lower():
                problems.append(f"{rel}: names {wrong!r}, which contradicts {identifier}")
        # Existence is resolved against the DIRECTORY LISTING, case-sensitively, not with
        # Path.exists(): macOS is case-insensitive and CI is not, and a gate that passes on
        # one and fails on the other is worse than no gate (#813).
        root_names = {p.name for p in repo.iterdir()}
        for n, line in enumerate(text.splitlines(), 1):
            for ref in _FILE_REF_RE.findall(line):
                if ref not in root_names:
                    problems.append(f"{rel}:{n}: refers to {ref}, which does not exist (the file is LICENSE) — #636")

    # 4. separately-licensed files are declared
    for p in sorted((repo / "src" / "microgrowagents" / "schema").rglob("*.yaml")):
        rel = p.relative_to(repo).as_posix()
        m = _SCHEMA_LICENSE_RE.search(p.read_text(encoding="utf-8"))
        if m and m.group(1) != identifier and rel not in EXEMPT:
            problems.append(f"{rel}: declares license {m.group(1)!r} and is not in EXEMPT — decide it or declare it (#637)")
    for rel in EXEMPT:
        if not (repo / rel).exists():
            problems.append(f"EXEMPT names {rel}, which does not exist")
        else:
            m = _SCHEMA_LICENSE_RE.search((repo / rel).read_text(encoding="utf-8"))
            if not m:
                problems.append(f"EXEMPT names {rel}, which no longer declares a licence — drop the exemption")
            elif m.group(1) == identifier:
                problems.append(f"EXEMPT names {rel}, which now matches {identifier} — drop the exemption")
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--quiet", action="store_true", help="print only on failure")
    args = ap.parse_args(argv)

    problems = check()
    if problems:
        print("\nLICENCE STATEMENTS DISAGREE:\n", file=sys.stderr)
        for p in problems:
            print(f"  {p}", file=sys.stderr)
        print(
            "\n  The licence CHOICE is #722 and belongs to Berkeley Lab. This gate only "
            "requires that\n  the repository's own statements say the same thing.",
            file=sys.stderr,
        )
        return 1
    if not args.quiet:
        identifier = declared_identifier()
        print(f"  pyproject.toml declares {identifier}; LICENSE carries it; {len(RELEASE_FACING)} release-facing file(s) agree.")
        print(f"  Every LICENSE file reference resolves. {len(EXEMPT)} schema file(s) declare their own licence, all declared (#637).")
        print("\n  Licence statements are consistent. The choice itself is #722, and is not this gate's to make.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
