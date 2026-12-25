#!/usr/bin/env python3
"""
Create v7 design from corrected v6 design.

Renames all v6 files to v7 and updates internal references.
v7 is identical to corrected v6 but with proper version labeling.

Author: Claude Code
Date: 2026-01-21
"""

import shutil
from pathlib import Path
import re

# Paths
BASE_DIR = Path(__file__).resolve().parents[1]
V6_DIR = BASE_DIR / "data/designs/MP_latinhypercube/plate_designs_v6"
V7_DIR = BASE_DIR / "data/designs/MP_latinhypercube/plate_designs_v7"

def replace_v6_with_v7(content: str) -> str:
    """Replace all v6 references with v7."""
    replacements = [
        ('v6', 'v7'),
        ('V6', 'V7'),
        ('_v6_', '_v7_'),
        ('_v6.', '_v7.'),
        ('v6_', 'v7_'),
        ('LHS_v6_', 'LHS_v7_'),
        ('v6 ', 'v7 '),
        ('v6\n', 'v7\n'),
        ('v6:', 'v7:'),
        ('v6,', 'v7,'),
        ('v6)', 'v7)'),
        ('v6]', 'v7]'),
        ('design v6', 'design v7'),
        ('Design v6', 'Design v7'),
        ('Version 6', 'Version 7'),
        ('version 6', 'version 7'),
    ]

    result = content
    for old, new in replacements:
        result = result.replace(old, new)

    return result

def copy_and_rename_file(src_file: Path, dest_dir: Path):
    """Copy file from v6 to v7 and rename."""
    # Determine new filename
    new_name = src_file.name.replace('_v6', '_v7').replace('v6_', 'v7_')
    dest_file = dest_dir / new_name

    # Read content
    if src_file.suffix in ['.json', '.csv', '.md', '.txt', '.tsv']:
        with open(src_file, 'r', encoding='utf-8') as f:
            content = f.read()

        # Replace v6 with v7
        updated_content = replace_v6_with_v7(content)

        # Write to new file
        with open(dest_file, 'w', encoding='utf-8') as f:
            f.write(updated_content)

        print(f"  ✓ {src_file.name} → {new_name} (content updated)")
    else:
        # Binary files (PNG, PDF) - just copy
        shutil.copy2(src_file, dest_file)
        print(f"  ✓ {src_file.name} → {new_name} (binary copy)")

def main():
    print("=" * 80)
    print("Creating v7 Design from Corrected v6")
    print("=" * 80)

    # Create v7 directory
    V7_DIR.mkdir(exist_ok=True)
    print(f"\n✓ Created directory: {V7_DIR}")

    # Copy all files
    print("\nCopying and renaming files from v6 to v7...")
    v6_files = sorted(V6_DIR.glob('*'))

    for src_file in v6_files:
        if src_file.is_file():
            copy_and_rename_file(src_file, V7_DIR)

    # Verify
    print("\n" + "=" * 80)
    print("Verification")
    print("=" * 80)

    v7_files = list(V7_DIR.glob('*'))
    print(f"\n✓ Total v7 files created: {len(v7_files)}")

    # List files
    print("\nv7 files:")
    for f in sorted(v7_files):
        print(f"  - {f.name}")

    # Check for any remaining v6 references in text files
    print("\nChecking for remaining v6 references...")
    has_v6_refs = False
    for f in v7_files:
        if f.suffix in ['.md', '.txt', '.csv', '.json', '.tsv']:
            with open(f, 'r', encoding='utf-8') as file:
                content = file.read()
                # Look for v6 (but not in "from v5 to v6" historical context)
                if re.search(r'\bv6\b(?! was| had| used)', content, re.IGNORECASE):
                    matches = re.findall(r'.{0,50}\bv6\b.{0,50}', content, re.IGNORECASE)
                    if matches:
                        print(f"  ⚠ {f.name} may have v6 references:")
                        for match in matches[:3]:  # Show first 3
                            print(f"    - ...{match.strip()}...")
                        has_v6_refs = True

    if not has_v6_refs:
        print("  ✓ No v6 references found (except in historical version context)")

    print("\n" + "=" * 80)
    print("✓ v7 Design Created Successfully!")
    print("=" * 80)
    print(f"\nLocation: {V7_DIR}")
    print(f"Files: {len(v7_files)}")
    print("\nNext steps:")
    print("  1. Review v7 files")
    print("  2. Run: just package-lhs-design v7")

if __name__ == "__main__":
    main()
