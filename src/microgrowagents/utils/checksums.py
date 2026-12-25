"""Utilities for computing and verifying SHA256 checksums of input data.

This module provides cryptographic verification of input data reproducibility
per bbop-skills Criterion 4. It computes SHA256 checksums for experimental
datasets and stores them in multiple locations:

1. Provenance manifest (`.claude/provenance/sessions/*/manifest.yaml`)
2. Output directory (`outputs/*/input_data_checksums.json`)
3. Central manifest (`data/checksums.txt`)

Design based on existing MD5 pattern from analysis_output_validator.py but
upgraded to SHA256 for better security and industry standard compliance.

Examples:
    Compute checksums for a data directory:

    >>> from pathlib import Path
    >>> data_dir = Path("data/experimental/plate_designs_v10_results")
    >>> checksums = compute_directory_checksums(data_dir)
    >>> checksums["total_files"]  # doctest: +SKIP
    3

    Verify checksums:

    >>> result = verify_checksums(data_dir, checksums["checksums"])  # doctest: +SKIP
    >>> result["valid"]  # doctest: +SKIP
    True

    Save to JSON manifest:

    >>> output_file = Path("outputs/checksums.json")
    >>> save_checksums_manifest(checksums, output_file)  # doctest: +SKIP
"""

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def compute_sha256(file_path: Path, chunk_size: int = 4096) -> str:
    """Compute SHA256 checksum for a single file.

    Uses chunked reading to handle large files efficiently. Chunk size of 4KB
    provides good balance between memory usage and performance.

    Args:
        file_path: Path to file to hash
        chunk_size: Size of chunks to read (default 4096 bytes)

    Returns:
        Lowercase hexadecimal SHA256 hash string (64 characters)

    Raises:
        FileNotFoundError: If file does not exist

    Examples:
        >>> from tempfile import NamedTemporaryFile
        >>> with NamedTemporaryFile(mode='w', delete=False) as f:
        ...     _ = f.write("Hello, world!\\n")
        ...     temp_path = Path(f.name)
        >>> compute_sha256(temp_path)  # doctest: +ELLIPSIS
        'd9014c4624844aa5bac314773d6b689ad467fa4e1d1a50a1b8a99d5a95f72ff5'
        >>> temp_path.unlink()
    """
    sha256_hash = hashlib.sha256()

    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(chunk_size), b""):
            sha256_hash.update(chunk)

    return sha256_hash.hexdigest()


