#!/usr/bin/env python3
"""Automated setup for new MicroGrowAgents collaborators.

Checks environment, downloads data, builds the database, and verifies
the installation is ready for use.

Usage:
    uv run python scripts/setup_collaborator.py
    uv run python scripts/setup_collaborator.py --skip-download  # code-only check
    uv run python scripts/setup_collaborator.py --extract-only   # extract tarballs
    uv run python scripts/setup_collaborator.py --public-only    # public data only
"""

import argparse
from contextlib import ExitStack
import errno
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import uuid
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent
DATA_DIR = REPO_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"

# Minimum data files required for basic operation
REQUIRED_DATA = {
    "data/raw/mp_medium_ingredient_properties.csv": "MP medium ingredient properties",
}

# Optional but recommended data
RECOMMENDED_DATA = {
    "data/raw/compound_mappings_strict_final.tsv": "Chemical compound mappings",
    "data/experimental": "Experimental plate reader data (v10)",
    "data/designs/MP_latinhypercube": "Plate design files",
    "data/pdfs": "Research paper PDFs",
    "data/processed/models/cobrapy": "SBML metabolic models",
}

# Tarballs (downloaded into data/raw/ by kghub-downloader) and where their
# contents should land after extraction. Keys are filenames produced by the
# download YAMLs; values are extraction destinations relative to REPO_ROOT.
TARBALL_DESTINATIONS = {
    # Each archive is built with `tar.add(src_dir, arcname=src_dir.name)` in
    # scripts/upload_to_gdrive.py, so the top-level directory is preserved.
    # Pick the destination so that <dest>/<src_dir.name>/ matches the
    # repo layout the rest of the code expects.
    "kg_microbe_core.tar.gz": "data/raw",
    # 2026-01-24 snapshot — the graph round-1 DESIGN generation saw (the v10 design
    # was generated 2026-01-30, before the 01-31 snapshot existed). Extracts to
    # kg_microbe_core_2026-01-24/ so it cannot collide with the 01-31 tarball above.
    "kg_microbe_core_2026-01-24.tar.gz": "data/raw",
    "mediadive_transform.tar.gz": "data/raw",
    # NOTE: mediadive_ingredient_concentrations was historically named .tar.gz on
    # Google Drive but the file is plain TSV — download.yaml's local_name is now
    # mediadive_ingredient_concentrations.tsv and the file goes directly to data/raw/
    # via the downloader, no extraction step needed.
    "bakta_annotations.tar.gz": "data/processed",
    "bakta_annotations_am1.tar.gz": "data/processed",
    "models_am1.tar.gz": "data/processed",        # contains models/ at top
    "pdfs_am1.tar.gz": "data",                     # contains pdfs/ at top
    "designs.tar.gz": "data",                      # contains designs/ at top
    "experimental.tar.gz": "data",                 # contains experimental/ at top
    "v10_experimental_analysis_absolute.tar.gz": "outputs",
    "v10_experimental_analysis_relative.tar.gz": "outputs",
    "v10_experimental_analysis_clustering_absolute.tar.gz": "outputs",
    "v10_experimental_analysis_clustering_relative.tar.gz": "outputs",
    "v10_asezuran_experimental_analysis_absolute.tar.gz": "outputs",
    "v10_asezuran_experimental_analysis_relative.tar.gz": "outputs",
    "recommendations.tar.gz": "outputs",
    "v10_growth_improvement.tar.gz": "outputs",
    "cofactor_analysis.tar.gz": "outputs",
}

