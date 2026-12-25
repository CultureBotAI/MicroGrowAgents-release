"""Keep amended runs separate while retaining exact prior session locations."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from microgrowagents.analysis.agentic_evidence import digest


def load_carry_forward(root: Path, config: dict[str, Any]) -> dict[str, Any]:
    """Read the registered carry-forward inventory without admitting an external path."""
    name = config["paths"].get("carry_forward")
    if not name:
        return {}
    path = root / name
    if not path.resolve().is_relative_to(root.resolve()):
        raise ValueError("carry-forward inventory escapes repository")
    prior: dict[str, Any] = json.loads(path.read_text())
    if prior.get("prereg_id") != config["prereg_id"]:
        raise ValueError("carry-forward inventory uses a different amendment")
    if prior.get("source_results"):
        session_roots(root, config, prior)
        prefix = prior.get("register_prefix", {})
        source = root / prior["source_results"] / "run_register.jsonl"
        if (
            prior["source_results"] == config["paths"]["results"]
            or prefix.get("path") != str(source.relative_to(root))
            or not source.is_file()
            or source.stat().st_size != prefix.get("size_bytes")
            or digest(source) != prefix.get("sha256")
        ):
            raise ValueError("preserved source ledger differs from its whole-file pin")
    return prior


def session_roots(root: Path, config: dict[str, Any], prior: dict[str, Any]) -> set[Path]:
    """Return only the registered current and optional preserved session directories."""
    names = {config["paths"]["results"]}
    if prior.get("source_results"):
        names.add(prior["source_results"])
    paths = {root / name / "sessions" for name in names}
    for path in paths:
        if (
            path.is_symlink()
            or path.parent.is_symlink()
            or not path.resolve().is_relative_to(root.resolve())
        ):
            raise ValueError("registered session directory escapes the repository")
    return paths


def session_directory(
    root: Path, config: dict[str, Any], prior: dict[str, Any], run: dict[str, Any]
) -> Path:
    """A pinned run keeps its old location; a new run must use the new namespace."""
    pinned = any(pin["run_id"] == run["run_id"] for pin in prior.get("runs", []))
    name = (
        prior.get("source_results", config["paths"]["results"])
        if pinned else config["paths"]["results"]
    )
    base = root / name / "sessions"
    if base not in session_roots(root, config, prior):
        raise ValueError("unregistered session namespace")
    work = base / run["run_id"]
    if (
        work.parent != base
        or root / run["work_path"] != work
        or work.is_symlink()
        or not work.is_dir()
    ):
        raise ValueError("registered session paths are missing, foreign or ambiguous")
    return work