def compute_directory_checksums(data_dir: Path) -> dict[str, Any]:
    """Compute SHA256 checksums for all TSV and CSV files in a directory.

    Recursively scans directory for .tsv and .csv files and computes checksums
    with metadata (size, modification time). Returns structured manifest suitable
    for saving to JSON or recording in provenance.

    Args:
        data_dir: Directory containing data files

    Returns:
        Dictionary with structure:
        {
            "data_dir": str,
            "checksums": {
                "relative/path/file.tsv": {
                    "sha256": str,
                    "size_bytes": int,
                    "mtime": str (ISO 8601)
                },
                ...
            },
            "total_files": int,
            "total_size_bytes": int,
            "timestamp": str (ISO 8601)
        }

    Examples:
        >>> from tempfile import TemporaryDirectory
        >>> with TemporaryDirectory() as tmpdir:
        ...     tmp_path = Path(tmpdir)
        ...     _ = (tmp_path / "plate1.tsv").write_text("col1\\tcol2\\n1\\t2\\n")
        ...     _ = (tmp_path / "plate2.csv").write_text("col1,col2\\n3,4\\n")
        ...     result = compute_directory_checksums(tmp_path)
        ...     print(result["total_files"])
        ...     print(len(result["checksums"]))
        2
        2
    """
    data_dir = Path(data_dir)
    checksums: dict[str, dict[str, Any]] = {}
    total_size = 0

    # Find all TSV and CSV files recursively
    for pattern in ("**/*.tsv", "**/*.csv"):
        for file_path in data_dir.glob(pattern):
            if file_path.is_file():
                # Compute checksum
                sha256 = compute_sha256(file_path)

                # Get file metadata
                stat = file_path.stat()
                size_bytes = stat.st_size
                mtime = datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat()

                # Store with relative path
                relative_path = file_path.relative_to(data_dir)
                checksums[str(relative_path)] = {
                    "sha256": sha256,
                    "size_bytes": size_bytes,
                    "mtime": mtime,
                }

                total_size += size_bytes

    return {
        "data_dir": str(data_dir),
        "checksums": checksums,
        "total_files": len(checksums),
        "total_size_bytes": total_size,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def verify_checksums(
    data_dir: Path, expected_checksums: dict[str, dict[str, Any]]
) -> dict[str, Any]:
    """Verify checksums of files in directory against expected values.

    Checks that:
    1. All expected files exist
    2. SHA256 checksums match expected values
    3. Reports extra files (not in expected) as warnings

    Args:
        data_dir: Directory containing data files
        expected_checksums: Expected checksums dict (from compute_directory_checksums)

    Returns:
        Dictionary with structure:
        {
            "valid": bool,
            "verified_files": list[str],
            "errors": list[str],
            "warnings": list[str]
        }

    Examples:
        >>> from tempfile import TemporaryDirectory
        >>> with TemporaryDirectory() as tmpdir:
        ...     tmp_path = Path(tmpdir)
        ...     _ = (tmp_path / "test.tsv").write_text("test data")
        ...     checksums = compute_directory_checksums(tmp_path)
        ...     result = verify_checksums(tmp_path, checksums["checksums"])
        ...     print(result["valid"])
        True
    """
    data_dir = Path(data_dir)
    verified_files: list[str] = []
    errors: list[str] = []
    warnings: list[str] = []

    # Check each expected file
    for relative_path, metadata in expected_checksums.items():
        file_path = data_dir / relative_path
        expected_hash = metadata["sha256"]

        # Check file exists
        if not file_path.exists():
            errors.append(f"File not found: {relative_path}")
            continue

        # Compute current checksum
        try:
            current_hash = compute_sha256(file_path)

            # Compare checksums
            if current_hash == expected_hash:
                verified_files.append(relative_path)
            else:
                errors.append(
                    f"Checksum mismatch for {relative_path}: "
                    f"expected {expected_hash}, got {current_hash}"
                )
        except Exception as e:
            errors.append(f"Error verifying {relative_path}: {e}")

    # Check for extra files (not in expected checksums)
    actual_files = set()
    for pattern in ("**/*.tsv", "**/*.csv"):
        for file_path in data_dir.glob(pattern):
            if file_path.is_file():
                relative_path = str(file_path.relative_to(data_dir))
                actual_files.add(relative_path)

    extra_files = actual_files - set(expected_checksums.keys())
    for extra_file in sorted(extra_files):
        warnings.append(f"Extra file found (not in expected checksums): {extra_file}")

    return {
        "valid": len(errors) == 0,
        "verified_files": verified_files,
        "errors": errors,
        "warnings": warnings,
    }


def save_checksums_manifest(checksums: dict[str, Any], output_path: Path) -> None:
    """Save checksums manifest to JSON file.

    Creates a pretty-printed JSON file for human readability. Suitable for
    storing in output directory alongside analysis results.

    Args:
        checksums: Checksums dictionary from compute_directory_checksums()
        output_path: Path to output JSON file

    Examples:
        >>> from tempfile import TemporaryDirectory
        >>> with TemporaryDirectory() as tmpdir:
        ...     tmp_path = Path(tmpdir)
        ...     _ = (tmp_path / "test.tsv").write_text("data")
        ...     checksums = compute_directory_checksums(tmp_path)
        ...     output_file = tmp_path / "checksums.json"
        ...     save_checksums_manifest(checksums, output_file)
        ...     print(output_file.exists())
        True
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, "w") as f:
        json.dump(checksums, f, indent=2, sort_keys=True)


def validate_checksum_manifest(path: Path) -> Path:
    """Refuse existing destinations that are not this module's checksum log."""
    path = Path(path)
    if path.exists():
        with path.open("rb") as source:
            first_line = source.readline(83).rstrip(b"\r\n")
        if first_line != b"=" * 80:
            raise ValueError(f"Refusing to append: {path} is not a checksum log")
    return path


#: Names the checksum log to append to when a caller gives no explicit path. The
#: provenance replay runner sets it for every step, so a replay writes its block to a
#: scratch file and never to the shared ``data/checksums.txt`` (#2225, #2231, #2233).
CHECKSUM_MANIFEST_ENV = "MGA_CHECKSUM_MANIFEST"


def central_manifest_path(manifest_path: Path | None = None) -> Path:
    """Where a checksum block goes: an explicit path, else the variable, else the default.

    The default is ``data/checksums.txt`` under the project root this module is installed
    from, which is the checkout only for an editable install (#2233). An empty variable
    counts as unset.
    """
    if manifest_path is not None:
        return Path(manifest_path)
    named = os.environ.get(CHECKSUM_MANIFEST_ENV)
    if named:
        return Path(named)
    # This module is src/microgrowagents/utils/checksums.py in the project.
    return Path(__file__).parent.parent.parent.parent / "data" / "checksums.txt"


def append_to_central_manifest(
    checksums: dict[str, Any], manifest_path: Path | None = None
) -> None:
    """Append checksums to central manifest file.

    Appends a human-readable record of checksums to the central manifest file
    (data/checksums.txt). This provides a historical audit trail of all
    checksummed datasets.

    Format:
        ================================================================================
        Timestamp: 2026-02-19T12:00:00+00:00
        Data Directory: /path/to/data
        Total Files: 3
        Total Size: 1234 bytes
        --------------------------------------------------------------------------------
        file1.tsv (100 bytes):
          SHA256: abc123...
        file2.tsv (200 bytes):
          SHA256: def456...
        ================================================================================

    Args:
        checksums: Checksums dictionary from compute_directory_checksums()
        manifest_path: Path to central manifest file (default: the path named in
            ``MGA_CHECKSUM_MANIFEST``, else data/checksums.txt; see
            ``central_manifest_path``)

    Examples:
        >>> from tempfile import TemporaryDirectory
        >>> with TemporaryDirectory() as tmpdir:
        ...     tmp_path = Path(tmpdir)
        ...     _ = (tmp_path / "test.tsv").write_text("data")
        ...     checksums = compute_directory_checksums(tmp_path)
        ...     manifest_file = tmp_path / "checksums.txt"
        ...     append_to_central_manifest(checksums, manifest_file)
        ...     print("SHA256" in manifest_file.read_text())
        True
    """
    manifest_path = validate_checksum_manifest(central_manifest_path(manifest_path))
    manifest_path.parent.mkdir(parents=True, exist_ok=True)

    # Format human-readable entry
    lines = [
        "=" * 80,
        f"Timestamp: {checksums['timestamp']}",
        f"Data Directory: {checksums['data_dir']}",
        f"Total Files: {checksums['total_files']}",
        f"Total Size: {checksums['total_size_bytes']} bytes",
        "-" * 80,
    ]

    # List each file with checksum
    for filename, metadata in sorted(checksums["checksums"].items()):
        size = metadata["size_bytes"]
        sha256 = metadata["sha256"]
        lines.append(f"{filename} ({size} bytes):")
        lines.append(f"  SHA256: {sha256}")

    lines.append("=" * 80)
    lines.append("")  # Blank line between entries

    # Append to manifest file
    with open(manifest_path, "a") as f:
        f.write("\n".join(lines))


def _project_root() -> Path:
    """Return the repository root (four levels up from this module)."""
    return Path(__file__).parent.parent.parent.parent


def compute_paths_checksums(
    patterns: list[str],
    root: Path | None = None,
    exclude: list[str] | None = None,
) -> dict[str, Any]:
    """Compute SHA256 checksums for a curated set of files given as glob patterns.

    Unlike :func:`compute_directory_checksums` (which scans one directory for
    ``.csv``/``.tsv``), this hashes an explicit, curated list of files of *any*
    extension, addressed by glob patterns relative to a project root. It is meant
    for a stable, verifiable provenance manifest of the manuscript's curated input
    data (ingredient CSV, reference maps, LinkML schema, DOI corrections).

    A single ``combined_sha256`` fingerprint over the sorted per-file hashes is
    included so a whole input set can be cited with one hash (e.g. in a methods
    section). Paths are recorded relative to ``root`` so the manifest is portable.

    Args:
        patterns: Glob patterns relative to ``root`` (e.g. ``["data/raw/*.csv"]``).
        root: Directory the patterns are relative to (default: repository root).
        exclude: Glob patterns subtracted from the matched set. Needed because a manifest
            whose stated scope is "files we received" cannot be expressed by inclusion
            alone once anything generated lands in the same directory — see
            ROUND2_PRIMARY_EXCLUDES in scripts/hash_input_data.py, where an adapter writes
            a marker beside the delivered data (issue #93).

    Returns:
        Manifest dict with keys ``root``, ``patterns``, ``checksums``
        (``{relpath: {"sha256", "size_bytes", "mtime"}}``), ``total_files``,
        ``total_size_bytes``, ``combined_sha256``, and ``timestamp``.

    Examples:
        >>> from tempfile import TemporaryDirectory
        >>> with TemporaryDirectory() as tmpdir:
        ...     root = Path(tmpdir)
        ...     _ = (root / "a.csv").write_text("x")
        ...     _ = (root / "b.yaml").write_text("y")
        ...     m = compute_paths_checksums(["*.csv", "*.yaml"], root=root)
        ...     print(m["total_files"], len(m["combined_sha256"]))
        2 64

        Exclusions are subtracted after matching, so the include patterns keep their
        simple form:

        >>> from tempfile import TemporaryDirectory
        >>> with TemporaryDirectory() as tmpdir:
        ...     root = Path(tmpdir)
        ...     _ = (root / "delivered.csv").write_text("x")
        ...     _ = (root / ".measurement_type").write_text("Nd_uM")
        ...     m = compute_paths_checksums(
        ...         ["*", ".*"], root=root, exclude=[".measurement_type"]
        ...     )
        ...     print(sorted(m["checksums"]))
        ['delivered.csv']
    """
    root = Path(root) if root is not None else _project_root()
    checksums: dict[str, dict[str, Any]] = {}
    total_size = 0

    # Expand patterns, de-duplicating files matched by more than one pattern.
    matched: set[Path] = set()
    for pattern in patterns:
        for file_path in sorted(root.glob(pattern)):
            if file_path.is_file():
                matched.add(file_path)

    # Subtract exclusions AFTER matching, so the include patterns stay readable. A
    # manifest that claims to list only what was received cannot express that by
    # inclusion alone once anything generated lands in the same tree.
    for pattern in exclude or []:
        matched -= {p for p in root.glob(pattern) if p.is_file()}

    for file_path in sorted(matched):
        stat = file_path.stat()
        relative_path = str(file_path.relative_to(root))
        checksums[relative_path] = {
            "sha256": compute_sha256(file_path),
            "size_bytes": stat.st_size,
            "mtime": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat(),
        }
        total_size += stat.st_size

    # Fingerprint: hash of the sorted "relpath  sha256" lines. Deterministic and
    # independent of mtime/size, so it changes only when file *content* changes.
    fingerprint_src = "\n".join(
        f"{relpath}  {meta['sha256']}" for relpath, meta in sorted(checksums.items())
    )
    combined = hashlib.sha256(fingerprint_src.encode("utf-8")).hexdigest()

    return {
        "root": str(root),
        "patterns": list(patterns),
        # Persisted so the manifest is SELF-DESCRIBING. verify_paths_checksums recomputes
        # the fingerprint by re-globbing `patterns`; without the exclusions recorded here
        # it would re-include the very files compute left out and report a fingerprint
        # mismatch on an intact set — which is exactly what happened the first time an
        # exclusion was added (issue #93).
        "exclude": list(exclude or []),
        "checksums": checksums,
        "total_files": len(checksums),
        "total_size_bytes": total_size,
        "combined_sha256": combined,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def load_input_availability(path: Path) -> dict[str, dict[str, Any]]:
    """Read separately tracked distribution exceptions without changing any pin."""
    data = json.loads(path.read_text())
    if (not isinstance(data, dict) or type(data.get("schema_version")) is not int
            or data.get("schema_version") != 1 or not isinstance(data.get("files"), dict)):
        raise ValueError("Unsupported input availability metadata")
    entries: dict[str, dict[str, Any]] = data["files"]

    def relative(value: Any) -> None:
        if not isinstance(value, str) or not value:
            raise ValueError("Availability paths must be nonempty strings")
        candidate = Path(value)
        if candidate.is_absolute() or ".." in candidate.parts:
            raise ValueError("Availability paths must stay inside the repository")

    def digest(value: Any) -> None:
        if (not isinstance(value, str) or len(value) != 64
                or any(char not in "0123456789abcdef" for char in value)):
            raise ValueError("Availability metadata requires a SHA256 pin")

    for name, entry in entries.items():
        relative(name)
        if not isinstance(entry, dict):
            raise ValueError(f"Availability entry must be a mapping: {name}")
        if (not isinstance(entry.get("status"), str)
                or entry.get("status") not in {"withheld", "unavailable"}
                or not isinstance(entry.get("reason"), str) or not entry["reason"].strip()):
            raise ValueError(f"Availability status and reason are required: {name}")
        digest(entry.get("sha256", ""))
        if "derivative" in entry:
            derivative = entry["derivative"]
            if not isinstance(derivative, dict):
                raise ValueError(f"Availability derivative must be a mapping: {name}")
            for key in ("path", "record_path"):
                relative(derivative.get(key))
            for key in ("sha256", "record_sha256"):
                digest(derivative.get(key))
    return entries


def unavailable_input_status(
    relative_path: str, expected_sha256: str, root: Path,
    availability: dict[str, dict[str, Any]],
) -> dict[str, Any] | None:
    """Describe an approved absence and check its separately pinned public derivative."""
    entry = availability.get(relative_path)
    if entry is None:
        return None
    if entry["sha256"] != expected_sha256:
        raise ValueError(f"Availability pin disagrees with the immutable manifest: {relative_path}")
    result = {"status": entry["status"], "reason": entry["reason"],
              "derivative_state": None, "derivative_path": None,
              "derivative_missing": [], "derivative_drifted": [], "derivative_unreadable": []}
    derivative = entry.get("derivative")
    if derivative:
        result["derivative_path"] = derivative["path"]
        for name, pin in (("path", "sha256"), ("record_path", "record_sha256")):
            rel = derivative[name]
            path = root / rel
            try:
                if path.is_symlink() or (path.exists() and not path.is_file()):
                    result["derivative_drifted"].append(rel)
                elif not path.exists():
                    result["derivative_missing"].append(rel)
                elif compute_sha256(path) != derivative[pin]:
                    result["derivative_drifted"].append(rel)
            except OSError:
                result["derivative_unreadable"].append(rel)
        result["derivative_state"] = (
            "drifted" if result["derivative_drifted"] else
            "unreadable" if result["derivative_unreadable"] else
            "missing" if result["derivative_missing"] else "available"
        )
    return result


def verify_paths_checksums(
    manifest: dict[str, Any], root: Path | None = None,
    availability: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Verify current files against a manifest from :func:`compute_paths_checksums`.

    Recomputes the SHA256 of every file listed in the manifest and compares it to
    the recorded value. Reports content mismatches and missing files. Does **not**
    modify any file — verification only.

    Args:
        manifest: Manifest dict produced by :func:`compute_paths_checksums`.
        root: Directory the manifest's relative paths resolve against (default:
            the ``root`` recorded in the manifest, else the repository root).

    Returns:
        Dict with ``valid`` (bool), ``verified_files`` (list), ``mismatched``
        (list), ``missing`` (list), ``unavailable`` (approved absences),
        ``unlisted`` (unexpected glob matches), and ``combined_sha256_matches``
        (bool, or None when an original is absent and the fingerprint is not checkable).

    Examples:
        >>> from tempfile import TemporaryDirectory
        >>> with TemporaryDirectory() as tmpdir:
        ...     root = Path(tmpdir)
        ...     _ = (root / "a.csv").write_text("x")
        ...     m = compute_paths_checksums(["*.csv"], root=root)
        ...     verify_paths_checksums(m, root=root)["valid"]
        True
    """
    if root is not None:
        base = Path(root)
    elif manifest.get("root"):
        base = Path(manifest["root"])
    else:
        base = _project_root()

    verified_files: list[str] = []
    mismatched: list[str] = []
    missing: list[str] = []
    unreadable: list[str] = []
    unavailable: dict[str, dict[str, Any]] = {}
    original_absent = False
    current_hashes: dict[str, str] = {}

    for relative_path, meta in manifest["checksums"].items():
        file_path = base / relative_path
        status = unavailable_input_status(relative_path, meta["sha256"], base, availability or {})
        if status:
            mismatched.extend(status["derivative_drifted"])
            unreadable.extend(status["derivative_unreadable"])
        try:
            if not file_path.exists() and not file_path.is_symlink():
                original_absent = True
                if status:
                    unavailable[relative_path] = status
                    missing.extend(status["derivative_missing"])
                else:
                    missing.append(relative_path)
                continue
            if not file_path.is_file():
                mismatched.append(relative_path)
                continue
            current = compute_sha256(file_path)
            current_hashes[relative_path] = current
            (verified_files if current == meta["sha256"] else mismatched).append(relative_path)
        except OSError:
            unreadable.append(relative_path)

    # Glob discovery is independent of gitignore, including unexpected local inputs.
    # Keep the recorded exclusions; availability never removes a file from this scope.
    matched = {str(path.relative_to(base)) for pattern in manifest.get("patterns", [])
               for path in base.glob(pattern) if path.is_file() or path.is_symlink()}
    excluded = {str(path.relative_to(base)) for pattern in manifest.get("exclude", [])
                for path in base.glob(pattern) if path.is_file() or path.is_symlink()}
    matched -= excluded
    unlisted = sorted(matched - set(manifest["checksums"]))
    combined_matches: bool | None = None
    if not original_absent and not unreadable and len(current_hashes) == len(manifest["checksums"]):
        fingerprint = "\n".join(f"{name}  {current_hashes[name]}" for name in sorted(matched)
                                if name in current_hashes)
        combined_matches = (not unlisted and hashlib.sha256(fingerprint.encode()).hexdigest()
                            == manifest.get("combined_sha256"))

    return {
        "valid": not (mismatched or missing or unreadable or unlisted) and combined_matches is not False,
        "verified_files": verified_files,
        "mismatched": mismatched,
        "missing": missing,
        "unavailable": unavailable,
        "unlisted": unlisted,
        "unreadable": unreadable,
        "combined_sha256_matches": combined_matches,
    }
