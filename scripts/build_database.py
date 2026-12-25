#!/usr/bin/env python3
"""Build every database stage privately, verify, then publish a new file (#1023)."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

CODE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CODE_ROOT / "src"))

from microgrowagents.database.loader import require_new_database  # noqa: E402
from microgrowagents.database.sheet_sources import (  # noqa: E402
    frozen_cmm_sheets,
    tracked_publications_tab,
)


def run_stage(label: str, command: list[str], root: Path) -> None:
    """Run one existing loader to completion in the explicit input root."""
    print(f"Building database: {label}", flush=True)
    subprocess.run(command, cwd=root, check=True)


def _require_closed_candidate(candidate: Path) -> None:
    wal = candidate.with_name(candidate.name + ".wal")
    if (not candidate.is_file() or candidate.is_symlink()
            or wal.exists() or wal.is_symlink()):
        raise ValueError("Candidate must be a regular database with no remaining WAL")


def _reservation_signature(info: os.stat_result) -> tuple[int, ...]:
    return (info.st_dev, info.st_ino, info.st_mode, info.st_size,
            info.st_mtime_ns, info.st_ctime_ns)


def _check_wal_reservation(wal: Path, descriptor: int, identity: tuple[int, ...]) -> None:
    """Refuse changed or replaced reservations without following foreign links."""
    if (_reservation_signature(wal.lstat()) != identity
            or _reservation_signature(os.fstat(descriptor)) != identity):
        raise FileExistsError(f"WAL reservation changed; preserving it for inspection: {wal}")


def _publish_candidate(candidate: Path, target: Path) -> None:
    """Reserve the WAL namespace and exclusively link a closed candidate (#1098).

    A directory reservation prevents ordinary file writers from truncating the
    marker in place. Other writers must remain stopped: this is not an atomic
    DB/WAL transaction or protection against actors removing our reservation.
    """
    wal = target.with_name(target.name + ".wal")
    wal.mkdir(mode=0o700)
    identity = _reservation_signature(wal.lstat())
    # If opening fails, retain the reservation rather than guess at ownership.
    descriptor = os.open(wal, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        try:
            _check_wal_reservation(wal, descriptor, identity)
            os.link(candidate, target)
        finally:
            publication_error = sys.exc_info()[1]
            try:
                _check_wal_reservation(wal, descriptor, identity)
                wal.rmdir()
            except OSError as cleanup_error:
                if publication_error is None:
                    raise
                print(f"WAL reservation cleanup failed; retained for inspection: {cleanup_error}",
                      file=sys.stderr)
    finally:
        os.close(descriptor)


def build_database(root: Path, database: Path | None = None) -> Path:
    """Keep all writers off the destination and publish only a verified candidate.

    The final file is created exclusively while the WAL path is reserved.
    Other database writers must remain stopped throughout this operation.
    """
    root = root.resolve()
    target = database if database is not None else Path("data/processed/microgrow.duckdb")
    if not target.is_absolute():
        target = root / target
    require_new_database(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".microgrow-build-", dir=target.parent) as directory:
        candidate = Path(directory) / "microgrow.duckdb"
        python = sys.executable
        scripts = CODE_ROOT / "scripts"
        raw = root / "data/raw"
        run_stage("media", [python, "-c",
            "import sys; from microgrowagents.database.loader import load_data; "
            "load_data(data_dir=sys.argv[1], db_path=sys.argv[2], require_new=True)",
            str(raw), str(candidate)], root)
        # Preserve the historical stage order and exact KG source selection.
        kg_paths = [f"data/raw/kg_microbe_core/merged-kg_{kind}.tsv" for kind in ("nodes", "edges")]
        run_stage("kg-pins", [python, str(scripts / "hash_kg_artifacts.py"), "verify",
            "--root", str(root), "--manifest", str(root / "kg_artifacts_manifest.json"),
            "--paths", *kg_paths], root)
        run_stage("kg", [python, "-c",
            "import sys; from pathlib import Path; from microgrowagents.kg.loader import KGLoader; "
            "loader = KGLoader(Path(sys.argv[1])); "
            "loader.load_kg_microbe(Path(sys.argv[2]), Path(sys.argv[3]), build_hierarchies=True); "
            "loader.close()",
            str(candidate), *(str(root / name) for name in kg_paths)], root)
        run_stage("genomes", [python, str(scripts / "load_genomes.py"),
            "--db-path", str(candidate)], root)
        am1 = root / "data/processed/bakta_annotations/SAMN02604258/SAMN02604258.json"
        if am1.is_file():
            run_stage("am1", [python, str(scripts / "import_am1_bakta_annotations.py"),
                "--bakta-json", str(am1), "--db-path", str(candidate)], root)
        else:
            print("AM1 Bakta JSON is not distributed; skipping unavailable local import (#1038).")
        sheets = root / "data/sheets_cmm"
        extra_tabs: list[str] = []
        if sheets.exists() or sheets.is_symlink():
            if not sheets.is_dir():
                raise ValueError("Existing local sheet path is not a directory: " + str(sheets))
            if not (sheets / "EXPORT_MANIFEST.json").is_file():
                print("Local sheet export has no manifest; loading available files without refreshing (#1039).")
        else:
            sheets = frozen_cmm_sheets(root)
            extra_tabs = ["--extra-tsv", str(tracked_publications_tab(root))]
            print("Using the 16 pinned CMM sheet TSVs and the tracked publications tab; "
                  "publication full texts remain excluded (#1039).")
        run_stage("sheets", [python, str(scripts / "load_sheets.py"),
            "--collection-id", "cmm", "--sheets-dir", str(sheets), *extra_tabs,
            "--database", str(candidate)], root)
        _require_closed_candidate(candidate)
        run_stage("verify", [python, str(scripts / "verify_db_tables.py"),
            "--database", str(candidate)], root)
        _require_closed_candidate(candidate)
        require_new_database(target)
        _publish_candidate(candidate, target)
    print(f"Published verified database: {target}")
    return target


def main(argv: list[str] | None = None) -> int:
    """Build using explicit input/destination paths and fail without replacement."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="Input repository root")
    parser.add_argument("--database", type=Path, help="New destination, relative to root if not absolute")
    args = parser.parse_args(argv)
    try:
        build_database(args.root, args.database)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"{type(error).__name__}: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