# Non-tarball single files (downloaded into data/raw/ by kghub-downloader) that
# need to be moved to their final repo path on extraction. Keys are filenames
# produced by download YAMLs; values are full repo-relative destination paths.
SINGLE_FILE_DESTINATIONS = {
    "microgrow.duckdb": "data/processed/microgrow.duckdb",
    # The embeddings are downloaded into data/raw/ but every consumer — and
    # kg_artifacts_manifest.json, which verifies them — expects data/embeddings/.
    # Without these entries a fresh clone ends up with the files present but in the
    # wrong place, which fails silently: the code reports a missing embedding rather
    # than a misplaced one.
    "DeepWalkSkipGramEnsmallen_degreenorm_embedding_512_2026-02-01_05_54_01.tsv.gz": (
        "data/embeddings/DeepWalkSkipGramEnsmallen_degreenorm_embedding_512"
        "_2026-02-01_05_54_01.tsv.gz"
    ),
    "DeepWalkSkipGramEnsmallen_degreenorm_embedding_512_v2_2026-04-25_20_44_08.tsv.gz": (
        "data/embeddings/DeepWalkSkipGramEnsmallen_degreenorm_embedding_512_v2"
        "_2026-04-25_20_44_08.tsv.gz"
    ),
}


def check_python() -> bool:
    """Check Python version is 3.10+."""
    v = sys.version_info
    ok = v >= (3, 10)
    status = "OK" if ok else "FAIL"
    print(f"  [{status}] Python {v.major}.{v.minor}.{v.micro} (need >=3.10)")
    return ok


def check_tool(name: str, version_flag: str = "--version") -> bool:
    """Check if a CLI tool is installed."""
    path = shutil.which(name)
    if path:
        print(f"  [OK] {name} found at {path}")
        return True
    print(f"  [MISSING] {name} not found in PATH")
    return False


def check_uv_sync() -> bool:
    """Check if uv sync has been run."""
    venv = REPO_ROOT / ".venv"
    if venv.exists():
        print("  [OK] Virtual environment exists at .venv/")
        return True
    print("  [MISSING] No .venv/ — run 'uv sync --group dev'")
    return False


def check_data_files() -> dict:
    """Check which data files are present."""
    results = {}
    print("\n  Required data:")
    for path_str, desc in REQUIRED_DATA.items():
        p = REPO_ROOT / path_str
        exists = p.exists()
        status = "OK" if exists else "MISSING"
        print(f"    [{status}] {desc} ({path_str})")
        results[path_str] = exists

    print("\n  Recommended data:")
    for path_str, desc in RECOMMENDED_DATA.items():
        p = REPO_ROOT / path_str
        exists = p.exists() and (p.is_file() or any(p.iterdir()))
        status = "OK" if exists else "MISSING"
        print(f"    [{status}] {desc} ({path_str})")
        results[path_str] = exists

    return results


def check_database() -> bool:
    """Check if DuckDB database exists."""
    db_path = DATA_DIR / "processed" / "microgrow.duckdb"
    if db_path.is_symlink() and not db_path.exists():
        raise FileExistsError(
            f"Database path is a dangling symlink: {db_path}. Resolve it before "
            "setup; keep the database and any microgrow.duckdb.wal together."
        )
    if db_path.exists():
        size_mb = db_path.stat().st_size / 1024 / 1024
        print(f"  [OK] DuckDB database ({size_mb:.0f} MB)")
        return True
    print("  [MISSING] DuckDB database — run 'just build-db'")
    return False


def run_download_yaml(config: str) -> bool:
    """Invoke the kghub-downloader CLI for a single YAML config."""
    config_path = REPO_ROOT / config
    if not config_path.exists():
        print(f"  [SKIP] {config} not found")
        return False

    print(f"\n  Downloading data using {config}...")
    result = subprocess.run(
        ["uv", "run", "downloader", config, "--output-dir", "data/raw"],
        cwd=REPO_ROOT,
    )
    return result.returncode == 0


def run_download(public_only: bool = False) -> bool:
    """Run kghub-downloader for the framework + project data YAMLs.

    By default this fetches both the framework data (download.yaml) and the
    BER-CMM-AM1 project data (download_ber_cmm_am1.yaml), which together cover
    every required and recommended dataset. ``public_only`` restricts to the
    public-only YAML (no Google Drive auth).
    """
    if public_only:
        return run_download_yaml("download_public.yaml")

    overall_ok = True
    for config in ("download.yaml", "download_ber_cmm_am1.yaml"):
        if not run_download_yaml(config):
            overall_ok = False
    return overall_ok


