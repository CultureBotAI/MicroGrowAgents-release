#!/usr/bin/env python3
"""
Remove old analysis output directories based on age threshold.

This script implements Tier 2 (Temporary) artifact cleanup per the
artifact retention policy (docs/ARTIFACT_CLEANUP_POLICY.md).

Features:
- Finds output directories older than threshold (default 90 days)
- Dry-run mode by default (safe)
- Detailed reporting of space savings
- Excludes archival directories (recommendations, optimization)

Usage:
    # Preview what would be deleted (dry-run)
    python scripts/cleanup_old_outputs.py --older-than 90 --dry-run

    # Actually delete old outputs
    python scripts/cleanup_old_outputs.py --older-than 90

    # Custom threshold
    python scripts/cleanup_old_outputs.py --older-than 30

Examples:
    >>> # Dry-run mode (safe)
    >>> python scripts/cleanup_old_outputs.py
    Found 3 directories older than 90 days (120 MB total)
    Would delete:
      - outputs/old_analysis_1/ (45 MB, 120 days old)
      - outputs/old_analysis_2/ (50 MB, 95 days old)
      - outputs/old_analysis_3/ (25 MB, 100 days old)

    Run without --dry-run to actually delete these directories.
"""

import argparse
import shutil
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path


def get_directory_size(path: Path) -> int:
    """
    Get total size of directory in bytes.

    Args:
        path: Directory path

    Returns:
        Total size in bytes
    """
    total_size = 0
    for item in path.rglob("*"):
        if item.is_file():
            total_size += item.stat().st_size
    return total_size


def format_size(size_bytes: int) -> str:
    """
    Format size in human-readable format.

    Args:
        size_bytes: Size in bytes

    Returns:
        Human-readable size (KB, MB, GB)
    """
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    elif size_bytes < 1024 * 1024 * 1024:
        return f"{size_bytes / (1024 * 1024):.1f} MB"
    else:
        return f"{size_bytes / (1024 * 1024 * 1024):.2f} GB"


def find_old_analysis_dirs(
    output_base: Path, older_than_days: int
) -> list[tuple[Path, int, int]]:
    """
    Find analysis output directories older than threshold.

    Args:
        output_base: Base output directory (e.g., outputs/)
        older_than_days: Age threshold in days

    Returns:
        List of (path, age_days, size_bytes) tuples
    """
    cutoff_date = datetime.now(timezone.utc) - timedelta(days=older_than_days)
    old_dirs = []

    # Patterns to match (experimental analysis and clustering outputs)
    patterns = [
        "*_experimental_analysis_*",
        "*_experimental_analysis_clustering_*",
    ]

    # Directories to exclude (archival tier)
    exclude_patterns = [
        "recommendations",
        "optimization",
        "test_*",  # Exclude test directories
    ]

    for pattern in patterns:
        for dir_path in output_base.glob(pattern):
            if not dir_path.is_dir():
                continue

            # Skip excluded directories
            if any(excl in str(dir_path) for excl in exclude_patterns):
                continue

            # Check modification time
            mtime = datetime.fromtimestamp(dir_path.stat().st_mtime, tz=timezone.utc)
            if mtime < cutoff_date:
                age_days = (datetime.now(timezone.utc) - mtime).days
                size_bytes = get_directory_size(dir_path)
                old_dirs.append((dir_path, age_days, size_bytes))

    # Sort by age (oldest first)
    old_dirs.sort(key=lambda x: x[1], reverse=True)
    return old_dirs


def cleanup_old_outputs(
    output_base: Path = Path("outputs"),
    older_than_days: int = 90,
    dry_run: bool = True,
) -> dict:
    """
    Remove old analysis output directories.

    Args:
        output_base: Base output directory
        older_than_days: Age threshold in days
        dry_run: If True, only report what would be deleted

    Returns:
        Dictionary with cleanup statistics
    """
    if not output_base.exists():
        return {
            "found": 0,
            "deleted": 0,
            "total_size": 0,
            "errors": [f"Output directory not found: {output_base}"],
        }

    old_dirs = find_old_analysis_dirs(output_base, older_than_days)

    if not old_dirs:
        return {
            "found": 0,
            "deleted": 0,
            "total_size": 0,
            "errors": [],
        }

    total_size = sum(size for _, _, size in old_dirs)
    deleted_count = 0
    errors = []

    print(f"\n{'='*80}")
    print(f"Cleanup Old Outputs - {'DRY RUN' if dry_run else 'DELETION MODE'}")
    print(f"{'='*80}\n")
    print(f"Threshold: {older_than_days} days")
    print(f"Found: {len(old_dirs)} directories ({format_size(total_size)} total)\n")

    if dry_run:
        print("Would delete the following directories:\n")
    else:
        print("Deleting the following directories:\n")

    for dir_path, age_days, size_bytes in old_dirs:
        print(f"  📁 {dir_path.relative_to(output_base.parent)}")
        print(f"     Age: {age_days} days | Size: {format_size(size_bytes)}")

        if not dry_run:
            try:
                shutil.rmtree(dir_path)
                deleted_count += 1
                print("     ✓ Deleted")
            except Exception as e:
                errors.append(f"Failed to delete {dir_path}: {e}")
                print(f"     ❌ Error: {e}")
        print()

    print(f"{'='*80}\n")

    if dry_run:
        print("⚠️  DRY RUN: No files were deleted.")
        print("   Run without --dry-run to actually delete these directories.\n")
        print(f"   Total space that would be freed: {format_size(total_size)}\n")
    else:
        print("✅ Cleanup complete!")
        print(f"   Deleted: {deleted_count}/{len(old_dirs)} directories")
        print(f"   Space freed: {format_size(total_size)}\n")
        if errors:
            print(f"⚠️  Errors: {len(errors)}")
            for error in errors:
                print(f"   - {error}")
            print()

    return {
        "found": len(old_dirs),
        "deleted": deleted_count,
        "total_size": total_size,
        "errors": errors,
    }


def main():
    """Command-line interface for cleanup script."""
    parser = argparse.ArgumentParser(
        description="Remove old analysis output directories",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Dry-run (preview only, default)
  python scripts/cleanup_old_outputs.py

  # Actually delete old outputs (90 days)
  python scripts/cleanup_old_outputs.py --no-dry-run

  # Custom threshold (30 days)
  python scripts/cleanup_old_outputs.py --older-than 30 --no-dry-run

  # Custom output directory
  python scripts/cleanup_old_outputs.py --output-dir outputs/ --older-than 60
        """,
    )

    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("outputs"),
        help="Base output directory (default: outputs/)",
    )

    parser.add_argument(
        "--older-than",
        type=int,
        default=90,
        help="Delete directories older than N days (default: 90)",
    )

    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="Preview only, don't actually delete (default: True)",
    )

    parser.add_argument(
        "--no-dry-run",
        action="store_false",
        dest="dry_run",
        help="Actually delete directories (disables dry-run)",
    )

    args = parser.parse_args()

    # Safety check
    if not args.dry_run:
        print("\n⚠️  WARNING: This will permanently delete directories!")
        print(f"   Threshold: {args.older_than} days")
        print(f"   Output directory: {args.output_dir}\n")
        response = input("Are you sure you want to continue? (yes/no): ")
        if response.lower() != "yes":
            print("\n❌ Cleanup cancelled.\n")
            return 1

    # Run cleanup
    result = cleanup_old_outputs(
        output_base=args.output_dir,
        older_than_days=args.older_than,
        dry_run=args.dry_run,
    )

    # Exit with error if any errors occurred
    return 1 if result["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
