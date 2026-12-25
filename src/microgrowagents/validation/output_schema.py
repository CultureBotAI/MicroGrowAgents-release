"""
Output schema validation for experimental analysis pipelines.

This module defines the expected output structure for:
1. Analysis outputs (absolute and relative modes)
2. Clustering outputs (absolute and relative modes)
3. Dual analysis pipelines (both modes together)

Directory Naming Schema:
    {output_base}/{source_data_id}_experimental_analysis_{mode}/
    {output_base}/{source_data_id}_experimental_analysis_clustering_{mode}/

File Naming Schema:
    {file_prefix}_{file_type}_{mode}.{ext}

Where:
    - source_data_id: Identifier from source data directory name
    - mode: "absolute" or "relative"
    - file_prefix: Source data ID with "plate_designs_" removed
    - file_type: Type of output file
    - ext: File extension (tsv, pdf, png, csv, txt)
"""

import shutil
import subprocess
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field

import yaml


@dataclass
class ValidationResult:
    """Result of output validation."""

    valid: bool
    directory: Path
    mode: str
    expected_files: List[str]
    found_files: List[str]
    missing_files: List[str]
    unexpected_files: List[str]
    manifest_path: Optional[Path] = None
    linkml_errors: List[str] = field(default_factory=list)

    def __str__(self) -> str:
        """Human-readable validation result."""
        status = "✓ VALID" if self.valid else "✗ INVALID"
        lines = [
            f"\n{status}: {self.directory.name} ({self.mode} mode)",
            f"  Expected: {len(self.expected_files)} files",
            f"  Found:    {len(self.found_files)} files",
        ]

        if self.missing_files:
            lines.append(f"  Missing ({len(self.missing_files)}):")
            for f in self.missing_files:
                lines.append(f"    - {f}")

        if self.unexpected_files:
            lines.append(f"  Unexpected ({len(self.unexpected_files)}):")
            for f in self.unexpected_files:
                lines.append(f"    - {f}")

        if self.linkml_errors:
            lines.append(f"  LinkML errors ({len(self.linkml_errors)}):")
            for e in self.linkml_errors:
                lines.append(f"    - {e}")

        return "\n".join(lines)


SCHEMA_PATH = (
    Path(__file__).resolve().parent.parent
    / "schema"
    / "experimental_analysis_outputs_schema.yaml"
)


def _annotation(pv, key: str) -> str:
    """Return the value of a LinkML annotation, or empty string if missing."""
    ann = (pv.annotations or {}).get(key)
    return ann.value if ann is not None else ""


@lru_cache(maxsize=1)
def _schema_view():
    """Load the experimental analysis outputs LinkML schema once."""
    from linkml_runtime.utils.schemaview import SchemaView

    return SchemaView(str(SCHEMA_PATH))


def _build_analysis_patterns(mode: str) -> List[str]:
    """Derive analysis-output filename patterns from PlotType + DataFileType.

    Each enum value tagged with annotation ``analysis_output: "true"`` becomes
    one or more ``{prefix}_<suffix>.<ext>`` entries. Plot types fan out to PNG
    and PDF; data types may also emit additional files declared via the
    ``extra_files`` annotation (e.g. ``processed_data_raw``).
    """
    sv = _schema_view()
    patterns: List[str] = []

    data_enum = sv.get_enum("DataFileType")
    for pv in data_enum.permissible_values.values():
        if _annotation(pv, "analysis_output") != "true":
            continue
        suffix = _annotation(pv, "suffix_template").format(mode=mode)
        ext = _annotation(pv, "extension") or "tsv"
        patterns.append(f"{{prefix}}_{suffix}.{ext}")
        for extra in filter(None, _annotation(pv, "extra_files").split(",")):
            patterns.append(f"{{prefix}}_{extra.strip()}.{ext}")

    plot_enum = sv.get_enum("PlotType")
    image_enum = sv.get_enum("ImageFormat")
    image_exts = [
        _annotation(pv, "extension")
        for pv in image_enum.permissible_values.values()
        if _annotation(pv, "extension")
    ]
    for pv in plot_enum.permissible_values.values():
        if _annotation(pv, "analysis_output") != "true":
            continue
        suffix = _annotation(pv, "suffix_template")
        for ext in image_exts:
            patterns.append(f"{{prefix}}_{suffix}.{ext}")

    return sorted(patterns)


