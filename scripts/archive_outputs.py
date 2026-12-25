#!/usr/bin/env python3
"""
Archive old analysis outputs to compressed monthly archives.

This script implements Tier 2 (Temporary) artifact archival per the
artifact retention policy (docs/ARTIFACT_CLEANUP_POLICY.md).

Features:
- Archives outputs older than threshold to monthly .tar.gz files
- Removes originals after successful compression
- Reports compression ratio
- Validates archives before deletion

Usage:
    # Archive outputs older than 90 days
    python scripts/archive_outputs.py --older-than 90

    # Custom threshold
    python scripts/archive_outputs.py --older-than 30

    # Custom archive directory
    python scripts/archive_outputs.py --archive-dir archives/

Examples:
    >>> python scripts/archive_outputs.py
    Archiving 3 directories to archives/2025-11/
      - outputs/old_analysis_1/ (45 MB)
      - outputs/old_analysis_2/ (50 MB)
      - outputs/old_analysis_3/ (25 MB)
    Created archive: archives/2025-11/experimental_analysis.tar.gz (35 MB)
    Compression ratio: 71% (120 MB → 35 MB)
    Removed 3 original directories
"""

import argparse
import shutil
import sys
import tarfile
from datetime import datetime, timezone
from pathlib import Path


def get_directory_size(path: Path) -> int:
    """Get total size of directory in bytes."""
    total_size = 0
    for item in path.rglob("*"):
        if item.is_file():
            total_size += item.stat().st_size
    return total_size


def format_size(size_bytes: int) -> str:
    """Format size in human-readable format."""
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    elif size_bytes < 1024 * 1024 * 1024:
        return f"{size_bytes / (1024 * 1024):.1f} MB"
    else:
        return f"{size_bytes / (1024 * 1024 * 1024):.2f} GB"


def get_archive_month(dir_path: Path) -> str:
    """
    Get archive month (YYYY-MM) based on directory modification time.

    Args:
        dir_path: Directory path

    Returns:
        Month string in YYYY-MM format
    """
    mtime = datetime.fromtimestamp(dir_path.stat().st_mtime, tz=timezone.utc)
    return mtime.strftime("%Y-%m")


