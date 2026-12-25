#!/usr/bin/env python3
"""Reject release archives that contain repository or local-only material."""

import argparse
from pathlib import Path, PurePosixPath
import tarfile
from typing import Iterable
import zipfile


# Hatch always includes the VCS ignore file in an sdist and does not permit
# excluding it. Everything else here is required to build or describe the package.
ALLOWED_SDIST_TOP_LEVEL = {
    ".gitignore",
    "LICENSE",
    "PKG-INFO",
    "README.md",
    "pyproject.toml",
    "src",
}
REQUIRED_SDIST_TOP_LEVEL = ALLOWED_SDIST_TOP_LEVEL
FORBIDDEN_PATH_PARTS = {
    ".claude",
    ".github",
    "data",
    "docs",
    "notes",
    "outreach",
    "outputs",
    "prompts",
    "provenance",
    "scripts",
    "tests",
}
TEMPORARY_SUFFIXES = (".bak", ".orig", ".rej", ".swp", ".swo", ".tmp")


def _unsafe_path(name: str) -> bool:
    """Return whether an archive member could escape its extraction root."""
    path = PurePosixPath(name)
    return path.is_absolute() or ".." in path.parts


def _temporary_path(path: PurePosixPath) -> bool:
    """Return whether any path component uses a temporary/backup suffix."""
    return any(part.endswith(TEMPORARY_SUFFIXES) or part.endswith("~") for part in path.parts)


def _validate_sdist_names(names: Iterable[str]) -> list[str]:
    """Validate normalized member names from one source distribution."""
    errors: list[str] = []
    paths = [PurePosixPath(name.rstrip("/")) for name in names if name.rstrip("/")]

    unsafe = sorted(str(path) for path in paths if _unsafe_path(str(path)))
    errors.extend(f"sdist contains unsafe member path: {path}" for path in unsafe)

    roots = {path.parts[0] for path in paths if path.parts and not _unsafe_path(str(path))}
    if len(roots) != 1:
        errors.append(f"sdist must have exactly one archive root, found {sorted(roots)}")
        return errors

    root = next(iter(roots))
    if not root.startswith("microgrowagents-"):
        errors.append(f"unexpected sdist archive root: {root}")

    relative_paths = [PurePosixPath(*path.parts[1:]) for path in paths if len(path.parts) > 1]
    top_levels = {path.parts[0] for path in relative_paths if path.parts}

    for top_level in sorted(top_levels - ALLOWED_SDIST_TOP_LEVEL):
        errors.append(f"sdist contains unexpected top-level path: {top_level}")

    for missing in sorted(REQUIRED_SDIST_TOP_LEVEL - top_levels):
        errors.append(f"sdist is missing required top-level path: {missing}")

    for path in relative_paths:
        if path.parts and path.parts[0] in FORBIDDEN_PATH_PARTS:
            errors.append(f"sdist contains forbidden top-level path: {path}")
        if _temporary_path(path):
            errors.append(f"sdist contains temporary/backup file: {path}")
        if (
            len(path.parts) >= 2
            and path.parts[0] == "src"
            and path.parts[1] != "microgrowagents"
        ):
            errors.append(f"sdist contains non-package content under src/: {path}")

    if not any(path.parts[:2] == ("src", "microgrowagents") for path in relative_paths):
        errors.append("sdist contains no src/microgrowagents package")

    return errors


def _validate_wheel_names(names: Iterable[str]) -> list[str]:
    """Validate normalized member names from one wheel."""
    errors: list[str] = []
    paths = [PurePosixPath(name.rstrip("/")) for name in names if name.rstrip("/")]

    for path in paths:
        if _unsafe_path(str(path)):
            errors.append(f"wheel contains unsafe member path: {path}")
            continue
        top_level = path.parts[0]
        is_dist_info = top_level.startswith("microgrowagents-") and top_level.endswith(
            ".dist-info"
        )
        if top_level != "microgrowagents" and not is_dist_info:
            errors.append(f"wheel contains unexpected top-level path: {top_level}")
        if top_level in FORBIDDEN_PATH_PARTS:
            errors.append(f"wheel contains forbidden top-level path: {path}")
        if _temporary_path(path):
            errors.append(f"wheel contains temporary/backup file: {path}")

    if not any(path.parts and path.parts[0] == "microgrowagents" for path in paths):
        errors.append("wheel contains no microgrowagents package")
    if not any(path.name == "METADATA" and path.parent.name.endswith(".dist-info") for path in paths):
        errors.append("wheel contains no dist-info/METADATA")
    if not any(
        path.name == "entry_points.txt" and path.parent.name.endswith(".dist-info")
        for path in paths
    ):
        errors.append("wheel contains no dist-info/entry_points.txt")

    return errors


def _inspect_sdist(path: Path) -> list[str]:
    """Read and validate one source distribution archive."""
    with tarfile.open(path, "r:gz") as archive:
        members = archive.getmembers()
    errors = _validate_sdist_names(member.name for member in members)
    errors.extend(
        f"sdist contains link member: {member.name}"
        for member in members
        if member.issym() or member.islnk()
    )
    return errors


def _inspect_wheel(path: Path) -> list[str]:
    """Read and validate one wheel archive."""
    with zipfile.ZipFile(path) as archive:
        return _validate_wheel_names(archive.namelist())


def validate_release_artifacts(dist_dir: Path) -> list[str]:
    """Return validation errors for the wheel and sdist in ``dist_dir``."""
    errors: list[str] = []
    sdists = sorted(dist_dir.glob("*.tar.gz"))
    wheels = sorted(dist_dir.glob("*.whl"))

    if len(sdists) != 1:
        errors.append(f"expected exactly one sdist (*.tar.gz), found {len(sdists)}")
    else:
        errors.extend(_inspect_sdist(sdists[0]))

    if len(wheels) != 1:
        errors.append(f"expected exactly one wheel (*.whl), found {len(wheels)}")
    else:
        errors.extend(_inspect_wheel(wheels[0]))

    return errors


def main() -> int:
    """Validate release archives and print a concise verdict."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dist_dir", type=Path, help="Directory containing one wheel and one sdist")
    args = parser.parse_args()

    errors = validate_release_artifacts(args.dist_dir)
    if errors:
        print("Release artifact validation FAILED:")
        for error in errors:
            print(f"  - {error}")
        return 1

    print("Release artifact validation passed: one allowlisted sdist and wheel.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