def _file_sha256(path: Path) -> str:
    """Hash a database without opening DuckDB or changing its state."""
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _keep_existing_database(source: Path, destination: Path) -> None:
    """Explain why both the installed state and the downloaded file are retained."""
    comparison = "SHA256 comparison unavailable for this database path"
    if destination.is_file() and not destination.is_symlink():
        try:
            same = _file_sha256(source) == _file_sha256(destination)
        except OSError as error:
            comparison = f"SHA256 comparison unavailable: {error}"
        else:
            comparison = f"SHA256 {'identical' if same else 'different'}"
    print(f"  [KEEP] Existing database or WAL retained ({comparison}).")
    print(f"         Download retained at {source}.")
    print("         To adopt it, stop database writers and move microgrow.duckdb and")
    print("         microgrow.duckdb.wal together outside data/raw/ and data/processed/.")
    print("         Keep the backup, then rerun `uv run python scripts/setup_collaborator.py --extract-only`.")
    print("         Adoption checks the download against download.yaml's sha256 pin.")


def _verify_database_download(source: Path) -> None:
    """Refuse stale cached bytes before adoption, using the download entry's pin."""
    import yaml

    manifest = REPO_ROOT / "download.yaml"
    with manifest.open() as stream:
        entries = yaml.safe_load(stream)
    if not isinstance(entries, list) or any(not isinstance(item, dict) for item in entries):
        raise ValueError(f"Invalid download.yaml resource list: {manifest}")
    snapshots = [item for item in entries if item.get("local_name") == "microgrow.duckdb"]
    if len(snapshots) != 1:
        raise ValueError("download.yaml must contain exactly one microgrow.duckdb entry")
    expected = snapshots[0].get("sha256")
    if not isinstance(expected, str) or re.fullmatch(r"[0-9a-f]{64}", expected) is None:
        raise ValueError("download.yaml microgrow.duckdb requires a lowercase 64-digit sha256 pin")
    actual = _file_sha256(source)
    if actual != expected:
        raise ValueError(
            f"Snapshot SHA256 mismatch at {source}: expected {expected} from download.yaml; "
            f"found {actual}. The cached download was retained. Move data/raw/microgrow.duckdb "
            "aside and rerun just download to fetch the selected snapshot. "
            "Do not change the pin to accept an older or modified file."
        )


def _install_new_database(source: Path, destination: Path) -> None:
    """Publish a first install exclusively, including across filesystem boundaries."""
    try:
        os.link(source, destination)
    except OSError as error:
        if error.errno != errno.EXDEV:
            raise
        # Stage on the destination filesystem, then publish with an exclusive
        # link. A concurrent install cannot be overwritten by this operation.
        staged = None
        try:
            with tempfile.NamedTemporaryFile(
                dir=destination.parent, prefix=".microgrow-download-", delete=False,
            ) as stream:
                staged = Path(stream.name)
                with source.open("rb") as downloaded:
                    shutil.copyfileobj(downloaded, stream)
            os.link(staged, destination)
        finally:
            if staged is not None:
                staged.unlink()
    source.unlink()


def _recommendation_destination(relative: Path, staged: Path | None) -> bool:
    """Reject links/conflicts; return whether an identical destination already exists."""
    target = REPO_ROOT
    for component in relative.parts:
        target /= component
        if target.is_symlink():
            raise FileExistsError(f"Refusing a recommendation destination symlink: {target}")
        if target.exists() and target != REPO_ROOT / relative and not target.is_dir():
            raise FileExistsError(f"Refusing a non-directory recommendation parent: {target}")
    if not target.exists():
        return False
    matches = (target.is_dir() if staged is None else
               target.is_file() and _file_sha256(target) == _file_sha256(staged))
    if not matches:
        raise FileExistsError(f"Refusing to overwrite a differing recommendation destination: {target}")
    return True


def _recommendation_directory(relative: Path, handles: ExitStack) -> int:
    """Hold no-follow descriptors for a canonical output directory and its parents."""
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    directory = os.open(REPO_ROOT, flags)
    handles.callback(os.close, directory)
    for component in relative.parts:
        try:
            os.mkdir(component, dir_fd=directory)
        except FileExistsError:
            pass
        try:
            directory = os.open(component, flags, dir_fd=directory)
        except OSError as error:
            if error.errno not in (errno.ELOOP, errno.ENOTDIR):
                raise
            raise FileExistsError(f"Refusing a changed recommendation parent: {relative}") from error
        handles.callback(os.close, directory)
    return directory