def _build_clustering_patterns(mode: str) -> List[str]:
    """Derive clustering-output filename patterns from ClusteringFileType."""
    # mode currently does not change clustering filenames; kept for symmetry
    # with ``_build_analysis_patterns`` so callers always pass it.
    del mode
    sv = _schema_view()
    patterns: List[str] = []
    enum = sv.get_enum("ClusteringFileType")
    for pv in enum.permissible_values.values():
        suffix = _annotation(pv, "suffix_template")
        ext = _annotation(pv, "extension")
        patterns.append(f"{{prefix}}_{suffix}.{ext}")
    return sorted(patterns)


# Expected file patterns for analysis outputs (derived from the schema)
EXPECTED_ANALYSIS_FILES: Dict[str, List[str]] = {
    "absolute": _build_analysis_patterns("absolute"),
    "relative": _build_analysis_patterns("relative"),
}

# Expected file patterns for clustering outputs (derived from the schema)
EXPECTED_CLUSTERING_FILES: Dict[str, List[str]] = {
    "absolute": _build_clustering_patterns("absolute"),
    "relative": _build_clustering_patterns("relative"),
}


def _data_file_type_for(filename: str) -> Optional[str]:
    """Map an analysis-output filename to its DataFileType permissible value."""
    sv = _schema_view()
    data_enum = sv.get_enum("DataFileType")
    for name, pv in data_enum.permissible_values.items():
        if _annotation(pv, "analysis_output") != "true":
            continue
        suffix = _annotation(pv, "suffix_template")
        # filename comes in as "<prefix>_<suffix>.<ext>"; check prefix-stripped tail
        tail = filename.rsplit(".", 1)[0]
        if tail.endswith("_" + suffix.format(mode="absolute")) or tail.endswith(
            "_" + suffix.format(mode="relative")
        ):
            return name
        for extra in filter(None, _annotation(pv, "extra_files").split(",")):
            if tail.endswith("_" + extra.strip()):
                return name
    return None


def _plot_type_for(filename: str) -> Tuple[Optional[str], Optional[str]]:
    """Map an analysis-output filename to (PlotType value, ImageFormat value)."""
    sv = _schema_view()
    plot_enum = sv.get_enum("PlotType")
    ext = filename.rsplit(".", 1)[-1].lower()
    fmt = "PNG" if ext == "png" else "PDF" if ext == "pdf" else None
    if fmt is None:
        return None, None
    tail = filename.rsplit(".", 1)[0]
    for name, pv in plot_enum.permissible_values.items():
        if _annotation(pv, "analysis_output") != "true":
            continue
        suffix = _annotation(pv, "suffix_template")
        if tail.endswith("_" + suffix):
            return name, fmt
    return None, fmt


def build_analysis_manifest(
    analysis_dir: Path,
    mode: str,
    source_data_id: str,
    measurement_type: str = "OD600",
) -> Dict:
    """Build an ``AnalysisOutput`` manifest dict for the directory.

    The dict is shaped to match the LinkML ``AnalysisOutput`` class so it can
    be validated with ``linkml-validate``. Only files that the schema knows
    about are included; checksum manifests, optimization subdirs, and other
    bookkeeping artifacts are intentionally skipped (the file-presence check
    surfaces those separately as ``unexpected_files``).
    """
    data_files: List[Dict] = []
    visualization_files: List[Dict] = []

    for entry in sorted(analysis_dir.iterdir()):
        if not entry.is_file():
            continue
        ftype = _data_file_type_for(entry.name)
        if ftype is not None:
            data_files.append({"file_type": ftype, "file_path": entry.name})
            continue
        ptype, fmt = _plot_type_for(entry.name)
        if ptype is not None and fmt is not None:
            visualization_files.append(
                {"plot_type": ptype, "file_path": entry.name, "format": fmt}
            )

    return {
        "mode": mode,
        "measurement_type": measurement_type,
        "data_files": data_files,
        "visualization_files": visualization_files,
    }


