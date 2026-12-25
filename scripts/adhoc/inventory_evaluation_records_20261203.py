"""List every file the three evaluation accounts index, and where each one can be found today.

Purpose: decide which trial-level records another group would need, before any of them is built.
Inputs:  the three tracked account indices, the run registers they name, a built public tree, and the
         current deposit candidate. --roots names the checkouts that hold the local files, in search order. Read only.
Outputs: --output/inventory.tsv and --output/summary.json, outside the repository. Nothing is published.
Serves:  the release records (evaluation accounts) (PR #1904). Date: 2026-12-03.
Usage:   uv run python scripts/adhoc/inventory_evaluation_records_20261203.py --roots DIR DIR --tree DIR --output DIR
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from collections.abc import Iterator
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
REGISTRY = REPO / "provenance/deposit/release_scope_2026-11-16.json"
FOLDERS = ("provenance/", "outputs/", "data/", "docs/", "scripts/")
ACCOUNTS = {
    "codex_original": "provenance/agentic_program_execution_account.json",
    "codex_amended_selection": "provenance/agentic_program_units_v1_1_execution_account.json",
    "claude": "provenance/agentic_program_claude_v1_execution_account.json",
}


def named_paths(node: Any) -> Iterator[tuple[str, str | None]]:
    """Every repository path an index names, with its registered hash when it gives one."""
    if isinstance(node, dict):
        path = node.get("path")
        if isinstance(path, str):
            yield path, node.get("sha256")
            if "manifest_sha256" in node:
                yield f"{path}/MANIFEST.json", node["manifest_sha256"]
        for key, value in node.items():
            if key != "path":
                yield from named_paths(value)
    elif isinstance(node, list):
        for value in node:
            yield from named_paths(value)
    elif isinstance(node, str) and node.startswith(FOLDERS) and not any(mark in node for mark in " ;,"):
        yield node, None


def kind(path: str) -> str:
    """Coarse file type, so that raw session logs can be told from answers and reports."""
    name = Path(path).name
    if "/trace/" in path or name in {"native.jsonl", "stream.jsonl", "model_calls.jsonl"}:
        return "raw session log"
    if name in {"answer.json", "cli_result.json", "record.json"}:
        return "answer or attempt record"
    if name in {"input.txt", "system.txt", "schema.json"}:
        return "input"
    if "tool_calls" in name:
        return "tool observations"
    return "run settings and other" if "/sessions/" in path else "report or account file"


def main() -> None:
    """Write the inventory and a summary."""
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--roots", type=Path, nargs="+", required=True)
    ap.add_argument("--tree", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()
    if any((folder / ".git").exists() for folder in (args.output.resolve(), *args.output.resolve().parents)):
        raise SystemExit("write the inventory outside any Git checkout")
    current = json.loads(REGISTRY.read_text(encoding="utf-8"))["deposit_candidate"]["current"]
    candidate = json.loads((REPO / current).read_text(encoding="utf-8"))["payload_items"]
    deposited_paths = {item.get("repository_path") for item in candidate}
    deposited_hashes = {item.get("sha256") for item in candidate}
    released_hashes = {hashlib.sha256(f.read_bytes()).hexdigest() for f in args.tree.rglob("*") if f.is_file() and f.stat().st_size}

    def find(path: str) -> tuple[str, Path | None]:
        for root in args.roots:
            if (root / path).exists():
                return root.name, root / path
        return "", None

    rows: dict[tuple[str, str], dict[str, Any]] = {}

    def add(account: str, path: str, registered: str | None, source: str, trial: str = "", phase: str = "") -> None:
        where, found = find(path)
        directory = found is not None and found.is_dir()
        files = [f for f in found.rglob("*") if f.is_file()] if found and directory else []
        digest = "" if found is None or directory else hashlib.sha256(found.read_bytes()).hexdigest()
        row = rows.setdefault((account, path), {
            "account": account, "source": source, "phase": phase, "trial_key": trial, "path": path,
            "kind": kind(path), "exists": bool(found), "found_in": where,
            "bytes": sum(f.stat().st_size for f in files) if directory else found.stat().st_size if found else "",
            "files_in_folder": len(files) if directory else "",
            "hash_matches": "",
            "in_release": (args.tree / path).exists() or digest in released_hashes,
            "in_deposit": path in deposited_paths or digest in deposited_hashes,
        })
        if registered is not None and digest:  # A path can be named first without its hash.
            row["hash_matches"] = digest == registered and row["hash_matches"] in ("", True)

    for account, index in ACCOUNTS.items():
        document = json.loads((REPO / index).read_text(encoding="utf-8"))
        for path, registered in named_paths(document):
            add(account, path, registered, "index")
        for path in {p for p, _ in named_paths(document) if p.endswith("run_register.jsonl")}:
            found = find(path)[1]
            if found is None or not path.startswith("outputs/"):
                continue
            for line in found.read_text(encoding="utf-8").splitlines():
                run = json.loads(line)
                for artifact, registered in run["artifacts"].items():
                    add(account, artifact, registered, "register", run["trial_key"], run["phase"])

    args.output.mkdir(parents=True, exist_ok=True)
    ordered = sorted(rows.values(), key=lambda row: (row["account"], row["source"], row["path"]))
    with (args.output / "inventory.tsv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(ordered[0]), delimiter="\t")
        writer.writeheader()
        writer.writerows(ordered)
    summary: dict[str, Any] = defaultdict(dict)
    for (account, source, what), group in Counter((r["account"], r["source"], r["kind"]) for r in ordered).items():
        mine = [r for r in ordered if (r["account"], r["source"], r["kind"]) == (account, source, what)]
        summary[account][f"{source}: {what}"] = {
            "files": group, "missing": sum(not r["exists"] for r in mine), "bytes": sum(r["bytes"] or 0 for r in mine),
            "hash_mismatches": sum(r["hash_matches"] is False for r in mine),
            "in_release": sum(r["in_release"] for r in mine), "in_deposit": sum(r["in_deposit"] for r in mine)}
    (args.output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