def _publish_recommendation(staged: Path, relative: Path) -> None:
    """Publish through held no-follow directory descriptors, never a changed parent."""
    with ExitStack() as handles:
        directory = _recommendation_directory(relative.parent, handles)
        temporary = f".recommendation-{uuid.uuid4().hex}"
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644, dir_fd=directory)
        try:
            with os.fdopen(descriptor, "wb") as output, staged.open("rb") as source:
                shutil.copyfileobj(source, output)
            os.link(temporary, relative.name, src_dir_fd=directory, dst_dir_fd=directory,
                    follow_symlinks=False)
            # If another process moved the held directory, do not report successful
            # installation at a canonical path that no longer points to it.
            if not _recommendation_destination(relative, staged):
                raise FileExistsError(f"Refusing a changed recommendation destination: {relative}")
        finally:
            os.unlink(temporary, dir_fd=directory)


def _install_recommendations(archive: Path) -> int:
    """Install regular recommendation files at canonical paths without replacing state.

    Stage and validate the whole archive before publication. Matching installed files
    keep their timestamps; differing files and symlinks fail. Old data/recommendations
    copies are neither read nor migrated. Recheck bytes on every run, ignoring markers.
    """
    if archive.is_symlink():
        raise FileExistsError(f"Refusing a recommendation archive symlink: {archive}")
    with tempfile.TemporaryDirectory(prefix=".recommendations-", dir=archive.parent) as scratch:
        payload: dict[Path, Path | None] = {}
        with tarfile.open(archive, "r:gz") as stream:
            for member in stream:
                relative = Path(member.name)
                if (relative.is_absolute() or ".." in relative.parts or not relative.parts
                        or relative.parts[0] != "recommendations"
                        or relative.as_posix() != member.name.rstrip("/")):
                    raise ValueError(f"Unexpected recommendation archive path: {member.name}")
                destination = Path("outputs") / relative
                if destination in payload:
                    raise ValueError(f"Duplicate recommendation archive path: {member.name}")
                if member.isdir():
                    payload[destination] = None
                elif member.isfile() and member.sparse is None and len(relative.parts) > 1:
                    staged_file = Path(scratch) / str(len(payload))
                    source = stream.extractfile(member)
                    if source is None:
                        raise ValueError(f"Unreadable recommendation archive member: {member.name}")
                    with source, staged_file.open("xb") as output:
                        shutil.copyfileobj(source, output)
                    payload[destination] = staged_file
                else:
                    raise ValueError(f"Recommendation archive requires regular files or directories: {member.name}")
        for relative, staged in payload.items():
            for parent in relative.parents:
                if parent in payload and payload[parent] is not None:
                    raise ValueError(f"Recommendation archive file is also a parent path: {parent}")
            _recommendation_destination(relative, staged)
        installed = 0
        for relative, staged in payload.items():
            if _recommendation_destination(relative, staged):
                continue
            if staged is None:
                with ExitStack() as handles:
                    _recommendation_directory(relative, handles)
                continue
            _publish_recommendation(staged, relative)
            installed += 1
        return installed


