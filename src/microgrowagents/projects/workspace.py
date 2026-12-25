"""Organism/program namespaces above frozen cases, with explicit legacy exclusions."""

from __future__ import annotations

import json
import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import uuid4

from microgrowagents.corpus import json_bytes
from microgrowagents.projects.models import Organism, ProjectError, fields, schema_version, text

PROGRAM_DIRS = ("incoming", "evidence", "models", "results", "cache", "provenance", "cases")


def _slug(value: str) -> str:
    # Lowercase avoids two names aliasing on case-insensitive filesystems.
    if not isinstance(value, str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,79}", value):
        raise ProjectError("Workspace identifier must use lowercase letters, digits, '-' or '_'")
    return value


def _read(path: Path, keys: set[str]) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise ProjectError(f"Cannot read workspace record {path}: {error}") from error
    fields(value, keys | {"schema_version"}, keys | {"schema_version"}, "workspace record")
    schema_version(value)
    return value


def _write(path: Path, value: dict[str, Any]) -> None:
    with path.open("xb") as handle:
        handle.write(json_bytes({"schema_version": 1, **value}))


def _protect(root: Path, excluded: list[Path]) -> None:
    if not excluded:
        raise ProjectError("At least one explicit protected legacy directory is required")
    for path in excluded:
        other = path.resolve()
        if root.is_relative_to(other) or other.is_relative_to(root):
            raise ProjectError(f"Workspace would overlap protected directory: {other}")


def _private_tree(root: Path) -> None:
    """Reject filesystem aliases anywhere in the managed data tree before use."""
    def unreadable(error: OSError) -> None:
        raise ProjectError(f"Cannot inspect workspace subtree: {error.filename}") from error

    for directory, subdirs, files in os.walk(root, followlinks=False, onerror=unreadable):
        for name in [*subdirs, *files]:
            path = Path(directory) / name
            info = path.lstat()
            if stat.S_ISLNK(info.st_mode):
                raise ProjectError(f"Links are forbidden in organism workspaces: {path}")
            if stat.S_ISREG(info.st_mode) and info.st_nlink != 1:
                raise ProjectError(f"Hard links are forbidden in organism workspaces: {path}")
            if not stat.S_ISREG(info.st_mode) and not stat.S_ISDIR(info.st_mode):
                raise ProjectError(f"Special files are forbidden in organism workspaces: {path}")


def _find_root(path: Path) -> Path | None:
    return next((parent for parent in (path, *path.parents)
                 if (parent / "workspace.json").is_file()), None)


@dataclass(frozen=True)
class OrganismWorkspace:
    """Managed private storage; registering an organism does not approve a medium."""

    root: Path
    config: dict[str, Any]

    @classmethod
    def load(cls, directory: Path) -> OrganismWorkspace:
        """Validate the workspace boundary, legacy exclusions and absence of aliases."""
        root = Path(directory).resolve()
        config = _read(root / "workspace.json", {"workspace_id", "protected_roots"})
        text(config["workspace_id"], "workspace identity")
        paths = config["protected_roots"]
        if not isinstance(paths, list) or not all(isinstance(p, str) and Path(p).is_absolute() for p in paths):
            raise ProjectError("Protected roots must be an explicit list of absolute directories")
        _protect(root, [Path(p) for p in paths])
        if _find_root(root.parent) is not None:
            raise ProjectError("Organism workspaces cannot be nested")
        _private_tree(root)
        if not (root / "organisms").is_dir():
            raise ProjectError("Workspace organism directory is missing")
        return cls(root, config)

    def _current(self) -> OrganismWorkspace:
        current = self.load(self.root)
        if current.config != self.config:
            raise ProjectError("Workspace definition changed during execution")
        return current

    def add_program(self, organism_id: str, name: str, strain: str, program_id: str) -> Path:
        """Reserve a new program with private intake, models, results and case storage."""
        self._current()
        organism_id, program_id = _slug(organism_id), _slug(program_id)
        identity = {"organism_id": organism_id, "name": text(name, "organism name"),
                    "strain": text(strain, "strain")}
        organism_dir = self.root / "organisms" / organism_id
        record = organism_dir / "organism.json"
        if organism_dir.exists():
            previous = _read(record, set(identity))
            if previous != {"schema_version": 1, **identity}:
                raise ProjectError("Registered organism identity differs from requested identity")
        else:
            organism_dir.mkdir()
            _write(record, identity)
            (organism_dir / "projects").mkdir()
        target = organism_dir / "projects" / program_id
        if target.exists():
            raise ProjectError(f"Program already exists: {target}")
        target.mkdir()
        for folder in PROGRAM_DIRS:
            (target / folder).mkdir()
        _write(target / "program.json", {"workspace_id": self.config["workspace_id"],
                                        "organism_id": organism_id, "program_id": program_id})
        return target

    def program_path(self, organism_id: str, program_id: str) -> Path:
        """Return an existing program only after verifying its ownership record."""
        self._current()
        organism_id, program_id = _slug(organism_id), _slug(program_id)
        target = self.root / "organisms" / organism_id / "projects" / program_id
        actual = _read(target / "program.json", {"workspace_id", "organism_id", "program_id"})
        expected = {"schema_version": 1, "workspace_id": self.config["workspace_id"],
                    "organism_id": organism_id, "program_id": program_id}
        if actual != expected:
            raise ProjectError("Program ownership differs from its workspace layout")
        if any(not (target / folder).is_dir() for folder in PROGRAM_DIRS):
            raise ProjectError("Program storage directory is missing")
        return target

    def case_path(self, organism_id: str, program_id: str, case_id: str) -> Path:
        """Derive the case location; callers cannot supply a shared output directory."""
        return self.program_path(organism_id, program_id) / "cases" / _slug(case_id)