def write_analysis_manifest(
    analysis_dir: Path,
    mode: str,
    source_data_id: str,
    measurement_type: str = "OD600",
) -> Path:
    """Emit an ``analysis_manifest.yaml`` describing the directory contents."""
    manifest = build_analysis_manifest(
        analysis_dir, mode=mode, source_data_id=source_data_id,
        measurement_type=measurement_type,
    )
    manifest_path = analysis_dir / "analysis_manifest.yaml"
    with manifest_path.open("w") as fh:
        yaml.safe_dump(manifest, fh, sort_keys=False)
    return manifest_path


def run_linkml_validate(
    manifest_path: Path,
    target_class: str = "AnalysisOutput",
) -> List[str]:
    """Run ``linkml-validate`` on a manifest. Returns a list of error strings.

    An empty list means the manifest validates against the schema. If
    ``linkml-validate`` is not installed the function returns a single
    informational entry and leaves validation as a best-effort signal.
    """
    if shutil.which("linkml-validate") is None:
        return ["linkml-validate not installed (pip install linkml)"]

    try:
        result = subprocess.run(
            [
                "linkml-validate",
                "-s", str(SCHEMA_PATH),
                "-C", target_class,
                str(manifest_path),
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
    except subprocess.TimeoutExpired:
        return ["linkml-validate timed out after 30s"]

    if result.returncode == 0:
        return []
    # linkml-validate writes errors to stdout; combine both streams.
    raw = (result.stdout or "") + (result.stderr or "")
    errors = [line.strip() for line in raw.splitlines() if line.strip()]
    return errors or [f"linkml-validate exited {result.returncode}"]


def extract_file_prefix(directory: Path, source_data_id: str) -> str:
    """
    Extract file prefix from source data ID.

    File prefix has "plate_designs_" removed from source_data_id.

    Args:
        directory: Analysis output directory
        source_data_id: Source data identifier

    Returns:
        File prefix for output files

    Examples:
        >>> extract_file_prefix(Path("outputs/plate_designs_v10_results_experimental_analysis_absolute"),
        ...                     "plate_designs_v10_results")
        'v10_results'

        >>> extract_file_prefix(Path("outputs/test_data_experimental_analysis_relative"),
        ...                     "test_data")
        'test_data'
    """
    # Remove "plate_designs_" prefix if present
    if source_data_id.startswith("plate_designs_"):
        return source_data_id.replace("plate_designs_", "", 1)
    return source_data_id


def validate_analysis_outputs(
    analysis_dir: Path,
    mode: str,
    source_data_id: str | None = None,
    emit_manifest: bool = True,
    run_linkml: bool = True,
    measurement_type: str = "OD600",
) -> ValidationResult:
    """
    Validate that analysis directory contains all expected files.

    Args:
        analysis_dir: Path to analysis output directory
        mode: Analysis mode ("absolute" or "relative")
        source_data_id: Optional source data ID (auto-detected if not provided)
        emit_manifest: If True, write analysis_manifest.yaml describing contents
        run_linkml: If True (and emit_manifest), validate the manifest against
            the LinkML schema with linkml-validate
        measurement_type: MeasurementType enum value (OD600, Nd_uM, Abs660)
            recorded in the emitted manifest

    Returns:
        ValidationResult with validation details

    Raises:
        ValueError: If mode is not "absolute" or "relative"
        FileNotFoundError: If analysis_dir does not exist

    Examples:
        >>> result = validate_analysis_outputs(
        ...     Path("outputs/plate_designs_v10_results_experimental_analysis_absolute"),
        ...     mode="absolute"
        ... )
        >>> result.valid
        True
    """
    if mode not in ["absolute", "relative"]:
        raise ValueError(f"Invalid mode: {mode}. Must be 'absolute' or 'relative'")

    if not analysis_dir.exists():
        raise FileNotFoundError(f"Analysis directory not found: {analysis_dir}")

    # Auto-detect source_data_id from directory name
    if source_data_id is None:
        # Extract from directory name pattern: {source_data_id}_experimental_analysis_{mode}
        dir_name = analysis_dir.name
        suffix = f"_experimental_analysis_{mode}"
        if dir_name.endswith(suffix):
            source_data_id = dir_name[:-len(suffix)]
        else:
            raise ValueError(f"Cannot extract source_data_id from directory name: {dir_name}")

    # Get file prefix
    file_prefix = extract_file_prefix(analysis_dir, source_data_id)

    # Generate expected file list
    expected_patterns = EXPECTED_ANALYSIS_FILES[mode]
    expected_files = [p.format(prefix=file_prefix) for p in expected_patterns]

    # Get actual files in directory
    actual_files = [f.name for f in analysis_dir.iterdir() if f.is_file()]

    # Compare
    expected_set = set(expected_files)
    actual_set = set(actual_files)

    missing = sorted(expected_set - actual_set)
    unexpected = sorted(actual_set - expected_set)
    found = sorted(expected_set & actual_set)

    manifest_path = None
    linkml_errors: List[str] = []
    if emit_manifest:
        manifest_path = write_analysis_manifest(
            analysis_dir,
            mode=mode,
            source_data_id=source_data_id,
            measurement_type=measurement_type,
        )
        if run_linkml:
            linkml_errors = run_linkml_validate(
                manifest_path, target_class="AnalysisOutput"
            )

    # The "linkml-validate not installed" entry is informational, not a real
    # validation failure — only fail validity if the tool ran and reported
    # actual errors.
    blocking_errors = [
        e for e in linkml_errors if not e.startswith("linkml-validate not installed")
    ]
    return ValidationResult(
        valid=(len(missing) == 0 and not blocking_errors),
        directory=analysis_dir,
        mode=mode,
        expected_files=expected_files,
        found_files=found,
        missing_files=missing,
        unexpected_files=unexpected,
        manifest_path=manifest_path,
        linkml_errors=linkml_errors,
    )


def validate_clustering_outputs(
    clustering_dir: Path,
    mode: str,
    source_data_id: str | None = None
) -> ValidationResult:
    """
    Validate that clustering directory contains all expected files.

    Args:
        clustering_dir: Path to clustering output directory
        mode: Analysis mode ("absolute" or "relative")
        source_data_id: Optional source data ID (auto-detected if not provided)

    Returns:
        ValidationResult with validation details

    Raises:
        ValueError: If mode is not "absolute" or "relative"
        FileNotFoundError: If clustering_dir does not exist

    Examples:
        >>> result = validate_clustering_outputs(
        ...     Path("outputs/plate_designs_v10_results_experimental_analysis_clustering_absolute"),
        ...     mode="absolute"
        ... )
        >>> result.valid
        True
        >>> len(result.expected_files)
        3
    """
    if mode not in ["absolute", "relative"]:
        raise ValueError(f"Invalid mode: {mode}. Must be 'absolute' or 'relative'")

    if not clustering_dir.exists():
        raise FileNotFoundError(f"Clustering directory not found: {clustering_dir}")

    # Auto-detect source_data_id from directory name
    if source_data_id is None:
        # Extract from directory name pattern: {source_data_id}_experimental_analysis_clustering_{mode}
        dir_name = clustering_dir.name
        suffix = f"_experimental_analysis_clustering_{mode}"
        if dir_name.endswith(suffix):
            source_data_id = dir_name[:-len(suffix)]
        else:
            raise ValueError(f"Cannot extract source_data_id from directory name: {dir_name}")

    # Get file prefix
    file_prefix = extract_file_prefix(clustering_dir, source_data_id)

    # Generate expected file list
    expected_patterns = EXPECTED_CLUSTERING_FILES[mode]
    expected_files = [p.format(prefix=file_prefix) for p in expected_patterns]

    # Get actual files in directory
    actual_files = [f.name for f in clustering_dir.iterdir() if f.is_file()]

    # Compare
    expected_set = set(expected_files)
    actual_set = set(actual_files)

    missing = sorted(expected_set - actual_set)
    unexpected = sorted(actual_set - expected_set)
    found = sorted(expected_set & actual_set)

    return ValidationResult(
        valid=(len(missing) == 0),
        directory=clustering_dir,
        mode=mode,
        expected_files=expected_files,
        found_files=found,
        missing_files=missing,
        unexpected_files=unexpected,
    )


def validate_dual_analysis_outputs(
    output_base: Path,
    source_data_id: str
) -> Dict[str, ValidationResult]:
    """
    Validate complete dual analysis pipeline outputs.

    Checks all four output directories:
    1. Absolute analysis
    2. Absolute clustering
    3. Relative analysis
    4. Relative clustering

    Args:
        output_base: Base output directory
        source_data_id: Source data identifier

    Returns:
        Dictionary mapping directory type to ValidationResult:
        - "analysis_absolute": Absolute analysis validation
        - "clustering_absolute": Absolute clustering validation
        - "analysis_relative": Relative analysis validation
        - "clustering_relative": Relative clustering validation

    Examples:
        >>> results = validate_dual_analysis_outputs(
        ...     Path("outputs"),
        ...     "plate_designs_v10_results"
        ... )
        >>> all(r.valid for r in results.values())
        True
        >>> len(results)
        4
    """
    results = {}

    # Validate absolute analysis
    abs_analysis = output_base / f"{source_data_id}_experimental_analysis_absolute"
    if abs_analysis.exists():
        results["analysis_absolute"] = validate_analysis_outputs(
            abs_analysis, mode="absolute", source_data_id=source_data_id
        )

    # Validate absolute clustering
    abs_clustering = output_base / f"{source_data_id}_experimental_analysis_clustering_absolute"
    if abs_clustering.exists():
        results["clustering_absolute"] = validate_clustering_outputs(
            abs_clustering, mode="absolute", source_data_id=source_data_id
        )

    # Validate relative analysis
    rel_analysis = output_base / f"{source_data_id}_experimental_analysis_relative"
    if rel_analysis.exists():
        results["analysis_relative"] = validate_analysis_outputs(
            rel_analysis, mode="relative", source_data_id=source_data_id
        )

    # Validate relative clustering
    rel_clustering = output_base / f"{source_data_id}_experimental_analysis_clustering_relative"
    if rel_clustering.exists():
        results["clustering_relative"] = validate_clustering_outputs(
            rel_clustering, mode="relative", source_data_id=source_data_id
        )

    return results


def print_validation_summary(results: Dict[str, ValidationResult]) -> None:
    """
    Print human-readable validation summary.

    Args:
        results: Dictionary of validation results from validate_dual_analysis_outputs
    """
    print("\n" + "="*80)
    print("DUAL ANALYSIS OUTPUT VALIDATION")
    print("="*80)

    all_valid = all(r.valid for r in results.values())

    for key, result in results.items():
        print(result)

    print("\n" + "="*80)
    if all_valid:
        print("✓ ALL OUTPUTS VALID")
    else:
        invalid_count = sum(1 for r in results.values() if not r.valid)
        print(f"✗ {invalid_count}/{len(results)} OUTPUTS INVALID")
    print("="*80 + "\n")