def extract_tarballs() -> int:
    """Extract any downloaded tarballs into their final destinations.

    Returns the number of archives extracted. Already-extracted tarballs are
    detected by checking the destination directory's mtime against the
    archive's mtime, so re-running is cheap. The curated-input bundle always
    verifies its exact member hashes and never overwrites differing local files.
    """
    if not RAW_DIR.exists():
        return 0

    extracted = 0
    curated_archive = RAW_DIR / "curated_inputs.tar.gz"
    if curated_archive.exists() or curated_archive.is_symlink():
        from microgrowagents.utils.curated_inputs import install_curated_bundle

        installed = install_curated_bundle(curated_archive, REPO_ROOT)
        print(f"  Curated inputs verified: {installed} new files installed; existing matching files retained.")
        extracted += int(installed > 0)

    frozen_archive = RAW_DIR / "frozen_supporting_artifacts.tar.gz"
    if frozen_archive.exists() or frozen_archive.is_symlink():
        from microgrowagents.utils.frozen_distribution import install_frozen_bundle

        installed = install_frozen_bundle(frozen_archive, REPO_ROOT)
        print(f"  Frozen supporting artifacts: installed {installed}; retained matching files")
        extracted += int(installed > 0)

    replay_archive = RAW_DIR / "matched_culture_replay_inputs.tar.gz"
    if replay_archive.exists() or replay_archive.is_symlink():
        from microgrowagents.utils.frozen_distribution import install_matched_culture_inputs

        installed = install_matched_culture_inputs(replay_archive, REPO_ROOT)
        print(f"  Matched-culture replay inputs: installed {installed}; retained matching files")
        extracted += int(installed > 0)

    for archive_name in ("round2_primary_sidecars.tar.gz", "frozen_redacted_views.tar.gz"):
        archive_path = RAW_DIR / archive_name
        if archive_path.exists() or archive_path.is_symlink():
            from microgrowagents.utils.frozen_distribution import (
                install_primary_sidecars,
                install_redacted_views,
            )

            installer = (install_primary_sidecars if archive_name == "round2_primary_sidecars.tar.gz"
                         else install_redacted_views)
            installed = installer(archive_path, REPO_ROOT)
            print(f"  {archive_name}: installed {installed}; retained matching files")
            extracted += int(installed > 0)
    for archive_name, dest_rel in TARBALL_DESTINATIONS.items():
        archive_path = RAW_DIR / archive_name
        if archive_name == "recommendations.tar.gz":
            if archive_path.exists() or archive_path.is_symlink():
                installed = _install_recommendations(archive_path)
                print(f"  Recommendations verified under outputs/recommendations: {installed} new files installed.")
                extracted += int(installed > 0)
            continue
        if not archive_path.exists():
            continue

        dest_dir = REPO_ROOT / dest_rel
        marker = dest_dir / f".extracted_{archive_name}"
        if marker.exists() and marker.stat().st_mtime >= archive_path.stat().st_mtime:
            continue

        # Defensive: gdown sometimes returns an HTML error page or the wrong
        # blob, which then fails the gzip header check. Catch that here and
        # surface a clear message rather than a stacktrace from tarfile.
        try:
            with open(archive_path, "rb") as fh:
                magic = fh.read(2)
            if magic != b"\x1f\x8b":
                print(
                    f"  [WARN] {archive_name} is not a gzip file "
                    f"(magic={magic!r}); skipping extraction. "
                    f"Likely a mislabeled or partial download — check sharing on the gdrive ID."
                )
                continue
        except OSError as e:
            print(f"  [WARN] cannot read {archive_name}: {e}; skipping.")
            continue

        dest_dir.mkdir(parents=True, exist_ok=True)
        print(f"  Extracting {archive_name} -> {dest_rel}/")
        # tarfile.data_filter is the safe extraction filter introduced in 3.12;
        # fall back gracefully on older runtimes.
        with tarfile.open(archive_path, "r:gz") as tar:
            try:
                tar.extractall(dest_dir, filter="data")
            except TypeError:
                tar.extractall(dest_dir)
        marker.touch()
        extracted += 1

    # Adopt first-time downloads at their final paths. An installed database
    # and its WAL are retained; even an identical new download stays in raw.
    # Reserve space for the approximately 3.4 GiB prebuilt and any retained copy.
    for src_name, dest_rel in SINGLE_FILE_DESTINATIONS.items():
        src = RAW_DIR / src_name
        dest = REPO_ROOT / dest_rel
        if not src.exists():
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        if src_name == "microgrow.duckdb":
            if src.is_symlink():
                raise FileExistsError(f"Refusing to install a database download symlink: {src}")
            wal = dest.with_name(dest.name + ".wal")
            if dest.exists() or dest.is_symlink() or wal.exists() or wal.is_symlink():
                _keep_existing_database(src, dest)
                continue
            _verify_database_download(src)
            try:
                _install_new_database(src, dest)
            except FileExistsError:
                _keep_existing_database(src, dest)
                continue
            print(f"  Installed {src_name} -> {dest_rel}")
            extracted += 1
            continue
        if dest.exists() and dest.stat().st_size == src.stat().st_size:
            # Same file already in place — drop the duplicate in data/raw.
            src.unlink()
            continue
        print(f"  Moving {src_name} -> {dest_rel}")
        shutil.move(str(src), str(dest))
        extracted += 1

    return extracted