def create_workspace(directory: Path, *, protected_roots: list[Path]) -> OrganismWorkspace:
    """Create a fresh namespace outside all explicit legacy campaign directories."""
    original = Path(directory).absolute()
    target = original.resolve()
    excluded = [Path(p).resolve() for p in protected_roots]
    _protect(target, excluded)
    if _find_root(target.parent) is not None:
        raise ProjectError("Organism workspaces cannot be nested")
    if original.is_symlink() or target.exists():
        raise ProjectError(f"Workspace directory already exists: {target}")
    target.mkdir(parents=True)
    (target / "organisms").mkdir()
    _write(target / "workspace.json", {"workspace_id": str(uuid4()),
                                      "protected_roots": sorted({str(p) for p in excluded})})
    return OrganismWorkspace.load(target)


def case_binding(target: Path, organism: Organism, sources: list[Path] | None = None) -> dict[str, str] | None:
    """Validate ownership and source locality for a managed case, or detect standalone use."""
    root = _find_root(target.absolute()) or _find_root(target.resolve())
    if root is None:
        return None
    workspace = OrganismWorkspace.load(root)
    parts = target.resolve().relative_to(workspace.root).parts
    if len(parts) != 6 or parts[0] != "organisms" or parts[2] != "projects" or parts[4] != "cases":
        raise ProjectError("Managed case must follow the organism/projects/program/cases/case layout")
    organism_id, program_id, case_id = parts[1], parts[3], parts[5]
    workspace.case_path(organism_id, program_id, case_id)
    identity = _read(workspace.root / "organisms" / organism_id / "organism.json",
                     {"organism_id", "name", "strain"})
    if (organism.id, organism.name, organism.strain) != (identity["organism_id"], identity["name"], identity["strain"]):
        raise ProjectError("Case organism identity differs from registered organism identity")
    program = workspace.program_path(organism_id, program_id)
    if sources is not None:
        allowed = [program / folder for folder in ("incoming", "evidence", "models")]
        for source in sources:
            if not any(source.resolve().is_relative_to(folder) for folder in allowed):
                raise ProjectError(f"Managed case inputs must be program-local in incoming, evidence or models: {source}")
    return {"workspace_id": workspace.config["workspace_id"], "organism_id": organism_id,
            "program_id": program_id, "case_id": case_id}


def verify_case_binding(root: Path, organism: Organism, expected: Any) -> None:
    """Detect a moved, detached or incorrectly registered case before scientific access."""
    actual = case_binding(root, organism)
    if actual != expected:
        raise ProjectError("Frozen case workspace binding differs from its current location")