def archive_outputs(
    output_base: Path = Path("outputs"),
    archive_base: Path = Path("archives"),
    older_than_days: int = 90,
) -> dict:
    """
    Archive old outputs to monthly compressed archives.

    Args:
        output_base: Base output directory
        archive_base: Base archive directory
        older_than_days: Age threshold in days

    Returns:
        Dictionary with archival statistics
    """
    # Import cleanup script to find old directories
    sys.path.insert(0, str(Path(__file__).parent))
    from cleanup_old_outputs import find_old_analysis_dirs

    if not output_base.exists():
        return {
            "archived": 0,
            "total_size_before": 0,
            "total_size_after": 0,
            "errors": [f"Output directory not found: {output_base}"],
        }

    old_dirs = find_old_analysis_dirs(output_base, older_than_days)

    if not old_dirs:
        return {
            "archived": 0,
            "total_size_before": 0,
            "total_size_after": 0,
            "errors": [],
        }

    # Group by month
    by_month: dict[str, list[tuple[Path, int, int]]] = {}
    for dir_info in old_dirs:
        month = get_archive_month(dir_info[0])
        if month not in by_month:
            by_month[month] = []
        by_month[month].append(dir_info)

    total_size_before = 0
    total_size_after = 0
    archived_count = 0
    errors = []

    print(f"\n{'='*80}")
    print("Archive Old Outputs")
    print(f"{'='*80}\n")
    print(f"Threshold: {older_than_days} days")
    print(f"Found: {len(old_dirs)} directories in {len(by_month)} months\n")

    # Archive each month
    for month, month_dirs in sorted(by_month.items()):
        month_dir = archive_base / month
        month_dir.mkdir(parents=True, exist_ok=True)

        archive_name = f"experimental_analysis_{month.replace('-', '')}.tar.gz"
        archive_path = month_dir / archive_name

        print(f"📦 Archiving {len(month_dirs)} directories to {month}/")

        # Calculate month size
        month_size_before = sum(size for _, _, size in month_dirs)
        total_size_before += month_size_before

        # Create tar.gz archive
        try:
            with tarfile.open(archive_path, "w:gz") as tar:
                for dir_path, age_days, size_bytes in month_dirs:
                    rel_path = dir_path.relative_to(output_base.parent)
                    print(f"   Adding: {rel_path} ({format_size(size_bytes)})")
                    tar.add(dir_path, arcname=rel_path)

            # Get archive size
            archive_size = archive_path.stat().st_size
            total_size_after += archive_size

            # Report compression
            compression_ratio = (1 - archive_size / month_size_before) * 100
            print(f"\n   ✓ Created: {archive_path.name}")
            print(f"     Original: {format_size(month_size_before)}")
            print(f"     Compressed: {format_size(archive_size)}")
            print(f"     Compression: {compression_ratio:.1f}%\n")

            # Verify archive
            print("   🔍 Verifying archive...")
            if verify_archive(archive_path):
                print("   ✓ Archive verified\n")

                # Remove original directories
                print("   🗑️  Removing original directories...")
                for dir_path, _, _ in month_dirs:
                    try:
                        shutil.rmtree(dir_path)
                        archived_count += 1
                        print(f"   ✓ Removed: {dir_path.relative_to(output_base.parent)}")
                    except Exception as e:
                        errors.append(f"Failed to remove {dir_path}: {e}")
                        print(f"   ❌ Error removing {dir_path.name}: {e}")
                print()
            else:
                errors.append(f"Archive verification failed: {archive_path}")
                print("   ❌ Archive verification failed - originals NOT removed\n")

        except Exception as e:
            errors.append(f"Failed to create archive {archive_path}: {e}")
            print(f"   ❌ Error: {e}\n")

    print(f"{'='*80}\n")

    if archived_count > 0:
        overall_compression = (1 - total_size_after / total_size_before) * 100
        print("✅ Archival complete!")
        print(f"   Archived: {archived_count} directories")
        print(f"   Original size: {format_size(total_size_before)}")
        print(f"   Archive size: {format_size(total_size_after)}")
        print(f"   Overall compression: {overall_compression:.1f}%\n")
        print(f"   Archives saved to: {archive_base}/\n")
    else:
        print("⚠️  No directories were archived\n")

    if errors:
        print(f"⚠️  Errors: {len(errors)}")
        for error in errors:
            print(f"   - {error}")
        print()

    return {
        "archived": archived_count,
        "total_size_before": total_size_before,
        "total_size_after": total_size_after,
        "compression_ratio": (1 - total_size_after / total_size_before) * 100 if total_size_before > 0 else 0,
        "errors": errors,
    }


def verify_archive(archive_path: Path) -> bool:
    """
    Verify archive integrity.

    Args:
        archive_path: Path to .tar.gz archive

    Returns:
        True if archive is valid, False otherwise
    """
    try:
        with tarfile.open(archive_path, "r:gz") as tar:
            # Try to list contents (validates archive structure)
            members = tar.getmembers()
            return len(members) > 0
    except Exception:
        return False


def main():
    """Command-line interface for archive script."""
    parser = argparse.ArgumentParser(
        description="Archive old analysis outputs to compressed monthly archives",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Archive outputs older than 90 days
  python scripts/archive_outputs.py

  # Custom threshold (30 days)
  python scripts/archive_outputs.py --older-than 30

  # Custom directories
  python scripts/archive_outputs.py --output-dir outputs/ --archive-dir archives/
        """,
    )

    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("outputs"),
        help="Base output directory (default: outputs/)",
    )

    parser.add_argument(
        "--archive-dir",
        type=Path,
        default=Path("archives"),
        help="Base archive directory (default: archives/)",
    )

    parser.add_argument(
        "--older-than",
        type=int,
        default=90,
        help="Archive directories older than N days (default: 90)",
    )

    args = parser.parse_args()

    # Safety check
    print("\n⚠️  WARNING: This will archive and remove original directories!")
    print(f"   Threshold: {args.older_than} days")
    print(f"   Output directory: {args.output_dir}")
    print(f"   Archive directory: {args.archive_dir}\n")
    response = input("Are you sure you want to continue? (yes/no): ")
    if response.lower() != "yes":
        print("\n❌ Archival cancelled.\n")
        return 1

    # Run archival
    result = archive_outputs(
        output_base=args.output_dir,
        archive_base=args.archive_dir,
        older_than_days=args.older_than,
    )

    # Exit with error if any errors occurred
    return 1 if result["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