def run_smoke_test() -> bool:
    """Run a minimal test to verify the installation."""
    print("\n  Running smoke test (pytest tests/test_simple.py)...")
    test_file = REPO_ROOT / "tests" / "test_simple.py"
    if not test_file.exists():
        # Fall back to any test
        result = subprocess.run(
            ["uv", "run", "pytest", "--co", "-q"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
        )
        if result.returncode == 0:
            lines = result.stdout.strip().split("\n")
            print(f"  [OK] {len(lines)} tests collected")
            return True
        print(f"  [WARN] Test collection failed: {result.stderr[:200]}")
        return False

    run = subprocess.run(
        ["uv", "run", "pytest", str(test_file), "-q"],
        cwd=REPO_ROOT,
    )
    return run.returncode == 0


def verify_kg_artifacts() -> bool:
    """Re-hash the KG snapshots and embeddings against their recorded checksums.

    Onboarding used to finish without ever checking these, so a fresh clone could
    end up with an artifact in the wrong place, or with a DIFFERENT embedding under
    the expected filename, and nothing would say so. That is not hypothetical: the
    download entry for the v2 embedding pointed at the 2026-02-01 file for months,
    delivering the wrong build under the right name. The two are not interchangeable
    — they yield 208,857 vs 208,811 node indexes.

    Absent artifacts are reported, not failed: a collaborator who skipped the large
    optional downloads has not done anything wrong.
    """
    manifest = REPO_ROOT / "kg_artifacts_manifest.json"
    if not manifest.exists():
        print("  [SKIP] kg_artifacts_manifest.json not found — nothing to verify against")
        return True
    result = subprocess.run(
        ["uv", "run", "python", "scripts/hash_kg_artifacts.py", "verify"],
        cwd=REPO_ROOT, capture_output=True, text=True,
    )
    out = (result.stdout or "") + (result.stderr or "")
    if result.returncode == 0:
        print("  [OK] KG snapshots and embeddings match their recorded checksums")
        return True
    if "MISSING" in out and "DRIFT" not in out:
        print("  [INFO] Some KG/embedding artifacts are not present locally "
              "(large optional downloads). Nothing is mismatched.")
        for line in out.splitlines():
            if line.strip().startswith("MISSING"):
                print(f"         {line.strip()}")
        return True
    print("  [FAIL] KG/embedding artifacts do NOT match their recorded checksums.")
    print("         A file is in the wrong place or is a different build than expected.")
    for line in out.splitlines()[:8]:
        if line.strip():
            print(f"         {line.rstrip()}")
    return False


def main():
    """Run collaborator setup checks and optional data download."""
    parser = argparse.ArgumentParser(description="MicroGrowAgents collaborator setup")
    parser.add_argument(
        "--skip-download", action="store_true",
        help="Skip data download (check environment only)",
    )
    parser.add_argument(
        "--public-only", action="store_true",
        help="Download public data only (no Google Drive auth)",
    )
    parser.add_argument(
        "--extract-only", action="store_true",
        help="Skip env checks and download; just extract any tarballs in data/raw",
    )
    args = parser.parse_args()

    if args.extract_only:
        from microgrowagents.utils.ingredient_cofactor_data import install_ingredient_cofactor_mapping

        n_mapping = install_ingredient_cofactor_mapping(REPO_ROOT)
        print(f"Historical ingredient mapping verified: {n_mapping} new file(s) installed.")
        n = extract_tarballs()
        print(f"Extracted {n} archive(s).")
        return

    print("=" * 60)
    print("MicroGrowAgents — Collaborator Setup")
    print("=" * 60)

    # Phase 1: Environment checks
    print("\n1. Environment checks")
    py_ok = check_python()
    uv_ok = check_tool("uv")
    just_ok = check_tool("just")
    git_ok = check_tool("git")
    sync_ok = check_uv_sync()

    if not py_ok or not uv_ok:
        print("\nCritical dependencies missing. Install Python 3.10+ and uv first.")
        sys.exit(1)

    if not sync_ok:
        print("\nRunning 'uv sync --group dev'...")
        subprocess.run(["uv", "sync", "--group", "dev"], cwd=REPO_ROOT)

    # Phase 2: Data checks
    print("\n2. Data inventory")
    from microgrowagents.utils.ingredient_cofactor_data import install_ingredient_cofactor_mapping

    n_mapping = install_ingredient_cofactor_mapping(REPO_ROOT)
    print(f"  Historical ingredient mapping verified: {n_mapping} new file(s) installed.")
    data_results = check_data_files()
    db_ok = check_database()

    missing_required = [k for k, v in data_results.items() if k in REQUIRED_DATA and not v]
    missing_recommended = [
        k for k, v in data_results.items() if k in RECOMMENDED_DATA and not v
    ]

    # Phase 3: Download if needed
    if not args.skip_download and (missing_required or missing_recommended):
        print("\n3. Data download")
        download_ok = run_download(public_only=args.public_only)
        if not download_ok:
            print("  [WARN] Download had issues — some data may be missing")
            print("         Ask the maintainer to share the Google Drive folder")

        # Extract any tarballs the downloader produced into data/raw/
        n_extracted = extract_tarballs()
        if n_extracted:
            print(f"  Extracted {n_extracted} archive(s) into project data dirs")
        # Re-check data inventory + database state after extraction (the adapter
        # may have just moved a pre-built microgrow.duckdb into data/processed/).
        data_results = check_data_files()
        missing_required = [k for k, v in data_results.items() if k in REQUIRED_DATA and not v]
        missing_recommended = [
            k for k, v in data_results.items() if k in RECOMMENDED_DATA and not v
        ]
        db_ok = check_database()

    # Phase 4: Build database if raw data present but DB missing
    if not db_ok:
        raw_csv = REPO_ROOT / "data" / "raw" / "mp_medium_ingredient_properties.csv"
        if raw_csv.exists():
            print("\n4. Building database")
            print("  Raw data found, building DuckDB...")
            subprocess.run(
                [sys.executable, str(REPO_ROOT / "scripts/build_database.py"),
                 "--root", str(REPO_ROOT)],
                cwd=REPO_ROOT, check=True,
            )
            db_ok = check_database()
    else:
        print("\n4. Database — already present (pre-built or moved by adapter)")

    # Phase 5: Smoke test
    print("\n5. Verification")
    run_smoke_test()
    kg_ok = verify_kg_artifacts()

    # Summary
    print("\n" + "=" * 60)
    print("Setup Summary")
    print("=" * 60)
    print(f"  Python:     {'OK' if py_ok else 'FAIL'}")
    print(f"  uv:         {'OK' if uv_ok else 'MISSING'}")
    print(f"  just:       {'OK' if just_ok else 'MISSING (optional)'}")
    print(f"  git:        {'OK' if git_ok else 'MISSING'}")
    print(f"  venv:       {'OK' if sync_ok else 'Created'}")
    print(f"  Database:   {'OK' if db_ok else 'MISSING — run just build-db'}")
    print(f"  KG/embeds:  {'OK' if kg_ok else 'NOT VERIFIED — see above'}")

    if missing_required:
        print("\n  MISSING REQUIRED DATA:")
        for k in missing_required:
            print(f"    - {REQUIRED_DATA[k]}")
        print("  Run 'just download' or ask maintainer for Google Drive access")

    if missing_recommended:
        print(f"\n  MISSING RECOMMENDED DATA ({len(missing_recommended)} items):")
        for k in missing_recommended:
            print(f"    - {RECOMMENDED_DATA[k]}")

    print("\n  Next steps:")
    print("    1. Read docs/GETTING_STARTED.md for full guide")
    print("    2. Read CLAUDE.md for development practices")
    print("    3. Run 'just test' to verify everything works")
    print()


if __name__ == "__main__":
    main()
