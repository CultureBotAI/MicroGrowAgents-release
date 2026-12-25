#!/usr/bin/env python3
"""Compare three runs of the metric-sensitivity script, byte for byte.

Purpose: show that moving the report's author-facing section into
    ``scripts/metric_sensitivity_author_notes.py`` changes no output, and that leaving the
    module out removes that section and nothing else. Also report whether the pinned-figure
    check and the retired-phrasing check read anything inside the section.
Inputs: the folders ``before``, ``after`` and ``absent`` written by
    ``scripts/adhoc/run_metric_sensitivity_author_notes_proof_20261125.sh``; the section's
    module in this checkout; optionally ``--manifest``, a built Round-2 manifest, for the
    pinned size and SHA-256 of each output.
Outputs: standard output only. It prints file names, sizes, hash prefixes, counts and
    verdicts. It never prints report text. The exit code is 1 when a comparison fails.
Issue: #1778. Date: 2026-11-25.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import re
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

from microgrowagents.analysis.pinned_figures import PINNED, check_document  # noqa: E402
from microgrowagents.analysis.retired_phrasings import scan_markdown  # noqa: E402

REPORT = "METRIC_SENSITIVITY_REPORT.md"
RUNS = REPO / "outputs/reproduction/metric_sensitivity_author_notes_1778"
MODULE = REPO / "scripts/metric_sensitivity_author_notes.py"
PINNED_PREFIX = "outputs/round2_metric_sensitivity/"


def digest(data: bytes) -> str:
    """Return the SHA-256 of ``data`` in hexadecimal."""
    return hashlib.sha256(data).hexdigest()


def read_folder(folder: Path) -> dict[str, bytes]:
    """Read every file in ``folder``, keyed by name."""
    return {path.name: path.read_bytes() for path in sorted(folder.iterdir()) if path.is_file()}


def section_bytes() -> bytes:
    """Return the section as the report holds it, loaded from the module's file."""
    spec = importlib.util.spec_from_file_location("author_notes_under_comparison", MODULE)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {MODULE.relative_to(REPO)}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    lines: list[str] = module.author_notes_lines()
    return ("\n".join(lines) + "\n").encode("utf-8")


def compare_folders(label: str, left: dict[str, bytes], right: dict[str, bytes],
                    expected_to_differ: frozenset[str] = frozenset()) -> bool:
    """Print one line per file and return whether only the expected files differ."""
    names = sorted(set(left) | set(right))
    differing = set()
    for name in names:
        a, b = left.get(name), right.get(name)
        same = a is not None and a == b
        if not same:
            differing.add(name)
        print(f"  {name}: {'identical' if same else 'DIFFERENT'} "
              f"({'absent' if a is None else len(a)} / {'absent' if b is None else len(b)} bytes, "
              f"{'-' if a is None else digest(a)[:12]} / {'-' if b is None else digest(b)[:12]})")
    ok = differing == set(expected_to_differ)
    print(f"{label}: {len(names)} files, {len(names) - len(differing)} identical, "
          f"{len(differing)} different -> {'OK' if ok else 'FAIL'}")
    return ok


def compare_pins(manifest_path: Path, runs: dict[str, dict[str, bytes]]) -> bool:
    """Compare each run's files with the size and SHA-256 the built manifest pins."""
    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    pins = {
        entity["path"][len(PINNED_PREFIX):]: entity
        for entity in manifest.get("entities", [])
        if str(entity.get("path", "")).startswith(PINNED_PREFIX) and entity.get("sha256")
    }
    ok = True
    for name, entity in sorted(pins.items()):
        verdicts = []
        for run in ("before", "after"):
            data = runs[run].get(name)
            match = (data is not None and digest(data) == entity["sha256"]
                     and len(data) == entity.get("size_bytes"))
            ok = ok and match
            verdicts.append(f"{run} {'equals pin' if match else 'DIFFERS FROM PIN'}")
        print(f"  {name}: pin {entity['sha256'][:12]}, {entity.get('size_bytes')} bytes; "
              + "; ".join(verdicts))
    print(f"pins: {len(pins)} pinned files compared -> {'OK' if ok else 'FAIL'}")
    return ok


def report_checks(runs: Path, section: bytes) -> None:
    """Count what the figure and phrasing checks find with and without the section."""
    text = " ".join(re.sub(r"[*_`~]+", "", section.decode("utf-8")).split())
    in_section = sum(
        len(re.findall(pattern, text, re.IGNORECASE))
        for figure in PINNED for pattern in figure.patterns
    )
    print(f"  pinned-figure patterns: {sum(len(f.patterns) for f in PINNED)}; "
          f"matches inside the section: {in_section}")
    for run in ("before", "absent"):
        path = runs / run / REPORT
        figures = check_document(path, REPO)
        phrasings = scan_markdown(path.read_text(encoding="utf-8"), path)
        print(f"  {run} report: {len(figures)} figure mismatches, "
              f"{len(phrasings)} retired-phrasing hits")
    section_hits = scan_markdown(section.decode("utf-8"), MODULE)
    print(f"  section alone: {len(section_hits)} retired-phrasing hits")


def main() -> int:
    """Run the comparisons and return 0 only when all of them hold."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--runs", type=Path, default=RUNS)
    parser.add_argument("--manifest", type=Path, default=None,
                        help="a built Round-2 manifest that pins the outputs")
    args = parser.parse_args()

    runs = {name: read_folder(args.runs / name) for name in ("before", "after", "absent")}
    section = section_bytes()
    ok = compare_folders("before vs after (module present)", runs["before"], runs["after"])
    ok = compare_folders("before vs absent (module left out)", runs["before"], runs["absent"],
                         frozenset({REPORT})) and ok

    before, absent = runs["before"][REPORT], runs["absent"][REPORT]
    prefix = before.startswith(absent)
    exact = before == absent + section
    n_lines = section.count(b"\n")
    print(f"section: {len(section)} bytes, {n_lines} lines, sha256 {digest(section)[:12]}")
    print(f"absent report: {len(absent)} bytes; before report: {len(before)} bytes; "
          f"difference {len(before) - len(absent)} bytes")
    print(f"absent report is a byte prefix of the before report: {prefix}")
    print(f"before report == absent report + section, nothing else: {exact}")
    one_newline = absent.endswith(b"\n") and not absent.endswith(b"\n\n")
    print(f"absent report ends with one newline: {one_newline}")
    ok = ok and prefix and exact

    if args.manifest is not None:
        ok = compare_pins(args.manifest, runs) and ok
    print("checks that read the report:")
    report_checks(args.runs, section)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
